# Map requirements for artists

Project: Victoria, a first-person tactical shooter. Engine: **Unreal Engine 5.9**.

Map name: ______   Brief and mood: ______   Time of day / weather: ______   Frame rate target and test hardware: ______   Due: ______

This is a summary. Read the full rules in `Docs/MapStandards.md`,
`Docs/EnvironmentGameplayStandards.md` and `Docs/AssetCreationStandards.md`.
If this summary and those disagree, the full documents win.

## 1. Setup

1. Install Unreal Engine 5.9 (same patch version as ours), Git and Git LFS.
2. Run `git lfs install`, then clone the repo. **Do not open the project yet.**
3. The repo does not include Fab packs or some generated content. Extract the vendor archive we send into the root of your clone. Then `git status` should show no changes. The archive covers the game systems, `MainMenu` and `Apartment` (your reference map) only. Do not open or save other maps; they will have missing assets. Ask if you need more of a pack.
4. Get the game code compiled, one of:
   - Build it yourself (needs Visual Studio with C++ game development tools):
     `<UE>\Engine\Build\BatchFiles\Build.bat VictoriaEditor Win64 Development <repo>\Victoria.uproject -waitmutex`
   - Or use the `Binaries` and `Plugins/*/Binaries` folders we send, so you do not need to compile.
5. Open the project and check the Output Log. If Unreal asks to rebuild modules, or assets are missing, stop and tell us. Do not save.

## 2. Working rules

- Work on your own branch. Do not push to `main`. Keep the repo private.
- Map goes in `/Game/Maps/<MapName>`; your own assets in `/Game/Env/<MapName>`.
- Leave Fab and vendor packs in their default folders. Do not overwrite, move or rename vendor originals; make a project copy to change one. Allowed in place: texture size clamps and import settings, noted in your delivery.
- Do not change existing maps, shared assets, project settings or C++ without asking first. Unreal assets cannot be merged.
- No level Blueprints, map-name checks or per-map weapon logic.
- **Send one finished room for review before building the rest.**

## 3. Licensing

- List every third-party asset: name, creator, link or Fab ID, license, variant used.
- Ask before using anything paid or accepting new license terms. We buy licenses and share the assets with you.
- Assets we share are for this project only. Do not reuse or pass them on, and delete them (including your clone) when your work is done.
- You must have the rights to everything you deliver. Note any credit requirements (for example CC BY).

## 4. Scale and layout (1 unit = 1 cm)

| Element | Size |
| --- | --- |
| Door width / height | 100-120 / 220-240 cm |
| Corridor width | 150-250 cm |
| Ceiling height | 280-350 cm |
| Stair rise | 17-18 cm, with ramp collision |
| Player eye height | 165-170 cm |

- Check assets against a 180 cm mannequin. Interiors may be 1.1-1.25x real size; exteriors may not.
- No non-uniform scaling of architecture. Props at 1.0. Only rocks, foliage and debris may vary (0.7-1.3, uniform).
- Steps at most 45 cm; walkable slopes at most 44 degrees.
- Every intended route is walkable, with no invisible blockers, snag points or places to get stuck.
- Nothing (walls, trim, props) collides inside a doorway opening.
- Build the navmesh wherever there will be NPCs.

## 5. Art and performance

- Realistic art (Megascans/photogrammetry where suitable). No placeholders or untextured meshes. The game's camera supplies the cel-shaded look; do not bake it into assets.
- Textures: 2K maximum, 1K preferred. Do not download 4K/8K.
- Choose lower-poly variants. Review thresholds (LOD0 triangles / material slots): props 10,000 / 3; environment 50,000 / 6; hero 120,000 / 8.
- Nanite on static environment meshes. Conventional meshes over 10,000 triangles need LODs.
- Remove unused variants from packs you add.
- Name your assets `SM_`, `M_`, `MI_`, `T_`, `BP_`, `PM_` + descriptive name. No `Final2`, `New` or `Temp`.

## 6. Surfaces and collision

- Every gameplay surface has a physical material from `/Game/Gameplay/Surfaces/PhysicalMaterials`. Set it on the master material; instances with their own must enable the override.
- Composite walls and doors use the core material (painted timber is wood).
- Each penetrable layer is its own component with closed collision of the correct thickness. It blocks the Camera trace (bullets).
- Fit collision around openings. No single box across several walls, and no hull across a doorway.
- Props and walls block the Visibility trace so camera focus works.

## 7. Destructible interiors (required)

- **Walls, partitions, columns, boxed supports:** all take damage that matches their material. Drywall/plaster opens through (separate faces and studs; free-standing columns have end caps), timber splinters, masonry/concrete chips and stays solid. A single inert mesh with bullet marks does not count. `Tools/BuildApartmentWalls.py` is a worked example, written for the Apartment only.
- Walls modelled into furniture or built-ins must be split out.
- Tag the outer shell `PerimeterWall`; tag other solid structures `SolidStructure` and give the reason.
- Destructible walls do not collapse or open walkable gaps.
- **Doors:** one `BP_Door` per moving leaf, separate static frame, pivot at the jamb. Core material on the leaf, Allow CPU Access on. Hardware does not block movement. Doors open, close, take holes, lose latch and hinges, and leave a clear passage when destroyed. Bulletproof doors are tagged `Bulletproof` with a reason. Decorative doors must not look like a route.
- **Loose items:** `AVictoriaLooseProp`, resting just above its support, with a mass. They break when shot; furniture that only moves is tagged `Sturdy`.
- **Clutter merged into one mesh:** tag `VictoriaClutter`, Allow CPU Access on. Only the item hit should disappear, with nothing left floating.
- **TVs, monitors, computers:** `AVictoriaElectronics`, or tag `NoScreen` with a reason.
- **Posters, props, furniture:** correct finish materials so bullet marks look right. Tag `NoHitMarks` only for deliberate, explained exceptions.

## 8. Lighting, camera and audio

- Physical light units and EV100 exposure; one clear key light per area; no per-map exposure or camera overrides without approval.
- No light leaks. Check small enclosed rooms under Lumen.
- At least one dark-to-bright transition, away from precise-aiming gameplay.
- Judge the map through the game camera (`DA_CameraFeed_Cel`, 75% render scale), not the editor viewport. Landmarks, enemies and interactables must be readable.
- Stencil values: 1 drivable road, 2 vehicle, 3 civilian, 4 enemy, 5 interactable/objective. 6 is reserved for damaged walls.
- Ambient sound on all routes, reverb in interiors, footstep surfaces matching materials.

## 9. Outdoor maps with roads

- Follow Map Standards sections 3 and 5: spline-authored road data, lanes at least 3.5 m, continuous collision, World Partition loading range at least 384 m, HLODs.

## 10. Checks before delivery

Run from a Command Prompt in the repo root (adjust the engine path):

```bat
set UE="D:\Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
set UE_ROOT=D:\Games\UE_5.9
Tools\ValidateAssets.bat /Game/Env/<MapName> environment /Game/Maps/<MapName>
%UE% "%CD%\Victoria.uproject" -run=pythonscript -script="%CD%\Tools\AuditSurfaces.py" -SurfaceRoot=/Game/Env/<MapName> -SurfaceMap=/Game/Maps/<MapName>
%UE% "%CD%\Victoria.uproject" -run=pythonscript -script="%CD%\Tools\AuditDestructibles.py" -DestructibleMap=/Game/Maps/<MapName>
```

- Use the `prop` profile for folders of loose items, and check vendor folders you changed (add `vendor` as a fourth argument to skip naming rules).
- On World Partition maps, also load all cells and run `AuditSurfaces.py` in the editor.
- Fix every failure. Explain every "review" item in writing.
- The scripts do not catch everything. The wall check only sees box collision at least 240 cm tall and 40 cm long, and cannot find untagged merged clutter or oddly named screens. Test by hand.

In Play, after your last geometry change:

- [ ] Walk every route and door with the player character
- [ ] Shoot both sides of every wall type and door, and low walls, cover, clutter, posters and screens
- [ ] Destroy doors and confirm the passage is clear
- [ ] Knock over and break loose items; debris does not block the player
- [ ] Check frame rate while walking and during sustained fire

## 11. Hand over

- [ ] Pushed branch, with LFS files uploaded
- [ ] New Fab packs: added to `.gitignore` and `Docs/Restore.md`, not committed
- [ ] Third-party asset list (section 3)
- [ ] Copies of the script reports in `Saved/` (`AssetValidation.json`, `SurfaceAudit.json`, `DestructibleAudit.json`); later runs overwrite them
- [ ] Completed `Docs/AssetAcceptance.md` for each asset kit
- [ ] Recording through the game camera of the walk-through and shooting tests
- [ ] Performance capture from Play in the editor (we test the packaged build)
- [ ] List of shared files changed, exceptions, known problems and anything not tested
