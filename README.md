# Victoria

Prototype for a driving-focused car chase game, built on Unreal Engine 5.9 (C++ + Chaos Vehicles).

The C++ code works without any input assets. The project starts you on foot in first person.
Walk up to a car, press **E** to get in, and drive from the cockpit camera.

## Requirements

- Unreal Engine 5.9
- Visual Studio 2022 with the "Game development with C++" workload (Windows), or Rider
- [Git LFS](https://git-lfs.com) (`git lfs install`), since `.uasset`/`.umap` files are stored in LFS

## First-time setup

1. Right-click `Victoria.uproject` and choose **Generate Visual Studio project files**, then open it.
   Accept the prompt to build the `Victoria` module.
2. Get a car mesh: **Content Browser → Add → Add Feature or Content Pack → Vehicle** (pick the C++ or Blueprint version; both add the same content).
   This adds the sports car skeletal mesh (`SKM_SportsCar`), its physics asset and its Anim Blueprint.
3. Create **BP_Car**: Content Browser → Blueprint Class → parent `VictoriaVehiclePawn`.
   - **Mesh** component: set Skeletal Mesh Asset = `SKM_SportsCar` and Anim Class = the sports car's Anim Blueprint.
   - The wheel bones default to `Phys_Wheel_FL/FR/BL/BR`. If you use a different car, change them on **Vehicle Movement Component → Wheel Setups**.
   - Move **CockpitCamera** to the driver's eye position, or add a `DriverSeat` socket to the mesh. Move **ExitPoint** beside the driver door.
4. Open or create a level, place **BP_Car** in it, and add a **Player Start** nearby.
   The project's default GameMode, `VictoriaGameMode`, spawns the first-person on-foot character and the HUD.
5. Press **Play**.

## Controls

| On foot | | Driving | |
|---|---|---|---|
| WASD | Move | W / RT | Throttle |
| Mouse | Look | S / LT | Brake / reverse |
| Space | Jump | A D / Left stick | Steer |
| Shift | Sprint | Space / A | Handbrake |
| E | Enter car | Mouse | Look around the cockpit |
| | | C / Y | Cockpit ↔ chase camera |
| | | E / X | Exit car |
| | | R | Reset (flip upright) |
| | | Q / D-pad up | Lights and siren |

After a pursuit ends, retry with **R**, **Enter** or gamepad **Start**.

To change the bindings, assign your own Input Mapping Context and Input Actions on the Blueprint child classes.
The built-in bindings are only used while those slots are empty.

## Code layout

| File | Purpose |
|---|---|
| `VictoriaVehiclePawn` | Chaos wheeled car with a cockpit camera (look limits, auto-recenter, wider FOV at speed), a chase camera, enter/exit, reset, and speed/RPM/gear getters |
| `VictoriaVehicleWheels` | Front (steering) / rear (driven, handbrake) wheel defaults |
| `VictoriaCharacter` | First-person walker. Finds the nearest empty car within `InteractRange` |
| `VictoriaHUD` | Placeholder canvas HUD: speed/gear/RPM and the enter prompt |
| `VictoriaGameMode` | Sets the default pawn and HUD |
| `VictoriaInput` | Builds the default Enhanced Input actions and mappings in code |

## Third-party art

The tree, grass and ground assets in `Content/Env` are built from [Poly Haven](https://polyhaven.com) models and textures (CC0).

## Next ideas

- Driver arms/hands and a dashboard mesh with a live speedometer widget
- Engine audio (MetaSound) driven by `GetEngineRPM()`
- AI pursuit cars (a chase target with an AI controller driving `VictoriaVehiclePawn`)
