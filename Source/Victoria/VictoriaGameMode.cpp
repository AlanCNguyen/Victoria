#include "VictoriaGameMode.h"

#include "EngineUtils.h"
#include "GameFramework/PlayerStart.h"
#include "Kismet/GameplayStatics.h"
#include "UObject/ConstructorHelpers.h"
#include "VictoriaCharacter.h"
#include "VictoriaHUD.h"
#include "VictoriaHighway.h"
#include "VictoriaSuspectPawn.h"
#include "VictoriaVehiclePawn.h"

namespace
{
	const FVector CruiserStart(0.0f, 560.0f, 20.0f);
	const FVector SuspectStart(3500.0f, AVictoriaHighway::LaneCenterY, 20.0f);
	const FVector TrooperStart(-380.0f, 250.0f, 100.0f);
	const FRotator TrooperFacing(-6.0f, 27.0f, 0.0f);

	constexpr float EscapeMeters = 450.0f;
	constexpr float TakedownMeters = 9.0f;
	constexpr float TakedownMph = 8.0f;
	constexpr float TakedownHoldSeconds = 2.0f;
	constexpr float CmPerSecToMph = 0.0223694f;
}

AVictoriaGameMode::AVictoriaGameMode()
{
	PrimaryActorTick.bCanEverTick = true;

	// Kit-derived player when present; plain C++ character as fallback.
	static ConstructorHelpers::FClassFinder<APawn> PlayerBP(TEXT("/Game/Player/BP_VictoriaPlayer"));
	DefaultPawnClass = PlayerBP.Succeeded() ? PlayerBP.Class.Get() : AVictoriaCharacter::StaticClass();
	HUDClass = AVictoriaHUD::StaticClass();
}

// The engine Entry map carries a PlayerStart of its own, so only other maps get to choose the spawn.
void AVictoriaGameMode::RestartPlayer(AController* NewPlayer)
{
	const FString Map = UWorld::RemovePIEPrefix(GetWorld()->GetOutermost()->GetName());
	if (Map != TEXT("/Engine/Maps/Entry") && TActorIterator<APlayerStart>(GetWorld()))
	{
		Super::RestartPlayer(NewPlayer);
		return;
	}

	RestartPlayerAtTransform(NewPlayer, FTransform(TrooperFacing, TrooperStart));
	if (NewPlayer)
	{
		NewPlayer->SetControlRotation(TrooperFacing);
	}
}

void AVictoriaGameMode::StartPlay()
{
	GetWorld()->SpawnActor<AVictoriaHighway>();
	Cruiser = GetWorld()->SpawnActor<AVictoriaVehiclePawn>(CruiserStart, FRotator::ZeroRotator);
	Suspect = GetWorld()->SpawnActor<AVictoriaSuspectPawn>(SuspectStart, FRotator::ZeroRotator);
	Super::StartPlay();
}

float AVictoriaGameMode::GetSuspectDistanceMeters() const
{
	return Cruiser && Suspect ? FVector::Dist(Cruiser->GetActorLocation(), Suspect->GetActorLocation()) / 100.0f : -1.0f;
}

float AVictoriaGameMode::GetTakedownProgress() const
{
	return FMath::Clamp(StoppedSeconds / TakedownHoldSeconds, 0.0f, 1.0f);
}

void AVictoriaGameMode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!IsValid(Cruiser))
	{
		if (!IsPursuitOver())
		{
			EndPursuit(EVictoriaPursuit::Escaped);
		}
		// Retry input lives on the pawn, and the driver's controller loses its pawn with the cruiser.
		APlayerController* PC = GetWorld()->GetFirstPlayerController();
		if (PC && !PC->GetPawn())
		{
			RestartPlayer(PC);
		}
		return;
	}
	if (!Suspect)
	{
		return;
	}

	switch (State)
	{
	case EVictoriaPursuit::Staging:
		if (Cruiser->HasDriver())
		{
			State = EVictoriaPursuit::Ready;
		}
		break;

	case EVictoriaPursuit::Ready:
		if (Cruiser->IsEmergencyEquipmentOn())
		{
			State = EVictoriaPursuit::Active;
			Suspect->Flee(Cruiser);
		}
		break;

	case EVictoriaPursuit::Active:
	{
		PursuitSeconds += DeltaSeconds;
		const float Distance = GetSuspectDistanceMeters();
		const bool bPinned = Cruiser->HasDriver() && Distance < TakedownMeters && PursuitSeconds > 5.0f
			&& Suspect->GetVelocity().Size() * CmPerSecToMph < TakedownMph && Cruiser->GetVelocity().Size() * CmPerSecToMph < TakedownMph;
		StoppedSeconds = bPinned ? StoppedSeconds + DeltaSeconds : 0.0f;

		if (StoppedSeconds >= TakedownHoldSeconds)
		{
			EndPursuit(EVictoriaPursuit::Stopped);
		}
		else if (Distance > EscapeMeters || Suspect->GetActorLocation().X > AVictoriaHighway::EndX - 5000.0f)
		{
			EndPursuit(EVictoriaPursuit::Escaped);
		}
		break;
	}

	default:
		break;
	}
}

void AVictoriaGameMode::EndPursuit(EVictoriaPursuit Result)
{
	State = Result;
	if (Result == EVictoriaPursuit::Stopped)
	{
		Suspect->Surrender();
	}
}

void AVictoriaGameMode::Retry()
{
	const FString Map = UWorld::RemovePIEPrefix(GetWorld()->GetOutermost()->GetName());
	UGameplayStatics::OpenLevel(this, FName(*Map));
}
