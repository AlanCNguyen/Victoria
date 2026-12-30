Map Standards: Victoria

Owner: Alan Nguyen
Applies to: every map in Victoria, including future maps
Mirror: Docs/MapStandards.md in the repo. The repo copy is what agents and the validation script read. Keep both identical.
How to use this document

    Every map project has one Quality pass issue, reviewed by a human.
    The reviewer checks the map against every section below, through the Camera Feed Standard (see §9), and attaches walk and drive recordings.
    Failures are logged as comments on the Quality pass issue, or as separate bug issues if they need their own fix. Sections that don't apply are noted in a comment with a reason.
    Rules marked (auto) are checked by the validation script and don't need human review.
    A map is done when the reviewer closes the Quality pass issue and the validation script passes clean.
    Re-check each map weekly until driving ships.

Before calling a map done

Run through this list and record what was not checked. Details are in the sections below.

    Read this document and Docs/EnvironmentGameplayStandards.md before changing the map.
    Run Tools\ValidateAssets.bat on each changed kit with the map, and Tools/AuditSurfaces.py. Resolve errors and account for reviews.
    Run Tools/AuditDestructibles.py on the map with every actor loaded (all World Partition cells): walls and doors are destructible, clutter breaks (untyped finishes may mark generically), screens break, and low barriers are reviewed. Resolve failures or record the exception tag, and shoot low walls and each door (Â§7).
    Walk every door and intended route in Play with the player capsule, after the last geometry change. A trace or screenshot from before a change does not count (§2).
    Rebuild the navmesh if the map has NPC areas (§2).
    Check that no new collision is invisible or wider than the art it stands for, including generated wall pieces and hidden proxies (§2).
    Confirm each finish resolves to the intended physical material in game. A material instance must override the parent's (§7).
    Check placed scale: nothing stretched unevenly, props at 1.0 (§1).
    Look at the changed areas through the cel camera feed, inside and outside (§9).
    Check that new vendor content is git-ignored, listed with its source, and covered in Docs/Restore.md (§8).

The "(auto)" tag marks rules meant for script checking. Not all are implemented, so check the rest by hand. The current coverage is listed in the `map-work` skill.

Logging failures as bugs

    Labels: Kind: Bug, Area: Maps, plus the matching Section label (for example Section: Roads). Road and vehicle bugs also get Area: Vehicles.
    Mark the bug as blocking the Quality pass issue.

§1 World metrics

Scale

    Real-world scale: 1 Unreal unit = 1 cm. The world is never scaled down. (auto)
    Characters, vehicles, props, furniture, streets and exterior buildings are at 1.0 scale.
    Check new assets against a 180 cm mannequin before placing them.
    Natural assets (rocks, foliage, debris) may vary from 0.7 to 1.3, uniform scale only.
    No non-uniform scale on modular architecture. Fix kit pieces at the source instead. (auto)
    Walls and floors that get resized keep even texture density. World-aligned materials are the expected way to achieve that; another method is acceptable if resized pieces stay even.

First-person interior metrics (spaces the player moves through)
Element	Size
Door width	100 to 120 cm
Door height	220 to 240 cm
Corridor width	150 to 250 cm
Ceiling height	280 to 350 cm
Stair rise	17 to 18 cm, with ramp collision under stairs

    Interiors may be 1.1 to 1.25 times real size. Exteriors are not enlarged.
    Cover heights and window sills are designed around an eye-height camera of 165 to 170 cm.

§2 Navigation (on foot)

    Every intended route can be walked from start to end.
    Step height no more than 45 cm. Walkable slopes no steeper than 44°.
    No invisible blockers on intended paths.
    Doorways are clear: no wall, trim or prop collision inside an opening. Re-walk after regenerating any wall or facade.
    The navmesh covers every NPC area and is rebuilt before testing.
    Chokepoints and sightlines are deliberate, not accidental.
    Tight first-person corridors stay off the road network.
    The player can't get stuck anywhere they can reach. Every reachable spot has a way back.

Passes when: the full route is walked through the Camera Feed Standard and recorded, with no stuck spots or blockers.
§3 Roads and vehicles

Driving isn't implemented yet. Every map is built so vehicles can be added later without rework.

Scale and layout

    Lane width at least 3.5 m. Two-lane roads 7.5 to 9 m.
    Shoulders and parking lanes 2.5 m.
    Intersection corner radius at least 8 m. Turnaround radius at dead ends at least 15 m.
    Road grade no steeper than 12%.
    Overhead clearance (tunnels, bridges) at least 5 m.
    Straight run before any sharp turn at least top speed (m/s) × 3 seconds.
    No drivable route narrower than twice a vehicle's width.
    Every dead end is either U-turnable or deliberately unreachable by car.
    Pull-offs or parking with 1.5 m clearance wherever a vehicle can spawn.
    Landmarks at the ends of long straights.

Roads as data

    Every road is authored as data, never baked into bare meshes: each road carries lane count, direction, speed limit, road class, stop lines and crosswalks. (auto)
    That road data is the single source for HUD lane lines, the segmentation overlay, the generated road meshes and future AI traffic.
    Landscape Spline or Spline Mesh components are the mechanism today; another authoring tool is acceptable if it delivers the same data and generated output.
    Road meshes generated from splines get stencil value 1 (see §9).
    The full road network is built now. Roads for later are blocked with the DrivingLocked Data Layer, not left unbuilt.

Collision

    Road collision is continuous and smooth, with seams aligned within 1 cm.
    Curbs are 10 to 15 cm high, beveled or sloped in collision, with driveway cuts about every 30 m.
    Nanite fallback collision is checked on all road meshes.
    Landscape collision mip level is 0 on all drivable ground.
    Vehicle and VehicleBlocker collision channels are applied. Use VehicleBlocker at gaps meant for people on foot only.
    Props near roads are tagged as breakable or solid.
    Grass and small plants have no collision. Trees and boulders use simple collision. (auto)
    No complex-as-simple collision on props near roads.

Surfaces

    Every drivable surface has a physical material, on road materials and landscape layers. (auto)
    Required set: PM_Asphalt_Dry, PM_Asphalt_Wet, PM_Concrete, PM_Gravel, PM_Dirt, PM_Mud, PM_Grass, PM_Sand, PM_Metal_Grate.

AI and navigation

    Roads are excluded from NPC wander zones.
    Crosswalks have their own NavArea.

Passes when

    A test vehicle drives every road at top speed with no snags, holes or pop-in. The drive is recorded through the Camera Feed Standard.
    The vehicle can reverse out of every off-road corner it can get into.
    No actor on a road has non-uniform scale. (auto)

§4 Lighting and atmosphere

    Physical light units and EV100 exposure throughout.
    One clear key light (sun or dominant source) per area.
    Auto-exposure uses the project's slow adaptation settings. No per-map overrides without approval.
    No light leaks through walls or seams.
    Small enclosed rooms are checked for Lumen leaking.
    Very dark interiors are not placed right next to roads.
    Lumen and Virtual Shadow Maps are checked on target hardware.
    Time of day and weather states for the map are listed in the map project description.
    Lighting is judged through the Camera Feed Standard (see §9), not in the raw editor viewport.

Passes when: the map is walked and driven through the Camera Feed Standard on target hardware, with no leaks or broken exposure.
§5 Performance and streaming

Streaming

    World Partition loading range at least (top speed m/s × 5) + view distance, with a minimum of 384 m.
    HLODs are built and checked from road distances.
    Large landmarks use a separate long-range grid so skylines don't pop in.
    wp.Runtime.BlockOnSlowStreaming is on during testing.

Rendering

    Nanite on all static environment meshes. (auto)
    Distance field resolution is adjusted on heavily scaled meshes.
    The frame budget is met on target hardware both on foot and while driving.
    The frame budget includes the full camera-feed stack: cel shading, the low-res render target and HUD.
    Virtual Shadow Map and Lumen cost are profiled during a drive.
    Profiling captures are taken with the Camera Feed Standard on.

Passes when: a profiling capture from a walk and a drive is attached, within budget.
§6 Audio

    Ambient sound covers the whole map, with no silent zones on intended routes.
    Reverb volumes in interiors, tunnels and underpasses.
    Footstep surfaces match physical materials. Every physical material has a footstep sound.
    Audio attenuation distances are at real-world scale.

Passes when: the full route is walked and driven with audio, with no gaps or wrong surfaces.
§7 Gameplay and scripting

    Environment Gameplay Standards (Docs/EnvironmentGameplayStandards.md) applies to every new or revised map, asset kit and import. Apartment 3B is the reference scene, not a runtime dependency.
    Assign physical materials to reusable finishes; specify the collision core of composite walls and door leaves. Test penetration, hard cover and both faces of each new assembly.
    A material instance with its own physical material sets override_phys_material, or it silently uses the parent's.
    Every interior wall, column and playable door is destructible (Environment Gameplay Standards, "Destructible interior walls and doors"). (auto)
    Use BP_Door for playable hinged openings. Check hand contact, collision, latch release, independent hinges and the cleared passage after destruction.
    Localized wall damage follows Environment Gameplay Standards: small-arms surface damage and non-traversable holes only, with independent layers, bounded work/debris and declared query/reset behavior. No structural collapse. Retest cover and intended routes after integration.
    Separate movable items from built-ins. Use VictoriaLooseProp for knockable and fragile objects. Debris must not obstruct the player or navigation.
    Attach the surface audit and gameplay checks from the environment standard to the Quality pass. Record exceptions, including deliberate non-interactive set dressing.
    All objectives can be reached and completed.
    Triggers fire once, in the right place.
    Save and load works anywhere on the map.
    Spawn points are valid, unblocked and off roads unless intended.
    Detection follows §9 tagging rules. Line of sight is checked, and tagged actors behind walls aren't shown.

Passes when: a full playthrough of the map's content is completed, including a save/load in the middle.
§8 Art direction

    New and revised assets follow Docs/AssetCreationStandards.md. Attach the validation report and Docs/AssetAcceptance.md review record for each changed kit to the Quality pass. Check dependencies as well as placed art.
    The house style is cel shading (see §9), delivered entirely through the camera feed — the underlying assets stay realistic.
    Photographic realism, with no stylized or low-detail assets. Vegetation, surfaces, decals and props use Megascans/photogrammetry where a fitting asset exists. Modular architecture may use authored kits (e.g. Downtown West) that match photographic realism — photogrammetry building kits are not required.
    No placeholder assets or untextured meshes. (auto)
    Texture budget: source textures are capped at 2K. 1K usually suffices for props and small surfaces. (auto)
    Do not download 4K/8K tiers. When Fab or another source offers a resolution or quality choice, pick the 2K-or-lower option.
    The project TextureLODSettings cap protects legacy imports above 2K at runtime. A per-texture Maximum Texture Size clamp (2048 or lower) is allowed on project and vendor textures, to meet the budget or reduce memory. Clamp individually or a few at a time, saving between; never batch-edit across many textures. A clamp does not excuse downloading a larger tier when a 2K-or-lower one is offered.
    Changing vendor assets: never overwrite a vendor original to make a variant; make a project copy. Allowed in place, without deleting source data: texture clamps, import settings (sRGB, compression, normal map green channel) and documented post-install tuning. Record each in Docs/VendorContent.md or Docs/Restore.md, or reapply it from a script, because reinstalling the pack undoes it.
    Resizing: scale placed actors within the §1 limits. To change an asset's size permanently, edit a project copy.
    Hero exceptions (player-held items, hero vehicles, close-up hero surfaces) may exceed 2K with owner approval.
    Unused assets are not kept in the project. After installing a pack, prune it to the used variants plus their dependency closure; delete the rest. Packs are reinstallable from Fab.
    Low-tier meshes are the norm. When a source offers quality or poly-count variants, pick the lower one. Placed meshes should carry a real LOD chain (and impostors where offered); high-poly single-LOD meshes are not placed.
    Megaplants/PivotPainter foliage: use the placed variant family only (e.g. Field_01–04_PP) and prune siblings; the embedded source art inside each .uasset is accepted, no strip attempts.
    Decal and prop density is consistent across the map.
    The map reads correctly through the Camera Feed Standard (see §9). Shapes and landmarks are legible at feed resolution.
    The mood matches the brief in the map project description.

Passes when: the art lead signs off after viewing the map through the Camera Feed Standard.
§9 Camera feed and machine vision

The player sees the game through a head-mounted camera. The cel feed uses stepped tones, ink outlines, muted colors and restrained bloom at 75% of native width and height, upscaled to the viewport. Preserve sky gradients and cloud detail. Keep the REC indicator and machine-vision HUD without timestamp or unit text. Every map is built to look right through that camera, not in the raw editor.

Camera position

    Camera at eye height, about 165 to 170 cm. Sightlines, cover heights and window sills are designed for that height.
    The camera points exactly where the player aims. The crosshair is screen centre.

Standard settings

    Review maps through `/Game/CameraFeed/DA_CameraFeed_Cel` with `MI_CameraFeed_Cel` at 75% render scale. See `Docs/CelFeed.md` for comparison settings.
    No per-map changes to camera settings without the owner's approval.
    Screenshots and recordings for any Quality pass are captured through the feed.

Exposure design

    Each map has at least one deliberate dark-to-bright transition (interior to daylight, tunnel exit) where exposure adaptation is visible.
    Transitions don't happen in the middle of combat or other gameplay that needs precise aiming.
    Major sightlines facing the sun are intentional. Keep bright surfaces legible without washing out the sky.
    Practical lights (lamps, signs, screens) are bright enough to bloom through the sensor.

Legibility at feed resolution

    Enemies, interactables and objective markers can be read at the standard 75% render scale from their intended engagement distance.
    Characters contrast with their backgrounds. Avoid placing enemies against busy, high-frequency backgrounds.
    Landmarks are recognizable by silhouette, not fine detail.
    Large areas of high-frequency texture (dense foliage, fine grates, chain-link) are used on purpose. They break up hard under the low-res feed and noise, which helps atmosphere and hurts gameplay readability.

Machine-vision tagging
Stencil value	Class
1	Drivable road
2	Vehicle
3	Pedestrian / civilian
4	Enemy
5	Interactable / objective
6	Damaged wall surface (no detection box, camera ink or kit outline)

    Every detectable actor has the correct stencil value and class tag. (auto)
    Detectable actors have accurate bounds, with no oversized bounds from attached effects or hidden components.
    Walls and solid cover block detection line of sight. Glass and foliage are tagged with whether they block it.
    HUD labels use the class name, not the asset name.

Motion

    Moving actors (vehicles, doors, physics props, characters) write motion vectors, so the feed's temporal effects and anti-aliasing react to them.
    Animated set dressing (fans, flags, screens) uses the correct mobility, so it writes velocity. (auto)

Autofocus

    Surfaces the autofocus trace hits (walls, props, characters) have collision on the visibility channel, so focus doesn't jump through them.

Passes when

    The map is walked and driven through the Camera Feed Standard, and the recording is attached.
    Enemies and objectives can be read at engagement distance.
    At least one exposure transition is visible and works.
    Detection boxes appear on every tagged class, and none appear through walls.

Done once for the project

These live in the Map tooling project, not in individual maps:

    Chaos Vehicles enabled.
    Physics substepping or async physics tick decided and set.
    Custom Depth-Stencil set to Enabled with Stencil.
    Motion vectors turned on.
    Vehicle and VehicleBlocker collision channels created.
    The physical material set created.
    The stencil table from §9 defined in project settings, consumed by `DrawDetectionBoxes` on the HUD.
    The Camera Feed Standard preset created and saved: `DA_CameraFeed_Cel` + `MI_CameraFeed_Cel`, 75% render scale. KL2 and reference presets retained for comparison.
    A test vehicle, plus a debug key that teleports it to the player.
    The validation script, run in CI on every map change.
    This document mirrored to Docs/MapStandards.md, with an AGENTS.md entry so agents follow it.

Validation script checks

The script fails the build on any of these:

    Non-uniform scale on modular architecture or on actors on roads
    Missing collision on solid meshes
    Collision on grass and small plants
    Missing physical materials on drivable surfaces
    Road meshes not generated from a spline
    Missing Nanite on static environment meshes
    Placeholder or untextured assets
    Detectable actors missing a stencil value or class tag
    Moving actors with the wrong mobility (no velocity output)
    Textures over 2K without a Max Texture Size clamp to 2048 (approved hero exceptions excepted)
    Installed vendor packs containing variants not referenced by any map or kept asset

Changing this document

    The owner approves all changes.
    Change this document first, then the repo mirror, then templates and the validation script.
    Templates don't update open issues. After a change, comment on affected open Quality pass issues saying which rule changed.
    Record each change below.

Change log

    Bounded occupancy prototype (2026-12-29): Environment Gameplay Standards now requires explicit source/resolution/fallback contracts, fixed resource budgets, cross-tile connectivity, conservative completed-state queries and beyond-cap verification. Runtime partitions need not be authored by artists. This does not approve arbitrary-room conversion or production performance.

    Destructible interiors (2026-12-29): interior walls, columns and playable doors must be destructible; perimeter walls and recorded structures are tagged exceptions. Audited by Tools/AuditDestructibles.py. Existing maps are not yet converted.

    Hit marks (2026-12-29): posters, props, objects, televisions and computers show material-appropriate bullet holes or cracks; see Environment Gameplay Standards.

    Stencil 6 (2026-12-29): damaged wall surfaces are excluded from camera ink, kit outlines and detection boxes, at the owner's request to remove post-impact outlines.

    Localized wall damage (2026-12-29): added small-arms-only scope and cross-reference for layer, collision/query, runtime-budget, reset and acceptance requirements. Structural collapse and automatic traversable breaches are excluded.

    K&L2 standard: review preset changed from the bodycam "Camera Feed Reference" to the Kane & Lynch 2 camcorder look (`DA_CameraFeed_KL2` + `M_CameraFeed_KL2`, 480p render target). "Camera Feed Reference" renamed "Camera Feed Standard" throughout. Macroblock, scanlines and HUD stamp text are out of the standard; detection boxes and the stencil table stay.
    Cel standard confirmed (2026-12-28): the cel shading preset DA_CameraFeed_Cel + MI_CameraFeed_Cel is the standard. It replaces the K&L2 entry below, which is history.
    Added the pre-completion checklist, script coverage notes, doorway clearance and physical material override rules; filled in the owner.
    Texture clamps allowed (2026-12-28): per-texture Maximum Texture Size clamps and recorded in-place vendor settings are permitted; batch edits and overwriting vendor originals are not.
