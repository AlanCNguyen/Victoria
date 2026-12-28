#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "VictoriaFunctionLibrary.generated.h"

class AVictoriaVehiclePawn;
class UCameraComponent;
class UVictoriaCameraFeedSettings;

UCLASS()
class VICTORIA_API UVictoriaFunctionLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	// Nearest enterable vehicle within Range of the character, or null.
	UFUNCTION(BlueprintPure, Category = "Vehicle", meta = (DefaultToSelf = "Context"))
	static AVictoriaVehiclePawn* FindNearestEnterableVehicle(AActor* Context, float Range = 600.0f);

	// Applies the Camera Feed Reference look (MapStandards §9) to a camera.
	UFUNCTION(BlueprintCallable, Category = "Camera Feed")
	static void ApplyBodycamLook(UCameraComponent* Camera);

	// The Camera Feed Reference preset asset.
	UFUNCTION(BlueprintPure, Category = "Camera Feed")
	static const UVictoriaCameraFeedSettings* GetCameraFeedReference();
};
