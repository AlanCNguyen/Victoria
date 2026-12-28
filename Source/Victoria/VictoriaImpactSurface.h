#pragma once

#include "CoreMinimal.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMeshActor.h"
#include "VictoriaImpactSurface.generated.h"

class UDecalComponent;

// Reuse the weapon's hit point instead of firing a second shot from the camera.
UCLASS()
class VICTORIA_API UVictoriaImpactMesh : public UStaticMeshComponent
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, Category = "Impacts")
	TObjectPtr<UMaterialInterface> WeaponDecal;

	UPROPERTY(EditAnywhere, Category = "Impacts")
	TMap<TObjectPtr<UMaterialInterface>, TObjectPtr<UMaterialInterface>> SurfaceDecals;

protected:
	virtual void OnChildAttached(USceneComponent* Child) override;

private:
	void FinishImpact(TWeakObjectPtr<UDecalComponent> Pending);
	TArray<TWeakObjectPtr<UDecalComponent>> Marks;
};

UCLASS()
class VICTORIA_API AVictoriaImpactSurface : public AStaticMeshActor
{
	GENERATED_BODY()

public:
	AVictoriaImpactSurface(const FObjectInitializer& ObjectInitializer);
};
