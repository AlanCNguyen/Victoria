#include "VictoriaVehicleWheels.h"

UVictoriaWheelFront::UVictoriaWheelFront()
{
	AxleType = EAxleType::Front;
	bAffectedBySteering = true;
	MaxSteerAngle = 40.0f;
}

UVictoriaWheelRear::UVictoriaWheelRear()
{
	AxleType = EAxleType::Rear;
	bAffectedByHandbrake = true;
	bAffectedByEngine = true;
}
