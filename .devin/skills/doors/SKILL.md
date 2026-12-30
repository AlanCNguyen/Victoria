---
name: doors
description: Use when changing or placing doors, hinges, door damage, interaction or door frame collision.
---

# Doors and interaction

Holes, free passage and fallen-leaf cuts live in `VictoriaBallistics.cpp`
(`CutHole`, `UVictoriaDoorDamage`). Door decals are removed once a leaf is holed,
so test openings through the dynamic mesh, not decal positions.

Every playable door must be destructible. A new door needs a CPU-readable leaf
(the hardware leaf if play swaps it, see `Tools/EnableDoorCuts.py`) and a wood or
drywall core, unless tagged `Bulletproof` with a recorded reason. Check it with
`Tools/AuditDestructibles.py`, then shoot it: holes through both faces, free
passage through a hole, latch and hinges, and the fallen leaf.

Rules: read `Docs/EnvironmentGameplayStandards.md`, "Doors and passages". After damage changes, run `Tools/CheckBallistics.py` with `-BallisticsPIE -DoorBurst` in Apartment.

- `Content/Blueprints/BP_Door` — child of kit `BP_Interaction_Base`. `Hinge` (SceneComponent) under DefaultRoot, `DoorMesh` (StaticMeshComponent) under Hinge; vars: `DoorAsset` (static mesh), `OpenAngle`, `bOpen`, `InteractBoxExtent` (Vector literal format `"X=60 Y=40 Z=90"`). `Interface_Interact` runs a timeline rotating Hinge yaw to toggle. Construction sets DoorMesh mesh, offsets leaf so its min-edge sits at the hinge, and parents `InteractionArea` to the leaf.
- Placing doors: leaf extends **-localY** from the actor origin (hinge at the opening's max-localY jamb edge). Instance-edit `DoorAsset` then scale `DoorMesh` Y to fill odd-width openings. Placed instances are labeled `door_<kind>_x_y` in ElmStreet.
- ElmStreet door frames had single-convex-hull collision sealing their openings — replaced with hand-built `KBoxElem`s via `body_setup.agg_geom` (KBoxElem x/y/z are FULL lengths). Leaves `SM_build_e_mod_lvl1_door_a` alone (leaf modeled into the mesh).
