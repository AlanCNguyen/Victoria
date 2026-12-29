---
name: map-work
description: Use before creating or changing a map, environment import, mesh generator, surface material assignment or loose prop.
---

# Map and environment work

The rules and pass criteria are in `Docs/MapStandards.md` and `Docs/EnvironmentGameplayStandards.md`. Read both first. This skill holds the how-to.

## Order of work
1. Read both standards.
2. Make the change.
3. Run the audit and validation below.
4. Go through "Before calling a map done" in the map standard, and report every check you did not run.

## Localized wall damage

1. Read the localized-wall section of Environment Gameplay Standards. Invoke
   `asset-work`; invoke `weapon-work`, `health-damage` and `doors` when shared
   ballistics changes. Do not broaden this into collapse or traversable breaches.
2. Trace `VictoriaBallistics`, `VictoriaSurfaces` and `VictoriaWallDamage` before
   adding damage hooks. Use the shared component or `VictoriaDamageableWall`,
   never map-name branches, per-weapon copies or per-map event graphs.
3. Inventory actual layers and collision thickness. Opt in only prepared layers;
   author backing/studs separately and keep original vendor art untouched.
   Prepare project-owned CPU-readable sources and preserve material slots.
4. Use `Tools/BuildWallDamage.py` for the reproducible test assembly and
   `Tools/CheckWallDamage.py -WallDamagePIE` in a dedicated editor on
   `/Game/Maps/WallDamage`. Read the script before running it; it ends its own
   session. Run the existing Apartment ballistics/door suites separately.
5. Test intact material, verified openings and adjacent material, both faces,
   oblique fire, hard backing on the same actor, repeated impacts, sustained
   fire/shotgun batches, multiple assemblies, limits, cleanup and teardown.
   Measure progressively removed material between nearby hits, not just cut
   counters: test small puncture clusters with intact unhit bridges, overlapping
   cuts, air-only shots and modest rim growth at capacity. Cut a partly open ring
   that retains its centre, then sever it completely: check the small facing island
   falls under gravity, does not take backing/studs with it, never blocks queries
   or players, expires/resets and is not released twice by rebuilt snapshots.
   Test shallow concrete/brick floors and geometry-budget rejection retaining the
   previous mesh/query snapshot. Include narrow studs
   whose impact face is not their smallest box dimension. For cut optimization,
   add `-WallPerf -WallIncremental` to the dedicated wall test. Compare serialized
   16/64/128-hole runs, actual booleans/retries/source conversions, worker total/
   maximum time and triangles. Verify every old hole in render geometry and bullet
   traversal, cap rejection and released gaps surviving later snapshots; do not
   hide geometry failures in a throughput average. Check the unchanged
   Pawn/Visibility contract and loaded-actor reset policy.
6. Compile editor and game targets, validate saved kit/dependencies, inspect
   through the active camera feed and run a cooked smoke check. Record timings
   including delayed updates, not only synchronous shot calls. Mark untested
   weapons/materials, streaming, saves and packaging explicitly unverified.

## Setting surface types
- Set **Phys Material** on the master material. A material instance with its own needs `override_phys_material`.
- For composite meshes, set **Simple Collision Physical Material** in the Static Mesh Editor to the core.
- Set **Phys Material Override** on a component for an exceptional placement.

## Placing a loose prop
- Use `AVictoriaLooseProp`: set its Visual mesh, center its bounds on the Body box, fit the box to the object, set MassKg and place just above support.
- For a fragile prop set a chip mesh, matching finish, break sound, Durability and BreakSpeed (zero disables impact breakage).

## Audit and test scripts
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
imports. After kit reinstall follow `Docs/WeaponProfiles.md` (Installation)
and `Docs/ApartmentAssets.md` (rebuilding and testing doors).

For the quality pass, run `Tools/CheckBallistics.py` and `Tools/CheckDoorInteraction.py` in separate dedicated Apartment editor sessions with `-BallisticsPIE` and `-DoorPIE`, respectively.

Asset validation commands are in the `asset-work` skill.

## What the scripts check today
The "(auto)" tag marks rules meant for script checking. Not all are implemented yet, and no CI job runs the scripts. Check the rest by hand.

- Checked: texture source size, sRGB and normal compression by suffix; missing mesh materials; Nanite on the environment profile; LODs on heavy non-Nanite meshes; temporary or placeholder asset names; surface physical materials; BP_Door setup; loose prop setup.
- Known gap: ValidateAssets.py reads source dimensions, so it still fails a texture over 2K that is correctly clamped.
- Flagged for review only: environment meshes without simple collision.
- Not checked: non-uniform scale, untextured assets, collision on grass, stencil values and class tags, mobility and velocity, road splines, unused pack variants, blocked doorways or routes.

