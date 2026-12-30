#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "GameFramework/DamageType.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "VictoriaBallistics.generated.h"

/** Point damage already resolved against the target's weapon table. */
UCLASS()
class VICTORIA_API UVictoriaBulletDamage : public UDamageType
{
	GENERATED_BODY()
};

UCLASS()
class VICTORIA_API UVictoriaDoorDamage : public UActorComponent
{
	GENERATED_BODY()
public:
	void InitializeDoor(const class UVictoriaBallisticSettings& Settings);
	void Strike(UStaticMeshComponent* Leaf, FVector Point, FVector Direction, float Strength, const FHitResult* Exit, bool bWood);
	bool IsUnlatched() const { return Latch <= 0.f; }
	// True when the bullet's line crosses the leaf entirely through holes already cut in it.
	bool IsOpen(UStaticMeshComponent* Leaf, FVector Entry, FVector Exit) const;

private:
	void ProcessCuts();
	void ScatterChips(FVector Point, FVector Direction);
	TWeakObjectPtr<UStaticMeshComponent> CutLeaf;
	// Leaf-space entry, exit and size of each bore.
	TArray<TTuple<FVector, FVector, double>> PendingCuts, Holes;
	TWeakObjectPtr<class UStaticMesh> CutSource;
	TArray<TWeakObjectPtr<AActor>> Chips;
	bool bCutInFlight = false;
	int32 CutCount = 0;

	UPROPERTY(Transient)
	TObjectPtr<class UDynamicMeshComponent> PerforatedLeaf;

	float Latch = 0.f;
	TArray<float> HingeHealth;
	int32 BrokenHinges = 0;
	bool IsDetached() const { return BrokenHinges >= 2; }
};

UCLASS()
class VICTORIA_API UVictoriaBallistics : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	UFUNCTION(BlueprintCallable, Category="Weapons", meta=(DefaultToSelf="Weapon"))
	static void ContinueShot(AActor* Weapon, const FHitResult& Hit, bool IsMelee, bool IsShotgun);

#if WITH_EDITOR
	UFUNCTION(BlueprintCallable, Category="Weapons")
	static bool InstallShotHooks(UBlueprint* Blueprint);
#endif
};
