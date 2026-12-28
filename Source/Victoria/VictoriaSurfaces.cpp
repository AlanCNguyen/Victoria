#include "VictoriaSurfaces.h"

#include "Components/StaticMeshComponent.h"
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
