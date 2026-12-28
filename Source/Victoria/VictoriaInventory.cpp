#include "VictoriaInventory.h"

#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/Pawn.h"
#include "UObject/StructOnScope.h"
#include "UObject/UnrealType.h"
#include "VictoriaWeaponProfile.h"

namespace
{
	UObject* SlotObject(const UObject* Owner, FName Name)
	{
		if (!IsValid(Owner)) return nullptr;
		const auto* Field = FindFProperty<FObjectPropertyBase>(Owner->GetClass(), Name);
		return Field ? Field->GetObjectPropertyValue_InContainer(Owner) : nullptr;
	}

	// ST_Item is a Blueprint struct: serialized field names have generated GUID suffixes.
	struct FKitItem
	{
		UClass* Type = nullptr;
		int32* Loaded = nullptr;
		int32* Reserve = nullptr;

		explicit FKitItem(UObject* Stats)
		{
			if (!IsValid(Stats)) return;
			auto* Data = FindFProperty<FStructProperty>(Stats->GetClass(), TEXT("ItemData"));
			if (!Data) return;
			void* Item = Data->ContainerPtrToValuePtr<void>(Stats);
			for (TFieldIterator<FProperty> It(Data->Struct); It; ++It)
			{
				const FString Key = It->GetName();
				if (auto* Class = CastField<FClassProperty>(*It); Class && Key.StartsWith(TEXT("WeaponData_")))
				{
					Type = Cast<UClass>(Class->GetObjectPropertyValue_InContainer(Item));
				}
				else if (auto* Count = CastField<FIntProperty>(*It))
				{
					if (Key.StartsWith(TEXT("AmmoCount_"))) Loaded = Count->ContainerPtrToValuePtr<int32>(Item);
					if (Key.StartsWith(TEXT("MaxAmmo_"))) Reserve = Count->ContainerPtrToValuePtr<int32>(Item);
				}
			}
		}

		bool Valid() const { return Type && Loaded && Reserve; }

		int32 Capacity() const
		{
			const auto* Size = FindFProperty<FIntProperty>(Type, TEXT("WeaponCapacity"));
			return Size ? Size->GetPropertyValue_InContainer(Type->GetDefaultObject()) : 0;
		}
	};

	FVictoriaEquipment ReadSlot(const APawn* Player, FName Slot)
	{
		FVictoriaEquipment Out;
		UObject* Stats = SlotObject(Player, Slot);
		const FKitItem Item(Stats);
		if (!Item.Valid()) return Out;
		const auto* Name = FindFProperty<FNameProperty>(Item.Type, TEXT("Name"));
		if (Name) Out.Name = Name->GetPropertyValue_InContainer(Item.Type->GetDefaultObject()).ToString().ToUpper();
		Out.Mesh = Cast<USkeletalMesh>(SlotObject(Item.Type->GetDefaultObject(), TEXT("Mesh")));
		if (Slot == TEXT("ThrowableSlot")) Out.Name = TEXT("GRENADE");
		if (Slot == TEXT("PrimarySlot") || Slot == TEXT("SecondarySlot"))
		{
			UVictoriaWeaponLibrary::DescribeAttachments(Item.Type, Stats, Out);
			const auto* Rate = FindFProperty<FNumericProperty>(Item.Type, TEXT("WeaponFireRate"));
			if (Rate && Rate->IsFloatingPoint())
			{
				const double Interval = Rate->GetFloatingPointPropertyValue(Rate->ContainerPtrToValuePtr<void>(Item.Type->GetDefaultObject()));
				if (Interval > 0) Out.CyclicRate = FMath::RoundToInt(60.0 / Interval);
			}
		}
		Out.Capacity = Item.Capacity();
		Out.Loaded = *Item.Loaded;
		Out.Reserve = *Item.Reserve;
		Out.bEquipped = Stats == SlotObject(Player, TEXT("SpawnedItemRef"));
		return Out;
	}

	struct FPickupPlan
	{
		EVictoriaPickup Action;
		const TCHAR* Hint;
		int32 Reserve = 0;
	};

	FPickupPlan Plan(const AActor* Player, const FKitItem& Incoming)
	{
		using E = EVictoriaPickup;
		if (!IsValid(Player) || !Incoming.Valid()) return {E::Blocked, TEXT("UNAVAILABLE")};
		auto IsFamily = [&](FName Base)
		{
			for (UClass* Class = Incoming.Type; Class; Class = Class->GetSuperClass())
			{
				if (Class->GetFName() == Base) return true;
			}
			return false;
		};
		if (IsFamily(TEXT("BP_Weapon_Knife_C")))
		{
			if (SlotObject(Player, TEXT("MeleeSlot"))) return {E::Blocked, TEXT("SHEATH FULL")};
			return {E::Melee, TEXT("TAKE KNIFE")};
		}
		if (IsFamily(TEXT("BP_Weapon_Granade_C")))
		{
			const FKitItem Carried(SlotObject(Player, TEXT("ThrowableSlot")));
			if (*Incoming.Loaded != 1 || *Incoming.Reserve != 0) return {E::Blocked, TEXT("NO SPACE")};
			if (!Carried.Valid()) return {E::Throwable, TEXT("TAKE GRENADE")};
			if (Carried.Type != Incoming.Type || *Carried.Loaded + *Carried.Reserve > 0)
				return {E::Blocked, TEXT("POUCH FULL")};
			return {E::ThrowableAmmo, TEXT("TAKE GRENADE")};
		}

		const auto* Component = AActor::GetActorClassDefaultComponent<UVictoriaWeaponComponent>(Incoming.Type);
		const auto SlotType = Component && Component->Profile ? Component->Profile->ResolveSlot() : EVictoriaGunSlot::Inherit;
		const bool Legacy = SlotType == EVictoriaGunSlot::Inherit;
		const bool Pistol = SlotType == EVictoriaGunSlot::Holster ||
			(Legacy && (IsFamily(TEXT("BP_Weapon_Pistol_C")) || IsFamily(TEXT("BP_Weapon_HeavyPistol_C"))));
		const bool LongGun = SlotType == EVictoriaGunSlot::Sling || (Legacy &&
			(IsFamily(TEXT("BP_Weapon_AmericanRifle_C")) || IsFamily(TEXT("BP_Weapon_Sniper_C")) || IsFamily(TEXT("BP_Weapon_Shotgun_C"))));
		const int32 Capacity = Incoming.Capacity();
		if ((!Pistol && !LongGun) || Capacity <= 0) return {E::Blocked, TEXT("NO MATCHING SLOT")};
		const int32 Limit = Capacity * FVictoriaEquipment::MagazineSlots;
		UObject* Slot = SlotObject(Player, Pistol ? TEXT("SecondarySlot") : TEXT("PrimarySlot"));
		if (!Slot)
		{
			return {Pistol ? E::Holster : E::Sling, Pistol ? TEXT("HOLSTER") : TEXT("SLING"),
				FMath::Clamp(*Incoming.Reserve, 0, Limit)};
		}
		const FKitItem Carried(Slot);
		if (!Carried.Valid() || Carried.Type != Incoming.Type)
			return {E::Blocked, Pistol ? TEXT("HOLSTER FULL") : TEXT("SLING FULL")};

		// Duplicate kit weapons supply spare ammo, never a second gun. A
		// partially filled spare still occupies a physical magazine pouch.
		const int32 Used = FMath::DivideAndRoundUp(*Carried.Reserve, Capacity);
		const int32 Free = FVictoriaEquipment::MagazineSlots - Used;
		if (Free <= 0 || *Incoming.Reserve <= 0) return {E::Blocked, TEXT("NO FREE SLOT")};
		return {Pistol ? E::PistolAmmo : E::RifleAmmo, TEXT("TAKE SPARE MAGS"),
			FMath::Min(*Incoming.Reserve, Free * Capacity)};
	}
}

FVictoriaLoadout UVictoriaInventory::Read(const APawn* Player)
{
	return {ReadSlot(Player, TEXT("PrimarySlot")), ReadSlot(Player, TEXT("SecondarySlot")),
		ReadSlot(Player, TEXT("MeleeSlot")), ReadSlot(Player, TEXT("ThrowableSlot"))};
}

void UVictoriaInventory::RefreshMagazine(AActor* Pickup)
{
	const FKitItem Item(SlotObject(Pickup, TEXT("WeaponStats")));
	if (!Item.Valid()) return;
	const auto* Component = AActor::GetActorClassDefaultComponent<UVictoriaWeaponComponent>(Item.Type);
	auto* Mesh = Cast<USkeletalMeshComponent>(SlotObject(Pickup, TEXT("Weapon")));
	if (Mesh && Component && Component->Profile && Component->Profile->VisibleRounds > 0)
	{
		const int32 Size = Component->Profile->VisibleRounds;
		Mesh->SetCustomPrimitiveDataFloat(0, Size - FMath::Clamp(*Item.Loaded, 0, Size));
	}
}

FName UVictoriaInventory::PickupWeaponName(const AActor* Pickup)
{
	const FKitItem Item(SlotObject(Pickup, TEXT("WeaponStats")));
	if (!Item.Valid() || !FindFProperty<FByteProperty>(Item.Type, TEXT("FireMode")) || Item.Capacity() <= 0)
		return NAME_None;
	const auto* Name = FindFProperty<FNameProperty>(Item.Type, TEXT("Name"));
	return Name ? Name->GetPropertyValue_InContainer(Item.Type->GetDefaultObject()) : NAME_None;
}

FText UVictoriaInventory::PickupHint(AActor* Player, UObject* WeaponStats)
{
	return FText::FromString(Plan(Player, FKitItem(WeaponStats)).Hint);
}

EVictoriaPickup UVictoriaInventory::PreparePickup(AActor* Player, UObject* WeaponStats)
{
	const FKitItem Item(WeaponStats);
	const FPickupPlan Result = Plan(Player, Item);
	if (Result.Action != EVictoriaPickup::Blocked)
	{
		*Item.Reserve = Result.Reserve;
	}
	return Result.Action;
}

bool UVictoriaInventory::DropEquipped(APawn* Player)
{
	UObject* Active = SlotObject(Player, TEXT("SpawnedItemRef"));
	if (!Active || (Active != SlotObject(Player, TEXT("PrimarySlot")) && Active != SlotObject(Player, TEXT("SecondarySlot"))))
		return false;
	UObject* Gun = SlotObject(Player, TEXT("SpawnedItem"));
	if (!IsValid(Gun)) return false;
	for (FName Flag : {FName(TEXT("Reloading")), FName(TEXT("IsFire"))})
	{
		const auto* Busy = FindFProperty<FBoolProperty>(Gun->GetClass(), Flag);
		if (Busy && Busy->GetPropertyValue_InContainer(Gun)) return false;
	}
	// Reuse the kit's drop actor, attachments, ammo and save-slot bookkeeping.
	UFunction* Drop = Player->FindFunction(TEXT("SpawnPickup"));
	UFunction* Swap = Player->FindFunction(TEXT("SwapWeapon"));
	if (!Drop || Drop->ParmsSize || !Swap) return false;
	const auto* Next = FindFProperty<FByteProperty>(Swap, TEXT("NextWeapon"));
	if (!Next || !Next->Enum) return false;
	const FName Other = Active == SlotObject(Player, TEXT("PrimarySlot")) ? TEXT("SecondarySlot") : TEXT("PrimarySlot");
	const TCHAR* Target = !SlotObject(Player, Other) ? TEXT("NewEnumerator7") :
		Other == TEXT("SecondarySlot") ? TEXT("NewEnumerator10") : TEXT("NewEnumerator0");
	const int64 NextSlot = Next->Enum->GetValueByNameString(Target);
	if (NextSlot == INDEX_NONE) return false;
	FStructOnScope Args(Swap);
	Next->SetPropertyValue_InContainer(Args.GetStructMemory(), uint8(NextSlot));
	Player->ProcessEvent(Drop, nullptr);
	Player->ProcessEvent(Swap, Args.GetStructMemory());
	return true;
}
