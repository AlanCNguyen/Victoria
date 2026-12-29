# Weapon profiles

Acceptance requirements: [Weapon Standards](WeaponStandards.md). Agent workflow:
`.devin/skills/weapon-work/SKILL.md`. This guide describes the implementation;
weapon-specific offsets and rebuild details are not universal requirements.

`BP_Weapon_ColtACR` is the reference implementation. Its Victoria Weapon
component points at `/Game/Weapons/ColtACR/DA_ColtACR`, which inherits
`/Game/Weapons/Profiles/DA_AR15`. The weapon and pickup Blueprints still
own the mesh, name, capacity and mutual class references. The kit owns
inventory, ammunition, attachment selection and gameplay timing.

## Inventory inspection

`Config/DefaultGame.ini` holds optional `Caliber`, `CyclicRateMode` and `Description` entries
under `[WeaponInspection /Game/Weapons/ColtACR/DA_ColtACR]`. Use the weapon's
own profile package path, not its parent. The Tab inspection screen reads
the cyclic rate directly from `WeaponFireRate`; `CyclicRateMode` identifies
the mode that rate applies to (e.g. Hyperburst) without changing gameplay.

## Add a weapon

1. Make a child of a compatible kit weapon. Create a matching pickup and
   set both class references and meshes. Use the correct skeleton.
2. Create a Data Asset of type `VictoriaWeaponProfile`. Set Parent to a
   compatible family. A family can inherit a common profile. Set Slot to
   Sling or Holster on the family; Inherit falls back to kit class ancestry.
3. Add a Victoria Weapon component to the weapon, not the pickup. Assign
   the profile. If the parent already has this component, override its Profile
   rather than adding a second one.
4. Override only the actions that differ. Null means inherit. With no
   definition in the chain, the kit's Blueprint value is left intact.
   Do not assign incompatible skeletons. Test the weapon in PIE, not just
   in the skeletal mesh preview.

## Animation and handling

Tap Z (kit `IA_Inspect`) with a rifle at the ready for a three-second
in-hand inspection. This is separate from the Tab inventory preview.
`DA_AR15` supplies `Anim_Rifle_Inspect` to the LR-300. The Colt ACR
overrides it with the Fab M16A2 inspection (see `RifleArt.md`).
The standalone `DA_AAI` uses the same clip. Run `Tools/BuildRifleInspect.py`
in Unreal Python outside PIE to rebake the clip and restore those assignments.
The clip is additive against its first frame and contains no reload notifies.

`Handling` takes a kit `DT_ProceduralAnimValues` data asset. Duplicate one
to tune base, sprint, normal and foregrip poses, sway and recoil. Support
offset/rotation add to the normal, vertical and angled left-hand targets on
a private per-weapon copy. `WeaponInHand` adjusts the kit's right-hand
mount, not the character's skeleton. Keep its scale at one. These offsets
use kit pose space, not world coordinates.

Arm reload clips must contain the kit's `AN_WeaponAnim` notify state.
It chooses Weapon Reload or Weapon Reload Empty at the authored notify
time, falling back to the notify's original sequence. Retain kit sound,
magazine and casing notifies when authoring replacement clips. Reload
duration still comes from the arm sequence. Draw and holster clips are
optional upper-body overlays fitted to the kit's 0.3 second swap window.
The procedural swap still runs. Add a float curve `VictoriaReleaseLeftHand`
to an arm clip to reduce the kit IK weight (0 = unchanged, 1 = release).
The curve cannot force IK on while the kit has it disabled.

## Attachments

The active `DT_Item.ItemData.Attachments` selects the layers at equip.
Choose Sight, Laser, Muzzle and Grip on the pickup, then re-equip after
changes. This is not a separate attachment inventory or workbench.
The kit still decides which options it can spawn. A profile supplies
overrides, not an allowlist. Mesh and Mount Offset use the existing kit
components; optics still need compatible aim sockets and materials.

Resolution order is root to weapon defaults, then sight, side accessory,
muzzle and grip. Each slot resolves root to weapon. The last non-null
asset wins; transform adjustments compose. Example: set a scope's mount
offset for eye alignment, a suppressor's Suppressed Sound, and a vertical
grip's Support Offset. Removing the grip and equipping again drops just
that adjustment. Akimbo is a kit grip mode, not an additional mesh mount.
The separate shotgun shell loop, melee and throwable logic are not replaced.

## Installation

After a kit reinstall, restore the inventory edits documented in VendorContent.md,
close Unreal and run `Tools\InstallWeaponProfiles.bat`. Set `UE_ROOT` if
the engine is not in `D:\Games\UE_5.9`. This builds VictoriaEditor and runs
`Tools/InstallWeaponProfiles.py`. It restores hooks in `BP_FPCharacter`
(swap and dropped grip), `AN_WeaponAnim` (reload) and
`ABP_FP_ArmsProcedural` (release curve) and `BP_Item_Base` (bullet penetration).
The installer leaves existing
profile settings alone. These vendor Blueprints are gitignored.

## Bullet penetration and doors

`Tools/InstallBallistics.py` restores just the two `Fire_HitScan` hooks in
a UE Python commandlet after building VictoriaEditor. The kit still handles
the first hit, spread, range, tracers and melee. `UVictoriaBallistics` uses
the original Camera-channel segment and simple collision. It measures each
exit with a reverse trace, charging more for thicker or oblique paths. Up to
three barriers can be crossed. Shotgun damage is divided across eight traces.
Penetrated hits use the target's health table before scaling the point damage.

See [Environment Gameplay Standards](EnvironmentGameplayStandards.md) for
Physical Materials, core overrides, legacy tags and the two shared tuning
assets. Use `Bulletproof` to prevent both penetration and door damage.

Damage is local to each door instance. A latch hit releases the door for
push-through. Destroying any two distinct hinges drops the leaf as temporary
nonblocking debris and removes interaction. Penetrating panel hits bore
visible holes along the shot path without weakening the hinges. The jamb
stays in place. Walls get impact marks, not traversable holes.

Run `Tools/CheckBallistics.py` via `-ExecCmds="py <absolute script path>"`
with `/Game/Maps/Apartment -BallisticsPIE` in a dedicated editor. The check
uses the starting Colt ACR and ends its own editor session.

To verify in a dedicated editor, launch `UnrealEditor.exe` with the absolute
project path followed by `/Game/Maps/Apartment -VictoriaProfileTest
-ExecCmds="py <absolute-project-directory>/Tools/CheckWeaponProfiles.py"
-unattended -NoLiveCoding`. The test places an unsaved pickup, equips and
drops it in PIE, then exits. Look for all three `PROFILE PASS` messages.

## Optic lenses and camera clearance

Every lens is darkened glass until aimed, with no picture at the hip.
Magnification and reticle fade in with the kit's ADS FOV, and an off-axis eye
gets scope shadow. The G36K top dot clears when aiming.
`Tools/BuildOpticLenses.py` owns the shared shader for `M_ACR_Lens`,
`M_AAI_Lens`, `M_G36_3x` and the G36K top dot
(`M_G36_Glass`). Run it outside PIE after adding or rebuilding a lens, and add
new lenses to its `LENSES` list. The lens builders call it for their UV code.

The near plane is 3 cm (`DefaultEngine.ini`). It is read at editor startup; an
editor that still uses the 10 cm engine default slices guns open while firing
(`r.SetNearClipPlane 3` fixes the session). Check new optics and animations in PIE while firing
from the hip and inspecting. `DA_ACR_Handling` recoil travel is limited to
1 cm in ADS and 4 cm at the hip by `Tools/InstallWeaponProfiles.py`. The Colt
inspect is carried `INSPECT_PUSH` cm forward by `Tools/BuildM16Colt.py`.
