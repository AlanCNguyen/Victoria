#pragma once

#include "CoreMinimal.h"
#include "Animation/CurveSequence.h"
#include "Widgets/SCompoundWidget.h"

class APlayerController;
class SBox;

class SVictoriaPhone : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SVictoriaPhone) {}
		SLATE_ARGUMENT(TWeakObjectPtr<APlayerController>, Controller)
		SLATE_EVENT(FSimpleDelegate, OnClose)
	SLATE_END_ARGS()

	void Construct(const FArguments& Args);
	void Present();
	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual FReply OnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override;

private:
	enum class EPage { Home, Contacts, Dial, Call, Inbox, Message, Sites, News, Article, Warrants, Warrant };
	struct FRoute
	{
		EPage Page;
		int32 Index;
	};

	void ShowHome();
	void Visit(EPage Page, int32 Index = 0);
	void Back();
	void RenderPage();
	void Dial();
	FString MissionStatus() const;
	TSharedRef<SWidget> HomeScreen();
	TSharedRef<SWidget> CallScreen();
	TSharedRef<SWidget> Keypad();
	TSharedRef<SWidget> Directory();

	TWeakObjectPtr<APlayerController> Controller;
	FSimpleDelegate OnClose;
	FCurveSequence Raise;
	TSharedPtr<SBox> Screen;
	TArray<FRoute> History;
	TSet<int32> ReadMail;
	TSet<int32> SavedWarrants;
	FString Number;
	double CallStarted = 0;
};
