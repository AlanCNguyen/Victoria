#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "VictoriaLooseProp.generated.h"

class UBoxComponent;
class UMaterialInterface;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

// An independent physics body keeps imported art and its source collision untouched.
UCLASS()
class VICTORIA_API AVictoriaLooseProp : public AActor
{
	GENERATED_BODY()

public:
	AVictoriaLooseProp();
	virtual void BeginPlay() override;
	void ReceiveKitImpact(float Damage, const FVector& Direction);
	virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorController, AActor* Causer) override;

	UPROPERTY(VisibleAnywhere, Category = "Prop")
	TObjectPtr<UBoxComponent> Body;

	UPROPERTY(VisibleAnywhere, Category = "Prop")
	TObjectPtr<UStaticMeshComponent> Visual;

	UPROPERTY(EditAnywhere, Category = "Prop", meta = (ClampMin = "0.1"))
	float MassKg = 1.f;

	// Leave empty for sturdy props that can be knocked around but not broken.
	UPROPERTY(EditAnywhere, Category = "Fracture")
	TObjectPtr<UStaticMesh> FragmentMesh;

	UPROPERTY(EditAnywhere, Category = "Fracture")
	TObjectPtr<UMaterialInterface> FragmentMaterial;

	UPROPERTY(EditAnywhere, Category = "Fracture")
	TObjectPtr<USoundBase> BreakSound;

	UPROPERTY(EditAnywhere, Category = "Fracture", meta = (ClampMin = "1"))
	float Durability = 10.f;

	// Normal impulse per kg, in cm/s. Zero disables breakage from falls.
	UPROPERTY(EditAnywhere, Category = "Fracture", meta = (ClampMin = "0"))
	float BreakSpeed = 300.f;

private:
	UFUNCTION()
	void OnTouch(UPrimitiveComponent* Component, AActor* Other, UPrimitiveComponent* OtherComponent,
		int32 BodyIndex, bool bFromSweep, const FHitResult& Sweep);

	UFUNCTION()
	void OnImpact(UPrimitiveComponent* Component, AActor* Other, UPrimitiveComponent* OtherComponent,
		FVector NormalImpulse, const FHitResult& Hit);

	void Shatter(const FVector& Direction);
	bool bBroken = false;
};
