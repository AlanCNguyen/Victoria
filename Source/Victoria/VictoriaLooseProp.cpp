#include "VictoriaLooseProp.h"

#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"

AVictoriaLooseProp::AVictoriaLooseProp()
{
	Body = CreateDefaultSubobject<UBoxComponent>(TEXT("Body"));
	SetRootComponent(Body);
	Body->SetMobility(EComponentMobility::Movable);
	Body->SetCollisionProfileName(TEXT("PhysicsActor"));
	Body->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
	// The bodycam kit traces weapon fire on Camera, not Visibility.
	Body->SetCollisionResponseToChannel(ECC_Camera, ECR_Block);
	Body->SetGenerateOverlapEvents(true);
	Body->SetCanEverAffectNavigation(false);
	Body->SetLinearDamping(.35f);
	Body->SetAngularDamping(.85f);
	Body->SetUseCCD(true);

	Visual = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Visual"));
	Visual->SetupAttachment(Body);
	Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Visual->SetGenerateOverlapEvents(false);
	Visual->SetCanEverAffectNavigation(false);
}

void AVictoriaLooseProp::BeginPlay()
{
	Super::BeginPlay();
	Body->OnComponentBeginOverlap.AddDynamic(this, &ThisClass::OnTouch);
	if (FragmentMesh && BreakSpeed > 0.f)
	{
		Body->SetNotifyRigidBodyCollision(true);
		Body->OnComponentHit.AddDynamic(this, &ThisClass::OnImpact);
	}
	Body->SetMassOverrideInKg(NAME_None, MassKg);
	Body->SetSimulatePhysics(true);
	Body->SetPhysicsMaxAngularVelocityInDegrees(720.f);
	Body->PutRigidBodyToSleep();
}

void AVictoriaLooseProp::OnTouch(UPrimitiveComponent*, AActor* Other, UPrimitiveComponent* OtherComponent,
	int32, bool, const FHitResult&)
{
	const APawn* Pawn = Cast<APawn>(Other);
	if (bBroken || !Pawn || !Pawn->IsPlayerControlled() || OtherComponent != Pawn->GetRootComponent())
	{
		return;
	}

	// A grazing contact should tip the prop away from the capsule, never stop the player.
	const FVector Away = (GetActorLocation() - Pawn->GetActorLocation()).GetSafeNormal2D();
	const FVector Velocity = Pawn->GetVelocity();
	const FVector Dir = (Away + .45 * Velocity.GetSafeNormal2D()).GetSafeNormal2D();
	const float Speed = FMath::Clamp(90.f + .5f * float(Velocity.Size2D()), 90.f, 280.f)
		/ FMath::Sqrt(FMath::Max(1.f, MassKg));
	Body->AddImpulse(Dir * Speed, NAME_None, true);
	Body->AddAngularImpulseInDegrees(FVector::CrossProduct(FVector::UpVector, Dir) * (Speed * 2.4f), NAME_None, true);
}

void AVictoriaLooseProp::OnImpact(UPrimitiveComponent*, AActor*, UPrimitiveComponent*, FVector NormalImpulse, const FHitResult& Hit)
{
	if (!bBroken && NormalImpulse.Size() >= BreakSpeed * MassKg)
	{
		Shatter(Hit.ImpactNormal);
	}
}

float AVictoriaLooseProp::TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorController, AActor* Causer)
{
	if (bBroken || Damage <= 0.f || !CanBeDamaged())
	{
		return 0.f;
	}
	const float Applied = Super::TakeDamage(Damage, Event, InstigatorController, Causer);
	if (Applied <= 0.f || bBroken)
	{
		return Applied;
	}
	FHitResult Hit;
	FVector Direction;
	Event.GetBestHitInfo(this, Causer, Hit, Direction);
	if (Direction.IsNearlyZero() && InstigatorController)
	{
		Direction = InstigatorController->GetControlRotation().Vector();
	}
	Durability -= Applied;
	if (FragmentMesh && Durability <= 0.f)
	{
		Shatter(Direction.GetSafeNormal());
	}
	else
	{
		Body->AddImpulse(Direction.GetSafeNormal() * FMath::Min(Applied * 10.f, 350.f));
	}
	return Applied;
}

void AVictoriaLooseProp::ReceiveKitImpact(float Damage, const FVector& Direction)
{
	// The kit applies its own first-hit impulse and still needs the body for FX.
	if (bBroken || !CanBeDamaged() || !FragmentMesh || Damage <= 0.f) return;
	Durability -= Damage;
	if (Durability <= 0.f)
	{
		GetWorldTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this,
			[this, Direction]() { if (!bBroken) Shatter(Direction); }));
	}
}

void AVictoriaLooseProp::Shatter(const FVector& Direction)
{
	bBroken = true;
	const FVector Center = GetActorLocation();
	const FVector Extent = Body->GetScaledBoxExtent();
	const float Size = FMath::Clamp(float(Extent.GetMax()) * .27f, 2.f, 8.f);
	const FVector Drift = Body->GetPhysicsLinearVelocity().GetClampedToMaxSize(120.f) + Direction * 90.f;
	SetActorEnableCollision(false);
	SetActorHiddenInGame(true);
	if (BreakSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, BreakSound, Center);
	}

	for (int32 Index = 0; Index < 9; ++Index)
	{
		const FVector Scatter = FMath::VRand();
		const FVector Position = Center + GetActorQuat().RotateVector(Scatter * Extent * .6f);
		AStaticMeshActor* Piece = GetWorld()->SpawnActor<AStaticMeshActor>(Position, FMath::VRand().Rotation());
		if (!Piece)
		{
			continue;
		}
		Piece->SetLifeSpan(FMath::FRandRange(6.f, 9.f));
		UStaticMeshComponent* Chip = Piece->GetStaticMeshComponent();
		Chip->SetMobility(EComponentMobility::Movable);
		Chip->SetStaticMesh(FragmentMesh);
		if (FragmentMaterial)
		{
			Chip->SetMaterial(0, FragmentMaterial);
		}
		Chip->SetWorldScale3D(FVector(Size * FMath::FRandRange(.6f, 1.3f)));
		Chip->SetCanEverAffectNavigation(false);
		Chip->SetCollisionObjectType(ECC_PhysicsBody);
		Chip->SetCollisionResponseToAllChannels(ECR_Ignore);
		Chip->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
		Chip->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
		Chip->SetSimulatePhysics(true);
		Chip->SetPhysicsLinearVelocity(Drift + Scatter * 140.f + FVector(0, 0, 90));
		Chip->SetPhysicsAngularVelocityInDegrees(Scatter * 540.f);
	}
	Destroy();
}
