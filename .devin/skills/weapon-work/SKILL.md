---
name: weapon-work
description: Use when creating or changing weapon meshes, rigs, animations, optics, attachments, weapon profiles, recoil or handling, or rebuilding and testing weapons.
---

# Weapon work

## Before editing

1. Read `Docs/WeaponStandards.md` for acceptance requirements and
   `Docs/WeaponProfiles.md` for profile resolution, timing and kit integration.
2. Invoke every other applicable skill: `asset-work` for asset changes,
   `inventory` for weapon profiles, pickups, ammunition or equip flow,
   `health-damage` for damage changes, and `doors` / `map-work` when changing
   door or environment impact behavior. Invoke them explicitly; this list does
   not activate them. Read the standards they require.
3. Read `Docs/RifleArt.md` for geometry/animation work and the relevant guide:
   `Docs/LR300.md`, `Docs/AAI-ACR.md`, `Docs/G36K.md` or `Docs/G11AnimationPlan.md`.
   A plan describes intended work, not evidence that the implementation exists.
4. Identify the active weapon Blueprint, pickup, equipped mesh, skeleton,
   profile and parents, handling asset, arm/weapon clips, sockets, attachments
   and materials. Do not assume the asset with the simplest name is active.
5. List affected weapons and attachment combinations. Trace shared profiles,
   clips, handling assets and lens materials before claiming a change is local.
   Establish the relevant failing state before fixing a reported bug.

Changes to shot continuation also affect wall damage, electronics and hit marks
(`VictoriaHitMarks`); run the checks in `map-work` for them.

## Choose the narrowest rebuild

Use existing scripts and guides rather than manual changes that the next
rebuild will erase. Read a script's entry point and options before running it:
rebuilders may overwrite assets and test scripts may end their editor session.
Do not run a full rebuild just to change a material parameter.

| Work | Entry point / reference |
| --- | --- |
| Profile and kit hook installation | `Tools/InstallWeaponProfiles.bat`, Installation in `Docs/WeaponProfiles.md` |
| Shared rifle inspection | `Tools/BuildRifleInspect.py` |
| Colt mesh, paired clips and arm inspection | `Tools/BuildM16Colt.py`, Colt ACR in `Docs/RifleArt.md` |
| Colt Scope 026 mesh and mount | `Tools/BuildColtScope026.py` |
| Shared dynamic lens shaders | `Tools/BuildOpticLenses.py`; register new supported lenses in its `LENSES` list |
| Rifle studio renders | `Tools/PreviewRifles.py`, launch and rebuild options in `Docs/RifleArt.md` |
| Magazine visuals | `Tools/BuildMagazineVisuals.py`, `Docs/LR300.md` |

Preserve compatible skeletons, socket transforms, kit gameplay timing and
reload/sound/magazine/casing notifies. Keep inspection free of reload events.
When geometry or animated mounts change, update the coupled clips and optic
mounts together as the weapon guide requires. Record exact fit values in the
weapon guide or script, not in the universal standard.

For kit/vendor edits, follow `Docs/VendorContent.md` and `Docs/Restore.md`.
Close the editor before a full compile. Keep generated content saved and make
restoration/rebuild instructions match the final assets.

## Verify the final saved changes

1. Invoke `asset-work` for the asset validation commands and review process.
   Validate the changed packages and relevant dependencies with the matching
   profiles. Do not treat a folder scan as a first-person gameplay test.
2. Test in a dedicated Apartment editor where required by the scripts. Confirm
   the intended weapon is actually equipped before collecting evidence.
3. Cover idle, hip fire, ADS, sustained fire, reload (including empty reload
   when supported), inspection, draw/holster and transitions. Repeat on the
   affected weapon/attachment matrix, including pickup/equip/drop where changed.
4. For optics and camera clearance, use the active first-person camera and
   actual near-plane/FOV settings. The current project near plane is 3 cm;
   verify it instead of assuming the running editor has applied it. Check the
   complete motion and capture the closest poses. Verify dark and bright scenes,
   aimed/non-aimed states and each supported sight. An in-session console fix
   does not prove that the setting persists at startup.
5. Existing checks include `Tools/CheckWeaponProfiles.py` (launch instructions
   and three `PROFILE PASS` messages in `Docs/WeaponProfiles.md`),
   `Tools/CheckM16Colt.py` (`-ColtPIE`, see `Docs/RifleArt.md`),
   `Tools/CheckACROptics.py` (`-ACROpticsPIE`, dedicated Apartment editor), and
   `Tools/CheckG36K.py` (see `Docs/G36K.md`). Read their assertions before using
   them as evidence: no one script proves the entire acceptance matrix.
6. For shared changes, retest every affected weapon or report the remaining
   weapons as not run. Do not infer a pass from use of the same shader or rig.
7. If startup, runtime code or cooking is affected, compile the game target and
   perform the appropriate fresh-process/packaged smoke test. Verify assets
   loaded by path are cooked and inspect runtime logs, not just build success.
8. Rerun affected checks after subsequent edits. Keep captures/logs with the
   acceptance review, not only in `Saved/`.

## Completion report

Name the skills and standards used. Report the affected weapons, configurations,
actions, test map and camera settings. Summarize validation, PIE, restart,
rebuild and packaged checks as **passed**, **failed**, **not run** (reason) or
**N/A** (justification). Record minimum camera clearance when measured.
Document unresolved findings and approved exceptions. Never describe a weapon
or a shared fix as fully validated while required coverage remains incomplete.
