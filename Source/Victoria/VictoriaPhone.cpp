#include "VictoriaPhone.h"

#include "Brushes/SlateRoundedBoxBrush.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "VictoriaBountyMode.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SLeafWidget.h"
#include "Widgets/Text/STextBlock.h"

namespace VictoriaPhone
{
	struct FContact { const TCHAR* Name; const TCHAR* Number; const TCHAR* Reply; };
	static const FContact Contacts[] = {
		{TEXT("Dispatch"), TEXT("5550100"), TEXT("Unit 207, you're clear. Check WarrantFinder for your current assignment.")},
		{TEXT("Mara / Field desk"), TEXT("5550142"), TEXT("The resident in 3B isn't on the warrant. Keep the doorway clear for handoff.")},
		{TEXT("Union tips line"), TEXT("5550186"), TEXT("You've reached the city desk. Our next local bulletin goes out at six.")}
	};

	struct FStory { const TCHAR* Source; const TCHAR* Title; const TCHAR* Body; };
	static const FStory Mail[] = {
		{TEXT("Dispatch   /   Priority"), TEXT("New assignment: 3B"),
			TEXT("Unit 207,\n\nThe clerk released the apartment file. Confirm the subject before moving in. A second occupant is expected. Bring the subject out alive.\n\nThe case sheet is attached.")},
		{TEXT("Mara Chen   /   Field desk"), TEXT("The front door"),
			TEXT("Transport is meeting you inside the entrance, not out by the street. Keep the subject close and in sight during handoff.\n\nCall me if you need a refresher.")},
		{TEXT("The Union   /   Morning edition"), TEXT("What's changing on Elm"),
			TEXT("A few blocks of downtown are getting a new look. See the traffic desk's guide to the changes before your next shift.")}
	};
	static const FStory News[] = {
		{TEXT("STREETS   /   08:42"), TEXT("Elm Street gets a quieter morning"),
			TEXT("MANCHESTER  -  The first delivery vans rolled through before sunrise today, hours ahead of the usual rush.\n\nA pilot program moves deliveries away from the downtown lunch hour. Shop owners say the shorter queues have opened up sightlines at the crosswalks.")},
		{TEXT("CITY HALL   /   07:15"), TEXT("Court opens a digital warrant desk"),
			TEXT("Clerks at the district court are replacing overnight paper runs with a mobile docket. Field units can now check a filing and call dispatch from the same case sheet.\n\nArchived records stay visible for reference but do not authorize an arrest.")},
		{TEXT("CULTURE   /   Yesterday"), TEXT("One last show at the Rialto"),
			TEXT("The marquee on Elm will go dark on Sunday for a winter restoration. The final screening sold out in eleven minutes.\n\nThe projection crew plans to keep the original sign and its hand-painted gold lettering.")}
	};
	static const FStory Warrants[] = {
		{TEXT("NH-0317   /   APARTMENT 3B"), TEXT("Apartment 3B"),
			TEXT("Failure to appear  /  Live apprehension\n\nLast seen in the kitchen. One uninvolved resident in the living room. Secure the subject alive and escort them to the front door.")},
		{TEXT("NH-0281   /   CLOSED"), TEXT("Canal Street warehouse"),
			TEXT("Property offense  /  Served\n\nSubject transferred to county custody. No further action requested.")},
		{TEXT("NH-0249   /   CLOSED"), TEXT("West Bridge loading bay"),
			TEXT("Missed hearing  /  Recalled\n\nThe clerk confirmed a revised hearing date. This order is no longer valid.")}
	};

	static const FLinearColor White = FLinearColor::White;
	static const FLinearColor Muted(0.52f, 0.62f, 0.72f);
	static const FLinearColor Mint(0.26f, 0.96f, 0.73f);
	static const FLinearColor Coral(1.f, 0.38f, 0.22f);
	static const FLinearColor Ink(0.009f, 0.017f, 0.033f);
	static const FLinearColor Tile(0.032f, 0.054f, 0.085f);

	static TSharedRef<STextBlock> Label(const FString& Text, int32 Size = 12, FLinearColor Color = White,
		const TCHAR* Face = TEXT("Bold"))
	{
		return SNew(STextBlock).Text(FText::FromString(Text)).ColorAndOpacity(Color)
			.Font(FCoreStyle::GetDefaultFontStyle(Face, Size));
	}

	static TSharedRef<SWidget> Button(TSharedRef<SWidget> Body, TFunction<void()> Click, FLinearColor Color = Tile)
	{
		static const FButtonStyle Style = FButtonStyle()
			.SetNormal(FSlateRoundedBoxBrush(White, 13.f))
			.SetHovered(FSlateRoundedBoxBrush(FLinearColor(1.45f, 1.45f, 1.45f), 13.f))
			.SetPressed(FSlateRoundedBoxBrush(FLinearColor(0.65f, 0.65f, 0.65f), 13.f))
			.SetNormalPadding(FMargin(0)).SetPressedPadding(FMargin(0, 1, 0, -1));
		return SNew(SButton).ButtonStyle(&Style).ButtonColorAndOpacity(Color).IsFocusable(false)
			.ContentPadding(FMargin(12, 11)).OnClicked_Lambda([Click = MoveTemp(Click)]()
			{
				Click();
				return FReply::Handled();
			})[Body];
	}

	static TSharedRef<SWidget> Action(const FString& Text, TFunction<void()> Click, FLinearColor Color = Mint)
	{
		return Button(Label(Text, 11, Ink), MoveTemp(Click), Color);
	}

	static TSharedRef<SWidget> Row(const FString& Caption, const FString& Title, TFunction<void()> Click,
		FLinearColor Accent = Mint)
	{
		auto Heading = Label(Title, 13);
		Heading->SetWrapTextAt(252.f);
		return Button(SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()[Label(Caption, 10, Accent)]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 0)[Heading],
			MoveTemp(Click));
	}

	// Local line art rather than editor-only icon resources or platform emoji fonts.
	class SAppMark : public SLeafWidget
	{
	public:
		SLATE_BEGIN_ARGS(SAppMark) {}
			SLATE_ARGUMENT(int32, Icon)
			SLATE_ARGUMENT(FLinearColor, Tint)
		SLATE_END_ARGS()
		void Construct(const FArguments& Args) { Icon = Args._Icon; Tint = Args._Tint; }
		virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(42, 42); }
		virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geo, const FSlateRect&, FSlateWindowElementList& Out,
			int32 Layer, const FWidgetStyle&, bool) const override
		{
			auto Stroke = [&](TArray<FVector2f> Points)
			{
				FSlateDrawElement::MakeLines(Out, Layer, Geo.ToPaintGeometry(), MoveTemp(Points),
					ESlateDrawEffect::None, Tint, true, 2.5f);
			};
			switch (Icon)
			{
			case 0:
				Stroke({{5,8},{13,5},{18,14},{14,18},{24,28},{28,24},{37,29},{34,37},{26,36},{16,30},{7,18},{5,8}});
				break;
			case 1:
				Stroke({{4,9},{38,9},{38,33},{4,33},{4,9},{21,23},{38,9}});
				break;
			case 2:
				Stroke({{5,6},{32,6},{32,34},{37,34},{37,13}});
				Stroke({{5,6},{5,34},{32,34}});
				for (int32 Y : {13,20,27}) Stroke({{11,float(Y)},{26,float(Y)}});
				break;
			default:
				Stroke({{21,4},{36,10},{34,25},{29,32},{21,38},{13,32},{8,25},{6,10},{21,4}});
				Stroke({{14,20},{19,25},{28,15}});
			}
			return Layer;
		}
	private:
		int32 Icon = 0;
		FLinearColor Tint;
	};
}

using namespace VictoriaPhone;

void SVictoriaPhone::Construct(const FArguments& Args)
{
	Controller = Args._Controller;
	OnClose = Args._OnClose;
	Raise.AddCurve(0, 0.24f, ECurveEaseFunction::CubicOut);
	static const FSlateRoundedBoxBrush Shell(Ink, 32.f, FLinearColor(0.13f,0.16f,0.20f), 4.f);
	static const FSlateRoundedBoxBrush Speaker(FLinearColor::Black, 9.f);
	ChildSlot
	[
		SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
		.BorderBackgroundColor(FLinearColor(0, 0, 0, 0.22f)).Padding(18)
		[
			SNew(SScaleBox).Stretch(EStretch::ScaleToFit).HAlign(HAlign_Right)
			[
				SNew(SBox).WidthOverride(340).HeightOverride(660)
				.RenderTransform_Lambda([this]() -> TOptional<FSlateRenderTransform>
				{
					return FSlateRenderTransform(FVector2f(0, 700.f * (1.f - Raise.GetLerp())));
				})
				[
					SNew(SBorder).BorderImage(&Shell).Padding(FMargin(20, 17))
					[
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight().Padding(8, 3, 8, 16)
						[
							SNew(SHorizontalBox)
							+ SHorizontalBox::Slot()[Label(TEXT("VIA"), 10)]
							+ SHorizontalBox::Slot().AutoWidth()[SNew(SBox).WidthOverride(76).HeightOverride(17)[SNew(SImage).Image(&Speaker)]]
							+ SHorizontalBox::Slot().HAlign(HAlign_Right)[Label(TEXT("5G   87%"), 10)]
						]
						+ SVerticalBox::Slot().FillHeight(1)[SAssignNew(Screen, SBox)]
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 12, 0, 0)
						[
							SNew(SHorizontalBox)
							+ SHorizontalBox::Slot()[Button(Label(TEXT("< Back"),11), [this]{ Back(); })]
							+ SHorizontalBox::Slot().Padding(6, 0)[Button(Label(TEXT("Home"),11), [this]{ ShowHome(); })]
							+ SHorizontalBox::Slot()[Button(Label(TEXT("Close"),11,Coral), [this]{ OnClose.ExecuteIfBound(); })]
						]
					]
				]
			]
		]
	];
}

void SVictoriaPhone::Present()
{
	ShowHome();
	Raise.Play(AsShared());
}

void SVictoriaPhone::ShowHome()
{
	History.Reset();
	Number.Reset();
	Visit(EPage::Home);
}

void SVictoriaPhone::Visit(EPage Page, int32 Index)
{
	History.Add({Page, Index});
	if (Page == EPage::Message) ReadMail.Add(Index);
	if (Page == EPage::Call) CallStarted = FPlatformTime::Seconds();
	RenderPage();
}

void SVictoriaPhone::Back()
{
	if (History.Num() <= 1)
	{
		OnClose.ExecuteIfBound();
		return;
	}
	History.Pop();
	RenderPage();
}

FReply SVictoriaPhone::OnKeyDown(const FGeometry&, const FKeyEvent& Event)
{
	const FKey Key = Event.GetKey();
	if (!Event.IsRepeat())
	{
		if (Key == EKeys::Escape || Key == EKeys::M) OnClose.ExecuteIfBound();
		else if (Key == EKeys::BackSpace) Back();
		else if (Key == EKeys::Home) ShowHome();
	}
	return FReply::Handled();
}

FString SVictoriaPhone::MissionStatus() const
{
	if (Controller.IsValid())
	{
		if (const auto* Mode = Controller->GetWorld()->GetAuthGameMode<AVictoriaBountyMode>())
		{
			return Mode->Objective();
		}
	}
	return TEXT("On file  /  Apartment scenario");
}

TSharedRef<SWidget> SVictoriaPhone::HomeScreen()
{
	auto App = [this](int32 Icon, const FString& Name, FLinearColor Tint, EPage Page)
	{
		return Button(SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 9, 0, 10)[SNew(SAppMark).Icon(Icon).Tint(Tint)]
			+ SVerticalBox::Slot().AutoHeight()[Label(Name, 12)],
			[this,Page]{ Visit(Page); });
	};
	auto Clock = Label(TEXT(""), 44);
	Clock->SetText(TAttribute<FText>::CreateLambda([]{ return FText::FromString(FDateTime::Now().ToString(TEXT("%H:%M"))); }));
	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().Padding(4, 5, 0, 0)[Label(TEXT("MANCHESTER   /   NH"), 10, Mint)]
		+ SVerticalBox::Slot().AutoHeight().Padding(2, 0)[Clock]
		+ SVerticalBox::Slot().AutoHeight().Padding(4, 0, 0, 18)[Label(FText::AsDate(FDateTime::Now(), EDateTimeStyle::Full).ToString(), 12, Muted)]
		+ SVerticalBox::Slot().AutoHeight()
		[
			Row(TEXT("FIELD DESK    /    NH-0317"), TEXT("Open apartment brief   >"), [this]{ Visit(EPage::Warrant); }, Coral)
		]
		+ SVerticalBox::Slot().FillHeight(1).Padding(0, 16, 0, 5)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().Padding(0,0,5,0)[App(0, TEXT("Phone"), Mint, EPage::Contacts)]
			+ SHorizontalBox::Slot().Padding(5,0,0,0)[App(1, FString::Printf(TEXT("Email   %d"), int32(UE_ARRAY_COUNT(Mail)) - ReadMail.Num()), FLinearColor(0.3f,0.67f,1), EPage::Inbox)]
		]
		+ SVerticalBox::Slot().FillHeight(1).Padding(0, 5, 0, 16)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().Padding(0,0,5,0)[App(2, TEXT("News"), FLinearColor(1,0.75f,0.29f), EPage::News)]
			+ SHorizontalBox::Slot().Padding(5,0,0,0)[App(3, TEXT("WarrantFinder"), Coral, EPage::Warrants)]
		]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[Label(TEXT("M / ESC   Put away"), 10, Muted)];
}

void SVictoriaPhone::Dial()
{
	for (int32 i = 0; i < UE_ARRAY_COUNT(Contacts); ++i)
	{
		if (Number == Contacts[i].Number)
		{
			Visit(EPage::Call, i);
			return;
		}
	}
	if (!Number.IsEmpty()) Visit(EPage::Call, INDEX_NONE);
}

TSharedRef<SWidget> SVictoriaPhone::Keypad()
{
	auto Keys = SNew(SVerticalBox);
	auto Display = Label(TEXT(""), 23);
	Display->SetText(TAttribute<FText>::CreateLambda([this]()
	{
		return FText::FromString(Number.IsEmpty() ? FString(TEXT("Enter number")) : Number);
	}));
	Keys->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0,18)[Display];
	for (int32 Y = 0; Y < 4; ++Y)
	{
		auto Line = SNew(SHorizontalBox);
		for (int32 X = 0; X < 3; ++X)
		{
			const int32 Key = Y * 3 + X;
			const FString Digit = Key == 9 ? TEXT("Clear") : Key == 11 ? TEXT("Del") : FString::FromInt(Key == 10 ? 0 : Key + 1);
			Line->AddSlot().Padding(3)[Button(Label(Digit, 14), [this,Digit,Key]
			{
				if (Key == 9) Number.Reset();
				else if (Key == 11) Number = Number.LeftChop(1);
				else if (Number.Len() < 7) Number += Digit;
			})];
		}
		Keys->AddSlot().AutoHeight()[Line];
	}
	Keys->AddSlot().AutoHeight().Padding(3,12)[Action(TEXT("Call"), [this]{ Dial(); })];
	return Keys;
}

TSharedRef<SWidget> SVictoriaPhone::CallScreen()
{
	const int32 Index = History.Last().Index;
	const FContact* Contact = Index == INDEX_NONE ? nullptr : &Contacts[Index];
	auto Timer = Label(TEXT(""), 13, Mint);
	Timer->SetText(TAttribute<FText>::CreateLambda([this,Contact]
	{
		const int32 Elapsed = int32(FPlatformTime::Seconds() - CallStarted) - 1;
		if (Elapsed < 0) return FText::FromString(TEXT("Calling..."));
		if (!Contact) return FText::FromString(TEXT("Not in service"));
		return FText::FromString(FString::Printf(TEXT("Connected   %02d:%02d"), Elapsed / 60, Elapsed % 60));
	}));
	auto Reply = Label(TEXT(""), 15, White, TEXT("Regular"));
	Reply->SetWrapTextAt(270.f);
	Reply->SetText(TAttribute<FText>::CreateLambda([this,Contact]
	{
		if (!Contact || FPlatformTime::Seconds() - CallStarted < 1.0) return FText::GetEmpty();
		return FText::FromString(Contact->Reply);
	}));
	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 55, 0, 8)[Label(Contact ? FString(Contact->Name) : Number, 20)]
		+ SVerticalBox::Slot().AutoHeight()[Timer]
		+ SVerticalBox::Slot().FillHeight(1).Padding(0, 38, 0, 0)[Reply]
		+ SVerticalBox::Slot().AutoHeight().Padding(0,0,0,25)[Action(TEXT("End call"), [this]{ Back(); }, Coral)];
}

TSharedRef<SWidget> SVictoriaPhone::Directory()
{
	const auto [Page, Index] = History.Last();
	auto List = SNew(SScrollBox);
	auto Add = [&List](TSharedRef<SWidget> Content)
	{
		List->AddSlot().Padding(1, 0, 8, 10)[Content];
	};
	auto Story = [&](const FStory& Item)
	{
		Add(Label(Item.Source, 10, Mint));
		auto Title = Label(Item.Title, 19);
		Title->SetWrapTextAt(278.f);
		Add(Title);
		auto Body = Label(Item.Body, 13, White, TEXT("Regular"));
		Body->SetWrapTextAt(278.f);
		Add(Body);
	};
	auto AddressBar = [&](const FString& Address)
	{
		Add(Button(Label(Address + TEXT("    v"), 11, Muted), [this]{ Visit(EPage::Sites); }));
	};
	if (Page == EPage::News || Page == EPage::Article)
	{
		AddressBar(Page == EPage::News ? TEXT("union.local/city") : FString::Printf(TEXT("union.local/city/%d"), Index + 1));
		Add(Label(TEXT("The Union"), 25, White, TEXT("BoldItalic")));
	}
	if (Page == EPage::Warrants || Page == EPage::Warrant)
	{
		AddressBar(Page == EPage::Warrants ? TEXT("warrantfinder.local/docket") : FString::Printf(TEXT("warrantfinder.local/%.7s"), Warrants[Index].Source));
		Add(Label(TEXT("WarrantFinder"), 22, Coral));
	}
	switch (Page)
	{
	case EPage::Contacts:
		Add(Label(TEXT("Contacts"), 24));
		for (int32 i = 0; i < UE_ARRAY_COUNT(Contacts); ++i)
		{
			Add(Row(Contacts[i].Number, Contacts[i].Name, [this,i]{ Visit(EPage::Call, i); }));
		}
		Add(Action(TEXT("Open keypad"), [this]{ Visit(EPage::Dial); }));
		break;
	case EPage::Inbox:
		Add(Label(TEXT("Inbox"), 24));
		for (int32 i = 0; i < UE_ARRAY_COUNT(Mail); ++i)
		{
			const bool Read = ReadMail.Contains(i);
			Add(Row(FString(Read ? TEXT("") : TEXT("NEW   ")) + Mail[i].Source, Mail[i].Title,
				[this,i]{ Visit(EPage::Message, i); }, Read ? Muted : Mint));
		}
		break;
	case EPage::Message:
		Story(Mail[Index]);
		if (Index == 0) Add(Action(TEXT("View NH-0317   >"), [this]{ Visit(EPage::Warrant); }));
		if (Index == 1) Add(Action(TEXT("Call Mara"), [this]{ Visit(EPage::Call, 1); }));
		if (Index == 2) Add(Action(TEXT("Read at union.local   >"), [this]{ Visit(EPage::Article); }));
		break;
	case EPage::Sites:
		Add(Label(TEXT("Browse"), 24));
		Add(Row(TEXT("union.local"), TEXT("The Union  /  City news"), [this]{ Visit(EPage::News); }));
		Add(Row(TEXT("warrantfinder.local"), TEXT("WarrantFinder  /  Docket"), [this]{ Visit(EPage::Warrants); }, Coral));
		Add(Label(TEXT("SAVED CASES"), 10, Muted));
		if (SavedWarrants.IsEmpty()) Add(Label(TEXT("No bookmarks yet"), 12));
		for (int32 i : SavedWarrants)
		{
			Add(Row(Warrants[i].Source, Warrants[i].Title, [this,i]{ Visit(EPage::Warrant, i); }, Coral));
		}
		break;
	case EPage::News:
		for (int32 i = 0; i < UE_ARRAY_COUNT(News); ++i)
		{
			Add(Row(News[i].Source, News[i].Title, [this,i]{ Visit(EPage::Article, i); }));
		}
		Add(Action(TEXT("City links   /   WarrantFinder  >"), [this]{ Visit(EPage::Warrants); }, Coral));
		break;
	case EPage::Article:
		Story(News[Index]);
		if (Index == 1) Add(Action(TEXT("Visit warrantfinder.local   >"), [this]{ Visit(EPage::Warrants); }, Coral));
		Add(Action(TEXT("All headlines"), [this]{ Visit(EPage::News); }));
		break;
	case EPage::Warrants:
		for (int32 i = 0; i < UE_ARRAY_COUNT(Warrants); ++i)
		{
			Add(Row(Warrants[i].Source, FString(SavedWarrants.Contains(i) ? TEXT("[Saved] ") : TEXT("")) + Warrants[i].Title,
				[this,i]{ Visit(EPage::Warrant, i); }, i == 0 ? Coral : Muted));
		}
		break;
	case EPage::Warrant:
		Story(Warrants[Index]);
		if (Index == 0)
		{
			auto Status = Label(TEXT(""), 12, Mint);
			Status->SetWrapTextAt(270.f);
			Status->SetText(TAttribute<FText>::CreateLambda([this]{ return FText::FromString(MissionStatus()); }));
			Add(Status);
		}
		Add(Action(SavedWarrants.Contains(Index) ? TEXT("Remove bookmark") : TEXT("Bookmark case"), [this,Index]
		{
			if (!SavedWarrants.Remove(Index)) SavedWarrants.Add(Index);
			RenderPage();
		}));
		Add(Action(TEXT("Call dispatch"), [this]{ Visit(EPage::Call); }, Coral));
		break;
	default:
		checkNoEntry();
	}
	return List;
}

void SVictoriaPhone::RenderPage()
{
	switch (History.Last().Page)
	{
	case EPage::Home: Screen->SetContent(HomeScreen()); break;
	case EPage::Call: Screen->SetContent(CallScreen()); break;
	case EPage::Dial: Screen->SetContent(Keypad()); break;
	default: Screen->SetContent(Directory()); break;
	}
}
