# AAI ACR

Place `/Game/Weapons/AAI/BP_Weapon_Pickup_AAI` in a level. The AAI uses the
sling slot; drop the current primary before interacting with it. It ships
with 30 rounds loaded, 90 in reserve and the AAI 4x. The normal starting
loadout remains the Colt and pistol. `B` toggles burst and single by default.
The selector moves on both sides when switching between burst and single.
`BP_Weapon_AAI.ChangeFireMode` sets the `SelectorSingle` mesh morph only
when the switch succeeds. This keeps the lever in position during fire
and reload clips without modifying the shared rifle skeleton.

## Asset source

The body comes from `source/AAI ACR.fbx` in `low-poly-aai-acr.zip`.
`Tools/RefineAAI.py` fits the geometry to the existing rig. The stock,
grip and forearm use rounded sections following the source silhouettes.
`BuildAAI.fit_profile` fits the baked profile to the full side reference:
the exposed stock spans about 24.4 cm, with 6.5 cm transferred from the
slotted forearm ahead of the grip. The butt and tip are at mesh Y=-38.1
and +63.5 cm. Reapply `set_sights` to both Blueprints if those endpoints
change, since it also positions the muzzle and laser components.
The rear receiver rises from the stock wrist along a cubic curve with a
rounded crown. The slotted muzzle shroud uses 64 radial segments and an
open bore. Hard fittings use smaller bevels and weighted corner normals.
It keeps the source trigger, bolt and charging handle on moving bones.
The 4x mount replaces the rear sight. The selector, reload contacts,
magazine and rounds use Victoria geometry to preserve animation alignment.
The ZIP contained no texture maps. The AAI body uses dedicated finishes
based on the side photo; the optic and magazine retain their own materials.

`set_sights` positions the rear iron and ACOG separately on the equipped
rifle and pickup. The rear iron is relative to the front sight on the
equipped rifle only. The ACOG eyepiece overhangs its base; keep its live
lens clear of the camera near plane. Check `AAIAimView` as well as the
socket positions after running `Tools/CheckACROptics.py`.

`Tools/AAI.geometry.gz` is the baked input; Unreal does not need Blender.
To regenerate it with Python 3.13 and `bpy==5.3.1`, run
`python Tools/RefineAAI.py "path/to/AAI ACR.fbx"` outside Unreal. The
source hash is checked because part selection depends on FBX vertex order.
To update just the skeletal mesh and selector morph, call `write_rifle()`
from `Tools/BuildAAI.py` in the editor, outside PIE.

### Surface finishes

`T_AAI_PolymerFinish` and `T_AAI_MetalFinish` are 1024-square linear
masks: R relief, G handling wear, B fine scratches, A finish variation.
`Tools/AAIFinish.hlsl` projects them in reference-pose space because the
body's UVs repeat per triangle. The shader varies base color and roughness,
and derives tangent-space normal detail from filtered relief. The forearm
insert is a finish change, not a cut in the shell. Pickup materials share
the same finish but keep their own visibility behavior.
The legacy `Olive` slot now holds satin black metal on the upper receiver.
Only the optic housing retains the olive finish.

To change shading only, call `write_finishes()` from `Tools/BuildAAI.py`
in Unreal outside PIE. To regenerate the maps, run `python Tools/BakeAAIFinishes.py`
with NumPy and Pillow first, then use `write_finishes(refresh=True)` to
reimport both PNGs from `Saved/`. Neither operation rebuilds the ACOG or rig.
`Tools/BuildAAIACOG.py` applies a separate olive tint to the tan coating
in `M_AAI_ACOG`, retaining the original texture, markings and live lens.

The assets in `/Game/Weapons/AAI` are ready to use. To regenerate them,
stop PIE, save any manual edits first and execute `Tools/BuildAAI.py` from
the Unreal Python editor. This writes the generated AAI assets, not a map.
The kit, Victoria weapon profile hooks and Colt ACR assets must be present.
For the steel AR-15 magazine source and spare rebuild see `Docs/LR300.md`.
The AAI uses the Fab casing with a matte polymer body and metal head.
A modeled gray flechette tip and sabot replace the standard projectile.
The generator uses the Colt as the skeleton, socket and Blueprint template,
not as the geometry source. It shares the stabilized ACR handling preset
and uses the rifle clips through `DA_AAI`. Rebuilding replaces generated
geometry and configured values; it does not merge hand edits to them.

## Reference and approximations

The supplied side photographs guide the silhouette. The
[AAI ACR specifications](https://en.wikipedia.org/wiki/AAI_ACR) give a
101.6 cm overall length, 54 cm barrel, 3.53 kg empty weight and 1,800 RPM
within a three-shot burst. The pickup uses empty mass regardless of rounds.
The 33.33 ms burst interval is a game timer, not a guarantee of a separate
rendered frame for each shot. OldRepublic's **Gun Parts_ACOG 4X32** uses
the AAI's live 4x lens relative to the 100-degree camera, with a custom
illustrative reticle. Download the GLB to the Fab library (`529f43e5`)
and run `Tools/BuildAAIACOG.py` to rebuild only the optic. The equipped
rifle and pickup share `SM_AAI_4x`. Run `Tools/CheckACROptics.py` in a
dedicated Apartment editor with `-ACROpticsPIE` to capture both rifles.

The proprietary 5.56 mm flechette and 1,402 m/s reference velocity are
profile metadata. Shots use kit hitscan, rifle damage and shared rifle
penetration; there is no projectile flight or sabot separation.
The paddle and presumed bolt catch are rigged to the existing rifle bones.
The catch interaction is an artistic interpretation of the photo, not a
confirmed historical operating sequence.

## Reloads

`DA_AAI` overrides both the arm and weapon clips for tactical and empty
reloads. `Tools/BuildAAIReloads.py` regenerates these four clips from the
original American Rifle sequences, retaining their sound events, magazine
timing and additive reference poses. Run it after `Tools/BuildAAI.py` when
creating assets from scratch, with PIE stopped. It rewrites generated
tracks, so keep hand-authored edits in separate sequences.

The empty reload uses a new approach from the handguard to the paddle
before the belt reach. Both the visible arm and `ik_hand_l` are keyed to
the same wrist pose. The bake checks thumb-pad contact on the animated
controls before assigning the clips. For a different rig or mesh, check
the target points in gun space and inspect the resulting motion in PIE.

## Regression check

1. Equip the scoped pickup with an empty sling. Verify the AAI name and burst indicator.
2. Hold fire for a single burst (30 to 27). Check the lever stays at `3`
   during a burst. Switch to single and hold (27 to 26); check the lever
   moves to `S` and stays there after firing.
3. Switch back to burst. Fire eight bursts (26 to 2) then one partial burst (2 to 0).
4. Reload (30/60), fire once in burst, drop, and recover the rifle (27/60).
5. Verify the same 4x mesh on the pickup and equipped rifle. Tactical reload should give 30/57.
