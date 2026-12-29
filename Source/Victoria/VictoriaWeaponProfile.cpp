#include "VictoriaWeaponProfile.h"

#include "Animation/AnimInstance.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Animation/Skeleton.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Character.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/ConfigCacheIni.h"
#include "Sound/SoundBase.h"
#include "UObject/StructOnScope.h"
#include "UObject/UnrealType.h"
#include "VictoriaInventory.h"

namespace
{
	using EAccessory = EVictoriaAccessory;
	using FChain = TArray<const UVictoriaWeaponProfile*, TInlineAllocator<4>>;

	FChain Lineage(const UVictoriaWeaponProfile* Profile)
	{
		FChain Chain;
		while (Profile && !Chain.Contains(Profile))
		{
			Chain.Insert(Profile, 0);
			Profile = Profile->Parent;
		}
		return Chain;
	}

	void Overlay(FVictoriaWeaponLayer& Target, const FVictoriaWeaponLayer& Layer)
	{
		// All asset references are optional overrides. Transforms compose instead.
		for (TFieldIterator<FObjectProperty> Field(FVictoriaWeaponLayer::StaticStruct()); Field; ++Field)
		{
			if (UObject* Asset = Field->GetObjectPropertyValue_InContainer(&Layer))
				Field->SetObjectPropertyValue_InContainer(&Target, Asset);
		}
		Target.SupportOffset += Layer.SupportOffset;
		Target.SupportRotation += Layer.SupportRotation;
		Target.WeaponInHand = Layer.WeaponInHand * Target.WeaponInHand;
	}

	UObject* ReadObject(const UObject* Owner, FName Key)
	{
		if (!IsValid(Owner)) return nullptr;
		const auto* Field = FindFProperty<FObjectProperty>(Owner->GetClass(), Key);
		return Field ? Field->GetObjectPropertyValue_InContainer(Owner) : nullptr;
	}

	void OverrideAsset(UObject* Owner, FName Key, UObject* Asset)
	{
		if (!Asset) return;
		auto* Field = FindFProperty<FObjectProperty>(Owner->GetClass(), Key);
		if (Field && Asset->IsA(Field->PropertyClass))
		{
			Field->SetObjectPropertyValue_InContainer(Owner, Asset);
			return;
		}
		UE_LOG(LogTemp, Warning, TEXT("Weapon profile: cannot assign %s to %s.%s"),
			*Asset->GetName(), *Owner->GetName(), *Key.ToString());
	}

	// Kit Blueprint structs append a GUID to each field. Read the serialized
	// enum names rather than translated labels or mutable ordinal positions.
	template<class T>
	T* KitField(const UStruct* Type, const TCHAR* Prefix)
	{
		for (TFieldIterator<T> It(Type); It; ++It)
			if (It->GetName().StartsWith(Prefix)) return *It;
		return nullptr;
	}

	struct FMount
	{
		EAccessory Accessory;
		const TCHAR* Slot;
		int32 Enumerator;
		const TCHAR* Mesh;
		const TCHAR* Component;
	};

	const FMount Mounts[] = {
		{EAccessory::Holographic, TEXT("Sight_"), 4, TEXT("OpticSightMesh"), TEXT("OpticSight")},
		{EAccessory::Scope, TEXT("Sight_"), 7, TEXT("ScopeSightMesh"), TEXT("OpticSight")},
		{EAccessory::Laser, TEXT("Laser_"), 4, TEXT("LaserMesh"), TEXT("Laser")},
		{EAccessory::Flashlight, TEXT("Laser_"), 3, TEXT("LaserMesh"), TEXT("Laser")},
		{EAccessory::Suppressor, TEXT("Muzzle_"), 4, TEXT("SuppressorMesh"), TEXT("Muzzle")},
		{EAccessory::Brake, TEXT("Muzzle_"), 3, TEXT("CompensatorMesh"), TEXT("Muzzle")},
		{EAccessory::VerticalGrip, TEXT("Grip_"), 2, TEXT("VerticalMesh"), TEXT("Grip")},
		{EAccessory::AngledGrip, TEXT("Grip_"), 3, TEXT("AngledMesh"), TEXT("Grip")},
		{EAccessory::Akimbo, TEXT("Grip_"), 4, nullptr, nullptr}
	};

	void ReadAttachments(UObject* Stats, TArray<EAccessory>& Out)
	{
		if (!Stats) return;
		auto* Data = FindFProperty<FStructProperty>(Stats->GetClass(), TEXT("ItemData"));
		auto* Slots = Data ? KitField<FStructProperty>(Data->Struct, TEXT("Attachments_")) : nullptr;
		if (!Slots) return;
		const void* Values = Slots->ContainerPtrToValuePtr<void>(Data->ContainerPtrToValuePtr<void>(Stats));
		for (const FMount& Mount : Mounts)
		{
			const auto* Field = KitField<FByteProperty>(Slots->Struct, Mount.Slot);
			if (!Field || !Field->Enum) continue;
			if (Field->Enum->GetNameStringByValue(Field->GetPropertyValue_InContainer(Values)) ==
				FString::Printf(TEXT("NewEnumerator%d"), Mount.Enumerator))
				Out.Add(Mount.Accessory);
		}
	}

	void ApplyHandling(AActor* Gun, const FVictoriaWeaponLayer& Layer)
	{
		OverrideAsset(Gun, TEXT("ProceduralValues"), Layer.Handling);
		if (!Layer.WeaponInHand.Equals(FTransform::Identity))
		{
			auto* Field = FindFProperty<FStructProperty>(Gun->GetClass(), TEXT("Hand_R_SocketOffset"));
			if (Field && Field->Struct == TBaseStructure<FTransform>::Get())
			{
				auto& Offset = *Field->ContainerPtrToValuePtr<FTransform>(Gun);
				Offset = Layer.WeaponInHand * Offset;
			}
		}
		if (Layer.SupportOffset.IsZero() && Layer.SupportRotation.IsZero()) return;
		UObject* Source = ReadObject(Gun, TEXT("ProceduralValues"));
		if (!Source) return;
		// The arms AnimBP reads these poses continuously. Never edit the family asset.
		UObject* Local = DuplicateObject(Source, Gun);
		auto* Data = FindFProperty<FStructProperty>(Local->GetClass(), TEXT("WeaponValues"));
		if (!Data) return;
		void* Values = Data->ContainerPtrToValuePtr<void>(Local);
		for (const FString Prefix : {TEXT("Normal"), TEXT("VerticalGrip"), TEXT("AngledGrip")})
		{
			auto* Loc = KitField<FStructProperty>(Data->Struct, *(Prefix + TEXT("LeftHandLoc_")));
			auto* Rot = KitField<FStructProperty>(Data->Struct, *(Prefix + TEXT("LeftHandRot_")));
			if (Loc && Loc->Struct == TBaseStructure<FVector>::Get())
				*Loc->ContainerPtrToValuePtr<FVector>(Values) += Layer.SupportOffset;
			if (Rot && Rot->Struct == TBaseStructure<FRotator>::Get())
				*Rot->ContainerPtrToValuePtr<FRotator>(Values) += Layer.SupportRotation;
		}
		OverrideAsset(Gun, TEXT("ProceduralValues"), Local);
	}

	bool Fits(const UAnimSequence* Clip, const USkeletalMeshComponent* Mesh)
	{
		const USkeletalMesh* Asset = Mesh ? Mesh->GetSkeletalMeshAsset() : nullptr;
		const USkeleton* Target = Asset ? Asset->GetSkeleton() : nullptr;
		const USkeleton* Source = Clip ? Clip->GetSkeleton() : nullptr;
		if (!Target || !Source) return false;
		// The engine's IsCompatibleForRuntime is compiled into editor builds only.
		return Target == Source || Target->GetCompatibleSkeletons().Contains(TSoftObjectPtr<USkeleton>(const_cast<USkeleton*>(Source)))
			|| Source->GetCompatibleSkeletons().Contains(TSoftObjectPtr<USkeleton>(const_cast<USkeleton*>(Target)));
	}
}

FVictoriaWeaponLayer UVictoriaWeaponProfile::Resolve(const TArray<EVictoriaAccessory>& Equipped) const
{
	FVictoriaWeaponLayer Result;
	const FChain Chain = Lineage(this);
	for (const auto* Profile : Chain) Overlay(Result, Profile->Defaults);
	for (const FMount& Mount : Mounts)
	{
		if (!Equipped.Contains(Mount.Accessory)) continue;
		for (const auto* Profile : Chain)
			if (const auto* Layer = Profile->Attachments.Find(Mount.Accessory))
				Overlay(Result, Layer->Overrides);
	}
	return Result;
}

EVictoriaGunSlot UVictoriaWeaponProfile::ResolveSlot() const
{
	EVictoriaGunSlot Result = EVictoriaGunSlot::Inherit;
	for (const auto* Profile : Lineage(this))
		if (Profile->Slot != EVictoriaGunSlot::Inherit) Result = Profile->Slot;
	return Result;
}

UVictoriaWeaponComponent::UVictoriaWeaponComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false;
}

void UVictoriaWeaponComponent::BeginPlay()
{
	Super::BeginPlay();
	if (!Profile) return;
	// SwapWeapon assigns SpawnedItemRef before spawning the actor. Components
	// begin before the item's Blueprint reads its hand transform and attachments.
	AActor* Gun = GetOwner();
	ACharacter* Player = UGameplayStatics::GetPlayerCharacter(this, 0);
	if (!Player) return;
	ReadAttachments(ReadObject(Player, TEXT("SpawnedItemRef")), Equipped);
	SetComponentTickEnabled(Profile->VisibleRounds > 0 || Profile->UpperSightHeight > 0);
	Active = Profile->Resolve(Equipped);
	ApplyHandling(Gun, Active);
	auto* Mesh = Cast<USkeletalMeshComponent>(ReadObject(Gun, TEXT("Item_Mesh")));
	auto ApplyClip = [&](FName Key, UAnimSequence* Clip, USkeletalMeshComponent* Target)
	{
		if (Fits(Clip, Target)) OverrideAsset(Gun, Key, Clip);
		else if (Clip) UE_LOG(LogTemp, Warning, TEXT("Ignoring incompatible %s for %s"), *Clip->GetName(), *Key.ToString());
	};
	ApplyClip(TEXT("Arms_FireAnimation"), Active.Fire, Player->GetMesh());
	ApplyClip(TEXT("Arms_ReloadAnim"), Active.Reload, Player->GetMesh());
	ApplyClip(TEXT("Arms_EmptyReloadAnim"), Active.ReloadEmpty, Player->GetMesh());
	ApplyClip(TEXT("Arms_InspectAnimation"), Active.Inspect, Player->GetMesh());
	ApplyClip(TEXT("Arms_MeleeAnimation"), Active.Melee, Player->GetMesh());
	ApplyClip(TEXT("WeaponAnim"), Active.WeaponFire, Mesh);
	ApplyClip(TEXT("EmptyWeaponAnim"), Active.WeaponEmpty, Mesh);
	OverrideAsset(Gun, TEXT("FireSound"), Active.ShotSound);
	OverrideAsset(Gun, TEXT("SupressorSound"), Active.SuppressedSound);
	OverrideAsset(Gun, TEXT("EquipSound"), Active.EquipSound);
	OverrideAsset(Gun, TEXT("UnequipSound"), Active.UnequipSound);
	for (const auto* Definition : Lineage(Profile))
	{
		for (const auto& Mount : Mounts)
		{
			if (!Mount.Component || !Equipped.Contains(Mount.Accessory)) continue;
			const auto* Layer = Definition->Attachments.Find(Mount.Accessory);
			if (!Layer) continue;
			OverrideAsset(Gun, Mount.Mesh, Layer->Mesh);
			auto* Component = Cast<USceneComponent>(ReadObject(Gun, Mount.Component));
			if (Component && !Layer->MountOffset.Equals(FTransform::Identity))
				Component->SetRelativeTransform(Layer->MountOffset * Component->GetRelativeTransform());
		}
	}
}

void UVictoriaWeaponComponent::ToggleSight()
{
	if (!Profile || Profile->UpperSightHeight <= 0 || !Equipped.Contains(EAccessory::Scope)) return;
	bUpperSight = !bUpperSight;
	bSightChanged = true;
}

void UVictoriaWeaponComponent::UpdateSight(ACharacter* Player)
{
	UObject* Proc = ReadObject(Player, TEXT("AC_ProceduralAnimation"));
	if (!Proc) return;
	UClass* Type = Proc->GetClass();
	const auto* Aim = FindFProperty<FBoolProperty>(Type, TEXT("IsAim"));
	const bool bAiming = Aim && Aim->GetPropertyValue_InContainer(Proc);
	if (bAiming != bWasAiming)
	{
		if (auto* Mesh = Cast<USkeletalMeshComponent>(ReadObject(GetOwner(), TEXT("Item_Mesh"))))
			Mesh->SetCustomPrimitiveDataFloat(1, bAiming ? 1.f : 0.f);
	}
	if (!bAiming)
	{
		bWasAiming = false;
		return;
	}
	const auto* Poses = FindFProperty<FArrayProperty>(Type, TEXT("HandTransforms"));
	const auto* Location = FindFProperty<FStructProperty>(Type, TEXT("AimLoc"));
	const auto* Target = FindFProperty<FStructProperty>(Type, TEXT("HandTargetLocation"));
	const auto* Inner = Poses ? CastField<FStructProperty>(Poses->Inner) : nullptr;
	if (!Inner || Inner->Struct != TBaseStructure<FTransform>::Get() || !Location || !Target ||
		Location->Struct != TBaseStructure<FVector>::Get() || Target->Struct != Location->Struct) return;
	FScriptArrayHelper Array(Poses, Poses->ContainerPtrToValuePtr<void>(Proc));
	if (Array.Num() != 1) return;
	const FTransform& Base = *reinterpret_cast<const FTransform*>(Array.GetRawPtr(0));
	// Keep the kit's cached primary transform intact. Its pose timeline reads
	// AimLoc, and its spring follows HandTargetLocation once the timeline ends.
	const FVector Lower = Base.GetLocation();
	const FVector Upper = Lower - Base.GetUnitAxis(EAxis::Z) * Profile->UpperSightHeight;
	FVector& AimLoc = *Location->ContainerPtrToValuePtr<FVector>(Proc);
	FVector& Hand = *Target->ContainerPtrToValuePtr<FVector>(Proc);
	if (bUpperSight || bSightChanged)
	{
		AimLoc = bUpperSight ? Upper : Lower;
		if (Hand.Equals(Lower, .05) || Hand.Equals(Upper, .05)) Hand = AimLoc;
	}
	if (bSightChanged || (bUpperSight && !bWasAiming))
	{
		// Reuse the kit's interpolated sight and scope FOV presets.
		if (UFunction* Fov = Player->FindFunction(TEXT("FOV")))
		{
			if (auto* Field = FindFProperty<FByteProperty>(Fov, TEXT("TargetFOV")); Field && Field->Enum)
			{
				const int64 Value = Field->Enum->GetValueByNameString(bUpperSight ? TEXT("NewEnumerator0") : TEXT("NewEnumerator14"));
				if (Value != INDEX_NONE)
				{
					FStructOnScope Args(Fov);
					Field->SetPropertyValue_InContainer(Args.GetStructMemory(), uint8(Value));
					Player->ProcessEvent(Fov, Args.GetStructMemory());
				}
			}
		}
	}
	bSightChanged = false;
	bWasAiming = true;
}

void UVictoriaWeaponComponent::UpdateMagazine(USkeletalMeshComponent* Mesh, int32 Loaded)
{
	const AActor* Gun = GetOwner();
	const int32 Size = Profile->VisibleRounds;
	int32 Seated = Loaded;
	int32 Spare = 0;
	const auto* Reload = FindFProperty<FBoolProperty>(Gun->GetClass(), TEXT("Reloading"));
	if (Reload && Reload->GetPropertyValue_InContainer(Gun))
	{
		// The kit commits ammo at the end. The mesh changes hands earlier:
		// tactical clips exchange two bones, empty clips reuse one off screen.
		const auto* Reserve = FindFProperty<FIntProperty>(Gun->GetClass(), TEXT("MaxAmmo"));
		const int32 Available = Reserve ? Reserve->GetPropertyValue_InContainer(Gun) : 0;
		Spare = Loaded + FMath::Clamp(Available, 0, Size - Loaded);
		const float Exchange = Loaded ? Profile->MagazineExchangeTime : Profile->EmptyMagazineExchangeTime;
		if (const auto* Anim = Mesh->GetSingleNodeInstance(); Anim && Anim->GetCurrentTime() >= Exchange)
			Swap(Seated, Spare);
	}
	if (Seated != DisplayedRounds)
	{
		Mesh->SetCustomPrimitiveDataFloat(0, Size - Seated);
		DisplayedRounds = Seated;
	}
	if (Spare != SpareRounds)
	{
		if (auto* Other = Cast<UStaticMeshComponent>(ReadObject(Gun, TEXT("SpareMag"))))
			Other->SetCustomPrimitiveDataFloat(0, Size - Spare);
		SpareRounds = Spare;
	}
}

void UVictoriaWeaponComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	AActor* Gun = GetOwner();
	if (!Profile || !IsValid(Gun)) return;
	if (Profile->VisibleRounds > 0)
	{
		const auto* Ammo = FindFProperty<FIntProperty>(Gun->GetClass(), TEXT("AmmoCount"));
		auto* Mesh = Cast<USkeletalMeshComponent>(ReadObject(Gun, TEXT("Item_Mesh")));
		if (Ammo && Mesh)
			UpdateMagazine(Mesh, FMath::Clamp(Ammo->GetPropertyValue_InContainer(Gun), 0, Profile->VisibleRounds));
	}
	if (Profile->UpperSightHeight > 0 && Equipped.Contains(EAccessory::Scope))
	{
		ACharacter* Player = Cast<ACharacter>(ReadObject(Gun, TEXT("PlayerRef")));
		if (Player && ReadObject(Player, TEXT("SpawnedItem")) == Gun) UpdateSight(Player);
	}
}

void UVictoriaWeaponLibrary::RefreshPickupMagazine(AActor* Pickup)
{
	UVictoriaInventory::RefreshMagazine(Pickup);
}

void UVictoriaWeaponLibrary::DescribeAttachments(UClass* WeaponClass, UObject* Stats, FVictoriaEquipment& Item)
{
	TArray<EAccessory> Equipped;
	ReadAttachments(Stats, Equipped);
	const auto* Component = AActor::GetActorClassDefaultComponent<UVictoriaWeaponComponent>(WeaponClass);
	if (Component && Component->Profile)
	{
		Item.VisibleRounds = Component->Profile->VisibleRounds;
		// Inspection copy belongs to the individual model, not its shared rifle family.
		const FString Section = TEXT("WeaponInspection ") + Component->Profile->GetOutermost()->GetName();
		GConfig->GetString(*Section, TEXT("Caliber"), Item.Caliber, GGameIni);
		GConfig->GetString(*Section, TEXT("CyclicRateMode"), Item.CyclicRateMode, GGameIni);
		GConfig->GetString(*Section, TEXT("Description"), Item.Description, GGameIni);
	}
	const auto Chain = Lineage(Component ? Component->Profile.Get() : nullptr);
	for (const auto& Mount : Mounts)
	{
		if (!Equipped.Contains(Mount.Accessory)) continue;
		if (!Item.Accessories.IsEmpty()) Item.Accessories += TEXT("    /    ");
		const FString Label = StaticEnum<EAccessory>()->GetNameStringByValue(static_cast<int64>(Mount.Accessory));
		Item.Accessories += FName::NameToDisplayString(Label, false);
		if (!Mount.Component) continue;
		const auto* Template = AActor::GetActorClassDefaultComponentByName<USceneComponent>(WeaponClass, Mount.Component);
		if (!Template) continue;
		FTransform Pose = Template->GetRelativeTransform();
		auto* Mesh = Cast<UStaticMesh>(ReadObject(WeaponClass->GetDefaultObject(), Mount.Mesh));
		for (const auto* Definition : Chain)
		{
			if (const auto* Layer = Definition->Attachments.Find(Mount.Accessory))
			{
				if (Layer->Mesh) Mesh = Layer->Mesh;
				Pose = Layer->MountOffset * Pose;
			}
		}
		if (Mesh) Item.Parts.Add(FVictoriaPreviewPart{Mesh, Pose});
	}
}

void UVictoriaWeaponLibrary::PlayWeaponTransition(ACharacter* Player, AActor* Weapon, bool bDrawing)
{
	if (!IsValid(Player) || !IsValid(Weapon)) return;
	const auto* Component = Weapon->FindComponentByClass<UVictoriaWeaponComponent>();
	if (!Component) return;
	UAnimSequence* Clip = bDrawing ? Component->Active.Equip : Component->Active.Unequip;
	if (!Fits(Clip, Player->GetMesh())) return;
	auto* Main = Player->GetMesh()->GetAnimInstance();
	auto* Arms = Main ? Main->GetLinkedAnimGraphInstanceByTag(TEXT("upperbody")) : nullptr;
	// Fit the existing 0.3 s swap window; the kit still owns interruption and inventory.
	if (Arms) Arms->PlaySlotAnimationAsDynamicMontage(Clip, TEXT("DefaultSlot"), .05f, .05f, Clip->GetPlayLength() / .3f);
}

UAnimSequence* UVictoriaWeaponLibrary::ResolveReloadMotion(USkeletalMeshComponent* Arms, UAnimSequenceBase* Animation, UAnimSequence* Original)
{
	auto* Gun = Cast<AActor>(ReadObject(Arms ? Arms->GetOwner() : nullptr, TEXT("SpawnedItem")));
	const auto* Component = IsValid(Gun) ? Gun->FindComponentByClass<UVictoriaWeaponComponent>() : nullptr;
	if (!Component || !Animation) return Original;
	UAnimSequence* Clip = nullptr;
	if (Animation == ReadObject(Gun, TEXT("Arms_EmptyReloadAnim"))) Clip = Component->Active.WeaponReloadEmpty;
	else if (Animation == ReadObject(Gun, TEXT("Arms_ReloadAnim"))) Clip = Component->Active.WeaponReload;
	return Fits(Clip, Cast<USkeletalMeshComponent>(ReadObject(Gun, TEXT("Item_Mesh")))) ? Clip : Original;
}

float UVictoriaWeaponLibrary::SupportHandWeight(UAnimInstance* Instance, float Original)
{
	const float Release = Instance ? Instance->GetCurveValue(TEXT("VictoriaReleaseLeftHand")) : 0.f;
	return Original * (1.f - FMath::Clamp(Release, 0.f, 1.f));
}
