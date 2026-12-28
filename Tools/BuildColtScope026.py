"""Fit RDColorStudios Scope 026 to the kit optic mount, in Unreal outside PIE."""
import json
import math
import os
import runpy
import struct
from pathlib import Path

import unreal as u


ROOT = '/Game/Weapons/ColtACR/'
ASSETS = u.EditorAssetLibrary
LIB = u.MaterialEditingLibrary
V = u.Vector
MOUNT_Y = 1.24-2.5
MOUNT_Z = 4.30


def set_mount(bp,name):
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    data = next(lib.get_data(h) for h in handles if str(lib.get_variable_name(lib.get_data(h)))==name)
    part = lib.get_object_for_blueprint(data,bp)
    pos = part.get_editor_property('relative_location')
    u.log('COLT MOUNT '+str((name,pos)))
    assert abs(pos.y-1.24)<.1 or abs(pos.y-MOUNT_Y)<.1,pos
    part.modify()
    part.set_editor_property('relative_location',V(pos.x,MOUNT_Y,MOUNT_Z))


def read_glb():
    library = Path(os.environ['LOCALAPPDATA'])/'com.epicgames.eglv2/FabLibrary'
    raw = next(library.glob('*-7f564df4/*/Scope_026.glb')).read_bytes()
    magic,version,size,length,kind = struct.unpack_from('<4s4I',raw)
    assert (magic,version,size)==(b'glTF',2,len(raw))
    doc = json.loads(raw[20:20+length])

    def view(i):
        block = doc['bufferViews'][i]
        start = 28+length+block.get('byteOffset',0)
        return raw[start:start+block['byteLength']]

    def values(i,fmt):
        a = doc['accessors'][i]
        data = list(struct.iter_unpack('<'+fmt,view(a['bufferView'])))
        assert len(data)==a['count']
        return data

    # Skip the tiny center marker. Align the optical axis with the existing
    # aim socket. The flared eyecup faces the player (local -X).
    obj = next(n for n in doc['nodes'] if n['name']=='Scope_026')
    primitive, = doc['meshes'][obj['mesh']]['primitives']
    attr = primitive['attributes']
    verts = [V(100*x+1.43449,100*z,100*y+.103) for x,y,z in values(attr['POSITION'],'3f')]
    normals = [V(x,z,y) for x,y,z in values(attr['NORMAL'],'3f')]
    uv = [u.Vector2D(*v) for v in values(attr['TEXCOORD_0'],'2f')]
    ids = [i for i, in values(primitive['indices'],'H')]
    tris = []
    for j in range(0,len(ids),3):
        tri = ids[j:j+3]
        # Replace the solid painted end caps with a clear bore and live lens.
        if all(math.hypot(verts[i].y,verts[i].z-4.48)<1.76 for i in tri) and (
                all(verts[i].x<-7.18 for i in tri) or all(verts[i].x>7.93 for i in tri)):
            continue
        tris.append(u.IntVector(*tri))
    assert 2800<len(tris)<3280,len(tris)
    mesh = u.DynamicMesh()
    mesh.append_buffers_to_mesh(u.GeometryScriptSimpleMeshBuffers(vertices=verts,normals=normals,
        uv0=uv,triangles=tris),2)
    ring = [V(-7.84,1.94*math.cos(i*math.tau/48),4.48+1.94*math.sin(i*math.tau/48)) for i in range(48)]
    mesh.append_buffers_to_mesh(u.GeometryScriptSimpleMeshBuffers(vertices=ring+[V(-7.84,0,4.48)],
        normals=[V(-1,0,0)]*49,uv0=[u.Vector2D(0,0)]*49,
        triangles=[u.IntVector(48,i,(i+1)%48) for i in range(48)]),5)
    return mesh,{image['name']:view(image['bufferView']) for image in doc['images']}


def finish(images,root=ROOT,name='M_ACR_Scope026',prefix='T_Scope026_'):
    if ASSETS.does_asset_exist(root+name):
        return u.load_asset(root+name)
    tools = u.AssetToolsHelpers.get_asset_tools()
    mat = tools.create_asset(name,root[:-1],u.Material,u.MaterialFactoryNew())
    mat.set_editor_property('two_sided',True)
    sampler = u.MaterialSamplerType
    prop = u.MaterialProperty
    for i,(key,kind) in enumerate([('albedo',sampler.SAMPLERTYPE_COLOR),('normal',sampler.SAMPLERTYPE_NORMAL),
                                    ('omr',sampler.SAMPLERTYPE_MASKS)]):
        stem = prefix+key
        if not ASSETS.does_asset_exist(root+stem):
            file = Path(u.Paths.project_saved_dir()).resolve()/(stem+'.png')
            file.write_bytes(next(data for label,data in images.items() if key in label))
            task = u.AssetImportTask()
            task.set_editor_property('automated',True)
            task.set_editor_property('filename',str(file))
            task.set_editor_property('destination_path',root[:-1])
            tools.import_asset_tasks([task])
        tex = u.load_asset(root+stem)
        if i==1:
            tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property('flip_green_channel',True)
        if i==2:
            tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property('srgb',i==0)
        assert ASSETS.save_loaded_asset(tex,False)
        node = LIB.create_material_expression(mat,u.MaterialExpressionTextureSample,-480,i*280)
        node.set_editor_property('texture',tex)
        node.set_editor_property('sampler_type',kind)
        if i==2:
            for channel,pin in [('R',prop.MP_AMBIENT_OCCLUSION),('G',prop.MP_ROUGHNESS),('B',prop.MP_METALLIC)]:
                assert LIB.connect_material_property(node,channel,pin)
        else:
            assert LIB.connect_material_property(node,'RGB',prop.MP_NORMAL if i else prop.MP_BASE_COLOR)
    assert not LIB.recompile_material(mat)
    assert ASSETS.save_loaded_asset(mat,False)
    return mat


def variant(source):
    dest = ROOT+source+'026'
    return u.load_asset(dest) if ASSETS.does_asset_exist(dest) else ASSETS.duplicate_asset(ROOT+source,dest)


def align_lens(lens,zoom,front,radius):
    # Project both ends of the tube. The clear opening, not the viewport
    # center, is the sampling origin during sway, transitions and recoil.
    nodes = LIB.get_material_expressions(lens)
    transforms = [n for n in nodes if isinstance(n,u.MaterialExpressionTransformPosition)]
    eye = next(n for n in transforms if 'bore' not in n.get_editor_property('desc').lower())
    bore = next((n for n in transforms if n!=eye),None)
    if not bore:
        center = LIB.create_material_expression(lens,u.MaterialExpressionConstant3Vector,-1740,-520)
        bore = LIB.create_material_expression(lens,u.MaterialExpressionTransformPosition,-1410,-520)
        bore.set_editor_property('desc','Scope bore')
        for key in ('transform_source_type','transform_type'):
            bore.set_editor_property(key,eye.get_editor_property(key))
        assert LIB.connect_material_expressions(center,'',bore,'')
    center, = LIB.get_inputs_for_material_expression(lens,bore)
    center.set_editor_property('constant',u.LinearColor(front,0,4.48,1))
    for node in nodes:
        if not isinstance(node,u.MaterialExpressionCustom):
            continue
        code = node.get_editor_property('code')
        if 'float fraction =' in code:
            pins = list(node.get_editor_property('inputs'))
            if len(pins)==1:
                for key in ('Eye','Bore'):
                    pin = u.CustomInput()
                    pin.import_text(f'(InputName="{key}")')
                    pins.append(pin)
                node.set_editor_property('inputs',pins)
                assert LIB.connect_material_expressions(eye,'',node,'Eye')
                assert LIB.connect_material_expressions(bore,'',node,'Bore')
            code = runpy.run_path(str(TOOLS/'BuildOpticLenses.py'))['uv_code'](zoom)
        if 'float2 q =' in code:
            code = code[:code.index('float2 q =')]+f'float2 q = float2(P.y,4.48-P.z)/{radius};\n'+code[code.index('float radius ='):]
        node.set_editor_property('code',code)
    assert not LIB.recompile_material(lens)
    assert ASSETS.save_loaded_asset(lens,False)


def build():
    mesh,images = read_glb()
    body = finish(images)
    lens = u.load_asset(ROOT+'M_ACR_Lens')
    align_lens(lens,3.4,7.95,1.935)
    optic = variant('SM_ACR_Scope')
    mats = [optic.get_material(i) for i in range(6)]
    mats[2],mats[5] = body,lens
    options = u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=mats,
        new_material_slot_names=['KitScope','KitGlass','Scope026','Alloy','Trim','Reticle'],enable_recompute_tangents=True)
    result = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(mesh,optic,options,u.GeometryScriptMeshWriteLOD(),False)
    assert result[1]==u.GeometryScriptOutcomePins.SUCCESS and optic.find_socket('OpticAimPoint')
    assert ASSETS.save_loaded_asset(optic,False)
    profile = u.load_asset(ROOT+'DA_ColtACR')
    layers = dict(profile.attachments)
    layers[u.VictoriaAccessory.SCOPE].set_editor_property('mesh',optic)
    profile.set_editor_property('attachments',layers)
    assert ASSETS.save_loaded_asset(profile,False)
    gun = u.load_asset(ROOT+'BP_Weapon_ColtACR')
    gun.modify()
    u.get_default_object(gun.generated_class()).set_editor_property('ScopeSightMesh',optic)
    pickup = ROOT+'BP_Weapon_Pickup_ColtACR'
    tool = u.get_default_object(u.BlueprintDslToolset)
    graph = 'UserConstructionScript'
    text = tool.call_method('Read',(pickup,graph,False)).get_editor_property('Dsl')
    if optic.get_path_name() not in text:
        old = u.load_asset(ROOT+'SM_ACR_Scope').get_path_name()
        assert text.count(old)==1
        # Existing Select nodes already have typed pins; the 5.9 DSL rejects
        # re-applying wildcard metadata to a resolved option.
        text = text.replace(' :!type "StaticMesh Object Reference"','')
        tool.call_method('Write',(pickup,text.replace(old,optic.get_path_name()),graph))
        assert optic.get_path_name() in tool.call_method('Read',(pickup,graph,False)).get_editor_property('Dsl')
    for bp,name in [(gun,'OpticSight'),(u.load_asset(pickup),'PickupOptic')]:
        set_mount(bp,name)
        assert u.BlueprintEditorLibrary.compile_blueprint(bp)
        assert ASSETS.save_loaded_asset(bp,False)
    u.log('SCOPE 026 installed')


if __name__=='__main__':
    build()
