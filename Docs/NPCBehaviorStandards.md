NPC Behavior Standards: Victoria

Owner: [name]
Applies to: every AI character in every mode and map — suspects and non-hostile NPCs
Mirror: Docs/NPCBehaviorStandards.md in the repo. The repo copy is the master.
Tuning asset: DA_NPCBehavior. All values live here. Nothing is hard-coded.
Design intent

Victoria is a realistic, tactical FPS about solo bounty hunting. NPC encounters are confrontations first and firefights last:

    Every NPC is a person with a read on the player. Compliance is a skill the player works, not a coin flip the game makes.
    The player is alone. Controlling a scene — moving civilians out, talking a suspect into cuffs — is the core challenge, and winning it quietly is the intended power fantasy.
    NPC behavior must always be readable. The player can tell what an NPC is about to do from posture, voice and the machine-vision HUD before it happens.
    Emotions escalate believably. Fear and anger never spike for no reason, and the player's actions are always the reason.
    Stealth and de-escalation are never unfair. A scene the player manages well stays managed; random betrayal rolls are not allowed.

How to use this document

    Values are target ranges. The current value of each lives in DA_NPCBehavior.
    Changing a value inside its range only needs a playtest note. Moving a range needs the owner's approval and a change log entry.
    Rules marked (auto) are checked by automated tests in the Behavior Gym map.
    Values that affect the player or maps (interaction range, noise, stencil tags) must match Player Movement Standards and Map Standards. Change all affected documents together.

§1 NPC classes
Class	Hostile behavior	Compliance outcome
Suspect	The bounty target. Armed or able to arm itself. May fight, flee or surrender.	Surrender → cuffed → captured. Objective progress.
Civilian	Non-hostile. Witnesses, residents, bystanders. Civilians never attack the player.	Complies with commands, or becomes Defiant (see §7).

    Whether an NPC starts as a suspect or civilian is set per spawn. A civilian never promotes to suspect mid-scene, and vice versa.
    NPCs carry stencil 3 (pedestrian / civilian) or stencil 4 (enemy) per Map Standards §9. The tag changes only when a suspect goes hostile, never silently. (auto)

§2 Emotion model

Every NPC tracks three dials, each 0 to 100:

Dial	Drives	Decay
Trust	Belief that the player is in control and fair. Unlocks reliable compliance.	Slow drift toward the NPC's baseline when unstimulated.
Fear	How threatened the NPC feels. Buys compliance cheaply, at the cost of predictability.	Fastest decay once the stimulus is gone.
Anger	Resentment at the player. Destroys compliance and drives attack.	Slowest decay. Above its High band, anger decays to the band's edge and stays there while the scene is live.

Bands
Level	Trust	Fear	Anger
Low	0 to 30	0 to 30	0 to 30
Moderate	31 to 60	31 to 60	31 to 60
High	61 to 100	61 to 100	61 to 100

    Dominant emotion: the highest dial, after per-class weighting (§8). The dominant emotion picks the NPC's behavior mode. (auto)
    Baselines and starting values come from the NPC's personality archetype (§10) and the scenario.
    All deltas are applied through the tuning asset — no emotion changes in code or per-asset overrides. (auto)

§3 Compliance model

Each command the player issues produces a compliance score:

    Compliance = Trust + (Fear × FearWeight) − (Anger × AngerWeight) + CommandModifier, clamped 0 to 100. (auto)

    FearWeight: 0.5 to 0.7. Fear buys moderate compliance — never full.
    AngerWeight: 0.8 to 1.0. Anger cancels trust almost point for point.
    CommandModifier: per command, per tone (§4).
    If anger is the dominant emotion, compliance is forced to 0 for everyone. (auto)
    A command succeeds when the compliance score meets or beats the NPC's Resolve (a per-NPC stat, 0 to 100, from archetype). Marginal success is allowed: score within 10 points of Resolve produces a slow, grudging compliance.

Trust is the only dial that produces clean compliance. Fear produces compliance with erratic side-effects (§6). Anger produces refusal or attack (§7).

§4 Commands

The player issues voice commands through a contextual prompt (shout or spoken tone) on a targeted NPC within earshot.
Command	Tone	Typical target	Result on success
"Show me your hands"	Shouted	Suspect	Hands raised, movement stops. First step of a surrender.
"Get down"	Shouted	Both	Kneels or goes prone.
"Move away / Clear the area"	Spoken or shouted	Both	Paths to the nearest marked exit point and leaves the scene.
"Come to me"	Spoken	Suspect	Walks to the player for arrest.
"Stay / Don't move"	Spoken	Both	Halts in place.
"Calm down"	Spoken	Civilian	Shaves 5 to 15 off Fear over a few seconds; small Trust gain.

    Commands need line of hearing: same noise rules as AI hearing in Player Movement Standards §11. (auto)
    Issuing commands inside interaction range (1.5 to 2.0 m, Player Movement Standards §8) adds a proximity bonus; shouting adds fear but costs trust (§9).
    Repeating an ignored command has diminishing effect, and repeated shouting feeds anger. (auto)

§5 Trust

High trust is the only mechanic that produces clean, reliable movement compliance — including the order to leave a crime scene.

    Trust ≥ 60: move-away commands are accepted without a compliance roll. The NPC walks a direct route to the exit point, at walk pace, without erratic detours. (auto)
    Trust also raises every other command's success margin and removes the grudging-compliance penalty.
    Trust is built by: spoken (not shouted) commands, a holstered or lowered weapon, keeping respectful distance, time spent non-violent, and honoring compliance — never attacking a compliant NPC.
    Attacking, injuring, or pointing a weapon at a compliant NPC is a heavy trust penalty on every NPC who can see it, not just the victim. (auto)

§6 Fear

Fear makes NPCs moderately more compliant and markedly less predictable.

    Fear ≥ 60: the fear weight in §3 applies, and each command carries an erratic-behavior chance of 20 to 40%, scaled by fear. (auto)
    Erratic outcomes (weighted table in DA_NPCBehavior): freeze in place, bolt in a random direction, scream, collapse and cower, or comply wrong — for example running deeper into the crime scene instead of away from it.
    Comply-wrong results must never path an NPC somewhere unreachable or unsafe to recover. The navigation system re-issues a valid destination after the erratic move. (auto)
    Screams and visible panic are contagious: NPCs within earshot gain a small fear delta. (auto)
    Critical fear (above ~85) risks shutdown: the NPC stops responding to commands entirely and must be physically guided or left alone. Fear compliance is an inverted U — useful in the middle, useless at the top.

§7 Anger

Anger removes compliance entirely and, for suspects, starts fights.

    While anger is the dominant emotion, compliance is 0 (§3). Commands are refused with visible, voiced defiance.
    Angry civilians become Defiant: they hold their ground, argue, approach the player, physically obstruct movement, or call other NPCs into the scene. They still never attack.
    Defiant civilians block the player's scene control: they can follow, crowd doorways, and re-enter an area they were ordered out of. (auto)
    Suspects at anger ≥ 60 roll a hostility check: armed suspects attack, unarmed suspects attack or bolt for a weapon. (auto)
    Suspect attacks are committed, not twitchy: a hostile suspect telegraphs (posture change, weapon draw) for 0.5 to 1.0 s before the first shot or swing, so a watchful player can react. (auto)
    A suspect who attacks does not de-escalate back to compliance while anger stays High. Surrender is possible again only after anger decays to the band edge (§2).

§8 Suspects: fight, flight or surrender

When confronted, a suspect resolves one of three outcomes using dominant-emotion weighting:

    Suspect weighting: Anger × 1.2, Fear × 1.0, Trust × 0.8. Suspects lean toward fighting. (auto)
    Anger dominant → hostile decision (§7).
    Fear dominant → flee if an escape route exists; cornered suspects may panic-fight instead (erratic, §6).
    Compliance check passed → surrender: hands up, knees down, cuffable within interaction range.
    A cuffed suspect is secured: emotions freeze, and the suspect waits or follows at close range per the arrest flow. Securing a suspect ends its participation in the scene. (auto)

§9 What moves the dials

Deltas are target ranges in DA_NPCBehavior, applied per visible/audible event.
Player action	ΔTrust	ΔFear	ΔAnger
Spoken command	+2 to +5	0 to +5	0
Shouted command	−2 to −5	+10 to +20	+5 to +10
Weapon raised / aimed at NPC	−5 to −10	+15 to +30	+10 to +20 (suspects)
Weapon lowered / holstered	+5 to +10	−10 to −20	0
Shot fired nearby	−10	+30 to +50	+20 to +40 (suspects)
NPC injured	−20	+40 to +60	+40 to +70 (suspects)
Point-blank proximity (< 1 m)	−5	+10	+10
Peaceful time, per 10 s	+1 to +3	−5 to −10	−2 to −4
Suspect cornered (no escape route)	—	+20	+20
Compliant NPC honored (not harmed)	+5 to +10	—	−5

§10 Personality archetypes

Every NPC rolls one archetype at spawn; archetypes shift baselines and weights. Ranges live in DA_NPCBehavior.
Archetype	Baseline shift	Notes
Composed	+Trust, −Fear	Reliable compliers; slow to panic.
Timid	+Fear, −Anger	Compliant quickly but erratic; screams often.
Stubborn	+Resolve, +Anger	Needs more effort; resents being ordered.
Hotheaded	+Anger	Short fuse; shouting at them is dangerous.

    Archetypes are never visible labels; the player reads them from voice and behavior.

§11 Readability and feedback

    Every behavior mode has a distinct posture and animation set, readable through the Camera Feed Reference at engagement distance (Map Standards §9). (auto)
    Every command, refusal, panic and attack is voiced. Voice lines carry tone: compliant, grudging, panicked, defiant.
    The machine-vision HUD shows the class tag (stencil 3 or 4) and may show a behavior-state tag (compliant, fleeing, hostile). It never shows raw emotion numbers.
    A suspect's hostility telegraph (§7) is readable at combat distance: the player who is paying attention is never shot by surprise from a scripted flip. (auto)

§12 Agreement with other documents
Value	Behavior	Other doc
Interaction / command range	§4: 1.5 to 2.0 m proximity bonus	Movement §8 interaction range
Noise and AI hearing	§4 line of hearing	Movement §11 noise radii
Civilian stencil	§1: 3	Map §9 tagging
Hostile suspect stencil	§1: 4	Map §9 tagging
Engagement readability	§11	Map §9 legibility at feed resolution
NPC walk/flee speeds	Scene paths	Movement §2 (NPCs use the same speed bands)
NPC area coverage	All command targets reachable	Map §2 navmesh coverage

§13 Verification

Behavior Gym map (in the Map tooling project)

    Scripted scenarios that drive each dial through its bands and measure every (auto) rule: compliance curve, erratic rate, hostility telegraph timing, contagion radius, stencil flips.
    Compliance sampled over at least 50 trials per archetype per command; measured rates must land inside the tuned range. (auto)
    A crime-scene scenario with mixed civilians and one suspect, exercised for move-away, defiance, panic and surrender paths.

Automated tests run on every change to behavior code or DA_NPCBehavior. Human review covers feel: believability, readability, fairness and voice performance, by playtest with notes recorded against the matching section.
Changing this document

    The owner approves changes to ranges. Changes within a range only need a playtest note.
    Change the repo copy first, then Linear, then DA_NPCBehavior.
    Anything in §12 changes in all affected documents together.
