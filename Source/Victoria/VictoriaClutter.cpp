// Merged set-dressing clutter (actor tag VictoriaClutter): a shot removes the item it hits.
#include "VictoriaSurfaces.h"

#include "Components/DynamicMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAABBTree3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "DynamicMesh/Operations/MergeCoincidentMeshEdges.h"
#include "DynamicMeshEditor.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "Selections/MeshConnectedComponents.h"
#include "StaticMeshLODResourcesToDynamicMesh.h"
#include "StaticMeshResources.h"
#include "VictoriaWallDamage.h"

using namespace UE::Geometry;

namespace
{
	// Parts whose bounds touch belong to one item, so nothing is left floating on what broke.
	TArray<int32> ItemAt(const FDynamicMesh3& Mesh, int32 Struck)
	{
		FDynamicMesh3 Welded(Mesh);
		FMergeCoincidentMeshEdges Weld(&Welded);
		Weld.OnlyUniquePairs = false;
		Weld.Apply();
		FMeshConnectedComponents Connected(&Welded);
		Connected.FindConnectedTriangles();
		TArray<FBox> Bounds;
		int32 Start = INDEX_NONE;
		for (int32 I = 0; I < Connected.Components.Num(); ++I)
		{
			FBox Box(ForceInit);
			for (int32 ID : Connected.Components[I].Indices)
			{
				const auto Triangle = Welded.GetTriangle(ID);
				for (int32 Corner = 0; Corner < 3; ++Corner) Box += FVector(Welded.GetVertex(Triangle[Corner]));
				if (ID == Struck) Start = I;
			}
			Bounds.Add(Box.ExpandBy(.2));
		}
		TArray<int32> Triangles;
		if (Start == INDEX_NONE) return Triangles;
		TArray<int32> Queue{Start};
		TBitArray<> Taken(false, Bounds.Num());
		Taken[Start] = true;
		for (int32 Head = 0; Head < Queue.Num(); ++Head)
		{
			Triangles.Append(Connected.Components[Queue[Head]].Indices);
			for (int32 I = 0; I < Bounds.Num(); ++I)
				if (!Taken[I] && Bounds[I].Intersect(Bounds[Queue[Head]]))
				{
					Taken[I] = true;
					Queue.Add(I);
				}
		}
		return Triangles;
	}
}

void UVictoriaSurfaces::BreakClutter(UStaticMeshComponent* Source, FVector Start, FVector Direction, double Reach)
{
	TObjectPtr<UDynamicMeshComponent> Visual;
	for (auto* Part : TInlineComponentArray<UDynamicMeshComponent*>(Source->GetOwner()))
		if (Part->GetAttachParent() == Source) Visual = Part;

	FDynamicMesh3 Mesh;
	if (Visual) Mesh = *Visual->GetMesh();
	else
	{
		const auto* Data = Source->GetStaticMesh()->GetRenderData();
		if (!Data || !Data->LODResources.IsValidIndex(Data->CurrentFirstLODIdx)) return;
		const auto& LOD = Data->LODResources[Data->CurrentFirstLODIdx];
		if (!LOD.VertexBuffers.StaticMeshVertexBuffer.GetAllowCPUAccess() ||
			!FStaticMeshLODResourcesToDynamicMesh::Convert(&LOD, {}, Mesh)) return;
	}

	const FTransform& Transform = Source->GetComponentTransform();
	const FVector A = Transform.InverseTransformPosition(Start);
	const FVector B = Transform.InverseTransformPosition(Start + Direction * Reach);
	const FRay3d Ray(FVector3d(A), FVector3d((B - A).GetSafeNormal()));
	FDynamicMeshAABBTree3 Tree(&Mesh, true);
	const int32 Struck = Tree.FindNearestHitTriangle(Ray);
	if (Struck < 0) return;
	const double Distance = TMeshQueries<FDynamicMesh3>::TriangleIntersection(Mesh, Struck, Ray).RayParameter;
	if (Distance > FVector::Distance(A, B)) return;

	const int32 Slot = Mesh.HasAttributes() && Mesh.Attributes()->GetMaterialID()
		? Mesh.Attributes()->GetMaterialID()->GetValue(Struck) : 0;
	const TArray<int32> Item = ItemAt(Mesh, Struck);
	if (Item.IsEmpty()) return;
	FDynamicMeshEditor Editor(&Mesh);
	Editor.RemoveTriangles(Item, true);
	VictoriaDamageGeometry::ShowCuts(Source, Visual, MoveTemp(Mesh));

	const FVector Point = Transform.TransformPosition(A + FVector(Ray.Direction) * Distance);
	for (int32 I = 0; I < 6 && WoodChip && CanSpawnWallChip(); ++I)
	{
		const FVector Scatter = FMath::VRand();
		auto* Piece = GetWorld()->SpawnActor<AStaticMeshActor>(Point + Scatter * 2., Scatter.Rotation());
		if (!Piece) continue;
		AddWallChip(Piece);
		Piece->Tags.Add("VictoriaClutterPiece");
		Piece->SetLifeSpan(2.f);
		auto* Chip = Piece->GetStaticMeshComponent();
		Chip->SetMobility(EComponentMobility::Movable);
		Chip->SetCanEverAffectNavigation(false);
		Chip->SetStaticMesh(WoodChip);
		Chip->SetMaterial(0, Source->GetMaterial(Slot));
		Chip->SetCollisionResponseToAllChannels(ECR_Ignore);
		Chip->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
		Chip->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
		Chip->SetSimulatePhysics(true);
		Chip->SetMassOverrideInKg(NAME_None, .004f);
		Chip->SetPhysicsLinearVelocity(Direction * 80. + Scatter * 120. + FVector(0, 0, 90));
		Chip->SetPhysicsAngularVelocityInDegrees(Scatter * 650.);
	}
}
