"""Motel furniture pass after PinecrestFinishes. Use -HubRestoreFab for local assets only."""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
from BuildDoorHardware import read
from PinecrestHub import LEVEL, ROOT, R, V, actors, asset, configure, fixed, lib, me, mp, put, save, surface
from PinecrestRooms import CHAIR_ROOMS, SEATING, rooms, verify


LOCAL = ROOT+'Vendor/'
FREE = '/Game/FreeFurniturePack/Meshes/SM_'
OLD = '/Game/OldFurniturePack_01/'
FINISH = '/Game/Env/Pinecrest/Finishes/MI_Pinecrest_'


def chair_finish():
    channels = [
            ('diffuse','D','COLOR',mp.MP_BASE_COLOR), ('normal','N','NORMAL',mp.MP_NORMAL),
            ('roughness','R','MASKS',mp.MP_ROUGHNESS)]
    # Restore ignored textures before loading the tracked material on a clean checkout.
    for channel,suffix,_,_ in channels:
        path = LOCAL+'Textures/T_Hub_Spindle_'+suffix
        if not lib.does_asset_exist(path):
            tex = lib.duplicate_asset(OLD+'Textures/T_TableAndChair_01_'+channel,path)
            if suffix=='R':
                tex.set_editor_property('srgb',False)
                tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
            u.TextureAssetActionsBlueprintFns.resize_texture_source(tex,2048)
            save(tex)
    path = ROOT+'Materials/M_Hub_Spindle'
    if lib.does_asset_exist(path):
        return asset(path)
    mat = surface('Spindle','WoodHard')
    for i,(_,suffix,sampler,prop) in enumerate(channels):
        node = me.create_material_expression(mat,u.MaterialExpressionTextureSample,-450,330*i)
        node.set_editor_property('texture',asset(LOCAL+'Textures/T_Hub_Spindle_'+suffix))
        node.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+sampler))
        assert me.connect_material_property(node,'R' if suffix=='R' else 'RGB',prop)
    return save(mat)


def model(name,dm,materials,core,boxes):
    path = LOCAL+'Meshes/SM_Hub_'+name
    if lib.does_asset_exist(path):
        return asset(path)
    mesh,result = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(
        dm,path,u.GeometryScriptCreateNewStaticMeshAssetOptions())
    assert result == u.GeometryScriptOutcomePins.SUCCESS
    mesh.set_editor_property('static_materials',[
        u.StaticMaterial(material_interface=mat,material_slot_name=key) for key,mat in materials.items()])
    return configure(mesh,core,boxes)


def bed():
    dm = read(asset(FREE+'Modern_Bed_2'))
    assert dm.get_triangle_count()==6883
    # The original single texture atlas combines separate islands for the frame,
    # sheets, pillows, duvet and folded throw. Assign whole islands, not faces.
    pts = dm.get_all_vertex_positions(False)[1].convert_vector_list_to_array()
    links = {}
    triangles = [dm.get_triangle_indices(i)[0].to_tuple() for i in range(dm.get_triangle_count())]
    for tri in triangles:
        for v in tri:
            links.setdefault(v,set()).update(tri)
    ids = {}
    while links:
        todo = [next(iter(links))]
        group = set()
        while todo:
            v = todo.pop()
            if v not in group:
                group.add(v)
                todo.extend(links.pop(v))
        low = min(pts[v].x for v in group)
        top = max(pts[v].z for v in group)
        if top < 35 or low < -120:
            slot = 0
        elif low > 40:
            slot = 3
        elif low > -46:
            slot = 2
        else:
            slot = 1
        ids.update(dict.fromkeys(group,slot))
    assert set(ids.values())=={0,1,2,3}
    for i,tri in enumerate(triangles):
        assert dm.set_triangle_material_id(i,ids[tri[0]],True)[1]
    return model('RoadsideBed',dm,{'Frame':asset(FINISH+'Walnut'),'Sheets':asset('/Game/Apartment/M_Apt_Bedding'),
                 'Quilt':asset(ROOT+'Materials/M_Hub_Mesa'),'Throw':asset(ROOT+'Materials/MI_Hub_Entry')},
                 'Solid',[(-5,-4,18,212,201,30),(-4,-4,46,212,201,27),(-117,-4,72,22,203,79)])


def build():
    chair = model('Spindle',read(asset(OLD+'Meshes/SM_Chair_01')),{'Wood':chair_finish()},'WoodHard',
                  [(0,0,56,52,54,6),(0,-30,84,52,7,51)]+
                  [(x,y,27,7,7,52) for x in (-22,22) for y in (-24,24)])
    table = model('Cafe',read(asset(FREE+'Bed_Table')),{'Brass':asset(ROOT+'Materials/M_Hub_Brass'),
                  'Top':asset(FINISH+'Honey')},'WoodHard',
                  [(0,0,60.5,44,44,1.5),(0,0,1,36,36,2)]+
                  [(x,y,31,7,7,58) for x,y in [(14,0),(-7,12),(-7,-12)]])
    return chair,table,bed()


def seat(number,room,chair,table):
    center = room['Main'].get_actor_location().x
    for i,(dx,y,yaw) in enumerate([(54,-58,-169),(187,-58,169),(121,-57,0)]):
        mesh = chair if i<2 else table
        scale = .86 if i<2 else .91
        b = mesh.get_bounds()
        delta = u.Transform(rotation=R(0,0,yaw)).transform_location(
            V(b.origin.x,b.origin.y,b.origin.z-b.box_extent.z)*scale)
        pos = V(center+dx,y,.3)-delta
        if i==0:
            a = room['Bench']
            comp = put(a,mesh,pos.x,pos.y,pos.z,yaw)
            comp.set_editor_property('surface_decals',{})
            a.set_actor_label(f'Pinecrest {number} '+SEATING[i])
        else:
            a = fixed(SEATING[i],mesh,pos.x,pos.y,pos.z,yaw,number)
        a.set_actor_scale3d(V(scale,scale,scale))


def place(chair,table,mattress):
    bays = dict(rooms())
    assert all('Bench' in room for room in bays.values()), 'Already furnished'
    for number,room in bays.items():
        if number in CHAIR_ROOMS:
            seat(number,room,chair,table)
        center = room['Main'].get_actor_location().x
        a = room['DoubleBed']
        put(a,mattress,center+128,-291,.3,180)
        a.set_actor_scale3d(V(.96,.78,.96))
    for a in actors.get_all_level_actors():
        if a.get_actor_label()=='Pinecrest Settee':
            a.modify()
            a.set_actor_rotation(R(0,0,0 if a.get_actor_location().y < -700 else 90),True)


if __name__=='__main__':
    cmd = u.SystemLibrary.get_command_line()
    assert '-run=pythonscript' in cmd.lower()
    models = build()
    if '-HubRestoreFab' not in cmd:
        saves = u.EditorLoadingAndSavingUtils
        assert saves.load_map(LEVEL)
        wp = u.WorldPartitionBlueprintLibrary
        wp.pin_actors([d.guid for d in wp.get_actor_descs()])
        place(*models)
        verify()
        packages = list(saves.get_dirty_map_packages())+list(saves.get_dirty_content_packages())
        changed = [p for p in packages if 'PinecrestMotel' in p.get_path_name()]
        assert saves.save_packages(changed,True)
        u.log_warning('FURNITURE saved '+str(len(changed)))
