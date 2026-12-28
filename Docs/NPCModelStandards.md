NPC Model Standards: Victoria

Owner: [name]
Applies to: every on-screen AI character model — suspects and civilians — in every mode and map
Mirror: Docs/NPCModelStandards.md in the repo. The repo copy is the master.
Related: Docs/NPCBehaviorStandards.md (behavior, commands, readability), Docs/MapStandards.md (§1 scale, §8 art budget, §9 camera feed and tagging)

Design intent

Victoria is a realistic, tactical FPS about solo bounty hunting. Character models serve the confrontation fantasy:

    NPCs are few and close. A scene holds a handful of characters, and the meaningful ones are inside command range (1.5 to 2.0 m). Per-character fidelity matters; crowd-scale cost does not.
    The suspect is a specific person. The bounty target must be identifiable — a face the player has seen on the HUD or a photo, not a generic pedestrian.
    Everything is judged through the machine-vision camera feed (Map §9). A model is correct when it reads at feed resolution, not in the raw editor.
    Faces earn their cost inside command range. Beyond it, posture and silhouette carry readability (NPC §11) and the face rig may stand down.

How to use this document

    Values are target ranges. Changing a value inside its range only needs a playtest note. Moving a range needs the owner's approval and a change log entry.
    Rules marked (auto) are checked by automated checks and don't need human review.
    Values that affect other documents (scale, stencil tags, texture budget) must match them. Change all affected documents together.

§1 Model source and classes

Class	Model intent	Distinction
Suspect	The bounty target. One named character per bounty.	Unique face and silhouette — never shares a MetaHuman with another scene character.
Civilian	Witnesses, residents, bystanders.	Varied faces and clothing; no identical twins visible in one scene.

    All shipped NPC models are MetaHumans built in the in-engine MetaHuman Creator. No third-party character packs for shipped NPCs.
    Kit mannequins (SKM_Manny, SKM_Quinn) are allowed only in the Behavior Gym and other test maps — never in shipped maps. (auto)
    Character source assets live in Content/MetaHumans/ (gitignored; re-create or re-assemble on a fresh clone — see AGENTS.md).

§2 MetaHuman assembly and rig

    Assemble with the UE Optimized pipeline — never UE Cine. Tier: Medium for suspects and foreground civilians; Low allowed for background civilians.
    All NPCs share the MetaHuman skeleton. Source animations on other skeletons are retargeted onto it, never the reverse.
    One canonical retarget chain per source skeleton, shared by every NPC:
        UE5 Epic skeleton (e.g. Phoenyx Anim Pack 2) → MetaHuman, via IK Retargeter.
        UE4 skeleton (e.g. Prisoner MocapAnimPack) → UE5 Manny first, then → MetaHuman.
    Retargeted output lives under Content/NPC/Animations/, committed with meaningful names — not the pack's raw dump.
    Mutable is used to merge face/body/clothing components where it cuts component count without breaking LODSync.

§3 Geometry and texture budget

    Textures: 2K maximum, matching Map §8. Download the lowest offered MetaHuman texture tier; the project ini cap (MaxLODSize=2048) is the backstop, not the plan. (auto)
    Hero exception (Map §8): the suspect's face textures may exceed 2K with owner approval.
    Every model ships a real LOD chain (UE Optimized provides one). No single-LOD characters. (auto)
    Triangle counts at LOD0: suspects 60,000 to 120,000; civilians under 60,000. Revisit after the first perf capture.

§4 Runtime performance settings

    MetaHuman component defaults for every NPC:
        Facial Animation LOD Threshold: 0 (suspect) or off (civilians) — the face rig costs the most per character and only earns it inside command range.
        Body correctives, neck correctives and neck procedural control rig: off, or LOD 0 only.
        LODSync governs all sub-meshes together. Forced LOD is never 0 or 1 on more than one NPC at a time.
    Grooms: card or static-mesh hair. Strand grooms only on the suspect hero, with owner approval, and never simulated.
    NPCs outside command range use animation throttling (Update Rate Optimization or the Animation Budget Allocator).
    Target: a live crime scene (1 suspect + up to 4 civilians) holds frame rate on target hardware through the Camera Feed Reference.

§5 Readability and tagging

    Every behavior mode posture (compliant, fleeing, hostile, cuffed) stays readable at engagement distance through the feed — no silhouette-breaking hair, props or clothing that hide hands or knees. (auto where testable)
    Suspect vs civilian is distinguishable by silhouette and wardrobe before the HUD tag resolves. The suspect never wears the same outfit block as a civilian in the same scene.
    Stencil tags follow Map §9 and NPC §1: civilians carry stencil 3; a suspect carries 3 until hostile, then flips to 4 — never silently. (auto)
    HUD labels use the class name, not the asset or MetaHuman name.

§6 Casting and variety

    The suspect is cast deliberately: distinctive face, age and build matching the bounty brief. Reused faces between different bounties need owner approval.
    Civilians pull from a varied pool: at least 4 distinct faces and 4 outfit sets before first ship. Archetypes (NPC §10) may be suggested through wardrobe and grooming, never labeled.
    Clothing fits the setting — contemporary Manchester NH street, photographic realism per Map §8. No stylized, sci-fi or costume pieces.

§7 Naming and organization

    MetaHuman Character assets: MH_<Role>_<Name> under Content/MetaHumans/ (e.g. MH_Suspect_ElmStreetBounty).
    NPC pawn blueprints and DA_NPCBehavior live under Content/NPC/.
    Retargeted animations: Content/NPC/Animations/<SourcePack>/<AnimName>.
    One NPC blueprint per class (suspect, civilian); per-character appearance is set on the instance, not by forking the blueprint.

§8 Agreement with other documents

Value	Behavior	Other doc
Character scale	180 cm mannequin reference, 1.0 scale	Map §1
Texture cap	≤ 2K sources	Map §8
Stencil 3 / 4	Civilian / hostile suspect	Map §9, NPC §1
Readability distance	Posture readable at engagement distance	NPC §11, Map §9 feed
No placeholders in maps	Mannequins only in test maps	Map §8
Command-range face fidelity	Face rig earns cost at 1.5–2.0 m	NPC §4, Movement §8

§9 Verification and quality pass

    Each new NPC model is reviewed through the Camera Feed Reference at its intended engagement distance; the recording is attached to the model's quality issue.
    (auto) checks: texture sizes ≤ 2048, LOD chains present, stencil values set on the pawn's mesh, no mannequin meshes in shipped maps.
    Human review covers: silhouette distinction, posture readability, face fidelity inside command range, and wardrobe fit to the setting.
    A model is done when its quality issue is closed and the (auto) checks pass clean.

Changing this document

The owner approves changes to ranges. Changes within a range only need a playtest note.
Change the repo copy first, then Linear.
Anything in §8 changes in all affected documents together.
