"""Reapply the Victoria hooks after reinstalling Bodycam FPS Kit. Run in UE 5.9."""
import re

import unreal as u

KIT = '/Game/BodycamFPSKIT/'
RIFLE = KIT + 'Blueprints/Interactables/AmericanRifle/'
COLT = '/Game/Weapons/ColtACR/'
PLAYER = KIT + 'Blueprints/BP_FPCharacter'
NOTIFY = KIT + 'Character/Animations/ANS/AN_WeaponAnim'
ARMS = KIT + 'Character/ABP_FP_ArmsProcedural'
LIB = 'VictoriaWeaponLibrary.'


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise RuntimeError('Kit graph changed; expected one occurrence of ' + before)
    return text.replace(before, after)


def stabilize_optic(text):
    handling = COLT + 'DA_ACR_Handling.DA_ACR_Handling'
    # Tilt can exceed the kit's deadzone limits. Keep the lens on the eye
    # axis in ADS and retain a smaller amount of free aim at the hip.
    component = KIT + 'Blueprints/Components/AC_ProceduralAnimation'
    values = f'(`{component}.ProceduralValues` (`self.BP AC Procedural Animation`))'
    is_acr = f'(== {values} "{handling}")'
    # The C79 sits 15 cm from the camera. Reserve clearance for wall pushback
    # and firing: 1 cm of fore/aft spring in ADS, 4 cm at the hip, where the
    # full 13 cm kick drives the optic through the camera. Camera climb and
    # lateral recoil stay untouched.
    recoil = next(s for s in text.splitlines() if '(set `self.RecoilLocation`' in s)
    if '-4.0' not in recoil:
        source = re.search(r'\(`[^`]+\.RecoilLocation` \w+\)', recoil).group(0)
        aiming = '(`self.IsAiming`)'
        travel = (f'(`KismetMathLibrary.FClamp` (.y {source}) (`KismetMathLibrary.SelectFloat` -1.0 -4.0 {aiming}) '
                  f'(`KismetMathLibrary.SelectFloat` 1.0 4.0 {aiming}))')
        limited = f'(`KismetMathLibrary.SelectFloat` {travel} (.y {source}) {is_acr})'
        vector = f'(`KismetMathLibrary.MakeVector` (.x {source}) {limited} (.z {source}))'
        indent = recoil[:len(recoil)-len(recoil.lstrip())]
        text = replace_once(text, recoil, f'{indent}(set `self.RecoilLocation` {vector})')
    # Full kit pushback (15 cm) places the rear glass inside the camera.
    # Limit only the visual translation, not the obstruction trace.
    wall = next(s for s in text.splitlines() if '(set `self.WallOffset`' in s)
    if handling not in wall:
        source = wall.split('(* ', 1)[1].split(' -1.0)', 1)[0]
        limit = '(`KismetMathLibrary.SelectFloat` 2.5 8.0 (`self.IsAiming`))'
        bounded = f'(`KismetMathLibrary.FClamp` {source} 0.0 {limit})'
        offset = f'(`KismetMathLibrary.SelectFloat` {bounded} {source} {is_acr})'
        text = replace_once(text, wall, replace_once(wall, source, offset))
    strength = f'(`KismetMathLibrary.SelectFloat` (`KismetMathLibrary.SelectFloat` 0.0 0.22 (`self.IsAiming`)) 1.0 {is_acr})'
    blend = f'(`KismetMathLibrary.SelectFloat` 0.55 0.1 (and {is_acr} (`self.IsAiming`)))'
    for key in ('Rotation', 'Location'):
        line = next(s for s in text.splitlines() if f'(set `self.Free Aim Transform {key}`' in s)
        if handling in line:
            continue
        updated = line
        if key == 'Rotation':
            source = line.split('(`self.Free Aim Transform Rotation`) ', 1)[1].split(' 0.1 true)', 1)[0]
            updated = replace_once(line, source, f'(`KismetMathLibrary.RLerp` (struct) {source} {strength} true)')
        text = replace_once(text, line, replace_once(updated, ' 0.1', ' ' + blend))
    return text


def patch_graphs():
    tool = u.get_default_object(u.BlueprintDslToolset)
    changed = []
    base = u.load_asset(KIT + 'Blueprints/Interactables/BP_Item_Base')
    if not u.VictoriaBallistics.install_shot_hooks(base):
        raise RuntimeError('Unexpected Fire_HitScan graph; not saving weapon changes')
    changed.append(base)
    for path, scope in [(PLAYER, 'EventGraph/SwapWeapon'), (PLAYER, 'EventGraph/SpawnPickup'),
                        (NOTIFY, 'Received_NotifyBegin'), (ARMS, 'EventGraph/self.BlueprintUpdateAnimation')]:
        text = tool.call_method('Read', (path, scope, False)).get_editor_property('Dsl')
        if scope.endswith('SwapWeapon'):
            if LIB+'PlayWeaponTransition' in text:
                assert text.count(LIB+'PlayWeaponTransition') == 2
                continue
            # UE 5.9 serializes this enum annotation but rejects it on import.
            # The NewHandPose input already supplies the option type.
            text = text.replace(f' :!type "{KIT}Blueprints/Enums/ENUM_PoseSwap Enum"', '')
            # Split identity transform pins are omitted from the exported DSL.
            text = text.replace(':`TransformScaleMethod`', ':`SpawnTransform` (`KismetMathLibrary.MakeTransform` '
                                '(0.0 0.0 0.0) (struct) (1.0 1.0 1.0)) :`TransformScaleMethod`')
            for event, drawing in [('Unequip', 'false'), ('Equip', 'true')]:
                call = f'(`{KIT}Blueprints/Components/AC_ProceduralAnimation.{event}` (`self.AC_ProceduralAnimation`))'
                extra = f'(`{LIB}PlayWeaponTransition` (`|Self`) (`self.SpawnedItem`) {drawing})'
                text = replace_once(text, call, call + '\n      ' + extra)
        elif scope.endswith('SpawnPickup'):
            grip = '(`.Grip_46_62A21AB489496DC33D1ACDA661CA2D84` (break `' + KIT + 'Blueprints/Structs/ST_Attachments` ' \
                   '(`.Attachments_34_07B0276F4133E43075B4B699D3A93393` (break `' + KIT + 'Blueprints/Structs/ST_Item` ' \
                   '(`' + KIT + 'Blueprints/Interactables/DT_Item.ItemData` (`self.SpawnedItemRef`))))))'
            if '"NewEnumerator5" _returnvalue' not in text and 'grip' in text.lower():
                continue
            text = replace_once(text, '"NewEnumerator5" _returnvalue', grip + ' _returnvalue')
        elif path == NOTIFY:
            if LIB+'ResolveReloadMotion' in text:
                continue
            text = replace_once(text, '(`self.anim`)', f'(`{LIB}ResolveReloadMotion` MeshComp Animation (`self.anim`))')
        else:
            original = text
            if LIB+'SupportHandWeight' not in text:
                source = f'(`{KIT}Blueprints/Components/AC_ProceduralAnimation.LeftHandIK` _bp_ac_procedural_animation_2)'
                text = replace_once(text, source, f'(`{LIB}SupportHandWeight` (`|Self`) {source})')
            # Below 4 fps the kit's unbounded lerp amplifies its previous error
            # every frame, eventually feeding NaNs to the left arm IK solver.
            alpha = '(* (`GameplayStatics.GetWorldDeltaSeconds`) 8.0)'
            if alpha in text and f'(`KismetMathLibrary.FClamp` {alpha}' not in text:
                text = replace_once(text, alpha, f'(`KismetMathLibrary.FClamp` {alpha} 0.0 1.0)')
            text = stabilize_optic(text)
            if original == text:
                continue
        u.log('Weapon profiles: installing ' + scope)
        tool.call_method('Write', (path, text, scope))
        bp = u.load_asset(path)
        if bp not in changed:
            changed.append(bp)
    return changed


def get_profile(path):
    if u.EditorAssetLibrary.does_asset_exist(path):
        return u.load_asset(path), False
    folder, name = path.rsplit('/', 1)
    factory = u.DataAssetFactory()
    factory.set_editor_property('data_asset_class', u.VictoriaWeaponProfile)
    return u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.VictoriaWeaponProfile, factory), True


def create_profiles():
    changed = []
    family, new = get_profile('/Game/Weapons/Profiles/DA_AR15')
    if new:
        rifle = u.get_default_object(u.load_asset(RIFLE+'BP_Weapon_AmericanRifle').generated_class())
        layer = u.VictoriaWeaponLayer()
        for field, source in [('Fire', 'Arms_FireAnimation'), ('Reload', 'Arms_ReloadAnim'),
                              ('ReloadEmpty', 'Arms_EmptyReloadAnim'), ('Melee', 'Arms_MeleeAnimation'),
                              ('WeaponFire', 'WeaponAnim'), ('WeaponEmpty', 'EmptyWeaponAnim'),
                              ('Handling', 'ProceduralValues'), ('ShotSound', 'FireSound'),
                              ('EquipSound', 'EquipSound'), ('UnequipSound', 'UnequipSound')]:
            layer.set_editor_property(field, rifle.get_editor_property(source))
        family.set_editor_property('Defaults', layer)
        family.set_editor_property('Slot', u.VictoriaGunSlot.SLING)
        family.set_editor_property('Attachments', {
            key: u.VictoriaAttachmentLayer(mesh=rifle.get_editor_property(prop))
            for key, prop in [(u.VictoriaAccessory.SCOPE, 'ScopeSightMesh'),
                              (u.VictoriaAccessory.HOLOGRAPHIC, 'OpticSightMesh'),
                              (u.VictoriaAccessory.VERTICAL_GRIP, 'VerticalMesh'),
                              (u.VictoriaAccessory.ANGLED_GRIP, 'AngledMesh')]})
        changed.append(family)
    colt, new = get_profile(COLT+'DA_ColtACR')
    if new:
        colt.set_editor_property('Parent', family)
        changed.append(colt)
    bp = u.load_asset(COLT+'BP_Weapon_ColtACR')
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    for handle in handles:
        obj = lib.get_object_for_blueprint(lib.get_data(handle), bp)
        if isinstance(obj, u.VictoriaWeaponComponent):
            assert obj.get_editor_property('Profile'), 'Existing component needs a Profile'
            return changed
    handle, reason = sub.add_new_subobject(u.AddNewSubobjectParams(
        parent_handle=handles[0], new_class=u.VictoriaWeaponComponent, blueprint_context=bp))
    if str(reason):
        raise RuntimeError(str(reason))
    sub.rename_subobject(handle, 'WeaponProfile')
    obj = lib.get_object_for_blueprint(lib.get_data(handle), bp)
    obj.set_editor_property('Profile', colt)
    changed.append(bp)
    return changed


def compile_and_save(changed):
    for asset in changed:
        if isinstance(asset, u.Blueprint):
            if not u.BlueprintEditorLibrary.compile_blueprint(asset):
                raise RuntimeError('Compile failed: ' + str(asset))
    for asset in changed:
        if not u.EditorAssetLibrary.save_loaded_asset(asset, False):
            raise RuntimeError('Save failed: ' + str(asset))
    u.log('Weapon profiles: installed; assets updated: ' + str(len(changed)))


if __name__ == '__main__':
    compile_and_save(create_profiles() + patch_graphs())
