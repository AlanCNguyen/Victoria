# HK G11 first-person animation plan

Status: Shelved while character models take priority.

## Scope

Target the G11 K2 for planning purposes. Reuse the existing [modular weapon
framework](WeaponProfiles.md) and the Colt ACR as an integration example.
No new animation framework is planned.

Before starting, source a rigged model and verify that the magazine and
charging mechanism can move independently. Check skeleton compatibility
with the kit's first-person arms and weapon animation pipeline.

## Animation estimate

| Task | Effort |
| --- | ---: |
| Right-hand mount alignment | 15-30 min |
| Left-hand grip positioning | 30-60 min |
| Idle, sprint and ADS poses | 30-60 min |
| Tactical reload | 3-5 hr |
| Empty reload variation | 1-3 hr |
| Weapon mechanical animations | 1-2 hr |
| Equip and holster | 1-2 hr |
| Animation curves and notifies | 30-60 min |
| In-game polish | 1-2 hr |

Allow roughly **9-18 hours** for first-person animation with a compatible
rigged model. This excludes asset sourcing, rigging, firing logic, sound
production, third-person animation and optional inspection or selector clips.

## Implementation

1. Configure a G11 weapon profile. Fit `WeaponInHand`, support-hand targets
   and handling poses. Reuse procedural locomotion, sway, ADS and recoil.
2. Block out the tactical reload through the gameplay camera. Release the
   support hand, reposition the rifle, remove and replace the top-mounted
   magazine, then return to the grip. Check finger contact and clearance
   around the integrated optic before polishing.
3. Derive the empty reload from the tactical clip, adding the charging
   interaction. Author matching weapon sequences for both reloads.
4. Use `AN_WeaponAnim` to synchronize the arm and weapon clips. Set
   `VictoriaReleaseLeftHand` to 1 during free hand movement and blend back
   to 0 on contact. Check magazine and sound notifies; omit spent brass.
5. Test procedural swapping first. If needed, fit custom equip and holster
   overlays to the kit's 0.3-second swap window.
6. Verify both reloads, grip recovery, optic alignment, sprint transitions,
   wall clearance and weapon swaps in PIE.

## Separate gameplay work

When revisiting the full weapon, confirm the K2 variant and 45-round
capacity, configure the weapon and pickup, and assess kit support for
three-round hyperburst with delayed recoil. Treat burst timing as gameplay
logic, not an animation notify.
