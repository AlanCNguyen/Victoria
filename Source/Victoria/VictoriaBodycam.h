#pragma once

#include "CoreMinimal.h"

class UCameraComponent;
class UVictoriaCameraFeedSettings;

// The grainy, washed-out, wide-angle bodycam look shared by the on-foot and cockpit cameras.
namespace VictoriaBodycam
{
	void ApplyLook(UCameraComponent* Camera);

	// The Camera Feed Reference preset (/Game/CameraFeed/DA_CameraFeedReference), or
	// the class defaults when the asset is missing.
	const UVictoriaCameraFeedSettings* GetReferenceFeed();

	// MapStandards §9 stencil table helpers.
	FName StencilClassName(int32 StencilValue);
	FLinearColor StencilClassColor(int32 StencilValue);
}
