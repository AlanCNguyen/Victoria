#include "VictoriaBountyMode.h"

#include "Camera/PlayerCameraManager.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "UObject/UnrealType.h"
#include "VictoriaHUD.h"
#include "VictoriaHealthComponent.h"
#include "VictoriaMovementSettings.h"
#include "VictoriaNPC.h"
#include "VictoriaNPCSettings.h"

AVictoriaBountyMode::AVictoriaBountyMode()
{
	PrimaryActorTick.bCanEverTick = true;
	HUDClass = AVictoriaHUD::StaticClass();
}

void AVictoriaBountyMode::InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage)
{
	// The player references pursuit mode, whose CDO also loads this Blueprint.
	// Wait for class registration to finish before resolving the shared pawn.
	Super::InitGame(MapName,Options,ErrorMessage);
	DefaultPawnClass = LoadClass<APawn>(nullptr,TEXT("/Game/Player/BP_VictoriaPlayer.BP_VictoriaPlayer_C"));
}

void AVictoriaBountyMode::StartPlay()
{
	Super::StartPlay();
	// Keep the placed suspect in the map for opt-in warrant playtests.
	const bool bCivilianOnly = UGameplayStatics::GetCurrentLevelName(this) == TEXT("Apartment")
		&& !UGameplayStatics::HasOption(OptionsString, TEXT("WithSuspect"));
	for (TActorIterator<AVictoriaNPC> It(GetWorld()); It; ++It)
	{
		if (bCivilianOnly && It->bSuspect)
		{
			It->Destroy();
			continue;
		}
		if (!It->Settings || !It->Settings->Movement) continue;
		Residents.Add(*It);
		if (It->bSuspect) Target = *It;
	}
	if (!Target && !bCivilianOnly) Result = TEXT("Missing warrant target");
}

bool AVictoriaBountyMode::IsEscorting() const
{
	return Target && Target->Secured() && !IsOver();
}

FVector AVictoriaBountyMode::Handoff() const { return Target->Settings->Handoff; }

bool AVictoriaBountyMode::DetectShot(const APawn* Pawn)
{
	// Follow actual ammunition use, not trigger input (empty magazines, reloads, bursts).
	TArray<AActor*> Equipment;
	Pawn->GetAttachedActors(Equipment);
	for (AActor* Item : Equipment)
	{
		if (Item->IsHidden()) continue;
		const auto* Ammo = FindFProperty<FIntProperty>(Item->GetClass(),TEXT("AmmoCount"));
		if (!Ammo) continue;
		const int32 Count = Ammo->GetPropertyValue_InContainer(Item);
		const bool Fired = Item == LastWeapon.Get() && Count < LastAmmo;
		LastAmmo = Count;
		LastWeapon = Item;
		return Fired;
	}
	LastWeapon.Reset();
	return false;
}

void AVictoriaBountyMode::Tick(float Dt)
{
	Super::Tick(Dt);
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!PC || !PC->GetPawn() || !PC->PlayerCameraManager) return;
	if (IsOver())
	{
		if (PC->IsInputKeyDown(EKeys::Enter))
			UGameplayStatics::OpenLevel(this, FName(*UGameplayStatics::GetCurrentLevelName(this)), true,
				UGameplayStatics::HasOption(OptionsString, TEXT("WithSuspect")) ? TEXT("WithSuspect") : TEXT(""));
		return;
	}
	if (Residents.IsEmpty()) return;
	const APawn* Pawn = PC->GetPawn();
	const auto* PlayerHealth = Pawn->FindComponentByClass<UVictoriaHealthComponent>();
	if (PlayerHealth && PlayerHealth->IsDead()) return;
	const FVector Eye = PC->PlayerCameraManager->GetCameraLocation();
	const FVector Forward = PC->PlayerCameraManager->GetCameraRotation().Vector();
	const FVector Here = Pawn->GetActorLocation();
	const UVictoriaNPCSettings* Config = Target ? Target->Settings : Residents[0]->Settings;
	const UVictoriaMovementSettings* Move = Config->Movement;
	const bool Shooting = DetectShot(Pawn);
	const bool Pressed = PC->IsInputKeyDown(EKeys::T);
	const bool NewPress = Pressed && !bCommandHeld;
	bCommandHeld = Pressed;
	Cooldown -= Dt;
	Focus = nullptr;
	float Best = 0;
	for (AVictoriaNPC* NPC : Residents)
	{
		if (NPC->Health->IsDead())
		{
			if (!Target) continue;
			Result = NPC->bSuspect ? TEXT("SUSPECT KILLED") : TEXT("CIVILIAN KILLED");
			return;
		}
		if (NPC->State == EEncounterState::Safe) continue;
		const FVector Center = NPC->GetActorLocation() + FVector(0,0,NPC->State == EEncounterState::Kneeling ? -8 : 32);
		const FVector ToNPC = Center - Eye;
		const float Along = FVector::DotProduct(Forward,ToNPC);
		const float Miss = (ToNPC - Along * Forward).Size();
		if (Along <= 0 || Along > Move->LowNoiseRadius || Miss > Config->TargetTolerance + Along*.055f) continue;
		FCollisionQueryParams Query(SCENE_QUERY_STAT(CommandSight),false,Pawn);
		Query.AddIgnoredActor(NPC);
		if (GetWorld()->LineTraceTestByChannel(Eye,Center,ECC_Visibility,Query)) continue;
		const float Score = Miss + Along*.05f;
		if (!Focus || Score < Best) { Focus = NPC; Best = Score; }
	}
	for (AVictoriaNPC* NPC : Residents)
	{
		const float D = FVector::Dist(Here,NPC->GetActorLocation());
		NPC->Observe(Focus == NPC && PC->IsInputKeyDown(EKeys::RightMouseButton),
			Shooting && D < Move->LoudNoiseRadius, D < Config->PointBlank && NPC->CanSee(Pawn));
	}
	bClose = Focus && FVector::Dist(Here,Focus->GetActorLocation()) <= Move->InteractionRange;
	if (IsEscorting() && !Target->bWaiting && FVector::Dist2D(Here,Handoff()) <= Config->HandoffRadius &&
		FVector::Dist2D(Target->GetActorLocation(),Handoff()) <= Move->InteractionRange && Target->CanSee(Pawn))
	{
		Target->Transition(EEncounterState::Captured);
		Target->Speak("Transfer",true);
		bCaptured = true;
		Result = TEXT("SUSPECT IN CUSTODY");
		return;
	}
	if (!Target || !Pressed || Focus != Target || !bClose || !Target->CanCuff())
	{
		CuffProgress = 0;
		bCuffing = false;
	}
	else if (NewPress || bCuffing)
	{
		bCuffing = true;
		CuffProgress = FMath::Min(1.f,CuffProgress + Dt/FMath::Max(.1f,Config->CuffSeconds));
		if (CuffProgress >= 1)
		{
			Target->Transition(EEncounterState::Cuffed);
			Target->Speak("Cuffs",true);
			CuffProgress = 0;
			bCuffing = false;
		}
		return;
	}
	if (!Focus || Cooldown > 0 || Focus->Hostile() || Focus->State == EEncounterState::Kneeling) return;
	FName Order;
	if (NewPress) Order = Focus->ContextOrder();
	else if (PC->WasInputKeyJustPressed(EKeys::Y)) Order = "Calm";
	else if (PC->WasInputKeyJustPressed(EKeys::H)) Order = "Stay";
	else if (PC->WasInputKeyJustPressed(EKeys::J) && Focus->bSuspect) Order = "Come";
	else if (PC->WasInputKeyJustPressed(EKeys::K) && !Focus->bSuspect) Order = "Down";
	if (!Order.IsNone())
	{
		Focus->Command(Order,bClose);
		Cooldown = Config->CommandDelay;
	}
}

FString AVictoriaBountyMode::Objective() const
{
	if (IsOver()) return Result;
	if (!Target) return TEXT("No active warrant");
	if (IsEscorting()) return Target->bWaiting ? TEXT("Return to the suspect and resume escort") : TEXT("Escort suspect to the front door");
	if (Target->State == EEncounterState::Kneeling) return TEXT("Approach and handcuff the suspect");
	if (Target->State == EEncounterState::HandsUp) return TEXT("Order the suspect to kneel");
	if (Target->Hostile()) return TEXT("Keep your distance / capture alive");
	return TEXT("Arrest the suspect alive / kitchen");
}

FString AVictoriaBountyMode::Prompt() const
{
	if (!Focus || IsOver()) return {};
	if (Focus->Hostile()) return TEXT("Back away");
	if (Focus->State == EEncounterState::Fleeing) return TEXT("Give them space");
	if (Focus->State == EEncounterState::Kneeling)
	{
		if (!Focus->bSuspect) return TEXT("Civilian secured");
		if (!Focus->CanCuff()) return TEXT("Wait for surrender");
		return bClose ? TEXT("HOLD T   Handcuff") : TEXT("Move closer to handcuff");
	}
	const FName Order = Focus->ContextOrder();
	if (Order == "Clear") return TEXT("T   Clear the room     Y   Calm     K   Get down");
	if (Order == "Calm") return TEXT("T   Calm down");
	if (Order == "Down") return TEXT("T   Get down");
	if (Order == "Stay") return TEXT("T   Wait here");
	if (Order == "Come") return TEXT("T   Follow me");
	return TEXT("T   Show hands     Y   Calm     J   Come here");
}
