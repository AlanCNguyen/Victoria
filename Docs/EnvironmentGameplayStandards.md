# Environment Gameplay Standards

Map Standards section 7 applies these rules to all Victoria maps, including
new imports, modular kits and generated assets. The Apartment is the reference
playtest. Do not add a map-name check, level Blueprint or per-map weapon hook.

## Author once, reuse across maps

1. Decide what the player can move, operate, shoot through or break before
   combining meshes. Keep the frame, moving leaf, wall, window and loose
   contents separate. Do not bake interactive objects into scenery.
2. Set **Phys Material** on the master material. Material instances inherit it
   unless they override it. A new finish is not classified by its visual color.
   Use a local instance or component override instead of modifying Fab assets.
3. For composite meshes, set **Simple Collision Physical Material** in the
   Static Mesh Editor to the core: painted timber is wood, not paint. Set
   **Phys Material Override** on a component for an exceptional placement.
   Preserve these properties through reimports and geometry rebuilds.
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
  not the movement collider. Enable Allow CPU Access on the playable leaf
  for cooked builds (`Tools/EnableDoorCuts.py` upgrades the Apartment hardware).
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
  both faces along the bullet path; the cuts travel with the leaf. Keep
  the original collider for movement, interaction and penetration costs.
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

## Objects and impacts

- Fixed counters, load-bearing furniture and fixtures stay static. Fit
  collision to usable surfaces and recesses. Use `AVictoriaImpactSurface`
  for material-specific marks on fixtures. Marks do not alter collision.
- Place each independently knockable item as `AVictoriaLooseProp`. Set its
  Visual mesh, center its bounds on the Body box, fit the box to the object,
  set MassKg and place just above support, not intersecting other objects.
  The Body owns collision and simulation; the Visual has no collision.
  The body starts asleep, blocks Camera, overlaps the player and does not
  affect navigation. Loose props stop shots rather than acting as partitions.
- Leave FragmentMesh empty for sturdy props. For fragile props set a chip
  mesh, matching finish, break sound, Durability and BreakSpeed (zero disables
  impact breakage). Gun damage and hard impacts can break these items.
  Fragments collide only with static surfaces and expire after 6-9 seconds.
  Do not simulate whole rooms or give small debris player-blocking collision.

## Import and quality pass

Start with [Asset Creation Standards](AssetCreationStandards.md). Use
`Tools\ValidateAssets.bat` with `environment` for fixed architecture and
`prop` for loose items. Both include the surface audit. Supply a map to
check placed actors as well as art, and attach the result to the
[acceptance record](AssetAcceptance.md).

Run `Tools/AuditSurfaces.py` in the editor with the target level loaded.
For a different content folder use the Unreal Python console:

```python
import runpy, unreal
from pathlib import Path
audit = runpy.run_path(str(Path(unreal.Paths.project_dir()) / 'Tools/AuditSurfaces.py'))['audit']
audit('/Game/MyEnvironment')
```

For a commandlet, use `-run=pythonscript -script="<absolute path>/Tools/AuditSurfaces.py"
-SurfaceRoot=/Game/MyEnvironment -SurfaceMap=/Game/Maps/MyMap`. The scan
reads a folder and the **loaded** level actors. Pin World Partition cells
before interactive checks. Review `Saved/SurfaceAudit.json`; suggestions
are hints, not automatic edits. Resolve missing assignments on gameplay
surfaces and document decorative, noncolliding and unused exceptions.

Run `Tools/InstallSurfaces.py` only to create missing library assets or
restore reviewed Apartment assignments. It does not classify arbitrary
imports. After kit reinstall follow [weapon installation](WeaponProfiles.md#installation)
and [door installation](ApartmentAssets.md#rebuilding-and-testing-doors).

Quality pass: run `Tools/CheckBallistics.py` and `Tools/CheckDoorInteraction.py`
in separate dedicated Apartment editor sessions with `-BallisticsPIE` and
`-DoorPIE`, respectively. In each new level, test both sides of each new
assembly, stop vs reduced damage behind cover, decals, door clearance and
interaction after failure, prop stability, knock-over, fracture and debris
expiry. Record the tested map, exceptions and results. A passing folder
scan alone does not verify collision geometry or player reach.
