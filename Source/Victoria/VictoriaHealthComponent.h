#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/HitResult.h"
#include "VictoriaHealthComponent.generated.h"

class AController;
class UDamageType;
class UPrimitiveComponent;
class UVictoriaHealthSettings;

// The single damage event (spec §2): amount, source, instigator, hit point.
DECLARE_DYNAMIC_MULTICAST_DELEGATE_FourParams(FOnVictoriaDamaged, float, Amount, AActor*, DamageCauser, AController*, InstigatedBy, FVector, HitLocation);

// Fires exactly once when health reaches 0. Impulse comes from the killing hit (spec §4).
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FOnVictoriaDied, AController*, InstigatedBy, FVector, HitLocation, FVector, HitImpulse);

/**
 * AC_Health: the one shared health pool (spec §1). Sits on the player pawn and
 * every NPC pawn; all damage flows through ApplyDamageAmount (spec §2).
 *
 * Self-wires to the owner's OnTakeAnyDamage/OnTakePointDamage/OnTakeRadialDamage
 * so UGameplayStatics::ApplyDamage works with no per-pawn glue: the point/radial
 * handlers capture hit info (the engine broadcasts them first), then the any-
 * damage handler applies it through the same path.
 */
UCLASS(ClassGroup = (Victoria), meta = (BlueprintSpawnableComponent))
class VICTORIA_API UVictoriaHealthComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UVictoriaHealthComponent();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	// The damage path (spec §2). Table-keyed causers override Amount; returns the applied damage.
	UFUNCTION(BlueprintCallable, Category = "Health")
	float ApplyDamageAmount(float Amount, AController* InstigatedBy, AActor* DamageCauser, FVector HitLocation, FVector HitImpulse);
	float ResolveDamage(float Amount, AActor* DamageCauser) const;

	UFUNCTION(BlueprintPure, Category = "Health")
	float GetHealth() const { return CurrentHealth; }

	UFUNCTION(BlueprintPure, Category = "Health")
	float GetMaxHealth() const;

	UFUNCTION(BlueprintPure, Category = "Health")
	float GetHealthFraction() const;

	bool IsInSafeRoom() const;

	UFUNCTION(BlueprintPure, Category = "Health")
	bool IsDead() const { return bDead; }

	// Below DA_HealthDamage LowHealthFraction (spec §5 low-health HUD grade).
	UFUNCTION(BlueprintPure, Category = "Health")
	bool IsLowHealth() const;

	// Spec §3: seconds before the game-over screen after player death.
	UFUNCTION(BlueprintPure, Category = "Health")
	float GetDeathTransitionSeconds() const;

	// Spec §4: capsule collision off, mesh simulates physics, hostile stencil
	// cleared, impulse from the killing hit. Call from OnDied.
	UFUNCTION(BlueprintCallable, Category = "Health")
	void Ragdoll();

	UPROPERTY(BlueprintAssignable, Category = "Health")
	FOnVictoriaDamaged OnDamaged;

	UPROPERTY(BlueprintAssignable, Category = "Health")
	FOnVictoriaDied OnDied;

	// DA_HealthDamage; falls back to the canonical asset path when unset.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Health")
	TObjectPtr<UVictoriaHealthSettings> HealthSettings;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Health")
	float CurrentHealth = 0.0f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Health")
	bool bDead = false;

private:
	// Default death handling (spec §3/§4): a player-controlled pawn releases
	// input and starts the game-over flow; every other pawn ragdolls. Runs
	// after OnDied so listeners see the pre-death state.
	void HandleDeath(AController* InstigatedBy, FVector HitLocation, FVector HitImpulse);

	// Spec §3: end of the death transition -> retry (level reload). The
	// game-over screen (retry / quit to menu) is a UI follow-up.
	void OnDeathTransitionFinished();

	FTimerHandle DeathTransitionTimer;

	UFUNCTION()
	void CapturePointHit(AActor* DamagedActor, float Damage, AController* InstigatedBy, FVector HitLocation, UPrimitiveComponent* FiredComponent, FName BoneName, FVector ShotFromDirection, const UDamageType* DamageType, AActor* DamageCauser);

	UFUNCTION()
	void CaptureRadialHit(AActor* DamagedActor, float Damage, const UDamageType* DamageType, FVector Origin, const FHitResult& HitInfo, AController* InstigatedBy, AActor* DamageCauser);

	UFUNCTION()
	void HandleAnyDamage(AActor* DamagedActor, float Damage, const UDamageType* DamageType, AController* InstigatedBy, AActor* DamageCauser);

	const UVictoriaHealthSettings* GetSettings() const { return HealthSettings; }

	float ApplyResolvedDamage(float Applied, AController* InstigatedBy, AActor* DamageCauser, FVector HitLocation, FVector HitImpulse);

	// Killing-hit context, kept for Ragdoll and the OnDied broadcast.
	FVector LastHitLocation = FVector::ZeroVector;
	FVector LastHitImpulse = FVector::ZeroVector;
};
