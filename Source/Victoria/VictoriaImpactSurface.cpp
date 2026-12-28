#include "VictoriaImpactSurface.h"

#include "Components/DecalComponent.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "TimerManager.h"

AVictoriaImpactSurface::AVictoriaImpactSurface(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<UVictoriaImpactMesh>(StaticMeshComponentName))
{
}

void UVictoriaImpactMesh::OnChildAttached(USceneComponent* Child)
{
	Super::OnChildAttached(Child);
	UDecalComponent* Decal = Cast<UDecalComponent>(Child);
	if (Decal && WeaponDecal && Decal->GetDecalMaterial() == WeaponDecal && GetWorld()->IsGameWorld())
	{
		// SpawnDecalAttached sets the world transform after attaching the component.
		GetWorld()->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateUObject(
			this, &ThisClass::FinishImpact, TWeakObjectPtr<UDecalComponent>(Decal)));
	}
}

void UVictoriaImpactMesh::FinishImpact(TWeakObjectPtr<UDecalComponent> Pending)
{
	UDecalComponent* Decal = Pending.Get();
	if (!Decal || Decal->GetAttachParent() != this)
	{
		return;
	}

	const FVector Point = Decal->GetComponentLocation();
	const FVector Axis = Decal->GetForwardVector();
	FCollisionQueryParams Query(SCENE_QUERY_STAT(ImpactSurface), true);
	Query.bReturnFaceIndex = true;
	FHitResult Hit;
	// Probe both sides since thin basins have inner and outer faces.
	if (!LineTraceComponent(Hit, Point - Axis * .45, Point + Axis * .45, Query) &&
		!LineTraceComponent(Hit, Point + Axis * .45, Point - Axis * .45, Query))
	{
		return;
	}
	int32 Section = INDEX_NONE;
	UMaterialInterface* Surface = GetMaterialFromCollisionFaceIndex(Hit.FaceIndex, Section);
	const auto* Finish = SurfaceDecals.Find(Surface);
	if (!Finish || !*Finish)
	{
		return;
	}

	const float Radius = FMath::FRandRange(4.8f, 6.2f);
	Decal->DecalSize = FVector(.85f, Radius, Radius);
	Decal->SetWorldScale3D(FVector::OneVector);
	Decal->AddLocalRotation(FRotator(0, 0, FMath::FRandRange(0.f, 360.f)));
	Decal->SetDecalMaterial(*Finish);
	Decal->SetFadeScreenSize(.001f);
	Decal->SetLifeSpan(0.f);
	Marks.RemoveAll([](const auto& Mark) { return !Mark.IsValid(); });
	if (Marks.Num() >= 48)
	{
		Marks[0]->DestroyComponent();
		Marks.RemoveAt(0);
	}
	Marks.Add(Pending);
}
