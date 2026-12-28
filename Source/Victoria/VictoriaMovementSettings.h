#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "VictoriaMovementSettings.generated.h"

/**
 * DA_PlayerMovement backing class. Single source of truth for every tunable in
 * Docs/PlayerMovementStandards.md - the repo doc is the master, this asset feeds
 * both the Bodycam FPS KIT components and our custom systems (stamina, noise,
 * doors, ladders, falls). Speeds in cm/s, times in seconds, angles in degrees.
 */
UCLASS()
class VICTORIA_API UVictoriaMovementSettings : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:
	// == §1 Character dimensions ==
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dimensions", meta = (ClampMin = "34.0", ClampMax = "40.0"))
	float CapsuleRadius = 36.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dimensions", meta = (ClampMin = "88.0", ClampMax = "92.0"))
	float CapsuleHalfHeight = 90.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dimensions", meta = (ClampMin = "165.0", ClampMax = "170.0"))
	float StandingEyeHeight = 168.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dimensions", meta = (ClampMin = "110.0", ClampMax = "120.0"))
	float CrouchedEyeHeight = 115.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dimensions", meta = (ClampMin = "30.0", ClampMax = "40.0"))
	float ProneEyeHeight = 35.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dimensions")
	float MaxStepHeight = 45.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dimensions")
	float MaxWalkableSlopeDeg = 44.0f;

	// == §2 Locomotion speeds (cm/s) ==
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Speeds", meta = (ClampMin = "80.0", ClampMax = "100.0"))
	float SlowWalkSpeed = 90.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Speeds", meta = (ClampMin = "140.0", ClampMax = "170.0"))
	float WalkSpeed = 155.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Speeds", meta = (ClampMin = "350.0", ClampMax = "450.0"))
	float RunSpeed = 400.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Speeds", meta = (ClampMin = "550.0", ClampMax = "650.0"))
	float SprintSpeed = 600.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Speeds", meta = (ClampMin = "100.0", ClampMax = "140.0"))
	float CrouchWalkSpeed = 120.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Speeds", meta = (ClampMin = "50.0", ClampMax = "70.0"))
	float SlowCrouchSpeed = 60.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Speeds", meta = (ClampMin = "30.0", ClampMax = "50.0"))
	float ProneCrawlSpeed = 40.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Speeds", meta = (ClampMin = "0.85", ClampMax = "0.9"))
	float StrafeSpeedMultiplier = 0.88f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Speeds", meta = (ClampMin = "0.6", ClampMax = "0.7"))
	float BackwardSpeedMultiplier = 0.65f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Speeds")
	float SprintMaxForwardAngleDeg = 45.0f;

	// == §3 Acceleration and inertia ==
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Inertia", meta = (ClampMin = "0.2", ClampMax = "0.3"))
	float AccelTimeToWalk = 0.25f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Inertia", meta = (ClampMin = "0.35", ClampMax = "0.5"))
	float AccelTimeToRun = 0.4f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Inertia", meta = (ClampMin = "0.4", ClampMax = "0.6"))
	float SprintToStopTime = 0.5f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Inertia", meta = (ClampMin = "0.4", ClampMax = "0.6"))
	float ReversalTimeAtRun = 0.5f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Inertia", meta = (ClampMin = "0.05", ClampMax = "0.1"))
	float AirControlFraction = 0.07f;

	// == §4 Stances ==
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stances", meta = (ClampMin = "0.25", ClampMax = "0.35"))
	float StandCrouchTime = 0.3f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stances", meta = (ClampMin = "0.6", ClampMax = "0.9"))
	float CrouchProneTime = 0.75f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stances", meta = (ClampMin = "0.8", ClampMax = "1.2"))
	float StandProneTime = 1.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stances")
	float ProneMaxSlopeDeg = 30.0f;

	// == §5 Leaning ==
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Lean", meta = (ClampMin = "15.0", ClampMax = "20.0"))
	float LeanAngleDeg = 17.5f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Lean", meta = (ClampMin = "25.0", ClampMax = "35.0"))
	float LeanEyeOffset = 30.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Lean", meta = (ClampMin = "0.15", ClampMax = "0.25"))
	float LeanInOutTime = 0.2f;

	// == §6 Stamina ==
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stamina", meta = (ClampMin = "8.0", ClampMax = "12.0"))
	float FullSprintDuration = 10.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stamina", meta = (ClampMin = "1.0", ClampMax = "2.0"))
	float StaminaRegenDelay = 1.5f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stamina", meta = (ClampMin = "6.0", ClampMax = "10.0"))
	float StaminaFullRecoveryTime = 8.0f;

	// == §7 Traversal ==
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Traversal", meta = (ClampMin = "30.0", ClampMax = "45.0"))
	float JumpHeight = 38.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Traversal")
	float VaultMaxHeight = 110.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Traversal", meta = (ClampMin = "0.5", ClampMax = "0.8"))
	float VaultTime = 0.65f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Traversal")
	float MantleMaxHeight = 200.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Traversal", meta = (ClampMin = "1.0", ClampMax = "1.5"))
	float MantleTime = 1.25f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Traversal", meta = (ClampMin = "50.0", ClampMax = "80.0"))
	float LadderClimbSpeed = 65.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Traversal")
	float FallInjuryHeight = 300.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Traversal")
	float FallSevereHeight = 600.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Traversal")
	float FallLethalHeight = 1000.0f;

	// == §8 Interaction ==
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Interaction", meta = (ClampMin = "150.0", ClampMax = "200.0"))
	float InteractionRange = 175.0f;

	// == §9 Weapon handling ==
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ClampMin = "0.25", ClampMax = "0.45"))
	float AimDownSightsTime = 0.35f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ClampMin = "0.3", ClampMax = "0.5"))
	float SprintToFireTime = 0.4f;

	// == §10 Camera ==
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Camera", meta = (ClampMin = "0.5", ClampMax = "1.5"))
	float HeadBobWalkAmplitude = 1.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Camera")
	float DefaultFOV = 90.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Camera")
	float MinFOV = 80.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Camera")
	float MaxFOV = 110.0f;

	// == §11 Noise: AI hearing radius per noise level ==
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Noise")
	float NearSilentRadius = 150.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Noise")
	float QuietRadius = 400.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Noise")
	float LowNoiseRadius = 800.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Noise")
	float MediumNoiseRadius = 1500.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Noise")
	float LoudNoiseRadius = 3000.0f;
};
