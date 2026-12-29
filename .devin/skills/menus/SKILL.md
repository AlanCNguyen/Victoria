---
name: menus
description: Use when changing the main menu, pause menu, settings screen, Escape handling or UI widgets.
---

# Menus

## Widgets
- `Content/UI/WBP_MainMenu` — title + Play Demo (OpenLevel "PinecrestMotel") + Exit (QuitGame); built via UMGEditor.WidgetBlueprintEditorSubsystem, button OnClicked handlers are `self.<Widget>.OnClicked` entries in the DSL.
- `Content/UI/BP_MainMenuGameMode` — GameModeBase that creates the widget on BeginPlay and sets UI-only input + mouse cursor.
- Spec: Linear project "Game Menu System" (P-SLI-8), initiative "Victoria - First Pass on Core Gameplay". Draft 1 = main menu only; settings/pause/controller nav are later drafts.

## Flow, pause and Escape
- `GameDefaultMap=/Game/Maps/MainMenu` → `BP_MainMenuGameMode` (both in `Content/UI/`) → creates `WBP_MainMenu` (UIOnly input + cursor): PlayDemoButton → `OpenLevel PinecrestMotel`, ExitButton → QuitGame. ElmStreet has no GameMode override → `GlobalDefaultGameMode=BP_WalkthroughGameMode` → `BP_VictoriaPlayer`.
- Pause: kit `IA_Menu` (Escape) → SetGamePaused + creates `WBP_PauseMenu` (repointed pin): BT_Resume → unpause + `BP_FPCharacter.CreateHUD` + GameOnly input, BT_Options → kit `UI_Settings` (graphics/audio/mouse/key-remap; Back repointed to `WBP_PauseMenu`) + refocuses input onto it, BT_Exit → QuitGame.
- Escape handling: `WBP_PauseMenu`, `UI_Settings`, and `WBP_MainMenu` all have `bIsFocusable` + `OnKeyDown` overrides. Pause menu Escape → resume path (kit's IA_Menu RemoveAllWidgets kills the HUD, so resume must call CreateHUD); settings Escape → back to pause menu; main menu Escape → Handled (swallow). Without a focusable handler, an unhandled Escape falls through to the viewport and stops PIE.
