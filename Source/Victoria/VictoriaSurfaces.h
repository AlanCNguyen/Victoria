#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "Engine/EngineTypes.h"
#include "Subsystems/WorldSubsystem.h"
#include "VictoriaSurfaces.generated.h"

class UStaticMeshComponent;
class UDecalComponent;

UCLASS(BlueprintType)
class VICTORIA_API UVictoriaSurfaceProperties : public UDataAsset
{
	GENERATED_BODY()
public:
	UVictoriaSurfaceProperties();

	/** Budget per cm. Zero or missing means solid cover. */
	UPROPERTY(EditAnywhere, Category="Surfaces", meta=(ClampMin="0"))
	TMap<TEnumAsByte<EPhysicalSurface>, float> Resistance;
};

USTRUCT(BlueprintType)
struct FVictoriaShotSettings
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, Category="Shot", meta=(ClampMin="0"))
	float Budget = 38.f;

	UPROPERTY(EditAnywhere, Category="Shot", meta=(ClampMin="0"))
	float EnvironmentDamage = 25.f;

	UPROPERTY(EditAnywhere, Category="Shot", meta=(ClampMin="0.2", ClampMax="1.25"))
	float WallHoleRadius = .75f;
};

USTRUCT(BlueprintType)
struct FVictoriaWallErosionSettings
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="0", ClampMax="16"))
	float InfluenceRadius = 1.f;

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="0.2", ClampMax="16"))
	float MaxRadius = 2.5f;

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="0", ClampMax="32"))
	float GrowthArea = .12f;

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="0", ClampMax="3"))
	float MaxDepth = 1.5f;

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="0.25", ClampMax="4"))
	float RadiusScale = 2.4f;
};

USTRUCT(BlueprintType)
struct FVictoriaWallSettings
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="0", ClampMax="128"))
	int32 MaxCutsPerLayer = 128;

	UPROPERTY(EditAnywhere, Category="Wall|Grid", meta=(ClampMin="0.1", ClampMax="1"))
	float GridCellSize = .25f;

	UPROPERTY(EditAnywhere, Category="Wall|Grid", meta=(ClampMin="1024", ClampMax="2097152"))
	int32 MaxGridCells = 2097152;

	UPROPERTY(EditAnywhere, Category="Wall|Grid", meta=(ClampMin="16", ClampMax="256"))
	int32 GridTileCells = 256;

	// Every wall material: a hit beside existing damage tears out more, by this much width
	// per single hit already there.
	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="0", ClampMax="2"))
	float ClusterGrowth = .5f;

	// Widest such a clustered hit can get, as a multiple of a lone hit.
	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="1", ClampMax="3"))
	float ClusterMaxScale = 1.9f;

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="0", ClampMax="128"))
	int32 MaxModifiedLayers = 32;

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="1", ClampMax="4"))
	int32 MaxConcurrentCuts = 2;

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="12", ClampMax="50000"))
	int32 MaxSourceTriangles = 50000;

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="0", ClampMax="128"))
	int32 MaxActiveChips = 48;

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="0", ClampMax="96"))
	int32 MaxImpactMarks = 48;

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="0", ClampMax="512"))
	int32 MaxWorldImpactMarks = 256;

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="0", ClampMax="24"))
	int32 MaxChipsPerAssembly = 12;

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="0.1", ClampMax="3"))
	float ChipSeconds = 1.f;

	UPROPERTY(EditAnywhere, Category="Wall")
	FVictoriaWallErosionSettings Drywall;

	UPROPERTY(EditAnywhere, Category="Wall")
	FVictoriaWallErosionSettings Timber = {.7f, 1.8f, .05f, 1.f, 1.875f};

	UPROPERTY(EditAnywhere, Category="Wall")
	FVictoriaWallErosionSettings Masonry = {1.f, 2.f, .08f, .6f, 1.3125f};

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="0", ClampMax="64"))
	int32 MaxDetachedPiecesPerLayer = 32;

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="0", ClampMax="15"))
	float MaxDetachedExtent = 12.f;

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="0.1", ClampMax="3"))
	float DetachedSeconds = 2.5f;

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="12", ClampMax="100000"))
	int32 MaxResultTriangles = 60000;

	UPROPERTY(EditAnywhere, Category="Wall", meta=(ClampMin="0.02", ClampMax="0.5"))
	float UpdateSeconds = .05f;
};

UCLASS(BlueprintType)
class VICTORIA_API UVictoriaBallisticSettings : public UDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, Category="Shot")
	TObjectPtr<UVictoriaSurfaceProperties> Surfaces;

	UPROPERTY(EditAnywhere, Category="Shot")
	FVictoriaShotSettings Rifle;

	UPROPERTY(EditAnywhere, Category="Shot")
	FVictoriaShotSettings Pistol = {21.f, 15.f, .45f};

	UPROPERTY(EditAnywhere, Category="Shot")
	FVictoriaShotSettings Shotgun = {16.f, 55.f, .3f};

	UPROPERTY(EditAnywhere, Category="Wall")
	FVictoriaWallSettings Wall;

	UPROPERTY(EditAnywhere, Category="Shot", meta=(ClampMin="0", ClampMax="8"))
	int32 MaxLayers = 3;

	// Bullet holes and glass cracks on props, posters and objects, world-wide; the oldest is recycled.
	UPROPERTY(EditAnywhere, Category="Shot", meta=(ClampMin="0", ClampMax="512"))
	int32 MaxHitMarks = 160;

	UPROPERTY(EditAnywhere, Category="Shot", meta=(ClampMin="0"))
	float ExitCost = 2.f;

	UPROPERTY(EditAnywhere, Category="Door", meta=(ClampMin="1"))
	float LatchHealth = 20.f;

	UPROPERTY(EditAnywhere, Category="Door", meta=(ClampMin="1"))
	float HingeHealth = 25.f;

	UPROPERTY(EditAnywhere, Category="Door", meta=(ClampMin="0.1"))
	float DebrisSeconds = 10.f;
};

/** Keep tuning resident across shots without modifying individual game modes. */
UCLASS()
class VICTORIA_API UVictoriaSurfaces : public UWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	const UVictoriaBallisticSettings& GetSettings() const;
	float Resistance(const FHitResult& Hit, bool bDoor, bool& bWood) const;
	EPhysicalSurface Surface(const FHitResult& Hit, bool bDoor = false) const;
	bool ReserveWallLayer(UStaticMeshComponent* Mesh);
	void ReleaseWallLayer(UStaticMeshComponent* Mesh);
	bool BeginWallCut();
	void EndWallCut();
	bool CanSpawnWallChip();
	void AddWallChip(AActor* Actor);
	void AddWallImpact(UDecalComponent* Mark);

	// Marks everything visible that a bullet crossed, from its first hit to where it stopped.
	// A single mark at a known surface point, for things the shot path pass leaves out.
	void MarkSurface(UStaticMeshComponent* Target, const FHitResult& Hit) { AddMark(Target, Hit); }
	void MarkShot(AActor* Weapon, AActor* Shooter, const FHitResult& First, const FHitResult& Last, FVector Direction);

	int32 ActiveWallCuts = 0;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMesh> WoodChip;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> ChipMaterial;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> ImpactDecal;

private:
	TArray<TWeakObjectPtr<UStaticMeshComponent>> WallLayers;
	TArray<TWeakObjectPtr<AActor>> WallChips;
	TArray<TWeakObjectPtr<UDecalComponent>> WallMarks;

	UPROPERTY()
	TObjectPtr<UVictoriaBallisticSettings> Settings;

private:
	void AddMark(UStaticMeshComponent* Target, const FHitResult& Hit);
	void BreakClutter(UStaticMeshComponent* Source, FVector Start, FVector Direction, double Reach);
	TArray<TWeakObjectPtr<class UDynamicMeshComponent>> HitMarks;
};
