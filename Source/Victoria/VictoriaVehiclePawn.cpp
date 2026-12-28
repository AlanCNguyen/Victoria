#include "VictoriaVehiclePawn.h"

#include "Animation/AnimInstance.h"
#include "Camera/CameraComponent.h"
#include "ChaosWheeledVehicleMovementComponent.h"
#include "Components/AudioComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "EnhancedInputComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "InputMappingContext.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "VictoriaBodycam.h"
#include "VictoriaCameraFeedSettings.h"
#include "VictoriaCharacter.h"
#include "VictoriaGameMode.h"
#include "VictoriaInput.h"
#include "VictoriaVehicleWheels.h"
#include "Sound/SoundWaveProcedural.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	// Ignore the exit key briefly after entering so the same key press doesn't kick the driver out.
	constexpr float ExitInputGuardSeconds = 0.4f;
	constexpr float CmPerSecToKph = 0.036f;
	constexpr float KphToMph = 0.621371f;
	constexpr int32 SirenSampleRate = 22050;
}

AVictoriaVehiclePawn::AVictoriaVehiclePawn(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	PrimaryActorTick.bCanEverTick = true;

	static ConstructorHelpers::FObjectFinder<USkeletalMesh> CarMesh(TEXT("/Game/Vehicles/SportsCar/SKM_SportsCar.SKM_SportsCar"));
	static ConstructorHelpers::FClassFinder<UAnimInstance> CarAnim(TEXT("/Game/Vehicles/SportsCar/ABP_SportsCar"));
	GetMesh()->SetSkeletalMeshAsset(CarMesh.Object);
	GetMesh()->SetAnimInstanceClass(CarAnim.Class);
	GetMesh()->SetSimulatePhysics(true);
	GetMesh()->SetCollisionProfileName(FName("Vehicle"));

	// The skeletal mesh is only the physics rig; the visible body and wheels are static meshes on top of it.
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BodyMesh(TEXT("/Game/Vehicles/SportsCar/SM_CruiserBody.SM_CruiserBody"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> GlassMesh(TEXT("/Game/Vehicles/SportsCar/SM_SportsCar_Glass.SM_SportsCar_Glass"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> WheelMesh(TEXT("/Game/Vehicles/SportsCar/SM_SportsCar_Wheel.SM_SportsCar_Wheel"));

	auto MakePart = [this](FName Name, UStaticMesh* PartMesh, FName Bone, float Yaw, float BoneRoll)
	{
		UStaticMeshComponent* Part = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		Part->SetupAttachment(GetMesh(), Bone);
		Part->SetStaticMesh(PartMesh);
		Part->SetRelativeRotation(FRotator(0.0f, 0.0f, BoneRoll).Quaternion().Inverse() * FRotator(0.0f, Yaw, 0.0f).Quaternion());
		Part->SetCollisionProfileName(FName("NoCollision"));
		// MapStandards §9 machine-vision tag: class 2, vehicle.
		Part->SetRenderCustomDepth(true);
		Part->SetCustomDepthStencilValue(static_cast<int32>(EVictoriaStencilClass::Vehicle));
	};
	MakePart(TEXT("Body"), BodyMesh.Object, NAME_None, 0.0f, 0.0f);
	MakePart(TEXT("Glass"), GlassMesh.Object, NAME_None, 0.0f, 0.0f);
	MakePart(TEXT("WheelFL"), WheelMesh.Object, TEXT("Phys_Wheel_FL"), 180.0f, 90.0f);
	MakePart(TEXT("WheelFR"), WheelMesh.Object, TEXT("Phys_Wheel_FR"), 0.0f, -90.0f);
	MakePart(TEXT("WheelBL"), WheelMesh.Object, TEXT("Phys_Wheel_BL"), 180.0f, 90.0f);
	MakePart(TEXT("WheelBR"), WheelMesh.Object, TEXT("Phys_Wheel_BR"), 0.0f, -90.0f);

	CockpitCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("CockpitCamera"));
	CockpitCamera->SetupAttachment(GetMesh());
	CockpitCamera->SetRelativeLocation(FVector(30.0f, 0.0f, 148.0f));
	CockpitCamera->SetRelativeRotation(FRotator(1.0f, 0.0f, 0.0f));
	CockpitCamera->bUsePawnControlRotation = false;
	CockpitCamera->SetFieldOfView(CockpitBaseFOV);

	VictoriaBodycam::ApplyLook(CockpitCamera);

	// Flat black trim: the two hood fittings that show at the bottom of an in-car video, then a push bumper and antennas.
	static ConstructorHelpers::FObjectFinder<UStaticMesh> TrimMesh(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> TrimMaterial(TEXT("/Engine/EngineDebugMaterials/BlackUnlitMaterial.BlackUnlitMaterial"));
	auto MakeTrim = [this](FName Name, const FVector& Location, const FVector& SizeCm)
	{
		UStaticMeshComponent* Trim = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		Trim->SetupAttachment(GetMesh());
		Trim->SetStaticMesh(TrimMesh.Object);
		Trim->SetMaterial(0, TrimMaterial.Object);
		Trim->SetRelativeLocation(Location);
		Trim->SetRelativeScale3D(SizeCm / 100.0);
		Trim->SetCollisionProfileName(FName("NoCollision"));
	};
	MakeTrim(TEXT("LeftFitting"), FVector(160.0f, -52.0f, 90.0f), FVector(7.0f, 9.0f, 6.0f));
	MakeTrim(TEXT("RightFitting"), FVector(160.0f, 52.0f, 90.0f), FVector(7.0f, 9.0f, 6.0f));
	MakeTrim(TEXT("PushBarLeft"), FVector(251.0f, -38.0f, 19.0f), FVector(7.0f, 8.0f, 22.0f));
	MakeTrim(TEXT("PushBarRight"), FVector(251.0f, 38.0f, 19.0f), FVector(7.0f, 8.0f, 22.0f));
	MakeTrim(TEXT("PushBarUpper"), FVector(255.0f, 0.0f, 26.0f), FVector(5.0f, 118.0f, 5.0f));
	MakeTrim(TEXT("PushBarLower"), FVector(255.0f, 0.0f, 13.0f), FVector(5.0f, 118.0f, 5.0f));
	MakeTrim(TEXT("WhipAntenna"), FVector(-188.0f, 52.0f, 112.0f), FVector(1.2f, 1.2f, 80.0f));
	MakeTrim(TEXT("RoofAntenna"), FVector(-45.0f, 0.0f, 125.0f), FVector(9.0f, 4.0f, 7.0f));

	auto MakeStrobe = [this](const TCHAR* Name, float Y)
	{
		UPointLightComponent* Strobe = CreateDefaultSubobject<UPointLightComponent>(Name);
		Strobe->SetupAttachment(GetMesh());
		Strobe->SetRelativeLocation(FVector(290.0f, Y, 32.0f));
		Strobe->IntensityUnits = ELightUnits::Candelas;
		Strobe->Intensity = 35.0f;
		Strobe->AttenuationRadius = 2500.0f;
		Strobe->LightColor = FColor(20, 60, 255);
		Strobe->CastShadows = false;
		Strobe->SetVisibility(false);
		return Strobe;
	};
	LeftStrobe = MakeStrobe(TEXT("LeftStrobe"), -55.0f);
	RightStrobe = MakeStrobe(TEXT("RightStrobe"), 55.0f);

	// Unseen light bar over the roof, so each flash also washes across the hood in front of the driver.
	auto MakeRoofStrobe = [this](const TCHAR* Name, UPointLightComponent* Front, const FColor& Color)
	{
		UPointLightComponent* Strobe = CreateDefaultSubobject<UPointLightComponent>(Name);
		Strobe->SetupAttachment(Front);
		Strobe->SetRelativeLocation(FVector(-230.0f, 0.0f, 145.0f));
		Strobe->IntensityUnits = ELightUnits::Candelas;
		Strobe->Intensity = 4.0f;
		Strobe->AttenuationRadius = 1200.0f;
		Strobe->LightColor = Color;
		Strobe->CastShadows = false;
		Strobe->SetVisibility(false);
	};
	MakeRoofStrobe(TEXT("LeftRoofStrobe"), LeftStrobe, FColor(20, 60, 255));
	MakeRoofStrobe(TEXT("RightRoofStrobe"), RightStrobe, FColor(255, 25, 20));

	SirenAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("SirenAudio"));
	SirenAudio->SetupAttachment(GetMesh());
	SirenAudio->bAutoActivate = false;

	ChaseSpringArm = CreateDefaultSubobject<USpringArmComponent>(TEXT("ChaseSpringArm"));
	ChaseSpringArm->SetupAttachment(GetMesh());
	ChaseSpringArm->SetRelativeLocation(FVector(0.0f, 0.0f, 75.0f));
	ChaseSpringArm->TargetArmLength = 650.0f;
	ChaseSpringArm->SocketOffset.Z = 150.0f;
	ChaseSpringArm->bDoCollisionTest = false;
	ChaseSpringArm->bInheritPitch = false;
	ChaseSpringArm->bInheritRoll = false;
	ChaseSpringArm->bEnableCameraRotationLag = true;
	ChaseSpringArm->CameraRotationLagSpeed = 2.0f;
	ChaseSpringArm->CameraLagMaxDistance = 50.0f;

	ChaseCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("ChaseCamera"));
	ChaseCamera->SetupAttachment(ChaseSpringArm);
	ChaseCamera->bUsePawnControlRotation = false;

	ExitPoint = CreateDefaultSubobject<USceneComponent>(TEXT("ExitPoint"));
	ExitPoint->SetupAttachment(GetMesh());
	ExitPoint->SetRelativeLocation(FVector(0.0f, -180.0f, 60.0f));

	// Defaults match the Vehicle template's sports car (SKM_SportsCar). Tweak in the Blueprint child.
	ChaosMovement = CastChecked<UChaosWheeledVehicleMovementComponent>(GetVehicleMovementComponent());
	// Keep processing inputs while unpossessed so the zero throttle + handbrake set on exit take effect.
	ChaosMovement->SetRequiresControllerForInputs(false);
	ChaosMovement->ChassisHeight = 144.0f;
	ChaosMovement->DragCoefficient = 0.31f;

	ChaosMovement->WheelSetups.SetNum(4);
	ChaosMovement->WheelSetups[0].WheelClass = UVictoriaWheelFront::StaticClass();
	ChaosMovement->WheelSetups[0].BoneName = FName("Phys_Wheel_FL");
	ChaosMovement->WheelSetups[1].WheelClass = UVictoriaWheelFront::StaticClass();
	ChaosMovement->WheelSetups[1].BoneName = FName("Phys_Wheel_FR");
	ChaosMovement->WheelSetups[2].WheelClass = UVictoriaWheelRear::StaticClass();
	ChaosMovement->WheelSetups[2].BoneName = FName("Phys_Wheel_BL");
	ChaosMovement->WheelSetups[3].WheelClass = UVictoriaWheelRear::StaticClass();
	ChaosMovement->WheelSetups[3].BoneName = FName("Phys_Wheel_BR");

	ChaosMovement->EngineSetup.MaxTorque = 750.0f;
	ChaosMovement->EngineSetup.MaxRPM = 7000.0f;
	ChaosMovement->EngineSetup.EngineIdleRPM = 900.0f;
	ChaosMovement->EngineSetup.TorqueCurve.GetRichCurve()->Reset();
	ChaosMovement->EngineSetup.TorqueCurve.GetRichCurve()->AddKey(0.0f, 400.0f);
	ChaosMovement->EngineSetup.TorqueCurve.GetRichCurve()->AddKey(1890.0f, 500.0f);
	ChaosMovement->EngineSetup.TorqueCurve.GetRichCurve()->AddKey(5730.0f, 400.0f);

	ChaosMovement->TransmissionSetup.bUseAutomaticGears = true;
	ChaosMovement->TransmissionSetup.bUseAutoReverse = true;

	ChaosMovement->DifferentialSetup.DifferentialType = EVehicleDifferential::RearWheelDrive;

	// Handling values from the Vehicle template's sports car.
	ChaosMovement->bLegacyWheelFrictionPosition = true;
	ChaosMovement->EngineSetup.EngineBrakeEffect = 0.2f;
	ChaosMovement->EngineSetup.EngineRevUpMOI = 5.0f;
	ChaosMovement->EngineSetup.EngineRevDownRate = 600.0f;
	ChaosMovement->TransmissionSetup.FinalRatio = 2.81f;
	ChaosMovement->TransmissionSetup.ChangeUpRPM = 6000.0f;
	ChaosMovement->TransmissionSetup.ChangeDownRPM = 2000.0f;
	ChaosMovement->TransmissionSetup.GearChangeTime = 0.2f;
	ChaosMovement->TransmissionSetup.TransmissionEfficiency = 0.9f;
	ChaosMovement->TransmissionSetup.ForwardGearRatios = {4.25f, 2.52f, 1.66f, 1.22f, 1.0f};
	ChaosMovement->TransmissionSetup.ReverseGearRatios = {4.04f};
	ChaosMovement->SteeringSetup.SteeringType = ESteeringType::Ackermann;
	ChaosMovement->SteeringSetup.AngleRatio = 0.7f;
}

void AVictoriaVehiclePawn::BeginPlay()
{
	Super::BeginPlay();

	if (GetMesh()->DoesSocketExist(CockpitSocketName))
	{
		CockpitCamera->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, CockpitSocketName);
	}

	CockpitBaseRotation = CockpitCamera->GetRelativeRotation();
	ChaseBaseRotation = ChaseSpringArm->GetRelativeRotation();
	SetCockpitView(bStartInCockpitView);

	// Tint every slot; materials without the paint parameter ignore it.
	TInlineComponentArray<UStaticMeshComponent*> Parts(this);
	for (UStaticMeshComponent* Part : Parts)
	{
		for (int32 Slot = 0; Slot < Part->GetNumMaterials(); ++Slot)
		{
			if (UMaterialInstanceDynamic* Paint = Part->CreateAndSetMaterialInstanceDynamic(Slot))
			{
				Paint->SetVectorParameterValue(TEXT("Paint Tint"), PaintColor);
			}
		}
	}

	// Parked until someone gets in.
	ChaosMovement->SetHandbrakeInput(true);
}

void AVictoriaVehiclePawn::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UpdateLook(DeltaSeconds);
	UpdateEmergencyEquipment();
}

void AVictoriaVehiclePawn::NotifyControllerChanged()
{
	Super::NotifyControllerChanged();
	EnsureInputActions();
	VictoriaInput::ApplyMappingContext(this, DrivingMappingContext);
}

void AVictoriaVehiclePawn::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	EnsureInputActions();

	UEnhancedInputComponent* Input = Cast<UEnhancedInputComponent>(PlayerInputComponent);
	if (!Input)
	{
		return;
	}

	Input->BindAction(ThrottleAction, ETriggerEvent::Triggered, this, &ThisClass::Throttle);
	Input->BindAction(ThrottleAction, ETriggerEvent::Completed, this, &ThisClass::Throttle);
	Input->BindAction(BrakeAction, ETriggerEvent::Triggered, this, &ThisClass::Brake);
	Input->BindAction(BrakeAction, ETriggerEvent::Completed, this, &ThisClass::Brake);
	Input->BindAction(SteeringAction, ETriggerEvent::Triggered, this, &ThisClass::Steering);
	Input->BindAction(SteeringAction, ETriggerEvent::Completed, this, &ThisClass::Steering);
	Input->BindAction(HandbrakeAction, ETriggerEvent::Started, this, &ThisClass::StartHandbrake);
	Input->BindAction(HandbrakeAction, ETriggerEvent::Completed, this, &ThisClass::StopHandbrake);
	Input->BindAction(LookAction, ETriggerEvent::Triggered, this, &ThisClass::Look);
	Input->BindAction(ToggleCameraAction, ETriggerEvent::Started, this, &ThisClass::ToggleCamera);
	Input->BindAction(ExitAction, ETriggerEvent::Started, this, &ThisClass::HandleExitInput);
	Input->BindAction(ResetAction, ETriggerEvent::Started, this, &ThisClass::HandleResetInput);
	Input->BindAction(SirenAction, ETriggerEvent::Started, this, &ThisClass::ToggleEmergencyEquipment);
	Input->BindAction(RetryAction, ETriggerEvent::Started, this, &ThisClass::Retry);
}

void AVictoriaVehiclePawn::EnsureInputActions()
{
	using namespace VictoriaInput;

	const bool bBuildDefaultContext = DrivingMappingContext == nullptr;

	auto Ensure = [this](TObjectPtr<UInputAction>& Action, const TCHAR* Name, EInputActionValueType Type)
	{
		if (!Action)
		{
			Action = MakeAction(this, FName(Name), Type);
		}
	};

	Ensure(ThrottleAction, TEXT("IA_Throttle"), EInputActionValueType::Axis1D);
	Ensure(BrakeAction, TEXT("IA_Brake"), EInputActionValueType::Axis1D);
	Ensure(SteeringAction, TEXT("IA_Steering"), EInputActionValueType::Axis1D);
	Ensure(HandbrakeAction, TEXT("IA_Handbrake"), EInputActionValueType::Boolean);
	Ensure(LookAction, TEXT("IA_VehicleLook"), EInputActionValueType::Axis2D);
	Ensure(ToggleCameraAction, TEXT("IA_ToggleCamera"), EInputActionValueType::Boolean);
	Ensure(ExitAction, TEXT("IA_ExitVehicle"), EInputActionValueType::Boolean);
	Ensure(ResetAction, TEXT("IA_ResetVehicle"), EInputActionValueType::Boolean);
	Ensure(SirenAction, TEXT("IA_Siren"), EInputActionValueType::Boolean);
	Ensure(RetryAction, TEXT("IA_VehicleRetry"), EInputActionValueType::Boolean);

	if (!bBuildDefaultContext)
	{
		return;
	}

	DrivingMappingContext = NewObject<UInputMappingContext>(this, TEXT("IMC_Driving_Default"));
	UInputMappingContext* Ctx = DrivingMappingContext;

	MapKey(Ctx, ThrottleAction, EKeys::W);
	MapKey(Ctx, ThrottleAction, EKeys::Gamepad_RightTriggerAxis);
	MapKey(Ctx, BrakeAction, EKeys::S);
	MapKey(Ctx, BrakeAction, EKeys::Gamepad_LeftTriggerAxis);
	MapKey(Ctx, SteeringAction, EKeys::D);
	MapKey(Ctx, SteeringAction, EKeys::A, /*bNegate*/ true);
	MapKey(Ctx, SteeringAction, EKeys::Gamepad_LeftX);
	MapKey(Ctx, HandbrakeAction, EKeys::SpaceBar);
	MapKey(Ctx, HandbrakeAction, EKeys::Gamepad_FaceButton_Bottom);
	MapKey(Ctx, LookAction, EKeys::Mouse2D, false, false, /*bNegateYOnly*/ true);
	MapKey(Ctx, ToggleCameraAction, EKeys::C);
	MapKey(Ctx, ToggleCameraAction, EKeys::Gamepad_FaceButton_Top);
	MapKey(Ctx, ExitAction, EKeys::E);
	MapKey(Ctx, ExitAction, EKeys::Gamepad_FaceButton_Left);
	MapKey(Ctx, ResetAction, EKeys::R);
	MapKey(Ctx, ResetAction, EKeys::Gamepad_Special_Left);
	MapKey(Ctx, SirenAction, EKeys::Q);
	MapKey(Ctx, SirenAction, EKeys::Gamepad_DPad_Up);
	MapKey(Ctx, RetryAction, EKeys::Enter);
	MapKey(Ctx, RetryAction, EKeys::Gamepad_Special_Right);
}

bool AVictoriaVehiclePawn::EnterVehicle(ACharacter* NewDriver)
{
	if (!NewDriver || !CanBeEntered())
	{
		return false;
	}

	AController* DriverController = NewDriver->GetController();
	if (!DriverController)
	{
		return false;
	}

	Driver = NewDriver;

	// Park the driver inside the vehicle: works for any character, not just AVictoriaCharacter.
	if (UCharacterMovementComponent* Move = NewDriver->GetCharacterMovement())
	{
		Move->StopMovementImmediately();
		Move->DisableMovement();
	}
	NewDriver->SetActorEnableCollision(false);
	NewDriver->SetActorHiddenInGame(true);
	NewDriver->AttachToActor(this, FAttachmentTransformRules::SnapToTargetNotIncludingScale);

	DriverController->Possess(this);

	EnteredTime = GetWorld()->GetTimeSeconds();
	LookYaw = 0.0f;
	LookPitch = 0.0f;
	SetCockpitView(bStartInCockpitView);
	ChaosMovement->SetHandbrakeInput(false);
	return true;
}

void AVictoriaVehiclePawn::ExitVehicle()
{
	if (!Driver)
	{
		return;
	}

	ChaosMovement->SetThrottleInput(0.0f);
	ChaosMovement->SetBrakeInput(0.0f);
	ChaosMovement->SetSteeringInput(0.0f);
	ChaosMovement->SetHandbrakeInput(true);

	// FindTeleportSpot ignores actors with collision disabled, so restore it before testing the exit spot.
	Driver->SetActorEnableCollision(true);

	const FRotator ExitRotation(0.0f, GetActorRotation().Yaw, 0.0f);
	FVector ExitLocation = ExitPoint->GetComponentLocation();
	if (!GetWorld()->FindTeleportSpot(Driver, ExitLocation, ExitRotation))
	{
		// Door side is blocked: drop the driver on the roof instead.
		ExitLocation = GetActorLocation() + FVector(0.0f, 0.0f, 250.0f);
	}

	AController* DriverController = GetController();
	ACharacter* OldDriver = Driver;
	Driver = nullptr;

	OldDriver->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	OldDriver->SetActorLocationAndRotation(ExitLocation, ExitRotation, false, nullptr, ETeleportType::TeleportPhysics);
	OldDriver->SetActorEnableCollision(true);
	OldDriver->SetActorHiddenInGame(false);
	if (UCharacterMovementComponent* Move = OldDriver->GetCharacterMovement())
	{
		Move->SetMovementMode(MOVE_Walking);
	}

	if (DriverController)
	{
		DriverController->Possess(OldDriver);
		DriverController->SetControlRotation(ExitRotation);
	}
}

void AVictoriaVehiclePawn::SetCockpitView(bool bEnable)
{
	bCockpitView = bEnable;
	CockpitCamera->SetActive(bEnable);
	ChaseCamera->SetActive(!bEnable);
}

void AVictoriaVehiclePawn::ResetVehicle()
{
	const FVector ResetLocation = GetActorLocation() + FVector(0.0f, 0.0f, 50.0f);
	const FRotator ResetRotation(0.0f, GetActorRotation().Yaw, 0.0f);

	SetActorTransform(FTransform(ResetRotation, ResetLocation, FVector::OneVector), false, nullptr, ETeleportType::TeleportPhysics);
	GetMesh()->SetPhysicsAngularVelocityInDegrees(FVector::ZeroVector);
	GetMesh()->SetPhysicsLinearVelocity(FVector::ZeroVector);
}

float AVictoriaVehiclePawn::GetSpeedKph() const
{
	return ChaosMovement ? ChaosMovement->GetForwardSpeed() * CmPerSecToKph : 0.0f;
}

float AVictoriaVehiclePawn::GetEngineRPM() const
{
	return ChaosMovement ? ChaosMovement->GetEngineRotationSpeed() : 0.0f;
}

int32 AVictoriaVehiclePawn::GetCurrentGear() const
{
	return ChaosMovement ? ChaosMovement->GetCurrentGear() : 0;
}

void AVictoriaVehiclePawn::UpdateLook(float DeltaSeconds)
{
	TimeSinceLook += DeltaSeconds;
	if (TimeSinceLook > RecenterDelay)
	{
		LookYaw = FMath::FInterpTo(LookYaw, 0.0f, DeltaSeconds, RecenterSpeed);
		LookPitch = FMath::FInterpTo(LookPitch, 0.0f, DeltaSeconds, RecenterSpeed);
	}

	const FRotator LookOffset(LookPitch, LookYaw, 0.0f);
	if (bCockpitView)
	{
		// Road bumps: smooth noise that grows with speed.
		const float Time = GetWorld()->GetTimeSeconds();
		const float Bump = FMath::Clamp(FMath::Abs(GetSpeedKph()) / 90.0f, 0.0f, 1.0f);
		const FRotator Shake(Bump * 0.35f * FMath::PerlinNoise1D(Time * 11.0f), Bump * 0.1f * FMath::PerlinNoise1D(Time * 7.0f + 31.0f),
			Bump * 0.3f * FMath::PerlinNoise1D(Time * 5.0f + 67.0f));
		CockpitCamera->SetRelativeRotation(CockpitBaseRotation + LookOffset + Shake);

		const float SpeedAlpha = FMath::Clamp(FMath::Abs(GetSpeedKph()) / MaxFOVSpeedKph, 0.0f, 1.0f);
		CockpitCamera->SetFieldOfView(FMath::Lerp(CockpitBaseFOV, CockpitMaxFOV, SpeedAlpha));
	}
	else
	{
		ChaseSpringArm->SetRelativeRotation(ChaseBaseRotation + FRotator(0.0f, LookYaw, 0.0f));
	}
}

void AVictoriaVehiclePawn::Throttle(const FInputActionValue& Value)
{
	ChaosMovement->SetThrottleInput(Value.Get<float>());
}

void AVictoriaVehiclePawn::Brake(const FInputActionValue& Value)
{
	ChaosMovement->SetBrakeInput(Value.Get<float>());
}

bool AVictoriaVehiclePawn::IsBraking() const
{
	return ChaosMovement->GetBrakeInput() > 0.1f || ChaosMovement->GetHandbrakeInput();
}

void AVictoriaVehiclePawn::Steering(const FInputActionValue& Value)
{
	// Keys are all or nothing, so ease off the lock as speed builds to keep the car from swapping ends.
	const float Lock = FMath::GetMappedRangeValueClamped(FVector2f(20.0f, 90.0f), FVector2f(1.0f, 0.35f), FMath::Abs(GetSpeedMph()));
	ChaosMovement->SetSteeringInput(Value.Get<float>() * Lock);
}

void AVictoriaVehiclePawn::StartHandbrake()
{
	ChaosMovement->SetHandbrakeInput(true);
}

void AVictoriaVehiclePawn::StopHandbrake()
{
	ChaosMovement->SetHandbrakeInput(false);
}

void AVictoriaVehiclePawn::Look(const FInputActionValue& Value)
{
	const FVector2D Axis = Value.Get<FVector2D>();
	LookYaw = FMath::Clamp(LookYaw + Axis.X * LookSensitivity, -MaxLookYaw, MaxLookYaw);
	LookPitch = FMath::Clamp(LookPitch - Axis.Y * LookSensitivity, MinLookPitch, MaxLookPitch);
	TimeSinceLook = 0.0f;
}

void AVictoriaVehiclePawn::ToggleCamera()
{
	SetCockpitView(!bCockpitView);
}

void AVictoriaVehiclePawn::HandleExitInput()
{
	if (GetWorld()->GetTimeSeconds() - EnteredTime < ExitInputGuardSeconds)
	{
		return;
	}
	ExitVehicle();
}

float AVictoriaVehiclePawn::GetSpeedMph() const
{
	return GetSpeedKph() * KphToMph;
}

void AVictoriaVehiclePawn::SetEmergencyEquipment(bool bEnable)
{
	bEmergencyOn = bEnable;
	if (!bEnable)
	{
		LeftStrobe->SetVisibility(false, true);
		RightStrobe->SetVisibility(false, true);
		SirenAudio->Stop();
		return;
	}

	SirenWave = NewObject<USoundWaveProcedural>(this);
	SirenWave->SetSampleRate(SirenSampleRate);
	SirenWave->NumChannels = 1;
	SirenWave->Duration = INDEFINITELY_LOOPING_DURATION;
	SirenWave->bLooping = false;
	SirenAudio->SetSound(SirenWave);
	SirenAudio->Play();
}

void AVictoriaVehiclePawn::UpdateEmergencyEquipment()
{
	if (!bEmergencyOn)
	{
		return;
	}

	// Alternate sides twice a second, double-pulsing each.
	const int32 Step = FMath::FloorToInt32(GetWorld()->GetTimeSeconds() * 16.0f) % 8;
	LeftStrobe->SetVisibility(Step == 0 || Step == 2, true);
	RightStrobe->SetVisibility(Step == 4 || Step == 6, true);

	// Keep about a fifth of a second of wail queued.
	constexpr int32 ChunkSamples = SirenSampleRate / 20;
	while (SirenWave->GetAvailableAudioByteCount() < ChunkSamples * 4 * static_cast<int32>(sizeof(int16)))
	{
		TArray<int16> Samples;
		Samples.SetNumUninitialized(ChunkSamples);
		for (int16& Sample : Samples)
		{
			SirenSeconds += 1.0 / SirenSampleRate;
			const double Sweep = 0.5 - 0.5 * FMath::Cos(SirenSeconds * UE_DOUBLE_TWO_PI / 3.0);
			SirenPhase = FMath::Fmod(SirenPhase + (600.0 + 800.0 * Sweep) / SirenSampleRate, 1.0);
			Sample = static_cast<int16>(FMath::Clamp(FMath::Sin(SirenPhase * UE_DOUBLE_TWO_PI) * 3.0, -1.0, 1.0) * 3500.0);
		}
		SirenWave->QueueAudio(reinterpret_cast<const uint8*>(Samples.GetData()), Samples.Num() * sizeof(int16));
	}
}

void AVictoriaVehiclePawn::ToggleEmergencyEquipment()
{
	SetEmergencyEquipment(!bEmergencyOn);
}

void AVictoriaVehiclePawn::HandleResetInput()
{
	const AVictoriaGameMode* GameMode = GetWorld()->GetAuthGameMode<AVictoriaGameMode>();
	if (GameMode && GameMode->IsPursuitOver())
	{
		Retry();
		return;
	}
	ResetVehicle();
}

void AVictoriaVehiclePawn::Retry()
{
	if (AVictoriaGameMode* GameMode = GetWorld()->GetAuthGameMode<AVictoriaGameMode>())
	{
		if (GameMode->IsPursuitOver())
		{
			GameMode->Retry();
		}
	}
}
