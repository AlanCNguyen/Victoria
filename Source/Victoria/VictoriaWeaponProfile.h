#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/DataAsset.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "VictoriaWeaponProfile.generated.h"

class UAnimSequence;
class UAnimSequenceBase;
class USoundBase;
class UStaticMesh;
class USkeletalMeshComponent;

UENUM(BlueprintType)
enum class EVictoriaGunSlot : uint8 { Inherit, Sling, Holster };

UENUM(BlueprintType)
enum class EVictoriaAccessory : uint8
{
	Holographic, Scope, Laser, Flashlight, Suppressor, Brake, VerticalGrip, AngledGrip, Akimbo
};

/** Null fields inherit independently. Arm sequences own their notify timing. */
USTRUCT(BlueprintType)
struct FVictoriaWeaponLayer
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Arms")
	TObjectPtr<UAnimSequence> Fire;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Arms")
	TObjectPtr<UAnimSequence> Reload;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Arms")
	TObjectPtr<UAnimSequence> ReloadEmpty;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Arms")
	TObjectPtr<UAnimSequence> Inspect;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Arms")
	TObjectPtr<UAnimSequence> Melee;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Arms")
	TObjectPtr<UAnimSequence> Equip;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Arms")
	TObjectPtr<UAnimSequence> Unequip;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Mechanism")
	TObjectPtr<UAnimSequence> WeaponFire;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Mechanism")
	TObjectPtr<UAnimSequence> WeaponEmpty;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Mechanism")
	TObjectPtr<UAnimSequence> WeaponReload;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Mechanism")
	TObjectPtr<UAnimSequence> WeaponReloadEmpty;

	/** Kit DT_ProceduralAnimValues: base, sprint, grip poses, movement and recoil. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Handling")
	TObjectPtr<UDataAsset> Handling;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Audio")
	TObjectPtr<USoundBase> ShotSound;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Audio")
	TObjectPtr<USoundBase> SuppressedSound;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Audio")
	TObjectPtr<USoundBase> EquipSound;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Audio")
	TObjectPtr<USoundBase> UnequipSound;

	/** Additive kit-space adjustments, in cm and degrees. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Handling")
	FVector SupportOffset = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Handling")
	FRotator SupportRotation = FRotator::ZeroRotator;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Handling")
	FTransform WeaponInHand = FTransform::Identity;
};

USTRUCT(BlueprintType)
struct FVictoriaAttachmentLayer
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly)
	FVictoriaWeaponLayer Overrides;
	UPROPERTY(EditAnywhere, BlueprintReadOnly)
	TObjectPtr<UStaticMesh> Mesh;
	/** Relative to the kit attachment mount, before sight alignment. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly)
	FTransform MountOffset = FTransform::Identity;
};

UCLASS(BlueprintType)
class VICTORIA_API UVictoriaWeaponProfile : public UDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly)
	TObjectPtr<UVictoriaWeaponProfile> Parent;
	UPROPERTY(EditAnywhere, BlueprintReadOnly)
	EVictoriaGunSlot Slot = EVictoriaGunSlot::Inherit;
	UPROPERTY(EditAnywhere, BlueprintReadOnly)
	FVictoriaWeaponLayer Defaults;
	UPROPERTY(EditAnywhere, BlueprintReadOnly)
	TMap<EVictoriaAccessory, FVictoriaAttachmentLayer> Attachments;
	/** Zero disables cartridge visualization. The material reads rounds spent from primitive data 0. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Presentation")
	int32 VisibleRounds = 0;
	/** Weapon clip times where the incoming magazine takes over the live bone. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Presentation")
	float MagazineExchangeTime = 1.15f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Presentation")
	float EmptyMagazineExchangeTime = .40f;
	/** Vertical separation in centimetres between the primary and secondary sight axes. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Presentation")
	float UpperSightHeight = 0.f;

	UFUNCTION(BlueprintPure, Category="Weapons")
	FVictoriaWeaponLayer Resolve(const TArray<EVictoriaAccessory>& Equipped) const;
	EVictoriaGunSlot ResolveSlot() const;
};

/** Add to a kit weapon Blueprint. Only profiles with live presentation features tick. */
UCLASS(ClassGroup=Victoria, meta=(BlueprintSpawnableComponent))
class VICTORIA_API UVictoriaWeaponComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	UVictoriaWeaponComponent();
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Weapons")
	TObjectPtr<UVictoriaWeaponProfile> Profile;
	UPROPERTY(Transient, BlueprintReadOnly, Category="Weapons")
	FVictoriaWeaponLayer Active;
	UPROPERTY(Transient, BlueprintReadOnly, Category="Weapons")
	TArray<EVictoriaAccessory> Equipped;

	virtual void BeginPlay() override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	void ToggleSight();

	UPROPERTY(Transient, BlueprintReadOnly, Category="Weapons")
	bool bUpperSight = false;
	UPROPERTY(Transient, BlueprintReadOnly, Category="Weapons")
	int32 DisplayedRounds = INDEX_NONE;
	UPROPERTY(Transient, BlueprintReadOnly, Category="Weapons")
	int32 SpareRounds = INDEX_NONE;
private:
	bool bWasAiming = false;
	bool bSightChanged = false;
	void UpdateSight(ACharacter* Player);
	void UpdateMagazine(USkeletalMeshComponent* Mesh, int32 Loaded);
};

UCLASS()
class VICTORIA_API UVictoriaWeaponLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	UFUNCTION(BlueprintCallable, Category="Weapons")
	static void PlayWeaponTransition(ACharacter* Player, AActor* Weapon, bool bDrawing);

	UFUNCTION(BlueprintPure, Category="Weapons")
	static UAnimSequence* ResolveReloadMotion(USkeletalMeshComponent* Arms, UAnimSequenceBase* Animation, UAnimSequence* Original);

	UFUNCTION(BlueprintPure, Category="Weapons")
	static float SupportHandWeight(UAnimInstance* Instance, float Original);

	UFUNCTION(BlueprintCallable, Category="Weapons")
	static void RefreshPickupMagazine(AActor* Pickup);

	static void DescribeAttachments(UClass* WeaponClass, UObject* Stats, struct FVictoriaEquipment& Item);
};
