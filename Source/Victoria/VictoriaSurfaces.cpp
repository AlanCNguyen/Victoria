#include "VictoriaSurfaces.h"
#include "VictoriaWallDamage.h"

#include "Components/StaticMeshComponent.h"
#include "Components/DecalComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "PhysicsEngine/BodySetup.h"

namespace
{
	// Slots are serialized into the PMs. Keep aligned with DefaultEngine.ini.
	constexpr EPhysicalSurface Drywall = SurfaceType10;
	constexpr EPhysicalSurface Wood = SurfaceType13;
	constexpr EPhysicalSurface Glass = SurfaceType14;

	EPhysicalSurface ResolveSurface(UStaticMeshComponent* Mesh, const FHitResult& Hit, bool bDoor)
	{
		auto Tagged = [Mesh](FName Tag) { return Mesh->ComponentHasTag(Tag) || Mesh->GetOwner()->ActorHasTag(Tag); };
		if (Tagged("Bulletproof")) return SurfaceType_Default;
		if (Tagged("BulletGlass")) return Glass;
		if (Tagged("BulletWood")) return Wood;
		if (Tagged("BulletDrywall")) return Drywall;

		const auto* Body = Mesh->GetBodyInstance();
		if (Body && Body->GetPhysMaterialOverride()) return Body->GetPhysMaterialOverride()->SurfaceType;
		const auto* Setup = Mesh->GetStaticMesh()->GetBodySetup();
		if (Setup && Setup->PhysMaterial) return Setup->PhysMaterial->SurfaceType;

		// A simple hit often carries slot zero, not the finish at the impact.
		// Only probe the struck component, never another object behind it.
		UMaterialInterface* Finish = nullptr;
		if (Mesh->GetNumMaterials() == 1)
		{
			Finish = Mesh->GetMaterial(0);
		}
		else if (Mesh->GetNumMaterials() > 1)
		{
			FCollisionQueryParams Query(SCENE_QUERY_STAT(VictoriaSurface), true);
			Query.bReturnFaceIndex = true;
			FHitResult Face;
			const FVector Offset = Hit.ImpactNormal * 5.;
			if (Mesh->LineTraceComponent(Face, Hit.ImpactPoint + Offset, Hit.ImpactPoint - Offset, Query) &&
				Face.FaceIndex != INDEX_NONE)
			{
				int32 Section = INDEX_NONE;
				Finish = Mesh->GetMaterialFromCollisionFaceIndex(Face.FaceIndex, Section);
			}
		}
		if (Finish)
		{
			const auto Type = UPhysicalMaterial::DetermineSurfaceType(Finish->GetPhysicalMaterial());
			if (Type != SurfaceType_Default) return Type;
		}

		// Compatibility for existing kit assets without authored physical materials.
		const FString Name = Mesh->GetStaticMesh()->GetName();
		if (Name.Contains("Steel") || Name.Contains("Metal")) return SurfaceType_Default;
		if (Name.Contains("Glass")) return Glass;
		if (bDoor) return Wood;
		return Name.Contains("Drywall") ? Drywall : SurfaceType_Default;
	}
}

UVictoriaSurfaceProperties::UVictoriaSurfaceProperties()
{
	Resistance = {
		{Drywall, 1.f}, {SurfaceType11, 1.35f}, {SurfaceType12, 1.2f}, {Wood, 1.7f},
		{Glass, .35f}, {SurfaceType15, 8.f}, {SurfaceType16, 0.f}, {SurfaceType17, 0.f},
		{SurfaceType18, 0.f}, {SurfaceType19, 3.f}, {SurfaceType20, .8f}, {SurfaceType21, .2f},
		{SurfaceType22, 0.f}, {SurfaceType23, 0.f}
	};
}

void UVictoriaSurfaces::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	if (!GetWorld()->IsGameWorld()) return;
	WoodChip = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Apartment/SM_Apt_Chip.SM_Apt_Chip"));
	ChipMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Apartment/M_Apt_Oak.M_Apt_Oak"));
	ImpactDecal = LoadObject<UMaterialInterface>(nullptr,
		TEXT("/Game/BodycamFPSKIT/ParticleEffects/Materials/M_Impact_Decal.M_Impact_Decal"));
	Settings = LoadObject<UVictoriaBallisticSettings>(nullptr, TEXT("/Game/Gameplay/Surfaces/DA_Ballistics.DA_Ballistics"));
	if (!Settings || !Settings->Surfaces)
		UE_LOG(LogTemp, Warning, TEXT("Victoria: incomplete surface tuning; using built-in defaults. Run InstallSurfaces.py."));
}

const UVictoriaBallisticSettings& UVictoriaSurfaces::GetSettings() const
{
	return Settings ? *Settings : *GetDefault<UVictoriaBallisticSettings>();
}

float UVictoriaSurfaces::Resistance(const FHitResult& Hit, bool bDoor, bool& bWood) const
{
	bWood = false;
	auto* Mesh = Cast<UStaticMeshComponent>(Hit.GetComponent());
	if (!Mesh || !Mesh->GetStaticMesh()) return 0.f;
	const auto Type = ResolveSurface(Mesh, Hit, bDoor);
	bWood = Type == Wood || Type == SurfaceType12;
	if (Type == SurfaceType_Default) return 0.f;
	const auto* Table = GetSettings().Surfaces.Get();
	if (!Table) Table = GetDefault<UVictoriaSurfaceProperties>();
	return Table->Resistance.FindRef(Type);
}

EPhysicalSurface UVictoriaSurfaces::Surface(const FHitResult& Hit, bool bDoor) const
{
	auto* Mesh = Cast<UStaticMeshComponent>(Hit.GetComponent());
	return Mesh && Mesh->GetStaticMesh() ? ResolveSurface(Mesh, Hit, bDoor) : SurfaceType_Default;
}

bool UVictoriaSurfaces::ReserveWallLayer(UStaticMeshComponent* Mesh)
{
	WallLayers.RemoveAllSwap([](const auto& Layer) { return !Layer.IsValid(); });
	// The list runs from least to most recently hit.
	if (WallLayers.Remove(Mesh))
	{
		WallLayers.Add(Mesh);
		return true;
	}
	const int32 Limit = FMath::Clamp(GetSettings().Wall.MaxModifiedLayers, 0, 128);
	if (!Limit) return false;
	// Full: freeze the longest-untouched idle layers. Their holes stay.
	for (int32 I = 0; I < WallLayers.Num() && WallLayers.Num() >= Limit;)
	{
		auto* Old = WallLayers[I].Get();
		auto* Damage = Old->GetOwner()->FindComponentByClass<UVictoriaWallDamage>();
		if (!Damage || Damage->Freeze(Old)) WallLayers.RemoveAt(I);
		else ++I;
	}
	if (WallLayers.Num() >= Limit) return false;
	WallLayers.Add(Mesh);
	return true;
}

void UVictoriaSurfaces::ReleaseWallLayer(UStaticMeshComponent* Mesh)
{
	WallLayers.Remove(Mesh);
}

bool UVictoriaSurfaces::BeginWallCut()
{
	if (ActiveWallCuts >= FMath::Clamp(GetSettings().Wall.MaxConcurrentCuts, 1, 4)) return false;
	++ActiveWallCuts;
	return true;
}

void UVictoriaSurfaces::EndWallCut()
{
	ActiveWallCuts = FMath::Max(0, ActiveWallCuts - 1);
}

bool UVictoriaSurfaces::CanSpawnWallChip()
{
	WallChips.RemoveAllSwap([](const auto& Piece) { return !Piece.IsValid(); });
	return WallChips.Num() < FMath::Clamp(GetSettings().Wall.MaxActiveChips, 0, 128);
}

void UVictoriaSurfaces::AddWallChip(AActor* Actor)
{
	WallChips.Add(Actor);
}

void UVictoriaSurfaces::AddWallImpact(UDecalComponent* Mark)
{
	WallMarks.RemoveAllSwap([](const auto& Old) { return !Old.IsValid(); });
	const int32 Limit = FMath::Clamp(GetSettings().Wall.MaxWorldImpactMarks, 0, 512);
	while (!WallMarks.IsEmpty() && WallMarks.Num() >= Limit)
	{
		if (WallMarks[0].IsValid()) WallMarks[0]->DestroyComponent();
		WallMarks.RemoveAt(0);
	}
	if (Limit) WallMarks.Add(Mark);
	else Mark->DestroyComponent();
}
