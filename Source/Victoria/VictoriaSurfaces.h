#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "Engine/EngineTypes.h"
#include "Subsystems/WorldSubsystem.h"
#include "VictoriaSurfaces.generated.h"

UCLASS(BlueprintType)
class VICTORIA_API UVictoriaSurfaceProperties : public UDataAsset
{
	GENERATED_BODY()
public:
	UVictoriaSurfaceProperties();

	/** Budget per cm. Zero or missing means solid cover. */
	UPROPERTY(EditAnywhere, Category="Surfaces", meta=(ClampMin="0"))
	TMap<TEnumAsByte<EPhysicalSurface>, float> Resistance;
};

USTRUCT(BlueprintType)
struct FVictoriaShotSettings
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, Category="Shot", meta=(ClampMin="0"))
	float Budget = 38.f;

	UPROPERTY(EditAnywhere, Category="Shot", meta=(ClampMin="0"))
	float EnvironmentDamage = 25.f;
};

UCLASS(BlueprintType)
class VICTORIA_API UVictoriaBallisticSettings : public UDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, Category="Shot")
	TObjectPtr<UVictoriaSurfaceProperties> Surfaces;

	UPROPERTY(EditAnywhere, Category="Shot")
	FVictoriaShotSettings Rifle;

	UPROPERTY(EditAnywhere, Category="Shot")
	FVictoriaShotSettings Pistol = {21.f, 15.f};

	UPROPERTY(EditAnywhere, Category="Shot")
	FVictoriaShotSettings Shotgun = {16.f, 55.f};

	UPROPERTY(EditAnywhere, Category="Shot", meta=(ClampMin="0", ClampMax="8"))
	int32 MaxLayers = 3;

	UPROPERTY(EditAnywhere, Category="Shot", meta=(ClampMin="0"))
	float ExitCost = 2.f;

	UPROPERTY(EditAnywhere, Category="Door", meta=(ClampMin="1"))
	float LatchHealth = 20.f;

	UPROPERTY(EditAnywhere, Category="Door", meta=(ClampMin="1"))
	float HingeHealth = 25.f;

	UPROPERTY(EditAnywhere, Category="Door", meta=(ClampMin="0.1"))
	float DebrisSeconds = 10.f;
};

/** Keep tuning resident across shots without modifying individual game modes. */
UCLASS()
class VICTORIA_API UVictoriaSurfaces : public UWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	const UVictoriaBallisticSettings& GetSettings() const;
	float Resistance(const FHitResult& Hit, bool bDoor, bool& bWood) const;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMesh> WoodChip;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> ChipMaterial;

private:
	UPROPERTY()
	TObjectPtr<UVictoriaBallisticSettings> Settings;
};
