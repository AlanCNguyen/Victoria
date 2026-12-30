#include "VictoriaHitMarks.h"

#include "Components/DecalComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialInterface.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "TimerManager.h"
#include "VictoriaDoorInteraction.h"
#include "VictoriaElectronics.h"
#include "VictoriaHealthComponent.h"
#include "VictoriaImpactSurface.h"
#include "VictoriaLooseProp.h"
#include "VictoriaSurfaces.h"
#include "VictoriaWallDamage.h"

using namespace UE::Geometry;

namespace
{
	void Triangle(FDynamicMesh3& Mesh, TFunctionRef<FVector(FVector2D)> Place, FVector Normal,
		FVector2D A, FVector2D B, FVector2D C, int32 MaterialID)
	{
		FVector V[3] = {Place(A), Place(B), Place(C)};
		// Unreal front faces satisfy (C-A)x(B-A).
		if (FVector::CrossProduct(V[2] - V[0], V[1] - V[0]).Dot(Normal) < 0.) Swap(V[1], V[2]);
		FIndex3i Face, Normals;
		for (int32 I = 0; I < 3; ++I)
		{
			Face[I] = Mesh.AppendVertex(FVector3d(V[I]));
			Normals[I] = Mesh.Attributes()->PrimaryNormals()->AppendElement(FVector3f(Normal));
		}
		const int32 T = Mesh.AppendTriangle(Face);
		if (T < 0) return;
		Mesh.Attributes()->PrimaryNormals()->SetTriangle(T, Normals);
		if (auto* IDs = Mesh.Attributes()->GetMaterialID()) IDs->SetValue(T, MaterialID);
	}
}

void VictoriaHitMarks::Cracks(FDynamicMesh3& Mesh, TFunctionRef<FVector(FVector2D)> Place, FVector Normal,
	FVector2D At, double Reach, FRandomStream& Random, int32 MaterialID)
{
	auto Line = [&](FVector2D A, FVector2D B, double From, double To)
	{
		const FVector2D Across = FVector2D(-(B - A).Y, (B - A).X).GetSafeNormal();
		Triangle(Mesh, Place, Normal, A - Across * From, A + Across * From, B + Across * To, MaterialID);
		Triangle(Mesh, Place, Normal, A - Across * From, B + Across * To, B - Across * To, MaterialID);
	};
	constexpr int32 Rays = 9;
	const double Width = FMath::Min(.14, Reach * .02);
	FVector2D Ring[Rays];
	for (int32 Ray = 0; Ray < Rays; ++Ray)
	{
		double Angle = (Ray + Random.FRandRange(-.3f, .3f)) * UE_TWO_PI / Rays;
		const double Length = Reach * Random.FRandRange(.45f, 1.f);
		FVector2D Last = At;
		for (int32 Step = 0; Step < 3; ++Step)
		{
			Angle += Random.FRandRange(-.25f, .25f);
			const FVector2D Next = Last + FVector2D(FMath::Cos(Angle), FMath::Sin(Angle)) * (Length / 3.);
			Line(Last, Next, Width * (1. - Step / 3.) + .03, Width * (1. - (Step + 1) / 3.) + .03);
			if (!Step) Ring[Ray] = Next;
			Last = Next;
		}
	}
	const double Crush = FMath::Min(1.7, Reach * .25);
	for (int32 Ray = 0; Ray < Rays; ++Ray)
	{
		Line(Ring[Ray], Ring[(Ray + 1) % Rays], Width * .4, Width * .4);
		const double A = Ray * UE_TWO_PI / Rays, B = (Ray + 1) * UE_TWO_PI / Rays;
		Triangle(Mesh, Place, Normal, At, At + FVector2D(FMath::Cos(A), FMath::Sin(A)) * Random.FRandRange(.4f, 1.f) * Crush,
			At + FVector2D(FMath::Cos(B), FMath::Sin(B)) * Random.FRandRange(.4f, 1.f) * Crush, MaterialID);
	}
}

void VictoriaHitMarks::Ragged(FDynamicMesh3& Mesh, TFunctionRef<FVector(FVector2D)> Place, FVector Normal,
	double Inner, double Outer, double Jitter, FRandomStream& Random, int32 MaterialID)
{
	constexpr int32 Sides = 14;
	FVector2D In[Sides], Out[Sides];
	for (int32 I = 0; I < Sides; ++I)
	{
		const double A = I * UE_TWO_PI / Sides;
		const FVector2D Dir(FMath::Cos(A), FMath::Sin(A));
		In[I] = Dir * Inner * Random.FRandRange(.85f, 1.15f);
		Out[I] = Dir * Outer * Random.FRandRange(float(1. - Jitter), float(1. + Jitter));
	}
	for (int32 I = 0; I < Sides; ++I)
	{
		const int32 J = (I + 1) % Sides;
		Triangle(Mesh, Place, Normal, In[I], Out[I], Out[J], MaterialID);
		if (Inner > 0.) Triangle(Mesh, Place, Normal, In[I], Out[J], In[J], MaterialID);
	}
}

namespace
{
	// Things with their own damage, living targets and the shooter's own equipment take no marks.
	bool Markable(const AActor* Actor, const AActor* Shooter, const AActor* Weapon)
	{
		return Actor != Weapon && Actor != Shooter && !(Shooter && Actor->IsAttachedTo(Shooter)) &&
			!Actor->IsHidden() && !Actor->FindComponentByClass<UVictoriaWallDamage>() &&
			!Actor->FindComponentByClass<UVictoriaDoorHandleComponent>() &&
			!Actor->FindComponentByClass<UVictoriaHealthComponent>() &&
			!Actor->ActorHasTag("VictoriaWallChip") && !Actor->ActorHasTag("VictoriaGlassShard") &&
			!Actor->ActorHasTag("NoHitMarks");
	}

	// Traces the rendered triangles, even of set dressing that normally has no collision.
	bool TraceVisible(UStaticMeshComponent* Mesh, const FVector& From, const FVector& To, FHitResult& Hit)
	{
		const auto Enabled = Mesh->GetCollisionEnabled();
		const bool bQuery = CollisionEnabledHasQuery(Enabled);
		if (!bQuery) Mesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		FCollisionQueryParams Query(SCENE_QUERY_STAT(VictoriaHitMark), true);
		Query.bReturnFaceIndex = true;
		const bool bHit = Mesh->LineTraceComponent(Hit, From, To, Query) && !Hit.bStartPenetrating;
		if (!bQuery) Mesh->SetCollisionEnabled(Enabled);
		if (bHit) return true;

		// Posters and prints are flat sheets without collision triangles: their own face is the surface.
		const FBox Local = Mesh->GetStaticMesh()->GetBoundingBox();
		if ((Local.GetExtent() * Mesh->GetComponentScale().GetAbs()).GetMin() > 2.) return false;
		const FTransform& Transform = Mesh->GetComponentTransform();
		FVector Point, Normal;
		float Time;
		if (!FMath::LineExtentBoxIntersection(Local, Transform.InverseTransformPosition(From),
			Transform.InverseTransformPosition(To), FVector::ZeroVector, Point, Normal, Time) || Time <= 0.f) return false;
		Hit = FHitResult(Mesh->GetOwner(), Mesh, Transform.TransformPosition(Point), Transform.TransformVectorNoScale(Normal));
		Hit.FaceIndex = INDEX_NONE;
		return true;
	}
}

void UVictoriaSurfaces::MarkShot(AActor* Weapon, AActor* Shooter, const FHitResult& First, const FHitResult& Last,
	FVector Direction)
{
	const FVector Start = First.TraceStart;
	// The bullet's reach: to where it stopped, or the whole trace when it left the last object.
	const bool bStopped = Last.IsValidBlockingHit();
	const double Reach = bStopped ? (Last.ImpactPoint - Start).Dot(Direction) : (First.TraceEnd - Start).Dot(Direction);
	const AActor* Stopper = bStopped ? Last.GetActor() : nullptr;
	const FVector End = Start + Direction * (Reach + 60.);
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		AActor* Actor = *It;
		if (!Markable(Actor, Shooter, Weapon)) continue;
		for (auto* Mesh : TInlineComponentArray<UStaticMeshComponent*>(Actor))
		{
			const FBox Bounds = Mesh->Bounds.GetBox();
			// Merged clutter keeps breaking after its static mesh has been swapped out.
			if (Actor->ActorHasTag("VictoriaClutter"))
			{
				if (Mesh->GetStaticMesh() && FMath::LineBoxIntersection(Bounds, Start, End, End - Start))
					BreakClutter(Mesh, Start, Direction, Reach + .75);
				continue;
			}
			if (!Mesh->IsVisible() || !Mesh->GetStaticMesh() || Mesh->Bounds.SphereRadius > 2000. ||
				!FMath::LineBoxIntersection(Bounds.ExpandBy(.5), Start, End, End - Start)) continue;
			// The visible surface can sit inside the box that stopped the round.
			const double Limit = Reach + (Actor == Stopper ? 60. : .75);
			FHitResult Hit;
			if (!TraceVisible(Mesh, Start, End, Hit) || (Hit.ImpactPoint - Start).Dot(Direction) > Limit) continue;
			AddMark(Mesh, Hit);
			// A far side that the round left through is torn as well.
			FHitResult Back;
			if (Actor != Stopper && TraceVisible(Mesh, End, Start, Back) && (Back.ImpactPoint - Start).Dot(Direction) <= Reach &&
				FVector::DistSquared(Back.ImpactPoint, Hit.ImpactPoint) > 1.)
				AddMark(Mesh, Back);
		}
	}
}

void UVictoriaSurfaces::AddMark(UStaticMeshComponent* Target, const FHitResult& Hit)
{
	const int32 Limit = FMath::Clamp(GetSettings().MaxHitMarks, 0, 512);
	const FVector Normal = Hit.ImpactNormal.GetSafeNormal();
	if (!Limit || Normal.IsNearlyZero()) return;
	if (const auto* Device = Cast<AVictoriaElectronics>(Target->GetOwner()))
		if (Device->IsOnScreen(Hit.ImpactPoint)) return;

	// The finish at the impact decides how it breaks; penetration still follows the core.
	int32 Section = 0;
	UMaterialInterface* Finish = Hit.FaceIndex == INDEX_NONE ? nullptr : Target->GetMaterialFromCollisionFaceIndex(Hit.FaceIndex, Section);
	// Fixtures that already draw their own mark on this finish keep it.
	if (const auto* Fixture = Cast<UVictoriaImpactMesh>(Target))
		if (Fixture->SurfaceDecals.Contains(Finish)) return;
	const UPhysicalMaterial* Physical = Finish ? Finish->GetPhysicalMaterial() : nullptr;
	EPhysicalSurface Type = Physical ? Physical->SurfaceType.GetValue() : SurfaceType_Default;
	if (Type == SurfaceType_Default) Type = Surface(Hit);

	const bool bGlass = Type == SurfaceType14;
	const bool bWood = Type == SurfaceType12 || Type == SurfaceType13;
	const bool bMetal = Type == SurfaceType15 || Type == SurfaceType16;
	const bool bHard = Type == SurfaceType19 || Type == SurfaceType20;
	const TCHAR* Rim = bGlass || bHard ? TEXT("Glass") : bWood ? TEXT("Wood") : bMetal ? TEXT("Metal") :
		Type == SurfaceType21 || Type == SurfaceType_Default ? TEXT("Paper") : TEXT("Masonry");
	auto Load = [](const TCHAR* Name)
	{
		return LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/Gameplay/Surfaces/Marks/M_Mark_%s.M_Mark_%s"), Name, Name));
	};

	const FVector Side = (FMath::Abs(Normal.Z) < .9 ? FVector::UpVector : FVector::ForwardVector).Cross(Normal).GetSafeNormal();
	const FVector Up = Normal.Cross(Side);
	FRandomStream Random(GetTypeHash(Hit.ImpactPoint));
	// Small items take smaller marks so the flat patch does not overhang their curves.
	const double Scale = FMath::Clamp(Target->Bounds.BoxExtent.GetMax() / 15., .45, 1.);
	const FVector Origin = Hit.ImpactPoint;
	auto Place = [&](double Lift)
	{
		return [=](FVector2D P) { return (Side * P.X + Up * P.Y) + Origin + Normal * Lift; };
	};

	auto* Mark = NewObject<UDynamicMeshComponent>(Target->GetOwner(), NAME_None, RF_Transient);
	Mark->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mark->SetCanEverAffectNavigation(false);
	Mark->SetCastShadow(false);
	Mark->ComponentTags.Add("VictoriaHitMark");
	Mark->SetMaterial(0, Load(Rim));
	Mark->SetMaterial(1, Load(TEXT("Hole")));
	Mark->RegisterComponent();

	// Geometry is built in world space, then moved into the component's frame so it rides with the object.
	FDynamicMesh3 Mesh;
	Mesh.EnableAttributes();
	Mesh.Attributes()->EnableMaterialID();
	if (bGlass)
	{
		VictoriaHitMarks::Cracks(Mesh, Place(.12), Normal, FVector2D::ZeroVector, 9. * Scale, Random);
		VictoriaHitMarks::Ragged(Mesh, Place(.14), Normal, 0., .45 * Scale, .2, Random, 1);
	}
	else
	{
		// Wood splinters and torn paper are ragged; metal and plastic punch cleaner.
		const double Outer = (bWood ? 1.7 : bMetal ? 1.05 : 1.35) * Scale;
		const double Jitter = bWood ? .55 : bMetal ? .15 : bHard ? .4 : .3;
		VictoriaHitMarks::Ragged(Mesh, Place(.08), Normal, .55 * Scale, Outer, Jitter, Random, 0);
		VictoriaHitMarks::Ragged(Mesh, Place(.1), Normal, 0., .68 * Scale, .18, Random, 1);
		if (bHard) VictoriaHitMarks::Cracks(Mesh, Place(.06), Normal, FVector2D::ZeroVector, 3.2 * Scale, Random);
	}
	Mark->SetWorldTransform(FTransform(Origin));
	for (int32 Vertex : Mesh.VertexIndicesItr())
		Mesh.SetVertex(Vertex, Mesh.GetVertex(Vertex) - FVector3d(Origin));
	Mark->SetMesh(MoveTemp(Mesh));
	Mark->AttachToComponent(Target, FAttachmentTransformRules::KeepWorldTransform);

	HitMarks.RemoveAll([](const auto& Old) { return !Old.IsValid(); });
	while (HitMarks.Num() >= Limit)
	{
		HitMarks[0]->DestroyComponent();
		HitMarks.RemoveAt(0);
	}
	HitMarks.Add(Mark);

	// The kit's smudge decal would ring the new mark; it is spawned this frame, so remove it on the next.
	GetWorld()->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this,
		[this, Actor = TWeakObjectPtr<AActor>(Target->GetOwner())]()
	{
		if (!Actor.IsValid()) return;
		for (auto* Decal : TInlineComponentArray<UDecalComponent*>(Actor.Get()))
			if (Decal->GetDecalMaterial() == ImpactDecal) Decal->DestroyComponent();
	}));
}
