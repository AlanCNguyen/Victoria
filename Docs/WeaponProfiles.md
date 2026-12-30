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
stays in place. Prepared walls can opt into `UVictoriaWallDamage` for local
non-traversable openings and short-lived physics fragments. Layers remain
independent. Completed verified wall openings cost no penetration resistance;
uncut layers and backing retain their normal costs. Original Pawn/Visibility
collision is retained. Door-cut penetration costs are unchanged. See localized
wall damage in Environment Gameplay Standards and the `map-work` procedure.

Wall integration is opt-in, not an automatic conversion of existing maps.
`AVictoriaDamageableWall` supplies a facing, optional Backing/Framing components
and one shared damage component. Other assemblies can use `UVictoriaWallDamage`
with an explicit `LayerComponents` allowlist. The initial cutter accepts unit-scale,
closed planar layers with one fitted box each and CPU-readable fallback geometry;
split compound room shells before enabling it. Drywall, plaster and soft/hard
wood support openings; concrete/brick develop shallow capped craters and shed
surface fragments without becoming penetrable. Other materials and Bulletproof
cases retain the existing cover policy. The central stud in the specimen is
aligned with the spawn-facing aim line so facing erosion can reveal it.

`DA_Ballistics.Wall` owns budgets. `MaxCutsPerLayer` limits **individual puncture
regions**, not lifetime bullet hits: 128 per layer, 32 modified layers and two jobs
per world, 50,000 source / 60,000 result triangles. Existing rims can still grow
modestly at the count limit; isolated new impacts fall back to ordinary feedback.
Spaced punctures retain their centres and intervening material. Their actual cuts
can overlap, but there is no enclosing-circle replacement of the whole cluster. A dirty
flag coalesces requests with a 0.05-second initial update interval. Each worker
converts/welds the CPU-readable source only for the first successful snapshot.
Later jobs clone the immutable completed mesh and subtract only new or enlarged
cuts; unchanged punctures are not replayed. This preserves old holes and already
released islands, rather than regenerating cover from pristine art. Each job
creates closed differences with bore interiors/crater floors. Boolean weld
failures get at most two retries on the same cutter with 0.1×/10× snap tolerance,
without short-edge collapse or edge simplification. Every attempt is counted;
failed/open/over-budget results still retain the previous visual/query snapshot.
A cached mesh AABB tree verifies actual bullet clearance, including merged voids;
region envelopes alone never grant passage. Facing, backing and studs are queried
independently. A shot through empty air does not erode surrounding material.

| Erosion profile | Base influence | Base maximum radius | Base squared-radius growth | RadiusScale | Effective maximum radius | Maximum depth |
| --- | --- | --- | --- | --- | --- | --- |
| Drywall/plaster | 1 cm | 2.5 cm | 0.12 cm² | 2.4 | 6 cm | 1.5 cm |
| Soft/hard timber | 0.7 cm | 1.8 cm | 0.05 cm² | 1.875 | 3.375 cm | 1 cm |
| Concrete/brick | 1 cm | 2 cm | 0.08 cm² | 1.3125 | 2.625 cm | 0.6 cm |

`RadiusScale` is local wall-presentation tuning, not weapon energy. It multiplies
initial shot radius, influence and maximum radius; squared-radius growth follows
the scaled shot radius. Depth and depth-growth rate remain unchanged. Effective
maximum widths are 37.5% of the earlier large-hole profile (16/9/7 cm radii),
interpreting the user's 35–40% request as linear size, not area. An initial
rifle-scale plaster puncture is now nominally 1.8 cm radius instead of 0.75 cm;
actual edges additionally reflect the unchanged taper, roughness and timber stretch.

Growth includes the immediately struck rim but is capped per puncture. Timber
bores retain an elongated 1.5:1/1.5 cross-section. Rims use a sixteen-point
irregular profile (up to 16% outward chipping), seeded from the fixed entry point
and retained as each puncture grows, with flat interior normals for broken edges.
Every original puncture remains in the snapshot; none is replaced by a large
circle enclosing its neighbours. Door cutters and weapon damage values are
unchanged; the wall profiles in the shared tuning asset are revised.
Stopped-round depth additionally clamps to
20% of that impact face's box thickness, preserving a solid core. This is a
bounded gameplay erosion model, not a calibrated fracture/structural simulation.
Limits remain 48 world / 12 assembly fragments with a one-second life, and 256
world / 48 assembly impact marks. A fully severed small drywall/plaster facing
island is removed by connected-triangle analysis after cuts, never by their
bounding circles. Components reaching the original panel's in-plane perimeter
stay supported; framing, timber and solid masonry do not opt into this shedding.
Accepted islands have at most 12 cm bounds half-extent (hard clamp 15 cm), 2,048
triangles each and 128 retained released-gap descriptors per layer; over-budget geometry retains the
previous snapshot. Larger disconnected pieces remain cover, not a collapse pass.
The completed mesh/query includes the released gap, with independent backing
still authoritative. Clearance records include detached gaps in addition to the
bounded requested punctures; their counts are not literal bullet counts.

Up to 32 release bounds per layer deduplicate falling pieces over the actor's
lifetime. They use the actual material-preserving mesh over a simple physics-only
box, shed just outward of the retained collider to avoid starting inside it, and
fall under gravity. The 2.5-second bodies share the 48 world / 12 assembly debris
budget, prefer evicting an ordinary chip, and ignore players and queries. At a
release/body limit the detached visual is culled without adding physics bodies.
Reset destroys them; there is no persistent debris or recursive fracture.
`Tools/BuildWallDamage.py -WallDamageTuning` restores only the revised wall
profiles/release values in `DA_Ballistics`; the full builder calls it as well.
Overlapping marks coalesce. Shot-family `WallHoleRadius`
is presentation tuning, not an ammunition-energy simulation; the existing
rifle/pistol/shotgun classification and damage budgets remain authoritative.
Damage is transient for the loaded actor, including marks and fragments.
Reset/stream-out/restart restores the source, not a persistent destruction save.

For the reproducible specimen, restore Pinecrest's existing Fab-backed Cream
paint and Walnut finish and the Apartment chip source, then run
`Tools/BuildWallDamage.py` with `-BuildWallDamage` in a dedicated Python
commandlet. It creates `/Game/Maps/WallDamage`, `/Game/Env/WallDamage` and the
shared `/Game/Gameplay/Surfaces/Meshes/SM_Surface_Chip`. Fitted test boxes are
project-authored functional geometry using existing Fab finishes; no vendor
models are overwritten. The health target is a fixed test fixture using the
shared health component, not a new NPC or health implementation.

Run `Tools/CheckWallDamage.py` on that map with `-WallDamagePIE` in a dedicated
editor. The test ends its own session and logs `WALL DAMAGE TEST PASS` only on
success. It does not establish acceptance for every weapon or a motel retrofit.

### Bounded occupancy prototype, 2026-12-29

Author: Devin; owner/reviewer: Alan Nguyen, review pending. This is an **opt-in
prototype**, not a replacement for every wall. `VictoriaWallGrid` is a component
tag on reviewed project-owned plaster sources. `/Game/Maps/WallGrid` is a separate
copy of the specimen with facing and backing opted in independently; timber,
studs and concrete retain the legacy implementation. `/Game/Maps/WallDamage`
and all existing packages remain the legacy comparison. No Pinecrest retrofit.

Preparation contract:
- Existing prepared, unit-scale, thin rectangular plaster/drywall layers only:
  one fitted box, 12 source triangles, box-corner vertices, one material slot,
  thickness <= 5 cm, CPU-readable cooked LOD. Preserve vendor originals. Use the
  existing world-aligned finish; source vertex UVs/colors are not transferred.
  Generated face/side UVs use a common panel frame without per-tile resets.
- Tag only reviewed eligible components, not room shells. Unsupported sources
  retain the legacy path. After a grid is initialized, stopped rounds, side-face
  strikes and impacts beyond 60 degrees from the facing normal leave ordinary
  feedback, not a backend switch or false through-hole. Hard-cover overrides
  remain solid. Settings/layout are latched until reset; there is no automatic
  arbitrary-building wall-preparation tool.
- Shared `DA_Ballistics.Wall` defaults: `GridCellSize=.25` cm,
  `MaxGridCells=2097152`, `GridTileCells=64`; runtime also bounds dimensions to
  8192 and tile count to 1024. A 260 x 260 cm facing uses 1040 x 1040 cells and
  17 x 17 internal tiles (16 cm nominal). These are performance partitions,
  not extra artist-authored layers. Existing modified-layer/concurrency/debris
  limits and the 60,000-triangle result budget remain. `MaxCutsPerLayer=0`
  disables damage; positive legacy region allowances do not cap occupancy.

The authoritative field stores remaining material, not a lifetime cut list.
Only cells wholly covered by the convex irregular puncture are cleared; sub-cell
bridges can remain. Quantization is conservative and does not silently dilate
holes or change resolution. Repeated air shots add no history, geometry or jobs.
Workers rebuild dirty tile surface patches and reuse immutable unaffected tile
caches. Patch edges match geometrically across tiles; patches are render surfaces,
not a closed boolean mesh. Completed grid traversal, not patch topology, owns
bullet clearance. The normal legacy solid-mesh path never consumes these patches.
Global grid connectivity still handles overlapping/adjacent damage and releases
small islands across tile boundaries. Isolated convex cuts with no prior empty
cells in their expanded neighbourhood skip that pass. Final mesh assembly,
validation, query-tree construction, copying and render upload remain panel-wide;
this is not fully local CPU/GPU publication or damage LOD/streaming.

Publication retains the previous visible/query pair on failure. Newer pending
hits are preserved; released cells merge into pending occupancy so later updates
cannot resurrect an island. Rejection retains pending occupancy for a bounded
retry on a later material hit, not an automatic infinite retry loop. Actor-reset
and source/generation guards discard stale jobs. The loaded-actor lifetime and
conservative Pawn/Visibility/navigation contracts are unchanged. Geometry capacity
can still reject an overly complex pattern: no fixed 128-hole history ceiling is
not a promise of infinitely detailed geometry or unlimited memory.

Rebuild after restoring the original specimen: run `Tools/BuildWallDamage.py`
with `-WallGridDemo` through the same Python commandlet invocation used for
`-BuildWallDamage`. It creates `/Game/Maps/WallGrid` without opting the legacy map
in. Tuning alone uses `-WallDamageTuning`. No new vendor downloads/licenses/art.

Verification entry points (dedicated processes; PIE scripts close their editor):
- Native: `UnrealEditor-Cmd.exe <project> -unattended -nop4 -nullrhi
  -ExecCmds="Automation RunTests Victoria.WallGrid"
  -TestExit="Automation Test Queue Empty"`.
- Integrated: `UnrealEditor.exe <project> /Game/Maps/WallDamage -WallGridPIE
  -ExecCmds="t.IdleWhenNotForeground 0,Slate.bAllowThrottling 0,py <repo>/Tools/CheckWallGrid.py"`.
  This test opts in only its transient PIE facing and uses intact steel backing.
- Retain `CheckWallDamage.py -WallDamagePIE -WallPerf -WallIncremental` and the
  separate Apartment ballistics/interaction suites; do not rewrite their legacy
  assertions around occupancy counters. `GetOpeningCount/GetDamageRegionCount`
  are legacy region metrics (zero for grid). `GetWorkStats` instead exposes
  `GridCells`, `RemovedCells`, cumulative `BuiltTiles/ConnectivityPasses`, and
  last committed `GridBytes`. GridBytes covers committed occupancy/tile caches,
  not total actor RAM: pending bits, meshes, render/query data and worker scratch
  must be profiled separately before deployment.

**Acceptance: experimental / production pending.** Native kernel and initial PIE
checks passed 192 openings, preserved bridges, reverse traversal, fixed occupancy,
256 air repeats without new work, rejected-update recovery, cross-tile ring
release/gravity/deduplication/expiry, independent hard backing and pending reset.
Native checks independently ray-test render triangles for every hole and cover a
fully removed facing. The active cel-feed capture `WallGridReview.png` was
inspected: no visible internal tile seams; material scale and discrete punctures
remain. Logs/captures under Saved are local evidence, not a durable review archive.

Measured serial-hole checkpoints on the development machine (i9-14900KF,
Windows 11, UE 5.9 Development, active cel feed). Placement matches the legacy
128-shot fixture; generated rims/quantization differ, so this is an observational
comparison, not a controlled hardware certification:

| Backend / holes | Triangles | Worker total / max ms |
| --- | ---: | ---: |
| Legacy 16, rerun | 2,124 | 44.149 / 4.462 |
| Occupancy 16 | 3,478 | 71.141 / 21.253 |
| Legacy 64, rerun | 9,006 | 505.754 / 30.998 |
| Occupancy 64 | 10,100 | 487.628 / 21.253 |
| Legacy 128, rerun | 18,604 | 1,768.658 / 43.807 |
| Occupancy 128 | 18,766 | 1,655.267 / 24.140 |
| Occupancy 192 | 26,762 | 3,507.085 / 36.573 |

At 192, committed grid/tile cache was 1,095,448 bytes and 578 tile builds
cumulative (including 289 first-publication tiles); no booleans, conversions,
failures or unnecessary connectivity passes on these isolated punctures. Editor
frame average/max was 9.358/17.502 ms across 15.597 seconds including delayed
updates. Initial grid setup is more expensive than the low-count legacy path;
no blanket speedup is claimed. Logs: `WallGridPIEFinal.log`,
`WallGridKernel.log`, `WallGridLegacy.log`. Later exact-corner grazing coverage
was added and rechecked separately; these timing observations precede that guard.

- **Passed:** native kernel, editor/game builds, integrated suite and saved-map
  two-layer test (`WallGridLayers.log`, eight rifle paths through independent
  facing/backing). `WallGridBuild.log` verifies the builder leaves legacy map
  bytes unchanged. An initial save-map API error and accidental legacy tag edit
  were corrected; the introduced tags were removed, not legacy assertions.
- **Passed:** unchanged full legacy wall suite, 16/64/128 performance checks,
  Apartment ballistics/hinges with DoorBurst, and interaction tests. Evidence:
  `WallGridLegacy.log`, `WallGridBallistics.log`, `WallGridInteraction.log`.
- **Passed:** saved `/Game/Env/WallDamage` environment validation on WallGrid:
  eight assets, zero errors/reviews. Shared `DA_Ballistics` general validation:
  one asset, zero errors/reviews. Separate surface audit: seven assigned,
  zero review findings, no doors/loose props. Existing dependency art is unchanged.
  Reports: `Saved/AssetValidation.json`, `Saved/SurfaceAudit.json` (overwritten
  on the next run); conclusions are recorded here for the review.
- **Passed:** Win64 Development cook/IoStore stage for WallGrid and WallDamage,
  zero errors and 49 existing vendor-pose/virtual-texture warnings. Package:
  `Builds/WallGridSmoke/Windows`. Repeat the RunUAT recipe below with
  `-map=/Game/Maps/WallGrid+/Game/Maps/WallDamage`,
  `WallGridCook/Windows` as cook output and `WallGridSmoke` as staging directory.
  Launch its Victoria.exe with `/Game/Maps/WallGrid -windowed -ResX=1280 -ResY=720`.
  Runtime changes after cooking require rebuilding the game and restaging the
  latest binary; successful staging alone is not cooked destruction evidence.
- **Passed:** final editor/game rebuild, native automation (including diagonal
  exact-corner and reverse grazing), and integrated PIE recheck after the query
  guard. The latest game binary was restaged with the already cooked assets.
- **Passed:** fresh packaged PCD3D_SM6 startup, responsive Development window,
  WallGrid loaded and entered InProgress with renderer initialization confirmed
  in `WallGridPackaged.log`. No shots were fired for this startup check.
- **Not run:** final packaged live fire (previously deferred); startup smoke does
  not close this item. Remaining map checks: complete manual
  route walk after the clone, target-hardware lighting/shadows/performance,
  audio review, streaming and save/load. NPC-nav/roads/driving are N/A to this
  isolated specimen; new vendor import/license/texture/rig checks are N/A because
  existing art is reused without modification.
Full weapon/load matrix, arbitrary geometry, large maps/concurrent grids, WP
reload, saves, clean-clone restore, packaged live fire, target-hardware captures
and close-range art-owner signoff remain not run. No production acceptance.

#### Tile-local publication and ink mask, 2026-12-29 (supersedes the figures and seam finding above)

- **Correction:** the first prototype wound every grid triangle backwards. Only
  inward faces rendered, so the facing's back face z-fought with the stud as a
  flickering vertical strip. The earlier "no visible internal tile seams" capture
  review was wrong. Winding is fixed and native automation now requires front and
  back faces to point out of the panel. `Builds/WallGridSmoke` has the defect.
- Each tile is now its own render component; only changed tiles are uploaded, in
  one game-thread task with the query swap. `GridTileCells` defaults to 256
  (64 cm, 25 components per 260 cm layer). Connectivity is cached per tile and
  joined across edges, so later passes relabel only changed tiles. Triangle
  totals, the last published query and released gaps behave as before.
- Damaged visuals (both backends) write custom stencil 6,
  `EVictoriaStencilClass::DamagedSurface`. The cel shader inks nothing on them
  and no crease beside them; the kit `M_Outline` ignores them; HUD detection
  skips them. A damaged wall therefore also loses its silhouette ink. Intact
  walls and other objects keep theirs. `Tools/MaskDamageOutlines.py` applies both
  material edits (`-run=pythonscript -AllowCommandletRendering`, not `-nullrhi`).
- Custom depth from a damaged wall can now hide kit outlines of tagged actors
  behind it. Not separately tested with NPCs or vehicles.
- **Passed:** editor/game builds, native automation, integrated and saved-layer
  grid PIE, legacy wall suite, Apartment ballistics (DoorBurst) and door
  interaction, asset validation (wall kit, tuning, cel material, kit outline with
  `vendor`), Win64 cook/stage (0 errors, 49 warnings) and packaged startup.
  Package: `Builds/WallTilesSmoke/Windows`.
- Development-machine serial holes (occupancy 16/64/128/192): worker total
  44/150/281/477 ms, max 19 ms, 22,596 triangles and 896 KB committed cache at
  192. The previous prototype took 3,507 ms total at 192.
- `CheckWallGrid.py -WallGridPIE -WallGridMany` (WallGrid map, nothing saved):
  16 walls / 32 grid layers / 800 tile components, 384 shots, 105,344 triangles,
  8.0 MB committed cache. Editor frame avg/p99/max: intact 8.35/9.02/13.46,
  firing 8.45/11.39/14.25, damaged static 8.44/9.76/47.50 ms. Averages sit at an
  apparent ~120 Hz ceiling, so they show no headroom or GPU cost. One ~47 ms hitch
  appeared in the static window in two runs; cause not identified.
- **Not run:** packaged live fire, close-range lighting review by the owner,
  target hardware/GPU capture, streaming, saves, full weapon matrix. The reported
  "flickering line on the concrete" was not reproduced on the solid concrete
  sample; the fixed plaster strip is the likely source, pending owner confirmation.

#### Bullet marks around holes, 2026-12-29

The owner still saw a dark ring around hits: the bullet-mark decal, not camera
ink. Layers with a penetrating cut now remove their marks; solid cover keeps
them. **Passed:** editor/game builds, native automation, grid PIE (live fire,
holed-layer removal, solid-cover retention), saved layers, legacy wall,
ballistics and door suites, Win64 package. The dark crescent inside a hole is
the shaded wall thickness and is unchanged. Packaged live fire not run.

#### Apartment partitions, 2026-12-29

`/Game/Maps/Apartment` has ten interior partitions rebuilt as wall assemblies
(2 cm drywall faces on the outside of the old wall, a centre softwood stud on
full-height panels of 40 cm or more). The outer shell is tagged
`PerimeterWall`. Convert with `Tools/BuildApartmentWalls.py`; check with
`Tools/CheckApartmentWalls.py -ApartmentWallsPIE`. The separate ApartmentWalls
copy used during development was removed. `CheckBallistics.py` now finds the
divider assembly and expects two drywall faces in its glass-finish calculation
(reduced damage through the divider is 15.79, was 11.58).
Path queries and a capsule occupancy grid match the original map exactly.

- **Passed:** all 20 assemblies cut on both faces, player collision still blocks,
  door interaction suite on the new map, packaged build.
- Asset validation: no errors; six review notes for baseboard-only trim meshes,
  which are intentionally nonblocking like the original baseboards.
- Behaviour change: two thin layers replace 14 cm of solid plaster, so rounds
  cross partitions more easily. Weapon values are unchanged.
- The 32 modified-layer budget covers about 10-16 assemblies being edited at once; older ones freeze (below).
- **Not run:** walked routes, NPC navigation and behaviour, Apartment ballistics
  suite (it targets the original divider), packaged live fire, performance.

#### Breakable electronics and pass-through props, 2026-12-29

In `/Game/Maps/Apartment` the television (part of `SM_Apt_Media`), the
monitor and the PC are `AVictoriaElectronics` with plastic penetration. Screens
crack on the first hit and break at 70 damage (three rifle rounds). Loose items
no longer end a shot. The cracks are generated geometry: no crack art was
imported in the project, and Fab was not searched.

- **Passed:** all three crack, darken, shed glass and break; a round through the
  television and one through a loose item damage a target behind; wall, door and
  ballistics suites; packaged build.
- **Not run:** packaged live fire, sparks (not added), per-object hard cores,
  NPC behaviour, performance.

#### Hit marks on props, posters and objects, 2026-12-29

`VictoriaHitMarks.cpp` marks every visible static surface between a shot's start
and where it stops. Marks are generated flat geometry using project finishes
under `/Game/Gameplay/Surfaces/Marks` (no new textures; Fab not searched), up to
`MaxHitMarks` = 160.

- **Passed (Apartment copy):** four posters, vase, chair, box, figure, kettle,
  swivel chair and washer marked; budget and smudge removal; collision state
  restored; wall, ballistics and door suites.
- Cost: 100 shots across the Apartment averaged 0.24 ms per call, 0.79 ms max.
  The DoorBurst call average rose from about 1.0 to 2.0 ms.
- Limits: marks are flat patches and can overhang sharply curved items; the
  icebox and other fixtures keep their own finish decals; figures or printed
  glass with non-glass materials do not crack.
- **Not run:** packaged live fire, every object individually, GPU cost.

#### Frozen wall layers, 2026-12-29

The 32-layer budget no longer stops new walls taking damage: the least recently
hit idle layer is frozen and keeps its holes until reset or level reload. A grid
layer drops only its pending occupancy copy; boolean-cut layers keep everything.
An earlier variant that also dropped tile caches was rejected: it saved about
14 KB per panel and rebuilt whole panels on waking (50 s total worker time in the
48-wall round-robin). Meshes stay resident, so memory and draw cost grow with the
number of damaged layers in the loaded level. No disk save or persistence across
death, reload or streaming. Bullet marks on props still recycle after 160.

- **Passed:** Apartment copy with four slots (36 layers holed, all still open),
  waking a frozen wall with both holes (one tile rebuilt), and the earlier wall
  suites.
- `CheckWallGrid.py -WallGridMany` now damages 48 walls / 96 layers (64 frozen,
  2,400 tile components, 316,032 triangles, 23.9 MB committed cache): editor
  frame avg/p99/max intact 8.35/9.07/14.24, firing 8.52/11.98/45.98, static
  8.36/9.59/10.00 ms, capped near 120 Hz. Mesh memory and GPU cost not measured.

#### Door bullet holes, 2026-12-29

Doors now have ragged grain-stretched bores that grow when clustered, severed
slivers that drop, free passage through holes, holes on the fallen leaf, no ink
or smudge on a holed leaf, and splinter marks where wood stops a round.

- `CheckBallistics.py` changed: the live-fire check now requires an opening
  through both faces and no smudge (was: two decals at different depths), and
  adds a free-passage check (damage 20.00 through a hole, 15.37 beside it).
- **Passed:** ballistics with DoorBurst (max frame 21-26 ms in three warm runs;
  52-80 ms in the first two runs, likely one-time compilation, not confirmed),
  door interaction, wall and Apartment copy suites, package.
- **Not run:** packaged live fire; visual check of a fallen holed leaf; pistol
  and shotgun door appearance.

#### Columns, audit and weak-round fix, 2026-12-29

The four painted full-height columns merged into `SM_Apt_BuiltIns` (including the
kitchen support) are now hollow drywall with end caps: 28 assemblies in all.
Fixed: a round too weak to cross an untouched grid panel committed it to the
boolean backend, capping it at 128 holes; it now leaves ordinary marks only.

- **Passed:** Apartment copy suite (28/28 assemblies, weak-round check);
  `AuditDestructibles.py` passes the converted Apartment (0 walls, 0 of 3 doors).
- PinecrestMotel and ElmStreet are not converted and were not audited.

**Historical incremental wall optimization, 2026-12-29.** Author: Devin; owner/reviewer
approval pending. Current demo:
`Builds/WallIncrementalSmoke/Windows/Victoria.exe /Game/Maps/WallDamage`.
Only project runtime code, tests, shared wall tuning and documentation change;
existing Fab finishes, source art, jagged size calibration, damage/penetration
values, collision, backing/framing and fragment budgets are retained.

Completed meshes now carry their applied-cut state and bounded released-gap
history. New jobs clone committed geometry, subtract only pending changes and
publish the visual, query, cut state and clearance together. Source conversion/
welding happens once per successful layer lifetime. Render-mesh copying also
runs on the worker; game-thread publication moves that prepared mesh. Prior
geometry remains immutable during a job, including numeric retries/failures.
Reset/source guards still invalidate stale work. `GetWorkStats` exposes actual
jobs, booleans, retries, conversions, failures, last committed triangles and
worker total/maximum milliseconds, reset with damage.

Reproduce in a dedicated WallDamage editor with
`Tools/CheckWallDamage.py -WallDamagePIE -WallPerf -WallIncremental` (flags on the
editor command line, script through ExecCmds as above). Each isolated shot waits
for completion; every hole is independently checked against render triangles
and completed bullet traversal. Benchmark validation is cached/outside update
elapsed time, and a tick separates it from burst-frame sampling.

| Run | Booleans (including retries) | Retries | Source conversions | Triangles | Worker total / max ms |
| --- | --- | --- | --- | --- | --- |
| Previous 16-hole replay baseline | 136 | 0 | 16 | 2,124 | 278.364 / 35.146 |
| Incremental 16 holes | 16 | 0 | 1 | 2,124 | 39.194 / 3.383 |
| Incremental 64 holes | 65 | 1 | 1 | 9,006 | 443.958 / 12.813 |
| Incremental 128 holes | 130 | 2 | 1 | 18,604 | 1,603.482 / 37.194 |

Baseline: `WallIncrementalBaseline16.log`; final: `WallIncrementalVerified.log`.
The previous 64-hole grid also reproduced a boolean-weld stall after 24 completed
holes (`WallIncrementalBaseline.log`), so no successful 64-hole baseline timing
is claimed. Retaining short edges alone did not fix it; bounded same-cutter snap
precision retries let all 64/128 complete. Final grid jobs had zero failures.
The old worker timer excludes the old game-thread render copy; the new timer
includes worker-side copy preparation. These are development-machine observations,
not an isolated target-hardware benchmark or an FPS guarantee.

- **Passed:** final editor/game builds; full wall suite, including failure then
  recovery without marking rejected cuts committed, preserved old holes/released
  gaps, size/jaggedness, both faces, live rifle/pellet/timber/oblique fire, hard
  cover, independent backing/framing, island gravity/deduplication/expiry,
  bounded work/debris and pending-work reset. Final close-up feed inspection:
  `Saved/Screenshots/WindowsEditor/WallBalancedReview00010.png`. The 129th isolated region was
  rejected at capacity without bypassing intact geometry.
- **Passed:** 160-call burst avg/max 0.120/3.493 ms; editor frame avg/max
  8.43/11.28 ms including delayed updates over 3.19 seconds. Old demo windows
  remained open; not production performance acceptance.
- **Passed:** unchanged Apartment `BALLISTICS TEST PASS` and `DOOR TEST PASS`
  in `WallIncrementalBallistics.log` / `WallIncrementalInteraction.log`.
- **Passed:** saved `DA_Ballistics`, general profile, WallDamage map: one asset,
  zero errors/reviews. Restore settings through `BuildWallDamage.py
  -WallDamageTuning`, including the new 128-region allowance. Original mesh/finish
  validation and provenance are unchanged; no new art/rig/animation work (N/A).
- **Passed:** fresh Win64 Development cook/IoStore stage with zero errors and
  49 vendor-pose/virtual-texture warnings. Use the RunUAT invocation below with
  `WallIncrementalCook/Windows` and `WallIncrementalSmoke`. Older packages remain.
- **Not implemented:** internal tiling or aggressive geometry simplification.
  The measured incremental pass supports the higher specimen capacity without
  those changes; complex/high-triangle or very large walls need profiling before
  extending this conclusion. Regions are still bounded, not unlimited holes.
- **Not run:** new-package startup/live fire (live fire previously deferred),
  full weapon/material matrix, WP reload, clean-clone restoration, motel package
  acceptance and target-hardware profiling. No Pinecrest-wide retrofit or
  persistent/structural destruction is claimed.

**Historical middle-size calibration, 2026-12-29.** Author: Devin; owner/reviewer approval
pending. Requested 35–40% of the earlier large-hole size is calibrated as
**37.5% linear width**, not area: effective base radii are 6/3.375/2.625 cm
for plaster/timber/masonry. Initial plaster punctures are 2.4× the previous
small-puncture release. Shared weapon energy, penetration costs, depth limits,
backing/framing independence and debris budgets are unchanged. No new art or
vendor changes; regeneration updates only the existing wall tuning asset.

- **Passed:** baseline physical-radius regression rejects the previous build
  (0.893 cm measured rim maximum, `WallBalancedBaseline.log`). Final full
  `WallBalancedVerified.log` reaches `WALL DAMAGE TEST PASS`, including geometric
  puncture size, all three 35–40% profile calibrations, jagged rims, separated
  punctures/retained bridges, air shots, growth/budget rejection, independent
  backing, target damage, hard cover, rifle/pellet/timber/oblique cases, burst,
  reset, detached-centre gravity, no duplicate release and expiry.
- Ring/spacing specimens scale to the new dimensions, without removing their
  assertions or increasing detached-piece bounds. The larger test exposed a
  failed/open boolean result. Disabling edge simplification did not fix it;
  rim phase is now deterministically seeded per entry rather than using shared
  angular spokes. This keeps growth stable and the final ring test passes.
  Failed/open/over-budget results still retain the previous mesh and cover.
  The final burst still logs conservative geometry rejections; this is not a
  claim of arbitrary-mesh boolean robustness or warning-free operation.
- **Passed:** final editor/game builds, saved tuning validation (one asset,
  zero errors/reviews), and close-up feed inspection in
  `Saved/Screenshots/WindowsEditor/WallBalancedReview00002.png`.
- **Passed:** unchanged Apartment ballistics/door/hinge/burst assertions,
  `BALLISTICS TEST PASS` in `WallBalancedDoors.log`. Dedicated interaction
  suite was not rerun because interaction code/assets are unchanged.
- **Passed:** fresh Win64 Development cook/IoStore stage, zero errors and
  49 vendor-pose/virtual-texture warnings. Current package:
  `Builds/WallBalancedSmoke/Windows/Victoria.exe /Game/Maps/WallDamage`.
  Restore with `BuildWallDamage.py -WallDamageTuning`; package using the RunUAT
  invocation below with `WallBalancedCook/Windows` and `WallBalancedSmoke`.
  Previous packages remain unchanged. New-package firing is not verified.
- **Not run:** new-package startup/live fire (live fire previously user-deferred),
  full weapon/material matrix, WP reload, persistent damage, clean-clone restore,
  motel retrofit or target-hardware certification. Owner appearance approval
  remains pending; a numerical width target is not visual approval.

**Historical restrained puncture/island revision, 2026-12-29.** Author: Devin; owner/reviewer
approval pending. The user's reference changes the earlier broad-erosion target:
spaced impacts retain smaller separate holes and unhit bridges, while genuinely
severed small facing centres fall. Previous broad-cavity tests below are historical,
not the current appearance contract. Same specimen and Fab finishes; only project
code/tests/tuning/docs change. No new sourced art, vendor edits, rigs or animations.

- **Passed:** the new spaced-puncture regression fails the previous build
  (`WallPuncturesBaseline.log`); revised full wall suite passes
  (`WallPuncturesVerified.log`). It checks jagged rims, air-only shots, independent
  layers, small separate holes/retained bridges, modest growth at capacity,
  rejection of an over-budget update without changing mesh/query, through-hole
  target damage, hard-cover crater floors, live rifle, pellets, timber/oblique
  fire, sustained fire and pending-work reset.
- **Passed:** partly cut ring remains connected; completing cuts releases its
  small centre, clears only the facing query, keeps steel backing intact,
  produces physics-only actual-mesh debris that falls, never releases it twice
  after another snapshot, and expires without restoring removed cover.
- **Passed:** close-up feed inspection of the restrained punctures:
  `Saved/Screenshots/WindowsEditor/WallPuncturesReview00000.png`.
- **Review:** two expected twelve-triangle-budget rejection warnings plus one
  intermediate overlapping-ring boolean rejection. Previous mesh/cover was
  retained, a later valid snapshot completed the ring, and all assertions passed;
  not claimed warning-free geometry processing.
- **Passed:** final editor and Win64 Development builds, including source
  physical-material inheritance on falling bodies, followed by the full wall
  rerun above. `WallPuncturesDoors.log` reached `BALLISTICS TEST PASS` with
  unchanged Apartment door/hinge/burst assertions. Dedicated interaction suite
  was **not rerun**; no door interaction code or assets changed.
- **Passed:** saved `DA_Ballistics`, `general` profile with WallDamage map:
  one asset, zero errors/reviews. Meshes/finishes are unchanged and retain prior
  validation/provenance; this scan is not a runtime-fragment validation substitute.
- **Passed:** fresh Win64 Development cook/IoStore stage, zero cook errors and
  49 vendor-pose/virtual-texture warnings. Current package is
  `Builds/WallPuncturesSmoke/Windows/Victoria.exe /Game/Maps/WallDamage`, built
  with the RunUAT flags below using `WallPuncturesCook/Windows` and staging
  directory `WallPuncturesSmoke`. Previous demo packages are retained unchanged.
  New-package startup/firing are **not run**; build success is not a smoke pass.
- Functional burst: 160 calls avg/max 0.176/4.208 ms, delayed editor frame
  avg/max 12.35/36.06 ms over 3.35 seconds. Cook/old-demo activity was concurrent;
  this is not an isolated performance comparison or target-hardware acceptance.
- **Not run:** packaged live fire remains user-deferred, full art/material/load/
  weapon matrix, larger piece shedding, hollow masonry, WP unload/reload, paused
  in-flight teardown, clean-clone restoration and target-hardware certification.
  No structural collapse, framing release or Pinecrest retrofit is accepted.

**Historical jagged-rim follow-up, 2026-12-29.** Author: Devin; owner/reviewer approval
pending. Then-current wall demo: `Builds/WallJaggedSmoke/Windows/Victoria.exe
/Game/Maps/WallDamage`. The older WallErosionSmoke package remains unchanged.

- **Passed:** new geometric rim-variation regression (the previous regular
  cutter failed it), full `WALL DAMAGE TEST PASS` in `WallJaggedVerified.log`,
  editor and Win64 Development game builds. Coverage includes stable air-only
  shots, growing/combined regions, intact cover, both faces, oblique fire,
  backing/stud independence, hard-cover crater floors, limits, cleanup and reset.
  The combining test now targets intact material slightly above the old bridge;
  the jagged outline already removed the old centre-line test point.
- **Passed:** close-up cel-feed inspection of the uneven opening with backing
  and stud retained (`Saved/Screenshots/WindowsEditor/WallJaggedReview00000.png`).
  This is one specimen view, not a full art/material/weapon-matrix approval.
- **Passed:** restaged updated native binary with existing unchanged cooked
  content: RunUAT flags below with `-skipcook -nocleanstage`,
  `WallErosionCook/Windows` and new staging directory `WallJaggedSmoke`. No fresh
  content cook was needed for this C++/test/docs-only change; no saved art,
  physical-material or collision assets were modified, so asset revalidation
  is **N/A**. Door cutter/shared ballistics were untouched; their suites were
  **not rerun** for this narrow wall-shape change.
- Burst: call avg/max 0.175/4.517 ms, delayed editor frame avg/max 13.71/22.54 ms,
  160 calls over 3.33 seconds. Existing demo and packaging activity make this
  unsuitable for an isolated performance comparison or target-hardware pass.
- **Not run:** new-package firing/startup smoke; prior user-deferred packaged
  live-fire check remains pending. Streaming, clean-clone restore, broader
  art/weapon coverage and target-hardware acceptance remain pending below.

**Progressive erosion review, 2026-12-29.** Author: Devin; owner/reviewer approval
pending. Same three-assembly Win64 specimen and existing Fab/source provenance
as below; the stud moved onto the central aim line. No vendor packages or new
weapon/health values changed. The original pinhole behavior failed the new
nearby-hit regression (`WallErosionBaseline.log`). This review supersedes the
perforation-only behavioral/performance claims below.

- **Passed, final saved-source run:** `WallErosionVerified.log`: existing live-gun,
  both-face, oblique, independent backing/stud, hard-cover and health assertions;
  actual removed material between clustered hits, separate regions combining
  without restoring previous holes, traversal through the combined cavity,
  unchanged mesh after air-only shots, growth at region capacity, retained
  geometry/cover after forced triangle-budget failure, shallow concrete floor
  after repeated fire, debris expiry and pending-queue reset.
- **Expected warnings:** two retained-geometry warnings from intentionally
  lowering the result budget to twelve triangles; this is fail-closed evidence,
  not unexplained mesh failures. No other geometry failures in that run.
- **Performance:** 160 calls, call avg/max 0.132/3.578 ms; delayed editor frame
  avg/max 8.41/13.52 ms, 3.19 seconds including settling. i9-14900KF, 1280×720
  dedicated editor, foreground throttling off; not target-hardware certification.
- **Passed:** final editor and Win64 Development game builds after conservative
  polygon-enclosure hardening, which keeps merged regions from healing old edges.
- **Passed:** unchanged Apartment interaction and ballistics/hinge/burst suites:
  `DOOR TEST PASS` in `WallErosionDoor.log`, `BALLISTICS TEST PASS` in
  `WallErosionBallistics.log`. Door delayed frame avg/max 14.22/24.71 ms with
  packaging/game activity; not an isolated performance comparison.
- **Passed:** eight saved specimen assets (`environment`, WallDamage map) and
  one shared chip (`prop`, same map), zero errors/reviews, including surface
  audits. Unchanged Fab finish dependencies retain the reviewed provenance,
  validation and channel dispositions recorded below.
- **Passed:** fresh Win64 cook/IoStore stage to `Builds/WallErosionSmoke/Windows`;
  `/Game/Maps/WallDamage` loads and the first-person feed renders in the packaged
  executable. **Not run / user-deferred:** packaged erosion/live-fire verification.
  User cleared the initial firewall prompt, but desktop input did not reliably
  fire the equipped weapon; user selected leaving that check pending. No cooked
  damage-region update was logged, so map startup/rendering is not counted as
  proof of cooked erosion. Live gun hook and erosion are verified in PIE only.
  Cook had zero errors and 52 warnings (vendor pose assets and virtual-texture
  downscale), not a
  warning-free package. Reproduce with the RunUAT flags below, substituting
  `WallErosionCook/Windows` and `WallErosionSmoke`; the old package is retained.
- **Not run:** clean-clone restore, WP unload/reload, forcibly paused in-flight
  worker teardown, full weapon/load/attachment and material matrix, whole-map
  NPC navigation, art-lead review and target-hardware acceptance. No new rig,
  animation or material/audio assets: those creation checks are **N/A**; existing
  feed appearance and package behavior still require their scoped smoke check.

Decision remains **pending production acceptance**, not a Pinecrest retrofit.

**Historical perforation-only specimen acceptance, 2026-12-29.** The measurements
below predate progressive erosion; they are not current erosion acceptance.
Author: Devin; owner/reviewer
approval pending. Scope: eight `/Game/Env/WallDamage` assets, the WallDamage map
and one shared chip mesh. First-person/arm's-reach Win64 test kit with three
assemblies, not a Pinecrest retrofit. Sources: existing Fab/Megascans Worn
Painted Plaster and Walnut Veneer finishes (source records in
`PinecrestMotel.md` / `PinecrestFinishes.py`), existing Apartment chip geometry,
and project-authored fitted gameplay slabs. No new acquisition/license terms;
prepared layered/collision geometry is the reason for custom functional boxes.
Regenerate with the script above; vendor originals remain unchanged.

| Acceptance check | Result / evidence |
| --- | --- |
| Naming, location, reusable parent, dependencies and staging references | **Passed** saved-content validators: eight environment assets and one shared prop, zero errors/reviews; surface audits included. No temporary download references. |
| Scale, orientation, pivot, sockets, UVs, normals and reimport | **Passed** fitted, unit-scale generated slabs and both-face/oblique geometry tests. **N/A** sockets/third-party geometry reimport: unrigged generated kit. Full art/rebuild-diff review remains **not run**. |
| PBR, compression, resolution, mips and feed appearance | Reused existing 2K Fab finishes; packaged first-person feed spot check **passed**. Full mip-distance/art-lead review **not run**. |
| LODs/Nanite, shadows, streaming and performance | Scoped asset checks **passed**. Burst with delayed cuts: editor frame avg/max **10.43/20.69 ms**, synchronous call avg/max **0.145/4.236 ms**, 160 calls, **3.26 s** including settling. Development PC (i9-14900KF), another packaged game open; not isolated target-hardware performance acceptance. Full shadow/HLOD/streaming profiling **not run**. |
| Physical core, collision, cover, traversal and navigation | **Passed** independent drywall/softwood/hardwood layers, solid same-actor backing and concrete cover; Pawn/Visibility responses unchanged. Visibility intentionally retains the original wall for conservative occlusion, while ballistics explicitly recognizes verified openings. Full NPC navigation and character walkthrough **not run**. |
| Door reach, hardware, latch and two-hinge passage | **Passed** unchanged dedicated Apartment interaction suite: `DOOR TEST PASS` in `WallDamageDoorInteraction.log`. Not a new motel-wide certification. |
| Door burst, panel/single-hinge survival, holes, fragments and hard cover | **Passed** original `CheckBallistics.py -BallisticsPIE -DoorBurst`: `BALLISTICS TEST PASS` in `WallDamageBallisticsFinal.log`; assertions/hinge interaction code unchanged. Earlier pins failure retained in motel history. |
| Wall openings, overlap, backing, hard cover, bounds, cleanup and reset | **Passed** final `CheckWallDamage.py`: real gun hook, both faces, adjacent solid material, repeated/oblique shots, pellet mode, independent backing/framing, actual geometry and through-opening health damage, burst caps, async drain, debris expiry and reset; `WALL DAMAGE TEST PASS` in `WallDamageCheckFinal.log`. |
| Mass, friction, restitution, rest, impact, fracture and cleanup | **Passed** small simulated, PhysicsOnly fragments and bounded expiry. No recursive fracture or player-blocking debris. Detailed rest/friction calibration **not run**. |
| Footsteps, operation, impact/break audio or silence | Reuses kit shot/impact sounds; fragments intentionally have no independent impact audio. Material-wide audio/footstep review **not run**. |
| Feature rig, animation, input, damage and packaged smoke | **N/A** new rigs/animations: none changed. **Passed** live Colt input, shared-health target and fresh editor/game builds. Cook/IoStore stage plus packaged live fire **passed**: `WallDamagePackaged.log` records completed cuts on both facing and Backing. Remaining weapon/attachment matrix **not run**. |
| Streaming, persistence, restoration and distribution | Loaded-actor reset **passed**; save-game persistence intentionally unsupported. WP unload/reload and clean-clone restoration **not run**. Legal attribution file verified staged. Separate packaged motel smoke **not run**. |

Dependency validation also covered 15 `/Game/Env/Pinecrest/Finishes` assets
and the three textures in each of `Worn_Painted_Plaster_Wall_tlomdhrqx` and
`Walnut_Veneer_tfdoebqc` under `/Game/Fab/Megascans/Surfaces`: zero errors.
The two `_B` channel reviews are accounted for: both are base color, sRGB
true with `TC_DEFAULT`; both normal maps are linear `TC_NORMALMAP`, and both
ORM maps are linear `TC_MASKS` (`WallFinishReview.log`). Use the `general`
profile for these dependency folders and `vendor` for the two Fab folders.
The automatic review status is not silently waived or reported as no findings.

Cook/stage reproduction: `RunUAT.bat BuildCookRun -project=<absolute .uproject>
-platform=Win64 -clientconfig=Development -skipbuild -nocompileeditor -cook
-map=/Game/Maps/WallDamage -CookOutputDir=<repo>/Builds/WallDamageCook/Windows
-stage -pak -iostore -stagingdirectory=<repo>/Builds/WallDamageSmoke -unattended`.
The custom cook directory must end in `Windows` so staging finds the manifest;
the earlier parent-only attempt cooked successfully but failed staging.
Launch `Builds/WallDamageSmoke/Windows/Victoria.exe /Game/Maps/WallDamage
-LogCmds="LogVictoriaWallDamage Verbose"` to repeat the cooked cut check.

**Decision: pending production acceptance.** No owner exceptions. The initial
sample/behavior is verified, not every wall or weapon. Cook reported zero errors
and 49 warnings concerning vendor pose assets and virtual-texture downscale
settings; these remain project-wide review items, not a warning-free package.
The packaged smoke is not a complete packaged test matrix. Transient logs named
above support the durable counts/results here; earlier Python API failures are
not passing evidence.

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

#### Apartment clutter, 2026-12-29

Ten merged scenery meshes are tagged `VictoriaClutter` (a shot removes the
touching parts it hits) and 60 loose items gained fragments: large ones take two
rifle rounds, small ones one; the chair and swivel chair are `Sturdy`. Passed:
dinner spread, coffee mess, PC meal and a loose can break in the Apartment
suite. Not run: every item, pistol/shotgun, packaged live fire, frame cost of
repeated clutter rebuilds (mesh conversion is on the game thread).

#### Clustered hits, 2026-12-29

A hit beside existing damage now tears wider in every wall material
(`ClusterGrowth` .5 per neighbouring hit, capped by `ClusterMaxScale` 1.9 and
each material's maximum radius; legacy `GrowthArea` raised to .4/.16/.25). A
round that receives an exit through masonry now cuts a through-hole; current
ammunition still stops at concrete and brick. A future penetrating round needs
its own resistance/ammunition tuning.

- **Passed:** clustered hit area about 2.2 times a lone hit for timber, concrete
  crater and simulated piercing concrete (temporary resistance, restored);
  drywall cells 1.6 times; wall suites.
- Test changes: detached-centre rings widened/swept for the larger holes; burst
  opening bound now counts released pieces.
