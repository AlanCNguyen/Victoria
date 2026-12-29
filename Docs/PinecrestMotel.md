# Pinecrest Motel - first playable pass

Open `/Game/Maps/PinecrestMotel` and Play, or use `open PinecrestMotel`
in a development game. The launch map is unchanged. In the editor, load
the central World Partition region if it is unloaded.

From the parking court, go to the first door right of the two reception
entrances. Approach the handle of 106, look down, press F and walk forward
to push through. The room is assigned to the player without a rental menu.
`SAFE ROOM` appears when the player's center enters either the bedroom or
bathroom. Both use `PlayerSafeRoom` trigger boxes. The shared health component
rejects damage to a player-controlled pawn there; it does not heal, prevent
door damage, change NPC behavior, save progress or change the respawn point.

## Guest rooms 101-109 - late 1980s / early 1990s

Nine furnished rooms, Win64, cm, close inspection from arm's length. The
guest rooms share Room 106's furnishings, not its protection. The apartment kit
provides the bed, clocks and wood finishes. The contemporary
media wall and desk did not fit this period. Project geometry adds
matching bedside cabinets, bench, venetian blinds, paneling and
framed mountain print. The geometric quilt, wallpaper and landscape are
original procedural finishes. See `ApartmentAssets.md` for Poly Haven sources.
The two reading lights and banker's lamp are fixed. The TV, radio, alarm
clock, books and pen are independent physics props, not functional electronics.

Fab Standard content, free at import. Keep vendor source and derived meshes
and textures out of source control; reinstall locally, not as standalone
redistributable assets:

| Fab listing | Variant / import |
| --- | --- |
| [CRT TV](https://www.fab.com/listings/a3df2461-0276-4fa6-9c8b-2f30663642db) | GLB, `/Game/Fab/CRT_TV/crt_tv`. Before saving the import, use `TextureAssetActionsBlueprintFns.resize_texture_source(texture, 2048)` on the three 4K textures. Filenames retain the original resolution label. |
| [Table Lamp](https://www.fab.com/listings/94c25831-bb30-444b-bc81-8f6fd94c369b) | UE 5.8 pack, `/Game/Tablelamp`, 2K. |
| [Retro Office](https://www.fab.com/listings/e88eb2af-802f-42a8-93fd-e1cae656aef4) | UE 5.8 pack. Installs into top-level `Meshes`, `Textures`, `Materials`, `Maps`. Check for naming conflicts first. Original 4K textures are import sources only. The hub uses local 2K color, normal and linear ORM copies. |

After restoring those sources on a clone, run
`UnrealEditor-Cmd.exe <absolute-project-path> -run=pythonscript -script=<absolute-path-to-Tools/PinecrestHub.py> -HubRestoreFab -unattended -nop4 -nullrhi -nosound`
before opening Pinecrest. Omit `-HubRestoreFab` only when building the hub
from scratch on the original unmodified room after the exterior pass.

### Quixel furniture

The desk, chair and dresser in each guest room use [Quixel Megascans](https://www.fab.com/sellers/Quixel%20Megascans)
under the Fab Standard license. Use the `ue_low` glTF downloads (1K maps):
[desk yfuodjt](https://www.fab.com/listings/2fa8c7a0-2fe3-4096-866a-331138129a59),
[chair yfrhfbf](https://www.fab.com/listings/819958a4-06d6-4ae9-bb69-9a461d82220e),
[dresser ybmlafe](https://www.fab.com/listings/34bdf5ba-1bd7-4be3-bb36-f999245c7c70).
Keep source and derived files local. The Fab plugin's automatic low-tier import
produced empty meshes in UE 5.9. Use the extracted files under
`%TEMP%/FabLibrary/<listing-id>/*_ue_low_extracted/` instead. Run the commandlet
above a second time with `Tools/PinecrestScans.py` and `-HubRestoreFab` to
restore the ignored assets without editing the level. For a fresh hub build,
omit that flag to also fit the actors and move the supported props.
The glTF node scales convert source units to metres; Unreal imports in cm.

When generating a new map, run `Tools/PinecrestRooms.py` once after placing
the scans in 106. It uses the guest room ceiling lights as anchors, reuses
the original furniture actors where possible, and skips the lobby, office,
doors and triggers. On the existing map, use `-VerifyRooms` instead to audit
the saved layout with the World Partition actors loaded, without saving.

`Tools\ValidateAssets.bat /Game/Env/Pinecrest/Hub environment /Game/Maps/PinecrestMotel`
passed on 43 assets, zero errors or reviews. With World Partition actors pinned,
the surface audit reported 31 assignments, 20 doors, 45 loose props and no
findings. PIE: one-point damage probes registered in all eight ordinary rooms
and applied zero damage in 106 and its bathroom. Packaged performance, restore on a fresh
clone and a full impact pass remain to be checked.

## Surface scans - 2026-12-28

Pinecrest, Win64, close first-person inspection. The original kit's panel,
floor, casing and facade geometry stays in place. One project master and 14
instances in `/Game/Env/Pinecrest/Finishes` replace procedural paper, flat
paint and flooring on 121 actors. No new collision, meshes, sounds, physics
or door logic. Slot overrides leave structural PMs and the brass decals intact.
All nine sets are Quixel Megascans, free under Fab Standard at import. Do not
redistribute the textures separately. Restore these Fab listings via their
**2K UE Mid glTF** options before opening the map on a new checkout:

| Source | Scan area | Use |
| --- | --- | --- |
| [Old Decorative Wallpaper](https://www.fab.com/listings/106a4c05-9779-4b88-9705-d28c3c540f89) | 1 x 1 m | Marigold and sage |
| [Old Decorative Wallpaper](https://www.fab.com/listings/7ca1ec6d-6207-4b8c-ad79-e6d7ec6e2437) | 2 x 1 m | All papered walls in 103, 106 and 108 |
| [Walnut Veneer](https://www.fab.com/listings/67d7d60c-e92a-4fd9-8994-787f121aeaf9) | 1 x 2 m | Paneling, counter and nightstands |
| [Patterned Carpet Tiles](https://www.fab.com/listings/0a4ce0c8-5c09-46dd-9a34-2d6b0fd3cb8b) | 2 x 2 m | Spruce and claret |
| [Ceramic Tiles](https://www.fab.com/listings/14186ab0-524a-493c-9eee-d383b2ae508a) | 2 x 2 m | Bathroom walls |
| [Dirty Ceramic Tiles](https://www.fab.com/listings/b62d2a63-7590-4056-bd8e-bc795846d6cb) | 1 x 1 m | Bathroom floors |
| [Stucco Wall](https://www.fab.com/listings/411c1e30-b8a8-4d22-9934-f6c612abc398) | 2 x 2 m | Facade and plinths |
| [Painted Wooden Planks](https://www.fab.com/listings/71b1478e-e329-4d8c-a07b-1f726d36ae7c) | 2 x 2 m | Siding and trim |
| [Worn Painted Plaster Wall](https://www.fab.com/listings/f4517fee-1586-43e4-ac83-cb0a7e8ed054) | 1 x 1 m | Reception and exposed dividers |

Save the 27 imported textures under `/Game/Fab/Megascans/Surfaces` at the
default paths. Base color is sRGB, normals use normal compression with green
flipped, and linear ORM is masks. On a fresh build run the Python commandlet
with `Tools/PinecrestFinishes.py` after `Tools/PinecrestRooms.py`, with the
motel unloaded. Add `-CheckFinishes` to verify without writing. Check the
saved kit with `Tools\ValidateAssets.bat /Game/Env/Pinecrest/Finishes environment /Game/Maps/PinecrestMotel`.
All 15 project materials passed. `Tools\ValidateAssets.bat /Game/Fab/Megascans/Surfaces environment - vendor`
reported zero errors and nine channel reviews on 27 textures. Checked all nine
vendor `_B` maps as sRGB, default compression; `_N` and `_ORM` match the settings
above. The pinned audit found 20 doors and 45 loose props, no surface findings.
PIE: inspected both wings, the walkway, reception and bath. Test damage applied
on both wings and the walkway but not inside 106 or its bathroom.
Packaged streaming performance and clean-clone restoration remain unverified.

## Final corner and window pass - 2026-12-28

Run `Tools/PinecrestCorner.py` after the lounge pass below, or pass
`-HubRestoreFab` to restore only the local chair geometry on checkout.
Pinecrest / Win64, environment, nine fixed sets at arm's reach. Use the
licensed native [Free Furniture Pack](https://www.fab.com/listings/baece383-bc75-4de8-971d-25110a169a36)
`SM_Elegant_chair` (UE 5.4, cm, 2K PBR, 3458 source triangles), not the
816-triangle leather armchair. This replaces the two-seat model. Keep the
vendor files local. The TV and stand use the bed's Y coordinate; the CRT
remains a physics prop. End tables move next to the corner chair.

Project-authored pleats, brass rail, sash stops, seals and tilted slats fit
the existing 180 x 128 cm opening without modifying the door casings.
Nanite for chair, drapes and sash. The original pane alone uses conventional
rendering for translucent glass. Hardware is decorative; no new interactions.
`Tools\ValidateAssets.bat /Game/Env/Pinecrest/Hub environment /Game/Maps/PinecrestMotel`
passed (60 assets, no reviews). Pinned audit: 45 surface assignments, 20
doors, 45 loose props. PIE: zero lateral TV offsets, player capsule passed
all nine entry-to-bath routes. At 0/45/75/90/98 degrees, closest chair vertex
to bathroom leaf bounds was 14.9 cm clear. Inspected inside and from walkway.
Packaged performance and clean-checkout restoration not tested.

## Guest lounges - 2026-12-28

The final guest layout uses a flat upholstered bench by every window. The
earlier chair pairs are replaced; their tables now sit next to the loveseats.
The CRT remains a loose prop, centered on a 156 x 54 cm walnut console.
The fixed console and leather sofa use hardwood and fabric cores respectively.
Both are for arm's-length viewing on Win64, in cm, nine of each.

Restore [Media Furniture](https://www.fab.com/listings/3dd93233-ff6f-48e7-9120-5d08b43bcb48)
from Fab (native UE 5.4 pack `/Game/TableSet01`, `Sm_TableFurniture05`).
Use the `SM_Classic_Leather_sofa_2` mesh and leather material from the Free
Furniture Pack below. Reuse the local walnut and honey finishes; the leather
material instance uses the pack's 1K/2K textures. Keep all vendor sources
and derived meshes local. Run `Tools/PinecrestLounge.py -HubRestoreFab`
after the earlier furniture restoration; omit the flag only when upgrading
a fresh build after `Tools/PinecrestFurniture.py`. The script repurposes
existing external actors, not the original bench or Quixel dresser assets.

## First seating pass and beds - 2026-12-28

Win64, arm's reach, fixed environment furniture. Restore both owned Fab
asset packs before rebuilding, keeping the original license and vendor files
local. Use their native UE asset pack versions, not the FBX downloads:

- [Old Furniture Pack](https://www.fab.com/listings/2e77512a-87a4-4992-8d80-02f0e8d07b7f)
  UE 5.7, `/Game/OldFurniturePack_01`. `SM_Chair_01` with local 2K diffuse,
  normal and linear roughness. Two chairs in 101, 103, 105, 106 and 108.
- [Free Furniture Pack](https://www.fab.com/listings/baece383-bc75-4de8-971d-25110a169a36)
  UE 5.4, `/Game/FreeFurniturePack`. `SM_Bed_Table` becomes a round window
  table in those five rooms. `SM_Modern_Bed_2` replaces the boxy bed in all
  nine rooms, using local walnut, linen, Mesa quilt and folded throw materials.
  Both meshes use project finishes instead of vendor textures.

Use `Tools/PinecrestFurniture.py -HubRestoreFab` (same commandlet as the hub)
to regenerate ignored local meshes and textures before loading the level. For
a fresh map build only, omit the flag and run after `PinecrestFinishes.py`.
The original drawer footprint and tabletop height are unchanged; curved brass
pulls are part of the shared `SM_Hub_Nightstand` generated by `PinecrestHub.py`.
All placements are in cm. Furniture uses fitted simple collision and the
existing solid bed and hardwood seating cores. The rear and side lobby sofas
face inward. No new interactive doors, audio or movable props.

`Tools\ValidateAssets.bat /Game/Env/Pinecrest/Hub environment /Game/Maps/PinecrestMotel`:
50 assets, no errors or reviews. `PinecrestFinishes.py -CheckFinishes` with
partition actors pinned: 35 surface assignments, 20 doors, 45 loose props,
no findings. Packaged performance and clean-clone restoration pending.

## Asset record - 2026-12-27

- Victoria, Win64, centimeters, eye-level to arm's reach. Original procedural
  architecture based on the supplied layout; no source image or show branding
  imported. Nine rooms, two reception bays, twenty hinged leaves, 400 m square
  world. The project had no matching motel facade or roof system.
- `/Game/Env/Pinecrest/Meshes`: twenty building and site modules plus a terrain
  surface, utility crossarm and power lines. Reuses Apartment finishes, furniture,
  hardware and door meshes, `BP_Door`, Env trees and the normal player kit.
  The exterior also uses the existing Downtown West pack (PurePolygons, Fab;
  restore the ignored pack before rebuilding), project Env textures, and the
  engine's simple volumetric cloud material. No new texture imports.
- Keep the map, both HLOD layers and `Content/__ExternalActors__/Maps/PinecrestMotel`
  together. To generate on a fresh project copy without these packages, run
  `UnrealEditor-Cmd.exe <absolute-project-path> -run=pythonscript -script=<absolute-path-to-Tools/BuildPinecrest.py> -unattended -nop4 -nullrhi -nosound`.
  Then run the same command with `Tools/PinecrestExterior.py`. The scripts
  reuse existing module assets and guard against adding a second set of actors.
  Run with Pinecrest unloaded. The hills beyond the 400 m parcel are scenery.

## Verification

- `Tools\ValidateAssets.bat /Game/Env/Pinecrest environment /Game/Maps/PinecrestMotel`:
  56 assets, zero errors, two reviews. The commandlet's default loaded region
  had zero doors. With all actor descriptors pinned, `Tools/AuditSurfaces.py`
  reported 45 assignments, 20 doors and the cloud material finding. The
  13,964 foliage instances include grass, bushes, trees and distant cards.
- Review dispositions: `MI_Pinecrest_Cumulus` is a volume shader with no
  contact surface; no physical material applies. `SM_Pinecrest_Foothills`
  uses complex collision, not boxes. Keep Nanite fallback at 100% triangles
  (49,928); Auto bridges the parking court. PIE standing capsule center Z:
  80.15 cm on asphalt, 70.15 on the verge and 92.45 on the guest room carpets.
- PIE: arrived on the court, operated 106 via `Interface_Interact` and pushed
  through with movement input. Two-point damage probes removed zero health
  inside 106 and its bathroom and two on the porch and in 107. Re-entry
  restored protection; exiting removed it. HUD checked in the camera feed.
- Pending human review: walking and driving recordings, packaged performance,
  door burst and full navigation passes. The windows use opaque dark panes,
  and the wooded perimeter and highway are bounded first-pass scenery.

## Front facade - 2026-12-28

Modelled on a roadside-motel photo: a gabled sign over the office and lobby, white
lap siding, a cream brick base, a shingled porch roof, a gravel
lot with a grass verge, and arm's-length props. Win64, cm. The old marquee,
porch columns, parking stripes, text signs and the floating "SAFE ROOM" and "CHECK IN"
text are hidden, not deleted. The office bays use casings without a number plaque,
VACANCY hangs inside the office window, and the air conditioner sits on a sill.
The `SAFE ROOM` HUD message inside Room 106 is unchanged.

Run `Tools/PinecrestFront.py` in the editor outside PIE, after the passes above.
It rebuilds everything tagged `PinecrestFront`. Its sign outlines
(`Tools/PinecrestSignGlyphs.json`) and packed scan ORMs come from
`Tools/PinecrestFrontSources.ps1`.

Restore these from Fab first. Vendor files stay out of git.

| Listing | How | License |
| --- | --- | --- |
| [Free Plastic Chair](https://www.fab.com/listings/a80787e0-1b97-4b55-afb8-2fbfacf999a6) | Add to project, `/Game/PlasticChair` | Fab Standard |
| [Patio Furniture Collection](https://www.fab.com/listings/df01743a-2a67-4c22-b8da-b0037a0b42c8) | Add to project, `/Game/ZD_Patio_Collection01` | Fab Standard |
| [Working Vending Machine](https://www.fab.com/listings/0f4847d3-9f93-439f-ae77-fe2506830ed2) | Add to project, `/Game/SocketAndPivot` | Fab Standard |
| [Old Air Conditioner](https://www.fab.com/listings/24cbffa2-a1cf-4ede-bf77-1528cdee83e6) | Add to project, `/Game/StaticMeshes` | Fab Standard |
| [Newspaper Box With Mat](https://www.fab.com/listings/a9f12ef1-ee5b-46d8-baef-a23eb2ab3106) | Download GLB; the script imports it | CC-BY, Andrei Ghenoiu |
| [Optimized Potted Plants](https://www.fab.com/listings/f37cf699-c332-49a3-ba04-d45575936802) | Download GLB; the script imports it | CC-BY, Nicholas 3D |
| [Gravel Ground](https://www.fab.com/listings/c19d425f-4957-4238-b1d7-34c984e9867f) | Download the 2K texture set | Fab Standard |

Wall and roof finishes are Fab scans (2K texture sets, download only; the script imports them):

| Listing | Use | License |
| --- | --- | --- |
| [Wood Roof Shingles](https://www.fab.com/listings/b629335f-a242-486c-9897-6c6f1c793f0a) | Porch roof | Fab Standard |
| [Pink Brick Wall](https://www.fab.com/listings/d589ca39-0eff-4e10-bcb0-1cd8fc4d922a) | Base, drained of its pink to cream | Fab Standard |

The siding reuses the project's Painted Wooden Planks scan.

The vending machine is the pack's stocked `BP_Vend_Machine` as set dressing: its
interaction needs the pack's own pawn component. Its lights are cut to 0.8% for dusk exposure.

Grounds, applied by the same script (Fab Standard; 2K, download only):

| Listing | Use |
| --- | --- |
| [Asphalt Road](https://www.fab.com/listings/fc52e5d3-8c95-4e0e-af45-0763cbd3ffd9) | Highway; shoulders use the gravel scan |
| [Concrete Sidewalk](https://www.fab.com/listings/c6ceb7d9-54bb-4beb-98f0-14a9afd58113) | Walkway |
| [Modular Wooden Fence](https://www.fab.com/listings/117eb23f-f678-4419-8752-7bc15ebe9620) (GLTF, Medium) | Boundary, joined into 20 m runs |

The old 2.2 m boundary wall is invisible but still collides, so the play area is unchanged.

The two CC-BY props need that credit in the game's credits before release.
Collision: sign lettering, plants, grass and verge do not block. Each finish has
a physical material; vendor props get per-instance overrides.
`Tools\ValidateAssets.bat /Game/Env/Pinecrest/Front environment /Game/Maps/PinecrestMotel`
has no errors; its collision reviews are for the decorative pieces. Surface audit:
no findings. Packaged performance and clean-clone restoration are not tested.

## Lot and interior dressing - 2026-12-28

`Tools/PinecrestFront.py` also applies these:

- `M_Front_Lot` (world-space, from the gravel scan): pale dust mottling, two pairs
  of tyre tracks, damp patches, puddles and dry ground, plus `SM_Grass` clumps with
  a straw tint. Visual only; the flat court still provides collision.
- Plain cream brick base on every bay, stopping at the door openings. Door and
  window trim is white, and the end gables use the siding scan.
- Toilets, nightstands, framed pictures, lobby sofas, desk, chair, rug and counter
  are swapped for models from the Free Furniture, Old Furniture and Media
  Furniture packs. Each generated prop stays, hidden, as the collision and
  surface proxy, so reverting means showing it again and deleting the tagged actor.

That pass retained the project washstand, bench, carpet, panelling, lobby and
bath shells, drapes, sash, lights and doors. The replacement pass below
supersedes the washstand, bench and guest-room drape entries.

## Fab replacement pass - 2026-12-29

Scope: Pinecrest Motel only, Win64, fixed furnishings viewed from arm's length,
nine guest rooms (101-109), plus the office/lobby curtains. Owner: Alan Nguyen;
implementation/review: Devin.
Skills: `asset-work`, `map-work`, `doors`. Requirements: Asset Creation,
Asset Acceptance, Map and Environment Gameplay Standards. No runtime code,
door geometry, camera preset, safe-room trigger or inventory changes.

### Sources and restoration

| Source / creator / license | Selected local source and use |
| --- | --- |
| [Curtain Pack Vol. 602](https://www.fab.com/listings/6206beac-e80a-4f06-baf2-3211c89ad30b), interior model studio, owned Fab Standard | `Curtain Pack Vol. 602-6206beac/10_7785/curtain-243977_red.blend`; open plaid pair, 34,230 source triangles, 1K maps. Uniform 1.55 fitting baked into a project copy: about 212 x 23 x 232.5 cm. Top at 238.2 cm, bottom above floor, centered at room window X and Y=-55 to clear the blinds. |
| [Modern Rectangular Bathroom Sink with Chrome Faucet Set](https://www.fab.com/listings/295a050e-9c72-47cb-bae7-a93d7c119069), dimension Dazzle, CC BY 4.0 | `Modern Rectangular Bathroom Sink with Chrome Faucet Set-295a050e/fbx.glb`; four mesh parts combined, about 25,260 triangles, 55 x 42 cm basin. Owner approved acquisition. Attribution and modification notice in `Content/Legal/ThirdPartyNotices.txt`; `Legal` is staged as non-UFS content by `DefaultGame.ini`. |
| [Cream Upholstered Bench with Pale Frame](https://www.fab.com/listings/1bc941b6-ff14-49d7-8d4d-a03c16203518), Nass Creativity, owner-acquired Fab Standard | `Cream Upholstered Bench with Pale Frame-1bc941b6/model.glb`; 1,840 triangles. Source measures 300 x 89 x 95 cm, so a uniform .5 correction is baked into a copy: 150 x 44 x 47.5 cm. |
| Free Furniture Pack, Next Level 3D, existing Fab Standard dependency above | `SM_Commode`, uniformly .78 and rotated into the established furniture convention, supplies the wooden washstand base; `SM_Classic_Picture` supplies the mirror frame. Source originals are unchanged. |

Local download paths in the table are relative to
`%LOCALAPPDATA%/com.epicgames.eglv2/FabLibrary/`. Keep source downloads and all
vendor-derived packages under the already-ignored `Content/Env/Pinecrest/Hub/Vendor`.
The sink and bench GLBs actually contain 4K maps, with no lower GLB tier offered;
`Tools/PinecrestFabSources.py` reduces these to 2K before Unreal import. It
runs in Blender 4.5 LTS with auto-execution disabled, preserves original files,
and exports `Saved/Front/Pinecrest_Fab{Curtain,Sink,Bench}.glb`.

`Tools/PinecrestReplacements.py` imports those GLBs under
`/Game/Env/Pinecrest/Hub/Vendor/Replacement{Curtain,Sink,Bench}` and builds
`Vendor/Meshes/SM_Hub_Fab{Sink,Vanity,Mirror,Bench}`. Base color is sRGB/default;
normals are linear/normal compression with green flipped for DirectX. Packed
maps are linear/masks: curtain RGB = occlusion/roughness/metallic; sink and
bench G/B = roughness/metallic (unused R is not assumed to be AO). These settings
are reapplied by the script. Dependency validation found sRGB enabled on the
source pack's `T_Wood_R`, connected to `M_Commode` roughness. The new vanity uses
local copies `Vendor/Textures/T_Hub_FabVanity_R` (linear/masks) and
`Vendor/Materials/M_Hub_FabVanity` (matching masks sampler and WoodHard finish),
not the faulty vendor connection. `vanity_finish()` reapplies this correction;
the original pack remains unchanged. Curtain imports use an opaque, two-sided local
material override because their exported blend material is incompatible with
Nanite; no shared engine/importer material is edited.

Run Blender conversion, then the replacement script with `-HubRestoreFab` in a
commandlet **before loading Pinecrest**. That mode saves only the ignored source
and derived packages, not the map. `PinecrestFront.py` restores these assets
before map loading and reapplies the placements after its other furnishing
steps. To reapply only this pass in an existing loaded editor outside PIE:

```python
import runpy, unreal
from pathlib import Path
swap = runpy.run_path(str(Path(unreal.Paths.project_dir()) / 'Tools/PinecrestReplacements.py'))
swap['build']()
```

Use `build(reimport=True)` after deliberately regenerating the GLBs. Existing
derived mesh caches follow the furniture helpers; geometry changes to those
caches need an explicit reviewed rebuild. Headless restoration saves the material
graphs without forced preview compilation; shaders compile when loaded with a
renderer or cooked. See `Restore.md` for complete commands.
Clean-clone restoration remains untested.

### Replacement coverage

| Item | Disposition |
| --- | --- |
| Nine `SM_Hub_PleatedDrapes` and two office/lobby `SM_Pinecrest_Drapes` placements | Replaced by eleven Fab open curtain pairs. Decorative, noncolliding Fabric; actor scale 1.0. Existing sash, slats and pane remain separate. |
| Nine `SM_Hub_Bench` placements | Replaced by the Fab bench copy at scale 1.0. Existing impact-surface actor references are preserved. Collision fits the seat, feet, stretcher and four angled struts, leaving the space below the seat open; WoodHard core. |
| Nine `SM_Apt_Washstand` placements | Replaced by three fixed impact-surface actors per room: wooden cabinet, ceramic basin/taps and framed mirror. Old actor identities remain as empty regeneration anchors with mesh and collision removed, not hidden oversized colliders. New bodies use WoodHard/Ceramic/Glass and fitted collision, including the basin recess. |
| Beds, lamps, books, desk, chair, dresser, sofas, toilet, rugs and previous front imports | Retained where already Fab-sourced/derived; a project-owned mesh name alone is not evidence of custom art. Legacy hidden collision proxies from the preceding pass have not received a full refit audit here. |
| Alarm and wall clocks under `Apartment/Salvage` | Retained: existing Poly Haven scan assets, not custom models. Source links are in `ApartmentAssets.md`. |
| Fitted building shell, bath partitions, floor/ceiling/roof modules, panelling, window sash/blinds, bespoke light housings and sign lettering | Retained: reference-specific geometry and gameplay openings, generally already using Fab scan finishes. The marketplace PSX Motel Modular Kit is deliberately low-poly/stylized; Two-Storey Motel has the wrong form and procedural 256-512px finishes; the palette-based Motel Pack does not meet the realistic underlying-art requirement. None is a drop-in improvement for this reference. |
| Meter and small bespoke exterior details | Retained. Owned Electricity Meter was evaluated but does not match the American installation; no new dependency is introduced. Scanned fence runs are already Fab-derived, not custom placeholder fencing. |
| Playable door leaves and hardware | Retained; no approved, fitted replacement was selected. Native hinges, contacts, damage and cooked cuts remain intact. Final entry-to-bath routes pass in all nine rooms. The earlier hinge-pin regression passed in a fresh editor after a full native rebuild during wall-system verification; complete map acceptance still requires the remaining checks below. |

### Acceptance record

Environment profile; fixed fixtures and decorative cloth; nine washstand and
bench sets, eleven curtain pairs. Actor scale 1.0, centimeters/Z-up, realistic
art viewed through the cel feed.
No new loose props, electronics, faucet interaction or fracture behavior is
implied. Original vendor sources and the old project meshes are not deleted.

Final saved-content command:
`Tools\ValidateAssets.bat /Game/Env/Pinecrest/Hub/Vendor environment /Game/Maps/PinecrestMotel vendor`.
Result: 55 assets, zero errors, nine channel reviews. The commandlet's loaded
actor counts are zero for World Partition; the separate pinned editor audit
below is the level check, not that empty commandlet scan.

External runtime dependencies of the five placed replacement mesh variants
were traversed recursively and checked with the validator's `general` profile:
24 packages, zero errors and four channel reviews. Source-only original
`M_Commode`/`T_Wood_R` retains its vendor sRGB error; the placed vanity instead
references the corrected local copy described above. This is not a claim that
the entire original furniture pack passes validation.

Channel review dispositions:
- Imported curtain, sink and bench: the nine flagged maps use the color,
  normal and packed-map settings recorded above; source dimensions are at
  most 2K. Their vendor filenames do not use the validator's suffix convention.
- External `T_Classic_Picture_A` and the two Megascans `_B` maps are base color:
  sRGB on/default compression, at most 2K. `T_Classic_Picture_n` is linear
  normal-map compression at 2K. Native `T_Classic_Picture_M_R_AO` is linear;
  its material reads G for roughness and B for AO, with metallic unconnected.

| Acceptance check | Final result / evidence |
| --- | --- |
| Naming, location and dependencies | Passed scoped validator checks above. Restricted art stays ignored; original assets are not bulk-renamed or deleted. |
| Scale, orientation, pivots and placement | Passed placement counts: 11 curtains, 9 benches, 9 empty washstand anchors and 27 visible fixture actors. All selected actors are at unit scale. Repeated script runs preserve these counts. UV padding, mip-distance review and true reimport stability are not run. |
| PBR and feed appearance | Passed documented settings checks and cel-feed spot checks of the changed rooms and office window. Full art-lead approval is not run. Local vanity roughness correction is isolated from vendor originals. |
| Nanite and performance | Passed scoped static-mesh/Nanite checks. Target-hardware profiling, HLODs and packaged streaming/performance are not run; no performance acceptance is inferred from counts or Apartment burst timings. |
| Physical finishes and collision | Passed pinned surface audit: 30 assignments, 20 doors, 45 loose props, no findings. New fixture bodies are Ceramic/WoodHard/Glass; cloth is intentionally noncolliding Fabric dressing. Fine-grained impact, penetration, cover and decal checks on the new fixtures are not run. |
| Player access | Passed real W-input fixture and bench approaches in all nine guest rooms. Passed fresh-PIE exterior-entry-to-bath routes in 101-109, using F in reach and physical pushing through both doors; no forced door states or collision disabling. Whole-map return walks/recordings and NPC navigation checks are not run. |
| Door interactions | Passed dedicated Apartment `CheckDoorInteraction.py -DoorPIE`, with audio enabled: `DOOR TEST PASS`. This does not substitute for damage/destruction checks. |
| Door burst / damage regression | **Passed on fresh rebuild, 2026-12-29**: `CheckBallistics.py -BallisticsPIE -DoorBurst` logged `BALLISTICS TEST PASS` in `WallDamageDoorBaseline.log` and again in `WallDamageBallisticsFinal.log`. The earlier `PinecrestBallisticsAudio.log` failure (`AssertionError: pins moved`, reproduced with audio/throttling corrected) remains historical evidence. Neither its assertions nor hinge interaction code was changed; the exact cause of the earlier failure is not proven. |
| Mass, simulation, fracture and cleanup | N/A for this fixed-furnishing/cloth pass; no new simulated or breakable props. Existing 45 loose props are retained, not re-certified. |
| Audio | New operating sounds N/A: no operable faucet/curtain/electronic feature is added. Impact audio and whole-map footstep coverage are not run. |
| Rigging, equip states and runtime build | N/A: no rig, weapon, inventory or C++ changes. Python syntax checks passed for both replacement scripts and `PinecrestFront.py`. |
| Restoration and distribution | Passed headless restore against the existing asset cache and a fresh-process check that `Legal` is in packaging settings and its attribution file exists. Fresh-clone restoration, a new packaged smoke test and inspection of staged build files are not run. |

Reproduction details: start fresh Pinecrest PIE, load the replacement script
with `runpy.run_path`, then await `walk_route(n)` for 101-109; the test walks
into hand reach before pressing F. `walk_fixture(n)` and
`walk_fixture(n, bench=True)` test the changed fixture approaches. Earlier
entry/bath failures came from pressing F too far away and did not count as
passes; the final complete runs above passed after correcting that approach.
Do not substitute the `bOpen` flag before physical pushing for a route test.

Transient reports/logs are under `Saved/AssetValidation.json`,
`Saved/SurfaceAudit.json`, `Saved/PinecrestDependencyValidation.json`, and
`Saved/Logs/Pinecrest{DoorInteractionAudio,BallisticsAudio,RestoreCheckComplete}.log`.
The counts, review dispositions and original failure are preserved here
because Saved is not committed. Subsequent full-build wall-system regression
runs also logged `DOOR TEST PASS` in `WallDamageDoorInteraction.log`. Its second
concurrent editor could not bind MCP port 8000, as expected; that is not a door
failure. These Apartment checks do not re-certify all motel fixture impacts.

Decision: **pending**. The hinge-pin check now passes on the fresh native build;
legacy proxy refitting, full gameplay/art review, clean-clone restoration and
packaged motel checks remain unverified. The separate cooked WallDamage scene
smoke test is not a packaged motel acceptance test. No owner exception or full
map acceptance is claimed.
