#include "VictoriaCharacter.h"

#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "EngineUtils.h"
#include "EnhancedInputComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "InputMappingContext.h"
#include "VictoriaBodycam.h"
#include "VictoriaHealthComponent.h"
#include "VictoriaMovementSettings.h"
#include "VictoriaGameMode.h"
#include "VictoriaInput.h"
#include "VictoriaVehiclePawn.h"

namespace
{
	// Ignore the interact key briefly after exiting so the same key press doesn't re-enter.
	constexpr float EnterInputGuardSeconds = 0.4f;

	// Canonical tuning asset; the MovementSettings property overrides this.
	const TCHAR* DefaultMovementSettingsPath = TEXT("/Game/Player/DA_PlayerMovement.DA_PlayerMovement");
}

AVictoriaCharacter::AVictoriaCharacter()
{
	GetCapsuleComponent()->InitCapsuleSize(42.0f, 96.0f);

	bUseControllerRotationPitch = false;
	bUseControllerRotationYaw = true;
	bUseControllerRotationRoll = false;

	FirstPersonCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FirstPersonCamera"));
	FirstPersonCamera->SetupAttachment(GetCapsuleComponent());
	FirstPersonCamera->SetRelativeLocation(FVector(0.0f, 0.0f, 64.0f));
	FirstPersonCamera->bUsePawnControlRotation = true;
	FirstPersonCamera->SetFieldOfView(100.0f);
	VictoriaBodycam::ApplyLook(FirstPersonCamera);

	HealthComponent = CreateDefaultSubobject<UVictoriaHealthComponent>(TEXT("AC_Health"));

	GetCharacterMovement()->MaxWalkSpeed = WalkSpeed;
}

void AVictoriaCharacter::BeginPlay()
{
	Super::BeginPlay();
	ApplyMovementSettings();
}

void AVictoriaCharacter::ApplyMovementSettings()
{
	if (!MovementSettings)
	{
		MovementSettings = LoadObject<UVictoriaMovementSettings>(nullptr, DefaultMovementSettingsPath);
	}
	if (!MovementSettings)
	{
		return;
	}
	const UVictoriaMovementSettings* S = MovementSettings;

	GetCapsuleComponent()->SetCapsuleSize(S->CapsuleRadius, S->CapsuleHalfHeight);
	FirstPersonCamera->SetRelativeLocation(FVector(0.0f, 0.0f, S->StandingEyeHeight - S->CapsuleHalfHeight));
	FirstPersonCamera->SetFieldOfView(S->DefaultFOV);

	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->MaxWalkSpeed = GetWalkSpeed();
	Move->MaxStepHeight = S->MaxStepHeight;
	Move->SetWalkableFloorAngle(S->MaxWalkableSlopeDeg);
	Move->AirControl = S->AirControlFraction;
}

float AVictoriaCharacter::GetWalkSpeed() const
{
	return MovementSettings ? MovementSettings->WalkSpeed : WalkSpeed;
}

float AVictoriaCharacter::GetSprintSpeed() const
{
	return MovementSettings ? MovementSettings->SprintSpeed : SprintSpeed;
}

void AVictoriaCharacter::NotifyControllerChanged()
{
	Super::NotifyControllerChanged();
	EnsureInputActions();
	VictoriaInput::ApplyMappingContext(this, OnFootMappingContext);
}

void AVictoriaCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	EnsureInputActions();

	UEnhancedInputComponent* Input = Cast<UEnhancedInputComponent>(PlayerInputComponent);
	if (!Input)
	{
		return;
	}

	Input->BindAction(MoveAction, ETriggerEvent::Triggered, this, &ThisClass::Move);
	Input->BindAction(LookAction, ETriggerEvent::Triggered, this, &ThisClass::Look);
	Input->BindAction(JumpAction, ETriggerEvent::Started, this, &ACharacter::Jump);
	Input->BindAction(JumpAction, ETriggerEvent::Completed, this, &ACharacter::StopJumping);
	Input->BindAction(SprintAction, ETriggerEvent::Started, this, &ThisClass::StartSprint);
	Input->BindAction(SprintAction, ETriggerEvent::Completed, this, &ThisClass::StopSprint);
	Input->BindAction(InteractAction, ETriggerEvent::Started, this, &ThisClass::Interact);
	Input->BindAction(RetryAction, ETriggerEvent::Started, this, &ThisClass::Retry);
}

void AVictoriaCharacter::EnsureInputActions()
{
	using namespace VictoriaInput;

	const bool bBuildDefaultContext = OnFootMappingContext == nullptr;

	auto Ensure = [this](TObjectPtr<UInputAction>& Action, const TCHAR* Name, EInputActionValueType Type)
	{
		if (!Action)
		{
			Action = MakeAction(this, FName(Name), Type);
		}
	};

	Ensure(MoveAction, TEXT("IA_Move"), EInputActionValueType::Axis2D);
	Ensure(LookAction, TEXT("IA_Look"), EInputActionValueType::Axis2D);
	Ensure(JumpAction, TEXT("IA_Jump"), EInputActionValueType::Boolean);
	Ensure(SprintAction, TEXT("IA_Sprint"), EInputActionValueType::Boolean);
	Ensure(InteractAction, TEXT("IA_Interact"), EInputActionValueType::Boolean);
	Ensure(RetryAction, TEXT("IA_Retry"), EInputActionValueType::Boolean);

	if (!bBuildDefaultContext)
	{
		return;
	}

	OnFootMappingContext = NewObject<UInputMappingContext>(this, TEXT("IMC_OnFoot_Default"));
	UInputMappingContext* Ctx = OnFootMappingContext;

	// WASD -> 2D axis (X = right, Y = forward), same modifiers as the UE first-person template.
	MapKey(Ctx, MoveAction, EKeys::W, false, /*bSwizzleYX*/ true);
	MapKey(Ctx, MoveAction, EKeys::S, /*bNegate*/ true, /*bSwizzleYX*/ true);
	MapKey(Ctx, MoveAction, EKeys::D);
	MapKey(Ctx, MoveAction, EKeys::A, /*bNegate*/ true);
	MapKey(Ctx, LookAction, EKeys::Mouse2D, false, false, /*bNegateYOnly*/ true);
	MapKey(Ctx, JumpAction, EKeys::SpaceBar);
	MapKey(Ctx, SprintAction, EKeys::LeftShift);
	MapKey(Ctx, InteractAction, EKeys::E);
	MapKey(Ctx, RetryAction, EKeys::Enter);
	MapKey(Ctx, RetryAction, EKeys::Gamepad_Special_Right);
	MapKey(Ctx, RetryAction, EKeys::R);
	MapKey(Ctx, MoveAction, EKeys::Gamepad_LeftY, false, /*bSwizzleYX*/ true);
	MapKey(Ctx, MoveAction, EKeys::Gamepad_LeftX);
	MapKey(Ctx, InteractAction, EKeys::Gamepad_FaceButton_Left);
}

AVictoriaVehiclePawn* AVictoriaCharacter::FindVehicleToEnter() const
{
	AVictoriaVehiclePawn* Best = nullptr;
	float BestDistSq = FMath::Square(InteractRange);

	for (TActorIterator<AVictoriaVehiclePawn> It(GetWorld()); It; ++It)
	{
		if (!It->CanBeEntered())
		{
			continue;
		}

		const float DistSq = FVector::DistSquared(It->GetActorLocation(), GetActorLocation());
		if (DistSq <= BestDistSq)
		{
			BestDistSq = DistSq;
			Best = *It;
		}
	}
	return Best;
}

void AVictoriaCharacter::OnEnteredVehicle(AVictoriaVehiclePawn* Vehicle)
{
	CurrentVehicle = Vehicle;
	StopSprint();

	GetCharacterMovement()->StopMovementImmediately();
	GetCharacterMovement()->DisableMovement();
	SetActorEnableCollision(false);
	SetActorHiddenInGame(true);
	AttachToActor(Vehicle, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
}

void AVictoriaCharacter::OnExitedVehicle(const FVector& Location, const FRotator& Rotation)
{
	DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	SetActorLocationAndRotation(Location, FRotator(0.0f, Rotation.Yaw, 0.0f), false, nullptr, ETeleportType::TeleportPhysics);
	SetActorEnableCollision(true);
	SetActorHiddenInGame(false);
	GetCharacterMovement()->SetMovementMode(MOVE_Walking);

	CurrentVehicle = nullptr;
	ExitedTime = GetWorld()->GetTimeSeconds();
}

void AVictoriaCharacter::Move(const FInputActionValue& Value)
{
	const FVector2D Axis = Value.Get<FVector2D>();
	AddMovementInput(GetActorForwardVector(), Axis.Y);
	AddMovementInput(GetActorRightVector(), Axis.X);
}

void AVictoriaCharacter::Look(const FInputActionValue& Value)
{
	const FVector2D Axis = Value.Get<FVector2D>();
	AddControllerYawInput(Axis.X);
	AddControllerPitchInput(Axis.Y);
}

void AVictoriaCharacter::StartSprint()
{
	GetCharacterMovement()->MaxWalkSpeed = GetSprintSpeed();
}

void AVictoriaCharacter::StopSprint()
{
	GetCharacterMovement()->MaxWalkSpeed = GetWalkSpeed();
}

void AVictoriaCharacter::Retry()
{
	AVictoriaGameMode* GameMode = GetWorld()->GetAuthGameMode<AVictoriaGameMode>();
	if (GameMode && GameMode->IsPursuitOver())
	{
		GameMode->Retry();
	}
}

void AVictoriaCharacter::Interact()
{
	if (GetWorld()->GetTimeSeconds() - ExitedTime < EnterInputGuardSeconds)
	{
		return;
	}

	if (AVictoriaVehiclePawn* Vehicle = FindVehicleToEnter())
	{
		Vehicle->EnterVehicle(this);
	}
}
