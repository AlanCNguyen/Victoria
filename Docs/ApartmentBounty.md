# Apartment 3B: live warrant

`/Game/Maps/Apartment` is the editor and game startup map. Its world settings
select `AVictoriaBountyMode`. The menu, ElmStreet and the vehicle pursuit mode
remain separately accessible. This is a single-player test scenario for
SLI-45 through SLI-55, not the Behavior Gym or final MetaHuman integration.

## Playtest

Apartment currently starts with the civilian only. To include the placed
suspect and run the warrant steps below, enter `open /Game/Maps/Apartment?WithSuspect`
in the game console. A normal map load returns to the civilian-only test.

1. Face the resident in the living room. Tap T to send them to the foyer,
   Y to reassure them or K to have them kneel. The resident cannot be arrested.
2. Turn left from spawn toward the kitchen. Look at the suspect and tap T for hands
   up, then T again for knees down. J calls the suspect closer, H asks them
   to stay, and Y is a calm command. Watch the prompt before issuing another
   order. Commands require a clear sightline; aiming down sights adds pressure.
3. Approach within the interaction radius from DA_PlayerMovement, look at
   the kneeling suspect and hold T. Release or look away mid-hold to cancel.
   Successful restraint freezes the emotion dials and switches to escort.
4. Walk back to the inside of the front door. T toggles wait/follow while
   looking at the restrained suspect. Handoff requires both characters in
   range with a clear sightline and follow active. No need to open the door.
5. Killing either occupant fails the warrant. Enter after success or failure
   reloads the level. Player death uses the shared health component's restart.

## Integration notes

- `AVictoriaNPC` is the on-foot character; `AVictoriaSuspectPawn` is the car.
  `DA_NPCBehavior` references the shared movement settings, temporary speech
  and animation clips. Change tuning on the asset, not the placed actors.
- The map uses a dynamic Recast mesh with a 4 cm standard cell size so its
  erosion pass preserves the narrow routes. Check the route from the range
  to the front door after changing agent dimensions, furniture or navigation settings.
- The kit's Blueprint blood-hit branch doesn't apply its enemy damage to
  arbitrary character classes. `UVictoriaNPCMesh` uses attached kit blood
  impacts to submit point damage with the equipped weapon as causer. This
  assumes the current kit's decal name and one hit per weapon frame per
  victim. Retest if changing kit, weapon attachments, shotgun pellets or
  decal spawning. Hearing uses the equipped weapon's `AmmoCount` decrease.
- Test assets: Manny and Quinn, custom surrender, kneeling and restraint
  tracks on the kit skeleton, synthesized scratch dialogue. Full archetype
  sampling, panic variants, armed combat, final performances and the
  Phoenyx/Prisoner-to-MetaHuman retarget pass remain separate work.
