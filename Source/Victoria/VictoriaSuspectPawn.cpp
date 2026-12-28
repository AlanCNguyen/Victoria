#include "VictoriaSuspectPawn.h"

#include "ChaosWheeledVehicleMovementComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "VictoriaHighway.h"

namespace
{
	// Heading this far off the road while moving means the car has been PIT'd.
	constexpr float SpinOutDegrees = 55.0f;
	constexpr float StunSeconds = 5.0f;
}

AVictoriaSuspectPawn::AVictoriaSuspectPawn(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	PaintColor = FLinearColor(0.35f, 0.012f, 0.008f);
}

void AVictoriaSuspectPawn::Flee(const AActor* Pursuer)
{
	Threat = Pursuer;
	bFleeing = true;
}

void AVictoriaSuspectPawn::Surrender()
{
	bSurrendered = true;
}

void AVictoriaSuspectPawn::Drive(float Throttle, float Brake, float Steering, bool bHandbrake)
{
	UChaosWheeledVehicleMovementComponent* Movement = CastChecked<UChaosWheeledVehicleMovementComponent>(GetVehicleMovementComponent());
	Movement->SetThrottleInput(Throttle);
	Movement->SetBrakeInput(Brake);
	Movement->SetSteeringInput(Steering);
	Movement->SetHandbrakeInput(bHandbrake);
}

void AVictoriaSuspectPawn::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (!bFleeing || bSurrendered)
	{
		Drive(0.0f, 0.0f, 0.0f, true);
		return;
	}

	FleeTime += DeltaSeconds;
	const float SpeedMph = GetSpeedMph();
	const float Heading = FRotator::NormalizeAxis(GetActorRotation().Yaw);

	if (StunRemaining > 0.0f)
	{
		StunRemaining -= DeltaSeconds;
		Drive(0.0f, 0.0f, 0.0f, true);
		return;
	}

	if (FleeTime > 4.0f && FMath::Abs(Heading) > SpinOutDegrees && GetVelocity().Size2D() > 300.0f)
	{
		StunRemaining = StunSeconds;
		return;
	}

	if (ReverseRemaining > 0.0f)
	{
		// Brake doubles as reverse with auto-reverse gearboxes.
		ReverseRemaining -= DeltaSeconds;
		Drive(0.0f, 0.6f, FMath::Clamp(Heading / 40.0f, -1.0f, 1.0f), false);
		return;
	}

	StuckTime = (FleeTime > 4.0f && FMath::Abs(SpeedMph) < 4.0f) ? StuckTime + DeltaSeconds : 0.0f;
	const bool bBoxedIn = Threat && FVector::Dist(Threat->GetActorLocation(), GetActorLocation()) < 900.0f;
	if (StuckTime > 3.0f && !bBoxedIn)
	{
		StuckTime = 0.0f;
		ReverseRemaining = 1.6f;
		return;
	}

	// Weave across both lanes once the cruiser closes in.
	float TargetY = AVictoriaHighway::LaneCenterY;
	if (Threat && FVector::Dist(Threat->GetActorLocation(), GetActorLocation()) < 2500.0f)
	{
		TargetY *= FMath::Sin(FleeTime * 0.9f);
	}

	const float Speed = FMath::Max(GetVelocity().Size2D(), 0.0f);
	const float LookAhead = FMath::Max(1200.0f, Speed * 0.8f);
	const float DesiredHeading = FMath::RadiansToDegrees(FMath::Atan2(TargetY - GetActorLocation().Y, LookAhead));
	const float Steering = FMath::Clamp(FRotator::NormalizeAxis(DesiredHeading - Heading) / 30.0f, -1.0f, 1.0f);

	const float SpeedError = CruiseMph - SpeedMph;
	Drive(FMath::Clamp(SpeedError / 8.0f, 0.0f, 1.0f), SpeedError < -8.0f ? 0.3f : 0.0f, Steering, false);
}
