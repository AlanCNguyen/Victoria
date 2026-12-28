"""Dress only Room 106. Run in a dedicated Unreal Python commandlet after Fab import."""
import math
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
from BuildPinecrest import LEVEL, R, V, actors, asset, lamp, lib, spawn


ROOT = '/Game/Env/Pinecrest/Hub/'
PM = '/Game/Gameplay/Surfaces/PhysicalMaterials/PM_'
CRT = '/Game/Fab/CRT_TV/crt_tv/'
tools = u.AssetToolsHelpers.get_asset_tools()
me = u.MaterialEditingLibrary
mp = u.MaterialProperty


def save(obj):
    assert lib.save_loaded_asset(obj, False), obj
    return obj


def surface(name, core):
    mat = tools.create_asset('M_Hub_'+name, ROOT+'Materials', u.Material, u.MaterialFactoryNew())
    mat.set_editor_property('phys_material', asset(PM+core))
    mat.set_editor_property('used_with_nanite', True)
    return mat


def pattern(name, core, code, rough=.78, metal=0):
    path = ROOT+'Materials/M_Hub_'+name
    if lib.does_asset_exist(path):
        return asset(path)
    mat = surface(name, core)
    pos = me.create_material_expression(mat, u.MaterialExpressionWorldPosition, -870, 0)
    local = me.create_material_expression(mat, u.MaterialExpressionTransformPosition, -650, 0)
    local.set_editor_property('transform_source_type', u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    local.set_editor_property('transform_type', u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    assert me.connect_material_expressions(pos, '', local, '')
    custom = me.create_material_expression(mat, u.MaterialExpressionCustom, -390, 0)
    pin = u.CustomInput()
    pin.set_editor_property('input_name', 'P')
    custom.set_editor_property('inputs', [pin])
    custom.set_editor_property('code', code)
    assert me.connect_material_expressions(local, '', custom, 'P')
    assert me.connect_material_property(custom, '', mp.MP_BASE_COLOR)
    for i, (value, prop) in enumerate([(rough, mp.MP_ROUGHNESS), (metal, mp.MP_METALLIC)]):
        c = me.create_material_expression(mat, u.MaterialExpressionConstant, -280, 230+i*150)
        c.set_editor_property('r', value)
        assert me.connect_material_property(c, '', prop)
    return save(mat)


def palette():
    finishes = {key: asset('/Game/Apartment/M_Apt_'+key) for key in
                ['Millwork','Walnut','Ink','Bedding','Paper','Wainscot','Tread','Velour','Entry','Rust']}
    for key, core in [('Entry','Fabric'),('Tread','Fabric'),('Velour','Fabric')]:
        path = ROOT+'Materials/MI_Hub_'+key
        if not lib.does_asset_exist(path):
            mat = tools.create_asset('MI_Hub_'+key,ROOT+'Materials',u.MaterialInstanceConstant,
                                     u.MaterialInstanceConstantFactoryNew())
            me.set_material_instance_parent(mat,finishes[key])
            me.set_material_usage_override(mat,u.MaterialUsage.MATUSAGE_NANITE)
            mat.set_editor_property('phys_material',asset(PM+core))
            mat.set_editor_property('override_phys_material',True)
            me.update_material_instance(mat)
            save(mat)
        finishes[key] = asset(path)
    finishes['Brass'] = pattern('Brass','MetalThin','return float3(.56,.32,.115);', .31, .82)
    finishes['Papering'] = pattern('Palmetto','Plaster',"""
        float2 q = float2(P.y, P.z);
        float2 d = abs(frac(float2(q.x/13 + floor(q.y/16)*.5,q.y/16))-.5);
        float a = d.x + d.y*.8;
        float accent = 1-smoothstep(.015,.035,abs(a-.24));
        float leaf = 1-smoothstep(.045,.07,abs(d.x-.08)+abs(d.y-.04)*.65);
        float3 c = lerp(float3(.46,.315,.195),float3(.235,.11,.061),accent*.42+leaf*.65);
        return c*(.975+.025*cos(q.x*14));
    """)
    finishes['Quilt'] = pattern('Mesa','Fabric',"""
        float2 t = float2(P.x, P.y+abs(P.z-62)*.76);
        float y = abs(frac(t.y/40)-.5);
        float d = abs(frac(t.x/23)-.5)+y*1.7;
        float3 c = float3(.018,.107,.106);
        float3 cream = float3(.67,.455,.225);
        float3 clay = float3(.42,.093,.041);
        if(y>.425) c=clay;
        if(abs(y-.355)<.026 || abs(y-.46)<.008) c=cream;
        if(d<.49) c=cream;
        if(d<.417) c=clay;
        if(d<.31) c=float3(.145,.032,.03);
        if(d<.19) c=cream;
        if(d<.105) c=float3(.018,.094,.081);
        return c*(.92+.04*sin(t.x*11)+.04*sin(t.y*13));
    """)
    finishes['Sunset'] = pattern('WhiteMountains','Fabric',"""
        float2 uv=float2(.5+P.y/152.,P.z/76.);
        float x=uv.x, y=uv.y;
        float3 c=lerp(float3(.97,.455,.161),float3(.187,.091,.198),smoothstep(.35,1.,y));
        float sun=length((uv-float2(.64,.61))*float2(2,1));
        if(sun<.212 && (y>.58 || frac(y*38)>.17)) c=float3(1,.815,.448);
        float ridge=.47+.06*sin(9*x)+.029*cos(x*21)+.016*sin(x*53);
        if(y<ridge) c=float3(.36,.14,.145);
        if(y<.385+.048*cos(x*15)+.051*sin(x*7)) c=float3(.106,.065,.117);
        if(y<.315){
            float r=sin(floor(y*126)*72.4);
            c=lerp(float3(.015,.063,.087),float3(.67,.265,.126),y*3.);
            if(abs(x-.64+.026*r)<.018+.055*abs(r) && r>-.52) c=float3(.97,.55,.22);
        }
        for(int i=0;i<2;i++){
            float s=i==0?x:1-x;
            float h=i==0?.33:.22;
            float q=s*35;
            float z=h-s*.62;
            float b=(z+.26+.13*sin(floor(q)*34.7)-y);
            if(y<z || (s<.32 && b>0 && abs(frac(q)-.5)<b*1.8+.085*frac(b*24)))
                c=float3(.009,.039,.043);
        }
        return c*(.97+.03*sin(P.z*13));
    """)
    return finishes


def office_material():
    path = ROOT+'Materials/M_Hub_Office'
    textures = []
    for source, suffix in [('BaseColor','D'), ('Normal','N'), ('ORM','ORM')]:
        local = ROOT+'Vendor/Textures/T_Hub_Office_'+suffix
        if not lib.does_asset_exist(local):
            tex = lib.duplicate_asset('/Game/Textures/T_Office_'+source, local)
            u.TextureAssetActionsBlueprintFns.resize_texture_source(tex, 2048)
            if suffix == 'ORM':
                tex.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_MASKS)
            save(tex)
        textures.append(asset(local))
    if lib.does_asset_exist(path):
        return asset(path)
    mat = surface('Office','WoodHard')
    for i, (tex, sampler) in enumerate(zip(textures, ['COLOR','NORMAL','MASKS'])):
        n = me.create_material_expression(mat, u.MaterialExpressionTextureSample, -500, i*330)
        n.set_editor_property('texture', tex)
        n.set_editor_property('sampler_type', getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+sampler))
        if i<2:
            assert me.connect_material_property(n, 'RGB', [mp.MP_BASE_COLOR,mp.MP_NORMAL][i])
        else:
            for channel, prop in zip('RGB',[mp.MP_AMBIENT_OCCLUSION,mp.MP_ROUGHNESS,mp.MP_METALLIC]):
                assert me.connect_material_property(n,channel,prop)
    return save(mat)


def configure(mesh, core, boxes=None):
    body = mesh.get_editor_property('body_setup')
    body.set_editor_property('phys_material', asset(PM+core))
    if boxes:
        agg = u.KAggregateGeom()
        hulls = []
        for x,y,z,w,d,h in boxes:
            box = u.KBoxElem()
            for key,value in dict(center=V(x,y,z),x=w,y=d,z=h).items():
                box.set_editor_property(key,value)
            hulls.append(box)
        agg.set_editor_property('box_elems',hulls)
        body.set_editor_property('agg_geom',agg)
    settings = mesh.get_editor_property('nanite_settings')
    settings.set_editor_property('enabled', True)
    mesh.set_editor_property('nanite_settings', settings)
    return save(mesh)


def fab_models():
    office = office_material()
    result = {}
    for name, source, core in [
            ('Television',CRT+'StaticMeshes/crt_tv','Plastic'),
            ('BedLamp','/Game/Tablelamp/Meshes/SM_Tablelamp','MetalThin'),
            ('Table','/Game/Meshes/SM_Table','WoodHard'),('Radio','/Game/Meshes/SM_Radio','WoodHard'),
            ('Lamp','/Game/Meshes/SM_Lamp','MetalThin'),('Books','/Game/Meshes/SM_Books','Solid'),
            ('Pen','/Game/Meshes/SM_Inkpen','Plastic')]:
        path = ROOT+'Vendor/Meshes/SM_Hub_'+name
        if not lib.does_asset_exist(path):
            mesh = lib.duplicate_asset(source,path)
            mat = office
            if lib.does_asset_exist(ROOT+'Materials/MI_Hub_'+name):
                mat = asset(ROOT+'Materials/MI_Hub_'+name)
            elif not source.startswith('/Game/Meshes/'):
                mat = tools.create_asset('MI_Hub_'+name, ROOT+'Materials', u.MaterialInstanceConstant,
                                         u.MaterialInstanceConstantFactoryNew())
                me.set_material_instance_parent(mat,mesh.get_material(0))
                me.set_material_usage_override(mat,u.MaterialUsage.MATUSAGE_NANITE)
                mat.set_editor_property('phys_material',asset(PM+core))
                mat.set_editor_property('override_phys_material',True)
                me.update_material_instance(mat)
                save(mat)
            mesh.set_material(0,mat)
            configure(mesh,core)
        result[name] = asset(path)
    return result


def furniture(finishes, rebuild_study=False, rebuild_nightstand=False):
    def make(name, core, pieces, hulls, bevel=.22):
        path = ROOT+'Meshes/SM_Hub_'+name
        existing = lib.does_asset_exist(path)
        if existing and not ((rebuild_study and name == 'DeskPanel') or
                             (rebuild_nightstand and name == 'Nightstand')):
            return asset(path)
        dm = u.DynamicMesh()
        dm.enable_material_i_ds()
        slots = []
        for key,x,y,z,w,d,h in pieces:
            if key not in slots:
                slots.append(key)
            options = u.GeometryScriptPrimitiveOptions()
            options.material_id = slots.index(key)
            dm.append_box(options, u.Transform(location=V(x,y,z)), w,d,h,
                          origin=u.GeometryScriptPrimitiveOriginMode.CENTER)
        if bevel:
            settings = u.GeometryScriptMeshBevelSelectionOptions()
            settings.bevel_distance = bevel
            settings.subdivisions = 2
            settings.infer_material_id = True
            dm.apply_mesh_bevel_selection(dm.select_mesh_sharp_edges(72)[1],
                                          u.GeometryScriptMeshBevelSelectionMode.SELECTED_EDGES,settings)
        if name == 'Nightstand':
            # Curved brass pulls with round escutcheons, clear of the drawer face.
            op = u.GeometryScriptPrimitiveOptions()
            op.material_id = slots.index('Brass')
            section = [u.Vector2D(.52*math.cos(i*math.pi/6),.52*math.sin(i*math.pi/6)) for i in range(12)]
            for z in (21,41):
                for y in (-7,7):
                    dm.append_cylinder(op,u.Transform(location=V(25.5,y,z),rotation=R(0,90,0)),1.65,.65,24)
                arc = [V(26+3.5*math.sin(i*math.pi/20),-7*math.cos(i*math.pi/20),
                         z-1.8*math.sin(i*math.pi/20)) for i in range(21)]
                dm.append_simple_swept_polygon(op,u.Transform(),section,arc)
        if existing:
            mesh = asset(path)
            assert slots == [str(s.get_editor_property('material_slot_name'))
                             for s in mesh.get_editor_property('static_materials')]
            _, result = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(
                dm,mesh,u.GeometryScriptCopyMeshToAssetOptions(),u.GeometryScriptMeshWriteLOD(),False)
            assert result == u.GeometryScriptOutcomePins.SUCCESS
            return configure(mesh,core,hulls)
        mesh, result = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(
            dm,path,u.GeometryScriptCreateNewStaticMeshAssetOptions())
        assert result == u.GeometryScriptOutcomePins.SUCCESS
        mesh.set_editor_property('static_materials', [u.StaticMaterial(material_interface=finishes[k],
                                 material_slot_name=k) for k in slots])
        return configure(mesh,core,hulls)

    def cabinet(name, width, depth, rows, columns):
        top = 16+20*rows
        front = depth/2
        pieces = [('Walnut',0,0,5,depth-6,width-10,10),
                  ('Millwork',0,0,(top+6)/2,depth,width,top-14),
                  ('Ink',front,0,(top+6)/2,1,width-5,top-15),
                  ('Walnut',0,0,top-2,depth+5,width+5,4),
                  ('Brass',0,0,top-3,depth+5.2,width+5.2,.65)]
        span = (width-6)/columns
        for row in range(rows):
            for col in range(columns):
                y = (col-(columns-1)/2)*span
                z = 21+20*row
                pieces.extend([('Millwork',front+1.5,y,z,2.2,span-.55,19.2),
                               ('Walnut',front+2.7,y,z,.8,span-5,14),
                               ('Millwork',front+3.25,y,z,.7,span-7,12.1)])
                if name == 'Nightstand':
                    continue
                pieces.append(('Brass',front+6,y,z,1.1,14,1.3))
                for s in (-1,1):
                    pieces.append(('Brass',front+4.7,y+s*6,z,2.6,1.2,1.2))
        return make(name,'WoodHard',pieces,[(1.6,0,(top-4)/2,depth+3.2,width,top-4),
                                             (0,0,top-2,depth+5,width+5,4)])

    # Mount to the room-facing sides of the shared dividers, not to adjacent units.
    def panel_pieces(width, count, center=0):
        trim = [('Papering',0,0,203,1,width,194),('Walnut',0,0,53,1,width,106),
                ('Walnut',1,0,104,4,width,7),('Brass',3,0,104,.7,width,.9),
                ('Walnut',1,0,293,5,width,13),('Millwork',1,0,284,3,width,5)]
        for i in range(count):
            span = width/count
            trim.append(('Millwork',.75,(i+.5)*span-width/2,55,1,span-.65,91))
        return [(key,x,y+center,z,w,d,h) for key,x,y,z,w,d,h in trim]

    def study_panel():
        # Local Y points west from the existing pivot (109 cm east of bay center).
        # The bathroom opening spans local Y 145..249 and rises to 224 cm.
        pieces = panel_pieces(297.5,12,-3.75) + panel_pieces(121.5,5,309.75)
        pieces += [('Papering',0,197,262,1,104,76),
                   ('Walnut',1,197,293,5,104,13),('Millwork',1,197,284,3,104,5)]
        return make('DeskPanel','WoodSoft',pieces,[(0,-3.75,150,1,297.5,300),
                    (0,309.75,150,1,121.5,300),(0,197,262,1,104,76)],0)

    if rebuild_study:
        return study_panel()
    if rebuild_nightstand:
        return cabinet('Nightstand',57,44,2,1)
    picture = [('Walnut',0,0,38,3,169,93),('Brass',1.6,0,38,.5,164,88),
               ('Paper',2,0,38,.5,162,86),('Sunset',2.4,0,38,.5,152,76)]
    bench = [('Millwork',0,0,19,44,147,21),('Walnut',0,0,31,49,153,5),
             ('Brass',0,0,29,49.2,153.2,1)]
    for i in range(-3,4):
        bench.append(('Entry',0,i*21.5,39,48,21.45,11))
    for i in (-1,1):
        bench.append(('Walnut',0,i*66,5,40,11,10))
    blinds = [('Walnut',0,0,141,9,204,6),('Velour',3,0,126,6,199,26),
              ('Rust',6,0,115,1,198,3)]
    for i in range(29):
        blinds.append(('Paper',0,0,4*i,3,112,3.5))
    return {
        'Dresser':cabinet('Dresser',174,54,3,3),
        'Nightstand':cabinet('Nightstand',57,44,2,1),
        'Panel':make('Panel','WoodSoft',panel_pieces(625,25),[(0,0,150,1,625,300)],0),
        'DeskPanel':study_panel(),
        'Landscape':make('Landscape','WoodSoft',picture,[(.6,0,38,4.3,169,93)],.14),
        'Bench':make('Bench','WoodHard',bench,[(0,0,23,48,150,43)],.45),
        'Blinds':make('Blinds','WoodSoft',blinds,[(0,0,56,3,112,115),(3,0,128,7,199,31)],0),
        'Carpet':make('Carpet','Fabric',[('Tread',0,0,.15,524,625,.3)],[(0,0,.15,524,625,.3)],0)
    }


def put(a,mesh,x,y,z,yaw=0):
    a.modify()
    c = a.static_mesh_component
    c.modify()
    c.set_editor_property('override_materials', [])
    c.set_static_mesh(mesh)
    a.set_actor_location_and_rotation(V(x,y,z),R(0,0,yaw),False,True)
    return c


def fixed(label,mesh,x,y,z,yaw=0,number=106):
    a = spawn(u.VictoriaImpactSurface,f'{number} '+label,x,y,z,yaw)
    c = put(a,mesh,x,y,z,yaw)
    c.set_editor_property('weapon_decal',asset('/Game/BodycamFPSKIT/ParticleEffects/Materials/M_Impact_Decal'))
    c.set_editor_property('surface_decals',{c.get_material(i):asset('/Game/Apartment/M_BreachAlloy')
                          for i in range(c.get_num_materials()) if 'Brass' in c.get_material(i).get_name()})
    return a


def loose(label,mesh,x,y,support,yaw,mass,core,number=106):
    bounds = mesh.get_bounds()
    half = bounds.box_extent
    a = spawn(u.VictoriaLooseProp,f'{number} '+label,x,y,support+half.z+.15,yaw)
    body = a.get_editor_property('body')
    visual = a.get_editor_property('visual')
    body.modify()
    visual.modify()
    body.set_box_extent(V(.96*half.x,.96*half.y,half.z),False)
    body.set_phys_material_override(asset(PM+core))
    visual.set_static_mesh(mesh)
    visual.set_relative_location(V()-bounds.origin,False,False)
    visual.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    a.set_editor_property('mass_kg',mass)
    return a


def study(models, room):
    fixed('Study wall',models['DeskPanel'],919,-634,0,90)
    clock = fixed('Wall clock',asset('/Game/Apartment/Salvage/wall_clock_mesh'),929,-632,196)
    clock.static_mesh_component.set_phys_material_override(asset(PM+'Plastic'))
    loose('Pen',models['Pen'],927,-561,89.3,0,.12,'Plastic')
    chair = put(room['KitchenChair'],asset('/Game/Apartment/Salvage/painted_wooden_chair_01_mesh'),
                903,-503,.45,168)
    chair.set_phys_material_override(asset(PM+'WoodHard'))


def main():
    assert '-run=pythonscript' in u.SystemLibrary.get_command_line().lower()
    saves = u.EditorLoadingAndSavingUtils
    world = saves.load_map(LEVEL)
    assert world
    wp = u.WorldPartitionBlueprintLibrary
    wp.pin_actors([d.guid for d in wp.get_actor_descs()])
    room = {}
    for a in actors.get_all_level_actors():
        p = a.get_actor_location()
        if 547 < p.x < 1073 and -640 < p.y < 0:
            room[a.get_actor_label().removeprefix('Pinecrest ')] = a
    assert 'Room 106' in room and '106 Landscape' not in room
    finishes = palette()
    models = {**fab_models(), **furniture(finishes)}
    fixed('East panel',models['Panel'],1072,-321,0,180)
    fixed('West panel',models['Panel'],548,-321,0)
    fixed('Landscape',models['Landscape'],1069,-291,139,180)
    fixed('Bench',models['Bench'],940,-63,.3,90)
    fixed('Blinds',models['Blinds'],936,-19,98,90)
    put(room['Aubusson'],models['Carpet'],810,-321,0)
    room['Aubusson'].set_actor_label('Pinecrest 106 carpet')
    bed = room['DoubleBed']
    bed.modify()
    bed.static_mesh_component.modify()
    bed.static_mesh_component.set_material(4,finishes['Quilt'])
    bed.set_actor_location(V(946,-291,.3),False,True)
    for i,y in enumerate((-166,-416)):
        fixed('Nightstand '+str(i+1),models['Nightstand'],1037,y,.3,180)
        # Wired lamps are fixed; the clock, books and electronics are separate physics bodies.
        fixed('Reading light '+str(i+1),models['BedLamp'],1041,y,65.65,180)
        lamp('106 Amber '+str(i+1),1015,y,89,3.7,161,3120)
    loose('Alarm',asset('/Game/Apartment/Salvage/alarm_clock_01_mesh'),1026,-148,56.3,-90,.56,'MetalThin')
    put(room['Media'],models['Dresser'],586,-289,.3)
    room['Media'].set_actor_label('Pinecrest 106 Dresser')
    loose('CRT',models['Television'],587,-283,76.3,0,14,'Plastic')
    loose('Radio',models['Radio'],585,-346,76.3,-90,3.4,'WoodHard')
    loose('Hardbacks',models['Books'],867,-591,89.3,-6,4.2,'Solid')
    # The desk and its accessories share the original scene pivot.
    put(room['WritingDesk'],models['Table'],918,-589,61.1)
    fixed('Desk lamp',models['Lamp'],918,-589,61.2)
    lamp('106 Work light',927,-580,119,4,185,3010)
    study(models,room)
    light = room['106 Main']
    light.modify()
    c = light.get_component_by_class(u.PointLightComponent)
    c.modify()
    c.set_intensity(12)
    c.set_temperature(4580)
    packages = list(saves.get_dirty_map_packages()) + list(saves.get_dirty_content_packages())
    changed = [p for p in packages if 'PinecrestMotel' in p.get_path_name()]
    assert saves.save_packages(changed,True)
    u.log_warning('ROOM 106 saved '+str(len(changed)))


if __name__ == '__main__':
    if '-HubRestoreFab' in u.SystemLibrary.get_command_line():
        fab_models()
    else:
        main()
