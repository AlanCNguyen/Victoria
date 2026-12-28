Player Movement Standards: Victoria

Owner: [name]
Applies to: the player character in every mode and map
Mirror: Docs/PlayerMovementStandards.md in the repo. The repo copy is the master.
Tuning asset: DA_PlayerMovement. All values live here. Nothing is hard-coded.
Design intent

Victoria is a realistic, tactical FPS about solo bounty hunting. Movement should feel deliberate, weighty and readable:

    The player is a trained professional, not an athlete or a superhero. Movement is grounded, never floaty or twitchy.
    Speed always costs something: noise, stamina, accuracy or reaction time.
    Careful play is rewarded. Slowing down, leaning and listening beat rushing.
    The player is alone, so stealth and information-gathering matter as much as combat.
    Movement must never fight the player. Weight comes from inertia and commitment, not from input lag.

How to use this document

    Values are target ranges. The current value of each lives in DA_PlayerMovement.
    Changing a value inside its range only needs a playtest note. Moving a range needs the owner's approval and a change log entry.
    Rules marked (auto) are checked by automated tests in the Movement Gym map.
    Values that affect maps (heights, step size, mantle limits) must match Map Standards. Change both documents together.

§1 Character dimensions
Property	Target
Standing eye height	165 to 170 cm (matches Map Standards §9)
Crouched eye height	110 to 120 cm
Prone eye height	30 to 40 cm
Capsule radius	34 to 40 cm
Standing capsule half-height	88 to 92 cm
Max step height	45 cm (matches Map Standards §2)
Max walkable slope	44° (matches Map Standards §2)

    The camera is the character's eyes (robot eyes or camera glasses). It moves with the head, not the capsule centre.
    Changing stance moves the camera smoothly over the stance transition time. It never snaps. (auto)

§2 Locomotion speeds
Mode	Forward speed	Notes
Slow walk	0.8 to 1.0 m/s	Quiet. Held modifier.
Walk	1.4 to 1.7 m/s	Default tactical pace
Run	3.5 to 4.5 m/s	Moderate noise, reduced accuracy
Sprint	5.5 to 6.5 m/s	Loud, weapon lowered, drains stamina
Crouch walk	1.0 to 1.4 m/s	
Slow crouch	0.5 to 0.7 m/s	Near silent
Prone crawl	0.3 to 0.5 m/s	

Direction multipliers (applied to the speed above)

    Strafe: 85 to 90% of forward speed
    Backward: 60 to 70% of forward speed
    Sprint only works within ±45° of forward. (auto)

Rules

    Each speed is within its range when measured in the Movement Gym. (auto)
    Speed modes are distinct enough that the player can tell them apart by sound and camera motion alone.

§3 Acceleration and inertia
Property	Target
Time from stop to walk speed	0.2 to 0.3 s
Time from stop to run speed	0.35 to 0.5 s
Time from sprint to stop	0.4 to 0.6 s
Direction reversal at run speed	0.4 to 0.6 s
Air control	Minimal: 5 to 10% of ground control

    The character responds to input on the very first frame. Inertia shapes the speed curve, but it never delays the start.
    Changing direction at speed carries visible momentum (a small camera sway, a footstep plant).
    Walking stops quickly enough for precise positioning at corners and doorways.

§4 Stances
Stance	Transition time	Notes
Stand ↔ Crouch	0.25 to 0.35 s	
Crouch ↔ Prone	0.6 to 0.9 s	Committed. Can't be cancelled halfway.
Stand → Prone	0.8 to 1.2 s	Through crouch

    The player can't stand up into a ceiling. The game checks headroom first and blocks the change with a clear cue. (auto)
    Prone is blocked on slopes steeper than 30° and in spaces too short for the body.
    Stance changes make noise according to surface and speed (see §10).

§5 Leaning and peeking
Property	Target
Lean angle	15 to 20°
Lean sideways offset (eye position)	25 to 35 cm
Lean in or out time	0.15 to 0.25 s

    Leaning works standing and crouched. Prone uses a smaller roll.
    Leaning is blocked by walls. The eye can never pass through geometry. (auto)
    Movement speed while leaning is capped at walk speed.
    Hold and toggle options are both available.
    Leaning around cover exposes only the head and weapon. The character's hitbox matches what the camera shows. (auto)

§6 Stamina and load

Stamina
Property	Target
Full sprint duration	8 to 12 s
Delay before stamina regenerates	1.0 to 2.0 s
Full recovery time from empty	6 to 10 s

    Sprinting, mantling and climbing drain stamina.
    Low stamina increases weapon sway and slows aiming. It never stops the player from walking.
    Stamina is shown through breathing audio and weapon sway, not a HUD bar. The machine-vision HUD may show a readout if the design adds one.

Load (if a carry weight system is used)

    Weight reduces top speed, acceleration and sprint duration on a smooth curve. Gear changes feel noticeable but are never crippling.
    At maximum load, the player still reaches at least walk speed.

§7 Traversal

Jump

    Jump height: 30 to 45 cm. Jumping is for small hops, not climbing. Vault and mantle handle obstacles.
    Jumping costs stamina and makes noise.
    Weapon accuracy is heavily reduced while airborne.

Vault and mantle
Obstacle height	Action	Time
Up to 45 cm	Step (no action)	—
45 to 110 cm	Vault over, or climb on	0.5 to 0.8 s
110 to 200 cm	Mantle (pull up with hands)	1.0 to 1.5 s
Over 200 cm	Not climbable without a ladder or object	—

    Vault and mantle need a free surface for the hands and enough room for the body on the far side. (auto)
    The weapon is lowered during vaults and mantles. The player can't fire.
    Map Standards cover and window heights fall inside these bands on purpose (see §12).

Stairs and ladders

    Stair movement matches flat ground speed, with no bounce or stutter. (auto)
    Ladder climb speed: 0.5 to 0.8 m/s. The weapon is holstered on ladders.
    Getting on and off a ladder is automatic at the top and bottom.

Falls
Fall height	Result
Under 3 m	No damage, short landing recovery
3 to 6 m	Injury and a longer landing recovery
6 to 10 m	Severe injury
Over 10 m	Lethal
§8 Doors and close-quarters interaction

    Doors can be opened by small steps (cracked open to peek), opened fully, or closed. Opening speed follows input, so a slow push is quiet.
    Kicking or bashing a door open is fast and loud.
    Door interaction works while crouched and while leaning.
    Doors never trap the player or push them through walls. Physics doors stop when they hit the player. (auto)
    Interaction prompts appear only when the player is facing the target within interaction range, 1.5 to 2.0 m.

§9 Weapon handling while moving
Property	Target
Aim down sights time	0.25 to 0.45 s, varies by weapon
Sprint to ready-to-fire	0.3 to 0.5 s
Move speed while aiming	Capped at walk speed

    Weapon collision: near walls, the weapon pulls back or tilts up instead of clipping through. It never fires through geometry. (auto)
    Weapon sway increases with speed, low stamina and injury, and decreases when crouched, prone or braced against cover.
    Weapon motion follows body motion with slight lag, giving it weight without slowing aim input.
    Mouse aim is never accelerated or capped by the game. Weight comes from sway and inertia, not from limiting turn speed.

§10 Camera motion and feel

This section works with Map Standards §9. The camera feed effects (resolution, grain, compression) sit on top of everything here.

    Head bob: small and tied to actual footsteps, not a sine wave. Vertical travel 0.5 to 1.5 cm at walk speed, larger at sprint.
    Robot eyes and glasses: slight mechanical settle after fast turns (a small overshoot then return). No lag behind aim.
    Landing: a short camera dip scaled to fall height.
    Stance changes: the camera moves smoothly over the transition time.
    Field of view: default 90°, adjustable from 80 to 110°.
    Camera motion blur: off by default. Per-object blur only.
    All camera motion effects scale with one Camera Motion setting, from 0 to 100%.

§11 Noise and stealth

The player hunts alone, so being heard matters as much as being seen.
Action	Noise level
Slow crouch	Near silent
Slow walk	Quiet
Walk	Low
Run	Medium
Sprint, jump landing, door kick	Loud

    Noise depends on surface. Each physical material from Map Standards §3 has a noise multiplier. For example: gravel and metal grates louder, grass and dirt quieter.
    AI hears noise within a radius set by noise level and surface. Radii live in DA_PlayerMovement.
    Every player noise the AI can hear, the player can also hear. Stealth is never unfair.

§12 Agreement with Map Standards

These values must match between the two documents:
Value	Movement	Maps
Standing eye height	§1: 165 to 170 cm	§9 Camera position
Step height	§1: 45 cm	§2 Navigation
Walkable slope	§1: 44°	§2 Navigation
Low cover (crouch to peek over)	Crouched eye 110 to 120 cm	Cover 90 to 100 cm
High cover (full concealment)	Standing eye 165 to 170 cm	Cover over 175 cm
Vaultable obstacle	§7: 45 to 110 cm	Window sills and low walls
Mantleable obstacle	§7: 110 to 200 cm	Ledges, crates, walls
Door width	Capsule radius 34 to 40 cm	§1: 100 to 120 cm
Surface noise	§11	§3 physical materials
§13 Options and accessibility

    Hold or toggle for sprint, crouch, lean, aim and slow walk.
    Camera Motion setting (§10), FOV slider, motion blur toggle.
    Full key rebinding, plus controller support with adjustable dead zones and curves.
    Optional auto-mantle when moving into a climbable ledge.

Verification

Movement Gym map (in the Map tooling project)

    Timed lanes to measure every speed in §2 and every acceleration time in §3.
    A stair set, slope set, step set and ladder.
    Obstacle walls at every height boundary in §7.
    Cover pieces at Map Standards heights.
    Doors, tight corridors and ceilings for the stance and lean checks.

Automated tests check every (auto) rule in the Movement Gym on every change to movement code or DA_PlayerMovement.

Human review covers feel: weight, readability, comfort and fun. It's done by playtest, with notes recorded against the matching section.
Changing this document

    The owner approves changes to ranges. Changes within a range only need a playtest note.
    Change the repo copy first, then Linear, then DA_PlayerMovement.
    Anything in §12 changes in both this document and Map Standards together.