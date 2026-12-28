"""Install the low-tier Quixel furniture for Room 106 from the Fab download cache."""
import json
import os
import shutil
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
from PinecrestHub import LEVEL, PM, R, ROOT, V, actors, asset, configure, lib, me, mp, put, save, tools


DEST = ROOT+'Vendor/Scans'
SCANS = {'Desk': 'yfuodjt', 'Chair': 'yfrhfbf', 'Dresser': 'ybmlafe'}
# Full box dimensions in scan-local cm. Leave the knee space and chair back open.
HULLS = {
    'Desk': [(0,0,74.6,150,75,2.8), (0,0,69,58,67,9),
             (-51,0,36.5,44,70,73), (51,0,36.5,44,70,73)],
    'Chair': [(0,0,43,48,45,10), (0,-20,67,47,8,39), (0,0,22,10,10,34),
              (0,0,5,52,52,10), (-24,0,56,4,36,14), (24,0,56,4,36,14)],
    'Dresser': [(0,0,55,83,41,90), (0,0,101.3,86,43,3),
                (-37,0,5,7,41,10), (37,0,5,7,41,10)]
}


def import_file(source, folder, name, cls):
    path = DEST+'/'+folder+'/'+name
    if cls == u.StaticMesh:
        path += '/StaticMeshes/'+name
    if lib.does_asset_exist(path):
        return asset(path)
    task = u.AssetImportTask()
    task.filename = str(source)
    task.destination_path = DEST+'/'+folder
    task.destination_name = name
    task.automated = True
    tools.import_asset_tasks([task])
    result, = [obj for obj in task.get_objects() if isinstance(obj, cls)]
    assert result.get_name() == name, result
    return result


def scan(name, code):
    cache = Path(os.environ.get('TEMP', ''))/'FabLibrary'
    source, = cache.glob(f'*/*{code}_ue_low_extracted/SM_{code}_tier_3.gltf')
    stage = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))/'PinecrestScans'
    stage.mkdir(exist_ok=True)
    # Standalone low-tier assets must be imported as the first LOD, not as
    # LOD3 of a missing stack. Keep the original buffers, UVs and transforms.
    data = json.loads(source.read_text(encoding='utf-8'))
    assert data['extras']['asset_id'] == code and data['extras']['tier'] == 3
    mesh_name = 'SM_Hub_'+name+'Scan'
    data['nodes'][0]['name'] = data['meshes'][0]['name'] = mesh_name
    del data['meshes'][0]['primitives'][0]['material']
    for key in ('materials','images','textures','samplers','extras'):
        data.pop(key, None)
    buffer = data['buffers'][0]
    shutil.copyfile(source.with_name(buffer['uri']),stage/(mesh_name+'.bin'))
    buffer['uri'] = mesh_name+'.bin'
    gltf = stage/(mesh_name+'.gltf')
    gltf.write_text(json.dumps(data), encoding='utf-8')
    mesh = import_file(gltf, 'Meshes', mesh_name, u.StaticMesh)
    assert mesh.get_num_lods() and mesh.get_num_triangles(0)>500
    bounds = mesh.get_bounds()
    assert 35 < bounds.box_extent.z < 55
    u.log_warning(f'SCAN {name} {mesh.get_num_triangles(0)} {bounds.origin} {bounds.box_extent}')
    return mesh, source.parent/'Textures'


def finish(name, code, directory, core):
    mat_name = 'M_Hub_'+name+'Scan'
    path = DEST+'/Materials/'+mat_name
    if lib.does_asset_exist(path):
        return asset(path)
    mat = tools.create_asset(mat_name,DEST+'/Materials',u.Material,u.MaterialFactoryNew())
    mat.set_editor_property('phys_material',asset(PM+core))
    mat.set_editor_property('used_with_nanite',True)
    for i,(suffix,sampler,compression) in enumerate([('B','COLOR','DEFAULT'),('N','NORMAL','NORMALMAP'),
                                                      ('ORM','MASKS','MASKS')]):
        local = 'T_Hub_'+name+'Scan_'+('D' if suffix=='B' else suffix)
        file = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))/'PinecrestScans'/(local+'.png')
        shutil.copyfile(directory/f'T_{code}_1k_{suffix}.png',file)
        tex = import_file(file,'Textures',local,u.Texture2D)
        tex.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,'TC_'+compression))
        tex.set_editor_property('srgb',i==0)
        tex.set_editor_property('flip_green_channel',i==1)
        save(tex)
        node = me.create_material_expression(mat,u.MaterialExpressionTextureSample,-450,i*315)
        node.set_editor_property('texture',tex)
        node.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+sampler))
        if i<2:
            assert me.connect_material_property(node,'RGB',[mp.MP_BASE_COLOR,mp.MP_NORMAL][i])
        else:
            for channel, prop in zip('RGB',[mp.MP_AMBIENT_OCCLUSION,mp.MP_ROUGHNESS,mp.MP_METALLIC]):
                assert me.connect_material_property(node,channel,prop)
    return save(mat)


def build():
    models = {}
    for name,code in SCANS.items():
        mesh,directory = scan(name,code)
        core = 'Fabric' if name=='Chair' else 'WoodHard'
        mesh.set_material(0,finish(name,code,directory,core))
        models[name] = configure(mesh,core,HULLS[name])
    return models


def place(models):
    saves = u.EditorLoadingAndSavingUtils
    assert saves.load_map(LEVEL)
    wp = u.WorldPartitionBlueprintLibrary
    wp.pin_actors([d.guid for d in wp.get_actor_descs()])
    room = {a.get_actor_label().removeprefix('Pinecrest '): a for a in actors.get_all_level_actors()
            if 547 < a.get_actor_location().x < 1073 and -640 < a.get_actor_location().y < 0}
    assert 'Room 106' in room and '106 Dresser' in room
    for label, key, x,y,z,yaw in [('WritingDesk','Desk',914,-591,.6,0),
                                   ('KitchenChair','Chair',914,-492,.65,168),
                                   ('106 Dresser','Dresser',579,-290,.35,-90)]:
        comp = put(room[label],models[key],x,y,z,yaw)
        comp.set_phys_material_override(asset(PM+('Fabric' if key=='Chair' else 'WoodHard')))

    def move(label,x,y,z,yaw=0):
        actor = room['106 '+label]
        actor.modify()
        if isinstance(actor,u.VictoriaLooseProp):
            z += actor.get_editor_property('visual').static_mesh.get_bounds().box_extent.z + .15
        actor.set_actor_location_and_rotation(V(x,y,z),R(0,0,yaw),False,True)

    # Keep loose bodies just above their supports. The desk lamp shares the old desk pivot.
    move('CRT',579,-290,103.15)
    move('Radio',866,-595,76.6)
    move('Hardbacks',917,-599,76.6)
    move('Pen',953,-567,76.6,22)
    move('Desk lamp',957,-595,48.5)
    move('Work light',965,-585,107)
    packages = list(saves.get_dirty_map_packages()) + list(saves.get_dirty_content_packages())
    changed = [p for p in packages if 'PinecrestMotel' in p.get_path_name()]
    assert saves.save_packages(changed,True)
    u.log_warning('SCAN saved '+str(len(changed)))


if __name__ == '__main__':
    assert '-run=pythonscript' in u.SystemLibrary.get_command_line().lower()
    scans = build()
    if '-HubRestoreFab' not in u.SystemLibrary.get_command_line():
        place(scans)
