#include "VictoriaHealthComponent.h"

#include "Components/CapsuleComponent.h"
#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/TriggerBox.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "TimerManager.h"
#include "VictoriaBallistics.h"
#include "VictoriaHealthSettings.h"

namespace
{
	// Canonical tuning asset; the HealthSettings property overrides this.
	const TCHAR* DefaultHealthSettingsPath = TEXT("/Game/Player/DA_HealthDamage.DA_HealthDamage");
}

UVictoriaHealthComponent::UVictoriaHealthComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

void UVictoriaHealthComponent::BeginPlay()
{
	Super::BeginPlay();

	if (!HealthSettings)
	{
		HealthSettings = LoadObject<UVictoriaHealthSettings>(nullptr, DefaultHealthSettingsPath);
	}
	CurrentHealth = GetMaxHealth();

	if (AActor* Owner = GetOwner())
	{
		Owner->OnTakePointDamage.AddDynamic(this, &ThisClass::CapturePointHit);
		Owner->OnTakeRadialDamage.AddDynamic(this, &ThisClass::CaptureRadialHit);
		Owner->OnTakeAnyDamage.AddDynamic(this, &ThisClass::HandleAnyDamage);
	}
}

void UVictoriaHealthComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (AActor* Owner = GetOwner())
	{
		Owner->OnTakePointDamage.RemoveDynamic(this, &ThisClass::CapturePointHit);
		Owner->OnTakeRadialDamage.RemoveDynamic(this, &ThisClass::CaptureRadialHit);
		Owner->OnTakeAnyDamage.RemoveDynamic(this, &ThisClass::HandleAnyDamage);
	}
	Super::EndPlay(EndPlayReason);
}

float UVictoriaHealthComponent::GetMaxHealth() const
{
	return GetSettings() ? GetSettings()->MaxHealth : 100.0f;
}

float UVictoriaHealthComponent::GetHealthFraction() const
{
	const float Max = GetMaxHealth();
	return Max > 0.0f ? CurrentHealth / Max : 0.0f;
}

bool UVictoriaHealthComponent::IsLowHealth() const
{
	const UVictoriaHealthSettings* S = GetSettings();
	return !bDead && GetHealthFraction() <= (S ? S->LowHealthFraction : 0.3f);
}

float UVictoriaHealthComponent::GetDeathTransitionSeconds() const
{
	const UVictoriaHealthSettings* S = GetSettings();
	return S ? S->DeathTransitionSeconds : 2.0f;
}

float UVictoriaHealthComponent::ResolveDamage(float Amount, AActor* DamageCauser) const
{
	const UVictoriaHealthSettings* S = GetSettings();
	if (S && DamageCauser)
	{
		for (const UClass* C = DamageCauser->GetClass(); C; C = C->GetSuperClass())
		{
			if (const float* Found = S->WeaponDamage.Find(C->GetFName()))
			{
				return *Found;
			}
			// Also match the BP asset name (class names carry a _C suffix).
			FString Name = C->GetName();
			if (Name.EndsWith(TEXT("_C")) && S->WeaponDamage.Contains(FName(Name.LeftChop(2))))
			{
				return S->WeaponDamage[FName(Name.LeftChop(2))];
			}
		}
	}
	return Amount;
}

float UVictoriaHealthComponent::ApplyDamageAmount(float Amount, AController* InstigatedBy, AActor* DamageCauser, FVector HitLocation, FVector HitImpulse)
{
	return ApplyResolvedDamage(ResolveDamage(Amount, DamageCauser), InstigatedBy, DamageCauser, HitLocation, HitImpulse);
}

bool UVictoriaHealthComponent::IsInSafeRoom() const
{
	const APawn* Pawn = Cast<APawn>(GetOwner());
	if (!Pawn || !Pawn->IsPlayerControlled() || bDead)
	{
		return false;
	}

	// Only grant protection once the player's center crosses the threshold.
	static const FName SafeRoomTag(TEXT("PlayerSafeRoom"));
	TArray<AActor*> Rooms;
	Pawn->GetOverlappingActors(Rooms, ATriggerBox::StaticClass());
	for (const AActor* Room : Rooms)
	{
		const UBoxComponent* Box = Cast<UBoxComponent>(Room->GetRootComponent());
		if (Box && Room->ActorHasTag(SafeRoomTag))
		{
			const FVector Local = Box->GetComponentTransform().InverseTransformPosition(Pawn->GetActorLocation());
			if (FBox::BuildAABB(FVector::ZeroVector, Box->GetUnscaledBoxExtent()).IsInsideOrOn(Local))
			{
				return true;
			}
		}
	}
	return false;
}

float UVictoriaHealthComponent::ApplyResolvedDamage(float Applied, AController* InstigatedBy, AActor* DamageCauser, FVector HitLocation, FVector HitImpulse)
{
	if (bDead || Applied <= 0.0f || IsInSafeRoom())
	{
		return 0.0f;
	}

	// Damage to a dead character is discarded (spec §2); only living hits
	// update the killing-hit context Ragdoll and OnDied read.
	LastHitLocation = HitLocation;
	LastHitImpulse = HitImpulse;
	CurrentHealth = FMath::Max(0.0f, CurrentHealth - Applied);

	if (HitLocation.IsNearlyZero())
	{
		HitLocation = GetOwner() ? GetOwner()->GetActorLocation() : FVector::ZeroVector;
	}
	OnDamaged.Broadcast(Applied, DamageCauser, InstigatedBy, HitLocation);

	if (CurrentHealth <= 0.0f)
	{
		bDead = true;
		OnDied.Broadcast(InstigatedBy, HitLocation, HitImpulse);
		HandleDeath(InstigatedBy, HitLocation, HitImpulse);
	}
	return Applied;
}

void UVictoriaHealthComponent::HandleDeath(AController* InstigatedBy, FVector HitLocation, FVector HitImpulse)
{
	APawn* Pawn = Cast<APawn>(GetOwner());
	if (!Pawn)
	{
		return;
	}

	if (Pawn->IsPlayerControlled())
	{
		// Spec §3: input released, then the game-over flow.
		Pawn->DisableInput(Cast<APlayerController>(Pawn->GetController()));
		if (ACharacter* Character = Cast<ACharacter>(Pawn))
		{
			if (UCharacterMovementComponent* Move = Character->GetCharacterMovement())
			{
				Move->StopMovementImmediately();
				Move->DisableMovement();
			}
		}
		GetWorld()->GetTimerManager().SetTimer(DeathTransitionTimer, this, &ThisClass::OnDeathTransitionFinished, GetDeathTransitionSeconds(), /*bLoop*/ false);
	}
	else
	{
		// Spec §4: enemies ragdoll.
		Ragdoll();
	}
}

void UVictoriaHealthComponent::OnDeathTransitionFinished()
{
	if (UWorld* World = GetWorld())
	{
		const FString Map = UWorld::RemovePIEPrefix(World->GetOutermost()->GetName());
		UGameplayStatics::OpenLevel(this, FName(*Map));
	}
}

void UVictoriaHealthComponent::Ragdoll()
{
	ACharacter* Character = Cast<ACharacter>(GetOwner());
	if (!Character)
	{
		return;
	}

	if (UCapsuleComponent* Capsule = Character->GetCapsuleComponent())
	{
		Capsule->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	if (AController* Controller = Character->GetController())
	{
		Controller->StopMovement();
		Controller->UnPossess();
	}
	if (UCharacterMovementComponent* Move = Character->GetCharacterMovement())
	{
		Move->StopMovementImmediately();
		Move->DisableMovement();
	}
	if (USkeletalMeshComponent* Mesh = Character->GetMesh())
	{
		const UVictoriaHealthSettings* S = GetSettings();
		if (S && Mesh->CustomDepthStencilValue == S->HostileStencilValue)
		{
			Mesh->SetCustomDepthStencilValue(0);
		}
		Mesh->SetCollisionProfileName(TEXT("Ragdoll"));
		Mesh->SetSimulatePhysics(true);
		if (!LastHitImpulse.IsNearlyZero())
		{
			const FVector Impulse = LastHitImpulse * (S ? S->RagdollImpulseStrength : 500.0f);
			Mesh->AddImpulse(Impulse, NAME_None, /*bVelChange*/ true);
		}
	}
}

void UVictoriaHealthComponent::CapturePointHit(AActor* DamagedActor, float Damage, AController* InstigatedBy, FVector HitLocation, UPrimitiveComponent* FiredComponent, FName BoneName, FVector ShotFromDirection, const UDamageType* DamageType, AActor* DamageCauser)
{
	LastHitLocation = HitLocation;
	LastHitImpulse = ShotFromDirection;
}

void UVictoriaHealthComponent::CaptureRadialHit(AActor* DamagedActor, float Damage, const UDamageType* DamageType, FVector Origin, const FHitResult& HitInfo, AController* InstigatedBy, AActor* DamageCauser)
{
	LastHitLocation = HitInfo.Location;
	LastHitImpulse = (HitInfo.Location - Origin).GetSafeNormal();
}

void UVictoriaHealthComponent::HandleAnyDamage(AActor* DamagedActor, float Damage, const UDamageType* DamageType, AController* InstigatedBy, AActor* DamageCauser)
{
	const float Applied = Cast<UVictoriaBulletDamage>(DamageType) ? Damage : ResolveDamage(Damage, DamageCauser);
	ApplyResolvedDamage(Applied, InstigatedBy, DamageCauser, LastHitLocation, LastHitImpulse);
	LastHitLocation = FVector::ZeroVector;
	LastHitImpulse = FVector::ZeroVector;
}
