"""Rebuild magazine presentation after installing the kit and rifle assets, outside PIE."""
import runpy
from pathlib import Path

import unreal as u


TOOLS = Path(u.Paths.project_dir())/'Tools'
KIT = '/Game/BodycamFPSKIT/'
WEAPONS = '/Game/Weapons/'
ANIMS = KIT+'Character/Animations/WeaponAnims/'
assets = u.EditorAssetLibrary
geo = u.GeometryScript_AssetUtils
ok = u.GeometryScriptOutcomePins.SUCCESS
Model = runpy.run_path(str(TOOLS/'RifleGeometry.py'))['Model']


def copy_asset(path,source):
    obj = u.load_asset(path) if assets.does_asset_exist(path) else assets.duplicate_asset(source,path)
    assert obj,path
    obj.modify()
    return obj


def save(obj):
    if isinstance(obj,u.Blueprint):
        assert u.BlueprintEditorLibrary.compile_blueprint(obj)
    assert assets.save_loaded_asset(obj,False),obj


def read(sk,bone):
    mesh = u.DynamicMesh()
    lod = u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA)
    assert geo.copy_mesh_from_skeletal_mesh(sk,mesh,u.GeometryScriptCopyMeshFromAssetOptions(),lod)[1]==ok
    _,valid,idx = mesh.get_bone_index(bone)
    assert valid
    verts = {i for i in range(mesh.get_vertex_count())
             if any(w.bone_index==idx for w in mesh.get_vertex_bone_weights(i)[1])}
    assert verts
    return mesh,verts


def spare(root,name,sk):
    # Extract the finished magazine, including its feed and UV thresholds.
    # The weapon clip exchanges w_sparemag and w_magazine at frame 35.
    mesh,verts = read(sk,'w_magazine')
    for i in range(mesh.get_triangle_count()):
        if mesh.get_triangle_indices(i)[0].x not in verts:
            mesh.delete_triangle_from_mesh(i,True)
    mesh.compact_mesh()
    pose = u.load_asset(ANIMS+'Rifle/Weapon/Anim_Weapon_AmericanRifle_Reload').get_anim_pose_at_frame(
        0,u.AnimPoseEvaluationOptions())
    basis = pose.get_ref_bone_pose('w_magazine',u.AnimPoseSpaces.WORLD)
    mesh.transform_mesh(basis.inverse())
    slots = sk.get_editor_property('materials')
    opts = u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,
        new_materials=[s.material_interface for s in slots],
        new_material_slot_names=[s.material_slot_name for s in slots],enable_recompute_tangents=True)
    obj = copy_asset(root+'SM_'+name+'_Spare',ANIMS+'Rifle/Weapon/SM_RifleMag')
    runpy.run_path(str(TOOLS/'FabMagazine.py'))['preserve_rows'](opts)
    assert geo.copy_mesh_to_static_mesh(mesh,obj,opts,u.GeometryScriptMeshWriteLOD(),False)[1]==ok
    save(obj)
    return obj


def pistol_mesh():
    source = ANIMS+'Pistol/Weapon/SKM_Pistol'
    original = u.load_asset(source)
    mesh,verts = read(original,'magazine')
    points = mesh.get_all_vertex_positions(False)[1].convert_vector_list_to_array()
    # The kit cartridge is a detached island within the magazine, not the
    # Bullet bone. Join coincident vertices across its UV seams.
    def point(i):
        return tuple(round(q,3) for q in points[i].to_tuple())
    edges = {}
    triangles = {}
    for i in range(mesh.get_triangle_count()):
        tri = mesh.get_triangle_indices(i)[0]
        if tri.x not in verts:
            continue
        row = [point(k) for k in (tri.x,tri.y,tri.z)]
        triangles[i] = row
        for v in row:
            edges.setdefault(v,set()).update(row)
    remove = set()
    while edges:
        todo = [next(iter(edges))]
        island = set()
        while todo:
            key = todo.pop()
            island.add(key)
            todo.extend(edges.pop(key,set())-island)
        x,y,z = zip(*island)
        if min(z)>4.2 and max(map(abs,x))<.55 and max(y)-min(y)>2.8:
            remove.update(island)
    assert 60<len(remove)<120, 'Unexpected kit pistol cartridge geometry'
    for i,row in triangles.items():
        if row[0] in remove:
            mesh.delete_triangle_from_mesh(i,True)
    mesh.compact_mesh()
    m = Model(True)
    # The shared 30-position mask uses index 14 for a 17-round magazine.
    m.pistol_round(2,3,(-2.49,0,4.81),30-17+1)
    m.build(target=mesh)
    slots = original.get_editor_property('materials')
    assert len(slots)==2
    opts = u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,
        new_materials=[s.material_interface for s in slots]+
                      [u.load_asset(WEAPONS+'G36/M_G36_'+n) for n in ('Brass','Copper')],
        new_material_slot_names=[s.material_slot_name for s in slots]+['Brass','Copper'],
        enable_recompute_tangents=True)
    sk = copy_asset(WEAPONS+'Profiles/SKM_Pistol_Magazine',source)
    assert geo.copy_mesh_to_skeletal_mesh(mesh,sk,opts,u.GeometryScriptMeshWriteLOD())[1]==ok
    save(sk)
    return sk


def pistol():
    sk = pistol_mesh()
    name = WEAPONS+'Profiles/DA_Pistol'
    if assets.does_asset_exist(name):
        profile = u.load_asset(name)
    else:
        factory = u.DataAssetFactory()
        factory.set_editor_property('data_asset_class',u.VictoriaWeaponProfile)
        profile = u.AssetToolsHelpers.get_asset_tools().create_asset(
            'DA_Pistol',WEAPONS+'Profiles',u.VictoriaWeaponProfile,factory)
    profile.set_editor_property('visible_rounds',17)
    profile.set_editor_property('magazine_exchange_time',.58)
    profile.set_editor_property('empty_magazine_exchange_time',.4)
    save(profile)
    bp = u.load_asset(KIT+'Blueprints/Interactables/Pistol/BP_Weapon_Pistol')
    bp.modify()
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    for handle in handles:
        obj = lib.get_object_for_blueprint(lib.get_data(handle),bp)
        if isinstance(obj,u.VictoriaWeaponComponent):
            break
    else:
        handle,reason = sub.add_new_subobject(u.AddNewSubobjectParams(
            parent_handle=handles[0],new_class=u.VictoriaWeaponComponent,blueprint_context=bp))
        assert not str(reason),reason
        sub.rename_subobject(handle,'WeaponProfile')
        obj = lib.get_object_for_blueprint(lib.get_data(handle),bp)
    obj.modify()
    obj.set_editor_property('profile',profile)
    cdo = u.get_default_object(bp.generated_class())
    assert cdo.get_editor_property('WeaponCapacity')==17
    cdo.set_editor_property('Mesh',sk)
    save(bp)


def build_stanag():
    assert not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
    for name in ('ColtACR','AAI','LR300'):
        root = WEAPONS+name+'/'
        script = 'BuildColtSelector' if name=='ColtACR' else 'Build'+name
        runpy.run_path(str(TOOLS/(script+'.py')))['build_art']()
        sk = u.load_asset(root+'SKM_'+name)
        if name=='ColtACR':
            # The ACR furniture source owns the magazine UVs; propagate
            # rebuilt rows to the equipped Fab mesh as well as the spare.
            runpy.run_path(str(TOOLS/'BuildM16Colt.py'))['build_art']()
            other = u.load_asset(root+'SM_ColtACR_Spare')
        else:
            other = spare(root,name,sk)
        profile = u.load_asset(root+'DA_'+name)
        profile.set_editor_property('visible_rounds',30)
        save(profile)
        bp = u.load_asset(root+'BP_Weapon_'+name)
        bp.modify()
        u.get_default_object(bp.generated_class()).set_editor_property('SpareMagMesh',other)
        save(bp)
        u.log('MAGAZINE saved '+name)


def build():
    build_stanag()
    g36 = runpy.run_path(str(TOOLS/'InstallG36K.py'))
    g36['art']['build']()
    g36['spare_magazine']()
    pistol()
    u.log('MAGAZINE BUILD PASS')


if __name__=='__main__':
    build()
