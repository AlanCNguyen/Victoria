# Restoring Victoria from a fresh clone

Vendor content is not in the repo. Follow these steps in order. This procedure has not
yet been tested on a clean machine; correct it the first time you use it.

Keep the repo **private**: it contains edited copies of licensed Fab assets.

## 1. Tools

- Unreal Engine 5.9 (examples assume `D:/Games/UE_5.9`)
- Visual Studio with the C++ game development tools
- Git and Git LFS
- Epic Games Launcher, signed in to the **same account** that owns the Fab assets

## 2. Clone

```bash
git lfs install
git clone https://github.com/AlanCNguyen/Victoria.git
```

Do **not** open the project yet. Assets saved while packs are missing can lose references.

## 3. Install the Fab packs (editor closed for Victoria)

Listing URLs are `https://www.fab.com/listings/<id>` where a full ID is given. Short IDs are
the listing ID prefix; find those in your Fab library by name. Prefer 2K or lower.

### Core packs

| Pack | Fab ID | Goes in `Content/` | Notes |
| --- | --- | --- | --- |
| Bodycam FPS Kit (GAME DEV PRO) | `cc66e2c7-0a79-4436-a204-b6cdf9614960` | `BodycamFPSKIT` | Complete project: Create Project in the launcher, then in **its** editor right-click the kit folder > Asset Actions > Migrate > `Victoria/Content` |
| Downtown West (PurePolygons) | `0faf8b5d-7a5f-4fee-a297-7a8efaba8896` | `Downtown_West` | |
| European Hornbeam (Megascans) | `c6f917b6-ffcb-4b86-9d9f-5274ba7f6a8e` | `EuropeanHornbeam` | Only Field_01-04 are used; extra variants can be pruned. Brings `MSPresets` |
| Door Animation Pack (Misery Studio) | `cf8a5376-b12b-4c88-8887-0bf0b217b06f` | `Door_Animation_Pack` | |
| M16A2 (AB3DX) | `651a472c-c867-4934-ad66-683bfa868472` | `m16A2` | |

### Pinecrest Motel

Exact variants and import settings are in [PinecrestMotel.md](PinecrestMotel.md).

| Pack | Fab ID | Goes in `Content/` |
| --- | --- | --- |
| CRT TV (GLB, resize textures to 2K) | `a3df2461-0276-4fa6-9c8b-2f30663642db` | `Fab/CRT_TV` |
| Table Lamp | `94c25831-bb30-444b-bc81-8f6fd94c369b` | `Tablelamp` |
| Retro Office | `e88eb2af-802f-42a8-93fd-e1cae656aef4` | `Meshes`, `Textures`, `Materials`, `Maps` |
| Old Furniture Pack (UE version) | `2e77512a-87a4-4992-8d80-02f0e8d07b7f` | `OldFurniturePack_01` |
| Free Furniture Pack (UE version) | `baece383-bc75-4de8-971d-25110a169a36` | `FreeFurniturePack` |
| Media Furniture (UE version) | `3dd93233-ff6f-48e7-9120-5d08b43bcb48` | `TableSet01` |
| 9 Megascans surfaces (2K UE Mid glTF) | table in PinecrestMotel.md, "Surface scans" | `Fab/Megascans/Surfaces` |
| Desk, chair, dresser (`ue_low` glTF) | links in PinecrestMotel.md, "Quixel furniture" | download only; step 6 imports them |
| Front facade, road, walkway and fence (12 listings) | table in PinecrestMotel.md, "Front facade" | see that table |
| Curtain Pack Vol. 602 (Blender download) | `6206beac-e80a-4f06-baf2-3211c89ad30b` | download only; step 6 converts and imports the selected red pair |
| Modern Rectangular Bathroom Sink with Chrome Faucet Set (GLB, CC BY 4.0) | `295a050e-9c72-47cb-bae7-a93d7c119069` | download only; step 6 imports into `Env/Pinecrest/Hub/Vendor/ReplacementSink` |
| Cream Upholstered Bench with Pale Frame (GLB) | `1bc941b6-ff14-49d7-8d4d-a03c16203518` | download only; step 6 imports into `Env/Pinecrest/Hub/Vendor/ReplacementBench` |

### Magazines (needed by the rifles)

Download as **glTF**: Black Forge AR15 Magazine Pack x10 (`d361e4c6`) and ChickenHatMan
5.56x45mm Bullets (`38c6562e`). Step 6 builds `Content/Weapons/Magazines` from them.

### Animation packs (only if you had installed them)

Phoenyx Anim Pack 2 (`fc22be59`) and RIB Studio Prisoner MocapAnimPack (`41ce0073`).

## 4. Put the edited vendor files back

Installing and migrating overwrite the edited copies that came with the clone. With the editor
closed, run from the repo root:

```bash
git status --short          # edited vendor files show as modified
git restore Content/BodycamFPSKIT Content/Downtown_West
git status --short          # those two folders should no longer be listed
```

This covers the kit tuning, weapon and inventory hooks, door animation reparent, outline
material, door frame collision and Downtown West material edits described in `AGENTS.md` and `Docs/VendorContent.md`.
You do not need to redo them by hand or run the weapon installers.

After editing any other vendor file, save it to the repo with `git add -f <file>` and commit.
Files already tracked this way show up in `git status` as normal.

## 5. Build

The clone includes the EngineWire MCP plugin (`Plugins/EngineWire`, 0.6.1-beta-c,
<https://github.com/ChiR24/Unreal_mcp>), used for development. This build compiles it.

With the editor closed:

```bash
"D:/Games/UE_5.9/Engine/Build/BatchFiles/Build.bat" VictoriaEditor Win64 Development "<repo>/Victoria.uproject" -waitmutex
```

## 6. Regenerate derived assets

Run these from PowerShell, in this order, before opening Pinecrest:

```powershell
$ue = "D:\Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
$repo = (Get-Location).Path
foreach ($s in "PinecrestHub","PinecrestScans","PinecrestFurniture","PinecrestLounge","PinecrestCorner") {
  & $ue "$repo\Victoria.uproject" -run=pythonscript "-script=$repo\Tools\$s.py" -HubRestoreFab -unattended -nop4 -nullrhi -nosound
  if ($LASTEXITCODE) { Write-Error "$s failed"; break }
}
```

After those scripts succeed, run this from PowerShell at the repo root:

```powershell
& powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\Tools\PinecrestFrontSources.ps1"
if ($LASTEXITCODE) { throw "PinecrestFrontSources failed" }
```

This generates the sign outlines and packed scan textures in `Saved/Front`.
The front facade and grounds downloads from step 3 must already be in the
Epic launcher's Fab library cache. The script also downloads the Lobster font
if it is missing.

The curtain, sink and bench also need conversion before importing. Install
Blender 4.5 LTS (4.5.3 was tested), set `$blender` to its executable, then run:

```powershell
$blender = "C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"
& $blender --background --disable-autoexec --python "$repo\Tools\PinecrestFabSources.py"
if ($LASTEXITCODE) { throw "PinecrestFabSources failed" }
& $ue "$repo\Victoria.uproject" -run=pythonscript "-script=$repo\Tools\PinecrestReplacements.py" -HubRestoreFab -unattended -nop4 -nullrhi -nosound
if ($LASTEXITCODE) { throw "Pinecrest replacement restore failed" }
```

The tested portable Blender executable is locally under
`Saved/Front/blender-4.5.3-windows-x64/blender.exe`; it is not committed and must
be installed again on another machine. The source downloads must remain in
`%LOCALAPPDATA%/com.epicgames.eglv2/FabLibrary` with the paths recorded in
[PinecrestMotel.md](PinecrestMotel.md). Conversion preserves originals and writes
only derived GLBs under `Saved/Front`. Sink and bench maps are reduced to 2K
before Unreal import; the supplied GLBs had no smaller resolution option.
The commandlet restores ignored meshes/materials without loading or editing
the map. Do this before opening Pinecrest with its new actor references.

Open Victoria in the editor, stop Play, and run this in the **Python** console:

```python
import runpy, unreal
from pathlib import Path
runpy.run_path(str(Path(unreal.Paths.project_dir()) / 'Tools/PinecrestFront.py'))['build']()
```

This loads Pinecrest Motel if necessary, imports the downloaded front and
grounds assets, rebuilds the scanned fence runs, and saves the generated
content and changed external actor packages. It also reapplies the front,
parking lot and furnishing layout, including eleven Fab curtain pairs
(nine guest rooms plus office/lobby), nine benches and nine three-part
washstands through `PinecrestReplacements.py`.
The sink's required attribution is `Content/Legal/ThirdPartyNotices.txt`;
`Config/DefaultGame.ini` stages `Legal` as loose non-UFS content with builds.
Do not omit it when distributing a demo. Check the Output Log for errors before
continuing. See [PinecrestMotel.md](PinecrestMotel.md) for download variants
and paths. These restoration steps have not yet been tested on a clean clone.

For the optional localized wall-damage specimen, after the existing Pinecrest
finishes are restored, run:

```powershell
& $ue "$repo\Victoria.uproject" -run=pythonscript "-script=$repo\Tools\BuildWallDamage.py" -BuildWallDamage -unattended -nop4 -nullrhi
if ($LASTEXITCODE) { throw "Wall damage specimen restore failed" }
```

This restores the fitted, CPU-readable layer assets, health-test fixture and
`/Game/Maps/WallDamage`, reusing existing Fab-backed finishes without modifying
vendor originals. It also copies the Apartment chip into the shared surface
mesh folder if missing. It does not retrofit Pinecrest's composite room shells.
Check `WALL DAMAGE BUILD PASS`; runtime verification is separately required via
`Tools/CheckWallDamage.py -WallDamagePIE` in a dedicated editor on that map.

For the separate opt-in occupancy prototype, use the same commandlet invocation
with `-WallGridDemo` instead of `-BuildWallDamage`, after the original specimen
exists. Require `WALL GRID DEMO PASS`. This writes `/Game/Maps/WallGrid`, tagging
its prepared plaster facing/backing independently, and leaves WallDamage as the
legacy comparison. It also restores shared grid resolution/cell/tile defaults.
The committed `/Game/Maps/Apartment` already has destructible interiors. After regenerating it from older source, run `Tools/BuildApartmentWalls.py` again (it converts in place), then `Tools/InstallClutter.py`.
`Tools/InstallHitMarks.py` recreates the shared bullet-mark finishes if missing.
No additional vendor content is needed. After a kit reinstall, restore the stencil-1 outline edit (`Docs/CameraFeed.md`), then run `Tools/MaskDamageOutlines.py` with `-AllowCommandletRendering`. Run native `Victoria.WallGrid` automation
and `Tools/CheckWallGrid.py -WallGridPIE` separately; the latter uses a transient
facing in WallDamage and closes its dedicated editor. Prototype support,
restrictions, query/collision contracts and package commands are in
`Docs/WeaponProfiles.md`. A restored map is not evidence of cooked live-fire or
clean-clone acceptance, which remain separate checks.

Then, outside PIE, run `build_stanag()` from
`Tools/BuildMagazineVisuals.py` (see [LR300.md](LR300.md)). It rebuilds the rifles, so
check `git status` afterwards and keep only the changes you want.

## 7. MetaHumans

`Content/MetaHumans` is not on Fab. Copy it from your external backup. Without a backup,
recreate Mara by following [Mara.md](Mara.md); the result may differ.

## 8. Check

Open `MainMenu`, `ElmStreet`, `Apartment` and `PinecrestMotel`. Look for missing meshes or
materials and load errors in the Output Log. Do not save anything that looks broken.

## MCP for development

Development uses Unreal's built-in `ModelContextProtocol` plugin on port 8000. It and its
toolsets are enabled by default in UE 5.9, but the server does not start by itself.

1. Start it in one of these ways:
   - Editor Preferences > Plugins > Model Context Protocol > turn on **Auto Start Server**
   - Output Log console: `ModelContextProtocol.StartServer`
   - Editor command line: `-ModelContextProtocolStartServer`
2. The Output Log should say `Starting MCP server on port 8000 at URL path '/mcp'`.
3. Point your AI client at it. The client config is not in git; for Devin, create
   `.devin/mcp_config.local.json`:

```json
{
  "mcpServers": {
    "unreal-mcp": {
      "url": "http://127.0.0.1:8000/mcp",
      "transport": "http"
    }
  }
}
```

The committed EngineWire plugin is a separate server (port 3000 by default). To use it,
follow `Plugins/EngineWire/README.md`; it generates its own token under `Saved/MCP/`.

## Not required

- Polygonflow Dash and its `Content/Polygonflow` assets. Only the `ElmStApartment` map uses
  them (`DashSceneData`, `SM_1227988`, `SM_2813178`), and nothing else references that map.
  Without them, expect load warnings there; do not save it. The other maps do not need them.

Source downloads for the Apartment cabinet, bedside jar and similar props are only needed to
rebake them; see [ApartmentAssets.md](ApartmentAssets.md). The generated assets are in the repo.
