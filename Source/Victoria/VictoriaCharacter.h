#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "InputActionValue.h"
#include "VictoriaCharacter.generated.h"

class UCameraComponent;
class UInputAction;
class UInputMappingContext;
class UVictoriaHealthComponent;
class UVictoriaMovementSettings;
class AVictoriaVehiclePawn;

/** First-person on-foot player that can walk up to a car and get in. */
UCLASS()
class VICTORIA_API AVictoriaCharacter : public ACharacter
{
	GENERATED_BODY()

public:
	AVictoriaCharacter();

	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
	virtual void NotifyControllerChanged() override;
	virtual void BeginPlay() override;

	// Nearest empty vehicle within InteractRange, or null.
	UFUNCTION(BlueprintPure, Category = "Vehicle")
	AVictoriaVehiclePawn* FindVehicleToEnter() const;

	UFUNCTION(BlueprintPure, Category = "Vehicle")
	AVictoriaVehiclePawn* GetCurrentVehicle() const { return CurrentVehicle; }

	void OnEnteredVehicle(AVictoriaVehiclePawn* Vehicle);
	void OnExitedVehicle(const FVector& Location, const FRotator& Rotation);

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
	TObjectPtr<UCameraComponent> FirstPersonCamera;

	// AC_Health (Docs/HealthDamageStandards.md §1). Self-wires to the damage
	// delegates and handles player death (input release + game over) itself.
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Health")
	TObjectPtr<UVictoriaHealthComponent> HealthComponent;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vehicle")
	float InteractRange = 600.0f;

	// DA_PlayerMovement. When set, its values override the speed/dimension
	// properties below and are applied in BeginPlay.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Movement")
	TObjectPtr<UVictoriaMovementSettings> MovementSettings;

	// Fallbacks used when MovementSettings is not set.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Movement")
	float WalkSpeed = 450.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Movement")
	float SprintSpeed = 750.0f;

	// Leave empty to use the built-in keyboard/mouse bindings.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputMappingContext> OnFootMappingContext;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> MoveAction;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> LookAction;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> JumpAction;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> SprintAction;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> InteractAction;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> RetryAction;

private:
	void EnsureInputActions();
	void ApplyMovementSettings();
	float GetWalkSpeed() const;
	float GetSprintSpeed() const;

	void Move(const FInputActionValue& Value);
	void Look(const FInputActionValue& Value);
	void StartSprint();
	void StopSprint();
	void Interact();
	void Retry();

	UPROPERTY(Transient)
	TObjectPtr<AVictoriaVehiclePawn> CurrentVehicle;

	float ExitedTime = -1.0f;
};
