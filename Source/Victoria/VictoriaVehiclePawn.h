#pragma once

#include "CoreMinimal.h"
#include "WheeledVehiclePawn.h"
#include "InputActionValue.h"
#include "VictoriaVehiclePawn.generated.h"

class UCameraComponent;
class USpringArmComponent;
class UInputAction;
class UInputMappingContext;
class UAudioComponent;
class UPointLightComponent;
class USoundWaveProcedural;
class UChaosWheeledVehicleMovementComponent;
class AVictoriaCharacter;

/**
 * Drivable car with a first-person cockpit camera, a chase camera, and enter/exit support.
 * Make a Blueprint child, assign the car's Skeletal Mesh + Anim Blueprint, and place it in a level.
 */
UCLASS()
class VICTORIA_API AVictoriaVehiclePawn : public AWheeledVehiclePawn
{
	GENERATED_BODY()

public:
	AVictoriaVehiclePawn(const FObjectInitializer& ObjectInitializer);

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
	virtual void NotifyControllerChanged() override;

	UFUNCTION(BlueprintCallable, Category = "Vehicle|Driver")
	bool EnterVehicle(ACharacter* NewDriver);

	UFUNCTION(BlueprintCallable, Category = "Vehicle|Driver")
	void ExitVehicle();

	UFUNCTION(BlueprintPure, Category = "Vehicle|Driver")
	bool HasDriver() const { return Driver != nullptr; }

	UFUNCTION(BlueprintCallable, Category = "Vehicle|Camera")
	void SetCockpitView(bool bEnable);

	UFUNCTION(BlueprintPure, Category = "Vehicle|Camera")
	bool IsCockpitView() const { return bCockpitView; }

	UFUNCTION(BlueprintCallable, Category = "Vehicle")
	void ResetVehicle();

	virtual bool CanBeEntered() const { return !HasDriver(); }

	UFUNCTION(BlueprintCallable, Category = "Vehicle|Police")
	void SetEmergencyEquipment(bool bEnable);

	UFUNCTION(BlueprintPure, Category = "Vehicle|Police")
	bool IsEmergencyEquipmentOn() const { return bEmergencyOn; }

	/** Whether the footbrake or handbrake is being held, for the recorder overlay. */
	bool IsBraking() const;

	UFUNCTION(BlueprintPure, Category = "Vehicle|Telemetry")
	float GetSpeedMph() const;

	UFUNCTION(BlueprintPure, Category = "Vehicle|Telemetry")
	float GetSpeedKph() const;

	UFUNCTION(BlueprintPure, Category = "Vehicle|Telemetry")
	float GetEngineRPM() const;

	UFUNCTION(BlueprintPure, Category = "Vehicle|Telemetry")
	int32 GetCurrentGear() const;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
	TObjectPtr<UCameraComponent> CockpitCamera;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
	TObjectPtr<USpringArmComponent> ChaseSpringArm;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
	TObjectPtr<UCameraComponent> ChaseCamera;

	// Where the driver is placed when leaving the car.
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vehicle|Driver")
	TObjectPtr<USceneComponent> ExitPoint;

	// If the mesh has this socket, the cockpit camera snaps to it at BeginPlay.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera")
	FName CockpitSocketName = TEXT("DriverSeat");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera")
	bool bStartInCockpitView = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera|Look")
	float LookSensitivity = 2.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera|Look")
	float MaxLookYaw = 120.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera|Look")
	float MinLookPitch = -45.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera|Look")
	float MaxLookPitch = 35.0f;

	// Seconds without look input before the view drifts back to straight ahead.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera|Look")
	float RecenterDelay = 1.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera|Look")
	float RecenterSpeed = 4.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera|Speed FOV")
	float CockpitBaseFOV = 100.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera|Speed FOV")
	float CockpitMaxFOV = 106.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera|Speed FOV")
	float MaxFOVSpeedKph = 200.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Appearance")
	FLinearColor PaintColor = FLinearColor(0.62f, 0.63f, 0.64f);

	// Leave empty to use the built-in keyboard/mouse/gamepad bindings.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputMappingContext> DrivingMappingContext;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> ThrottleAction;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> BrakeAction;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> SteeringAction;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> HandbrakeAction;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> LookAction;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> ToggleCameraAction;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> ExitAction;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> ResetAction;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> SirenAction;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Input")
	TObjectPtr<UInputAction> RetryAction;

private:
	void EnsureInputActions();
	void UpdateLook(float DeltaSeconds);

	void Throttle(const FInputActionValue& Value);
	void Brake(const FInputActionValue& Value);
	void Steering(const FInputActionValue& Value);
	void StartHandbrake();
	void StopHandbrake();
	void Look(const FInputActionValue& Value);
	void ToggleCamera();
	void HandleExitInput();
	void ToggleEmergencyEquipment();
	void HandleResetInput();
	void Retry();
	void UpdateEmergencyEquipment();

	// Hidden grille LEDs: a slicktop carries no roof bar.
	UPROPERTY(VisibleAnywhere, Category = "Vehicle|Police")
	TObjectPtr<UPointLightComponent> LeftStrobe;

	UPROPERTY(VisibleAnywhere, Category = "Vehicle|Police")
	TObjectPtr<UPointLightComponent> RightStrobe;

	UPROPERTY(VisibleAnywhere, Category = "Vehicle|Police")
	TObjectPtr<UAudioComponent> SirenAudio;

	UPROPERTY(Transient)
	TObjectPtr<USoundWaveProcedural> SirenWave;

	bool bEmergencyOn = false;
	double SirenPhase = 0.0;
	double SirenSeconds = 0.0;

	UPROPERTY(Transient)
	TObjectPtr<ACharacter> Driver;

	UPROPERTY(Transient)
	TObjectPtr<UChaosWheeledVehicleMovementComponent> ChaosMovement;

	FRotator CockpitBaseRotation = FRotator::ZeroRotator;
	FRotator ChaseBaseRotation = FRotator::ZeroRotator;
	float LookYaw = 0.0f;
	float LookPitch = 0.0f;
	float TimeSinceLook = 0.0f;
	float EnteredTime = -1.0f;
	bool bCockpitView = true;
};
