# Apartment

Open `/Game/Maps/Apartment` and play from the foyer PlayerStart.
The level uses Victoria's bounty mode and retains Downtown West drink props.
The assets below are imported into `/Game/Apartment/Salvage`;
they do not require an online service or Fab installation at runtime.

## Poly Haven sources

The assets are [CC0](https://polyhaven.com/license). Models use FBX with
diffuse, DirectX normal and packed ARM (ambient occlusion, roughness, metallic)
maps. The first seven sets below use 2K maps. The other sets use 1K.

| Source | Use |
| --- | --- |
| [Sofa 02](https://polyhaven.com/a/sofa_02) | Living room settee |
| [Electric Stove](https://polyhaven.com/a/electric_stove) | Kitchen range |
| [Painted Wooden Chair 01](https://polyhaven.com/a/painted_wooden_chair_01) | Kitchen table chair |
| [Wood Floor Worn](https://polyhaven.com/a/wood_floor_worn) | Floorboards and timber surfaces |
| [Interior Tiles](https://polyhaven.com/a/interior_tiles) | Kitchen and bathroom tiles |
| [Damaged Plaster](https://polyhaven.com/a/damaged_plaster) | Landing walls |
| [Blue Plaster Weathered](https://polyhaven.com/a/blue_plaster_weathered) | Landing wainscot and cabinet fronts |
| [Coffee Table 01](https://polyhaven.com/a/CoffeeTable_01), [Wooden Table 02](https://polyhaven.com/a/wooden_table_02) | Lounge and kitchen tables |
| [Trashbag](https://polyhaven.com/a/trashbag), [Cardboard Box 01](https://polyhaven.com/a/cardboard_box_01) | Refuse and packing cartons |
| [Vintage Electric Kettle](https://polyhaven.com/a/vintage_electric_kettle), [Pot Enamel 01](https://polyhaven.com/a/pot_enamel_01) | Kitchen appliances and cookware |
| [Alarm Clock 01](https://polyhaven.com/a/alarm_clock_01), [Wall Clock](https://polyhaven.com/a/wall_clock) | Computer nook and kitchen |
| [Throw Pillows 01](https://polyhaven.com/a/throw_pillows_01), [Industrial Wall Lamp](https://polyhaven.com/a/industrial_wall_lamp) | Sofa cushions and entrance light |
| [Rough Linen](https://polyhaven.com/a/rough_linen), [Denim Fabric](https://polyhaven.com/a/denim_fabric), [Cotton Jersey](https://polyhaven.com/a/cotton_jersey) | Sheets, quilts and upholstery |
| [Rough Wood](https://polyhaven.com/a/rough_wood), [Kitchen Wood](https://polyhaven.com/a/kitchen_wood) | Entry paneling and joinery |
| [Metal Plate](https://polyhaven.com/a/metal_plate), [Rusty Painted Metal](https://polyhaven.com/a/rusty_painted_metal) | Hardware, weathered paint and fine surface detail |
| [Dirty Carpet](https://polyhaven.com/a/dirty_carpet) | Entry mat |

## One-bedroom plan

The supplied 770 sq ft plan is oriented with the front door at the top
(-Y). The inside perimeter is X=14..854 and Y=14..866 cm. The bedroom is
southwest, with its closet across the hall from the bath. The laundry
stack and entry closet are between the bathroom and foyer. The open
kitchen has a range on the east wall and a sink and dishwasher facing
the living room across the peninsula.

## Front door

This scene implements the [project environment standard](EnvironmentGameplayStandards.md).
Keep collision core assignments when regenerating walls or leaves. Run
`Tools/InstallSurfaces.py` after rebuilding the Apartment source meshes.

The Apartment folder audit includes materials that are not construction
materials: shared palette colors, food, printed art, wrappers and packaging.
Do not infer wall or door behavior from these. Food messes and printed
decoration are set dressing; loose packaging, books and cartons use their
prop body, not the visible art, for collision. Check the core explicitly if
repurposing these meshes as cover. The folder also includes retired layouts
that are not part of the Apartment playtest.

Unit 3B opens from the foyer onto a shared landing. The `door_apartment_3B`
actor uses `/Game/Blueprints/BP_Door` and `SM_Apt_ThreeB`. Use the kit's
Interact action (default F) to unlatch it and crack it 10 degrees away from
the player. Walk into the panel to push it farther (up to 102 degrees);
stop moving to leave it ajar. F again closes it from the current angle.
Keep both sides clear. The instance's interaction child is scaled
to fit the door face; the kit's default 12 cm target is too small. Unit 3A
and the stairwell exit are decorative; the landing is the map boundary.

`BP_Door` plays `Anim_DoorPush` or `Anim_DoorPull` on the player's linked
`upperbody` instance before opening. The wrist turns at frames 12-17 (30 fps);
`UVictoriaDoorMotion` starts the initial swing at frame 17. Movement pressure
at the panel drives further rotation and plays `Anim_DoorPushThrough` (the
arm motion from OpenPush_WalkIn, without root motion). `Anim_DoorClosePull`
and `Anim_DoorClosePush` use the current leaf normal to select the take and
start closing at frame 13. The closing swing pauses for the player capsule.
For the front, bath and bedroom doors, `DA_DoorHardware` pairs
each original mesh with a stripped leaf and a separate two-sided lever.
At play start `BP_Door` swaps the mesh on the existing component and attaches
the lever at its spindle. The privacy leaves omit the original decorative pins;
only the frame-mounted runtime pins are visible. The lever turns 32 degrees and returns by frame 24.
`UVictoriaDoorAnimInstance` solves the support arm against the moving grip
after weapon animation. `VictoriaDoorGrip` blends hand contact and
`VictoriaDoorTurn` drives the spindle. The interaction trace only finds the
door. The left shoulder must be within reach of the target before playing
the montage. Before moving the hinge, the game also checks the evaluated
glove (midpoint of `middle_02_l` and `thumb_02_l`) against a 4 cm contact
radius. Stepping back during the reach cancels the grip.

## Setting up another hinged door

Use a `BP_Door` instance or child Blueprint per moving leaf. Assign a leaf
mesh without the frame to `DoorAsset`, size the interaction area to the
panel, and set `OpenAngle` to the travel limit. Mesh axes are X through
the slab, Y along its width, Z up. Keep the hinge upright. Place the
actor at the hinge, not the center of the door.

Follow the [door damage standard](EnvironmentGameplayStandards.md#doors-and-passages).
Assign the physical core to the source and any separated leaf. Enable
**Allow CPU Access** on the mesh that takes the cuts, not the lever.
For automatic registered hardware this is the swapped `_Leaf`; for
standalone doors it is `DoorAsset`. Use `PM_WoodSoft` or `PM_WoodHard`
for wooden panels. Do not add a separate Blueprint panel-destruction event.

| Component | Placement |
| --- | --- |
| `Hinge` | Existing swing pivot. By default the mesh starts at its minimum Y edge. A `Hinge` socket on the leaf places that point at the pivot instead, including for a max-Y hinge. |
| `HandlePivot` | Spindle center; local X is the rotation axis. Assign the separate hardware static mesh here, with its origin on the spindle. |
| `Handle` | Child of `HandlePivot`. Place it at the center of the part the glove wraps on the +X face, not on the mounting plate. |
| `PushSurface` | Child of `DoorMesh`. Place it where the open palm braces on the +X face. |

Set **Handle Type** on `HandlePivot` before positioning the markers:

- `Automatic`: uses the registered apartment mesh pairs. Other meshes
  get an estimated latch point and a lever grip. The moving push uses
  the player's approach position unless a `PushSurface` socket exists.
- `Lever`: offset the grip along the lever. The lever depresses 32 degrees.
- `Round Knob`: place the grip on the spindle axis at the knob center.
  The hand and knob twist together by 50 degrees.
- `Pull Bar`: use a fixed vertical grip without spindle rotation.
- `Push Only`: uses the palm and `PushSurface`, with no handle turn.
  The same F-to-release and walk-to-push controls apply.

`Turn Degrees` overrides default travel with a signed angle. For asset-level
reuse, add sockets named `HandlePivot`, `Handle`, and `PushSurface` to the
**leaf** mesh. A socket overrides its corresponding component placement.
Contact points mirror across the slab center on the reverse side. Use a
separate two-sided hardware mesh for visible rotation: sockets do not
separate geometry baked into the slab. Do not give the hardware blocking
collision; the leaf blocks the capsule while the grip uses the contact test.

## Destructible interiors

Interior walls, the painted columns and the screens in the saved map are
destructible assemblies built by `Tools/BuildApartmentWalls.py`. Run it after
any regeneration that restores the solid `Flat*` partitions, then
`Tools/AuditDestructibles.py -DestructibleMap=/Game/Maps/Apartment`.

## Rebuilding and testing doors

To rebake, install Misery Studio's **Door Animation Pack** (Fab `cf8a5376`)
and the tuned Bodycam FPS Kit, build VictoriaEditor, then run
`Tools/BuildDoorInteraction.py` in Unreal outside PIE. This also runs
`Tools/BuildDoorHardware.py` and reparents the gitignored kit's
`ABP_FP_ArmsProcedural` to `VictoriaDoorAnimInstance`. Run `Tools/EnableDoorCuts.py`
in the editor after regeneration to check CPU access for runtime cuts and
add a distance LOD to the high-detail entry leaf. Validate the articulated
assembly with `Tools\ValidateAssets.bat /Game/Apartment/Hardware hero /Game/Maps/Apartment`.
After a kit reinstall
with the generated assets already present, only the reparent, compile and
save are needed for the door hook. Keep the `VictoriaReleaseLeftHand`
curve hook from the weapon profiles installer. To verify, launch a dedicated
Apartment editor with `-DoorPIE -ExecCmds="py <project>/Tools/CheckDoorInteraction.py"`;
look for `DOOR TEST PASS` in the log. The test exits that editor.

## Original props

`/Game/Apartment/Ink` contains the original Orbit and Comet illustrations
and print materials. The taped posters, manga volumes and matching Comet
figure are separate non-blocking meshes. Move the print actors as units:
their materials project relative to actor position along the wall or table
axes, not the mesh UVs.

The computer nook is below the living room window. `OrbitMonitor`
uses a static emissive desktop illustration, not a live UI. The desk, PC,
monitor, input devices and chair can be moved separately. `ScreenGlow` is
the local fill light.

The bedroom's `CollectorCabinet` holds `Cabinet_Arisa`, `Cabinet_Youko`
and `Cabinet_Emily` plus `CometWhite` and `Cabinet_Plan1137` below. These are breakable
`VictoriaLooseProp` actors with separate physics boxes. Move `ShelfStrip`,
`Collectibles` and the figures with the cabinet when rearranging the room.
`CatPrint` above it uses a local material override from `Ink/Bedroom` for
the user-supplied Naruto poster, with the header text removed. The paper
and projection are both 96 cm square. `StarCat` beside the door uses the
supplied Brave New World art at 70 x 87.63 cm, projected on X/Z. Keep
the tape slot separate. The original Comet art is still used elsewhere.

To restore the cabinet models, download the converted GLBs for alex94i60's
Youko (Free/Miko, `a0fd35a4`), Arisa (Free / Unity 3D, `cafc2e64`) and
Emily (Free/Dress/Unity 3D, `1d921bb4`) to the Epic launcher Fab library.
These are the launcher folder ID suffixes. Use Python 3.11 with bpy 4.3,
NumPy 1.26 and Pillow to run `Tools/BakeCabinet.py` (meters to FBX,
one 2K color/opacity atlas per figure). Run `Tools/InstallCabinet.py`
via `UnrealEditor-Cmd Victoria.uproject -run=pythonscript -nullrhi -unattended
-script=<absolute-script-path>` with Apartment closed. It updates the
top row and the lower figure and saves the map. For the lower shelf, also
download the original GLB of 3DAISTOCK's **MODEL FOR THE 2ND PLAN 1137**
(`d3af2b00`), not the similarly named jar model. Set `VICTORIA_LOWER_ONLY=1`
for both steps to rebuild only this figure on its oval stand. Do not redistribute source downloads.
Confirm individual Fab licenses and poster clearance before distribution.

The window-side nightstand holds `BedsideJar`, a single breakable glass
prop containing a miniature. The figure, wooden cover and translucent
shell use three slots on one 9,030-triangle mesh. There is no separate
physics body for the miniature. Keep the jar clear of `Discarded_15`,
`PoppedSoda09` and the lamp. To rebuild, download **2ND PLAN MODEL AI GIRL**
(`6cbc3511`, original GLB) and developrstore's **Glass Jar With Wooden Cover**
(`1e05cb57`, converted GLB) from the licensed Fab library. Use the same
environment and commandlet as above with `Tools/BakeBedsideJar.py` and
`Tools/InstallBedsideJar.py`. The bake normalizes the source dimensions
to a 19 cm jar diameter and 19.7 cm figure and retains 1K color maps.

## Loose props

`AVictoriaLooseProp` instances use a movable `Body` box centered on the
object, with a non-colliding `Visual` mesh offset to compensate for its pivot.
Size the box to the solid part of the object, not protruding details. Place it
just above a supported surface. `OpenChips`, `PoppedSoda` and `Fountain`
actors are loose. The Hot Bird chicken carton, bones, partially eaten meals,
spills, wrappers, dishes and crumbs are static set dressing. The packet,
takeout lid and After Hours print use original artwork with local projection.

The body overlaps the player capsule, blocks world geometry and weapon
traces, and starts asleep. `MassKg` controls how easily the player tips it.
Set `FragmentMesh` to `SM_Apt_Chip` on fragile items, and choose a matching
`FragmentMaterial` and `BreakSound`. Positive damage reduces `Durability`;
hard impacts can also break an object when the normal impulse divided by
mass exceeds `BreakSpeed` (cm/s). A zero threshold disables impact breakage.
Leave `FragmentMesh` empty for sturdy items. Fragments collide with static
surfaces only, expire after 6-9 seconds, and cannot block the player.

The three bath products (`Shampoo`, `Conditioner`, `BodyWash`) are independent
loose actors on the tub ledge, not part of `SM_Apt_SoakingTub`.
`SoakingTub` overrides only the porcelain slot with `Bath/M_Apt_TubPorcelain`.
Its 1K mask packs patches, streaks and grit into RGB. The material places the
drain at actor-relative (1,-1) cm and the waterline at 37 cm; update the
projection if rotating the fixture. Keep the ceramic finish and china decal.

## Bullet impacts

`AVictoriaImpactSurface` uses the bodycam kit's attached `M_Impact_Decal` as
the hit location. The `SurfaceDecals` map on its mesh selects `M_BreachChina`
for cracked glaze or `M_BreachAlloy` for metal by the struck triangle's
material. Unmapped materials retain the kit effect. The vanity, tub, galley
and laundry meshes use complex collision so the weapon hits curved bowls
and taps rather than an invisible counter-sized box. The latest 48 custom
marks per fixture persist until level reload. They are visual damage only,
not holes in collision geometry.
