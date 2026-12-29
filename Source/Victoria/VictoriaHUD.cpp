#include "VictoriaHUD.h"

#include "Camera/PlayerCameraManager.h"
#include "CanvasItem.h"
#include "Components/InputComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Font.h"
#include "Engine/GameViewportClient.h"
#include "Engine/SkeletalMesh.h"
#include "EngineUtils.h"
#include "GameFramework/Actor.h"
#include "GameFramework/PlayerController.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/SlateRenderer.h"
#include "UObject/UnrealType.h"
#include "VictoriaBodycam.h"
#include "VictoriaBountyMode.h"
#include "VictoriaCameraFeedSettings.h"
#include "VictoriaCharacter.h"
#include "VictoriaGameMode.h"
#include "VictoriaHealthComponent.h"
#include "VictoriaInventory.h"
#include "VictoriaInventoryPanel.h"
#include "VictoriaNPC.h"
#include "VictoriaPhone.h"
#include "VictoriaSuspectPawn.h"
#include "VictoriaVehiclePawn.h"
#include "VictoriaWeaponProfile.h"

void AVictoriaHUD::BeginPlay()
{
	Super::BeginPlay();
	if (PlayerOwner && PlayerOwner->IsLocalPlayerController())
	{
		EnableInput(PlayerOwner);
		InputComponent->BindKey(EKeys::M, IE_Pressed, this, &AVictoriaHUD::OpenPhone);
		InputComponent->BindKey(EKeys::Tab, IE_Pressed, this, &AVictoriaHUD::OpenInventory);
		InputComponent->BindKey(EKeys::N, IE_Pressed, this, &AVictoriaHUD::ToggleWeaponSight);
	}
}

void AVictoriaHUD::ToggleWeaponSight()
{
	APawn* Pawn = GetOwningPawn();
	if (!Pawn || ActivePanel || PlayerOwner->IsPaused()) return;
	const auto* Field = FindFProperty<FObjectProperty>(Pawn->GetClass(), TEXT("SpawnedItem"));
	AActor* Gun = Field ? Cast<AActor>(Field->GetObjectPropertyValue_InContainer(Pawn)) : nullptr;
	if (IsValid(Gun))
	{
		if (auto* Component = Gun->FindComponentByClass<UVictoriaWeaponComponent>()) Component->ToggleSight();
	}
}

void AVictoriaHUD::OpenPhone()
{
	if (!Phone)
	{
		SAssignNew(Phone, SVictoriaPhone)
			.Controller(PlayerOwner)
			.OnClose(FSimpleDelegate::CreateUObject(this, &AVictoriaHUD::ClosePanel));
	}
	Phone->Present();
	ShowPanel(Phone.ToSharedRef());
}

void AVictoriaHUD::OpenInventory()
{
	if (!GetOwningPawn() || GetOwningPawn()->IsA<AVictoriaVehiclePawn>()) return;
	ShowPanel(SNew(SVictoriaInventoryPanel)
		.Player(GetOwningPawn())
		.OnClose(FSimpleDelegate::CreateUObject(this, &AVictoriaHUD::ClosePanel)));
}

void AVictoriaHUD::ShowPanel(TSharedRef<SWidget> Panel)
{
	UGameViewportClient* Viewport = GetWorld()->GetGameViewport();
	if (ActivePanel || !Viewport || !GetOwningPawn() || PlayerOwner->bShowMouseCursor || PlayerOwner->IsPaused()) return;
	ActivePanel = Panel;
	Viewport->AddViewportWidgetContent(Panel, 100);
	PlayerOwner->FlushPressedKeys();
	PlayerOwner->SetShowMouseCursor(true);
	PlayerOwner->SetInputMode(FInputModeUIOnly().SetWidgetToFocus(Panel).SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock));
}

void AVictoriaHUD::ClosePanel()
{
	if (!ActivePanel) return;
	if (UGameViewportClient* Viewport = GetWorld()->GetGameViewport())
	{
		Viewport->RemoveViewportWidgetContent(ActivePanel.ToSharedRef());
	}
	ActivePanel.Reset();
	if (IsValid(PlayerOwner))
	{
		PlayerOwner->SetShowMouseCursor(false);
		PlayerOwner->SetInputMode(FInputModeGameOnly());
	}
}

void AVictoriaHUD::EndPlay(const EEndPlayReason::Type Reason)
{
	ClosePanel();
	Phone.Reset();
	Super::EndPlay(Reason);
}

void AVictoriaHUD::DrawHUD()
{
	Super::DrawHUD();

	if (!Canvas)
	{
		return;
	}

	const UFont* Font = LoadObject<UFont>(nullptr, TEXT("/Engine/EngineFonts/Roboto.Roboto"));
	const FLinearColor HintColor(1.0f, 1.0f, 1.0f, 0.75f);
	const FLinearColor Amber(1.0f, 0.75f, 0.15f);
	const float Scale = Canvas->ClipY / 600.0f;
	const float Width = Canvas->ClipX;
	const float Height = Canvas->ClipY;
	APawn* Pawn = GetOwningPawn();
	if (ActivePanel)
	{
		const auto* Health = Pawn ? Pawn->FindComponentByClass<UVictoriaHealthComponent>() : nullptr;
		if (!Pawn || (Health && Health->IsDead())) ClosePanel();
	}
	const AVictoriaGameMode* GameMode = GetWorld()->GetAuthGameMode<AVictoriaGameMode>();
	const UVictoriaCameraFeedSettings* Feed = VictoriaBodycam::GetReferenceFeed();

	// A Slate font is rasterized at its final size, so small overlay text stays crisp.
	auto FontInfo = [Font, Scale](float Size)
	{
		return FSlateFontInfo(Font, FMath::RoundToInt32(11.0f * Size * Scale), TEXT("Bold"));
	};
	auto TextWidth = [&FontInfo](const FString& String, float Size)
	{
		return static_cast<float>(FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(String, FontInfo(Size)).X);
	};
	auto Text = [this, Scale, &FontInfo](const FString& String, const FLinearColor& Color, float X, float Y, float Size = 1.0f)
	{
		FCanvasTextItem Item(FVector2D(X, Y), FText::FromString(String), FontInfo(Size), Color);
		Item.EnableShadow(FLinearColor(0.0f, 0.0f, 0.0f, Color.A), FVector2D(1.5f * Scale, 1.5f * Scale));
		Canvas->DrawItem(Item);
	};
	auto RightAligned = [Scale, Width, &Text, &TextWidth](const FString& String, float Y)
	{
		Text(String, FLinearColor::White, Width - TextWidth(String, 1.0f) - 24.0f * Scale, Y);
	};
	auto Centered = [Width, &Text, &TextWidth](const FString& String, const FLinearColor& Color, float Y, float Size)
	{
		Text(String, Color, (Width - TextWidth(String, Size)) * 0.5f, Y, Size);
	};

	if (const auto* Health = Pawn ? Pawn->FindComponentByClass<UVictoriaHealthComponent>() : nullptr;
		Health && Health->IsInSafeRoom())
	{
		Centered(TEXT("SAFE ROOM"), FLinearColor(0.55f, 1.0f, 0.8f), 44.0f * Scale, 0.9f);
	}

	// Stamped like the in-car video: date, time and position across the top, unit in the corner.
	if (Feed->bShowFeedStamp)
	{
		const FDateTime Now = FDateTime::Now();
		const float Latitude = 32.70984f + (Pawn ? Pawn->GetActorLocation().X / 11100000.0f : 0.0f);
		Centered(Now.ToString(TEXT("%m/%d/%y %H:%M:%S")), FLinearColor::White, 12.0f * Scale, 0.9f);
		Centered(FString::Printf(TEXT("N%.5f W83.62461"), Latitude), FLinearColor::White, 32.0f * Scale, 0.9f);
	}

	if (FMath::Fmod(GetWorld()->GetRealTimeSeconds(), 1.2f) < 0.8f)
	{
		DrawRect(FLinearColor::Red, Width - 90.0f * Scale, 18.0f * Scale, 12.0f * Scale, 12.0f * Scale);
	}
	Text(TEXT("REC"), FLinearColor::White, Width - 70.0f * Scale, 14.0f * Scale);

	if (Feed->bShowFeedStamp)
	{
		RightAligned(TEXT("GSP"), Height - 92.0f * Scale);
		RightAligned(TEXT("TROOP C"), Height - 70.0f * Scale);
		RightAligned(TEXT("UNIT 207"), Height - 48.0f * Scale);
	}

	if (const AVictoriaVehiclePawn* Vehicle = Cast<AVictoriaVehiclePawn>(Pawn))
	{
		const int32 Gear = Vehicle->GetCurrentGear();
		const FString GearText = Gear < 0 ? FString(TEXT("R")) : Gear == 0 ? FString(TEXT("N")) : FString::FromInt(Gear);

		Text(FString::Printf(TEXT("Patrol: %d MPH   GEAR %s"), FMath::RoundToInt(FMath::Abs(Vehicle->GetSpeedMph())), *GearText),
			FLinearColor::White, 30.0f * Scale, Height - 48.0f * Scale);
		Text(TEXT("WASD drive   Space handbrake   Q lights/siren   C camera   E exit   R reset"),
			HintColor, 30.0f * Scale, Height - 70.0f * Scale, 0.85f);

		auto Indicator = [this, Scale, Width, Height, &Text](const TCHAR* Label, bool bOn, float Offset)
		{
			const float X = Width * 0.5f + Offset * Scale;
			DrawRect(bOn ? FLinearColor(0.05f, 0.6f, 0.05f) : FLinearColor(0.8f, 0.8f, 0.8f),
				X, Height - 26.0f * Scale, 10.0f * Scale, 10.0f * Scale);
			Text(Label, FLinearColor::White, X + 15.0f * Scale, Height - 31.0f * Scale, 0.9f);
		};
		Indicator(TEXT("Mic 1"), Vehicle->IsEmergencyEquipmentOn(), -110.0f);
		Indicator(TEXT("Brakes"), Vehicle->IsBraking(), -35.0f);
		Indicator(TEXT("Lights"), Vehicle->IsEmergencyEquipmentOn(), 50.0f);
	}
	else if (const AVictoriaCharacter* Character = Cast<AVictoriaCharacter>(Pawn))
	{
		if (Character->FindVehicleToEnter())
		{
			Centered(TEXT("Press E to enter your cruiser"), FLinearColor::White, Height * 0.5f + 40.0f * Scale, 1.1f);
		}
	}

	DrawDetectionBoxes(Scale);
	if (!ActivePanel && Pawn && !Pawn->IsA<AVictoriaVehiclePawn>())
	{
		DrawWeaponBox(Scale);
	}

	if (const auto* Bounty = GetWorld()->GetAuthGameMode<AVictoriaBountyMode>())
	{
		const FLinearColor Shade(0.009f,0.015f,0.013f,.78f);
		if (Bounty->IsOver())
		{
			DrawRect(Shade,0,Height*.35f,Width,130*Scale);
			Centered(Bounty->bCaptured ? TEXT("3B   /   WARRANT SERVED") : TEXT("3B   /   WARRANT FAILED"),Amber,Height*.35f+14*Scale,.9f);
			Centered(Bounty->Result,FLinearColor::White,Height*.35f+40*Scale,2.f);
			Centered(TEXT("ENTER   Retry apartment"),HintColor,Height*.35f+96*Scale,1);
			return;
		}
		if (Bounty->HasWarrant())
		{
			const FString Objective = Bounty->Objective();
			DrawRect(Shade,18*Scale,18*Scale,TextWidth(Objective,1)+28*Scale,57*Scale);
			DrawRect(Amber,18*Scale,18*Scale,3*Scale,57*Scale);
			Text(TEXT("03B   /   LIVE WARRANT"),Amber,31*Scale,24*Scale,.82f);
			Text(Objective,FLinearColor::White,31*Scale,45*Scale);
		}
		if (Bounty->IsEscorting() && Pawn)
		{
			const FVector Exit = Bounty->Handoff();
			const float M = FVector::Dist2D(Exit,Pawn->GetActorLocation())*.01f;
			FVector2D P;
			if (!GetOwningPlayerController()->ProjectWorldLocationToScreen(Exit,P))
				P = FVector2D(Width*.5f,Height*.18f);
			const FString Tag = FString::Printf(TEXT("HANDOFF  %.1fm"),M);
			const float X = FMath::Clamp(float(P.X),100*Scale,Width-100*Scale);
			Text(Tag,Amber,X-TextWidth(Tag,1)*.5f,FMath::Clamp(float(P.Y),100*Scale,Height*.68f));
		}
		if (const AVictoriaNPC* NPC = Bounty->Focus)
		{
			const FString Tag = FString(NPC->bSuspect ? TEXT("SUSPECT") : TEXT("CIVILIAN")) + TEXT("   /   ") + NPC->Status();
			const FString Hint = Bounty->Prompt();
			const float W = FMath::Max(TextWidth(Tag,.9f),TextWidth(Hint,1.05f))+32*Scale;
			DrawRect(Shade,(Width-W)*.5f,Height*.765f,W,60*Scale);
			Centered(Tag,NPC->Hostile() ? FLinearColor::Red : Amber,Height*.765f+7*Scale,.9f);
			Centered(Hint,FLinearColor::White,Height*.765f+30*Scale,1.05f);
			DrawRect(Amber,(Width-W)*.5f,Height*.765f+59*Scale,W*Bounty->CuffProgress,3*Scale);
		}
		return;
	}

	if (!GameMode)
	{
		return;
	}

	const float Seconds = GameMode->GetPursuitSeconds();
	const FString Timer = FString::Printf(TEXT("%02d:%04.1f"), FMath::FloorToInt32(Seconds / 60.0f), FMath::Fmod(Seconds, 60.0f));
	const int32 Meters = FMath::RoundToInt(GameMode->GetSuspectDistanceMeters());

	switch (GameMode->GetPursuitState())
	{
	case EVictoriaPursuit::Staging:
		Text(TEXT("SR 17 NB   TRAFFIC STOP PENDING"), Amber, 30.0f * Scale, 26.0f * Scale);
		Text(FString::Printf(TEXT("Red sedan ahead, %d m"), Meters), FLinearColor::White, 30.0f * Scale, 56.0f * Scale);
		break;

	case EVictoriaPursuit::Ready:
		Text(FString::Printf(TEXT("SUSPECT  %d m   STATIONARY"), Meters), Amber, 30.0f * Scale, 26.0f * Scale);
		Centered(TEXT("Q  -  lights & siren to initiate the stop"), FLinearColor::White, Height * 0.2f, 1.1f);
		break;

	case EVictoriaPursuit::Active:
	{
		const AVictoriaSuspectPawn* Suspect = GameMode->GetSuspect();
		const TCHAR* Status = Suspect && Suspect->IsDisabled() ? TEXT("SPUN OUT - BOX THEM IN")
			: Meters > 300 ? TEXT("LOSING THEM") : TEXT("FLEEING");
		Text(FString::Printf(TEXT("PURSUIT  %s"), *Timer), Amber, 30.0f * Scale, 26.0f * Scale, 1.2f);
		Text(FString::Printf(TEXT("SUSPECT  %d m   %s"), Meters, Status), FLinearColor::White, 30.0f * Scale, 60.0f * Scale);
		if (GameMode->GetTakedownProgress() > 0.0f)
		{
			Centered(TEXT("HOLD THE PIN"), Amber, Height * 0.2f, 1.3f);
			DrawRect(Amber, Width * 0.5f - 120.0f * Scale, Height * 0.2f + 40.0f * Scale,
				240.0f * Scale * GameMode->GetTakedownProgress(), 10.0f * Scale);
		}
		break;
	}

	case EVictoriaPursuit::Stopped:
	case EVictoriaPursuit::Escaped:
	{
		const bool bStopped = GameMode->GetPursuitState() == EVictoriaPursuit::Stopped;
		DrawRect(FLinearColor(0.0f, 0.0f, 0.0f, 0.6f), 0.0f, Height * 0.28f, Width, 150.0f * Scale);
		Centered(bStopped ? TEXT("SUSPECT IN CUSTODY") : TEXT("SUSPECT ESCAPED"),
			bStopped ? FLinearColor::Green : FLinearColor::Red, Height * 0.28f + 18.0f * Scale, 2.2f);
		Centered(FString::Printf(TEXT("Pursuit time %s"), *Timer), FLinearColor::White, Height * 0.28f + 72.0f * Scale, 1.2f);
		Centered(TEXT("R / Enter / Start  -  run it again"), HintColor, Height * 0.28f + 112.0f * Scale, 1.0f);
		break;
	}
	}
}

namespace
{
	void DrawPixelDetection(AHUD& HUD, const FBox2D& Box, FLinearColor Color, const FString& Label,
		float Pixel, float Width, float Height)
	{
		const float L = FMath::FloorToFloat(Box.Min.X / Pixel) * Pixel;
		const float T = FMath::FloorToFloat(Box.Min.Y / Pixel) * Pixel;
		const float R = FMath::Min(Width, FMath::CeilToFloat(Box.Max.X / Pixel) * Pixel);
		const float B = FMath::Min(Height, FMath::CeilToFloat(Box.Max.Y / Pixel) * Pixel);
		const float Cut = FMath::Min(R - L, B - T) >= 10 * Pixel ? 3 * Pixel : 0.f;
		HUD.DrawRect(Color, L + Cut, T, R - L - 2 * Cut, Pixel);
		HUD.DrawRect(Color, L + Cut, B - Pixel, R - L - 2 * Cut, Pixel);
		HUD.DrawRect(Color, L, T + Cut, Pixel, B - T - 2 * Cut);
		HUD.DrawRect(Color, R - Pixel, T + Cut, Pixel, B - T - 2 * Cut);
		if (Cut > 0)
		{
			for (float X : {L, R - 3 * Pixel})
			{
				for (float Y : {T, B - 3 * Pixel})
				{
					HUD.DrawRect(Color, X + (X == L ? Pixel : 0), Y + (Y == T ? Pixel : 0), 2 * Pixel, 2 * Pixel);
				}
			}
		}

		// Five-bit scanlines keep the full label crisp at integer pixel sizes.
		static constexpr TCHAR Alphabet[] = TEXT("0123456789%CDEFINOPRSABGHJKLMQTUVWXYZ/-");
		static constexpr uint8 Glyphs[][7] = {
			{14,17,19,21,25,17,14}, {4,12,4,4,4,4,14}, {14,17,1,2,4,8,31},
			{30,1,1,14,1,1,30}, {2,6,10,18,31,2,2}, {31,16,16,30,1,1,30},
			{14,16,16,30,17,17,14}, {31,1,2,4,8,8,8}, {14,17,17,14,17,17,14},
			{14,17,17,15,1,1,14}, {24,25,2,4,8,19,3},
			{15,16,16,16,16,16,15}, {30,17,17,17,17,17,30}, {31,16,16,30,16,16,31},
			{31,16,16,30,16,16,16}, {31,4,4,4,4,4,31}, {17,25,25,21,19,19,17},
			{14,17,17,17,17,17,14}, {30,17,17,30,16,16,16}, {30,17,17,30,20,18,17},
			{15,16,16,14,1,1,30},
			{14,17,17,31,17,17,17}, {30,17,17,30,17,17,30}, {14,17,16,23,17,17,14},
			{17,17,17,31,17,17,17}, {7,2,2,2,2,18,12}, {17,18,20,24,20,18,17},
			{16,16,16,16,16,16,31}, {17,27,21,21,17,17,17}, {14,17,17,17,21,18,13},
			{31,4,4,4,4,4,4}, {17,17,17,17,17,17,14}, {17,17,17,17,17,10,4},
			{17,17,17,21,21,27,17}, {17,17,10,4,10,17,17}, {17,17,10,4,4,4,4},
			{31,1,2,4,8,16,31}, {1,1,2,4,8,16,16}, {0,0,0,31,0,0,0}
		};
		static_assert(UE_ARRAY_COUNT(Alphabet) == UE_ARRAY_COUNT(Glyphs) + 1);
		const float Dot = FMath::Max(1.f, FMath::RoundToFloat(Pixel * 0.67f));
		const float LabelWidth = (6 * Label.Len() + 3) * Dot;
		const float Left = FMath::Max(0.f, FMath::Min(L, Width - LabelWidth));
		const float Top = T >= 11 * Dot ? T - 11 * Dot : T + 2 * Pixel;
		HUD.DrawRect(FLinearColor(0.004f, 0.009f, 0.012f, 0.9f * Color.A), Left, Top, LabelWidth, 11 * Dot);
		float X = Left + 2 * Dot;
		for (TCHAR Letter : Label)
		{
			if (const TCHAR* Match = FCString::Strchr(Alphabet, Letter))
			{
				const auto& Glyph = Glyphs[Match - Alphabet];
				for (int32 Row = 0; Row < 7; ++Row)
				{
					for (int32 Col = 0; Col < 5; ++Col)
					{
						const int32 Start = Col;
						while (Col < 5 && (Glyph[Row] & (16 >> Col))) ++Col;
						if (Col > Start) HUD.DrawRect(Color, X + Start * Dot, Top + (Row + 2) * Dot, (Col - Start) * Dot, Dot);
					}
				}
			}
			X += 6 * Dot;
		}
	}

	void DrawFirearmDetection(AHUD& HUD, const FBox2D& Box, const FString& Label, float Scale,
		float Width, float Height, float Alpha = 1.f)
	{
		DrawPixelDetection(HUD, Box, FLinearColor(1.f, 0.75f, 0.15f, Alpha), Label,
			FMath::Max(2.f, FMath::RoundToFloat(2.5f * Scale)), Width, Height);
	}
}

void AVictoriaHUD::DrawWeaponBox(float Scale)
{
	APawn* Pawn = GetOwningPawn();
	USkeletalMeshComponent* Mesh = WeaponMesh.Get();
	if (!Mesh || !Mesh->GetOwner() || Mesh->GetOwner()->GetAttachParentActor() != Pawn ||
		Mesh->GetOwner()->IsHidden() || !Mesh->IsVisible())
	{
		WeaponMesh.Reset();
		LastFireMode = INDEX_NONE;
		// The kit attaches a weapon actor on draw. Only firearms have both
		// ammo and a fire selector; ignore empty hands, knives and throwables.
		TArray<AActor*> Equipment;
		Pawn->GetAttachedActors(Equipment);
		for (AActor* Item : Equipment)
		{
			if (Item->IsHidden() || !FindFProperty<FIntProperty>(Item->GetClass(), TEXT("AmmoCount")) ||
				!FindFProperty<FByteProperty>(Item->GetClass(), TEXT("FireMode"))) continue;
			Mesh = Item->FindComponentByClass<USkeletalMeshComponent>();
			if (!Mesh || !Mesh->IsVisible() || !Mesh->GetSkeletalMeshAsset()) continue;
			WeaponMesh = Mesh;
			break;
		}
		if (!WeaponMesh.IsValid()) return;
	}

	const AActor* Weapon = Mesh->GetOwner();
	const auto* Mode = FindFProperty<FByteProperty>(Weapon->GetClass(), TEXT("FireMode"));
	if (!Mode || !Mode->Enum || !Mesh->GetSkeletalMeshAsset()) return;
	const int32 Value = Mode->GetPropertyValue_InContainer(Weapon);
	const double Now = GetWorld()->GetTimeSeconds();
	const auto* Component = Weapon->FindComponentByClass<UVictoriaWeaponComponent>();
	const bool bDual = Component && Component->Profile && Component->Profile->UpperSightHeight > 0;
	const bool bUpper = bDual && Component->bUpperSight;
	if (Value != LastFireMode || bUpper != bLastUpperSight)
	{
		const auto* Name = FindFProperty<FNameProperty>(Weapon->GetClass(), TEXT("Name"));
		if (!Name) return;
		LastFireMode = Value;
		bLastUpperSight = bUpper;
		WeaponLabel = (Name->GetPropertyValue_InContainer(Weapon).ToString() + TEXT(" / ") +
			Mode->Enum->GetDisplayNameTextByValue(Value).ToString()).ToUpper();
		if (bDual) WeaponLabel += bUpper ? TEXT(" / RED DOT [N]") : TEXT(" / 3X [N]");
		WeaponBoxUntil = Now + 2.25;
	}
	if (Now >= WeaponBoxUntil) return;

	// The kit's guns run along local Y. Clip each lengthwise edge before
	// projection: a rifle stock can sit behind the first-person camera.
	const FBox Local = Mesh->GetSkeletalMeshAsset()->GetBounds().GetBox();
	const FTransform& Transform = Mesh->GetComponentTransform();
	const FVector Eye = PlayerOwner->PlayerCameraManager->GetCameraLocation();
	const FVector Forward = PlayerOwner->PlayerCameraManager->GetCameraRotation().Vector();
	constexpr double MinDepth = 14.0;
	FBox2D Box(ForceInit);
	for (int32 Bit = 0; Bit < 4; ++Bit)
	{
		const double X = Bit & 1 ? Local.Max.X : Local.Min.X;
		const double Z = Bit & 2 ? Local.Max.Z : Local.Min.Z;
		FVector A = Transform.TransformPosition(FVector(X, Local.Min.Y, Z));
		FVector B = Transform.TransformPosition(FVector(X, Local.Max.Y, Z));
		double Near = FVector::DotProduct(A - Eye, Forward);
		double Far = FVector::DotProduct(B - Eye, Forward);
		if (Far < Near)
		{
			Swap(A, B);
			Swap(Near, Far);
		}
		if (Far < MinDepth) continue;
		if (Near < MinDepth) A = FMath::Lerp(A, B, (MinDepth - Near) / (Far - Near));
		for (const FVector& Point : {A, B})
		{
			FVector2D Screen;
			if (PlayerOwner->ProjectWorldLocationToScreen(Point, Screen)) Box += Screen;
		}
	}
	if (!Box.bIsValid) return;
	const double Pad = 6.f * Scale;
	Box.Min.X = FMath::Max(Pad, Box.Min.X - Pad);
	// Leave room for sights mounted above the base mesh.
	Box.Min.Y = FMath::Max(Pad, Box.Min.Y - 3 * Pad);
	Box.Max.X = FMath::Min(Canvas->ClipX - Pad, Box.Max.X + Pad);
	Box.Max.Y = FMath::Min(Canvas->ClipY - Pad, Box.Max.Y + Pad);
	if (Box.GetSize().X < 2 * Pad || Box.GetSize().Y < 2 * Pad) return;
	const float Alpha = FMath::Min(1.0, (WeaponBoxUntil - Now) / 0.35);
	DrawFirearmDetection(*this, Box, WeaponLabel, Scale, Canvas->ClipX, Canvas->ClipY, Alpha);
}

void AVictoriaHUD::DrawDetectionBoxes(float Scale)
{
	const UVictoriaCameraFeedSettings* Feed = VictoriaBodycam::GetReferenceFeed();
	APlayerController* PC = GetOwningPlayerController();
	if (!Feed->bShowDetectionBoxes || !PC || !PC->PlayerCameraManager)
	{
		return;
	}
	UWorld* World = GetWorld();
	const FVector CameraLocation = PC->PlayerCameraManager->GetCameraLocation();

	// Actors write their §9 stencil tag on primitives; rescan twice a second.
	const double Now = World->GetTimeSeconds();
	if (Now >= NextTagScan)
	{
		NextTagScan = Now + 0.5;
		TaggedActors.Reset();
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			// NPCs toggle custom depth as sightlines change. Cache membership,
			// not their visibility or hostility, between scans.
			if (It->IsA<AVictoriaNPC>())
			{
				TaggedActors.Add({*It, 0});
				continue;
			}
			const FName PickupName = UVictoriaInventory::PickupWeaponName(*It);
			if (!PickupName.IsNone())
			{
				TaggedActors.Add({*It, 0, PickupName});
				continue;
			}
			for (UPrimitiveComponent* Primitive : TInlineComponentArray<UPrimitiveComponent*>(*It))
			{
				if (Primitive->bRenderCustomDepth && Primitive->CustomDepthStencilValue != 0 &&
					Primitive->CustomDepthStencilValue != static_cast<int32>(EVictoriaStencilClass::DamagedSurface))
				{
					TaggedActors.Add({*It, Primitive->CustomDepthStencilValue});
					break;
				}
			}
		}
	}

	const UFont* Font = LoadObject<UFont>(nullptr, TEXT("/Engine/EngineFonts/Roboto.Roboto"));
	const float Width = Canvas->ClipX;
	const float Height = Canvas->ClipY;

	for (const FTaggedActor& Tagged : TaggedActors)
	{
		const AActor* Actor = Tagged.Actor.Get();
		if (!Actor || Actor == PC->GetPawn())
		{
			continue;
		}
		const bool bPickup = !Tagged.PickupName.IsNone();
		const AVictoriaNPC* NPC = Cast<AVictoriaNPC>(Actor);
		const USkeletalMeshComponent* Mesh = NPC ? NPC->GetMesh() :
			(bPickup ? Actor->FindComponentByClass<USkeletalMeshComponent>() : nullptr);
		if (bPickup && (ActivePanel || Actor->IsHidden() || !Mesh || !Mesh->IsVisible() || !Mesh->GetSkeletalMeshAsset()))
		{
			continue;
		}
		if (NPC && (!Mesh || !Mesh->bRenderCustomDepth || !Mesh->IsVisible() || NPC->IsHidden() ||
			NPC->Health->IsDead() || NPC->State == EEncounterState::Safe || NPC->State == EEncounterState::Captured))
		{
			continue;
		}
		const int32 Stencil = Mesh ? Mesh->CustomDepthStencilValue : Tagged.Stencil;
		if (!bPickup && Stencil < 2)
		{
			continue;
		}

		// Nothing is tagged through solid cover (§9): the bounds center must be visible.
		// Dropped guns simulate the root bone, which can rotate independently
		// of the component. The imported bounds are in the reference pose.
		const FTransform LocalToWorld = bPickup ?
			Mesh->GetRefPoseTransform(0).Inverse() * Mesh->GetBoneTransform(0) : FTransform::Identity;
		FBox Bounds = bPickup ? Mesh->GetSkeletalMeshAsset()->GetImportedBounds().GetBox() :
			(Mesh ? Mesh->Bounds.GetBox() : Actor->GetComponentsBoundingBox());
		const FVector Target = LocalToWorld.TransformPosition(Bounds.GetCenter());
		FVector2D Center;
		if (Mesh && (!PC->ProjectWorldLocationToScreen(Target, Center) ||
			Center.X < 0 || Center.X > Width || Center.Y < 0 || Center.Y > Height))
		{
			continue;
		}
		FCollisionQueryParams Params(SCENE_QUERY_STAT(FeedDetection), false);
		Params.AddIgnoredActor(PC->GetPawn());
		Params.AddIgnoredActor(Actor);
		if (bPickup)
		{
			// The kit's interaction box is a separate child actor blocking visibility.
			TArray<AActor*> PickupChildren;
			Actor->GetAllChildActors(PickupChildren);
			Params.AddIgnoredActors(PickupChildren);
		}
		FHitResult Hit;
		if (World->LineTraceSingleByChannel(Hit, CameraLocation, Target, ECC_Visibility, Params))
		{
			continue;
		}

		FBox2D ScreenBox(EForceInit::ForceInit);
		if (bPickup)
		{
			for (const UStaticMeshComponent* Part : TInlineComponentArray<UStaticMeshComponent*>(Actor))
			{
				if (Part->IsVisible() && Part->GetStaticMesh() && Part->IsAttachedTo(Mesh))
				{
					Bounds += Part->CalcBounds(Part->GetComponentTransform().GetRelativeTransform(LocalToWorld)).GetBox();
				}
			}
		}
		else if (NPC)
		{
			// An axis-aligned world box balloons at oblique angles. Project the
			// animated pose instead, allowing for flesh and clothing around joints.
			static const FName Joints[] = {
				TEXT("head"), TEXT("pelvis"), TEXT("upperarm_l"), TEXT("upperarm_r"),
				TEXT("lowerarm_l"), TEXT("lowerarm_r"), TEXT("hand_l"), TEXT("hand_r"),
				TEXT("calf_l"), TEXT("calf_r"), TEXT("foot_l"), TEXT("foot_r"), TEXT("ball_l"), TEXT("ball_r")
			};
			const FVector Right = PC->PlayerCameraManager->GetCameraRotation().RotateVector(FVector::RightVector);
			FVector2D Edge;
			if (!PC->ProjectWorldLocationToScreen(Bounds.GetCenter() + Right * 12.0, Edge)) continue;
			const double Padding = FVector2D::Distance(Edge, Center);
			for (const FName Joint : Joints)
			{
				const int32 Bone = Mesh->GetBoneIndex(Joint);
				FVector2D Point;
				if (Bone != INDEX_NONE && PC->ProjectWorldLocationToScreen(Mesh->GetBoneTransform(Bone).GetLocation(), Point))
				{
					ScreenBox += Point;
				}
			}
			if (ScreenBox.bIsValid && ScreenBox.GetArea() > 0)
			{
				ScreenBox.Min -= FVector2D(Padding, Padding * 2.15);
				ScreenBox.Max += FVector2D(Padding, Padding);
			}
			else
			{
				ScreenBox.Init();
			}
		}
		// Non-character actors and rigs without the standard joints use mesh bounds.
		const bool bUseBounds = !ScreenBox.bIsValid;
		for (int32 Bit = 0; bUseBounds && Bit < 8; ++Bit)
		{
			const FVector Corner(
				(Bit & 1) ? Bounds.Max.X : Bounds.Min.X,
				(Bit & 2) ? Bounds.Max.Y : Bounds.Min.Y,
				(Bit & 4) ? Bounds.Max.Z : Bounds.Min.Z);
			FVector2D ScreenPos;
			if (PC->ProjectWorldLocationToScreen(LocalToWorld.TransformPosition(Corner), ScreenPos))
			{
				ScreenBox += ScreenPos;
			}
		}
		if (!ScreenBox.bIsValid)
		{
			continue;
		}
		if (bPickup)
		{
			const FVector2D Pad(4.f * Scale);
			ScreenBox.Min -= Pad;
			ScreenBox.Max += Pad;
		}
		const double FullArea = ScreenBox.GetArea();
		ScreenBox.Min.X = FMath::Clamp(ScreenBox.Min.X, 0.0, static_cast<double>(Width));
		ScreenBox.Min.Y = FMath::Clamp(ScreenBox.Min.Y, 0.0, static_cast<double>(Height));
		ScreenBox.Max.X = FMath::Clamp(ScreenBox.Max.X, 0.0, static_cast<double>(Width));
		ScreenBox.Max.Y = FMath::Clamp(ScreenBox.Max.Y, 0.0, static_cast<double>(Height));
		if (ScreenBox.GetArea() < 16.0 || ScreenBox.GetArea() > 0.9 * Width * Height)
		{
			continue;
		}

		if (bPickup)
		{
			DrawFirearmDetection(*this, ScreenBox, Tagged.PickupName.ToString().ToUpper(), Scale, Width, Height);
			continue;
		}
		const FLinearColor Color = VictoriaBodycam::StencilClassColor(Stencil);
		if (NPC)
		{
			// Simulated detection confidence, independent of the NPC's identity and hostility.
			const float Framing = ScreenBox.GetArea() / FullArea;
			const float Detail = FMath::Clamp(float(ScreenBox.GetSize().Y) / (0.65f * Height), 0.f, 1.f);
			int32 Covered = 0;
			for (const FName Joint : {FName(TEXT("head")), FName(TEXT("pelvis"))})
			{
				const int32 Bone = Mesh->GetBoneIndex(Joint);
				if (Bone != INDEX_NONE && World->LineTraceTestByChannel(CameraLocation,
					Mesh->GetBoneTransform(Bone).GetLocation(), ECC_Visibility, Params))
				{
					++Covered;
				}
			}
			const int32 Confidence = FMath::RoundToInt(35.f + 40.f * Detail + 24.f * Framing - 12.f * Covered);
			DrawPixelDetection(*this, ScreenBox, Color, FString::Printf(TEXT("PERSON  CONFIDENCE %d%%"), Confidence),
				FMath::Max(2.f, FMath::RoundToFloat(2.5f * Scale)), Width, Height);
			continue;
		}
		const float L = ScreenBox.Min.X, T = ScreenBox.Min.Y;
		const float R = ScreenBox.Max.X, B = ScreenBox.Max.Y;
		const float Thickness = FMath::Max(1.5f, 2.0f * Scale);
		DrawRect(Color, L, T, R - L, Thickness);
		DrawRect(Color, L, B - Thickness, R - L, Thickness);
		DrawRect(Color, L, T, Thickness, B - T);
		DrawRect(Color, R - Thickness, T, Thickness, B - T);

		const int32 Meters = FMath::RoundToInt(FVector::Dist(CameraLocation, Bounds.GetCenter()) / 100.0f);
		const FString ClassName = VictoriaBodycam::StencilClassName(Stencil).ToString();
		const float LabelY = T >= 20.f * Scale ? T - 20.f * Scale : T + Thickness;
		FCanvasTextItem Label(FVector2D(L, LabelY),
			FText::FromString(FString::Printf(TEXT("%s %dm"), *ClassName, Meters)),
			FSlateFontInfo(Font, FMath::RoundToInt32(11.0f * Scale), TEXT("Bold")), Color);
		Label.EnableShadow(FLinearColor(0.0f, 0.0f, 0.0f, Color.A), FVector2D(1.5f * Scale, 1.5f * Scale));
		Canvas->DrawItem(Label);
	}
}
