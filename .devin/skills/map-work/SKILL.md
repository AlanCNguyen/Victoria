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

