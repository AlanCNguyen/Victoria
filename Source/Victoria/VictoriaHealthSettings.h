#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "VictoriaHealthSettings.generated.h"

/**
 * DA_HealthDamage backing class. Single source of truth for every tunable in
 * Docs/HealthDamageStandards.md - the repo doc is the master. One shared health
 * pool for the player and every NPC; all damage flows through
 * UVictoriaHealthComponent::ApplyDamageAmount.
 */
UCLASS()
class VICTORIA_API UVictoriaHealthSettings : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:
	// == §1 Health pool ==
	// Shared by the player and every NPC.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Health", meta = (ClampMin = "1.0"))
	float MaxHealth = 100.0f;

	// == §2 Damage ==
	// Per-weapon damage, keyed on the damage-causer's class name (projectile or
	// weapon actor). Lookup walks the class chain, so a native base class key
	// covers all its BP children. Causers not in the table use the passed-in
	// damage amount; DefaultWeaponDamage is the last resort.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Damage")
	TMap<FName, float> WeaponDamage;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Damage", meta = (ClampMin = "0.0"))
	float DefaultWeaponDamage = 25.0f;

	// Fall damage amounts applied at the Movement §7 height bands. The heights
	// themselves live in DA_PlayerMovement (FallInjury/FallSevere/FallLethal).
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Damage")
	float FallInjuryDamage = 25.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Damage")
	float FallSevereDamage = 50.0f;

	// Applied past FallLethalHeight; always fatal.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Damage")
	float FallLethalDamage = 1000.0f;

	// == §3 Player death ==
	// Fade + fall-to-ground camera drop before the game-over screen.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Death", meta = (ClampMin = "1.5", ClampMax = "3.0"))
	float DeathTransitionSeconds = 2.0f;

	// == §4 NPC death ==
	// Impulse scale applied to the killing hit's direction on ragdoll.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Death", meta = (ClampMin = "0.0"))
	float RagdollImpulseStrength = 500.0f;

	// Map §9 hostile tag; cleared on death so dead NPCs read as bodies.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Death")
	int32 HostileStencilValue = 4;

	// == §5 Feedback ==
	// Below this health fraction the machine-vision HUD shows the low-health grade.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Feedback", meta = (ClampMin = "0.0", ClampMax = "1.0"))
	float LowHealthFraction = 0.3f;
};
