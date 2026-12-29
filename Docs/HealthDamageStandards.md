Health and Damage Standards: Victoria

Owner: [name]
Applies to: the player character and every damageable NPC in every mode and map
Mirror: Docs/HealthDamageStandards.md in the repo. The repo copy is the master.
Tuning asset: DA_HealthDamage. All values live here. Nothing is hard-coded.
Related: Docs/PlayerMovementStandards.md (§7 falls), Docs/NPCBehaviorStandards.md (§9 injury deltas), Docs/NPCModelStandards.md (shared skeleton for ragdoll)

Design intent

Victoria is a realistic, tactical FPS about solo bounty hunting. Damage is deliberately simple and lethal:

    One health pool for everyone. The player and every NPC share the same max health and the same damage path. No hidden armor, no protagonist durability.
    Every hit counts. Encounters are short and consequential; being shot is always bad, for anyone.
    Death is final and readable. The player who dies sees a clean game over. An NPC who dies collapses as a body — a ragdoll, never an animation that looks alive.
    Draft 1 stays thin. Location multipliers, armor, bleeding and revive states are all later work, listed in §6 so nothing here blocks them.

How to use this document

    Values are target ranges. The current value of each lives in DA_HealthDamage.
    Changing a value inside its range only needs a playtest note. Moving a range needs the owner's approval and a change log entry.
    Rules marked (auto) are checked by automated tests in the Behavior Gym map.
    Values that affect other documents (fall damage, injury deltas, stencil tags) must match them. Change all affected documents together.

§1 Health pool

Property	Target
Max health	100 (single value, same for player and every NPC)
Starting health	Full

    One shared health component (kit-style actor component, e.g. AC_Health) sits on the player pawn and every NPC pawn. There is one health implementation, not one per class. (auto)
    Health never goes below 0 and never regenerates in draft 1. (auto)
    Nothing outside the damage path (§2) changes health. Fall damage, melee and weapon hits all go through it. (auto)

§2 Damage

    A weapon hit applies that weapon's damage value to the target's health. Per-weapon damage numbers live in a table in DA_HealthDamage — not on the weapon assets and not in code. (auto)
    Damage applies identically to the player and NPCs: same function, same clamp, same events. (auto)
    Each hit fires one damage event carrying amount, source and instigator. The HUD (hit marker), NPC emotion model and audio all listen to that event; nothing reads health changes any other way. (auto)
    Falling damage follows the bands in Player Movement Standards §7 and enters through this same path — a fall applies damage, it is not a separate system. (auto)
    Damage to a dead (0-health) character is discarded; corpses don't take hits or re-fire events. (auto)

§3 Player death

    At 0 health the player dies: input is released, the weapon lowers, and the game-over flow starts within 0.5 s. (auto)
    Game over uses the existing flow: the game-over state offers Retry and Quit to main menu (currently the R-key retry path on BP_VictoriaPlayer). Death is never a silent respawn. (auto)
    A short death transition — fade plus fall-to-ground camera drop, 1.5 to 3.0 s — precedes the game-over screen.

§4 NPC death

    At 0 health the NPC ragdolls: capsule collision off, skeletal mesh simulates physics on the MetaHuman skeleton's physics asset, and the behavior component freezes in the same tick. (auto)
    The ragdoll impulse comes from the killing hit so the body falls away from the shot — no canned death animation. (auto)
    A dead NPC drops its hostile stencil (Map Standards §9 stencil 4) immediately and keeps no machine-vision behavior tag; civilians keep stencil 3. (auto)
    Dead NPCs are permanent scene objects: they stay ragdolled, block nothing but their own body, and never resume behavior or AI tick. (auto)
    A dead suspect still completes its capture objective if the scenario requires a body; the mission system reads the death event, not a cuff state. (auto)

§5 Feedback

    Player taking damage: directional edge flash plus a short camera kick, scaled by damage. No health bar — low health reads as a graded desaturation/vignette below ~30% health, matching the machine-vision HUD language (Map Standards §9).
    Player landing a hit: the kit hit marker (T_HitMarker) with a kill variant on the killing hit.
    NPC taking damage: brief flinch or stagger if a matching animation exists; absent that, damage shows through blood impact FX (kit T_BloodHitImpact) and the NPC §9 emotion deltas — never through floating numbers.
    Every hit and death is audible: impact, body fall. No silent kills.

§6 Out of scope for draft 1

    Hit-location multipliers and headshots, armor and penetration, damage falloff over distance.
    Health regeneration, healing items, downed-but-alive states, and any revive.
    Civilian-kill consequences (mechanically allowed; scoring/fail-state policy is a later draft).
    Friendly fire policy beyond "every hit damages whatever it hits."

§7 Agreement with other documents

Value	This doc	Other doc
Fall damage bands	§2 routes falls as damage	Movement §7 fall heights
NPC injury deltas	§2 one damage event	NPC §9 "NPC injured" row
Hostile stencil on death	§4 clears stencil 4	Map §9 tagging
Ragdoll skeleton	§4 MetaHuman physics asset	NPC Model §2 shared skeleton
Death readability	§4, §5	Map §9 legibility at feed resolution

§8 Verification

    Behavior Gym: scripted shots drive a target NPC through health to 0; checks ragdoll triggers exactly once, behavior freeze, stencil clear and no negative health. (auto)
    Player death: a gym trigger applies lethal damage to the player; checks input release, death transition timing and the game-over path. (auto)
    Event path: a test listener asserts exactly one damage event per hit and zero events after death. (auto)

Automated tests run on every change to damage code or DA_HealthDamage. Human review covers feel: lethality, hit feedback and whether deaths read clearly, by playtest with notes recorded against the matching section.

Changing this document

    The owner approves changes to ranges. Changes within a range only need a playtest note.
    Change the repo copy first, then Linear, then DA_HealthDamage.
    Anything in §7 changes in all affected documents together.
