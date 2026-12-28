# Mara - civilian source asset

Victoria, 2026-12-27. Pending gameplay review. One foreground civilian for
Windows, 1.5-2 m command range; no map placement. There were no project
MetaHuman characters. Reuse Epic's Ada preset for the body and appearance
with a distinct facial sculpt. Source: UE 5.9 MetaHuman Creator Core Data
([Epic](https://www.metahuman.com/en-US/license)), Unreal Engine EULA.
Keep source content local under the ignored MetaHumans folder.

To regenerate on a clean clone, run in the Unreal Python editor (cm):

```python
import math
import unreal

path = "/Game/MetaHumans/MH_Civilian_Mara"
assets = unreal.EditorAssetLibrary
if assets.does_asset_exist(path):
    raise RuntimeError("Mara already exists")
editor = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
character = assets.duplicate_asset("/MetaHumanCharacter/Optional/Presets/Ada", path)
if not character or not editor.try_add_object_to_edit(character):
    raise RuntimeError("Cannot edit Mara")
try:
    points = editor.get_face_landmarks(character)
    offsets = []
    for p in points:
        jaw = 0.05 * math.exp(-((p.z - 154) / 3.8)**2)
        upper = 0.025 * math.exp(-((p.z - 163) / 3)**2)
        nose = 0.24 * math.exp(-((p.z - 158) / 2)**2 - (p.x / 1.5)**2)
        chin = -0.28 * math.exp(-((p.z - 151) / 3)**2)
        offsets.append(unreal.Vector(p.x * (jaw - upper), nose if p.y > 9 else 0, chin))
    editor.translate_face_landmarks(character, list(range(len(points))), offsets)
    editor.commit_face_state(character)
finally:
    editor.remove_object_to_edit(character)
if not assets.save_loaded_asset(character, False):
    raise RuntimeError("Cannot save Mara")
```

After the face-only script, apply these Creator settings to reproduce the
styled version (UE 5.9 Core Data):

- Activate Height 169 and Waist 73 cm. In Python convert the constraint
  array to a list before editing, then set and commit the body state.
- Skin roughness 1.02, freckles Type2, density 0.28, strength 0.32.
  Both irises: primary color U 0.64, V 0.17.
- Hair `WI_Hair_S_LowPonytail`, eyebrows `WI_Eyebrows_M_Natural`.
- `WI_DefaultGarment` linear RGB: `PrimaryColorShirt` (0.07, 0.18, 0.16),
  `PrimaryColorShort` (0.035, 0.042, 0.056). Set parameters on the preview
  collection's default instance, call `on_edit_preview_collection`, then save.

Verified styling after reload. Transient Apartment preview at (507, 602, 1),
yaw 180: call `assemble_for_preview` again after spawn to display the grooms.
No map placement saved.

`Tools\ValidateAssets.bat /Game/MetaHumans/MH_Civilian_Mara character -`
passed after styling (one package, zero errors or review findings). Initial face-only test:
1,397 coefficients, maximum absolute change from Ada 0.588977.

## Optimized assembly - pending review

Epic Auto-Rig (Joints Only) succeeded. Download all eight texture sources
at 2K and save the source. Assemble UE Optimized Medium under `/Game/MetaHumans`
with name override `Civilian_Mara` and shared folder `/Game/MetaHumans/Common`.
Save generated packages, not the preview map. The resulting
`/Game/MetaHumans/Civilian_Mara/BP_Civilian_Mara` is a visual actor, not an
NPC pawn. A transient Apartment spawn had 3 body, 3 face and 4 outfit LODs.

After generation, 13 local body and clothing textures exceeded 2K despite
the download settings. For each `texture.size` finding on a new assembly,
use `unreal.TextureAssetActionsBlueprintFns.resize_texture_source(texture, 2048)`
and save individually. Set Use Cards on the Hair and Eyebrows Blueprint
templates. Reapply these fixes to the generated copies after reassembly:

- Override Hair simulation settings, disable simulation and compile the BP.
  In `Hair_S_LowPonytail`, disable global interpolation and set binding to
  Rigid for every LOD in both groups. Keep the `FACIAL_C_FacialRoot` anchor.
  Simulation and interpolation changes alone did not prevent a fresh spawn
  at yaw 180 from putting the ponytail over the mouth. Rigid binding cleared
  it at yaw 0 and 180 on separate new actors in Apartment. The tail follows
  the head without independent movement. Verify neck turns during animation.
- Assign `MI_WI_Eyebrows_M_Natural_Facial_Hair` to slot 0 of the five eyebrow
  card meshes. Give ponytail card meshes 0-2 a secondary static mesh LOD
  copied from the next card mesh's LOD0, reusing material slots. Keep the
  original groom LOD selection. Add a 55% triangle LOD at screen size 0.1
  to the 2x and Convergence faceboard controls.
- Use linear Masks compression on `T_Shared_Eye_AO`, `clothing_AO`, and
  the AO and Mask textures of `M_top_crewneckt`, `DG_bodyShapeB_Shirt` and
  `DG_bodyShapeB_Short`. Change the corresponding AO samplers in
  `M_eye_eyeball_unified` and `M_fabric_simpler` to Masks, then recompile.
  The fabric Masks parameter already uses this sampler.

`Tools\ValidateAssets.bat /Game/MetaHumans character - vendor` (Epic generated
names) checked 283 assets: 0 errors, 79 texture channel reviews. Of these,
59 are linear and 20 have sRGB enabled. Confirm packing against Epic's
shaders, particularly the stitch masks, pores flow map and highlight mask;
do not infer their intended encoding from nonstandard suffixes alone.
Physics, animation, camera-feed and performance tests remain pending.
Prop and door checks do not apply.

## Long Straight fitting

For the alternate source `MH_Civilian_Mara_LongStraight`, duplicate the
rigged Mara source, add Epic's `/MetaHumanCharacter/Optional/Grooms/Bindings/Hair/WI_Hair_L_Straight`
to the internal collection, then use `set_single_slot_selection` on Hair
and save. The `character` check passed for this source. Apartment preview
only: the optimized Blueprint still uses the ponytail. Check shoulder
contact during head turns after assembly before switching gameplay hair.
