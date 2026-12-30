#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/StaticMeshActor.h"
#include "TimerManager.h"
#include "VictoriaWallDamage.generated.h"

class UDynamicMeshComponent;
class UDecalComponent;
class UStaticMeshComponent;
class UStaticMesh;
namespace UE::Geometry { class FDynamicMesh3; }

namespace VictoriaDamageGeometry
{
	// Cuts a splintered opening, elongated along Grain, through the faces between A and B.
	bool CutHole(UE::Geometry::FDynamicMesh3& Panel, FVector A, FVector B, double RadiusScale = 1.,
		FVector Grain = FVector::UpVector);
	void ShowCuts(UStaticMeshComponent* Source, TObjectPtr<UDynamicMeshComponent>& Visual,
		UE::Geometry::FDynamicMesh3&& Panel);
}

struct FVictoriaWallMeshQuery;
struct FVictoriaWallFragment;
struct FVictoriaWallGrid;

struct FVictoriaWallOpening
{
	FVector Entry, Exit;
	double Radius = .75;
	double Stretch = 1.;
	bool bThrough = true;
	bool Contains(FVector Point, FVector Direction, FVector End, FVector& OutExit) const;
};

USTRUCT(BlueprintType)
struct FVictoriaWallWorkStats
{
	GENERATED_BODY()

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	int32 Jobs = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	int32 BooleanOperations = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	int32 RetriedOperations = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	int32 SourceConversions = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	int32 FailedJobs = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	int32 ResultTriangles = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	int32 GridCells = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	int32 RemovedCells = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	int32 BuiltTiles = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	int32 ConnectivityPasses = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	int32 LabeledTiles = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	int32 PublishedTiles = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	int64 GridBytes = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	double WorkerMilliseconds = 0.;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	double MaxWorkerMilliseconds = 0.;
	// An older layer that gave up its editing slot: holes stay visible and passable.
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	bool bFrozen = false;
};

struct FVictoriaWallLayer
{
	TWeakObjectPtr<UStaticMesh> Source;
	TWeakObjectPtr<UDynamicMeshComponent> Visual;
	TArray<TWeakObjectPtr<UDynamicMeshComponent>> Tiles;
	TArray<FVictoriaWallOpening> Requested, Openings;
	TSharedPtr<FVictoriaWallMeshQuery, ESPMode::ThreadSafe> Query;
	TSharedPtr<FVictoriaWallGrid, ESPMode::ThreadSafe> GridRequested;
	TArray<FBox> ReleasedBounds;
	FVictoriaWallWorkStats Stats;
	FVector ReleaseNormal = FVector::ForwardVector;
	bool bWorking = false, bDirty = false, bDetachIslands = false, bFrozen = false;
	// A real hole replaces the bullet-mark decal, which reads as a dark ring around it.
	bool bHoles = false;
};

UCLASS(ClassGroup=(Environment), meta=(BlueprintSpawnableComponent))
class VICTORIA_API UVictoriaWallDamage : public UActorComponent
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, Category="Wall")
	TArray<FName> LayerComponents;

	UPROPERTY(EditAnywhere, Category="Wall")
	TObjectPtr<UStaticMesh> ChipMesh;

	UFUNCTION(BlueprintPure, Category="Wall")
	int32 GetOpeningCount(UStaticMeshComponent* Mesh) const;

	UFUNCTION(BlueprintPure, Category="Wall")
	int32 GetDamageRegionCount(UStaticMeshComponent* Mesh) const;

	UFUNCTION(BlueprintPure, Category="Wall")
	UDynamicMeshComponent* GetDamageVisual(UStaticMeshComponent* Mesh) const;

	// One component per grid tile; legacy layers have a single component.
	UFUNCTION(BlueprintPure, Category="Wall")
	TArray<UDynamicMeshComponent*> GetDamageVisuals(UStaticMeshComponent* Mesh) const;

	UFUNCTION(BlueprintPure, Category="Wall")
	bool HasPendingWork() const;

	UFUNCTION(BlueprintPure, Category="Wall")
	FVictoriaWallWorkStats GetWorkStats(UStaticMeshComponent* Mesh) const;

	UFUNCTION(BlueprintCallable, Category="Wall")
	void ResetDamage();

	UFUNCTION(BlueprintPure, Category="Wall")
	bool TraceOpening(UStaticMeshComponent* Mesh, FVector Point, FVector Direction, FVector End, FVector& Exit) const;

	bool Handles(UStaticMeshComponent* Mesh) const;
	void QueueImpactCleanup();
	// Releases an idle layer's editing data so another wall can take damage. The next hit restores it.
	bool Freeze(UStaticMeshComponent* Mesh);
	void Strike(UStaticMeshComponent* Mesh, FVector Point, FVector Direction, const FHitResult* Exit,
		float Radius, EPhysicalSurface Surface);
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	void ProcessCuts();
	void ScatterChips(UStaticMeshComponent* Mesh, FVector Point, FVector Direction);
	void DropIsland(UStaticMeshComponent* Source, const FVictoriaWallFragment& Fragment, FVector Normal);
	TMap<TWeakObjectPtr<UStaticMeshComponent>, FVictoriaWallLayer> Layers;
	TArray<TWeakObjectPtr<AActor>> Chips;
	int32 Generation = 0;
	FTimerHandle WorkTimer, ImpactTimer;
	TArray<TWeakObjectPtr<UDecalComponent>> Marks;
	bool bImpactCleanupQueued = false;
	void CleanupImpacts();

	UPROPERTY(Transient)
	TArray<TObjectPtr<UDynamicMeshComponent>> Visuals;
};

UCLASS()
class VICTORIA_API AVictoriaDamageableWall : public AStaticMeshActor
{
	GENERATED_BODY()
public:
	AVictoriaDamageableWall();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	TObjectPtr<UVictoriaWallDamage> WallDamage;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	TObjectPtr<UStaticMeshComponent> Backing;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	TObjectPtr<UStaticMeshComponent> Framing;
};
