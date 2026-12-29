# Vendor content and post-install tuning

Moved from AGENTS.md. Clean-clone steps are in [Restore.md](Restore.md).

## Vendor content (gitignored — reinstall via Fab on clone)
Clone restore steps: `Docs/Restore.md`. Edited vendor files are tracked with `git add -f`; after editing another one, add it the same way.
- `Content/Downtown_West/` — PurePolygons Downtown West Modular Pack
- `Content/EuropeanHornbeam/` — Quixel Megascans European Hornbeam, pruned to the 4 used variants (Field_01–04_PP + dep closure) to shrink source art 9.4→4.1GB. Reinstall from Fab restores Forest/Sapling/Seedling variants.
- `Content/MSPresets/` — Megascans plugin presets
- `Content/BodycamFPSKIT/` — GAME DEV PRO BODYCAM FPS KIT (Fab cc66e2c7). Ships as a *complete project*: create it via the Epic launcher (Fab Library → kit → Create Project), then Migrate its content into this project's `Content/` (right-click kit root folder in ITS editor → Asset Actions → Migrate → pick `Victoria/Content`). Requires engine plugins AnimationWarping + AnimationLocomotionLibrary (both enabled in Victoria.uproject) and UE Manny skeleton. Kit is Blueprint-only.
  - Vendor assets were tuned post-install (redo after reinstall): `BP_FPCharacter` EventGraph run literal 600→400, sprint literal 900→600, IA_Shoot run/sprint `Delay` 0.15→0.4 (doc §9 sprint→fire 0.3–0.5s), IA_Menu `CreateWidget` Class pin UI_Menu→`/Game/UI/WBP_PauseMenu.WBP_PauseMenu_C`; `UI_Settings` BT_Back `CreateWidget` Class pin UI_Menu→`WBP_PauseMenu_C` (Back returns to our pause menu); `AC_Interaction.TraceLenght` 250→200; `AC_ProceduralAnimation.LeanDegree` -22.5→-18.
  - After kit reinstall, collapse `UI_Hud` > `VerticalBox_1` (`AmmoCount`, `MaxAmmo`) and `VerticalBox_313` (`WeaponName`, `IsAuto`), compile and save. Keep `RELOAD` unchanged. `AVictoriaHUD` shows the equipped gun and fire mode temporarily instead.
  - In `UI_Controls`, collapse only `TextBlock` (Caps Lock hint) and `TextBlock_1` (F12 hint). Keep the controls panel and input bindings intact.
  - Apartment mesh rebuilds: preserve Nanite on `SM_Apt_` LoftDeck, BuiltIns, WallDetails, PrepMess, Wrappers, FlatLights, Errands, FlatEast/West/North/South, FlatBedroom, FlatDivider, FlatBath, FlatWetWall, ModernGalley, DoubleBed, Media, Aubusson, ThirdFloorLanding, WritingDesk, OrbitMonitor, LastNight and CollectorCabinet. For VSM queue warnings, check `r.Shadow.Virtual.NonNanite.NumPageAreaDiagSlots 10` and `r.Shadow.Virtual.NonNanite.LargeInstancePageAreaThreshold 10` while turning in the living room; restore 0 and -1 after the test.
- `Content/Phoenyx*/` — Black Phoenyx "Phoenyx Anim Pack 2" (Fab fc22be59). 15 Epic-skeleton anims: surrender, prone surrender, drop-weapon, prisoner walk, sit/stand. In-place, no root motion.
- `Content/Prisoner*/` — RIB Studio "Prisoner MocapAnimPack" (Fab 41ce0073). 128 UE4-skeleton mocap anims (5 styles × idles/transitions, Surrender_Set, locomotion for styles 01–02). Retarget UE4→UE5 Manny first, then →MetaHuman skeleton.
- `Content/MetaHumans/` — generated MetaHuman character assets (assembled in-editor via MetaHuman Creator; not committed).


## Inventory after a kit reinstall
- After kit reinstall: set `BP_Weapon_Pistol.WeaponCapacity` and `BP_Weapon_Pickup_Pistol.Item Data Ammo Count` to 17. In `BP_Item_Pickup`, use `VictoriaInventory.PickupHint` for the focus widget hint and switch on `VictoriaInventory.PreparePickup` in `Interface_Interact`, both taking `As First Person Character` and `WeaponStats`. Route Sling/Holster to Primary/SecondaryEquip, RifleAmmo/PistolAmmo to Primary/SecondaryAddAmmo, Melee/Throwable to their Equip events, ThrowableAmmo to ThrowableAddAmmo, Blocked to nothing. Do not call the old ItemChange path.
