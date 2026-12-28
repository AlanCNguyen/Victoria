#include "VictoriaInput.h"

#include "EnhancedInputSubsystems.h"
#include "Engine/LocalPlayer.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"

namespace VictoriaInput
{
	UInputAction* MakeAction(UObject* Outer, FName Name, EInputActionValueType ValueType)
	{
		UInputAction* Action = NewObject<UInputAction>(Outer, Name);
		Action->ValueType = ValueType;
		return Action;
	}

	void MapKey(UInputMappingContext* Context, const UInputAction* Action, const FKey& Key,
		bool bNegate, bool bSwizzleYX, bool bNegateYOnly)
	{
		FEnhancedActionKeyMapping& Mapping = Context->MapKey(Action, Key);

		if (bSwizzleYX)
		{
			Mapping.Modifiers.Add(NewObject<UInputModifierSwizzleAxis>(Context));
		}

		if (bNegate || bNegateYOnly)
		{
			UInputModifierNegate* Negate = NewObject<UInputModifierNegate>(Context);
			if (bNegateYOnly)
			{
				Negate->bX = false;
				Negate->bY = true;
				Negate->bZ = false;
			}
			Mapping.Modifiers.Add(Negate);
		}
	}

	void ApplyMappingContext(const APawn* Pawn, const UInputMappingContext* Context)
	{
		const APlayerController* PC = Pawn ? Cast<APlayerController>(Pawn->GetController()) : nullptr;
		if (!PC || !Context)
		{
			return;
		}

		if (UEnhancedInputLocalPlayerSubsystem* Subsystem =
				ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer()))
		{
			Subsystem->ClearAllMappings();
			Subsystem->AddMappingContext(Context, 0);
		}
	}
}
