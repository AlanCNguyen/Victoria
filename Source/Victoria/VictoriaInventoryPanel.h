#pragma once

#include "CoreMinimal.h"
#include "VictoriaInventory.h"
#include "Widgets/SLeafWidget.h"

class SVictoriaInventoryPanel : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SVictoriaInventoryPanel) {}
		SLATE_ARGUMENT(TWeakObjectPtr<APawn>, Player)
		SLATE_EVENT(FSimpleDelegate, OnClose)
	SLATE_END_ARGS()

	void Construct(const FArguments& Args);
	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual FReply OnKeyDown(const FGeometry&, const FKeyEvent& Key) override;
	virtual FReply OnMouseMove(const FGeometry&, const FPointerEvent&) override;
	virtual void OnMouseLeave(const FPointerEvent&) override;
	virtual FReply OnMouseButtonDown(const FGeometry&, const FPointerEvent&) override;
	virtual FReply OnMouseButtonUp(const FGeometry&, const FPointerEvent&) override;
	virtual FCursorReply OnCursorQuery(const FGeometry&, const FPointerEvent&) const override;
	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1040, 610); }
	virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geo, const FSlateRect&, FSlateWindowElementList& Out,
		int32 Layer, const FWidgetStyle&, bool) const override;

private:
	const FVictoriaEquipment* ItemAt(int32 Index) const;
	int32 HitButton(const FGeometry& Geo, const FPointerEvent& Event) const;
	void Inspect(int32 Index);
	void Back();

	TWeakObjectPtr<APawn> Player;
	FSimpleDelegate OnClose;
	FVictoriaLoadout Gear;
	TArray<FString> DescriptionLines;
	TSharedPtr<class FVictoriaWeaponPreview> Preview;
	int32 Selected = INDEX_NONE;
	int32 Hovered = INDEX_NONE;
	int32 Pressed = INDEX_NONE;
	bool bDropBlocked = false;
};
