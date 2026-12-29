#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "VictoriaCameraFeedSettings.generated.h"

class UMaterialInterface;

// MapStandards §9 machine-vision stencil table.
UENUM(BlueprintType)
enum class EVictoriaStencilClass : uint8
{
	None = 0,
	Road = 1,
	Vehicle = 2,
	Civilian = 3,
	Enemy = 4,
	Interactable = 5,
	// Not a detection class: damaged walls, excluded from boxes, ink and outlines.
	DamagedSurface = 6,
};

/**
 * Camera Feed Reference preset (Docs/MapStandards.md §9). One DataAsset holds every
 * tunable of the machine-vision feed - sensor noise, compression, exposure and HUD -
 * so every map is reviewed and captured through identical settings. The reference
 * instance lives at /Game/CameraFeed/DA_CameraFeedReference and is applied to a
 * camera via VictoriaBodycam::ApplyLook.
 */
UCLASS(BlueprintType)
class VICTORIA_API UVictoriaCameraFeedSettings : public UDataAsset
{
	GENERATED_BODY()

public:
	// Upscaling divisor. The feed renders at this percentage of the display resolution.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Feed", meta = (ClampMin = 25.0f, ClampMax = 100.0f))
	float ScreenPercentage = 60.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Feed", meta = (ClampMin = 0.0f, ClampMax = 1.0f))
	float FilmGrainIntensity = 0.45f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Feed", meta = (ClampMin = 0.0f, ClampMax = 1.0f))
	float VignetteIntensity = 0.45f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Feed", meta = (ClampMin = 0.0f, ClampMax = 5.0f))
	float FringeIntensity = 0.5f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Feed", meta = (ClampMin = 0.0f, ClampMax = 1.0f))
	float MotionBlurAmount = 0.35f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Feed", meta = (ClampMin = 1500.0f, ClampMax = 15000.0f))
	float WhiteTemp = 6850.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Feed")
	FVector4 Contrast = FVector4(1.0f, 1.0f, 1.0f, 1.0f);

	// Cheap sensors bloom hard: lamps and lit doorways halo well past threshold.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Feed", meta = (ClampMin = 0.0f))
	float BloomIntensity = 0.675f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Feed")
	float BloomThreshold = 1.0f;

	// Cheap sensors lift the shadows a little (PostProcessSettings::ColorOffset).
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Feed")
	FVector4 ShadowLift = FVector4(0.008f, 0.007f, 0.006f, 0.0f);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Feed")
	FVector4 Gamma = FVector4(1.1f, 1.1f, 1.09f, 1.0f);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Feed")
	FVector4 Saturation = FVector4(1.08f, 1.08f, 1.08f, 1.0f);

	// Slow adaptation (§4/§9): a bounded range keeps blown highlights readable
	// through dark-to-bright transitions instead of clamping the sensor flat.
	// Values are EV100 (r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange=1);
	// the window must reach bright-daylight EV (~14-16) under physical lux lighting.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Exposure")
	float AutoExposureMinBrightness = -2.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Exposure")
	float AutoExposureMaxBrightness = 16.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Exposure")
	float AutoExposureBias = 0.5f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Exposure", meta = (ClampMin = 0.0f))
	float AutoExposureSpeedUp = 1.5f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Exposure", meta = (ClampMin = 0.0f))
	float AutoExposureSpeedDown = 0.7f;

	// Compression: post-process materials appended to the feed camera's blendables,
	// in order (macroblock codec artifacts, stencil segmentation).
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Compression")
	TArray<TSoftObjectPtr<UMaterialInterface>> PostProcessMaterials;

	// Machine-vision HUD (§9): detection boxes + class labels on stencil-tagged actors.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "HUD")
	bool bShowDetectionBoxes = true;

	// In-car video stamp: timestamp/coords across the top, unit text bottom-right.
	// The REC indicator is frame chrome, not part of the stamp, and always draws.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "HUD")
	bool bShowFeedStamp = true;
};
