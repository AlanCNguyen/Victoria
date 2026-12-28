#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "VictoriaHUD.generated.h"

/** Canvas HUD for vehicle status, interaction prompts and mission overlays. */
UCLASS()
class VICTORIA_API AVictoriaHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void DrawHUD() override;

private:
	void OpenPhone();
	void OpenInventory();
	void ToggleWeaponSight();
	void ShowPanel(TSharedRef<SWidget> Panel);
	void ClosePanel();
	TSharedPtr<class SVictoriaPhone> Phone;
	TSharedPtr<SWidget> ActivePanel;

	// MapStandards §9: boxes + class labels on stencil-tagged actors, line of sight only.
	void DrawDetectionBoxes(float Scale);
	void DrawWeaponBox(float Scale);
	TWeakObjectPtr<USkeletalMeshComponent> WeaponMesh;
	FString WeaponLabel;
	int32 LastFireMode = INDEX_NONE;
	bool bLastUpperSight = false;
	double WeaponBoxUntil = 0.0;

	struct FTaggedActor
	{
		TWeakObjectPtr<AActor> Actor;
		int32 Stencil = 0;
		FName PickupName = NAME_None;
	};

	TArray<FTaggedActor> TaggedActors;
	double NextTagScan = 0.0;
};
