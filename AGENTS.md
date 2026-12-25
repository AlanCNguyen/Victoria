# Project Victoria

UE 5.9 tactical FPS project. The UE project lives at the repo root (`Victoria.uproject`), with `Docs/` alongside `Content/`, `Source/`, `Config/`, `Plugins/`.

## Build
`D:/Games/UE_5.9/Engine/Build/BatchFiles/Build.bat VictoriaEditor Win64 Development <path>/Victoria.uproject -waitmutex`
(Build fails while the editor is open with Live Coding active — close the editor first.)

## Maps
`/Game/Maps/ElmStreet` — World Partition map recreating ~1350 Elm St, Manchester NH (main facade row, opposing row rotated 180°, back facade, street, Megascans hornbeam trees).
`/Game/Maps/MainMenu` — launch map (GameDefaultMap); empty level whose WorldSettings GameMode override is `BP_MainMenuGameMode`.

## Menu system
- `Content/UI/WBP_MainMenu` — title + Play Demo (OpenLevel "ElmStreet") + Exit (QuitGame); built via UMGEditor.WidgetBlueprintEditorSubsystem, button OnClicked handlers are `self.<Widget>.OnClicked` entries in the DSL.
- `Content/UI/BP_MainMenuGameMode` — GameModeBase that creates the widget on BeginPlay and sets UI-only input + mouse cursor.
- Spec: Linear project "Game Menu System" (P-SLI-8), initiative "Victoria - First Pass on Core Gameplay". Draft 1 = main menu only; settings/pause/controller nav are later drafts.

## World Partition gotchas
- Actors save as external packages under `Content/__ExternalActors__/Maps/ElmStreet/`. They don't auto-load — pin them each session via `WorldPartitionBlueprintLibrary.get_actor_descs()` + `pin_actors(guids)`.
- To persist script edits: `actor.modify()` (marks package dirty — `set_static_mesh` etc. alone does NOT), then `unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)`. `SaveCurrentLevel` does NOT flush actor packages.
- Rotator args: `unreal.Rotator(roll, pitch, yaw)` — NOT pitch/yaw/roll.
- 180° flips: use quaternion (0,0,1,0), not yaw+180 (breaks pieces with pitch/roll).

## Vendor content (gitignored — reinstall via Fab on clone)
- `Content/Downtown_West/` — PurePolygons Downtown West Modular Pack
- `Content/EuropeanHornbeam/` — Quixel Megascans European Hornbeam, pruned to the 4 used variants (Field_01–04_PP + dep closure) to shrink source art 9.4→4.1GB. Reinstall from Fab restores Forest/Sapling/Seedling variants.
- `Content/MSPresets/` — Megascans plugin presets
- `Content/BodycamFPSKIT/` — GAME DEV PRO BODYCAM FPS KIT (Fab cc66e2c7). Ships as a *complete project*: create it via the Epic launcher (Fab Library → kit → Create Project), then Migrate its content into this project's `Content/` (right-click kit root folder in ITS editor → Asset Actions → Migrate → pick `Victoria/Content`). Requires engine plugins AnimationWarping + AnimationLocomotionLibrary (both enabled in Victoria.uproject) and UE Manny skeleton. Kit is Blueprint-only.
  - Vendor assets were tuned post-install (redo after reinstall): `BP_FPCharacter` EventGraph run literal 600→400, sprint literal 900→600, IA_Shoot run/sprint `Delay` 0.15→0.4 (doc §9 sprint→fire 0.3–0.5s), IA_Menu `CreateWidget` Class pin UI_Menu→`/Game/UI/WBP_PauseMenu.WBP_PauseMenu_C`; `UI_Settings` BT_Back `CreateWidget` Class pin UI_Menu→`WBP_PauseMenu_C` (Back returns to our pause menu); `AC_Interaction.TraceLenght` 250→200; `AC_ProceduralAnimation.LeanDegree` -22.5→-18.

## Menus
- `GameDefaultMap=/Game/Maps/MainMenu` → `BP_MainMenuGameMode` (both in `Content/UI/`) → creates `WBP_MainMenu` (UIOnly input + cursor): PlayDemoButton → `OpenLevel ElmStreet`, ExitButton → QuitGame. ElmStreet has no GameMode override → `GlobalDefaultGameMode=BP_WalkthroughGameMode` → `BP_VictoriaPlayer`.
- Pause: kit `IA_Menu` (Escape) → SetGamePaused + creates `WBP_PauseMenu` (repointed pin): BT_Resume → unpause + `BP_FPCharacter.CreateHUD` + GameOnly input, BT_Options → kit `UI_Settings` (graphics/audio/mouse/key-remap; Back repointed to `WBP_PauseMenu`) + refocuses input onto it, BT_Exit → QuitGame.
- Escape handling: `WBP_PauseMenu`, `UI_Settings`, and `WBP_MainMenu` all have `bIsFocusable` + `OnKeyDown` overrides. Pause menu Escape → resume path (kit's IA_Menu RemoveAllWidgets kills the HUD, so resume must call CreateHUD); settings Escape → back to pause menu; main menu Escape → Handled (swallow). Without a focusable handler, an unhandled Escape falls through to the viewport and stops PIE.

## Player movement
- Player pawn: `Content/Player/BP_VictoriaPlayer` (BP child of kit `BP_FPCharacter`). `BP_WalkthroughGameMode.DefaultPawnClass` → `BP_VictoriaPlayer_C`. `AVictoriaCharacter` is the C++ fallback (input dormant while BP pawn used).
- `BP_VictoriaPlayer` EventGraph: `Key|E` → `UVictoriaFunctionLibrary::FindNearestEnterableVehicle` → `EnterVehicle` (vehicle rigs/possesses any `ACharacter` driver itself; `E` also exits while driving). `Key|R` → `VictoriaGameMode.IsPursuitOver` → `Retry`.
- Doc-tuned values on `BP_VictoriaPlayer` CDO: WalkSpeed 155, capsule r36/h90, CharMoveComp CrouchedHalfHeight 68, MaxWalkSpeedCrouched 120, WalkableFloorAngle 44, MaxAcceleration 800, BrakingDecelerationWalking 1200, AirControl 0.075, JumpZVelocity 380 (~39cm apex with GravityScale 1.9).
- Tuning asset: `DA_PlayerMovement` (class `UVictoriaMovementSettings`, `Source/Victoria/VictoriaMovementSettings.h`) — all movement tunables from Docs/PlayerMovementStandards.md live here; nothing hard-coded. Spec sheet: Linear project "Player Movement" (P-SLI-7), initiative "Victoria - First Pass on Core Gameplay".
- Kit gaps vs doc (custom work): stamina, prone stance (kit has prone ANIMS only), mantle 110–200cm band (kit vault caps at 170cm), fall damage, doors, noise/stealth, slow-walk + slow-crouch modifiers, strafe/backward speed multipliers, sprint ±45° forward lock.

## Standards
See `Docs/MapStandards.md`, `Docs/PlayerMovementStandards.md`, `Docs/NPCBehaviorStandards.md`.

## Texture budget (MapStandards §8)
- Max 2K source textures; 1K usually sufficient. Don't download 4K/8K tiers from Fab — pick lower-res install options when offered.
- Global cap lives in Config/DefaultEngine.ini `[TextureLODSettings]` MaxLODSize=2048 — no per-asset edits needed.
- WARNING: do NOT bulk-edit `max_texture_size` on many textures via script — each set triggers a rebuild and OOM-crashed the editor once. Use the ini cap, or clamp a handful at a time with saves between.
- Packs are pruned to used variants + dependency closure after install (MapStandards §8). Prefer low-tier mesh variants when a source offers them.

## Editor sessions
- Two editor instances on this project are OK; only the first binds the unreal-mcp port (8000). Keep edits to disjoint assets between instances.
