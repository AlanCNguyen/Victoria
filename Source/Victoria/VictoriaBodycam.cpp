#include "VictoriaBodycam.h"

#include "Camera/CameraComponent.h"
#include "HAL/IConsoleManager.h"
#include "UObject/SoftObjectPath.h"
#include "VictoriaCameraFeedSettings.h"

// A/B hook: object path of an alternate VictoriaCameraFeedSettings preset
// (e.g. /Game/CameraFeed/DA_CameraFeed_KL2.DA_CameraFeed_KL2). Empty = reference.
static TAutoConsoleVariable<FString> CVarCameraFeedPreset(
	TEXT("victoria.CameraFeedPreset"),
	TEXT(""),
	TEXT("Alternate camera feed preset object path; empty keeps DA_CameraFeedReference."),
	ECVF_Default);

const UVictoriaCameraFeedSettings* VictoriaBodycam::GetReferenceFeed()
{
	FSoftObjectPath Path(TEXT("/Game/CameraFeed/DA_CameraFeedReference.DA_CameraFeedReference"));
	const FString& Override = CVarCameraFeedPreset.GetValueOnGameThread();
	if (!Override.IsEmpty())
	{
		Path = FSoftObjectPath(Override);
	}
	if (const UVictoriaCameraFeedSettings* Found = Cast<UVictoriaCameraFeedSettings>(Path.TryLoad()))
	{
		return Found;
	}
	return GetDefault<UVictoriaCameraFeedSettings>();
}

void VictoriaBodycam::ApplyLook(UCameraComponent* Camera)
{
	if (!Camera)
	{
		return;
	}

	const UVictoriaCameraFeedSettings* Feed = GetReferenceFeed();
	FPostProcessSettings& Settings = Camera->PostProcessSettings;

	Settings.bOverride_FilmGrainIntensity = true;
	Settings.FilmGrainIntensity = Feed->FilmGrainIntensity;
	Settings.bOverride_ColorSaturation = true;
	Settings.ColorSaturation = Feed->Saturation;
	Settings.bOverride_ColorContrast = true;
	Settings.ColorContrast = Feed->Contrast;
	Settings.bOverride_BloomIntensity = true;
	Settings.BloomIntensity = Feed->BloomIntensity;
	Settings.bOverride_BloomThreshold = true;
	Settings.BloomThreshold = Feed->BloomThreshold;
	Settings.bOverride_VignetteIntensity = true;
	Settings.VignetteIntensity = Feed->VignetteIntensity;
	Settings.bOverride_SceneFringeIntensity = true;
	Settings.SceneFringeIntensity = Feed->FringeIntensity;
	Settings.bOverride_MotionBlurAmount = true;
	Settings.MotionBlurAmount = Feed->MotionBlurAmount;
	// A slight warm cast, as autumn sun reads on a dash camera.
	Settings.bOverride_WhiteTemp = true;
	Settings.WhiteTemp = Feed->WhiteTemp;
	// Cheap sensors lift the shadows a little.
	Settings.bOverride_ColorOffset = true;
	Settings.ColorOffset = Feed->ShadowLift;
	Settings.bOverride_ColorGamma = true;
	Settings.ColorGamma = Feed->Gamma;
	// Slow metering in a bounded range: blown highlights stay readable through
	// dark-to-bright transitions instead of clamping the sensor (MapStandards §9).
	Settings.bOverride_AutoExposureMethod = true;
	Settings.AutoExposureMethod = EAutoExposureMethod::AEM_Basic;
	Settings.bOverride_AutoExposureSpeedUp = true;
	Settings.AutoExposureSpeedUp = Feed->AutoExposureSpeedUp;
	Settings.bOverride_AutoExposureSpeedDown = true;
	Settings.AutoExposureSpeedDown = Feed->AutoExposureSpeedDown;
	Settings.bOverride_AutoExposureMinBrightness = true;
	Settings.AutoExposureMinBrightness = Feed->AutoExposureMinBrightness;
	Settings.bOverride_AutoExposureMaxBrightness = true;
	Settings.AutoExposureMaxBrightness = Feed->AutoExposureMaxBrightness;
	Settings.bOverride_AutoExposureBias = true;
	Settings.AutoExposureBias = Feed->AutoExposureBias;

	// Compression and segmentation materials ride the feed, in order.
	for (const TSoftObjectPtr<UMaterialInterface>& Material : Feed->PostProcessMaterials)
	{
		UMaterialInterface* Loaded = Material.LoadSynchronous();
		if (!Loaded)
		{
			continue;
		}
		const bool bPresent = Settings.WeightedBlendables.Array.ContainsByPredicate(
			[Loaded](const FWeightedBlendable& Entry) { return Entry.Object == Loaded; });
		if (!bPresent)
		{
			Settings.WeightedBlendables.Array.Add(FWeightedBlendable(1.0f, Loaded));
		}
	}
	Camera->PostProcessBlendWeight = 1.0f;
}

FName VictoriaBodycam::StencilClassName(int32 StencilValue)
{
	switch (static_cast<EVictoriaStencilClass>(StencilValue))
	{
	case EVictoriaStencilClass::Road:			return TEXT("ROAD");
	case EVictoriaStencilClass::Vehicle:		return TEXT("VEHICLE");
	case EVictoriaStencilClass::Civilian:		return TEXT("CIVILIAN");
	case EVictoriaStencilClass::Enemy:			return TEXT("SUSPECT");
	case EVictoriaStencilClass::Interactable:	return TEXT("OBJECTIVE");
	default:								return NAME_None;
	}
}

FLinearColor VictoriaBodycam::StencilClassColor(int32 StencilValue)
{
	switch (static_cast<EVictoriaStencilClass>(StencilValue))
	{
	case EVictoriaStencilClass::Road:			return FLinearColor(0.6f, 0.6f, 0.65f);
	case EVictoriaStencilClass::Vehicle:		return FLinearColor(0.3f, 0.65f, 1.0f);
	case EVictoriaStencilClass::Civilian:		return FLinearColor(0.2f, 0.9f, 0.35f);
	case EVictoriaStencilClass::Enemy:			return FLinearColor(1.0f, 0.25f, 0.15f);
	case EVictoriaStencilClass::Interactable:	return FLinearColor(1.0f, 0.75f, 0.15f);
	default:								return FLinearColor::White;
	}
}
