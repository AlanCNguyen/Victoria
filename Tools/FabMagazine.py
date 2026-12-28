"""Import only Black Forge's steel STANAG from the Fab glTF magazine pack."""
import functools
import json
import math
import os
import struct
from pathlib import Path
from urllib.parse import unquote

import unreal as u


ROOT = '/Game/Weapons/Magazines/'
assets = u.EditorAssetLibrary
lib = u.MaterialEditingLibrary
prop = u.MaterialProperty


def preserve_rows(options):
    # The kit static mesh defaults to building a lightmap over the round IDs on UV1.
    options.set_editor_property('GenerateLightmapUVs',
                                u.GeometryScriptGenerateLightmapUVOptions.DO_NOT_GENERATE_LIGHTMAP_U_VS)


def source():
    library = Path(os.environ['LOCALAPPDATA'])/'com.epicgames.eglv2/FabLibrary'
    path = os.getenv('VICTORIA_STANAG_GLTF')
    path = Path(path) if path else next(library.glob('*-d361e4c6/gltf/*.gltf'),None)
    if not path or not path.is_file():
        raise FileNotFoundError('Download Black Forge AR15 Magazine Pack x10 (glTF) in Fab or set VICTORIA_STANAG_GLTF')
    data = json.loads(path.read_text(encoding='utf-8'))
    mesh = next(m for m in data['meshes'] if m['name']=='mag_stanag')
    primitive, = mesh['primitives']
    return path,data,primitive


@functools.lru_cache(maxsize=1)
def ammunition():
    library = Path(os.environ['LOCALAPPDATA'])/'com.epicgames.eglv2/FabLibrary'
    path = os.getenv('VICTORIA_556_GLTF')
    path = Path(path) if path else next(library.glob('*-38c6562e/*/scene.gltf'),None)
    if not path or not path.is_file():
        raise FileNotFoundError('Download ChickenHatMan 5.56x45mm Bullets (glTF) or set VICTORIA_556_GLTF')
    data = json.loads(path.read_text(encoding='utf-8'))
    return path,data,(path.parent/data['buffers'][0]['uri']).read_bytes()


def steel():
    return textured('M_Fab_STANAG')


def standard():
    return textured('M_Fab_556',True)


def textured(name,rounds=False):
    if assets.does_asset_exist(ROOT+name):
        return u.load_asset(ROOT+name)
    if rounds:
        path,data,_ = ammunition()
        mat = data['materials'][0]
        assert mat['name']=='mtl_chm_bullet_556x45_01'
    else:
        path,data,primitive = source()
        mat = data['materials'][primitive['material']]
    pbr = mat['pbrMetallicRoughness']
    tools = u.AssetToolsHelpers.get_asset_tools()
    maps = [pbr['baseColorTexture'],mat['normalTexture'],pbr['metallicRoughnessTexture']]
    textures = []
    for i,entry in enumerate(maps):
        image = data['textures'][entry['index']]['source']
        filename = path.parent/unquote(data['images'][image]['uri'])
        if not assets.does_asset_exist(ROOT+filename.stem):
            task = u.AssetImportTask()
            task.set_editor_property('automated',True)
            task.set_editor_property('filename',str(filename))
            task.set_editor_property('destination_path',ROOT.rstrip('/'))
            tools.import_asset_tasks([task])
        tex = u.load_asset(ROOT+filename.stem)
        assert tex,filename
        if i==1:
            tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property('flip_green_channel',True)
        elif i==2:
            tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property('srgb',i==0)
        assert assets.save_loaded_asset(tex,False)
        textures.append(tex)
    material = tools.create_asset(name,ROOT.rstrip('/'),u.Material,u.MaterialFactoryNew())
    material.set_editor_property('used_with_skeletal_mesh',True)
    material.set_editor_property('used_with_morph_targets',True)
    samplers = u.MaterialSamplerType
    for i,sampler in enumerate([samplers.SAMPLERTYPE_COLOR,samplers.SAMPLERTYPE_NORMAL,samplers.SAMPLERTYPE_MASKS]):
        node = lib.create_material_expression(material,u.MaterialExpressionTextureSample,-420,300*i)
        node.set_editor_property('texture',textures[i])
        node.set_editor_property('sampler_type',sampler)
        if i==2:
            assert lib.connect_material_property(node,'G',prop.MP_ROUGHNESS)
            assert lib.connect_material_property(node,'B',prop.MP_METALLIC)
        else:
            assert lib.connect_material_property(node,'RGB',prop.MP_NORMAL if i else prop.MP_BASE_COLOR)
    if rounds:
        # Preserve the author's atlas on UV0. UV1 holds the magazine row.
        material.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED)
        row = lib.create_material_expression(material,u.MaterialExpressionTextureCoordinate,-960,890)
        row.set_editor_property('coordinate_index',1)
        spent = lib.create_material_expression(material,u.MaterialExpressionScalarParameter,-960,1040)
        spent.set_editor_property('parameter_name','RoundsSpent')
        spent.set_editor_property('use_custom_primitive_data',True)
        spent.set_editor_property('primitive_data_index',0)
        mask = lib.create_material_expression(material,u.MaterialExpressionCustom,-450,900)
        pins = []
        for key in ('Row','Spent'):
            pin = u.CustomInput()
            pin.import_text(f'(InputName="{key}")')
            pins.append(pin)
        mask.set_editor_property('inputs',pins)
        mask.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT1)
        mask.set_editor_property('code','return step(Row.x + Spent, 30.5);')
        assert lib.connect_material_expressions(row,'',mask,'Row')
        assert lib.connect_material_expressions(spent,'',mask,'Spent')
        assert lib.connect_material_property(mask,'',prop.MP_OPACITY_MASK)
    assert not lib.recompile_material(material)
    assert assets.save_loaded_asset(material,False)
    return material


def finish(tip=False):
    # Keep the original per-cartridge mask, not the metal shading.
    path = '/Game/Weapons/AAI/M_AAI_'+('Flechette' if tip else 'PolymerCase')
    if assets.does_asset_exist(path):
        return u.load_asset(path)
    mat = assets.duplicate_asset('/Game/Weapons/G36/M_G36_Brass',path)
    for node in lib.get_material_expressions(mat):
        if isinstance(node,u.MaterialExpressionConstant3Vector):
            color = (.105,.12,.135) if tip else (.48,.39,.245)
            node.set_editor_property('constant',u.LinearColor(*color,1))
    for key,value in [(prop.MP_METALLIC,.26 if tip else 0.),(prop.MP_ROUGHNESS,.48 if tip else .63)]:
        node = lib.get_material_property_input_node(mat,key)
        if isinstance(node,u.MaterialExpressionMultiply):
            node = next(n for n in lib.get_inputs_for_material_expression(mat,node)
                        if isinstance(n,u.MaterialExpressionConstant))
        node.set_editor_property('r',value)
    assert not lib.recompile_material(mat)
    assert assets.save_loaded_asset(mat,False)
    return mat


def geometry(data,raw,prim):
    def read(index,fmt):
        a = data['accessors'][index]
        view = data['bufferViews'][a['bufferView']]
        start = view.get('byteOffset',0)+a.get('byteOffset',0)
        size = struct.calcsize('<'+fmt)
        assert view.get('byteStride',size)==size and view['buffer']==0
        return struct.iter_unpack('<'+fmt,raw[start:start+a['count']*size])

    a = prim['attributes']
    fmt = {5123:'H',5125:'I'}[data['accessors'][prim['indices']]['componentType']]
    indices = [i for i, in read(prim['indices'],fmt)]
    return (list(read(a['POSITION'],'fff')),list(read(a['NORMAL'],'fff')),
            list(read(a['TEXCOORD_0'],'ff')),list(zip(*[iter(indices)]*3)))


@functools.lru_cache(maxsize=4)
def component(part,lod):
    _,data,raw = ammunition()
    mesh = next(m for m in data['meshes'] if f'|{part}_base_LOD{lod}|' in m['name'])
    prim, = mesh['primitives']
    assert prim['material']==0
    return geometry(data,raw,prim)


def cartridge(model,slot,index,center,angle=0.,case=None,tip=None):
    # The base variant is split into two meshes in the same local frame.
    # Use LOD2 for the rows obscured behind the G36's smoked walls.
    c,s = math.cos(angle),math.sin(angle)
    def rotate(x,y,z):
        return u.Vector(x,z*c-y*s,z*s+y*c)
    for part in (('casing',) if case is not None else ('casing','bullet')):
        points,normals,uv,faces = component(part,1 if index<=2 else 2)
        remap = {}
        for face in faces:
            # Split the AAI's metal head at the authored extractor groove ring.
            material = case if case is not None and max(points[i][2] for i in face)>.00314 else slot
            key = material,'w_magazine'
            verts,norms,coords,tris = model.parts.setdefault(key,([],[],[],[]))
            ids = []
            for i in face:
                if (material,i) not in remap:
                    remap[material,i] = len(verts)
                    x,y,z = points[i]
                    verts.append(center+rotate(100*x,100*y,100*z-2.85))
                    norms.append(rotate(*normals[i]))
                    if material==slot:
                        coords.append(u.Vector2D(*uv[i]))
                        model.rows.setdefault(key,[]).append(u.Vector2D(index,0))
                    else:
                        coords.append(u.Vector2D(index,0))
                ids.append(remap[material,i])
            tris.append(u.IntVector(*ids))
    if tip is not None:
        key = tip,'w_magazine'
        start = len(model.parts[key][2]) if key in model.parts else 0
        model.turned(tip,[(1.61,.288),(1.86,.284),(2.35,.16),(2.55,.068),
                          (2.55,.042),(2.74,.042),(2.85,0)],
                     (center.y,-center.x,center.z),steps=20,bone='w_magazine')
        for coord in model.parts[key][2][start:]:
            coord.x = index


def append(model,slot,ammo,center,top,case=None,tip=None):
    path,data,prim = source()
    raw = (path.parent/unquote(data['buffers'][0]['uri'])).read_bytes()
    points,norms,tex,faces = geometry(data,raw,prim)
    # Local coordinates omit the pack's display offsets. Swap glTF Y and Z
    # for Unreal's +Y rifle axis; the reflection also converts winding.
    verts = [u.Vector(x*100,center+.78+z*100,top+y*100-10.94)
             for x,y,z in points]
    normals = [u.Vector(x,z,y) for x,y,z in norms]
    uv = [u.Vector2D(x,y) for x,y in tex]
    tris = [u.IntVector(*face) for face in faces]
    assert len(verts)==len(normals)==len(uv) and len(tris)==1650
    model.parts[slot,'w_magazine'] = (verts,normals,uv,tris)
    for index,side in [(1,.44),(2,-.44)]:
        cartridge(model,ammo,index,u.Vector(side,center,top-.33-(index-1)*.45),case=case,tip=tip)
