---
name: npcs
description: Use when working on NPC behavior, NPC models, MetaHumans, NPC animation or retargeting.
---

# NPCs

- Specs: `Docs/NPCBehaviorStandards.md` (behavior) + `Docs/NPCModelStandards.md` (models). Linear: P-SLI-9 "NPC Behavior" (SLI-45–55), P-SLI-10 "NPC Behavior Gym" (SLI-56–57), P-SLI-11 "NPC Models" (SLI-58–65), initiative "Victoria - First Pass on NPC Behavior" (I-3). Tuning asset will be `DA_NPCBehavior` (class `UVictoriaNPCSettings`), mirroring `DA_PlayerMovement`.
- `AVictoriaSuspectPawn` is the fleeing CAR (Chaos vehicle), not a person NPC — on-foot NPCs aren't implemented yet.
- Character models: MetaHumans (decided Dec 25). Plugins `MetaHumanCharacter` (in-engine Creator, 5.6+) + `Mutable` enabled in Victoria.uproject; MetaHumanSDK ships EnabledByDefault (pulls RigLogic, HairStrands, ControlRig). Assemble via **UE Optimized** (Medium for NPCs — NOT UE Cine). Perf levers on the MetaHuman component: Facial Animation LOD Threshold → 0, disable body/neck correctives + neck procedural rig; card/mesh grooms over strands; LODSync Forced LOD never 0/1 on multiple NPCs.
- Placeholders for Behavior Gym: kit ships `SKM_Manny`/`SKM_Quinn` + `ABP_Manny`/`ABP_Quinn` + full unarmed locomotion set + `BP_Enemy` under `Content/BodycamFPSKIT/Demo/Character/Mannequins/`.
- Animation pipeline: pack anims are Epic (Phoenyx, UE5) / UE4 (RIB Prisoner) skeleton → retarget to MetaHuman skeleton via IK Retargeter (UE4→UE5 Manny hop first for the RIB pack).
- Stencil tags (Map §9): civilian=3, hostile suspect=4 — flip via `SetCustomDepthStencilValue` on hostility only.
