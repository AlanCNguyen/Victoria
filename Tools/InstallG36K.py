"""Build the G36K game assets in a rendering UE editor outside PIE. No level edits."""
import runpy
from pathlib import Path

import unreal as u


TOOLS = Path(u.Paths.project_dir())/'Tools'
ROOT = '/Game/Weapons/G36/'
AAI = '/Game/Weapons/AAI/'
LR = '/Game/Weapons/LR300/'
assets = u.EditorAssetLibrary
art = runpy.run_path(str(TOOLS/'BuildG36.py'))
OPTIC_MOUNT = (0,-5.05,3.51)
LENS_X = art['EYE_Y']-OPTIC_MOUNT[1]
RADIUS = art['EYE_RADIUS']


def asset(name, template):
    path = ROOT+name
    obj = u.load_asset(path) if assets.does_asset_exist(path) else assets.duplicate_asset(template,path)
    assert obj, path
    obj.modify()
    return obj


def save(obj):
    if isinstance(obj,u.Blueprint):
        assert u.BlueprintEditorLibrary.compile_blueprint(obj)
    assert assets.save_loaded_asset(obj,False), obj


def make_optic():
    # Retain the kit's lens slot and aim socket. The housing is part of SKM_G36K.
    lens = asset('M_G36_3x',AAI+'M_AAI_Lens')
    lib = u.MaterialEditingLibrary
    source = u.load_asset(AAI+'M_AAI_Lens')
    shaders = {n.get_name():n.get_editor_property('code') for n in lib.get_material_expressions(source)
               if isinstance(n,u.MaterialExpressionCustom)}
    for node in lib.get_material_expressions(lens):
        if isinstance(node,u.MaterialExpressionCustom):
            code = shaders[node.get_name()]
            code = code.replace('tan(radians(50.0)) / 4.0','tan(radians(50.0)) / 3.0')
            node.set_editor_property('code',code.replace('/1.935',f'/{RADIUS}'))
        elif isinstance(node,u.MaterialExpressionConstant3Vector):
            x = 4.02 if node.get_editor_property('constant').r>0 else LENS_X
            node.set_editor_property('constant',u.LinearColor(x,0,4.48,1))
    assert not lib.recompile_material(lens)
    save(lens)
    optic = asset('SM_G36_3x',AAI+'SM_AAI_4x')
    model = art['Model']()
    model.turned(5,[(LENS_X,0),(LENS_X,RADIUS+.01)],(0,0,4.48),steps=64)
    model.turned(4,[(LENS_X-.04,RADIUS),(LENS_X-.04,RADIUS+.13),(LENS_X+.11,RADIUS+.13),
                    (LENS_X+.11,RADIUS)],(0,0,4.48),steps=64)
    slots = [optic.get_material(i) for i in range(6)]
    slots[4] = u.load_asset(ROOT+'M_G36_Rubber')
    slots[5] = lens
    opts = u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=slots,
        new_material_slot_names=['KitScope','KitGlass','Shell','Mount','Trim','Reticle'],enable_recompute_tangents=True)
    result = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(model.build(),optic,opts,u.GeometryScriptMeshWriteLOD(),False)
    assert result[1]==u.GeometryScriptOutcomePins.SUCCESS and optic.find_socket('OpticAimPoint')
    save(optic)
    return optic


def spare_magazine():
    # The kit shows a second magazine on w_sparemag during tactical reloads.
    # Convert the seated magazine from rifle space into its bone-local space.
    spare = asset('SM_G36K_Spare', '/Game/BodycamFPSKIT/Character/Animations/WeaponAnims/Rifle/Weapon/SM_RifleMag')
    model = art['Model'](True)
    art['magazine'](model)
    pose = u.load_asset(ROOT+'Anim_G36K_Weapon_Reload').get_anim_pose_at_frame(0,u.AnimPoseEvaluationOptions())
    basis = pose.get_ref_bone_pose('w_magazine',u.AnimPoseSpaces.WORLD)
    inv = basis.rotation.inversed()
    for vertices,normals,_,_ in model.parts.values():
        for i,v in enumerate(vertices):
            vertices[i] = basis.inverse_transform_location(v)
            normals[i] = inv.rotate_vector(normals[i])
    model.rifle = False
    slots = u.load_asset(ROOT+'SKM_G36K').get_editor_property('materials')
    opts = u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,
        new_materials=[s.material_interface for s in slots],
        new_material_slot_names=[s.material_slot_name for s in slots],enable_recompute_tangents=True)
    art['fab']['preserve_rows'](opts)
    result = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(model.build(),spare,opts,u.GeometryScriptMeshWriteLOD(),False)
    assert result[1]==u.GeometryScriptOutcomePins.SUCCESS
    save(spare)
    return spare


def components(bp):
    lib = u.SubobjectDataBlueprintFunctionLibrary
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    data = [lib.get_data(h) for h in sub.k2_gather_subobject_data_for_blueprint(bp)]
    return {str(lib.get_variable_name(d)):lib.get_object_for_blueprint(d,bp) for d in data}


def install():
    assert not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
    sk = art['build']()
    optic = make_optic()
    profile = asset('DA_G36K','/Game/Weapons/Profiles/DA_AR15')
    profile.set_editor_property('visible_rounds',art['CAPACITY'])
    profile.set_editor_property('upper_sight_height',art['UPPER_AXIS']-art['LOWER_AXIS'])
    defaults = profile.defaults
    defaults.set_editor_property('handling',u.load_asset('/Game/Weapons/ColtACR/DA_ACR_Handling'))
    profile.set_editor_property('defaults',defaults)
    layers = dict(profile.attachments)
    layers[u.VictoriaAccessory.SCOPE] = u.VictoriaAttachmentLayer(mesh=optic)
    profile.set_editor_property('attachments',layers)
    runpy.run_path(str(TOOLS/'BuildG36Reloads.py'))['build'](profile)

    gun = asset('BP_Weapon_G36K',LR+'BP_Weapon_LR300')
    pickup = asset('BP_Weapon_Pickup_G36K',AAI+'BP_Weapon_Pickup_AAI')
    live,world = components(gun),components(pickup)
    live['WeaponProfile'].modify()
    live['WeaponProfile'].set_editor_property('profile',profile)
    for part,dropped,xyz in [('OpticSight','PickupOptic',OPTIC_MOUNT),('Muzzle','PickupMuzzle',(0,45,2.05)),
                             ('Grip','PickupGrip',(0,25,-.31)),('Laser','PickupLaser',(-2.5,30,1.2))]:
        for obj in (live[part],world[dropped]):
            obj.modify()
            obj.set_editor_property('relative_location',u.Vector(*xyz))
    cdo = u.get_default_object(gun.generated_class())
    auto = type(cdo.fire_mode).AUTO
    for key,value in [('Name','HK G36K'),('Mesh',sk),('WeaponPickupRef',pickup.generated_class()),
                      ('ScopeSightMesh',optic),('FrontSightMesh',None),('SpareMagMesh',spare_magazine()),('CanAkimbo',False),
                      ('WeaponCapacity',30),('AmmoCount',30),('WeaponFireRate',60/750),
                      ('FireMode',auto),('SelectedFireMode',auto.value),('FireModNotChangable',False)]:
        cdo.set_editor_property(key,value)
    save(gun)
    tool = u.get_default_object(u.BlueprintDslToolset)
    event = 'EventGraph/self.ChangeFireMode'
    graph = tool.call_method('Read',(ROOT+'BP_Weapon_G36K',event,False)).get_editor_property('Dsl')
    assert graph.count('SelectorSingle')==2
    cdo = u.get_default_object(pickup.generated_class())
    sight = u.get_default_object(u.load_asset(AAI+'BP_Weapon_Pickup_AAI').generated_class()).get_editor_property('Item Data AttachmentsSight')
    for key,value in [('Item Data Weapon Data',gun.generated_class()),('WeaponMesh',sk),
                      ('Item Data AttachmentsSight',sight),('Item Data Ammo Count',30),('Item Data Max Ammo',90),
                      ('Material_0',u.load_asset(ROOT+'M_G36_Shell')),('Material_1',u.load_asset(ROOT+'M_G36_Trim'))]:
        cdo.set_editor_property(key,value)
    scope = 'UserConstructionScript'
    source = tool.call_method('Read',(AAI+'BP_Weapon_Pickup_AAI',scope,False)).get_editor_property('Dsl')
    source = source.replace(AAI+'SM_AAI_4x.SM_AAI_4x',optic.get_path_name())
    assert optic.get_path_name() in source
    tool.call_method('Write',(ROOT+'BP_Weapon_Pickup_G36K',source,scope))
    mass = '''(event `self.ReceiveBeginPlay`
  (`parent.ReceiveBeginPlay`)
  (`PrimitiveComponent.SetMassOverrideInKg` (`self.Weapon`) "None" 3.3 true)
  (`KismetSystemLibrary.DelayUntilNextTick`)
  (`VictoriaWeaponLibrary.RefreshPickupMagazine` (`|Self`)))'''
    tool.call_method('Write',(ROOT+'BP_Weapon_Pickup_G36K',mass,'EventGraph/self.ReceiveBeginPlay'))
    save(pickup)
    assert u.get_default_object(gun.generated_class()).weapon_pickup_ref==pickup.generated_class()
    u.log('G36K installed: '+str(sight))


if __name__=='__main__':
    install()
