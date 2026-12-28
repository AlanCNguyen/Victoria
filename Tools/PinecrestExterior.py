"""Apply once to the original Pinecrest map in an isolated Python commandlet."""
import math
import random
import sys
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
from BuildPinecrest import LEVEL, ROOT, R, V, actors, asset, lib, module, place, spawn


BASE = '/Game/Env/Pinecrest'
PM = '/Game/Gameplay/Surfaces/PhysicalMaterials/PM_'
VENDOR = '/Game/Downtown_West/Assets/'
tools = u.AssetToolsHelpers.get_asset_tools()
me = u.MaterialEditingLibrary


def new_asset(folder, name, cls, factory):
    path = BASE + '/' + folder
    if lib.does_asset_exist(path + '/' + name):
        return asset(path + '/' + name)
    return tools.create_asset(name, path, cls, factory)


@lru_cache(None)
def ground_master():
    path = BASE+'/Materials/M_Pinecrest_Ground'
    if lib.does_asset_exist(path):
        return asset(path)
    mat = new_asset('Materials', 'M_Pinecrest_Ground', u.Material, u.MaterialFactoryNew())
    mat.set_editor_property('used_with_nanite', True)
    mat.set_editor_property('phys_material', asset(PM+'Solid'))
    prop = u.MaterialProperty

    def node(cls, x, y, **params):
        value = me.create_material_expression(mat, cls, x, y)
        for k, v in params.items():
            value.set_editor_property(k, v)
        return value

    def custom(x, y, code, **args):
        pins = []
        for key in args:
            pin = u.CustomInput()
            pin.set_editor_property('input_name', key)
            pins.append(pin)
        expr = node(u.MaterialExpressionCustom, x, y, code=code, inputs=pins)
        for key, source in args.items():
            assert me.connect_material_expressions(source, '', expr, key)
        return expr

    pos = node(u.MaterialExpressionWorldPosition, -1500, 0)
    scale = node(u.MaterialExpressionScalarParameter, -1500, 200, parameter_name='TileSize', default_value=375.)
    uv = custom(-1190, 0, 'return P.xy / Tile;', P=pos, Tile=scale)
    uv.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT2)
    diff = node(u.MaterialExpressionTextureSampleParameter2D, -870, 0, parameter_name='Diff',
                texture=asset('/Game/Env/Textures/T_Grass_D'))
    normal = node(u.MaterialExpressionTextureSampleParameter2D, -870, 420, parameter_name='Nor',
                  texture=asset('/Game/Env/Textures/T_Grass_N'), sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    for sample in [diff, normal]:
        assert me.connect_material_expressions(uv, '', sample, 'UVs')
    kind = node(u.MaterialExpressionScalarParameter, -840, -210, parameter_name='Surface', default_value=0.)
    color = custom(-460, 0, """
        float2 p = P.xy * .0019;
        float patches = sin(p.x + sin(1.3*p.y)) * cos(.7*p.y + .6*sin(3*p.x));
        float grain = dot(D.rgb, float3(.3,.58,.12));
        float3 soil = lerp(float3(.034,.052,.015),float3(.115,.105,.044),.5+.48*patches);
        float3 field = soil * (.38 + min(1.6, grain*3.1)) + .08*D.rgb;
        float3 gravel = float3(.080,.069,.052) * (.62 + 3.0*grain);
        float3 tar = float3(.023,.026,.029) * (.53 + 4.2*grain);
        return (Kind < .5 ? field : (Kind < 1.5 ? tar : gravel)) * (1+.12*patches);
    """, P=pos, D=diff, Kind=kind)
    bump = custom(-460, 410, 'return normalize(float3(N.xy * .55, 1));', N=normal)
    assert me.connect_material_property(color, '', prop.MP_BASE_COLOR)
    assert me.connect_material_property(bump, '', prop.MP_NORMAL)
    assert me.connect_material_property(node(u.MaterialExpressionConstant, -250, 270, r=.88), '', prop.MP_ROUGHNESS)
    assert me.connect_material_property(node(u.MaterialExpressionConstant, -250, 180, r=.18), '', prop.MP_SPECULAR)
    assert lib.save_loaded_asset(mat, False)
    return mat


def finish(kind, tile, surface):
    instance = new_asset('Materials', 'MI_Pinecrest_' + kind, u.MaterialInstanceConstant,
                         u.MaterialInstanceConstantFactoryNew())
    me.set_material_instance_parent(instance, ground_master())
    assert me.set_material_instance_scalar_parameter_value(instance, 'Surface', ('Grass','Asphalt','Clay').index(kind))
    for param, channel in [('Diff', 'D'), ('Nor', 'N')]:
        tex = asset('/Game/Env/Textures/T_' + kind + '_' + channel)
        assert me.set_material_instance_texture_parameter_value(instance, param, tex)
    assert me.set_material_instance_scalar_parameter_value(instance, 'TileSize', tile)
    instance.set_editor_property('phys_material', asset(PM + surface))
    instance.set_editor_property('override_phys_material', True)
    me.set_material_usage_override(instance, u.MaterialUsage.MATUSAGE_NANITE)
    me.update_material_instance(instance)
    assert lib.save_loaded_asset(instance, False)
    return instance


def smooth(t):
    t = max(0, min(1, t))
    return t*t*(3-2*t)


def height(x, y):
    # Maintain the existing foundation, highway and perimeter fence grades.
    edge = max(abs(x), abs(y))
    road = abs(y-2812)
    court = max(abs(x+270)-4050, abs(y-460)-1880)
    relief = 210 + 115*math.sin(x/2170+y/1320) + 74*math.cos(y/890-x/1010)
    relief += 30*math.sin(x/436)*math.cos(y/492)
    land = smooth((court-350)/2600)*smooth((road-1000)/1800)*smooth((19900-edge)/2400)
    # Two staggered ridgelines beyond the playable parcel, with a low valley between.
    a = math.atan2(y, x)
    ridge = 1 + .28*math.sin(7*a) + .14*math.sin(13*a+1) + .06*math.cos(37*a)
    near = 4250*math.exp(-((edge-35000)/9500)**2)*ridge
    far = 10300*math.exp(-((edge-68500)/14600)**2)*(1.9-ridge*.86)
    return -22 + relief*land + smooth((edge-20000)/12500)*(near+far)


def hillside(grass):
    path = ROOT + 'SM_Pinecrest_Foothills'
    if lib.does_asset_exist(path):
        return asset(path)
    outer = [22000, 24400, 27000, 30300, 34000, 37500, 42300, 47500,
             53500, 59600, 64000, 68500, 73000, 81000, 95000]
    axis = [-p for p in reversed(outer)] + [i*312.5 for i in range(-64, 65)] + outer
    verts, uv, tris, normals = [], [], [], []
    n = len(axis)
    for j, y in enumerate(axis):
        for i, x in enumerate(axis):
            verts.append(V(x, y, height(x, y)))
            uv.append(u.Vector2D(x/400, y/400))
            normal = V(height(x-50,y)-height(x+50,y), height(x,y-50)-height(x,y+50), 100)
            normals.append(normal / normal.length())
            if i and j:
                k = j*n+i
                tris.extend([u.IntVector(k-n-1, k-1, k), u.IntVector(k-n-1, k, k-n)])
    dm = u.DynamicMesh()
    dm.append_buffers_to_mesh(u.GeometryScriptSimpleMeshBuffers(
        vertices=verts, normals=normals, uv0=uv, triangles=tris))
    mesh, status = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(
        dm, path, u.GeometryScriptCreateNewStaticMeshAssetOptions())
    assert status == u.GeometryScriptOutcomePins.SUCCESS
    mesh.set_editor_property('static_materials', [u.StaticMaterial(material_interface=grass,
                                                                  material_slot_name='Meadow')])
    body = mesh.get_editor_property('body_setup')
    body.set_editor_property('agg_geom', u.KAggregateGeom())
    body.set_editor_property('collision_trace_flag', u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    body.set_editor_property('phys_material', asset(PM+'Solid'))
    settings = mesh.get_editor_property('nanite_settings')
    settings.set_editor_property('enabled', True)
    settings.set_editor_property('fallback_target', u.NaniteFallbackTarget.PERCENT_TRIANGLES)
    settings.set_editor_property('fallback_percent_triangles', 1.)
    settings.set_editor_property('fallback_relative_error', 0.)
    mesh.set_editor_property('nanite_settings', settings)
    assert lib.save_loaded_asset(mesh, False)
    return mesh


def weather(by_label):
    cloud = by_label.get('Pinecrest Broken cloud layer') or spawn(u.VolumetricCloud, 'Broken cloud layer', 0, 0, 0)
    cloud.modify()
    layer = cloud.get_component_by_class(u.VolumetricCloudComponent)
    layer.modify()
    weather_mat = new_asset('Materials', 'MI_Pinecrest_Cumulus', u.MaterialInstanceConstant,
                            u.MaterialInstanceConstantFactoryNew())
    me.set_material_instance_parent(weather_mat, asset('/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst'))
    for key, value in [('Cloud_GlobalCoverage', -.065), ('Cloud_GlobalDensity', .014),
                       ('Layout_CloudGlobalScale', 175)]:
        assert me.set_material_instance_scalar_parameter_value(weather_mat, key, value)
    me.update_material_instance(weather_mat)
    assert lib.save_loaded_asset(weather_mat, False)
    layer.set_material(weather_mat)
    layer.set_layer_bottom_altitude(1.35)
    layer.set_layer_height(4.2)
    layer.set_tracing_max_distance(65)
    sun = by_label['Pinecrest Evening sun']
    sun.modify()
    sun.set_actor_rotation(R(0,-28,-136), True)
    light = sun.get_component_by_class(u.DirectionalLightComponent)
    light.modify()
    light.set_intensity(1.55)
    light.set_light_color(u.LinearColor(1, .935, .84, 1))
    light.set_editor_property('cast_cloud_shadows', True)
    light.set_editor_property('cloud_shadow_strength', .46)
    for key, cls in [('Haze', u.ExponentialHeightFogComponent), ('Ambient', u.SkyLightComponent),
                     ('Sky', u.SkyAtmosphereComponent)]:
        a = by_label['Pinecrest ' + key]
        a.modify()
        c = a.get_component_by_class(cls)
        c.modify()
        if key == 'Haze':
            c.set_fog_density(.032)
            c.set_fog_height_falloff(.16)
            c.set_start_distance(1550)
            c.set_fog_inscattering_color(u.LinearColor(.11, .155, .195, 1))
            c.set_volumetric_fog(True)
        elif key == 'Sky':
            c.set_sky_luminance_factor(u.LinearColor(1.28, 1.34, 1.42, 1))
        else:
            c.set_intensity(2.65)


def terrain(by_label, existing):
    meadow = hillside(finish('Grass', 425, 'Solid'))
    asphalt = finish('Asphalt', 375, 'Concrete')
    shoulder = finish('Clay', 260, 'Solid')
    for name in ('Ground', 'Court', 'Highway'):
        a = by_label['Pinecrest ' + name]
        a.modify()
        c = a.static_mesh_component
        c.modify()
        if name == 'Ground':
            c.set_static_mesh(meadow)
        else:
            c.set_material(0, asphalt)
            if name == 'Highway':
                c.set_material(1, shoulder)
    for a in existing:
        if a.get_actor_label().startswith(('Pinecrest Pine', 'Pinecrest Oak')):
            p = a.get_actor_location()
            a.modify()
            a.set_actor_location(V(p.x, p.y, height(p.x, p.y)-9), False, True)


def forest(world):
    rng = random.Random(704)
    groups = defaultdict(list)
    names = {k: '/Game/Env/Meshes/SM_'+k for k in ('Grass','Weeds','Brush','OakB','PineA','PineB','PineC')}
    names['Shrub'] = VENDOR+'foliage/bush/SM_bush_a'
    names['Evergreen'] = VENDOR+'foliage/tree_pine_a/SM_tree_pine_b'
    names['Distant'] = VENDOR+'foliage/tree_distant/SM_pine_tree_card_group_distant_a'

    def scatter(kind, x, y, sink):
        scale = rng.uniform(.77, 1.23)
        yaw = rng.uniform(0, 360) if kind != 'Distant' else math.degrees(math.atan2(y,x))-90
        groups[kind].append(u.Transform(location=V(x,y,height(x,y)-sink), rotation=R(0,0,yaw),
                                        scale=V(scale,scale,scale)))

    # Irregular thickets leave gaps between the roadside verge and the forest proper.
    for _ in range(300):
        cx, cy = rng.uniform(-18400,18400), rng.uniform(-18400,18400)
        for j in range(16):
            x, y = rng.gauss(cx, 710), rng.gauss(cy, 710)
            if max(abs(x),abs(y)) > 19700 or abs(y-2812)<1170 or (abs(x+270)<4370 and -1930<y<2450):
                continue
            if j < 5:
                scatter(rng.choice(('PineA','PineB','PineC','OakB')),x,y,13)
            else:
                scatter(rng.choice(('Brush','Shrub','Grass','Weeds')),x,y,4)
    for i in range(165):
        x = rng.uniform(-18400,18400)
        y = rng.choice([rng.uniform(4650,7600),rng.uniform(-5600,-2080)])
        scatter('Evergreen',x,y,14)
    for _ in range(1600):
        x = rng.uniform(-19400,19400)
        y = 2812 + rng.choice((-1,1))*rng.uniform(700,1720)
        if y<2812 and abs(x+270)<4080:
            continue
        scatter(rng.choice(('Grass','Grass','Weeds','Shrub' if abs(y-2812)>1050 else 'Grass')),x,y,5)
    for _ in range(640):
        x = rng.uniform(-4700,4150)
        y = rng.uniform(-2050,2090)
        if abs(x+270)<3990 and y>-1150:
            continue
        scatter(rng.choice(('Grass','Grass','Weeds','Brush')),x,y,4)
    for _ in range(1900):
        x,y = rng.uniform(-37500,37500),rng.uniform(-37500,37500)
        if max(abs(x),abs(y))>20200:
            scatter('Distant',x,y,155)
    for kind, transforms in groups.items():
        ft = new_asset('Foliage', 'FT_Pinecrest_'+kind, u.FoliageType_InstancedStaticMesh,
                       u.FoliageType_InstancedStaticMeshFactory())
        ft.set_editor_property('mesh', asset(names[kind]))
        if kind in ('Grass','Weeds','Brush','Shrub','Distant'):
            ft.set_editor_property('cast_shadow', False)
            if kind != 'Distant':
                ft.set_editor_property('cull_distance', u.Int32Interval(min=6500, max=9600))
        else:
            body = ft.get_editor_property('body_instance')
            body.set_editor_property('collision_profile_name', 'BlockAll')
            body.set_editor_property('phys_material_override', asset(PM+'WoodHard'))
            ft.set_editor_property('body_instance', body)
        assert lib.save_loaded_asset(ft, False)
        u.InstancedFoliageActor.add_instances(world, ft, transforms)
    u.log_warning('PINE exterior plants: ' + str(sum(map(len, groups.values()))))


@lru_cache(None)
def foliage_material(source):
    name = source.get_name().removeprefix('MI_').removeprefix('M_')
    mat = new_asset('Materials', 'MI_Pinecrest_'+name, u.MaterialInstanceConstant,
                    u.MaterialInstanceConstantFactoryNew())
    me.set_material_instance_parent(mat, source)
    for usage in (u.MaterialUsage.MATUSAGE_NANITE, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES):
        me.set_material_usage_override(mat, usage)
    mat.set_editor_property('phys_material', asset(PM+('WoodHard' if 'Wood' in name else 'WoodSoft')))
    mat.set_editor_property('override_phys_material', True)
    me.update_material_instance(mat)
    assert lib.save_loaded_asset(mat, False)
    return mat


def tree_finishes(world, existing):
    def materials(mesh):
        return [foliage_material(mesh.get_material(i))
                for i in range(len(mesh.get_editor_property('static_materials')))]

    for path in lib.list_assets(BASE+'/Foliage'):
        ft = asset(path)
        ft.set_editor_property('override_materials', materials(ft.get_editor_property('mesh')))
        assert lib.save_loaded_asset(ft, False)
    for a in existing:
        if a.get_actor_label().startswith(('Pinecrest Pine', 'Pinecrest Oak')):
            a.modify()
            c = a.static_mesh_component
            c.modify()
            c.set_editor_property('override_materials', materials(c.static_mesh))
    for a in u.GameplayStatics.get_all_actors_of_class(world, u.InstancedFoliageActor):
        a.modify()
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
            if c.static_mesh:
                c.modify()
                c.set_editor_property('override_materials', materials(c.static_mesh))


def roadside():
    # One timber pole per 32 m span, with conductors kept above vehicle clearance.
    pole = module('Crossarm', 'WoodHard', [
        ('Walnut', 0, 0, 430, 24, 24, 900), ('Ash', 0, 0, 813, 14, 224, 17),
        *[('Graphite', 0, s, 833, 9, 9, 24) for s in (-94, 94)],
        ('Mustard', 0, 0, 126, 25, 25, 12), ('Mustard', 0, 0, 152, 25, 25, 12)])
    wires = []
    for i in range(12):
        h1, h2 = [843-78*math.sin(math.pi*t/12) for t in (i, i+1)]
        dx = 3200/12
        for side in (-94,94):
            wires.append(('Tar', (i+.5)*dx, side, (h1+h2)/2, math.hypot(dx,h2-h1)+1, 2.5, 2.5,
                          0, math.degrees(math.atan2(h2-h1,dx))))
    span = module('PowerLines', 'MetalThin', wires)
    for x in range(-18000, 17201, 3200):
        place(pole, 'Roadside utility', x, 3550, -22)
        if x < 17200:
            place(span, 'Overhead line', x, 3550, -22)
    rng = random.Random(48)
    for i in range(34):
        x = rng.uniform(-12400, 12400)
        y = rng.uniform(3720, 4310)
        if abs(x - (round((x+18000)/3200)*3200-18000)) < 200:
            continue
        stone = place(asset(VENDOR+'props/prop_rocks/SM_rock_medium_a_low'), 'Glacial stone',
                      x, y, height(x,y)-18, rng.uniform(0,360))
        stone.static_mesh_component.set_phys_material_override(asset(PM+'Solid'))


def verge(world):
    rng = random.Random(106)
    groups = defaultdict(list)
    for _ in range(520):
        x = rng.uniform(-19500,19500)
        y = rng.choice([rng.uniform(3650,5350), rng.uniform(550,2020)])
        for i in range(14):
            px, py = rng.gauss(x,140), rng.gauss(y,90)
            if abs(py-2812)<710 or (abs(px+270)<4020 and py<2250) or abs(px)>19850:
                continue
            kind = 'Weeds' if i < 3 else 'Grass'
            size = rng.uniform(.76,1.27)
            groups[kind].append(u.Transform(location=V(px,py,height(px,py)-3),
                                             rotation=R(0,0,rng.uniform(0,360)), scale=V(size,size,size)))
    for kind, transforms in groups.items():
        ft = asset(BASE+'/Foliage/FT_Pinecrest_'+kind)
        u.InstancedFoliageActor.add_instances(world, ft, transforms)
    for a in u.GameplayStatics.get_all_actors_of_class(world, u.InstancedFoliageActor):
        a.modify()


def main():
    assert '-run=pythonscript' in u.SystemLibrary.get_command_line().lower()
    saves = u.EditorLoadingAndSavingUtils
    world = saves.load_map(LEVEL)
    assert world
    wp = u.WorldPartitionBlueprintLibrary
    wp.pin_actors([d.guid for d in wp.get_actor_descs()])
    existing = actors.get_all_level_actors()
    by_label = {a.get_actor_label(): a for a in existing}
    assert not any(a.actor_has_tag('PinecrestVerge') for a in existing), 'Exterior already applied'
    weather(by_label)
    terrain(by_label, existing)
    if 'Pinecrest Broken cloud layer' not in by_label:
        forest(world)
        tree_finishes(world, existing)
        roadside()
    verge(world)
    ground = by_label['Pinecrest Ground']
    ground.set_editor_property('tags', list(ground.get_editor_property('tags'))+['PinecrestVerge'])
    packages = list(saves.get_dirty_map_packages()) + list(saves.get_dirty_content_packages())
    changed = [p for p in packages if 'PinecrestMotel' in p.get_path_name()]
    assert saves.save_packages(changed, True)
    u.log_warning('PINE exterior saved: ' + str(len(changed)))


if __name__ == '__main__':
    main()
