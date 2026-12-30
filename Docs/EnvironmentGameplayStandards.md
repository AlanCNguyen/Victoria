# Environment Gameplay Standards

Map Standards section 7 applies these rules to all Victoria maps, including
new imports, modular kits and generated assets. The Apartment is the reference
playtest. Do not add a map-name check, level Blueprint or per-map weapon hook.

## Author once, reuse across maps

1. Decide what the player can move, operate, shoot through or break before
   combining meshes. Keep the frame, moving leaf, wall, window and loose
   contents separate. Do not bake interactive objects into scenery.
2. Classify each finish with a physical material on the master material;
   instances inherit it unless they override it. A new finish is not
   classified by its visual color. For surface types, use a local instance
   or component override instead of modifying Fab assets. Other permitted
   vendor changes are in Map Standards §8.
3. A composite mesh takes its collision physical material from the core:
   painted timber is wood, not paint. Preserve these properties through
   reimports and geometry rebuilds. Editor steps: the `map-work` skill.
4. Give each penetrable layer its own component with closed, thickness-correct
   collision. It must block Camera (kit bullets). Check Pawn, Visibility,
   interaction and navigation separately. Fit collision around openings; a
   hull across a doorway or a single box spanning multiple walls is incorrect.
   Use the project's existing Nanite and texture budgets.

## Shared library

Use `/Game/Gameplay/Surfaces/PhysicalMaterials/PM_<name>`. The engine surface
slots below are serialized; never renumber them. Custom physical materials
with the same **Surface Type** share the same response.

| Slots | Names in slot order | Default gameplay |
| --- | --- | --- |
| 10-11 | Drywall, Plaster | Light interior partitions |
| 12-13 | WoodSoft, WoodHard | Timber, furniture, ordinary doors |
| 14-15 | Glass, MetalThin | Low resistance glass, high resistance sheet |
| 16-18 | Steel, Concrete, Brick | Hard cover |
| 19-21 | Ceramic, Plastic, Fabric | Finish-dependent penetration |
| 22-23 | Flesh, Solid | Stop; character damage is handled separately |

`DA_SurfaceProperties` sets resistance per cm. Zero and absent rows stop
the shot. `DA_Ballistics` references that table and controls budgets,
environmental damage, layer cap, exit cost, latch/hinge health and
fallen-leaf lifetime. These are gameplay values, not changes to character
health tuning. The shared world subsystem loads them in every game world.

Resolution for static meshes: `Bulletproof` first, then legacy `BulletGlass`,
`BulletWood`, `BulletDrywall` actor/component tags, then component override,
mesh core, and the effective finish. A multi-slot mesh needs a valid complex
collision face near the hit; otherwise split it or use a core. Untyped
legacy meshes named Steel/Metal stop, Glass passes, ordinary doors use
WoodHard, and Drywall uses Drywall. Other unknowns stop. Do not rely on
filenames for new assets. A PM does not create an interaction, fracture,
sound, simulated body or opening in the geometry.

## Electronics and loose items

- A fixed screen or glass-fronted appliance that should break uses
  `AVictoriaElectronics` (screen rectangle, powered slots, durability, shared
  chip budget) with a penetrable physical material such as `PM_Plastic` on the
  component. The first hit darkens its picture or lights and cracks the glass at
  the point of impact; enough damage breaks the whole face. Cracks, crack count
  and debris stay bounded; state resets with the level.
- Electronics do not use up the penetration layer cap. Dense parts that should
  stop rounds need their own hard-cover collider.
- Loose items let a round continue when their material has a resistance, paying
  for at most 4 cm (they are mostly hollow). Untyped loose items count as
  plastic; Solid, Steel, Concrete and other zero rows still stop rounds.

## Hit marks on props, posters and objects

- Every visible static surface a bullet reaches shows damage on that surface:
  screens and glass crack, paper and posters tear, wood splinters, metal, plastic
  and ceramic punch with their own rim, masonry chips. The finish's physical
  material picks the look; penetration still follows the core. Electronics
  screens use their crack stages. A new prop, poster or appliance needs correct
  finish materials and, where screened, `AVictoriaElectronics`; it needs no
  per-object script.
- Place the mark on the rendered surface, not the collision box, including
  noncolliding set dressing and flat sheets. Marks ride with moving items, mark
  an exit only when the round passed through, never add collision or navigation,
  and replace the kit's smudge decal.
- Damage-ready walls, doors, characters, the shooter's equipment and fixtures
  with their own finish decal keep their own feedback. Tag an actor
  `NoHitMarks` to record a deliberate exception.
- Keep the world-wide mark budget (`DA_Ballistics` `MaxHitMarks`), recycling the
  oldest. Check mark placement through the camera feed on a poster, a curved
  item, furniture and an appliance, and measure shot cost in a furnished map.

## Destructible interior walls and doors

Required for every new or revised map.

- Every interior wall, partition, column and boxed-in support takes damage that
  matches its construction: drywall or plaster opens through; timber splinters;
  masonry and concrete chip and stay solid cover. Painted columns and supports
  are hollow drywall unless the map records them as structural timber or
  masonry. Marks alone on an otherwise inert wall do not satisfy this.
- A wall merged into a furniture or fixture model is still a wall: split it out
  into a damage-ready assembly. Do not leave it Solid because of where it is
  modelled.
- Every playable door is destructible: CPU-readable leaf geometry and a
  penetrable core, holes, hinge and latch damage (see Doors and passages). Hard
  cover doors are tagged `Bulletproof` with a recorded reason.
- Exceptions are explicit actor tags: `PerimeterWall` for the outer shell and
  `SolidStructure` for anything else, with the reason in the map review.
- Run `Tools/AuditDestructibles.py -DestructibleMap=<map>` and resolve every
  failure. The audit must load every placed actor, including all World Partition
  cells; a partial load is a failure, never a pass. It checks:
  - walls and doors as above;
  - low objects: thin, long barriers under 240 cm are listed for review; confirm
    each is destructible or is furniture, and shoot low walls;
  - objects, props and posters: finishes without a physical material are allowed
    and take a generic mark; they are reported for information only;
  - clutter: loose items break or are tagged `Sturdy` (furniture);
  - screens: televisions, monitors and computers are configured
    `AVictoriaElectronics`, or tagged `NoScreen` with a reason. Name matching
    cannot find an oddly named screen, so check screens by eye too.
- Characters are covered by the health standard. Actors spawned during play are
  not in the saved map; test their spawners' assets separately.
## Destructible clutter

- Small clutter is destructible wherever possible. A loose item breaks when shot
  (fragment mesh, low durability, no drop breakage unless it is fragile).
  Furniture that only moves is tagged `Sturdy`.
- Clutter merged into one scenery mesh is tagged `VictoriaClutter` with
  CPU-readable geometry: a shot removes the touching parts it hit as one item and
  sheds short-lived pieces within the shared chip budget. Nothing may be left
  floating. The audit cannot find untagged merged clutter; check by shooting.
- Cloth and other soft dressing keeps marks only.

## Doors and passages

- Place one `/Game/Blueprints/BP_Door` or child per moving leaf. Keep the
  frame static and nonblocking across the opening. A decorative door must
  not suggest a usable route; record the exception in the map review.
- Use local X for thickness, Y for width, Z up. Put the pivot at the jamb,
  size the interaction child to the leaf, set OpenAngle for clearance, and
  keep the hardware nonblocking. Set a suitable handle type and align
  `HandlePivot`, `Handle` and `PushSurface`. For reusable art use sockets.
  See [door setup and rebuild](ApartmentAssets.md#setting-up-another-hinged-door).
- Assign the same core to the source **and** any swapped animated leaf.
  Ordinary doors must release with F in reach, push open with movement
  and close from both sides. A broken latch releases the leaf; only destroying
  two distinct hinges drops it. Penetrating panel shots cut the render mesh,
  not the movement collider. Panel cuts must work in cooked builds; the
  current mechanism is Allow CPU Access on the playable leaf
  (`Tools/EnableDoorCuts.py` upgrades the Apartment hardware).
  Hard cover and `Bulletproof` doors remain operable but resist shot
  destruction. Verify no ghost interaction,
  collision or blocked passage after failure. Debris is temporary.
- `UVictoriaDoorHandleComponent` mounts upper, middle and lower pins at
  90%, 50% and 10% of leaf height. Anchor them to the stationary frame,
  not the rotating `Hinge` or `DoorMesh`. The plates and pins block only Camera
  traces so seam hits from either side count without obstructing movement.
  A broken pin falls and exposes a dark plate. Repeated hits on that plate
  do not count as another break. Check the fit on both sides after a mesh swap.
- Use the shared `UVictoriaDoorDamage` implementation for every playable
  door. No panel health pool. `WoodSoft` and `WoodHard` panel hits shed
  short-lived chips that never block pawns or traces. Penetration opens
  both faces along the bullet path; the cuts travel with the leaf, including a
  fallen one. Bores are ragged and longer along the grain; nearby hits grow and
  merge them within a bounded size, and severed slivers drop out. Keep the
  original collider for movement and interaction. A round whose line passes
  through existing holes in both faces costs no penetration; beside them the
  leaf keeps its normal cost. A holed leaf drops camera ink and bullet-mark
  smudges; a round stopped by wood leaves a splintered mark. No bore may become
  a walkable gap. Test free passage and intact wood beside it.
- Keep gameplay immediate and visual cuts asynchronous. Batch simultaneous
  hits per leaf, trim only nearby faces and never run a whole-door mesh
  difference per pellet. Current limits per door: 24 active chips for
  0.8 s each and 128 panel penetration requests for geometry. Further hits
  retain impact marks, penetration and hardware damage.
- Check the highest-detail door under sustained fire, including a tight
  cluster, before accepting a new kit. Add `-DoorBurst` to the Apartment
  `-BallisticsPIE` check for the 24-shot entry-door benchmark. Compare
  `DOOR BURST` timings on the same machine; inspect the actual new leaf
  in its map as well. Confirm chips, visibility through holes, latch
  release and continued operation after one hinge breaks.

## Localized wall damage

- Small-arms damage is local. No load-bearing failure, collapse, chain reactions,
  whole-wall simulation or automatic player-sized breaches. Walls have no global
  destruction health pool. Hard cover does not become penetrable from repeated hits.
- Opt in prepared wall layers to the shared wall-damage component. Keep facing,
  backing and framing independent, with closed, thickness-correct collision and
  explicit physical cores. Removing a facing never removes another component.
  Unknown materials and Bulletproof overrides remain conservative solid cover.
- Penetrating hits may open both rendered faces of supported soft wall layers.
  Stopped rounds leave surface impact feedback and small fragments, not a false
  through-hole. Concentrated hits on remaining material must progressively enlarge
  local damage as clusters of small punctures/chips, exposing independent backing
  and framing. Spaced shots must preserve unhit bridges, not replace their cluster
  with a large enclosing circular cut. Overlapping punctures may connect naturally.
  A hit beside existing damage tears out noticeably more than a lone hit, in every
  wall material (drywall, timber, concrete and brick), bounded by shared tuning.
  Whether a round penetrates is set by its ammunition and the surface, separately
  from this growth: a round that does pass through masonry cuts a real hole.
  Empty-air shots must not erode material elsewhere. Timber splintering
  and shallow masonry spalling must remain distinct from soft-facing removal.
  Openings need material-appropriate broken edges, not uniformly bored circles.
  Edge variation must stay stable as a region grows; combining regions must not
  restore previously removed edges or disagree with the completed bullet query.
- Retain the original Pawn, interaction, Visibility and navigation collision for
  bullet-sized damage. Visibility remains conservative for autofocus/detection;
  a rendered pinhole does not grant a new AI sightline or walkable route. Camera
  collision still supplies the kit's first hit; shared ballistic continuation
  may bypass only a completed, geometrically verified opening in that component,
  without charging material resistance or exit cost for air. Never ignore the
  actor or its other layers. Door cuts retain their existing penetration policy.
- Process bounded local cuts off the game thread, with world-wide concurrency,
  modified-layer, fragment and source-mesh limits in shared tuning. The
  modified-layer limit counts layers being edited: when it is full, freeze the
  least recently hit idle layer instead of refusing new damage. A frozen layer
  keeps its visible holes and matching bullet queries, resumes editing on its
  next hit without losing or rebuilding committed geometry, and lasts until reset
  or unload. Test more damaged layers than slots, waking one, and the draw cost
  as retained layers accumulate. Keep queue,
  damage regions, radius/depth, result triangles and fragments bounded per
  layer/assembly as well. Reaching the region-count limit must not freeze growth
  inside existing regions; combine/reuse compatible damage within local bounds.
  New isolated regions may fall back to ordinary feedback at capacity. Invalid
  geometry or a triangle-budget failure must retain the previous visible mesh
  and its matching bullet-query snapshot, never invent missing cover. Incremental
  updates must start from immutable committed geometry, apply only pending changes
  and preserve old openings/released gaps after later cuts, failures and debris
  expiry. Publish geometry, applied-cut state and clearance metadata together;
  stale/reset jobs must not mutate the cache. Bound numeric retries and retained
  clearance history. Instrument actual cut/retry/conversion counts, worker time,
  failures and output triangles before raising capacity; validate removed material
  at the higher limit, not only queued requests or a faster synchronous shot call.
- A fixed-resolution occupancy backend may replace per-shot region history on
  explicitly prepared layers. Declare supported shapes/materials, resolution,
  minimum features, source/UV contract and fallback before opting in. Bound cells,
  tile/cache count, temporary memory, output geometry and worker concurrency; no
  promise of literally infinite geometry or unrestricted imported-wall support.
  Store remaining material, not lifetime shot records. Repeated empty hits must
  not grow storage or rebuild unrelated tiles. Remove a cell conservatively only
  when the represented cut covers it; never silently dilate damage, heal holes or
  change resolution to obtain a pass. Quantization may retain sub-cell material.
- Occupancy tile seams are implementation details, not supports or new cover.
  Determine facing connectivity across all tile boundaries before releasing small
  islands. Publish one consistent completed occupancy/render/query state, retain
  the previous state after rejection, and keep newly detached gaps after future
  updates and fragment expiry. Grazing, boundary and reverse queries must be
  conservative. Render-only surface patches need not be boolean-ready solids;
  validate their geometry separately and never feed them into legacy solid-mesh
  boolean/connectivity code. Report whole-panel assembly/upload/connectivity costs
  as well as dirty-tile work. Prove behaviour beyond the old region ceiling with
  actual visible openings, bounded memory and checks of untouched bridges.
- Publish only changed tiles, atomically with the matching query. Generated
  geometry must have outward-facing front and back surfaces; test winding, not
  just ray hits, which pass on inverted faces.
- Bullet-mark decals are removed from a wall layer once it takes a penetrating
  cut, including neighbouring decals attached to that layer; the hole is the
  feedback. Layers with no through-cut (solid cover, craters) keep their marks.
- Damaged wall visuals carry custom stencil 6 and receive no camera ink or kit
  outline. Do not reuse that value for detection, and check intact walls and
  foreground objects keep their lines. Inspect damaged walls through the live
  feed with framing and backing present to catch z-fighting.
- Small facing islands fully separated by actual cuts must not float. Use mesh
  connectivity, not damage-region bounds, to distinguish detached material from
  a still-connected bridge. Shed only bounded thin soft-facing pieces; preserve
  the supported panel boundary, framing and hard cores. Larger or unsupported
  detachments require separate acceptance, not structural collapse by accident.
  Remove accepted islands from the same mesh/query snapshot and use their actual
  material-preserving geometry for temporary falling debris. Never remove intact
  backing with them. Deduplicate release across rebuilt snapshots and obey shared
  world/assembly debris limits; at capacity shed visuals without adding bodies.
- Fragments match the affected finish/core, simulate against static world only,
  never block players or bullet/visibility queries, and expire. Do not fracture
  fragments recursively. Preserve original art, material slots and CPU-readable
  cooked mesh data in project-owned variants; Nanite source rendering does not
  imply runtime dynamic-mesh rendering is Nanite.
- Initial damage lifetime is the loaded actor: reset on EndPlay, stream-out,
  level restart or explicit reset. Streaming reload and save/load do not promise
  persistent wall damage. Any persistent destruction requires a separate save
  contract and regression coverage before being advertised.
- Verify modest rim growth under concentrated fire, preserved bridges between
  spaced punctures, overlapping-puncture traversal and adjacent intact cover,
  growth at region capacity, bounded nonpenetrating crater depth and geometry
  budget rejection. Test a partly cut ring retaining its centre, a completed ring
  releasing a small island under gravity, unchanged backing, no repeated release,
  nonblocking debris limits/expiry and reset during pending work.
  A cut counter or impact decal alone is not evidence of progressive erosion.
  Verify entry/exit geometry, oblique and reverse hits, repeated hits, independent
  backing/framing, hard-cover exceptions, unchanged Pawn/Visibility collision,
  through-opening projectile damage, queue saturation, simultaneous walls,
  cleanup/reset and source teardown during pending work. Compare sustained-fire
  call and delayed-update frame times on the same hardware. Require a game-target
  build and cooked smoke check; report missing coverage, not just folder scans.

## Objects and impacts

- Fixed counters, load-bearing furniture and fixtures stay static. Fit
  collision to usable surfaces and recesses. Use `AVictoriaImpactSurface`
  for material-specific marks on fixtures. Marks do not alter collision.
- Place each independently knockable item as `AVictoriaLooseProp`, fitted
  and resting just above support, not intersecting other objects.
  The Body owns collision and simulation; the Visual has no collision.
  The body starts asleep, blocks Camera, overlaps the player and does not
  affect navigation. Loose props stop shots rather than acting as partitions.
- Sturdy props have no FragmentMesh. Gun damage and hard impacts can break
  fragile ones. Fragments collide only with static surfaces and expire after
  6-9 seconds. Do not simulate whole rooms or give small debris
  player-blocking collision. Setup steps: the `map-work` skill.
## Import and quality pass

Start with [Asset Creation Standards](AssetCreationStandards.md). Validate
fixed architecture with the `environment` profile and loose items with `prop`;
both include the surface audit. Supply a map to check placed actors as well as
art, and attach the result to the [acceptance record](AssetAcceptance.md).
Review the audit: resolve missing assignments on gameplay surfaces and document
decorative, noncolliding and unused exceptions. `Tools/InstallSurfaces.py` only
creates missing library assets or restores reviewed Apartment assignments.
Commands and setup are in the `map-work` skill.

Quality pass: run the ballistics and door interaction checks. In each new level,
test both sides of each new assembly, stop vs reduced damage behind cover,
decals, door clearance and interaction after failure, prop stability,
knock-over, fracture and debris expiry. Record the tested map, exceptions and
results. A passing folder scan alone does not verify collision geometry or
player reach.
