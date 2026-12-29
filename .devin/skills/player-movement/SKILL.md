---
name: player-movement
description: Use when changing the player pawn, movement tuning, movement input or vehicle entry.
---

# Player movement

- Player pawn: `Content/Player/BP_VictoriaPlayer` (BP child of kit `BP_FPCharacter`). `BP_WalkthroughGameMode.DefaultPawnClass` → `BP_VictoriaPlayer_C`. `AVictoriaCharacter` is the C++ fallback (input dormant while BP pawn used).
- `BP_VictoriaPlayer` EventGraph: `Key|E` → `UVictoriaFunctionLibrary::FindNearestEnterableVehicle` → `EnterVehicle` (vehicle rigs/possesses any `ACharacter` driver itself; `E` also exits while driving). `Key|R` → `VictoriaGameMode.IsPursuitOver` → `Retry`.
- Doc-tuned values on `BP_VictoriaPlayer` CDO: WalkSpeed 155, capsule r36/h90, CharMoveComp CrouchedHalfHeight 68, MaxWalkSpeedCrouched 120, WalkableFloorAngle 44, MaxAcceleration 800, BrakingDecelerationWalking 1200, AirControl 0.075, JumpZVelocity 380 (~39cm apex with GravityScale 1.9).
- Tuning asset: `DA_PlayerMovement` (class `UVictoriaMovementSettings`, `Source/Victoria/VictoriaMovementSettings.h`) — all movement tunables from Docs/PlayerMovementStandards.md live here; nothing hard-coded. Spec sheet: Linear project "Player Movement" (P-SLI-7), initiative "Victoria - First Pass on Core Gameplay".
- Kit gaps vs doc (custom work): stamina, prone stance (kit has prone ANIMS only), mantle 110–200cm band (kit vault caps at 170cm), fall damage, doors, noise/stealth, slow-walk + slow-crouch modifiers, strafe/backward speed multipliers, sprint ±45° forward lock.
