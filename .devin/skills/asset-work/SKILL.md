---
name: asset-work
description: Use when creating, sourcing, importing, replacing, revising or validating assets, including Fab searches and downloads, weapons, buildings, clothing, textures, meshes and materials.
---

# Asset work

The naming, art limits, gameplay contract and acceptance rules are in `Docs/AssetCreationStandards.md`. Read it first. This skill holds the how-to.

## Before creating or replacing anything

1. Read standard §1 and define the requested scope, reference, gameplay role,
   nearest viewing distance and expected instance count. Do not turn a local
   change into a project-wide replacement pass.
2. Invoke other applicable skills explicitly: `map-work` for map/environment
   work, `weapon-work` for weapons, and `npcs` for NPC clothing or character
   integration. Invoke `doors`, `inventory` or other feature skills when their
   behavior is affected. Read their required standards; references do not
   activate skills automatically.
3. Pick the validation profile (standard §3). Split mixed deliveries by role.

## Fab-first discovery and acquisition

1. Search Fab-sourced assets already imported into Victoria first. Search the
   Content Browser by function, style, dimensions and finish, including existing
   kits. Check source records to distinguish vendor art from generated art.
2. If no suitable imported asset exists, search the owned Fab library, then the
   Fab marketplace. Track whether each candidate is **imported**, **downloaded**,
   **owned only** or **not owned**; adding to a library is not an import.
3. Inspect previews and available technical information before selecting a
   candidate. Compare visual quality, reference match, scale, format, engine
   compatibility, materials, LODs, skeleton/body fit where relevant, performance,
   license and redistribution limits. Fab provenance alone is not suitability.
4. If suitable Fab options are unavailable or unsuitable, consider existing
   non-Fab assets before generating new custom art. Record candidates considered
   and why a fallback is needed. Retain bespoke gameplay logic and use project
   wrappers, fitting or missing custom details around vendor art where needed.
5. Ask before purchasing or accepting new licensing terms. If account access or
   permission blocks acquisition, report it rather than claiming the asset is
   unavailable. Coordinate mouse use before operating the launcher, perform UI
   actions sequentially and confirm completion before returning control.
6. Select 2K-or-lower texture tiers and lower mesh tiers where offered, subject
   to the standards. Do not download 4K/8K just to clamp it later when a suitable
   lower tier exists. Preserve vendor originals and paths; follow standard §1
   and Map Standards §8 for permitted in-place settings and texture clamps.
7. Import to the appropriate vendor folder and inspect dependencies. Record
   creator, listing URL/Fab ID, license/credits, chosen variant, local source and
   Unreal paths, import settings, and rebuild commands. Keep restricted downloads
   out of git and update `Docs/Restore.md` and the feature guide when required.
   Verify the asset actually appears in Victoria before reporting it imported.

## Replacing custom or generated items

1. Inventory the custom/generated items within the requested scope, including
   all affected rooms, instances and variants. Identify current meshes,
   materials, references, sockets, collision, interactions, animation and rebuild
   ownership before swapping art. Do not infer completeness from one room.
2. Apply the Fab-first search above to suitable replacements. Present costs,
   licensing decisions and substantial visual/functional trade-offs to the owner.
3. Preserve intended gameplay, collision cores/channels, navigation, sockets,
   interaction bounds, rig compatibility and state changes. Refit collision to
   the replacement; do not leave an inaccurate invisible collider as a shortcut.
   Do not replace bespoke gameplay logic merely to use a vendor asset.
4. Update the source generator or restoration steps as well as saved assets so
   a rebuild does not restore the placeholder. Do not bulk-rename vendor content
   or delete old assets without the required confirmation and dependency checks.
5. Validate in the actual map or feature context: inspect scale, materials and
   placement, check usable routes and interactions, and exercise affected
   animations/equip states. Check all affected variants; a successful import or
   folder scan does not prove the replacement works in play.
6. Report items as **replaced**, **retained** (with reason) or **unverified**
   (with the missing check or blocker). Keep verification results separately as
   passed, failed, not run or N/A. No suitable candidate is a reason to retain
   custom art, not permission to hide incomplete replacement coverage.

## Preparing damage-ready wall art

Inspect closed thickness, interior faces, normals, material IDs and collision
per facing/backing/frame layer before opting in. Prefer suitable imported Fab
finishes/modules, but use project-owned fitted geometry and gameplay wrappers
where required; do not edit a vendor mesh into a destructive variant in place.
Enable CPU-readable cooked mesh data on the local runtime-cut source, check its
fallback detail/triangle budget and verify the damaged material slots. Update
the generator as well as saved assets. Invoke `map-work` and follow its wall
checks; successful import/Nanite validation does not prove runtime cuts work.

Runtime occupancy tiles are separate from physical wall layers and the artist's
modeling layout. Follow the backend contract in `Docs/WeaponProfiles.md`: verify
box shape, thickness, single/world-aligned finish, resolution, supported impact
angles and shared budgets before adding its opt-in component tag. Keep an
unsupported source on the legacy path; never approximate a compound room shell
as a filled box. Review generated seams, rim/side UVs and sub-cell bridges through
the camera feed. This is not an automatic arbitrary-building preparation tool.

## Hit feedback for props, posters and electronics

Every new or revised shootable object follows "Hit marks on props, posters and
objects" in `Docs/EnvironmentGameplayStandards.md`. Give each finish the physical
material that describes how it breaks. For a television, monitor or computer use
`AVictoriaElectronics` and record the screen centre, normal, half size and powered
slots (see `Tools/BuildApartmentWalls.py`). Shoot the object and check the mark
sits on the visible surface through the camera feed. Do not add per-object hit
scripts; extend `VictoriaHitMarks` for a new material response.

Interior wall, column and door assets must be delivered damage-ready (see
"Destructible interior walls and doors" in Environment Gameplay Standards); do
not merge a wall into a furniture or built-in mesh.

Small clutter ships destructible (see "Destructible clutter" in Environment
Gameplay Standards): loose items get fragments; merged clutter gets the
`VictoriaClutter` tag and CPU access. `Tools/InstallClutter.py` is the Apartment
example. A finish without a physical material is acceptable and marks generically.

## Validate
Run the read-only check against saved content, using the narrowest folder
or package covering the change. Build VictoriaEditor first. Set `UE_ROOT`
if needed. Examples from the repository root:

```bat
Tools\ValidateAssets.bat /Game/Gameplay/Surfaces general
Tools\ValidateAssets.bat /Game/Apartment/SM_Apt_FlatDivider environment /Game/Maps/Apartment
Tools\ValidateAssets.bat /Game/Apartment/Salvage prop /Game/Maps/Apartment vendor
```

Argument order: Unreal folder or package (not an object path), profile,
optional map (`-` to skip), optional `vendor` to skip local naming only.
The tool checks registered packages, names for recognized classes, texture
source dimensions and channel settings, direct staging references, mesh geometry and slots, and
selected profile requirements. `environment` and `prop` also run the
surface audit; a supplied map adds loaded door and loose-prop checks.
Pin World Partition cells and run the interactive audit for unloaded regions.
Validate referenced dependencies outside the chosen scope separately.

Then read the findings as standard §5 requires, and copy `Docs/AssetAcceptance.md` into the change review.
