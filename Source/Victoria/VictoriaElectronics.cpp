#include "VictoriaElectronics.h"

#include "Components/DynamicMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Math/RandomStream.h"
#include "VictoriaHitMarks.h"
#include "VictoriaSurfaces.h"

namespace
{
	constexpr int32 MaxCracks = 10;

	void Axes(FVector Normal, FVector& Side, FVector& Up)
	{
		Side = FVector::CrossProduct(FVector::UpVector, Normal).GetSafeNormal();
		Up = FVector::CrossProduct(Normal, Side);
	}
}

FVector AVictoriaElectronics::ScreenPoint(FVector2D At, double Lift) const
{
	FVector Side, Up;
	Axes(ScreenNormal, Side, Up);
	return ScreenCenter + Side * At.X + Up * At.Y + ScreenNormal * Lift;
}

bool AVictoriaElectronics::IsOnScreen(FVector Point) const
{
	const FVector Offset = GetStaticMeshComponent()->GetComponentTransform().InverseTransformPosition(Point) - ScreenCenter;
	FVector Side, Up;
	Axes(ScreenNormal, Side, Up);
	return FMath::Abs(Offset.Dot(ScreenNormal)) < 2. && FMath::Abs(Offset.Dot(Side)) <= ScreenHalfSize.X &&
		FMath::Abs(Offset.Dot(Up)) <= ScreenHalfSize.Y;
}

void AVictoriaElectronics::Strike(FVector Point, FVector Direction, float Damage)
{
	const FTransform& Transform = GetStaticMeshComponent()->GetComponentTransform();
	const FVector P = Transform.InverseTransformPosition(Point);
	const FVector D = Transform.InverseTransformVectorNoScale(Direction).GetSafeNormal();
	// Where the bullet's line meets the screen, whether it entered through the front or the back.
	const double Facing = D.Dot(ScreenNormal);
	if (FMath::Abs(Facing) < .1) return;
	const double Distance = (ScreenCenter - P).Dot(ScreenNormal) / Facing;
	FVector Side, Up;
	Axes(ScreenNormal, Side, Up);
	const FVector Offset = P + D * Distance - ScreenCenter;
	const FVector2D At(Offset.Dot(Side), Offset.Dot(Up));
	if (FMath::Abs(Distance) > 60. || FMath::Abs(At.X) > ScreenHalfSize.X || FMath::Abs(At.Y) > ScreenHalfSize.Y) return;

	if (!Cracks)
		for (int32 Slot : PoweredSlots) GetStaticMeshComponent()->SetMaterial(Slot, DeadMaterial);
	Taken += Damage;
	const bool bBreaks = !bDestroyed && Taken >= Durability;
	if (ImpactSound) UGameplayStatics::PlaySoundAtLocation(this, ImpactSound, Point);
	if (Cracks < MaxCracks) Crack(At, ScreenHalfSize.GetMin() * (bDestroyed || bBreaks ? .9 : .6));
	Shatter(At, 2, Direction);
	if (bBreaks)
	{
		bDestroyed = true;
		// The whole face gives way: cracks across it and glass thrown from all over.
		for (int32 I = 0; I < 5; ++I)
		{
			const FVector2D Spot((I % 2 ? .55 : -.55) * ScreenHalfSize.X * (I < 4), (I / 2 ? .5 : -.5) * ScreenHalfSize.Y * (I < 4));
			Crack(Spot, ScreenHalfSize.GetMin() * 1.1);
			Shatter(Spot, 4, Direction);
		}
	}
}

void AVictoriaElectronics::Crack(FVector2D At, double Reach)
{
	using namespace UE::Geometry;
	if (!Overlay)
	{
		Overlay = NewObject<UDynamicMeshComponent>(this, NAME_None, RF_Transient);
		Overlay->SetupAttachment(GetStaticMeshComponent());
		Overlay->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Overlay->SetCanEverAffectNavigation(false);
		Overlay->SetCastShadow(false);
		Overlay->SetMaterial(0, CrackMaterial);
		Overlay->RegisterComponent();
		FDynamicMesh3 Empty;
		Empty.EnableAttributes();
		Overlay->SetMesh(MoveTemp(Empty));
	}
	const int32 Index = Cracks++;
	FRandomStream Random(GetTypeHash(At) ^ Index);
	const double Lift = .15 + Index * .002;
	auto Clamp = [this](FVector2D P)
	{
		return FVector2D(FMath::Clamp(P.X, -ScreenHalfSize.X, ScreenHalfSize.X), FMath::Clamp(P.Y, -ScreenHalfSize.Y, ScreenHalfSize.Y));
	};
	Overlay->GetDynamicMesh()->EditMesh([&](FDynamicMesh3& Mesh)
	{
		VictoriaHitMarks::Cracks(Mesh, [&](FVector2D P) { return ScreenPoint(Clamp(P), Lift); }, ScreenNormal,
			At, Reach, Random);
	});
	Overlay->NotifyMeshUpdated();
}

void AVictoriaElectronics::Shatter(FVector2D At, int32 Count, FVector Direction)
{
	auto* Surfaces = GetWorld()->GetSubsystem<UVictoriaSurfaces>();
	if (!ShardMesh || !Surfaces) return;
	const FTransform& Transform = GetStaticMeshComponent()->GetComponentTransform();
	const FVector Out = Transform.TransformVectorNoScale(ScreenNormal);
	// Shards share the world's bounded debris budget with wall chips.
	for (int32 I = 0; I < Count && Surfaces->CanSpawnWallChip(); ++I)
	{
		const FVector Scatter = FMath::VRand();
		auto* Piece = GetWorld()->SpawnActor<AStaticMeshActor>(
			Transform.TransformPosition(ScreenPoint(At, 1.5)) + Scatter * 2., Scatter.Rotation());
		if (!Piece) continue;
		Surfaces->AddWallChip(Piece);
		Piece->Tags.Add("VictoriaGlassShard");
		Piece->SetLifeSpan(2.f);
		auto* Chip = Piece->GetStaticMeshComponent();
		Chip->SetMobility(EComponentMobility::Movable);
		Chip->SetCanEverAffectNavigation(false);
		Chip->SetStaticMesh(ShardMesh);
		Chip->SetMaterial(0, ShardMaterial);
		Chip->SetWorldScale3D(FVector(.3, FMath::FRandRange(.8, 1.8), FMath::FRandRange(.8, 2.2)));
		Chip->SetCollisionResponseToAllChannels(ECR_Ignore);
		Chip->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
		Chip->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
		Chip->SetSimulatePhysics(true);
		Chip->SetMassOverrideInKg(NAME_None, .004f);
		Chip->SetPhysicsLinearVelocity(Out * 110. + Direction * 30. + Scatter * 90. + FVector(0, 0, 50));
		Chip->SetPhysicsAngularVelocityInDegrees(Scatter * 700.);
	}
}
