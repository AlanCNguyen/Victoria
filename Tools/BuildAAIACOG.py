"""Fit OldRepublic's Gun Parts_ACOG 4X32 GLB to Victoria's AAI optic."""
import json
import math
import os
import runpy
import struct
from pathlib import Path

import unreal as u


ROOT = '/Game/Weapons/AAI/'
TOOLS = Path(u.Paths.project_dir())/'Tools'
OPTICS = runpy.run_path(str(TOOLS/'BuildColtScope026.py'))
V = u.Vector


def blocks_view(triangle):
    # Several solid internal partitions span the tube with all three
    # vertices outside the opening. Test the projected faces and edges.
    signs = []
    for a,b in zip(triangle,triangle[1:]+triangle[:1]):
        y,z = a.y,a.z-4.48
        dy,dz = b.y-a.y,b.z-a.z
        signs.append(y*dz-z*dy)
        t = max(0.,min(1.,-(y*dy+z*dz)/max(dy*dy+dz*dz,1.e-10)))
        if math.hypot(y+t*dy,z+t*dz)<1.06:
            return True
    return min(signs)>0 or max(signs)<0


def read_acog():
    library = Path(os.environ['LOCALAPPDATA'])/'com.epicgames.eglv2/FabLibrary'
    path = next(library.glob('*-529f43e5/gun_parts_acog_4x32.glb'),None)
    if not path:
        raise FileNotFoundError('Download Gun Parts_ACOG 4X32 as GLB from Fab')
    raw = path.read_bytes()
    magic,version,size,length,kind = struct.unpack_from('<4s4I',raw)
    assert (magic,version,size)==(b'glTF',2,len(raw))
    doc = json.loads(raw[20:20+length])

    def view(i):
        block = doc['bufferViews'][i]
        start = 28+length+block.get('byteOffset',0)
        return raw[start:start+block['byteLength']]

    def values(i,fmt):
        a = doc['accessors'][i]
        start = a.get('byteOffset',0)
        data = view(a['bufferView'])[start:start+a['count']*struct.calcsize('<'+fmt)]
        return list(struct.iter_unpack('<'+fmt,data))

    # The GLB's local X runs eyepiece to objective. Fit its mount to the
    # existing rail and keep the ocular surface on the kit's OpticAimPoint.
    primitive, = doc['meshes'][0]['primitives']
    attr = primitive['attributes']
    points = values(attr['POSITION'],'3f')
    assert len(points)==5664
    verts = [V((x+64.2)*.18-7.84,-(y+.32)*.18,(z+.49)*.18+4.48) for x,y,z in points]
    normals = [V(x,-y,z) for x,y,z in values(attr['NORMAL'],'3f')]
    uv = [u.Vector2D(*v) for v in values(attr['TEXCOORD_0'],'2f')]
    ids = [i for i, in values(primitive['indices'],'I')]
    tris = []
    for i in range(0,len(ids),3):
        tri = ids[i:i+3]
        # Omit the modeled glass caps. Opaque geometry behind the live
        # lens would otherwise be sampled instead of the scene.
        if blocks_view([verts[j] for j in tri]):
            continue
        tris.append(u.IntVector(*tri))
    assert 5500<len(tris)<6655,len(tris)
    mesh = u.DynamicMesh()
    mesh.append_buffers_to_mesh(u.GeometryScriptSimpleMeshBuffers(vertices=verts,normals=normals,
        uv0=uv,triangles=tris),2)
    ring = [V(-7.84,1.31*math.cos(i*math.tau/48),4.48+1.31*math.sin(i*math.tau/48)) for i in range(48)]
    mesh.append_buffers_to_mesh(u.GeometryScriptSimpleMeshBuffers(vertices=ring+[V(-7.84,0,4.48)],
        normals=[V(-1,0,0)]*49,uv0=[u.Vector2D(0,0)]*49,
        triangles=[u.IntVector(48,i,(i+1)%48) for i in range(48)]),5)
    images = {key:view(doc['images'][i]['bufferView']) for i,key in enumerate(('albedo','omr','normal'))}
    return mesh,images


def housing_finish(body):
    # Shift the tan coating only, keeping the GLB's markings, fiber and fittings.
    lib = u.MaterialEditingLibrary
    prop = u.MaterialProperty.MP_BASE_COLOR
    node = lib.get_material_property_input_node(body,prop)
    code = '''
float coat = smoothstep(.06,.18,Paint.g)*smoothstep(.03,.10,Paint.r-Paint.b);
float3 olive = Paint.g*float3(.104,.109,.073);
return lerp(Paint,olive,coat);'''
    if node.get_editor_property('desc') == 'AAI olive housing' and node.get_editor_property('code') == code:
        return
    body.modify()
    if node.get_editor_property('desc') != 'AAI olive housing':
        assert isinstance(node,u.MaterialExpressionTextureSample)
        color = node
        node = lib.create_material_expression(body,u.MaterialExpressionCustom,-170,-230)
        node.set_editor_property('desc','AAI olive housing')
        pin = u.CustomInput()
        pin.import_text('(InputName="Paint")')
        node.set_editor_property('inputs',[pin])
        node.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
        assert lib.connect_material_expressions(color,'RGB',node,'Paint')
        assert lib.connect_material_property(node,'',prop)
    node.set_editor_property('code',code)
    assert not lib.recompile_material(body)
    assert u.EditorAssetLibrary.save_loaded_asset(body,False)


def build():
    mesh,images = read_acog()
    body = OPTICS['finish'](images,ROOT,'M_AAI_ACOG','T_AAI_ACOG_')
    housing_finish(body)
    scope = u.load_asset(ROOT+'SM_AAI_4x')
    lens = u.load_asset(ROOT+'M_AAI_Lens')
    OPTICS['align_lens'](lens,4.0,3.0,1.28)
    slots = [scope.get_material(i) for i in range(6)]
    slots[2],slots[5] = body,lens
    options = u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=slots,
        new_material_slot_names=['KitScope','KitGlass','ACOG','Mount','Trim','Reticle'],enable_recompute_tangents=True)
    result = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(mesh,scope,options,u.GeometryScriptMeshWriteLOD(),False)
    assert result[1]==u.GeometryScriptOutcomePins.SUCCESS and scope.find_socket('OpticAimPoint')
    assert u.EditorAssetLibrary.save_loaded_asset(scope,False)
    u.log('AAI ACOG installed')


if __name__=='__main__':
    build()
