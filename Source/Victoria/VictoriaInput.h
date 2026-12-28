#pragma once

#include "CoreMinimal.h"
#include "InputAction.h"
#include "InputCoreTypes.h"

class UInputMappingContext;
class APawn;

// Builds input actions/mapping contexts in code so the project is playable before any
// Input Action assets exist. Assets assigned in Blueprint subclasses take priority.
namespace VictoriaInput
{
	UInputAction* MakeAction(UObject* Outer, FName Name, EInputActionValueType ValueType);

	void MapKey(UInputMappingContext* Context, const UInputAction* Action, const FKey& Key,
		bool bNegate = false, bool bSwizzleYX = false, bool bNegateYOnly = false);

	// Replaces all active mappings on the pawn's local player with Context.
	void ApplyMappingContext(const APawn* Pawn, const UInputMappingContext* Context);
}
