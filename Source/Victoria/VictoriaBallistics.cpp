#include "VictoriaBallistics.h"

#include "Async/Async.h"
#include "Components/BoxComponent.h"
#include "Components/ChildActorComponent.h"
#include "Components/DecalComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DynamicMesh/MeshTransforms.h"
#include "DynamicMesh/Operations/MergeCoincidentMeshEdges.h"
#include "Selections/MeshConnectedComponents.h"
#include "VictoriaCameraFeedSettings.h"
#include "DynamicSubmesh3.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "Generators/SweepGenerator.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "MeshQueries.h"
#include "Operations/MeshBoolean.h"
#include "StaticMeshLODResourcesToDynamicMesh.h"
#include "StaticMeshResources.h"
#include "TimerManager.h"
#include "VictoriaDoorInteraction.h"
#include "VictoriaElectronics.h"
#include "VictoriaHealthComponent.h"
#include "VictoriaLooseProp.h"
#include "VictoriaSurfaces.h"
#include "VictoriaWallDamage.h"

using VictoriaDamageGeometry::CutHole;
using VictoriaDamageGeometry::ShowCuts;

DEFINE_LOG_CATEGORY_STATIC(LogVictoriaBallistics, Log, All);

namespace
{
	void MarkImpact(const FHitResult& Hit, UMaterialInterface* Material)
	{
		if (!Material || !Hit.GetComponent()) return;
		FRotator Rotation = Hit.ImpactNormal.Rotation();
		Rotation.Roll = FMath::FRandRange(0.f, 360.f);
		if (auto* Decal = UGameplayStatics::SpawnDecalAttached(Material, FVector(2.5, 8.5, 8.5),
			Hit.GetComponent(), Hit.BoneName, Hit.ImpactPoint, Rotation, EAttachLocation::KeepWorldPosition, 15.f))
			Decal->SetFadeScreenSize(.001f);
	}

}

namespace VictoriaDamageGeometry
{
	bool CutHole(UE::Geometry::FDynamicMesh3& Panel, FVector A, FVector B, double RadiusScale, FVector Grain)
	{
		using namespace UE::Geometry;
		const FVector Axis = (B - A).GetSafeNormal();
		if (Axis.IsNearlyZero()) return false;
		const FVector Start = A - Axis * 5.;
		FCylinderGenerator Bore;
		Bore.bCapped = true;
		constexpr int32 Sides = 14;
		Bore.AngleSamples = Sides;
		Bore.Radius[0] = .75 * RadiusScale;
		Bore.Radius[1] = 1.65 * RadiusScale;
		Bore.Height = FVector::Distance(A, B) + 10.;
		Bore.Generate();
		// Torn fibres: a ragged rim, long along the grain and narrow across it.
		FRandomStream Random(GetTypeHash(A));
		double Rim[Sides];
		for (int32 I = 0; I < Sides; ++I) Rim[I] = Random.FRandRange(.65f, 1.3f) * (I % 2 ? .85 : 1.);
		for (auto& Vertex : Bore.Vertices)
		{
			const int32 Side = (FMath::RoundToInt(FMath::Atan2(Vertex.Y, Vertex.X) * Sides / UE_TWO_PI) + Sides) % Sides;
			Vertex.X *= Rim[Side] * .75;
			Vertex.Y *= Rim[Side] * 1.6;
		}
		FDynamicMesh3 Cutter(&Bore), Result;
		MeshTransforms::ApplyTransform(Cutter, FTransform(FRotationMatrix::MakeFromZY(Axis, Grain).ToQuat(), Start));

		// Trim only nearby faces. A solid difference on the entire decorated door
		// also intersects every previous bore and gets slower with every hit.
		const auto Bounds = Cutter.GetBounds();
		TArray<int32> Faces;
		for (int32 ID : Panel.TriangleIndicesItr())
			if (Bounds.Intersects(Panel.GetTriBounds(ID))) Faces.Add(ID);
		if (Faces.IsEmpty()) return false;
		FDynamicSubmesh3 Patch(&Panel, Faces);
		const auto& Local = Patch.GetSubmesh();
		if (TMeshQueries<FDynamicMesh3>::FindHitTriangle_LinearSearch(Local, FRay3d(Start, Axis)) < 0) return false;
		FMeshBoolean Cut(&Local, &Cutter, &Result, FMeshBoolean::EBooleanOp::TrimInside);
		if (!Cut.Compute() || (!Result.TriangleCount() && Faces.Num() == Panel.TriangleCount())) return false;
		FDynamicMeshEditor Editor(&Panel);
		Editor.RemoveTriangles(Faces, true);
		FMeshIndexMappings Mapping;
		Editor.AppendMesh(&Result, Mapping);
		return true;
	}

	void ShowCuts(UStaticMeshComponent* Leaf, TObjectPtr<UDynamicMeshComponent>& Visual, UE::Geometry::FDynamicMesh3&& Panel)
	{
		if (!Visual)
		{
			Visual = NewObject<UDynamicMeshComponent>(Leaf->GetOwner(), NAME_None, RF_Transient);
			Visual->SetupAttachment(Leaf);
			Visual->SetCanEverAffectNavigation(false);
			Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Visual->SetDeferredCollisionUpdatesEnabled(true, false);
			for (int32 i = 0; i < Leaf->GetNumMaterials(); ++i)
				Visual->SetMaterial(i, Leaf->GetMaterial(i));
			Visual->RegisterComponent();
			Leaf->SetVisibility(false);
		}
		Visual->SetMesh(MoveTemp(Panel));
	}

}

namespace
{
	void DropLeaf(UStaticMeshComponent* Leaf, FVector Direction, const UDynamicMeshComponent* Perforated)
	{
		// A simple, non-blocking debris body also works for complex-only vendor meshes.
		const auto Bounds = Leaf->GetStaticMesh()->GetBounds();
		const FVector Center = Leaf->GetComponentTransform().TransformPosition(Bounds.Origin);
		AActor* Debris = Leaf->GetWorld()->SpawnActor<AActor>();
		auto* Body = NewObject<UBoxComponent>(Debris);
		Debris->SetRootComponent(Body);
		Body->SetWorldLocationAndRotation(Center, Leaf->GetComponentQuat());
		FVector Extent = Bounds.BoxExtent * Leaf->GetComponentScale().GetAbs();
		Extent.X = FMath::Min(Extent.X, 2.);
		Body->InitBoxExtent(Extent * .92);
		Body->SetCanEverAffectNavigation(false);
		Body->SetCollisionProfileName(TEXT("PhysicsActor"));
		Body->SetCollisionResponseToAllChannels(ECR_Ignore);
		Body->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
		Body->RegisterComponent();
		auto* Visual = NewObject<UStaticMeshComponent>(Debris);
		Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Visual->SetStaticMesh(Leaf->GetStaticMesh());
		Visual->SetupAttachment(Body);
		Visual->RegisterComponent();
		Visual->SetWorldTransform(Leaf->GetComponentTransform());
		if (Perforated)
		{
			Visual->SetVisibility(false);
			auto* Torn = NewObject<UDynamicMeshComponent>(Debris);
			Torn->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Torn->SetupAttachment(Body);
			for (int32 Slot = 0; Slot < Leaf->GetNumMaterials(); ++Slot) Torn->SetMaterial(Slot, Leaf->GetMaterial(Slot));
			Torn->RegisterComponent();
			Torn->SetWorldTransform(Leaf->GetComponentTransform());
			Torn->SetMesh(UE::Geometry::FDynamicMesh3(*Perforated->GetMesh()));
		}
		const FVector Normal = Leaf->GetForwardVector() * FMath::Sign(Direction.Dot(Leaf->GetForwardVector()));
		Body->SetSimulatePhysics(true);
		Body->SetPhysicsLinearVelocity(Normal * 130.);
		Body->SetPhysicsAngularVelocityInDegrees(FVector::CrossProduct(Leaf->GetUpVector(), Normal) * 130.);
		Debris->SetLifeSpan(Leaf->GetWorld()->GetSubsystem<UVictoriaSurfaces>()->GetSettings().DebrisSeconds);
	}
}

void UVictoriaDoorDamage::InitializeDoor(const UVictoriaBallisticSettings& Settings)
{
	Latch = Settings.LatchHealth;
	HingeHealth.Init(Settings.HingeHealth, UVictoriaDoorHandleComponent::HingeCount);
}

namespace
{
	// Small connected pieces of a welded copy, each with its triangles and bounds.
	TArray<TPair<FBox, TArray<int32>>> SmallPieces(const UE::Geometry::FDynamicMesh3& Panel)
	{
		using namespace UE::Geometry;
		FDynamicMesh3 Welded(Panel);
		FMergeCoincidentMeshEdges Weld(&Welded);
		Weld.OnlyUniquePairs = false;
		Weld.Apply();
		FMeshConnectedComponents Connected(&Welded);
		Connected.FindConnectedTriangles();
		TArray<TPair<FBox, TArray<int32>>> Result;
		for (const auto& Component : Connected.Components)
		{
			FBox Bounds(ForceInit);
			for (int32 ID : Component.Indices)
			{
				const auto Triangle = Welded.GetTriangle(ID);
				for (int32 Corner = 0; Corner < 3; ++Corner) Bounds += FVector(Welded.GetVertex(Triangle[Corner]));
			}
			if (Bounds.GetExtent().GetMax() <= 6.) Result.Emplace(Bounds, Component.Indices);
		}
		return Result;
	}
}

bool UVictoriaDoorDamage::IsOpen(UStaticMeshComponent* Leaf, FVector Entry, FVector Exit) const
{
	using namespace UE::Geometry;
	if (!PerforatedLeaf || CutLeaf.Get() != Leaf || Leaf->GetStaticMesh() != CutSource.Get()) return false;
	const auto& Transform = Leaf->GetComponentTransform();
	const FVector A = Transform.InverseTransformPosition(Entry), B = Transform.InverseTransformPosition(Exit);
	const FVector Direction = (B - A).GetSafeNormal();
	// Only lines near a bore count, so a graze past the edge of the leaf is not mistaken for a hole.
	if (!Holes.ContainsByPredicate([&](const auto& Hole)
		{ return FMath::PointDistToSegment((Hole.template Get<0>() + Hole.template Get<1>()) * .5, A, B) < 7.; }))
		return false;
	const auto& Mesh = *PerforatedLeaf->GetMesh();
	const FRay3d Ray(FVector3d(A - Direction * .5), FVector3d(Direction));
	const int32 Triangle = TMeshQueries<FDynamicMesh3>::FindHitTriangle_LinearSearch(Mesh, Ray);
	if (Triangle < 0) return true;
	return TMeshQueries<FDynamicMesh3>::TriangleIntersection(Mesh, Triangle, Ray).RayParameter >
		FVector::Distance(A, B) + 1.;
}

void UVictoriaDoorDamage::ProcessCuts()
{
	using namespace UE::Geometry;
	auto* Leaf = CutLeaf.Get();
	if (!Leaf || !Leaf->GetStaticMesh() || IsDetached()) return;
	TRefCountPtr<const FStaticMeshLODResources> LOD;
	FDynamicMesh3 Panel;
	if (PerforatedLeaf)
		Panel = *PerforatedLeaf->GetMesh();
	else
	{
		UVictoriaDoorLibrary::PrepareLeaf(Leaf, LoadObject<UVictoriaDoorHardware>(nullptr,
			TEXT("/Game/Apartment/Hardware/DA_DoorHardware.DA_DoorHardware")));
		const auto* Data = Leaf->GetStaticMesh()->GetRenderData();
		if (!Data || !Data->LODResources.IsValidIndex(Data->CurrentFirstLODIdx)) return;
		LOD = &Data->LODResources[Data->CurrentFirstLODIdx];
		if (!LOD->VertexBuffers.StaticMeshVertexBuffer.GetAllowCPUAccess() || !LOD->GetNumVertices()) return;
	}

	// One worker owns a private mesh per door. Pellets arriving together share
	// one render update; hits during a cut are applied to its result in order.
	const FVector Grain = FVector::UpVector;
	AsyncTask(ENamedThreads::AnyBackgroundThreadNormalTask,
		[Weak = TWeakObjectPtr<UVictoriaDoorDamage>(this), LOD, Grain, Panel = MoveTemp(Panel),
		 Cuts = MoveTemp(PendingCuts)]() mutable
	{
		bool bChanged = false;
		TArray<FVector> Loose;
		if (!LOD || FStaticMeshLODResourcesToDynamicMesh::Convert(LOD.GetReference(), {}, Panel))
		{
			const auto Before = SmallPieces(Panel);
			for (const auto& Cut : Cuts)
				bChanged |= CutHole(Panel, Cut.Get<0>(), Cut.Get<1>(), Cut.Get<2>(), Grain);
			// Slivers that the bores have severed drop out instead of floating in the opening.
			if (bChanged)
			{
				TArray<int32> Removed;
				for (const auto& Piece : SmallPieces(Panel))
					if (!Before.ContainsByPredicate([&Piece](const auto& Old)
						{ return Old.Key.Min.Equals(Piece.Key.Min, .05) && Old.Key.Max.Equals(Piece.Key.Max, .05); }))
					{
						Removed.Append(Piece.Value);
						Loose.Add(Piece.Key.GetCenter());
					}
				UE::Geometry::FDynamicMeshEditor Editor(&Panel);
				Editor.RemoveTriangles(Removed, true);
			}
		}
		AsyncTask(ENamedThreads::GameThread, [Weak, bChanged, Loose = MoveTemp(Loose), Panel = MoveTemp(Panel)]() mutable
		{
			auto* Damage = Weak.Get();
			if (!Damage || !Damage->IsRegistered() || !Damage->CutLeaf.IsValid() ||
				Damage->IsDetached()) return;
			if (bChanged)
			{
				auto* Leaf = Damage->CutLeaf.Get();
				ShowCuts(Leaf, Damage->PerforatedLeaf, MoveTemp(Panel));
				Damage->CutSource = Leaf->GetStaticMesh();
				// Like damaged walls: no camera ink, and the hole replaces the bullet-mark smudge.
				Damage->PerforatedLeaf->SetCustomDepthStencilValue(static_cast<int32>(EVictoriaStencilClass::DamagedSurface));
				Damage->PerforatedLeaf->SetRenderCustomDepth(true);
				auto* Surfaces = Damage->GetWorld()->GetSubsystem<UVictoriaSurfaces>();
				for (auto* Decal : TInlineComponentArray<UDecalComponent*>(Damage->GetOwner()))
					if (Decal->GetAttachParent() == Leaf && Decal->GetDecalMaterial() == Surfaces->ImpactDecal)
						Decal->DestroyComponent();
				for (int32 I = 0; I < FMath::Min(Loose.Num(), 4); ++I)
					Damage->ScatterChips(Leaf->GetComponentTransform().TransformPosition(Loose[I]), Leaf->GetForwardVector());
			}
			if (!Damage->PendingCuts.IsEmpty()) Damage->ProcessCuts();
			else Damage->bCutInFlight = false;
		});
	});
}

void UVictoriaDoorDamage::ScatterChips(FVector Point, FVector Direction)
{
	auto* Surfaces = GetWorld()->GetSubsystem<UVictoriaSurfaces>();
	if (!Surfaces->WoodChip || !Surfaces->ChipMaterial) return;
	Chips.RemoveAllSwap([](const auto& Piece) { return !Piece.IsValid(); });
	for (int32 i = 0; i < 3 && Chips.Num() < 24; ++i)
	{
		const FVector Scatter = FMath::VRand();
		auto* Piece = GetWorld()->SpawnActor<AStaticMeshActor>(Point + Direction * 2., Scatter.Rotation());
		if (!Piece) continue;
		Chips.Add(Piece);
		Piece->SetLifeSpan(.8f);
		auto* Chip = Piece->GetStaticMeshComponent();
		Chip->SetMobility(EComponentMobility::Movable);
		Chip->SetCanEverAffectNavigation(false);
		Chip->SetCastShadow(false);
		Chip->SetStaticMesh(Surfaces->WoodChip);
		Chip->SetMaterial(0, Surfaces->ChipMaterial);
		Chip->SetWorldScale3D(FVector(.7, 1.1, FMath::FRandRange(2.f, 4.f)));
		Chip->SetCollisionResponseToAllChannels(ECR_Ignore);
		Chip->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
		Chip->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
		Chip->SetSimulatePhysics(true);
		Chip->SetPhysicsLinearVelocity(Direction * 170. + Scatter * 130. + FVector(0, 0, 85));
		Chip->SetPhysicsAngularVelocityInDegrees(Scatter * 720.);
	}
}

void UVictoriaDoorDamage::Strike(UStaticMeshComponent* Leaf, FVector Point, FVector Direction, float Strength,
	const FHitResult* Exit, bool bWood)
{
	auto* Hinge = Leaf->GetAttachParent();
	auto* Handle = GetOwner()->FindComponentByClass<UVictoriaDoorHandleComponent>();
	if (!Hinge || !Handle || IsDetached()) return;
	const int32 Hardware = Handle->FindHinge(Point);
	const FVector Grip = Point - Handle->GetComponentLocation();
	const bool bLatched = !IsUnlatched();
	if (FMath::Abs(Grip.Dot(Leaf->GetRightVector())) < 12. && FMath::Abs(Grip.Dot(Leaf->GetUpVector())) < 12.)
		Latch -= Strength;
	else if (Hardware != INDEX_NONE)
	{
		float& Health = HingeHealth[Hardware];
		if (Health > 0.f && (Health -= Strength) <= 0.f)
		{
			++BrokenHinges;
			Handle->BreakHinge(Hardware, Direction);
		}
	}
	else
	{
		if (bWood) ScatterChips(Point, -Direction);
		// Beyond the detail budget retain ordinary impact marks and penetration.
		if (Exit && CutCount < 128)
		{
			++CutCount;
			CutLeaf = Leaf;
			const auto& Transform = Leaf->GetComponentTransform();
			const FVector A = Transform.InverseTransformPosition(Point), B = Transform.InverseTransformPosition(Exit->ImpactPoint);
			// Hits beside earlier bores tear out more, so clusters join into one ragged opening.
			const FVector Middle = (A + B) * .5;
			const int32 Near = Holes.FilterByPredicate([&Middle](const auto& Hole)
				{ return FVector::Dist((Hole.template Get<0>() + Hole.template Get<1>()) * .5, Middle) < 5.; }).Num();
			PendingCuts.Emplace(A, B, FMath::Min(1.6, FMath::Sqrt(1. + .5 * Near)));
			Holes.Emplace(PendingCuts.Last());
			if (!bCutInFlight)
			{
				bCutInFlight = true;
				GetWorld()->GetTimerManager().SetTimerForNextTick(this, &UVictoriaDoorDamage::ProcessCuts);
			}
		}
	}
	if (IsDetached())
	{
		if (auto* Motion = GetOwner()->FindComponentByClass<UVictoriaDoorMotion>()) Motion->SetComponentTickEnabled(false);
		GetOwner()->SetActorEnableCollision(false);
		// Retain the frame-mounted hardware when the swinging assembly drops.
		Hinge->SetHiddenInGame(true, true);
		TArray<UChildActorComponent*> Children;
		GetOwner()->GetComponents(Children);
		for (auto* Child : Children) Child->DestroyChildActor();
		DropLeaf(Leaf, Direction, PerforatedLeaf);
	}
	else if (bLatched && IsUnlatched() && FMath::Abs(Hinge->GetRelativeRotation().Yaw) < 10.)
	{
		if (auto* Open = FindFProperty<FBoolProperty>(GetOwner()->GetClass(), TEXT("bOpen")))
			Open->SetPropertyValue_InContainer(GetOwner(), true);
		const auto* Angle = FindFProperty<FNumericProperty>(GetOwner()->GetClass(), TEXT("OpenAngle"));
		const double Limit = Angle && Angle->IsFloatingPoint()
			? Angle->GetFloatingPointPropertyValue(Angle->ContainerPtrToValuePtr<void>(GetOwner())) : 94.;
		UVictoriaDoorLibrary::SwingDoor(Leaf, Hinge, Limit, true, nullptr);
	}
}

void UVictoriaBallistics::ContinueShot(AActor* Weapon, const FHitResult& Hit, bool IsMelee, bool IsShotgun)
{
	if (IsMelee || !Weapon || !Hit.IsValidBlockingHit()) return;
	const FVector Direction = (Hit.TraceEnd - Hit.TraceStart).GetSafeNormal();
	if (Direction.IsNearlyZero()) return;
	bool bPistol = false;
	for (auto* Class = Weapon->GetClass(); Class; Class = Class->GetSuperClass())
		bPistol |= Class->GetName().Contains("Pistol");
	auto* Surfaces = Weapon->GetWorld()->GetSubsystem<UVictoriaSurfaces>();
	const auto& Settings = Surfaces->GetSettings();
	const auto& Shot = IsShotgun ? Settings.Shotgun : bPistol ? Settings.Pistol : Settings.Rifle;
	const float Budget = Shot.Budget;
	if (Budget <= 0.f) return;
	const int32 Layers = FMath::Clamp(Settings.MaxLayers, 0, 8);
	float Remaining = Budget;
	const float Pellet = IsShotgun ? .125f : 1.f;
	APawn* Shooter = Weapon->GetInstigator();
	if (!Shooter) Shooter = Cast<APawn>(Weapon->GetAttachParentActor());
	FCollisionQueryParams Query(SCENE_QUERY_STAT(VictoriaPenetration), false, Weapon);
	if (Shooter) Query.AddIgnoredActor(Shooter);
	FHitResult Current = Hit;
	UMaterialInterface* Decal = nullptr;
	int32 Layer = 0;
	for (int32 Step = 0; Step < Layers + 65 && Current.IsValidBlockingHit(); ++Step)
	{
		AActor* Target = Current.GetActor();
		if (!Target) break;
		auto* Mesh = Cast<UStaticMeshComponent>(Current.GetComponent());
		// A pin may sit outside the leaf collider. Resolve its door's core and
		// bulletproof overrides, then stop at the hardware to avoid a second hit.
		const bool bHardware = Mesh && Mesh->ComponentHasTag(UVictoriaDoorHandleComponent::HingeTag);
		if (bHardware)
		{
			Mesh = FindObjectFast<UStaticMeshComponent>(Target, TEXT("DoorMesh"));
			if (!Mesh) break;
			Current.Component = Mesh;
		}
		const bool bDoor = Mesh && Mesh->GetFName() == TEXT("DoorMesh") &&
			Target->FindComponentByClass<UVictoriaDoorHandleComponent>();
		bool bWood;
		const float Cost = Surfaces->Resistance(Current, bDoor, bWood);
		auto* Wall = bDoor ? nullptr : Target->FindComponentByClass<UVictoriaWallDamage>();
		if (Wall) Wall->QueueImpactCleanup();
		FVector AirExit;
		if (Wall && Wall->Handles(Mesh) && Wall->TraceOpening(Mesh, Current.ImpactPoint, Direction, Hit.TraceEnd, AirExit))
		{
			Query.AddIgnoredComponent(Mesh);
			if (!Weapon->GetWorld()->LineTraceSingleByChannel(Current, Current.ImpactPoint + Direction * .01,
				Hit.TraceEnd, ECC_Camera, Query)) break;
			continue;
		}
		if (bDoor && !bHardware)
			if (const auto* Damaged = Target->FindComponentByClass<UVictoriaDoorDamage>())
			{
				FHitResult Far;
				if (Mesh->LineTraceComponent(Far, Current.ImpactPoint + Direction * 60., Current.ImpactPoint - Direction * .1,
						FCollisionQueryParams(SCENE_QUERY_STAT(VictoriaDoorAir), false)) &&
					Damaged->IsOpen(Mesh, Current.ImpactPoint, Far.ImpactPoint))
				{
					Query.AddIgnoredComponent(Mesh);
					if (!Weapon->GetWorld()->LineTraceSingleByChannel(Current, Current.ImpactPoint + Direction * .01,
						Hit.TraceEnd, ECC_Camera, Query)) break;
					continue;
				}
			}
		// The apartment entry leaf was authored with decal reception disabled.
		if (bDoor && !Mesh->bReceivesDecals) Mesh->SetReceivesDecals(true);
		const float Scale = Step ? Pellet * Remaining / Budget : Pellet;
		if (auto* Prop = Cast<AVictoriaLooseProp>(Target))
		{
			if (!Step)
				Prop->ReceiveKitImpact(Shot.EnvironmentDamage * Scale, Direction);
			else
				UGameplayStatics::ApplyPointDamage(Target, Shot.EnvironmentDamage * Scale, Direction, Current,
					Shooter ? Shooter->GetController() : nullptr, Weapon, UVictoriaBulletDamage::StaticClass());
			// Loose items are mostly hollow: a round that can cross their material carries on,
			// paying for a thin shell instead of the whole collision box. Unknown items count as plastic.
			FHitResult Skin = Current;
			Skin.Component = Prop->Visual;
			bool bUnused;
			const EPhysicalSurface Type = Surfaces->Surface(Skin);
			const float Shell = Type == SurfaceType_Default
				? (Settings.Surfaces ? Settings.Surfaces.Get() : GetDefault<UVictoriaSurfaceProperties>())->Resistance.FindRef(SurfaceType20)
				: Surfaces->Resistance(Skin, false, bUnused);
			const FVector Entry = Current.ImpactPoint;
			FHitResult Through;
			if (Shell <= 0.f || !Prop->Body->LineTraceComponent(Through, Entry + Direction * 200., Entry - Direction * .1,
				FCollisionQueryParams(SCENE_QUERY_STAT(VictoriaPropExit), false)) || Through.bStartPenetrating) break;
			Remaining -= Shell * FMath::Min(4.f, float(FVector::Distance(Entry, Through.ImpactPoint))) + Settings.ExitCost;
			if (Remaining <= 0.f) break;
			Query.AddIgnoredActor(Prop);
			if (!Weapon->GetWorld()->LineTraceSingleByChannel(Current, Entry + Direction * .01, Hit.TraceEnd,
				ECC_Camera, Query)) break;
			continue;
		}
		if (auto* Device = Cast<AVictoriaElectronics>(Target))
			Device->Strike(Current.ImpactPoint, Direction, Shot.EnvironmentDamage * Scale);
		if (Step > 0)
		{
			if (Mesh) MarkImpact(Current, Decal);
			if (!bDoor && Cost <= 0.f)
			{
				const auto* Health = Target->FindComponentByClass<UVictoriaHealthComponent>();
				const float Base = Health ? Health->ResolveDamage(25.f, Weapon) : 25.f;
				UGameplayStatics::ApplyPointDamage(Target, Base * Scale, Direction, Current,
					Shooter ? Shooter->GetController() : nullptr, Weapon, UVictoriaBulletDamage::StaticClass());
			}
		}
		if (Cost <= 0.f)
		{
			if (Wall) Wall->Strike(Mesh, Current.ImpactPoint, Direction, nullptr, Shot.WallHoleRadius,
				Surfaces->Surface(Current));
			break;
		}
		// Reverse probe only the struck component. Never skip an actor wholesale:
		// another component on that actor can be solid backing.
		FHitResult Exit;
		const FVector Start = Current.ImpactPoint;
		const double Depth = FMath::Min(double(Remaining / Cost), FVector::Distance(Start, Hit.TraceEnd));
		const bool bExit = !bHardware && Layer < Layers && Depth > 0. && Mesh->LineTraceComponent(Exit, Start + Direction * Depth,
			Start - Direction * .1, FCollisionQueryParams(SCENE_QUERY_STAT(VictoriaExit), false)) &&
			!Exit.bStartPenetrating && Exit.Distance > 0.f && Exit.ImpactNormal.Dot(Direction) > 0.;
		UE_LOG(LogVictoriaBallistics, Verbose, TEXT("%s: budget %.1f, probe %.2f, exit %d at %.2f, dot %.2f"),
			*Mesh->GetName(), Remaining, Depth, bExit, Exit.Distance, Exit.ImpactNormal.Dot(Direction));
		if (bDoor)
		{
			auto* Damage = Target->FindComponentByClass<UVictoriaDoorDamage>();
			if (!Damage)
			{
				Damage = NewObject<UVictoriaDoorDamage>(Target);
				Damage->InitializeDoor(Settings);
				Damage->RegisterComponent();
			}
			Damage->Strike(Mesh, Start, Direction, Scale * Shot.EnvironmentDamage, bExit ? &Exit : nullptr, bWood);
			if (!bExit && bWood && !bHardware) Surfaces->MarkSurface(Mesh, Current);
		}
		if (Wall) Wall->Strike(Mesh, Start, Direction, bExit ? &Exit : nullptr, Shot.WallHoleRadius,
			Surfaces->Surface(Current));
		if (!bExit) break;
		if (!Cast<AVictoriaElectronics>(Target)) ++Layer;
		Remaining -= Cost * FMath::Max(1.f, float(FVector::Distance(Start, Exit.ImpactPoint))) + Settings.ExitCost;
		if (Remaining <= 0.f) break;
		if (!Decal) Decal = Surfaces->ImpactDecal;
		MarkImpact(Exit, Decal);
		Query.AddIgnoredComponent(Mesh);
		if (bDoor)
			for (auto* Part : Target->GetComponentsByTag(UStaticMeshComponent::StaticClass(), UVictoriaDoorHandleComponent::HingeTag))
				Query.AddIgnoredComponent(CastChecked<UStaticMeshComponent>(Part));
		// Start just inside the entry so overlapping solid cover cannot be bypassed.
		if (!Weapon->GetWorld()->LineTraceSingleByChannel(Current, Start + Direction * .01, Hit.TraceEnd,
			ECC_Camera, Query)) break;
	}
	Surfaces->MarkShot(Weapon, Shooter, Hit, Current, Direction);
}
