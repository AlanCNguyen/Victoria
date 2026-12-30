#include "VictoriaWallDamage.h"
#include "VictoriaWallGrid.h"

#include "Async/Async.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/DecalComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAABBTree3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "DynamicMesh/MeshNormals.h"
#include "DynamicSubmesh3.h"
#include "DynamicMeshEditor.h"
#include "Selections/MeshConnectedComponents.h"
#include "Components/BoxComponent.h"
#include "Math/RandomStream.h"
#include "DynamicMesh/Operations/MergeCoincidentMeshEdges.h"
#include "Generators/SweepGenerator.h"
#include "DynamicMesh/MeshTransforms.h"
#include "Operations/MeshBoolean.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/BodySetup.h"
#include "StaticMeshLODResourcesToDynamicMesh.h"
#include "StaticMeshResources.h"
#include "TimerManager.h"
#include "VictoriaCameraFeedSettings.h"
#include "VictoriaSurfaces.h"

DEFINE_LOG_CATEGORY_STATIC(LogVictoriaWallDamage, Log, All);

struct FVictoriaWallMeshQuery
{
	UE::Geometry::FDynamicMesh3 Mesh;
	TArray<FVictoriaWallFragment> Fragments;
	TArray<FVictoriaWallTileMesh> Tiles;
	TArray<FVictoriaWallOpening> Openings, Cuts, DetachedOpenings;
	TSharedPtr<FVictoriaWallGrid, ESPMode::ThreadSafe> Grid;
	UE::Geometry::FDynamicMeshAABBTree3 Tree;

	explicit FVictoriaWallMeshQuery(UE::Geometry::FDynamicMesh3&& InMesh)
		: Mesh(MoveTemp(InMesh)), Tree(&Mesh, true) {}
};

namespace
{
	// Damaged walls opt out of camera ink and outlines; see Tools/MaskDamageOutlines.py.
	void MaskInk(UDynamicMeshComponent* Visual)
	{
		Visual->SetCustomDepthStencilValue(static_cast<int32>(EVictoriaStencilClass::DamagedSurface));
		Visual->SetRenderCustomDepth(true);
	}

	constexpr int32 WallBoreSides = 16;
	constexpr double WallRimMax = 1.16;

	bool ErodeRegion(UE::Geometry::FDynamicMesh3& Panel, const FVictoriaWallOpening& Region, FVictoriaWallWorkStats& Stats)
	{
		using namespace UE::Geometry;
		const FVector Axis = (Region.Exit - Region.Entry).GetSafeNormal();
		FCylinderGenerator Shape;
		Shape.bCapped = true;
		Shape.AngleSamples = WallBoreSides;
		Shape.Radius[0] = Region.Radius;
		Shape.Radius[1] = Region.Radius * (Region.bThrough ? 1.12 : .55);
		Shape.Height = FVector::Distance(Region.Entry, Region.Exit) + (Region.bThrough ? 2. : 1.);
		Shape.Generate();
		FRandomStream Noise(GetTypeHash(Region.Entry));
		const double Phase = Noise.FRandRange(-UE_PI / WallBoreSides, UE_PI / WallBoreSides);
		const double Sin = FMath::Sin(Phase), Cos = FMath::Cos(Phase);
		double Rim[WallBoreSides];
		for (double& Scale : Rim) Scale = Noise.FRandRange(1.f, float(WallRimMax));
		for (auto& Vertex : Shape.Vertices)
		{
			const int32 Side = (FMath::RoundToInt(FMath::Atan2(Vertex.Y, Vertex.X) * WallBoreSides / UE_TWO_PI) +
				WallBoreSides) % WallBoreSides;
			const double X = Vertex.X * Rim[Side], Y = Vertex.Y * Rim[Side];
			Vertex.X = (X * Cos - Y * Sin) * Region.Stretch;
			Vertex.Y = (X * Sin + Y * Cos) / Region.Stretch;
		}
		FDynamicMesh3 Cutter(&Shape), Result;
		MeshTransforms::ApplyTransform(Cutter,
			FTransform(FQuat::FindBetweenNormals(FVector::UpVector, Axis), Region.Entry - Axis));
		if (Cutter.HasAttributes() && Cutter.Attributes()->PrimaryNormals())
			FMeshNormals::InitializeOverlayToPerTriangleNormals(Cutter.Attributes()->PrimaryNormals());
		FMeshBoolean Operation(&Panel, &Cutter, &Result, FMeshBoolean::EBooleanOp::Difference);
		Operation.bSimplifyAlongNewEdges = true;
		++Stats.BooleanOperations;
		if (!Operation.Compute() || Result.TriangleCount() == 0 || !Result.IsClosed())
		{
			bool bRepaired = false;
			for (double Factor : {.1, 10.})
			{
				FDynamicMesh3 Retried;
				FMeshBoolean Retry(&Panel, &Cutter, &Retried, FMeshBoolean::EBooleanOp::Difference);
				Retry.SnapTolerance = Operation.SnapTolerance * Factor;
				Retry.bCollapseDegenerateEdgesOnCut = false;
				Retry.bSimplifyAlongNewEdges = false;
				++Stats.BooleanOperations;
				++Stats.RetriedOperations;
				if (!Retry.Compute() || Retried.TriangleCount() == 0 || !Retried.IsClosed()) continue;
				Result = MoveTemp(Retried);
				bRepaired = true;
				break;
			}
			if (!bRepaired) return false;
		}
		Panel = MoveTemp(Result);
		return true;
	}

	bool ReleaseIslands(UE::Geometry::FDynamicMesh3& Panel, const FTransform& Frame, FVector Size,
		double MaxExtent, TArray<FVictoriaWallFragment>& Fragments, TArray<FVictoriaWallOpening>& Openings)
	{
		using namespace UE::Geometry;
		if (MaxExtent <= 0.) return true;
		const int32 Thin = Size.X < Size.Y ? (Size.X < Size.Z ? 0 : 2) : (Size.Y < Size.Z ? 1 : 2);
		FVector Unit = FVector::ZeroVector;
		Unit[Thin] = 1.;
		const FVector Normal = Frame.TransformVectorNoScale(Unit);
		FMeshConnectedComponents Connected(&Panel);
		Connected.FindConnectedTriangles();
		TArray<int32> Removed;
		for (const auto& Component : Connected.Components)
		{
			FBox Bounds(ForceInit);
			bool bAnchored = false;
			for (int32 ID : Component.Indices)
			{
				const auto Triangle = Panel.GetTriangle(ID);
				for (int32 Corner = 0; Corner < 3; ++Corner)
				{
					const FVector Vertex(Panel.GetVertex(Triangle[Corner]));
					Bounds += Vertex;
					const FVector Local = Frame.InverseTransformPosition(Vertex);
					for (int32 Axis = 0; Axis < 3; ++Axis)
						if (Axis != Thin && FMath::Abs(Local[Axis]) >= Size[Axis] * .5 - .05) bAnchored = true;
				}
			}
			if (bAnchored || Bounds.GetExtent().GetMax() > MaxExtent || Component.Indices.Num() > 2048) continue;
			if (Fragments.Num() >= 128) return false;
			FDynamicSubmesh3 Extract(&Panel, Component.Indices);
			if (!Extract.GetSubmesh().IsClosed()) return false;
			auto& Fragment = Fragments.AddDefaulted_GetRef();
			Fragment.Mesh = MoveTemp(Extract.GetSubmesh());
			Fragment.Bounds = Bounds;
			Removed.Append(Component.Indices);
			FVictoriaWallOpening Opening;
			const FVector Center = Bounds.GetCenter() + Normal * (Frame.GetLocation() - Bounds.GetCenter()).Dot(Normal);
			Opening.Entry = Center - Normal * (Size[Thin] * .5 + .05);
			Opening.Exit = Center + Normal * (Size[Thin] * .5 + .05);
			Opening.Radius = Bounds.GetExtent().Length();
			Openings.Add(Opening);
		}
		FDynamicMeshEditor Editor(&Panel);
		Editor.RemoveTriangles(Removed, true);
		return Panel.TriangleCount() > 0 && Panel.IsClosed();
	}
}

bool FVictoriaWallOpening::Contains(FVector Point, FVector Direction, FVector End, FVector& OutExit) const
{
	const FVector Axis = (Exit - Entry).GetSafeNormal();
	const double Dot = Direction.Dot(Axis);
	if (FMath::Abs(Dot) < .01 || FVector::Distance(Entry, Exit) < .1) return false;
	const double Along = (Point - Entry).Dot(Axis);
	const double Length = FVector::Distance(Entry, Exit);
	if (Along < -.5 || Along > Length + .5) return false;
	const double T0 = (Entry - Point).Dot(Axis) / Dot;
	const double T1 = (Exit - Point).Dot(Axis) / Dot;
	const double T = FMath::Max(T0, T1);
	if (T <= 0. || T > FVector::Distance(Point, End)) return false;
	const FVector A = Point + Direction * T0, B = Point + Direction * T1;
	const double Limit = FMath::Square(Radius * 4.);
	if (FVector::DistSquared(A, Entry) > Limit || FVector::DistSquared(B, Exit) > Limit) return false;
	OutExit = Point + Direction * T;
	return true;
}

AVictoriaDamageableWall::AVictoriaDamageableWall()
{
	WallDamage = CreateDefaultSubobject<UVictoriaWallDamage>(TEXT("WallDamage"));
	Backing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Backing"));
	Backing->SetupAttachment(GetStaticMeshComponent());
	Framing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Framing"));
	Framing->SetupAttachment(GetStaticMeshComponent());
}

bool UVictoriaWallDamage::Handles(UStaticMeshComponent* Mesh) const
{
	const auto* Body = Mesh && Mesh->GetStaticMesh() ? Mesh->GetStaticMesh()->GetBodySetup() : nullptr;
	return Body && Body->AggGeom.BoxElems.Num() == 1 && Body->AggGeom.GetElementCount() == 1 &&
		Mesh->GetOwner() == GetOwner() && Mesh->GetComponentScale().Equals(FVector::OneVector, .001) &&
		(Mesh->IsVisible() || Layers.Contains(Mesh)) &&
		(LayerComponents.IsEmpty() || LayerComponents.Contains(Mesh->GetFName()));
}

int32 UVictoriaWallDamage::GetOpeningCount(UStaticMeshComponent* Mesh) const
{
	const auto* Layer = Layers.Find(Mesh);
	return Layer ? Layer->Openings.FilterByPredicate([](const auto& Region) { return Region.bThrough; }).Num() : 0;
}

int32 UVictoriaWallDamage::GetDamageRegionCount(UStaticMeshComponent* Mesh) const
{
	const auto* Layer = Layers.Find(Mesh);
	return Layer ? Layer->Openings.Num() : 0;
}

UDynamicMeshComponent* UVictoriaWallDamage::GetDamageVisual(UStaticMeshComponent* Mesh) const
{
	const auto Found = GetDamageVisuals(Mesh);
	return Found.IsEmpty() ? nullptr : Found[0];
}

TArray<UDynamicMeshComponent*> UVictoriaWallDamage::GetDamageVisuals(UStaticMeshComponent* Mesh) const
{
	TArray<UDynamicMeshComponent*> Result;
	const auto* Layer = Layers.Find(Mesh);
	if (!Layer) return Result;
	if (auto* Visual = Layer->Visual.Get()) Result.Add(Visual);
	for (const auto& Item : Layer->Tiles)
		if (auto* Visual = Item.Get()) Result.Add(Visual);
	return Result;
}

FVictoriaWallWorkStats UVictoriaWallDamage::GetWorkStats(UStaticMeshComponent* Mesh) const
{
	const auto* Layer = Layers.Find(Mesh);
	return Layer ? Layer->Stats : FVictoriaWallWorkStats();
}

bool UVictoriaWallDamage::Freeze(UStaticMeshComponent* Mesh)
{
	auto* Layer = Layers.Find(Mesh);
	if (!Layer || Layer->bWorking || Layer->bDirty) return false;
	// Only the pending copy of a grid is dropped. The committed cells answer bullet queries and its
	// tile cache is small; discarding that would force every tile to rebuild on the next hit.
	Layer->GridRequested.Reset();
	Layer->bFrozen = Layer->Stats.bFrozen = true;
	return true;
}

bool UVictoriaWallDamage::HasPendingWork() const
{
	for (const auto& Pair : Layers)
		if (Pair.Value.bWorking || Pair.Value.bDirty) return true;
	return false;
}

bool UVictoriaWallDamage::TraceOpening(UStaticMeshComponent* Mesh, FVector Point, FVector Direction,
	FVector End, FVector& Exit) const
{
	const auto* Layer = Layers.Find(Mesh);
	if (!Layer || !Layer->Query || Layer->Source.Get() != Mesh->GetStaticMesh() || Mesh->ComponentHasTag("Bulletproof") ||
		GetOwner()->ActorHasTag("Bulletproof")) return false;
	const auto& Transform = Mesh->GetComponentTransform();
	const FVector P = Transform.InverseTransformPosition(Point);
	const FVector D = Transform.InverseTransformVector(Direction).GetSafeNormal();
	if (Layer->Query->Grid)
	{
		FVector LocalExit;
		if (!Layer->Query->Grid->Trace(P, D, Transform.InverseTransformPosition(End), LocalExit)) return false;
		Exit = Transform.TransformPosition(LocalExit);
		return true;
	}
	for (const auto& Opening : Layer->Openings)
	{
		FVector LocalExit;
		if (Opening.bThrough && Opening.Contains(P, D, Transform.InverseTransformPosition(End), LocalExit) &&
			Layer->Query->Tree.FindNearestHitTriangle(FRay3d(P - D * .25, D)) < 0)
		{
			Exit = Transform.TransformPosition(LocalExit);
			return true;
		}
	}
	return false;
}

void UVictoriaWallDamage::Strike(UStaticMeshComponent* Mesh, FVector Point, FVector Direction,
	const FHitResult* Exit, float Radius, EPhysicalSurface Surface)
{
	if (!Handles(Mesh) || Mesh->ComponentHasTag("Bulletproof") || GetOwner()->ActorHasTag("Bulletproof")) return;
	const bool bTimber = Surface == SurfaceType12 || Surface == SurfaceType13;
	const bool bSoft = Surface == SurfaceType10 || Surface == SurfaceType11 || bTimber;
	if (!bSoft && Surface != SurfaceType17 && Surface != SurfaceType18) return;
	ScatterChips(Mesh, Point, -Direction);
	const bool bThrough = Exit != nullptr;
	if (bThrough) ScatterChips(Mesh, Exit->ImpactPoint, Direction);
	auto* Surfaces = GetWorld()->GetSubsystem<UVictoriaSurfaces>();
	const auto& Settings = Surfaces->GetSettings().Wall;
	const auto& Profile = bTimber ? Settings.Timber : bSoft ? Settings.Drywall : Settings.Masonry;
	if (Settings.MaxCutsPerLayer <= 0) return;
	const auto& Transform = Mesh->GetComponentTransform();
	const FVector P = Transform.InverseTransformPosition(Point);
	const auto& Box = Mesh->GetStaticMesh()->GetBodySetup()->AggGeom.BoxElems[0];
	const FVector Size(Box.X, Box.Y, Box.Z);
	const FVector FaceDistance = (Box.Rotation.UnrotateVector(P - Box.Center).GetAbs() - Size * .5).GetAbs();
	const int32 Thin = FaceDistance.X < FaceDistance.Y ? (FaceDistance.X < FaceDistance.Z ? 0 : 2) :
		(FaceDistance.Y < FaceDistance.Z ? 1 : 2);
	const double Thickness = Size[Thin];
	const double MaxDepth = FMath::Min(FMath::Clamp(double(Profile.MaxDepth), 0., 3.), Thickness * .2);
	if (Thickness <= .01 || (!bThrough && MaxDepth <= .01)) return;
	auto* Layer = Layers.Find(Mesh);
	// A stopped round must not commit an untouched grid panel to the boolean backend.
	if (!Layer && !bThrough && bSoft && !bTimber && Thickness <= 5. && Mesh->ComponentHasTag("VictoriaWallGrid")) return;
	if (!Layer)
	{
		const auto* Data = Mesh->GetStaticMesh()->GetRenderData();
		if (!Data || !Data->LODResources.IsValidIndex(Data->CurrentFirstLODIdx)) return;
		const auto& LOD = Data->LODResources[Data->CurrentFirstLODIdx];
		if (!LOD.VertexBuffers.StaticMeshVertexBuffer.GetAllowCPUAccess() || !LOD.GetNumVertices() ||
			int32(LOD.IndexBuffer.GetNumIndices() / 3) > FMath::Clamp(Settings.MaxSourceTriangles, 12, 50000) ||
			!Surfaces->ReserveWallLayer(Mesh)) return;
		Layer = &Layers.Add(Mesh);
		Layer->Source = Mesh->GetStaticMesh();
	}
	if (Layer->Source.Get() != Mesh->GetStaticMesh()) return;
	// Marks this layer as the most recently hit, taking a slot back if it was frozen.
	if (!Surfaces->ReserveWallLayer(Mesh)) return;
	if (Layer->bFrozen)
	{
		if (Layer->Query && Layer->Query->Grid)
		{
			Layer->GridRequested = MakeShared<FVictoriaWallGrid, ESPMode::ThreadSafe>(*Layer->Query->Grid);
			Layer->GridRequested->ReleasedCells.Empty();
		}
		Layer->bFrozen = Layer->Stats.bFrozen = false;
	}
	FVector Unit = FVector::ZeroVector;
	Unit[Thin] = 1.;
	const FVector Normal = Box.Rotation.RotateVector(Unit);
	if (Layer->Requested.IsEmpty())
	{
		Layer->bDetachIslands = Surface == SurfaceType10 || Surface == SurfaceType11;
		Layer->ReleaseNormal = (P - Box.Center).Dot(Normal) >= 0. ? Normal : -Normal;
	}
	const double RadiusScale = FMath::Clamp(double(Profile.RadiusScale), .25, 4.);
	const double MaxRadius = FMath::Clamp(double(Profile.MaxRadius) * RadiusScale, .2, 16.);
	const double BaseRadius = FMath::Clamp(double(Radius), .2, 1.25);
	const double ShotRadius = FMath::Min(MaxRadius, BaseRadius * RadiusScale);
	FVictoriaWallOpening Region;
	Region.bThrough = bThrough;
	Region.Stretch = bTimber ? 1.5 : 1.;
	Region.Radius = ShotRadius;
	if (bThrough)
	{
		const FVector Q = Transform.InverseTransformPosition(Exit->ImpactPoint);
		const FVector Mid = (P + Q) * .5;
		const FVector Center = Mid + Normal * (Box.Center - Mid).Dot(Normal);
		Region.Entry = Center - Normal * (Thickness * .5 + .05);
		Region.Exit = Center + Normal * (Thickness * .5 + .05);
		Region.Radius = FMath::Min(MaxRadius, ShotRadius + FVector::VectorPlaneProject(Q - P, Normal).Length() * .5);
	}
	else
	{
		const FVector Inward = Normal * (Transform.InverseTransformVector(Direction).Dot(Normal) >= 0. ? 1. : -1.);
		Region.Entry = P;
		Region.Exit = P + Inward * FMath::Min(.2, MaxDepth);
	}
	if (!Layer->GridRequested && !Layer->Query && Layer->Requested.IsEmpty() &&
		Mesh->ComponentHasTag("VictoriaWallGrid") && bThrough && !bTimber && Thickness <= 5.)
	{
		const auto& LOD = Mesh->GetStaticMesh()->GetRenderData()->LODResources[Mesh->GetStaticMesh()->GetRenderData()->CurrentFirstLODIdx];
		bool bBox = LOD.IndexBuffer.GetNumIndices() == 36 && Mesh->GetNumMaterials() == 1;
		for (uint32 I = 0; I < LOD.VertexBuffers.PositionVertexBuffer.GetNumVertices() && bBox; ++I)
		{
			const FVector Vertex = Box.GetTransform().InverseTransformPosition(FVector(LOD.VertexBuffers.PositionVertexBuffer.VertexPosition(I)));
			bBox = (Vertex.GetAbs() - Size * .5).GetAbs().GetMax() < .001;
		}
		auto Grid = MakeShared<FVictoriaWallGrid, ESPMode::ThreadSafe>();
		if (bBox && Grid->Initialize(Box.GetTransform(), Size, Settings.GridCellSize,
			FMath::Clamp(Settings.MaxGridCells, 1024, 2097152), Settings.GridTileCells)) Layer->GridRequested = Grid;
	}
	if (Layer->GridRequested)
	{
		const double Missing = Layer->GridRequested->MissingArea(Region.Entry, Region.Radius * 2.4) /
			(UE_PI * FMath::Square(Region.Radius));
		Region.Radius = FMath::Min(MaxRadius, Region.Radius * FMath::Min(double(Settings.ClusterMaxScale),
			1. + Settings.ClusterGrowth * Missing));
		if (!bThrough || Thin != Layer->GridRequested->Thin ||
			FMath::Abs(Transform.InverseTransformVector(Direction).GetSafeNormal().Dot(Normal)) < .5 ||
			(!Layer->GridRequested->Carve(Region.Entry, Region.Radius) && Layer->GridRequested->Dirty.CountSetBits() == 0)) return;
		Layer->bHoles = true;
		Layer->bDirty = true;
		if (!GetWorld()->GetTimerManager().IsTimerActive(WorkTimer))
			GetWorld()->GetTimerManager().SetTimer(WorkTimer, this, &ThisClass::ProcessCuts,
				FMath::Clamp(Settings.UpdateSeconds, .02f, .5f), false);
		return;
	}
	const FVector Axis = (Region.Exit - Region.Entry).GetSafeNormal();
	double Missing = 0.;
	for (const auto& Old : Layer->Requested)
		if (FMath::Abs((Region.Entry - Old.Entry).Dot(Axis)) < Thickness &&
			FVector::VectorPlaneProject(Region.Entry - Old.Entry, Axis).Length() < ShotRadius * 3.)
			Missing += FMath::Square(Old.Radius / ShotRadius);
	Region.Radius = FMath::Min(MaxRadius, Region.Radius * FMath::Min(double(Settings.ClusterMaxScale),
		1. + Settings.ClusterGrowth * Missing));
	int32 Nearest = INDEX_NONE;
	double Distance = TNumericLimits<double>::Max();
	for (int32 i = 0; i < Layer->Requested.Num(); ++i)
	{
		const auto& Old = Layer->Requested[i];
		const FVector Delta = Region.Entry - Old.Entry;
		const double D = FVector::VectorPlaneProject(Delta, Axis).Length();
		if (Old.bThrough == bThrough && (Old.Exit - Old.Entry).GetSafeNormal().Dot(Axis) > .99 &&
			FMath::Abs(Delta.Dot(Axis)) < .5 && D < Distance &&
			D <= Old.Radius + FMath::Clamp(double(Profile.InfluenceRadius) * RadiusScale, 0., 16.) &&
			(D + Region.Radius) * Region.Stretch <= MaxRadius)
		{
			Nearest = i;
			Distance = D;
		}
	}
	if (Nearest != INDEX_NONE)
	{
		const auto Old = Layer->Requested[Nearest];
		const double Growth = FMath::Clamp(double(Profile.GrowthArea), 0., 32.) * FMath::Square(ShotRadius / .75);
		const double NewRadius = FMath::Min(MaxRadius, FMath::Max((Distance + Region.Radius) * Region.Stretch,
			FMath::Sqrt(Old.Radius * Old.Radius + Growth)));
		const double NewDepth = FMath::Min(MaxDepth, FVector::Distance(Old.Entry, Old.Exit) + .15 * BaseRadius / .75);
		if (NewRadius <= Old.Radius + .001 && (bThrough || NewDepth <= FVector::Distance(Old.Entry, Old.Exit) + .001)) return;
		Region = Old;
		Region.Radius = NewRadius;
		if (!bThrough) Region.Exit = Region.Entry + Axis * NewDepth;
		Layer->Requested.RemoveAt(Nearest);
	}
	else if (Layer->Requested.Num() >= FMath::Clamp(Settings.MaxCutsPerLayer, 0, 128)) return;
	Layer->Requested.Add(Region);
	Layer->bDirty = true;
	Layer->bHoles |= Region.bThrough;
	if (!GetWorld()->GetTimerManager().IsTimerActive(WorkTimer))
		GetWorld()->GetTimerManager().SetTimer(WorkTimer, this, &ThisClass::ProcessCuts,
			FMath::Clamp(Settings.UpdateSeconds, .02f, .5f), false);
}

void UVictoriaWallDamage::QueueImpactCleanup()
{
	if (bImpactCleanupQueued) return;
	bImpactCleanupQueued = true;
	ImpactTimer = GetWorld()->GetTimerManager().SetTimerForNextTick(
		FTimerDelegate::CreateUObject(this, &ThisClass::CleanupImpacts));
}

void UVictoriaWallDamage::CleanupImpacts()
{
	bImpactCleanupQueued = false;
	Marks.RemoveAllSwap([](const auto& Mark) { return !Mark.IsValid(); });
	auto* Surfaces = GetWorld()->GetSubsystem<UVictoriaSurfaces>();
	const int32 Limit = FMath::Clamp(Surfaces->GetSettings().Wall.MaxImpactMarks, 0, 96);
	TArray<UDecalComponent*> Attached;
	GetOwner()->GetComponents(Attached);
	for (auto* Mark : Attached)
	{
		if (!IsValid(Mark) || !Mark->bAllowAnyoneToDestroyMe || Mark->GetDecalMaterial() != Surfaces->ImpactDecal) continue;
		const auto* Layer = Layers.Find(Cast<UStaticMeshComponent>(Mark->GetAttachParent()));
		if (Layer && Layer->bHoles)
		{
			Marks.Remove(Mark);
			Mark->DestroyComponent();
			continue;
		}
		if (Marks.Contains(Mark)) continue;
		Mark->ComponentTags.AddUnique("VictoriaWallImpact");
		const bool bDuplicate = Marks.ContainsByPredicate([Mark](const auto& Old)
		{
			return Old.IsValid() && Old->GetAttachParent() == Mark->GetAttachParent() &&
				FVector::DistSquared(Old->GetComponentLocation(), Mark->GetComponentLocation()) < 4. &&
				Old->GetForwardVector().Dot(Mark->GetForwardVector()) > .9;
		});
		if (bDuplicate || !Limit)
		{
			Mark->DestroyComponent();
			continue;
		}
		if (Marks.Num() >= Limit)
		{
			if (Marks[0].IsValid()) Marks[0]->DestroyComponent();
			Marks.RemoveAt(0);
		}
		Marks.Add(Mark);
		Surfaces->AddWallImpact(Mark);
	}
}

void UVictoriaWallDamage::ProcessCuts()
{
	using namespace UE::Geometry;
	auto* Surfaces = GetWorld()->GetSubsystem<UVictoriaSurfaces>();
	bool bRetry = false;
	for (auto It = Layers.CreateIterator(); It; ++It)
	{
		auto* Source = It.Key().Get();
		if (Source && Source->GetStaticMesh() == It.Value().Source.Get()) continue;
		TArray<TWeakObjectPtr<UDynamicMeshComponent>> Old = It.Value().Tiles;
		Old.Add(It.Value().Visual);
		for (const auto& Slot : Old)
			if (auto* Visual = Slot.Get())
			{
				Visuals.Remove(Visual);
				Visual->DestroyComponent();
			}
		if (Source)
		{
			Source->SetVisibility(true);
			Surfaces->ReleaseWallLayer(Source);
		}
		It.RemoveCurrent();
	}
	for (auto& Pair : Layers)
	{
		auto* Source = Pair.Key.Get();
		auto& Layer = Pair.Value;
		if (!Source || Layer.bWorking || !Layer.bDirty) continue;
		if (!Surfaces->BeginWallCut())
		{
			bRetry = true;
			continue;
		}
		const auto* Data = Source->GetStaticMesh()->GetRenderData();
		if (!Data || !Data->LODResources.IsValidIndex(Data->CurrentFirstLODIdx))
		{
			Layer.bDirty = false;
			Surfaces->EndWallCut();
			continue;
		}
		Layer.bWorking = true;
		Layer.bDirty = false;
		TRefCountPtr<const FStaticMeshLODResources> LOD = &Data->LODResources[Data->CurrentFirstLODIdx];
		const int32 TriangleLimit = FMath::Clamp(Surfaces->GetSettings().Wall.MaxResultTriangles, 12, 100000);
		const auto& Box = Source->GetStaticMesh()->GetBodySetup()->AggGeom.BoxElems[0];
		const FTransform Frame = Box.GetTransform();
		const FVector Size(Box.X, Box.Y, Box.Z);
		const double IslandExtent = Layer.bDetachIslands ? FMath::Clamp(double(Surfaces->GetSettings().Wall.MaxDetachedExtent), 0., 15.) : 0.;
		TSharedPtr<FVictoriaWallGrid, ESPMode::ThreadSafe> Grid;
		if (Layer.GridRequested)
		{
			Grid = MakeShared<FVictoriaWallGrid, ESPMode::ThreadSafe>(*Layer.GridRequested);
			Layer.GridRequested->Dirty.Init(false, Grid->Dirty.Num());
			Layer.GridRequested->bCheckConnectivity = false;
		}
		AsyncTask(ENamedThreads::AnyBackgroundThreadNormalTask,
			[Weak = TWeakObjectPtr<UVictoriaWallDamage>(this), Source = Pair.Key,
			 World = TWeakObjectPtr<UVictoriaSurfaces>(Surfaces), Epoch = Generation,
			 Asset = Layer.Source, LOD, TriangleLimit, Frame, Size, IslandExtent, Previous = Layer.Query, Regions = Layer.Requested, Grid]() mutable
		{
			const double Started = FPlatformTime::Seconds();
			FVictoriaWallWorkStats Stats;
			Stats.Jobs = 1;
			FDynamicMesh3 Panel;
			bool bSuccess = true;
			int32 Triangles = 0;
			TSharedPtr<FVictoriaWallMeshQuery, ESPMode::ThreadSafe> Query;
			if (Grid)
			{
				TArray<FVictoriaWallFragment> Fragments;
				TArray<FVictoriaWallTileMesh> Tiles;
				Stats.ConnectivityPasses = Grid->bCheckConnectivity ? 1 : 0;
				bSuccess = Grid->Build(Previous ? Previous->Grid.Get() : nullptr, TriangleLimit, IslandExtent,
					Tiles, Fragments, Stats.BuiltTiles);
				Stats.LabeledTiles = Grid->LabeledTiles;
				if (bSuccess)
				{
					Triangles = Grid->Triangles;
					Query = MakeShared<FVictoriaWallMeshQuery, ESPMode::ThreadSafe>(MoveTemp(Panel));
					Query->Grid = Grid;
					Query->Tiles = MoveTemp(Tiles);
					Query->Fragments = MoveTemp(Fragments);
					Stats.GridCells = Grid->Solid.Num();
					Stats.RemovedCells = Grid->RemovedCells();
					Stats.GridBytes = Grid->AllocatedBytes();
				}
			}
			else
			{
				if (Previous) Panel = Previous->Mesh;
				else
				{
					Stats.SourceConversions = 1;
					bSuccess = FStaticMeshLODResourcesToDynamicMesh::Convert(LOD.GetReference(), {}, Panel);
					if (bSuccess && !Panel.IsClosed())
					{
						FMergeCoincidentMeshEdges Weld(&Panel);
						Weld.OnlyUniquePairs = true;
						bSuccess = Weld.Apply() && Panel.IsClosed();
					}
				}
				for (const auto& Region : Regions)
				{
					if (!bSuccess) break;
					if (Previous && Previous->Cuts.ContainsByPredicate([&Region](const auto& Old)
						{ return Old.Entry.Equals(Region.Entry, 1.e-6) && Old.Exit.Equals(Region.Exit, 1.e-6) &&
							Old.bThrough == Region.bThrough && FMath::IsNearlyEqual(Old.Radius, Region.Radius, 1.e-6) &&
							FMath::IsNearlyEqual(Old.Stretch, Region.Stretch, 1.e-6); })) continue;
					bSuccess = ErodeRegion(Panel, Region, Stats) && Panel.TriangleCount() <= TriangleLimit;
				}
				TArray<FVictoriaWallFragment> Fragments;
				TArray<FVictoriaWallOpening> Openings = Regions;
				if (Previous) Openings.Append(Previous->DetachedOpenings);
				if (bSuccess) bSuccess = ReleaseIslands(Panel, Frame, Size, IslandExtent, Fragments, Openings) &&
					Openings.Num() - Regions.Num() <= 128;
				if (bSuccess)
				{
					Query = MakeShared<FVictoriaWallMeshQuery, ESPMode::ThreadSafe>(MoveTemp(Panel));
					Query->Fragments = MoveTemp(Fragments);
					Query->DetachedOpenings.Append(Openings.GetData() + Regions.Num(), Openings.Num() - Regions.Num());
					Query->Cuts = MoveTemp(Regions);
					Query->Openings = MoveTemp(Openings);
				}
			}
			TSharedPtr<FDynamicMesh3, ESPMode::ThreadSafe> RenderMesh;
			if (Query && !Grid)
			{
				RenderMesh = MakeShared<FDynamicMesh3, ESPMode::ThreadSafe>(Query->Mesh);
				Triangles = Query->Mesh.TriangleCount();
			}
			Stats.FailedJobs = bSuccess ? 0 : 1;
			Stats.ResultTriangles = Triangles;
			Stats.WorkerMilliseconds = (FPlatformTime::Seconds() - Started) * 1000.;
			AsyncTask(ENamedThreads::GameThread,
				[Weak, Source, World, Epoch, Asset, Query, RenderMesh, Stats]() mutable
			{
				if (World.IsValid()) World->EndWallCut();
				auto* Damage = Weak.Get();
				if (!Damage || !Damage->IsRegistered() || Damage->Generation != Epoch) return;
				if (!Source.IsValid())
				{
					Damage->ProcessCuts();
					return;
				}
				auto* Layer = Damage->Layers.Find(Source);
				if (!Layer) return;
				Layer->bWorking = false;
				Layer->Stats.Jobs += Stats.Jobs;
				Layer->Stats.BooleanOperations += Stats.BooleanOperations;
				Layer->Stats.RetriedOperations += Stats.RetriedOperations;
				Layer->Stats.SourceConversions += Stats.SourceConversions;
				Layer->Stats.FailedJobs += Stats.FailedJobs;
				Layer->Stats.BuiltTiles += Stats.BuiltTiles;
				Layer->Stats.ConnectivityPasses += Stats.ConnectivityPasses;
				Layer->Stats.LabeledTiles += Stats.LabeledTiles;
				if (!Query && Layer->GridRequested)
				{
					Layer->GridRequested->Dirty.Init(true, Layer->GridRequested->Dirty.Num());
					Layer->GridRequested->bCheckConnectivity = true;
				}
				Layer->Stats.WorkerMilliseconds += Stats.WorkerMilliseconds;
				Layer->Stats.MaxWorkerMilliseconds = FMath::Max(Layer->Stats.MaxWorkerMilliseconds, Stats.WorkerMilliseconds);
				if (Source->GetStaticMesh() == Asset.Get() && Query)
				{
					auto Show = [&](TWeakObjectPtr<UDynamicMeshComponent>& Slot, FDynamicMesh3&& Mesh)
					{
						TObjectPtr<UDynamicMeshComponent> Visual = Slot.Get();
						const bool bNew = !Visual;
						VictoriaDamageGeometry::ShowCuts(Source.Get(), Visual, MoveTemp(Mesh));
						if (bNew)
						{
							MaskInk(Visual);
							Damage->Visuals.Add(Visual);
						}
						Slot = Visual;
					};
					// Changed tiles and the query are swapped within this one game-thread task.
					if (Query->Grid)
					{
						Layer->Tiles.SetNum(Query->Grid->Tiles.Num());
						for (auto& Item : Query->Tiles) Show(Layer->Tiles[Item.Tile], MoveTemp(Item.Mesh));
						Layer->Stats.PublishedTiles += Query->Tiles.Num();
						Query->Tiles.Empty();
					}
					else Show(Layer->Visual, MoveTemp(*RenderMesh));
					Layer->Query = Query;
					Layer->Stats.ResultTriangles = Stats.ResultTriangles;
					Layer->Stats.GridCells = Stats.GridCells;
					Layer->Stats.RemovedCells = Stats.RemovedCells;
					Layer->Stats.GridBytes = Stats.GridBytes;
					if (Query->Grid && Layer->GridRequested)
						for (int32 I : Query->Grid->ReleasedCells) Layer->GridRequested->Solid[I] = false;
					Layer->Openings = Query->Openings;
					const int32 Limit = World.IsValid() ? FMath::Clamp(World->GetSettings().Wall.MaxDetachedPiecesPerLayer, 0, 64) : 0;
					for (const auto& Fragment : Query->Fragments)
					{
						if (Layer->ReleasedBounds.Num() >= Limit || Layer->ReleasedBounds.ContainsByPredicate([&Fragment](const FBox& Bounds)
							{ return Bounds.ExpandBy(.05).IsInsideOrOn(Fragment.Bounds.GetCenter()); })) continue;
						Layer->ReleasedBounds.Add(Fragment.Bounds);
						Damage->DropIsland(Source.Get(), Fragment, Layer->ReleaseNormal);
					}
					UE_LOG(LogVictoriaWallDamage, Verbose, TEXT("Updated %s: %d damage regions, %d triangles"),
						*Source->GetName(), Layer->Openings.Num(), Stats.ResultTriangles);
				}
				else if (!Query)
					UE_LOG(LogVictoriaWallDamage, Warning, TEXT("Retaining previous geometry/cover for %s: erosion failed or exceeded triangle budget"),
						*Source->GetName());
				Damage->ProcessCuts();
			});
		});
	}
	if (bRetry) GetWorld()->GetTimerManager().SetTimer(WorkTimer, this, &ThisClass::ProcessCuts, .02f, false);
}

void UVictoriaWallDamage::DropIsland(UStaticMeshComponent* Source, const FVictoriaWallFragment& Fragment, FVector Normal)
{
	using namespace UE::Geometry;
	auto* Surfaces = GetWorld()->GetSubsystem<UVictoriaSurfaces>();
	const auto& Settings = Surfaces->GetSettings().Wall;
	const int32 Limit = FMath::Clamp(Settings.MaxChipsPerAssembly, 0, 24);
	if (!Limit) return;
	Chips.RemoveAllSwap([](const auto& Piece) { return !Piece.IsValid(); });
	while (Chips.Num() >= Limit || !Surfaces->CanSpawnWallChip())
	{
		const int32 Old = Chips.IndexOfByPredicate([](const auto& Piece) { return Piece.IsValid() && !Piece->ActorHasTag("VictoriaWallIsland"); });
		if (Old == INDEX_NONE) return;
		Chips[Old]->Destroy();
		Chips.RemoveAt(Old);
	}
	auto* Piece = GetWorld()->SpawnActor<AActor>();
	if (!Piece) return;
	Chips.Add(Piece);
	Surfaces->AddWallChip(Piece);
	Piece->Tags.Append({"VictoriaWallChip", "VictoriaWallIsland"});
	Piece->SetLifeSpan(FMath::Clamp(Settings.DetachedSeconds, .1f, 3.f));
	auto* Body = NewObject<UBoxComponent>(Piece);
	Piece->SetRootComponent(Body);
	Body->SetMobility(EComponentMobility::Movable);
	const auto& Box = Source->GetStaticMesh()->GetBodySetup()->AggGeom.BoxElems[0];
	const double HalfDepth = FVector(Box.X, Box.Y, Box.Z).Dot(Box.Rotation.UnrotateVector(Normal).GetAbs()) * .5;
	const FVector Center = Fragment.Bounds.GetCenter();
	const FVector Offset = Normal * (HalfDepth + Fragment.Bounds.GetExtent().Dot(Normal.GetAbs()) + .5);
	Body->SetWorldLocationAndRotation(Source->GetComponentTransform().TransformPosition(Center + Offset), Source->GetComponentQuat());
	Body->InitBoxExtent(Fragment.Bounds.GetExtent().ComponentMax(FVector(.05)) * .9);
	Body->SetCanEverAffectNavigation(false);
	Body->SetCollisionObjectType(ECC_PhysicsBody);
	Body->SetCollisionResponseToAllChannels(ECR_Ignore);
	Body->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
	Body->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
	if (const auto* SourceBody = Source->GetBodyInstance()) Body->SetPhysMaterialOverride(SourceBody->GetSimplePhysicalMaterial());
	Body->RegisterComponent();
	auto* Visual = NewObject<UDynamicMeshComponent>(Piece);
	Visual->SetupAttachment(Body);
	Visual->SetCanEverAffectNavigation(false);
	Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Visual->SetDeferredCollisionUpdatesEnabled(true, false);
	for (int32 Slot = 0; Slot < Source->GetNumMaterials(); ++Slot) Visual->SetMaterial(Slot, Source->GetMaterial(Slot));
	Visual->RegisterComponent();
	FDynamicMesh3 Mesh(Fragment.Mesh);
	MeshTransforms::Translate(Mesh, -Center);
	Visual->SetMesh(MoveTemp(Mesh));
	Body->SetSimulatePhysics(true);
	Body->SetMassOverrideInKg(NAME_None, .05f);
	Body->SetPhysicsLinearVelocity(Source->GetComponentTransform().TransformVectorNoScale(Normal) * 15.);
	UE_LOG(LogVictoriaWallDamage, Verbose, TEXT("Released facing island from %s: %d triangles"), *Source->GetName(), Fragment.Mesh.TriangleCount());
}

void UVictoriaWallDamage::ScatterChips(UStaticMeshComponent* Mesh, FVector Point, FVector Direction)
{
	if (!ChipMesh) return;
	auto* Surfaces = GetWorld()->GetSubsystem<UVictoriaSurfaces>();
	const auto& Settings = Surfaces->GetSettings().Wall;
	Chips.RemoveAllSwap([](const auto& Piece) { return !Piece.IsValid(); });
	for (int32 i = 0; i < 3 && Chips.Num() < FMath::Clamp(Settings.MaxChipsPerAssembly, 0, 24) &&
		Surfaces->CanSpawnWallChip(); ++i)
	{
		const FVector Scatter = FMath::VRand();
		auto* Piece = GetWorld()->SpawnActor<AStaticMeshActor>(Point + Direction * 2., Scatter.Rotation());
		if (!Piece) continue;
		Chips.Add(Piece);
		Surfaces->AddWallChip(Piece);
		Piece->Tags.Add("VictoriaWallChip");
		Piece->SetLifeSpan(FMath::Clamp(Settings.ChipSeconds, .1f, 3.f));
		auto* Chip = Piece->GetStaticMeshComponent();
		Chip->SetMobility(EComponentMobility::Movable);
		Chip->SetCanEverAffectNavigation(false);
		Chip->SetCastShadow(false);
		Chip->SetStaticMesh(ChipMesh);
		Chip->SetMaterial(0, Mesh->GetMaterial(0));
		if (const auto* Body = Mesh->GetBodyInstance()) Chip->SetPhysMaterialOverride(Body->GetSimplePhysicalMaterial());
		Chip->SetWorldScale3D(FVector(.7, 1.1, FMath::FRandRange(1.2, 2.5)));
		Chip->SetCollisionResponseToAllChannels(ECR_Ignore);
		Chip->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
		Chip->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
		Chip->SetSimulatePhysics(true);
		Chip->SetMassOverrideInKg(NAME_None, .003f);
		Chip->SetPhysicsLinearVelocity(Direction * 140. + Scatter * 100. + FVector(0, 0, 65));
		Chip->SetPhysicsAngularVelocityInDegrees(Scatter * 650.);
	}
}

void UVictoriaWallDamage::ResetDamage()
{
	++Generation;
	GetWorld()->GetTimerManager().ClearTimer(WorkTimer);
	GetWorld()->GetTimerManager().ClearTimer(ImpactTimer);
	bImpactCleanupQueued = false;
	auto* Surfaces = GetWorld()->GetSubsystem<UVictoriaSurfaces>();
	TArray<UDecalComponent*> Attached;
	GetOwner()->GetComponents(Attached);
	for (auto* Mark : Attached)
		if (Mark->ComponentHasTag("VictoriaWallImpact") || (Surfaces && Mark->bAllowAnyoneToDestroyMe &&
			Mark->GetDecalMaterial() == Surfaces->ImpactDecal)) Mark->DestroyComponent();
	Marks.Reset();
	for (auto& Pair : Layers)
		if (Pair.Key.IsValid())
		{
			Pair.Key->SetVisibility(true);
			if (Surfaces) Surfaces->ReleaseWallLayer(Pair.Key.Get());
		}
	for (auto Visual : Visuals)
		if (Visual) Visual->DestroyComponent();
	for (auto Piece : Chips)
		if (Piece.IsValid()) Piece->Destroy();
	Visuals.Reset();
	Layers.Reset();
	Chips.Reset();
}

void UVictoriaWallDamage::EndPlay(const EEndPlayReason::Type Reason)
{
	ResetDamage();
	Super::EndPlay(Reason);
}
