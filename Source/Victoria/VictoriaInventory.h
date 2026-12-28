#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "VictoriaInventory.generated.h"

UENUM(BlueprintType)
enum class EVictoriaPickup : uint8
{
	Blocked, Sling, Holster, RifleAmmo, PistolAmmo, Melee, Throwable, ThrowableAmmo
};

struct FVictoriaPreviewPart
{
	TWeakObjectPtr<class UStaticMesh> Mesh;
	FTransform Transform;
};

struct FVictoriaEquipment
{
	static constexpr int32 MagazineSlots = 3;
	FString Name;
	FString Accessories;
	FString Caliber;
	FString CyclicRateMode;
	FString Description;
	TWeakObjectPtr<class USkeletalMesh> Mesh;
	TArray<FVictoriaPreviewPart> Parts;
	int32 Loaded = 0;
	int32 VisibleRounds = 0;
	int32 Reserve = 0;
	int32 Capacity = 0;
	int32 CyclicRate = 0;
	bool bEquipped = false;

	int32 MagazineCount() const
	{
		return Capacity > 0 ? FMath::DivideAndRoundUp(Reserve, Capacity) : 0;
	}
};

struct FVictoriaLoadout
{
	FVictoriaEquipment Sling, Holster, Melee, Throwable;
};

/** Adapter for the kit's DT_Item slots. The kit remains the sole owner of carried items and ammo. */
UCLASS()
class VICTORIA_API UVictoriaInventory : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	static FVictoriaLoadout Read(const APawn* Player);
	static bool DropEquipped(APawn* Player);
	static FName PickupWeaponName(const AActor* Pickup);
	static void RefreshMagazine(AActor* Pickup);

	UFUNCTION(BlueprintPure, Category="Inventory")
	static FText PickupHint(AActor* Player, UObject* WeaponStats);

	// Called at interaction time, not just on focus. Only a successful pickup
	// may pass its bounded payload to the kit's equip / ammo events.
	UFUNCTION(BlueprintCallable, Category="Inventory")
	static EVictoriaPickup PreparePickup(AActor* Player, UObject* WeaponStats);
};
