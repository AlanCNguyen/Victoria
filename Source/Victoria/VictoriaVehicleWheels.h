#pragma once

#include "CoreMinimal.h"
#include "ChaosVehicleWheel.h"
#include "VictoriaVehicleWheels.generated.h"

UCLASS()
class VICTORIA_API UVictoriaWheelFront : public UChaosVehicleWheel
{
	GENERATED_BODY()

public:
	UVictoriaWheelFront();
};

UCLASS()
class VICTORIA_API UVictoriaWheelRear : public UChaosVehicleWheel
{
	GENERATED_BODY()

public:
	UVictoriaWheelRear();
};
