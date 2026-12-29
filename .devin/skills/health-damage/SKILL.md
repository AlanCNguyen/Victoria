---
name: health-damage
description: Use when changing health, damage, death, ragdoll or weapon damage values.
---

# Health and damage

- Spec: `Docs/HealthDamageStandards.md`. Linear: P-SLI-12 "Health and Damage" (SLI-66–74), initiative "Victoria - First Pass on Core Gameplay" (I-2). Tuning asset will be `DA_HealthDamage` (class `UVictoriaHealthSettings`, `Source/Victoria/VictoriaHealthSettings.h`), at `/Game/Player/DA_HealthDamage`.
- `UVictoriaHealthComponent` (AC_Health, `Source/Victoria/VictoriaHealthComponent.*`) — the single shared health pool on every pawn. Self-wires to the owner's `OnTakePointDamage`/`OnTakeRadialDamage` (capture hit info; engine broadcasts these first) + `OnTakeAnyDamage` (applies via `ApplyDamageAmount`), so `UGameplayStatics::ApplyDamage` needs no per-pawn glue. `OnDied(InstigatedBy, HitLocation, HitImpulse)` → `HandleDeath` runs the default: player-controlled pawn releases input and reloads the level after `DeathTransitionSeconds` (works on ANY game mode — `BP_WalkthroughGameMode` is plain `AGameMode`, NOT `AVictoriaGameMode`); every other pawn calls `Ragdoll()` (capsule off, mesh sim physics, clears stencil 4, killing-hit impulse).
- Weapon damage comes from `DA_HealthDamage.WeaponDamage` (keyed on damage-causer class name, walks class chain, `_C`-suffix keys match BP asset names), not the passed amount, when keyed. Seeded: Pistol 20, HeavyPistol 25, Shotgun 35, AmericanRifle 20, Sniper 25, Knife 25; grenade uses kit-passed radial damage. Kit `BP_FPCharacter.health` is ignored bookkeeping — `AC_Health` is authoritative. Verified PIE: single `AC_Health` on `BP_VictoriaPlayer`, pistol causer → −20, 0 → input release → level reload.
