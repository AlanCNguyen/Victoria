"""Generate Victoria's G36K art mesh in UE 5.9, outside PIE."""
import functools
import gzip
import json
import math
import runpy
from pathlib import Path

import unreal as u


Model = runpy.run_path(str(Path(u.Paths.project_dir()) / 'Tools/RifleGeometry.py'))['Model']
fab = runpy.run_path(str(Path(u.Paths.project_dir())/'Tools/FabMagazine.py'))
ROOT = '/Game/Weapons/G36/'
assets = u.EditorAssetLibrary
lib = u.MaterialEditingLibrary
SHELL, TRIM, METAL, RUBBER, GLASS, PAINT, RED, SMOKE, AMMO, BRIDGE = range(10)
EYE_Y = -7.45
EYE_RADIUS = 1.29
MAG = 'w_magazine'
CAPACITY = 30
LOWER_AXIS = 7.99
UPPER_AXIS = 11.22
BAKE = Path(u.Paths.project_saved_dir()).resolve()/'G36Fab'
PARTS = ('Body','Stock','Guard','Barrel','Handle','Dot','Magazine')


def mask(mat,code,inputs):
    node = next((n for n in lib.get_material_expressions(mat)
                 if n.get_editor_property('desc')=='G36 visibility'),None)
    if not node:
        node = lib.create_material_expression(mat,u.MaterialExpressionCustom,-480,910)
        node.set_editor_property('desc','G36 visibility')
        pins = []
        for key in inputs:
            pin = u.CustomInput()
            pin.import_text(f'(InputName="{key}")')
            pins.append(pin)
        node.set_editor_property('inputs',pins)
        node.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT1)
        for key,source in inputs.items():
            assert lib.connect_material_expressions(source(),'',node,key)
        assert lib.connect_material_property(node,'',u.MaterialProperty.MP_OPACITY_MASK)
    node.set_editor_property('code',code)
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED)


def primitive(mat,name,index):
    value = lib.create_material_expression(mat,u.MaterialExpressionScalarParameter,-900,1040)
    value.set_editor_property('parameter_name',name)
    value.set_editor_property('use_custom_primitive_data',True)
    value.set_editor_property('primitive_data_index',index)
    return value


def rounds_mask(mat):
    # Zero primitive data means full, including uninstanced previews and spares.
    mask(mat,f'return step(UV.x + Spent, {CAPACITY}.5);',
         {'UV':lambda:lib.create_material_expression(mat,u.MaterialExpressionTextureCoordinate,-900,840),
          'Spent':lambda:primitive(mat,'RoundsSpent',0)})


def sight_ray(mat):
    direction = lib.create_material_expression(mat,u.MaterialExpressionCameraVectorWS,-1230,1120)
    local = lib.create_material_expression(mat,u.MaterialExpressionTransform,-910,1120)
    local.set_editor_property('transform_source_type',u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    local.set_editor_property('transform_type',u.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
    assert lib.connect_material_expressions(direction,'',local,'')
    return local


def material(name, color, metal, rough, opacity=None):
    path = ROOT+'M_G36_'+name
    if assets.does_asset_exist(path):
        mat = u.load_asset(path)
    else:
        mat = assets.duplicate_asset('/Game/Weapons/AAI/M_AAI_WorldPolymer',path)
    if name=='Glass':
        runpy.run_path(str(Path(u.Paths.project_dir())/'Tools/BuildOpticLenses.py'))['reflex_window'](mat)
        return mat
    for node in lib.get_material_expressions(mat):
        if isinstance(node,u.MaterialExpressionConstant3Vector):
            node.set_editor_property('constant',u.LinearColor(*color,1))
    prop = u.MaterialProperty
    for key,value in [(prop.MP_METALLIC,metal),(prop.MP_ROUGHNESS,rough)]:
        node = lib.get_material_property_input_node(mat,key)
        if isinstance(node,u.MaterialExpressionMultiply):
            node = next(n for n in lib.get_inputs_for_material_expression(mat,node)
                        if isinstance(n,u.MaterialExpressionConstant))
        node.set_editor_property('r',value)
    if opacity is not None:
        mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
        mat.set_editor_property('translucency_lighting_mode',u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        alpha = lib.get_material_property_input_node(mat,prop.MP_OPACITY)
        if not alpha:
            alpha = lib.create_material_expression(mat,u.MaterialExpressionConstant,-300,620)
            assert lib.connect_material_property(alpha,'',prop.MP_OPACITY)
        alpha.set_editor_property('r',opacity)
    if name in ('Trim','Paint'):
        mat.set_editor_property('used_with_morph_targets',True)
    if name in ('Brass','Copper'):
        rounds_mask(mat)
    if name=='Bridge':
        mask(mat,'return 1.0 - Aiming;',{'Aiming':lambda:primitive(mat,'ClearSight',1)})
    assert not lib.recompile_material(mat)
    assert assets.save_loaded_asset(mat,False)
    return mat


@functools.lru_cache(maxsize=1)
def geometry():
    with gzip.open(BAKE/'G36K.json.gz','rt') as stream:
        data = json.load(stream)
    assert tuple(data)==PARTS
    return data


def finish(part):
    folder = ROOT+'Fab'
    path = folder+'/M_G36K_'+part
    if assets.does_asset_exist(path) and '-RefreshG36Finishes' not in u.SystemLibrary.get_command_line():
        return u.load_asset(path)
    tools = u.AssetToolsHelpers.get_asset_tools()
    maps = []
    for tag in ('D','N','ORM'):
        name = f'T_G36K_{part}_{tag}'
        imported = not assets.does_asset_exist(folder+'/'+name)
        if imported:
            task = u.AssetImportTask()
            task.set_editor_property('automated',True)
            task.set_editor_property('filename',str(BAKE/(name+'.png')))
            task.set_editor_property('destination_path',folder)
            tools.import_asset_tasks([task])
        tex = u.load_asset(folder+'/'+name)
        assert tex,name
        if imported:
            if tag=='N':
                tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP)
            elif tag=='ORM':
                tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
            tex.set_editor_property('srgb',tag=='D')
            assert assets.save_loaded_asset(tex,False)
        maps.append(tex)
    if assets.does_asset_exist(path):
        mat = u.load_asset(path)
        lib.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset('M_G36K_'+part,folder,u.Material,u.MaterialFactoryNew())
    mat.set_editor_property('used_with_skeletal_mesh',True)
    mat.set_editor_property('used_with_morph_targets',True)
    sam = u.MaterialSamplerType
    prop = u.MaterialProperty
    for i,kind in enumerate((sam.SAMPLERTYPE_COLOR,sam.SAMPLERTYPE_NORMAL,sam.SAMPLERTYPE_MASKS)):
        node = lib.create_material_expression(mat,u.MaterialExpressionTextureSample,-420,310*i)
        node.set_editor_property('texture',maps[i])
        node.set_editor_property('sampler_type',kind)
        if i==2:
            assert lib.connect_material_property(node,'R',prop.MP_AMBIENT_OCCLUSION)
            assert lib.connect_material_property(node,'G',prop.MP_ROUGHNESS)
            assert lib.connect_material_property(node,'B',prop.MP_METALLIC)
        elif i==1:
            assert lib.connect_material_property(node,'RGB',prop.MP_NORMAL)
        else:
            gain = lib.create_material_expression(mat,u.MaterialExpressionMultiply,-180,0)
            gain.set_editor_property('const_b',2.15)
            assert lib.connect_material_expressions(node,'RGB',gain,'A')
            assert lib.connect_material_property(gain,'',prop.MP_BASE_COLOR)
    if part=='Magazine':
        mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
        mat.set_editor_property('translucency_lighting_mode',u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        alpha = lib.create_material_expression(mat,u.MaterialExpressionConstant,-300,970)
        alpha.set_editor_property('r',.94)
        assert lib.connect_material_property(alpha,'',prop.MP_OPACITY)
    if part=='Body':
        # The rear receiver boss can also cross the optical path. Clip only
        # rays inside the lens, independently of the animated part's position.
        mask(mat,'return 1.0 - Aiming * step(length(Ray.xz), -.12*Ray.y);',
             {'Aiming':lambda:primitive(mat,'ClearSight',1),'Ray':lambda:sight_ray(mat)})
    if part in ('Handle','Guard','Barrel'):
        def position():
            pos = lib.create_material_expression(mat,u.MaterialExpressionPreSkinnedPosition,-1220,1120)
            interp = lib.create_material_expression(mat,u.MaterialExpressionVertexInterpolator,-900,1120)
            assert lib.connect_material_expressions(pos,'',interp,'')
            return interp
        # Clear the forward mounting lug and handguard crown inside the
        # magnified lens cone. Leave the rear of the optical housing intact.
        clear = 'step(10., P.y) * step(7.99-.095*(P.y+21.), P.z)'
        if part=='Handle':
            clear = 'step(2.0, P.y)'
        mask(mat,f'return 1.0 - Aiming * {clear};',
             {'Aiming':lambda:primitive(mat,'ClearSight',1),'P':position})
    assert not lib.recompile_material(mat)
    assert assets.save_loaded_asset(mat,False)
    return mat


def append_part(model,part,single=False):
    slot = 10+PARTS.index(part)
    for bone,rows in geometry()[part].items():
        verts,normals,uv,tris = model.parts.setdefault((slot,bone),([],[],[],[]))
        for x,y,z,nx,ny,nz,s,t in rows:
            if part=='Dot' and z<10.1:
                # Shorten the clamp feet for the lower integrated mount.
                z = 10.1+(z-10.1)*.46
                nz /= .46
            if bone=='w_selector' and single:
                # Both levers share the Fab pivot. Only the selector changes pose.
                y,z = -3.88+(z+1.03),-1.03-(y+3.88)
                ny,nz = nz,-ny
            verts.append(u.Vector(x,y,z))
            normals.append(u.Vector(nx,ny,nz).normal())
            uv.append(u.Vector2D(s,t))
        tris.extend(u.IntVector(i,i+1,i+2) for i in range(0,len(verts),3))


def magazine(rifle):
    append_part(rifle,'Magazine')
    # Fit the row centres to the Fab magazine's curved spine. The derivative
    # gives the tilt of each rigid cartridge without deforming its geometry.
    for i in range(CAPACITY):
        depth = 2.35+i*.479
        center = 6.23+.085*depth+.0042*depth**2
        tilt = math.atan(.085+.0084*depth)
        fab['cartridge'](rifle,AMMO,i+1,u.Vector(.49 if i%2 else -.49,center,-depth),tilt)


def pose(sk,single):
    m = Model(True)
    for part in PARTS[:-1]:
        append_part(m,part,single)
    magazine(m)
    m.turned(GLASS,[(0,0),(0,1.04)],(-6.42,0,UPPER_AXIS),steps=64)
    # Preserve the thumb contact from the empty-reload animation.
    m.panel(METAL,[(.64,-2.47),(1.46,-2.47),(1.32,-3.88),(.68,-3.88)],
            .43,bone='w_boltrelease',bevel=.08)
    m.box(TRIM,.46,1.51,-3.92,-3.58,.98,-.82,bone='w_boltrelease',bevel=.085)
    return m.build(sk)


def build():
    assert not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
    geometry()
    finishes = [('Shell',(.053,.057,.055),.06,.56),('Trim',(.024,.027,.028),.08,.52),
                ('Steel',(.079,.084,.086),.71,.36),('Rubber',(.013,.015,.016),0,.74),
                ('Glass',(.019,.084,.115),.6,.12),('Paint',(.48,.49,.46),.05,.56),
                ('Red',(.59,.024,.009),0,.47),('Smoke',(.041,.032,.018),.08,.44,.89)]
    mats = [material(*row) for row in finishes]
    mats.append(fab['standard']())
    # Only the equipped instance clears its bridge while sighted in.
    mats.append(material('Bridge',(.024,.027,.028),.08,.52))
    mats.extend(finish(part) for part in PARTS)
    path = ROOT+'SKM_G36K'
    sk = u.load_asset(path) if assets.does_asset_exist(path) else assets.duplicate_asset('/Game/Weapons/ColtACR/SKM_ColtACR',path)
    opts = u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=mats,
        new_material_slot_names=[row[0] for row in finishes]+['Fab556','Bridge']+list(PARTS),enable_recompute_tangents=True)
    mesh = pose(sk,False)
    result = u.GeometryScript_AssetUtils.copy_mesh_to_skeletal_mesh(mesh,sk,opts,u.GeometryScriptMeshWriteLOD())
    assert result[1] == u.GeometryScriptOutcomePins.SUCCESS
    morph = u.GeometryScriptCopyMorphTargetToAssetOptions(overwrite_existing_target=True,copy_normals=True)
    assert u.GeometryScript_AssetUtils.copy_morph_target_to_skeletal_mesh(
        pose(sk,True),sk,'SelectorSingle',morph,u.GeometryScriptMeshWriteLOD())[1] == u.GeometryScriptOutcomePins.SUCCESS
    muzzle = sk.find_socket('Muzzle')
    assert muzzle.get_outer() == sk
    muzzle.set_editor_property('relative_location',u.Vector(0,-50.03,2.05))
    assert assets.save_loaded_asset(sk,False)
    u.log(f'G36K saved: {mesh.get_triangle_count()} triangles, {sk.get_bounds()}')
    return sk


build_art = build


if __name__ == '__main__':
    build()
