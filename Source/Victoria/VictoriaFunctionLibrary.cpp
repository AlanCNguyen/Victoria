#include "VictoriaFunctionLibrary.h"

#include "EngineUtils.h"
#include "VictoriaBodycam.h"
#include "VictoriaCameraFeedSettings.h"
#include "VictoriaVehiclePawn.h"

AVictoriaVehiclePawn* UVictoriaFunctionLibrary::FindNearestEnterableVehicle(AActor* Context, float Range)
{
	if (!Context)
	{
		return nullptr;
	}

	AVictoriaVehiclePawn* Best = nullptr;
	float BestDistSq = FMath::Square(Range);
	for (TActorIterator<AVictoriaVehiclePawn> It(Context->GetWorld()); It; ++It)
	{
		if (!It->CanBeEntered())
		{
			continue;
		}
		const float DistSq = FVector::DistSquared(It->GetActorLocation(), Context->GetActorLocation());
		if (DistSq <= BestDistSq)
		{
			BestDistSq = DistSq;
			Best = *It;
		}
	}
	return Best;
}

void UVictoriaFunctionLibrary::ApplyBodycamLook(UCameraComponent* Camera)
{
	VictoriaBodycam::ApplyLook(Camera);
}

const UVictoriaCameraFeedSettings* UVictoriaFunctionLibrary::GetCameraFeedReference()
{
	return VictoriaBodycam::GetReferenceFeed();
}
