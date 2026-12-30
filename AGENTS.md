# Project Victoria

UE 5.9 tactical FPS project. The UE project lives at the repo root (`Victoria.uproject`), with `Docs/` alongside `Content/`, `Source/`, `Config/`, `Plugins/`.

## Read before you start

This file is cut off when auto-loaded past about 16 KB, so keep it short: put long notes in `Docs/` or a skill under `.devin/skills/`.

| Work | Open first |
| --- | --- |
| Any map, environment import or mesh generator | `map-work` skill, then `Docs/MapStandards.md` and `Docs/EnvironmentGameplayStandards.md` |
| Environmental damage, wall holes, occupancy/tiled damage, breakable electronics, hit marks on posters/props/objects, penetration or debris | `map-work` and `asset-work`, then localized wall damage in `Docs/EnvironmentGameplayStandards.md`; also `weapon-work` / `health-damage` for shared shot changes and `doors` for shared door code |
| New or changed assets | `asset-work` skill, then `Docs/AssetCreationStandards.md`, `Docs/AssetAcceptance.md` |
| Weapons: meshes, rigs, animations, optics, attachments, profiles or handling | `weapon-work` skill, then `Docs/WeaponStandards.md`; also `asset-work` for asset changes and `inventory` for profiles, pickups, ammunition or equip flow |
| Kit or vendor pack edits, reinstalls | `Docs/VendorContent.md` |
| Camera, post process, stencil | `Docs/CameraFeed.md`, `Docs/CelFeed.md` |
| Player, NPCs, health | `Docs/PlayerMovementStandards.md`, `Docs/NPCBehaviorStandards.md`, `Docs/NPCModelStandards.md`, `Docs/HealthDamageStandards.md` |

## Mandatory skill and verification workflow

- Before editing, invoke every applicable skill, not just the most obvious one, and read its required standards. A reference to another applicable skill is not an invocation: invoke that skill too. Reassess when the scope changes.
- Feature skills in `.devin/skills/` are `doors`, `health-damage`, `npcs`, `player-movement`, `menus`, `inventory` and `weapon-work`; `map-work` and `asset-work` also apply when their scopes overlap. A doorway mesh change, for example, requires `doors`, `map-work` and `asset-work`.
- If an applicable skill cannot be invoked, read its `SKILL.md` directly and report the fallback. If required instructions are unavailable or conflict, report the blocker and ask for clarification before the affected edits; do not silently skip or waive requirements.
- Before completion, run the checks required by the skills and standards against the final saved changes. Rerun affected checks after subsequent edits. A build, commit or passing folder scan alone is not proof of standards compliance.
- In the completion report, name the skills and standards used and summarize required checks as **passed**, **failed**, **not run** (with reason) or **N/A** (with justification). Resolve failures and document review findings and owner-approved exceptions as required by the standards.
- Do not describe work as fully validated or standards-compliant while required checks have failed or remain incomplete. Report partial completion and blockers explicitly. Never weaken validation rules or bypass hooks to obtain a pass.

## Destructible interiors
Every map's interior walls, columns and playable doors must be destructible. Read "Destructible interior walls and doors" in `Docs/EnvironmentGameplayStandards.md` and run `Tools/AuditDestructibles.py` before calling map or door work done.

## Asset acceptance
For new, imported or revised assets, start with `Docs/AssetCreationStandards.md`. Search for reuse, follow the feature's naming, folder, art and gameplay contracts, then run `Tools\ValidateAssets.bat /Game/FolderOrPackage <profile> [MapOrDash] [vendor]` on saved content. Use `Docs/AssetAcceptance.md` in review; resolve errors and account for review findings. Do not bulk-rename vendor or existing content.

## Build
`D:/Games/UE_5.9/Engine/Build/BatchFiles/Build.bat VictoriaEditor Win64 Development <path>/Victoria.uproject -waitmutex`
(Build fails while the editor is open with Live Coding active — close the editor first.)
- GOTCHA: Live Coding patches do NOT survive an editor restart — after a restart enable LC (`LiveCodingToolset.EnableLiveCoding`) and recompile, or do a full Build.bat. BPs loaded while a class is missing drop those component refs in memory — `EditorToolset.AssetToolset.ReloadAsset` restores from disk; do NOT save while broken.

## Maps
`/Game/Maps/ElmStreet` — World Partition map recreating ~1350 Elm St, Manchester NH (main facade row, opposing row rotated 180°, back facade, street, Megascans hornbeam trees).
`/Game/Maps/MainMenu` — launch map (GameDefaultMap); empty level whose WorldSettings GameMode override is `BP_MainMenuGameMode`.

ElmStreet layout: the main row mirrors the opposite row (rotated 180 degrees about (2338.5, -2714.5)); interior pieces sit 71 cm off-mirror by design. `cafe_a` facade pieces are 500 cm long on local Y, so X-running facades need yaw +/-90, and `cafe_a_wall_windows_long` / `wall_pillar` are authored sideways (pitch/roll 90 is correct).

## World Partition gotchas
- Actors save as external packages under `Content/__ExternalActors__/Maps/ElmStreet/`. They don't auto-load — pin them each session via `WorldPartitionBlueprintLibrary.get_actor_descs()` + `pin_actors(guids)`.
- To persist script edits: `actor.modify()` (marks package dirty — `set_static_mesh` etc. alone does NOT), then `unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)`. `SaveCurrentLevel` does NOT flush actor packages.
- Rotator args: `unreal.Rotator(roll, pitch, yaw)` — NOT pitch/yaw/roll.
- 180° flips: use quaternion (0,0,1,0), not yaw+180 (breaks pieces with pitch/roll).
- Pin actors: `wpl.pin_actors([d.guid for d in descs ...])` — takes GUIDs, not ActorDescs. `d.bounds` is a Box with `.min`/`.max` (no `.origin`).

## Standards
For every map, environment import and mesh generator, follow `Docs/EnvironmentGameplayStandards.md` (Map Standards §7). Use `/Game/Gameplay/Surfaces` PMs and tuning assets, `BP_Door` per playable hinged leaf and `AVictoriaLooseProp` for loose items. Run `Tools/AuditSurfaces.py` on new content. Keep collision PMs on regenerated meshes. `Tools/InstallWeaponProfiles.py` restores both `BP_Item_Base.Fire_HitScan` hooks after kit reinstall.

## Vendor content (gitignored)
Packs, install steps and the post-install tuning to redo after a reinstall: `Docs/VendorContent.md`.

## Camera feed (MapStandards §9)
Default preset is `/Game/CameraFeed/DA_CameraFeed_Cel` at 75% render scale. Implementation notes: `Docs/CameraFeed.md`.

## Texture budget (MapStandards §8)
- Max 2K source textures; 1K usually sufficient. Don't download 4K/8K tiers from Fab — pick lower-res install options when offered.
- Global cap lives in Config/DefaultEngine.ini `[TextureLODSettings]` MaxLODSize=2048 — no per-asset edits needed.
- A single `max_texture_size` clamp is allowed (MapStandards §8). Do NOT bulk-edit it via script: each set triggers a rebuild and OOM-crashed the editor once.
- Packs are pruned to used variants + dependency closure after install (MapStandards §8). Prefer low-tier mesh variants when a source offers them.

## Editor sessions
- Git Bash rewrites `/Game/...` arguments into Windows paths, silently opening the default map: set `MSYS_NO_PATHCONV=1`. Commandlets that compile materials need `-AllowCommandletRendering` and no `-nullrhi`.
- UE 5.9 Python: `EditorLoadingAndSavingUtils.save_map(world, new_path)` writes a map copy but does not switch the active world. Explicitly load the destination before editing/saving; verify the source package remains unchanged. `LevelEditorSubsystem.save_current_level_as` is not exposed.
- Two editor instances on this project are OK; only the first binds the unreal-mcp port (8000). Keep edits to disjoint assets between instances.
- UE 5.9 Python: read an actor's root with `actor.get_editor_property('root_component')`; `get_root_component()` is not exposed in this build. Use the root primitive for debris checks, since wall fragments may be box-rooted actors rather than StaticMeshActors.
