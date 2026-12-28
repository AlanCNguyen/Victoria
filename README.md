# Victoria

Immersive Sim with FPS Shooter elements, built on Unreal Engine 5.9 (C++ and Blueprints).

## Setting up on a new machine

Follow [Docs/Restore.md](Docs/Restore.md). Do not open the project before the Fab packs it
lists are installed: assets saved while packs are missing can lose references. The repo
contains edited copies of licensed assets, so keep it private.

## Playing

Play from `/Game/Maps/MainMenu`; **Play Demo** opens `PinecrestMotel`. Other maps are
`ElmStreet` and `Apartment`.

| Input | Action |
|---|---|
| WASD, Shift, Space | Move, sprint, jump |
| E | Interact, enter or exit a car |
| Left / right mouse | Fire / aim |
| R | Reload |
| B | Fire mode |
| Z | Inspect weapon |
| N | Switch G36K sight |
| F / X | Pick up / drop weapon |
| Tab | Inventory |
| M | Phone |
| Escape | Pause |

## Where to look

| Topic | Document |
|---|---|
| Project rules, gotchas and vendor tuning | [AGENTS.md](AGENTS.md) |
| Assets | [AssetCreationStandards](Docs/AssetCreationStandards.md), [AssetAcceptance](Docs/AssetAcceptance.md) |
| Maps and environment | [MapStandards](Docs/MapStandards.md), [EnvironmentGameplayStandards](Docs/EnvironmentGameplayStandards.md), [PinecrestMotel](Docs/PinecrestMotel.md) |
| Weapons | [WeaponProfiles](Docs/WeaponProfiles.md), [RifleArt](Docs/RifleArt.md) |
| Player, NPCs, health | [PlayerMovement](Docs/PlayerMovementStandards.md), [NPCBehavior](Docs/NPCBehaviorStandards.md), [NPCModel](Docs/NPCModelStandards.md), [HealthDamage](Docs/HealthDamageStandards.md) |

Build with the editor closed:

```bash
"D:/Games/UE_5.9/Engine/Build/BatchFiles/Build.bat" VictoriaEditor Win64 Development "<repo>/Victoria.uproject" -waitmutex
```

## Third-party art

The tree, grass and ground assets in `Content/Env` are built from [Poly Haven](https://polyhaven.com) models and textures (CC0).
