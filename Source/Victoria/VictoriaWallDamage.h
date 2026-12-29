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
	bool CutHole(UE::Geometry::FDynamicMesh3& Panel, FVector A, FVector B, double RadiusScale = 1.);
	void ShowCuts(UStaticMeshComponent* Source, TObjectPtr<UDynamicMeshComponent>& Visual,
		UE::Geometry::FDynamicMesh3&& Panel);
}

struct FVictoriaWallMeshQuery;
struct FVictoriaWallFragment;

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
	double WorkerMilliseconds = 0.;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wall")
	double MaxWorkerMilliseconds = 0.;
};

struct FVictoriaWallLayer
{
	TWeakObjectPtr<UStaticMesh> Source;
	TWeakObjectPtr<UDynamicMeshComponent> Visual;
	TArray<FVictoriaWallOpening> Requested, Openings;
	TSharedPtr<FVictoriaWallMeshQuery, ESPMode::ThreadSafe> Query;
	TArray<FBox> ReleasedBounds;
	FVictoriaWallWorkStats Stats;
	FVector ReleaseNormal = FVector::ForwardVector;
	bool bWorking = false, bDirty = false, bDetachIslands = false;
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
