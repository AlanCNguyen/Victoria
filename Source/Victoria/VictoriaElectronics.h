#pragma once

#include "CoreMinimal.h"
#include "Engine/StaticMeshActor.h"
#include "VictoriaElectronics.generated.h"

class UDynamicMeshComponent;
class USoundBase;

// A fixed appliance with a glass face that cracks when shot and breaks after enough damage.
// Penetration comes from the mesh component's physical material, like any other surface.
UCLASS()
class VICTORIA_API AVictoriaElectronics : public AStaticMeshActor
{
	GENERATED_BODY()
public:
	// Screen rectangle in mesh space: its centre, outward normal and half size.
	UPROPERTY(EditAnywhere, Category="Screen")
	FVector ScreenCenter = FVector::ZeroVector;

	UPROPERTY(EditAnywhere, Category="Screen")
	FVector ScreenNormal = FVector::ForwardVector;

	UPROPERTY(EditAnywhere, Category="Screen")
	FVector2D ScreenHalfSize = FVector2D(10., 10.);

	// Material slots that lose their picture or lights at the first crack.
	UPROPERTY(EditAnywhere, Category="Screen")
	TArray<int32> PoweredSlots;

	UPROPERTY(EditAnywhere, Category="Damage", meta=(ClampMin="1"))
	float Durability = 70.f;

	UPROPERTY(EditAnywhere, Category="Damage")
	TObjectPtr<UMaterialInterface> DeadMaterial;

	UPROPERTY(EditAnywhere, Category="Damage")
	TObjectPtr<UMaterialInterface> CrackMaterial;

	UPROPERTY(EditAnywhere, Category="Damage")
	TObjectPtr<UMaterialInterface> ShardMaterial;

	UPROPERTY(EditAnywhere, Category="Damage")
	TObjectPtr<UStaticMesh> ShardMesh;

	UPROPERTY(EditAnywhere, Category="Damage")
	TObjectPtr<USoundBase> ImpactSound;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Damage")
	int32 Cracks = 0;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Damage")
	bool bDestroyed = false;

	void Strike(FVector Point, FVector Direction, float Damage);
	// Screen hits show cracks, so they take no ordinary bullet hole.
	bool IsOnScreen(FVector Point) const;

private:
	void Crack(FVector2D At, double Reach);
	void Shatter(FVector2D At, int32 Count, FVector Direction);
	FVector ScreenPoint(FVector2D At, double Lift) const;
	float Taken = 0.f;

	UPROPERTY(Transient)
	TObjectPtr<UDynamicMeshComponent> Overlay;
};
