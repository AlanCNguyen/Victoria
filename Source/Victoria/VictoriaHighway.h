#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "VictoriaHighway.generated.h"

class UHierarchicalInstancedStaticMeshComponent;
class UInstancedStaticMeshComponent;
class UMaterialInterface;
class UStaticMesh;

/** A straight Georgia two-lane highway along +X with its sky, lighting and roadside vegetation. */
UCLASS()
class VICTORIA_API AVictoriaHighway : public AActor
{
	GENERATED_BODY()

public:
	AVictoriaHighway();

	virtual void OnConstruction(const FTransform& Transform) override;

	static constexpr float StartX = -30000.0f;
	static constexpr float EndX = 600000.0f;
	static constexpr float LaneCenterY = 185.0f;

private:
	UInstancedStaticMeshComponent* MakeLayer(UStaticMesh* Mesh, UMaterialInterface* Material, bool bCollision);
	UInstancedStaticMeshComponent* MakeColorLayer(const FLinearColor& Color, bool bCollision);
	UHierarchicalInstancedStaticMeshComponent* MakeFoliageLayer(UStaticMesh* Mesh, float CullDistance, bool bShadows, UMaterialInterface* Leaves = nullptr);
	void AddBox(UInstancedStaticMeshComponent* Layer, const FVector& Center, const FVector& Size);
	void BuildGround();
	void BuildVegetation();
	void BuildRoadside();
	void BuildSky();

	UPROPERTY()
	TObjectPtr<UStaticMesh> CubeMesh;

	UPROPERTY()
	TObjectPtr<UStaticMesh> CylinderMesh;

	UPROPERTY()
	TObjectPtr<UMaterialInterface> ShapeMaterial;

	/** Asphalt, paint, clay shoulders and grass, blended by distance from the centre line. */
	UPROPERTY()
	TObjectPtr<UMaterialInterface> TerrainMaterial;

	UPROPERTY()
	TObjectPtr<UMaterialInterface> ForestMaterial;

	UPROPERTY()
	TObjectPtr<UMaterialInterface> SteelMaterial;

	UPROPERTY()
	TObjectPtr<UStaticMesh> BrushMesh;

	UPROPERTY()
	TObjectPtr<UMaterialInterface> GreenGrassMaterial;

	/** Rust, yellow and olive leaves for the hardwoods and brush. */
	UPROPERTY()
	TArray<TObjectPtr<UMaterialInterface>> AutumnMaterials;

	/** PineA-C, then the two hardwoods. */
	UPROPERTY()
	TArray<TObjectPtr<UStaticMesh>> TreeMeshes;

	UPROPERTY()
	TObjectPtr<UStaticMesh> GrassMesh;

	UPROPERTY()
	TObjectPtr<UStaticMesh> WeedMesh;
};
