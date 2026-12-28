#include "VictoriaBallistics.h"

#if WITH_EDITOR
#include "EdGraphSchema_K2.h"
#include "Engine/Blueprint.h"
#include "K2Node_CallFunction.h"
#include "K2Node_FunctionEntry.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/KismetEditorUtilities.h"

bool UVictoriaBallistics::InstallShotHooks(UBlueprint* Blueprint)
{
	if (!Blueprint || Blueprint->GetName() != TEXT("BP_Item_Base")) return false;
	for (UEdGraph* Graph : Blueprint->FunctionGraphs)
	{
		if (Graph->GetFName() != TEXT("Fire_HitScan")) continue;
		TArray<UK2Node_CallFunction*> Traces;
		UK2Node_FunctionEntry* Entry = nullptr;
		UFunction* Hook = StaticClass()->FindFunctionByName(GET_FUNCTION_NAME_CHECKED(UVictoriaBallistics, ContinueShot));
		for (UEdGraphNode* Node : Graph->Nodes)
		{
			if (auto* Start = Cast<UK2Node_FunctionEntry>(Node)) Entry = Start;
			auto* Call = Cast<UK2Node_CallFunction>(Node);
			if (Call && Call->GetTargetFunction() == UKismetSystemLibrary::StaticClass()->FindFunctionByName(TEXT("LineTraceSingle")))
				Traces.Add(Call);
		}
		if (Traces.Num() != 2 || !Entry || !Hook) return false;
		const auto* Schema = GetDefault<UEdGraphSchema_K2>();
		for (auto* Trace : Traces)
		{
			auto* Then = Trace->FindPin(UEdGraphSchema_K2::PN_Then);
			auto* Hit = Trace->FindPin(TEXT("OutHit"));
			if (!Then || Then->LinkedTo.Num() != 1 || !Hit) return false;
			auto* Existing = Cast<UK2Node_CallFunction>(Then->LinkedTo[0]->GetOwningNode());
			if (Existing && Existing->GetTargetFunction() == Hook) continue;

			// Preserve the kit's spread, loop, debug options and first-hit effects.
			FGraphNodeCreator<UK2Node_CallFunction> Builder(*Graph);
			auto* Call = Builder.CreateNode();
			Call->SetFromFunction(Hook);
			Call->NodePosX = Trace->NodePosX + 350;
			Call->NodePosY = Trace->NodePosY - 190;
			Builder.Finalize();
			for (FName Name : { FName("IsMelee"), FName("IsShotgun") })
			{
				if (!Entry->FindPin(Name) || !Schema->TryCreateConnection(Entry->FindPin(Name), Call->FindPinChecked(Name)))
					return false;
			}
			if (!Schema->TryCreateConnection(Hit, Call->FindPinChecked(TEXT("Hit")))) return false;
			auto* Next = Then->LinkedTo[0];
			Then->BreakLinkTo(Next);
			if (!Schema->TryCreateConnection(Then, Call->FindPinChecked(UEdGraphSchema_K2::PN_Execute)) ||
				!Schema->TryCreateConnection(Call->FindPinChecked(UEdGraphSchema_K2::PN_Then), Next)) return false;
			FBlueprintEditorUtils::MarkBlueprintAsModified(Blueprint);
		}
		FKismetEditorUtilities::CompileBlueprint(Blueprint);
		return Blueprint->Status == BS_UpToDate || Blueprint->Status == BS_UpToDateWithWarnings;
	}
	return false;
}
#endif
