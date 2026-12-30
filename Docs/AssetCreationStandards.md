# Asset creation and acceptance

Applies to new and revised Victoria content, whether modeled, generated,
imported, purchased or reused. Apply it to the changed package or kit, not
as an instruction to rename, rebuild or delete existing content in bulk.
The unit of review is a reusable asset and its dependencies, not a screenshot.

## 1. Before creating anything

1. Prefer suitable Fab-sourced art over generated or custom art for all new
   and revised assets, including weapons, buildings and clothing. Search in
   this order: Fab assets already imported into Victoria, assets in the owned
   Fab library, then the Fab marketplace. Search by function, style, size and
   finish, including existing kits. Evaluate visual quality, reference match,
   scale, technical compatibility, licensing and performance; Fab provenance
   alone does not make an asset suitable. Ask the owner before purchasing.
   If suitable Fab options are unavailable or unsuitable, consider existing
   non-Fab assets before creating new custom art, and record the reason for
   the fallback. Bespoke signage, geometry, garment fitting, rig adaptation,
   collision and gameplay integration may still require custom work. Reuse
   material instances, profiles and Blueprint children rather than duplicating
   logic; do not replace bespoke gameplay logic merely to use a vendor asset.
   This preference applies within the requested change, not as an instruction
   to replace existing custom content in bulk. Search and acquisition steps
   belong in the `asset-work` skill.
2. Record intended use, closest camera distance, expected count, platforms,
   gameplay category, and whether it is project-owned or vendor-supplied.
3. Record creator, source URL or Fab ID, license and redistribution limits,
   selected variant, source units and the import or regeneration command.
   Keep restricted source files out of version control. Verify a clean clone
   can restore ignored dependencies. Never overwrite original vendor packages
   to make a local variant.
   Recorded in-place settings such as texture clamps are allowed; see
   [Map Standards](MapStandards.md) §8, "Changing vendor assets".
4. Pick the validation profile below. Split mixed deliveries by role. Keep
   temporary imports in a developer workspace, never referenced by shipped
   assets. Inspect dependencies before moving production content.

## 2. Organization and naming

Use the existing feature root, not a new copy under each map. Within a new
kit use `Meshes`, `Materials`, `Textures`, `Blueprints`, `Audio` and `Data`
only as needed. Keep related files together in existing feature folders.

| Content | Unreal root |
| --- | --- |
| Shared environment art / map-specific art | `/Game/Env` / established kit such as `/Game/Apartment` |
| Gameplay classes / physical surfaces | `/Game/Blueprints` / `/Game/Gameplay/Surfaces` |
| Levels | `/Game/Maps` |
| Characters and equipment | `/Game/Player`, `/Game/NPC`, `/Game/Weapons`, `/Game/Vehicles` |
| Interface and post processing | `/Game/UI`, `/Game/CameraFeed` |

Project packages use ASCII letters, digits and single underscores. Use
`Prefix_Family_Description[_Variant][_Channel]`, for example
`SM_Apt_PrivacyBath_Leaf` and `T_Apt_Walnut_ORM`. Keep names meaningful
outside their folder. Use `01`, `02` for a numbered set, not `Final2`,
`Copy`, `New`, `Temp` or source version numbers. Maps are descriptive names
without a prefix. Keep vendor paths intact; name project wrappers normally.

| Class | Prefix |
| --- | --- |
| Static / skeletal mesh, skeleton, physics asset | `SM_`, `SKM_`, `SKEL_`, `PHYS_` |
| Material, instance, function, physical material | `M_`, `MI_`, `MF_`, `PM_` |
| Texture, render target | `T_`, `RT_` |
| Blueprint, widget, animation Blueprint | `BP_`, `WBP_`, `ABP_` |
| Animation sequence, montage | `Anim_`, `AM_` |
| Data asset, data table | `DA_`, `DT_` |
| Sound wave, cue, MetaSound, Niagara system | `S_`, `SC_`, `MS_`, `NS_` |
| Input action, mapping context | `IA_`, `IMC_` |

## 3. Art and technical limits

- Model in centimeters, Z up, +X forward unless the feature rig specifies
  otherwise. Apply transforms before export. Test at 1:1 against a 180 cm
  mannequin. Avoid negative or nonuniform placement scale. Keep snapping
  dimensions in whole centimeters and test two adjacent modules for seams.
- Put standing props at the support plane, modular pieces at a snapping
  corner, and moving parts on their axes. Center the physics body on the
  solid volume, offsetting art as needed. Keep sockets on the reusable
  source. Test rotated, mirrored and reimported placements. Doors follow
  the [hinge and contact convention](ApartmentAssets.md#setting-up-another-hinged-door).
- Remove hidden duplicate shells, degenerate faces and bad normals. Match
  silhouette detail to viewing distance. Validate UV padding and seams at
  mip distances. Overlap only deliberate tiling or shared UVs. Provide a
  non-overlapping lightmap channel where baked lighting is used.
- Reuse master materials with instances for finish changes. Use physically
  plausible base color, metallic and roughness; no baked highlights or
  feed effects. Use world-aligned mapping for resizable architecture.
  `_D` or `_BC` color is sRGB; `_N` is linear, normal-map compression,
  DirectX orientation; `_ORM`/`_ARM` is linear occlusion, roughness,
  metallic in RGB. `_AO`, `_R`, `_M` and masks are linear. Document
  alternate packing. Check opacity, two-sided cost and shader permutations.
- Prefer 1K or smaller for ordinary props. **2K maximum source dimension**
  unless an owner-approved hero exception is recorded. Choose the lower
  download tier. The project LOD cap is a runtime backstop, not permission
  to import larger textures. A per-texture Maximum Texture Size clamp is
  allowed; do not batch-edit texture limits.

First-pass **review thresholds** for individual assets, not scene budgets:

| Profile | Intended use | LOD0 triangles | Material slots |
| --- | --- | ---: | ---: |
| `prop` | Small, repeated or simulated item | 10,000 | 3 |
| `environment` | Static module or furnishing | 50,000 | 6 |
| `hero` | Close-up art or articulated assembly | 120,000 | 8 |
| `character` | Character mesh | Use NPC Model Standards §3 | Review per rig |
| `general` | Mixed supporting content, UI, data, shared library | Review by feature | Review by feature |

Exceeding a threshold calls for a target-hardware capture, including expected
instance counts, with the camera feed enabled. Counts are not proof of
performance. Use Nanite on static environment geometry per Map Standards §5.
For exceptions document the incompatibility and demonstrate distance LODs.
Require at least two actual LODs on character meshes and conventional
static meshes above 10,000 triangles. The registry LOD0 count can describe
the fallback mesh for Nanite; check source geometry separately. Check streaming,
shadow and collision costs, not just triangle count.

## 4. Gameplay contract

Select a row for every placement. The [environment standard](EnvironmentGameplayStandards.md)
defines collision cores, overrides, impact handling, hardware and fracture.
Assign a physical material once at the appropriate layer. A visual material
alone does not make a mesh movable, interactive, audible or breakable.

| Role | Required behavior |
| --- | --- |
| Structural cover or partition | Static; fit collision to thickness and openings. Block Pawn and Camera, test Visibility and navigation. Declare hard cover or penetration. |
| Damage-ready wall layer | Separate facing, backing and framing; closed thickness-correct source, explicit core and project-owned CPU-readable runtime-cut variant. Preserve material slots and layer boundaries through rebuild/reimport. Runtime damage tiles may be generated after design; artists need not manually author performance partitions, but must supply real layer/core/thickness information. Opt into occupancy only with its declared geometry/UV/resolution contract; a tag alone does not make arbitrary room shells compatible. Follow localized wall-damage rules; no structural collapse or traversable breaches. |
| Shootable prop, poster, screen or appliance | Finish physical materials that describe what breaks (glass, paper/fabric, wood, metal, plastic, ceramic, masonry); visible hit marks or cracked glass on the rendered surface; fragile items break; screens use AVictoriaElectronics. Record `NoHitMarks` exceptions. See [hit marks](EnvironmentGameplayStandards.md#hit-marks-on-props-posters-and-objects). |
| Interior wall, column or boxed support | Damage-ready assembly matching its construction (see [destructible interiors](EnvironmentGameplayStandards.md#destructible-interior-walls-and-doors)); never merged into furniture or built-in meshes; outer shell and structural exceptions tagged. |
| Operable door | `BP_Door` per leaf; separate frame, hardware clear of movement, hand contact from both sides. Follow the [door damage standard](EnvironmentGameplayStandards.md#doors-and-passages): through-holes, wood chips, latch release, two distinct hinges required for detachment, clear passage after failure. |
| Fixed furnishing | Static support, accurate recesses, intentional cover and decal response. Avoid one oversized hull. |
| Loose or fragile prop | `AVictoriaLooseProp`; box owns physics, visual has no collision. Overlap Pawn, block Camera and world, no navigation obstruction. Declare sturdy or fracture. |
| Decoration / effects | No accidental cover, movement or navigation collision. Record intentionally non-interactive dressing. |
| Character / weapon / vehicle | Use the feature rig, sockets, damage and collision contract. Verify animation, equip/state changes, and camera clearance in play. |

For a loose item, record mass in kg and a reason (reference mass or estimated
volume and density). Starting examples: 0.5 kg cup, 1.5 kg small appliance,
6 kg chair. Tune on the actual support. Reuse physical material friction
and restitution; test slide, tipping, bounce, sleep and stacking before
creating a special override. Record break speed in cm/s, durability,
fragment art and cleanup. Never simulate the frame or entire room.

Classify audio as walkable, impact, moving/operating, fracture or intentionally
silent. Verify footstep coverage on walkable surfaces, appropriate hit and
movement sounds, one break event, attenuation in centimeters and no repeated
contact spam. Test in game; a PM name does not verify audio routing.

Specialist rules continue to apply: [maps](MapStandards.md),
[NPCs](NPCModelStandards.md), [weapons](WeaponProfiles.md) and
[damage](HealthDamageStandards.md). Check through the actual feed, not only
the asset preview.

## 5. Validation and acceptance

Run the read-only check (`Tools\ValidateAssets.bat`) against saved content,
using the narrowest folder or package covering the change, with the matching
profile and map. Validate referenced dependencies outside that scope
separately. Commands and arguments are in the `asset-work` skill.

`Saved/AssetValidation.json` records findings. A nonzero process exit means
a rule failed or the run could not complete. `review` findings require a
written disposition even on exit zero. Do not reuse a stale report after
a failed launch. The command is an acceptance check, not an import blocker
or an automatic CI integration. Never waive failed execution or missing
input. Correct failures before acceptance; for an approved exception, attach
the exact asset, failed rule, evidence, owner, reason and revisit condition.
The tool continues to report that rule; do not disable it globally.

Copy [the acceptance record](AssetAcceptance.md) into the change review.
An automated pass is not a substitute for gameplay, art or licensing review.
