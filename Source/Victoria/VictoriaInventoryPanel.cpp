#include "VictoriaInventoryPanel.h"

#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/Pawn.h"
#include "InputCoreTypes.h"
#include "PreviewScene.h"
#include "Rendering/DrawElements.h"
#include "Rendering/SlateRenderer.h"
#include "Styling/CoreStyle.h"

namespace
{
	constexpr int32 BackButton = 4;
	constexpr int32 DescriptionSize = 12;
	constexpr int32 LineHeight = 22;
	const TCHAR* SlotTitles[] = {TEXT("SHOULDER SLING"), TEXT("RIGHT HOLSTER"), TEXT("SHEATH"), TEXT("POUCH")};
	const FSlateRect Buttons[] = {
		FSlateRect(181,177,296,209), FSlateRect(879,386,994,418), FSlateRect(181,437,296,469),
		FSlateRect(181,478,296,510), FSlateRect(32,557,237,598)
	};

	FGeometry InventoryLayout(const FGeometry& Geo, float ExtraHeight)
	{
		const FVector2f Size = Geo.GetLocalSize();
		const FVector2f Layout(1040,610 + ExtraHeight);
		const float Scale = .95f * FMath::Min(Size.X/Layout.X, Size.Y/Layout.Y);
		return Geo.MakeChild(Layout, FSlateLayoutTransform(Scale, (Size-Layout*Scale)*.5f));
	}
}

// Render only on selection. The preview has no gameplay actors, physics or level lighting.
class FVictoriaWeaponPreview
{
public:
	explicit FVictoriaWeaponPreview(const FVictoriaEquipment& Item)
		: Scene(FPreviewScene::ConstructionValues().SetEditor(false).SetTransactional(false)
			.SetCreatePhysicsScene(false).SetCreateDefaultLighting(false).SetForceMipsResident(false))
	{
		auto* Body = NewObject<USkeletalMeshComponent>();
		Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Body->SetSkeletalMeshAsset(Item.Mesh.Get());
		if (Item.VisibleRounds > 0)
			Body->SetCustomPrimitiveDataFloat(0, Item.VisibleRounds - FMath::Clamp(Item.Loaded, 0, Item.VisibleRounds));
		Scene.AddComponent(Body, FTransform::Identity);
		FBox Bounds = Body->Bounds.GetBox();
		for (const auto& Part : Item.Parts)
		{
			if (!Part.Mesh.IsValid()) continue;
			auto* Mesh = NewObject<UStaticMeshComponent>();
			Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Mesh->SetStaticMesh(Part.Mesh.Get());
			Scene.AddComponent(Mesh, Part.Transform);
			Bounds += Mesh->Bounds.GetBox();
		}

		// Most kit meshes run along Y, but the knife runs along X.
		const FRotator View(-8, Bounds.GetSize().X > Bounds.GetSize().Y ? -102 : -168, 0);
		const FVector Center = Bounds.GetCenter();
		const FVector Span = Bounds.TransformBy(FTransform(View.Quaternion().Inverse())).GetSize();
		const float Width = FMath::Max(Span.Y, Span.Z * 3.2) * 1.13;
		auto Light = [&](FVector Offset, FLinearColor Color, float Intensity)
		{
			auto* Lamp = NewObject<UPointLightComponent>();
			Lamp->SetMobility(EComponentMobility::Movable);
			Lamp->SetIntensityUnits(ELightUnits::Candelas);
			Lamp->SetLightColor(Color);
			Lamp->SetSourceRadius(12);
			Lamp->SetIntensity(Intensity);
			Scene.AddComponent(Lamp, FTransform(Center + View.RotateVector(Offset)));
		};
		Light({-78,-32,62}, {1,.91f,.78f}, 1.25f);
		Light({-60,50,-24}, {.58f,.8f,1}, .45f);
		Light({32,25,46}, {.58f,.85f,1}, 1.55f);

		auto* Target = NewObject<UTextureRenderTarget2D>();
		Target->ClearColor = FLinearColor::Black;
		Target->InitCustomFormat(1536,480,PF_B8G8R8A8,false);
		Target->UpdateResourceImmediate(true);
		auto* Camera = NewObject<USceneCaptureComponent2D>();
		Camera->TextureTarget = Target;
		Camera->CaptureSource = SCS_FinalColorLDR;
		Camera->ProjectionType = ECameraProjectionMode::Orthographic;
		Camera->OrthoWidth = Width;
		Camera->bCaptureEveryFrame = false;
		Camera->bCaptureOnMovement = false;
		auto& PP = Camera->PostProcessSettings;
		PP.bOverride_AutoExposureMethod = true;
		PP.AutoExposureMethod = AEM_Manual;
		PP.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
		PP.AutoExposureApplyPhysicalCameraExposure = false;
		PP.bOverride_AutoExposureBias = true;
		PP.AutoExposureBias = -3.f;
		PP.bOverride_BloomIntensity = true;
		PP.BloomIntensity = 0;
		Scene.AddComponent(Camera, FTransform(View,Center-View.Vector()*180));
		Camera->CaptureScene();
		Brush.SetResourceObject(Target);
		Brush.DrawAs = ESlateBrushDrawType::Image;
		Brush.ImageSize = FVector2f(1536,480);
	}

	FPreviewScene Scene;
	FSlateBrush Brush;
};

void SVictoriaInventoryPanel::Construct(const FArguments& Args)
{
	Player = Args._Player;
	OnClose = Args._OnClose;
	Gear = UVictoriaInventory::Read(Player.Get());
}

const FVictoriaEquipment* SVictoriaInventoryPanel::ItemAt(int32 Index) const
{
	const FVictoriaEquipment* Items[] = {&Gear.Sling,&Gear.Holster,&Gear.Melee,&Gear.Throwable};
	if (Index < 0 || Index >= BackButton || Items[Index]->Name.IsEmpty()) return nullptr;
	if (Index == 3 && Gear.Throwable.Loaded + Gear.Throwable.Reserve <= 0) return nullptr;
	return Items[Index];
}

void SVictoriaInventoryPanel::Inspect(int32 Index)
{
	const auto* Item = ItemAt(Index);
	if (!Item) return;
	Selected = Index;
	Hovered = INDEX_NONE;
	DescriptionLines.Reset();
	if (!Item->Description.IsEmpty())
	{
		const auto Measure = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
		const auto Font = FCoreStyle::GetDefaultFontStyle(TEXT("Regular"), DescriptionSize);
		TArray<FString> Words;
		Item->Description.ParseIntoArrayWS(Words);
		FString Line;
		for (const FString& Word : Words)
		{
			FString Next = Line.IsEmpty() ? Word : Line + TEXT(" ") + Word;
			if (!Line.IsEmpty() && Measure->Measure(Next, Font).X > 964)
			{
				DescriptionLines.Add(MoveTemp(Line));
				Line = Word;
			}
			else Line = MoveTemp(Next);
		}
		if (!Line.IsEmpty()) DescriptionLines.Add(MoveTemp(Line));
	}
	if (Item->Mesh.IsValid()) Preview = MakeShared<FVictoriaWeaponPreview>(*Item);
	Invalidate(EInvalidateWidgetReason::Paint);
}

void SVictoriaInventoryPanel::Back()
{
	if (Selected == INDEX_NONE)
	{
		OnClose.ExecuteIfBound();
		return;
	}
	Selected = Hovered = INDEX_NONE;
	DescriptionLines.Reset();
	Preview.Reset();
	Gear = UVictoriaInventory::Read(Player.Get());
	Invalidate(EInvalidateWidgetReason::Paint);
}

int32 SVictoriaInventoryPanel::HitButton(const FGeometry& Geo, const FPointerEvent& Event) const
{
	const float Extra = DescriptionLines.Num() * LineHeight;
	const auto Point = InventoryLayout(Geo,Extra).AbsoluteToLocal(Event.GetScreenSpacePosition());
	if (Selected != INDEX_NONE) return Buttons[BackButton].ContainsPoint(Point - FVector2f(0,Extra)) ? BackButton : INDEX_NONE;
	for (int32 i = 0; i < BackButton; ++i)
		if (ItemAt(i) && Buttons[i].ContainsPoint(Point)) return i;
	return INDEX_NONE;
}

FCursorReply SVictoriaInventoryPanel::OnCursorQuery(const FGeometry& Geo, const FPointerEvent& Event) const
{
	return FCursorReply::Cursor(HitButton(Geo,Event) == INDEX_NONE ? EMouseCursor::Default : EMouseCursor::Hand);
}

FReply SVictoriaInventoryPanel::OnMouseMove(const FGeometry& Geo, const FPointerEvent& Event)
{
	const int32 Hit = HitButton(Geo,Event);
	if (Hovered != Hit)
	{
		Hovered = Hit;
		Invalidate(EInvalidateWidgetReason::Paint);
	}
	return FReply::Handled();
}

void SVictoriaInventoryPanel::OnMouseLeave(const FPointerEvent& Event)
{
	SLeafWidget::OnMouseLeave(Event);
	Hovered = INDEX_NONE;
	Invalidate(EInvalidateWidgetReason::Paint);
}

FReply SVictoriaInventoryPanel::OnMouseButtonDown(const FGeometry& Geo, const FPointerEvent& Event)
{
	if (Event.GetEffectingButton() == EKeys::LeftMouseButton)
	{
		Pressed = HitButton(Geo,Event);
		if (Pressed != INDEX_NONE) return FReply::Handled().CaptureMouse(SharedThis(this));
	}
	return FReply::Handled();
}

FReply SVictoriaInventoryPanel::OnMouseButtonUp(const FGeometry& Geo, const FPointerEvent& Event)
{
	if (Event.GetEffectingButton() != EKeys::LeftMouseButton || !HasMouseCapture()) return FReply::Handled();
	const int32 Hit = HitButton(Geo,Event);
	if (Pressed == Hit && Hit != INDEX_NONE)
	{
		if (Hit == BackButton) Back();
		else Inspect(Hit);
	}
	Pressed = INDEX_NONE;
	return FReply::Handled().ReleaseMouseCapture();
}

FReply SVictoriaInventoryPanel::OnKeyDown(const FGeometry&, const FKeyEvent& Event)
{
	if (Event.IsRepeat()) return FReply::Handled();
	const FKey Key = Event.GetKey();
	if (Key == EKeys::Tab || Key == EKeys::Escape)
	{
		Back();
	}
	else if (Selected != INDEX_NONE) return FReply::Handled();
	else if (Key == EKeys::One) Inspect(0);
	else if (Key == EKeys::Two) Inspect(1);
	else if (Key == EKeys::Three) Inspect(2);
	else if (Key == EKeys::Four) Inspect(3);
	else if (Key == EKeys::X && Player.IsValid())
	{
		if (UVictoriaInventory::DropEquipped(Player.Get())) OnClose.ExecuteIfBound();
		else
		{
			bDropBlocked = true;
			Invalidate(EInvalidateWidgetReason::Paint);
		}
	}
	return FReply::Handled();
}

int32 SVictoriaInventoryPanel::OnPaint(const FPaintArgs&, const FGeometry& Geo, const FSlateRect&,
	FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle&, bool) const
{
	const float Extra = DescriptionLines.Num() * LineHeight;
	const FGeometry G = InventoryLayout(Geo,Extra);
	const auto* Brush = FCoreStyle::Get().GetBrush("WhiteBrush");
	constexpr auto FX = ESlateDrawEffect::None;
	const FLinearColor Dark(.007f,.014f,.019f), Panel(.021f,.035f,.043f), Edge(.08f,.13f,.15f);
	const FLinearColor White(.88f,.93f,.91f), Muted(.42f,.55f,.56f), Gold(1.f,.64f,.16f), Mint(.24f,.91f,.69f);
	const FLinearColor Cloth(.092f,.137f,.15f), Armor(.15f,.225f,.23f);
	FSlateDrawElement::MakeBox(Out, Layer++, Geo.ToPaintGeometry(), Brush, FX, FLinearColor(0,0,0,.65f));
	auto Rect = [&](float X, float Y, float W, float H, FLinearColor Color)
	{
		FSlateDrawElement::MakeBox(Out, Layer, G.ToPaintGeometry(FVector2f(W,H), FSlateLayoutTransform(FVector2f(X,Y))), Brush, FX, Color);
	};
	auto Line = [&](FVector2f A, FVector2f B, float Weight, FLinearColor Color)
	{
		FSlateDrawElement::MakeLines(Out, Layer, G.ToPaintGeometry(), TArray<FVector2f>{A,B}, FX, Color, true, Weight);
	};
	auto Text = [&](float X, float Y, const FString& Value, int32 Points, FLinearColor Color)
	{
		FSlateDrawElement::MakeText(Out, Layer, G.ToPaintGeometry(FSlateLayoutTransform(FVector2f(X,Y))),
			Value, FCoreStyle::GetDefaultFontStyle(TEXT("Bold"), Points), FX, Color);
	};
	auto Button = [&](int32 Index, FLinearColor Tint)
	{
		const FSlateRect& Box = Buttons[Index];
		const bool Hot = Hovered == Index;
		const bool Return = Index == BackButton;
		const float Top = Box.Top + (Return ? Extra : 0);
		Rect(Box.Left,Top,Box.GetSize().X,Box.GetSize().Y,Hot ? Tint : Edge);
		Text(Box.Left+10,Top+(Return ? 10 : 7),Return ? FString(TEXT("[ TAB ]   Equipment")) :
			FString::Printf(TEXT("[%d]   Inspect"),Index+1),Return ? 12 : 10,Hot ? Dark : Tint);
	};

	Rect(0,0,1040,610+Extra,Dark);
	const FLinearColor Accent = Selected == 1 || Selected == 2 ? Mint : Gold;
	Rect(0,0,1040,3,Accent);
	Rect(30,78,980,1,Edge);
	Rect(30,546+Extra,980,1,Edge);
	if (const auto* Item = ItemAt(Selected))
	{
		Text(32,20,Item->Name,23,White);
		Text(567,32,TEXT("INSPECT    /    ")+FString(SlotTitles[Selected]),11,Muted);
		Text(903,32,Item->bEquipped ? TEXT("IN HANDS") : TEXT("STOWED"),11,Accent);
		Rect(32,96,976,305,Panel);
		++Layer;
		if (Preview)
		{
			FSlateDrawElement::MakeBox(Out, Layer++, G.ToPaintGeometry(FVector2f(976,305),
				FSlateLayoutTransform(FVector2f(32,96))), &Preview->Brush, ESlateDrawEffect::IgnoreTextureAlpha);
		}
		else Text(417,235,TEXT("Preview unavailable"),13,Muted);
		for (float X : {32.f,1006.f})
		{
			for (float Y : {96.f,399.f})
			{
				Rect(X,Y == 96 ? Y : Y-16,2,18,Accent);
				Rect(X == 32 ? X : X-16,Y,18,2,Accent);
			}
		}
		auto Detail = [&](int X, const TCHAR* Label, const FString& Value)
		{
			Text(X,424,Label,10,Muted);
			Text(X,447,Value,17,White);
		};
		if (Selected < 2)
		{
			Detail(32,TEXT("MAGAZINE"),FString::Printf(TEXT("%d / %d"),Item->Loaded,Item->Capacity));
			// Leave room for cartridge names between the three counts and the rate.
			const int32 Step = Item->Caliber.IsEmpty() ? 251 : 169;
			Detail(32+Step,TEXT("RESERVE ROUNDS"),FString::FromInt(Item->Reserve));
			Detail(32+2*Step,TEXT("SPARE MAGAZINES"),FString::Printf(TEXT("%d / %d"),Item->MagazineCount(),FVictoriaEquipment::MagazineSlots));
			if (!Item->Caliber.IsEmpty()) Detail(32+3*Step,TEXT("CALIBER"),Item->Caliber);
			const int32 Last = Item->Caliber.IsEmpty() ? 785 : 824;
			if (Item->CyclicRate > 0)
			{
				FString Label = TEXT("CYCLIC RATE");
				if (!Item->CyclicRateMode.IsEmpty()) Label += TEXT(" / ") + Item->CyclicRateMode.ToUpper();
				Detail(Last,*Label,FString::Printf(TEXT("%d RPM"),Item->CyclicRate));
			}
			else Detail(Last,TEXT("TOTAL ROUNDS"),FString::FromInt(Item->Loaded+Item->Reserve));
			Rect(32,488,976,1,Edge);
			Text(32,504,TEXT("ATTACHMENTS"),10,Accent);
			Text(206,501,Item->Accessories.IsEmpty() ? FString(TEXT("None fitted")) : Item->Accessories,12,White);
			for (int32 i = 0; i < DescriptionLines.Num(); ++i)
			{
				FSlateDrawElement::MakeText(Out, Layer, G.ToPaintGeometry(FSlateLayoutTransform(FVector2f(32,533+i*LineHeight))),
					DescriptionLines[i], FCoreStyle::GetDefaultFontStyle(TEXT("Regular"), DescriptionSize), FX, White);
			}
		}
		else
		{
			Detail(32,TEXT("TYPE"),Selected == 2 ? TEXT("Melee") : TEXT("Throwable"));
			Detail(534,TEXT("CARRIED"),FString::FromInt(Selected == 2 ? 1 : Item->Loaded+Item->Reserve));
		}
		Button(BackButton,Accent);
		return Layer;
	}
	Text(32,19,TEXT("INVENTORY"),24,White);
	Text(235,33,TEXT("/    BODY EQUIPMENT"),11,Muted);
	Text(856,33,TEXT("FIELD LOADOUT"),11,Gold);
	for (int32 i = -5; i <= 5; ++i) Rect(520 + i*32,95,1,432,Panel);
	for (int32 i = 0; i < 14; ++i) Rect(350,103+i*32,340,1,Panel);

	// Mirrored equipment diagram: right-hand gear stays on the screen's right.
	++Layer;
	for (float Side : {-1.f, 1.f})
	{
		const float Hip = 520 + Side*28, Knee = 520 + Side*36, Ankle = 520 + Side*44;
		Line({Hip,319},{Knee,425},49,Cloth);
		Line({Knee,422},{Ankle,499},39,Cloth);
		Line({Ankle,483},{Ankle,516},40,Edge);
		Rect(Ankle-20 + FMath::Min(0.f,Side*9),507,49,16,Armor);
		Rect(Knee-21,406,42,30,Panel);
		Rect(Knee-16,409,32,22,Armor);
		const float Shoulder = 520 + Side*62, Elbow = 520 + Side*84, Wrist = 520 + Side*97;
		Line({Shoulder,186},{Elbow,254},38,Cloth);
		Line({Elbow,250},{Wrist,319},29,Armor);
		Line({Wrist,308},{Wrist+Side*2,340},26,Cloth);
		Rect(Elbow-16,243,32,14,Panel);
		Rect(Shoulder-18,174,36,26,Armor);
	}
	Rect(502,148,36,37,Cloth);
	Rect(494,111,52,48,Armor);
	Rect(501,142,38,25,Cloth);
	Rect(488,122,64,13,Edge);
	Rect(496,131,48,12,Dark);
	Rect(499,132,42,3,Muted);
	Rect(461,174,118,115,Cloth);
	Rect(466,275,108,63,Cloth);
	Rect(471,183,98,106,Panel);
	for (int i = 0; i < 4; ++i) Rect(477,192+i*11,86,6,Edge);
	Rect(460,297,120,20,Dark);
	Rect(507,300,26,14,Armor);
	++Layer;
	for (int i = 0; i < FVictoriaEquipment::MagazineSlots; ++i)
	{
		const float Chest = 473+i*32, Belt = 536+i*15;
		Rect(Chest,247,30,43,Cloth);
		Rect(Chest+3,238,24,19,i < Gear.Sling.MagazineCount() ? Gold : Dark);
		Rect(Chest+2,254,26,28,Armor);
		Rect(Chest+7,260,16,4,Panel);
		Rect(Belt,294,13,29,Panel);
		Rect(Belt+2,291,9,13,i < Gear.Holster.MagazineCount() ? Mint : Dark);
		Rect(Belt+1,305,11,16,Armor);
	}
	// Shoulder strap, receiver, stock, grip and barrel.
	if (!Gear.Sling.Name.IsEmpty())
	{
		Line({567,171},{455,283},8,Dark);
		Line({567,171},{455,283},3,Muted);
		++Layer;
		Line({437,169},{611,252},12,Dark);
		Line({437,169},{611,252},5,Gold);
		Line({467,183},{510,204},14,Gold);
		Line({505,200},{562,229},24,Dark);
		Line({505,200},{562,229},18,Gold);
		Line({525,211},{513,239},12,Gold);
		Line({548,220},{546,242},8,Gold);
		Line({577,236},{609,258},16,Gold);
		Line({614,238},{602,267},6,Gold);
		Line({532,193},{549,201},8,Gold);
	}
	Rect(531,340,53,9,Dark);
	Rect(531,370,53,9,Dark);
	Rect(551,335,31,53,Panel);
	if (!Gear.Holster.Name.IsEmpty())
	{
		Rect(554,333,15,48,Mint);
		Line({561,339},{586,330},12,Mint);
		Rect(551,351,27,19,Armor);
	}
	if (!Gear.Melee.Name.IsEmpty()) Rect(462,310,10,49,Mint);
	if (Gear.Throwable.Loaded + Gear.Throwable.Reserve > 0) Rect(480,302,18,24,Gold);

	++Layer;
	auto Lead = [&](float X, float Y, float ToX, float ToY, FLinearColor Tint)
	{
		const float Bend = X + (X < ToX ? 40 : -40);
		Line({X,Y},{Bend,Y},1.5f,Tint);
		Line({Bend,Y},{ToX,ToY},1.5f,Tint);
		Rect(ToX-3,ToY-3,6,6,Tint);
	};
	Lead(310,162,457,178,Gold);
	Lead(310,311,470,265,Gold);
	Lead(730,217,583,301,Mint);
	Lead(730,371,582,354,Mint);
	++Layer;
	auto Weapon = [&](int X, int Y, const TCHAR* Title, const FVictoriaEquipment& Slot, FLinearColor Tint)
	{
		Rect(X,Y,278,107,Panel);
		Rect(X,Y,3,107,Tint);
		Text(X+17,Y+12,Title,10,Tint);
		Text(X+17,Y+33,Slot.Name.IsEmpty() ? FString(TEXT("EMPTY")) : Slot.Name,17,White);
		Text(X+17,Y+75,Slot.Name.IsEmpty() ? TEXT("Available") : Slot.bEquipped ? TEXT("In hands") : TEXT("Stowed"),11,Muted);
	};
	auto Magazines = [&](int X, int Y, const TCHAR* Title, const FVictoriaEquipment& Slot, FLinearColor Tint)
	{
		Rect(X,Y,278,122,Panel);
		Text(X+16,Y+12,Title,10,Tint);
		for (int i = 0; i < FVictoriaEquipment::MagazineSlots; ++i)
		{
			const int Rounds = FMath::Clamp(Slot.Reserve - i*Slot.Capacity, 0, Slot.Capacity);
			const float Left = X + 16 + i*84;
			Rect(Left,Y+41,76,65,Dark);
			Rect(Left,Y+41,76,3,Rounds ? Tint : Edge);
			Text(Left+9,Y+52,FString::Printf(TEXT("MAG 0%d"),i+1),9,Muted);
			Text(Left+9,Y+76,Rounds ? FString::Printf(TEXT("%d / %d"),Rounds,Slot.Capacity) : FString(TEXT("---")),12,Rounds ? White : Muted);
		}
	};
	Weapon(32,110,TEXT("01    /    SHOULDER SLING"),Gear.Sling,Gold);
	Magazines(32,249,TEXT("PLATE CARRIER    /    RIFLE"),Gear.Sling,Gold);
	Magazines(730,155,TEXT("RIGHT BELT    /    PISTOL"),Gear.Holster,Mint);
	Weapon(730,319,TEXT("02    /    RIGHT HOLSTER"),Gear.Holster,Mint);
	Text(32,404,TEXT("UTILITY"),10,Muted);
	Text(32,443,ItemAt(2) ? Gear.Melee.Name : FString(TEXT("Sheath empty")),11,ItemAt(2) ? White : Muted);
	Text(32,484,ItemAt(3) ? Gear.Throwable.Name : FString(TEXT("Pouch empty")),11,ItemAt(3) ? White : Muted);
	++Layer;
	for (int32 i = 0; i < BackButton; ++i)
		if (ItemAt(i)) Button(i, i == 1 || i == 2 ? Mint : Gold);
	Text(32,567,TEXT("[ TAB ]   Close"),12,White);
	Text(730,567,bDropBlocked ? TEXT("Cannot drop right now") : TEXT("[ X ]   Drop held firearm"),12,bDropBlocked ? Gold : White);
	return Layer;
}
