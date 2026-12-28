"""Final Pinecrest guest room pass, after PinecrestLounge."""
import sys
from math import cos, pi, sin
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
from BuildDoorHardware import read
from PinecrestFurniture import FREE, model
from PinecrestHub import LEVEL, PM, ROOT, R, V, actors, asset, configure, lib, me, mp, pattern, put, save, tools
from PinecrestRooms import rooms, verify


def chair():
    source = asset(FREE+'Elegant_chair')
    path = ROOT+'Materials/MI_Hub_Lounge'
    if not lib.does_asset_exist(path):
        mat = tools.create_asset('MI_Hub_Lounge',ROOT+'Materials',u.MaterialInstanceConstant,
                                 u.MaterialInstanceConstantFactoryNew())
        me.set_material_instance_parent(mat,source.get_material(0))
        mat.set_editor_property('phys_material',asset(PM+'Fabric'))
        mat.set_editor_property('override_phys_material',True)
        me.set_material_usage_override(mat,u.MaterialUsage.MATUSAGE_NANITE)
        me.update_material_instance(mat)
        save(mat)
    return model('Lounge',read(source),{'Leather':asset(path)},'Fabric',
                 [(0,12,43,97,89,19),(0,-37,74,90,24,42),(0,-52,110,84,17,30),
                  (0,0,18,11,11,36),(-51,5,65,14,56,10),(51,5,65,14,56,10)])


def glass():
    name = 'M_Hub_SmokedGlass'
    path = ROOT+'Materials/'+name
    if lib.does_asset_exist(path):
        return asset(path)
    mat = tools.create_asset(name,ROOT+'Materials',u.Material,u.MaterialFactoryNew())
    mat.set_editor_property('phys_material',asset(PM+'Glass'))
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property('translucency_lighting_mode',u.TranslucencyLightingMode.TLM_SURFACE)
    tint = me.create_material_expression(mat,u.MaterialExpressionConstant3Vector,-350,0)
    tint.set_editor_property('constant',u.LinearColor(.075,.13,.14,1))
    assert me.connect_material_property(tint,'',mp.MP_BASE_COLOR)
    for i,(prop,value) in enumerate([(mp.MP_OPACITY,.26),(mp.MP_ROUGHNESS,.14)]):
        node = me.create_material_expression(mat,u.MaterialExpressionConstant,-350,200+i*140)
        node.set_editor_property('r',value)
        assert me.connect_material_property(node,'',prop)
    return save(mat)


def window_mesh(name,dm,slots,core,hulls):
    path = ROOT+'Meshes/SM_Hub_'+name
    if lib.does_asset_exist(path):
        mesh = asset(path)
        _,result = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(
            dm,mesh,u.GeometryScriptCopyMeshToAssetOptions(),u.GeometryScriptMeshWriteLOD(),False)
    else:
        mesh,result = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(
            dm,path,u.GeometryScriptCreateNewStaticMeshAssetOptions())
    assert result == u.GeometryScriptOutcomePins.SUCCESS
    mesh.set_editor_property('static_materials',[u.StaticMaterial(material_interface=m,material_slot_name=k)
                                                for k,m in slots.items()])
    return configure(mesh,core,hulls)


def drapes():
    fabric = pattern('Pleat','Fabric',"""
        float2 uv = float2(abs(P.x),P.z);
        float weave = .94+.04*cos(uv.y*12)+.02*sin(uv.x*15);
        float3 c = float3(.056,.161,.146);
        float stripe = abs(frac((uv.y-82)/5.)-.5);
        if ((uv.y<95 || uv.y>224) && stripe<.11) c=float3(.47,.258,.084);
        return weave*c;
    """,.88)
    # Gathered header opening out to a slightly uneven hem. The two sides
    # have distinct phases and a folded return rather than intersecting strips.
    dm = u.DynamicMesh()
    dm.enable_material_i_ds()
    nx,nz = 112,32
    for side in (-1,1):
        vertices,uvs,triangles = [],[],[]
        for j in range(nz+1):
            t = j/nz
            for i in range(nx+1):
                s = i/nx
                phase = 14*pi*s+.25*sin(s*13+t*4+side)+t*.65*sin(9*s+side)
                x = 54+s*48+sin(t*pi)*1.4-(1-s)*7*t*t
                y = -28+(3.1+1.4*t)*cos(phase)+.5*sin(phase*2)+1.1*sin(t*6+4*s)
                z = 234-156*t+t*t*(1.05*cos(phase)+.6*sin(10*s))
                vertices.append(V(side*x,y,z))
                uvs.append(u.Vector2D(s,t))
                if i and j:
                    a = j*(nx+1)+i
                    for b,c in [(a-1,a-nx-2),(a-nx-2,a-nx-1)]:
                        triangles.append(u.IntVector(a,b,c) if side>0 else u.IntVector(a,c,b))
        buf = u.GeometryScriptSimpleMeshBuffers()
        buf.vertices,buf.uv0,buf.triangles = vertices,uvs,triangles
        dm.append_buffers_to_mesh(buf)
    dm.recompute_normals(u.GeometryScriptCalculateNormalsOptions())
    if not fabric.get_editor_property('two_sided'):
        fabric.set_editor_property('two_sided',True)
        save(fabric)
    op = u.GeometryScriptPrimitiveOptions()
    op.material_id = 1
    dm.append_cylinder(op,u.Transform(location=V(-107,-28,235),rotation=R(0,-90,0)),1.5,214,24)
    for side in (-1,1):
        dm.append_cylinder(op,u.Transform(location=V(101*side,-28,235),rotation=R(90,0,0)),.85,21,16)
    for side in (-1,1):
        dm.append_sphere_lat_long(op,u.Transform(location=V(108*side,-28,235)),3.2,12,20)
        for i in range(8):
            dm.append_cylinder(op,u.Transform(location=V(side*(54+i*6.85),-25,233)),.85,4,12)
    bounds = dm.get_mesh_bounding_box()
    assert bounds.min.x > -112 and bounds.max.x < 112 and bounds.min.y > -36
    return window_mesh('PleatedDrapes',dm,{'Cloth':fabric,'Rod':asset(ROOT+'Materials/M_Hub_Brass')},
                       'Fabric',[(s*76,-28,156,48,2,156) for s in (-1,1)])


def sash():
    paint = pattern('Sash','WoodHard','return float3(.49,.391,.27);',.48)
    dm = u.DynamicMesh()
    dm.enable_material_i_ds()
    op = u.GeometryScriptPrimitiveOptions()
    def box(slot,x,y,z,w,d,h,roll=0):
        op.material_id = slot
        dm.append_box(op,u.Transform(location=V(x,y,z),rotation=R(roll,0,0)),w,d,h,
                      origin=u.GeometryScriptPrimitiveOriginMode.CENTER)

    # Applied stops and weather seals, inset into each side of the original
    # divided-light casing. Keep the existing glass and door frame separate.
    for face in (-1,1):
        for center in (-45,45):
            for mid,height in [(142.5,87),(205.5,31)]:
                for sign in (-1,1):
                    box(0,center+sign*40.8,face*3.3,mid,2.4,4.8,height)
                    box(0,center,face*3.3,mid+sign*(height/2-1.15),79.2,4.8,2.3)
                    box(1,center+sign*39.2,face*1.45,mid,.8,1.2,height-4.6)
                    box(1,center,face*1.45,mid+sign*(height/2-2.7),77.6,1.2,.8)
    box(2,0,-15,96,199,10,3)
    box(0,0,-14,91,192,7,6)
    box(2,0,-16,225,195,7,6)
    for i in range(29):
        box(0,0,-15.5,220-i*4.1,179,5,.32,49)
    for x in (-66,-25,25,66):
        box(2,x,-17.7,162,.48,.45,121)
    box(0,0,-15,101,179,5,1.5)
    bevel = u.GeometryScriptMeshBevelSelectionOptions()
    bevel.bevel_distance = .085
    bevel.subdivisions = 2
    bevel.infer_material_id = True
    dm.apply_mesh_bevel_selection(dm.select_mesh_sharp_edges(72)[1],
        u.GeometryScriptMeshBevelSelectionMode.SELECTED_EDGES,bevel)
    return window_mesh('Sash',dm,{'Paint':paint,'Seal':asset('/Game/Apartment/M_Apt_Ink'),
                       'Trim':asset('/Game/Env/Pinecrest/Finishes/MI_Pinecrest_Walnut')},
                       'WoodHard',[(0,-15,96,199,10,3),(0,-16,225,195,7,6),
                                   (0,-15.5,161,179,1.2,119)])


def place(seat,cloth,frame,pane):
    level = actors.get_all_level_actors()
    for number,room in rooms():
        x = room['Main'].get_actor_location().x
        center = room['DoubleBed'].get_actor_location().y
        for key in ('TV console','CRT'):
            a = room[key]
            a.modify()
            p = a.get_actor_location()
            a.set_actor_location(V(p.x,center,p.z),False,True)
        a = room.get('Lounge chair') or room['Loveseat']
        put(a,seat,x-197,-495,.3,-48)
        a.set_actor_scale3d(V(.8,.8,.8))
        a.set_actor_label(f'Pinecrest {number} Lounge chair')
        if 'End table' in room:
            table = room['End table']
            table.modify()
            table.set_actor_location(V(x-218,-403,.3),False,True)
        put(room['Blinds'],frame,x+126,-.01,0)
        for label in ('Drapes','Window'):
            a, = [a for a in level if a.get_actor_label()=='Pinecrest '+label
                  and abs(a.get_actor_location().x-x-126)<1]
            if label=='Drapes':
                put(a,cloth,x+126,0,0)
            else:
                a.modify()
                a.static_mesh_component.modify()
                # Translucency needs the conventional render path for the pane only.
                a.static_mesh_component.set_editor_property('disallow_nanite',True)
                a.static_mesh_component.set_material(0,pane)


if __name__=='__main__':
    cmd = u.SystemLibrary.get_command_line()
    assert '-run=pythonscript' in cmd.lower()
    seat = chair()
    if '-HubRestoreFab' not in cmd:
        if '-LayoutOnly' in cmd:
            cloth = asset(ROOT+'Meshes/SM_Hub_PleatedDrapes')
            frame = asset(ROOT+'Meshes/SM_Hub_Sash')
        else:
            cloth,frame = drapes(),sash()
        pane = glass()
        saves = u.EditorLoadingAndSavingUtils
        assert saves.load_map(LEVEL)
        wp = u.WorldPartitionBlueprintLibrary
        wp.pin_actors([d.guid for d in wp.get_actor_descs()])
        place(seat,cloth,frame,pane)
        verify()
        dirty = list(saves.get_dirty_map_packages())+list(saves.get_dirty_content_packages())
        changed = [p for p in dirty if 'PinecrestMotel' in p.get_path_name()]
        assert saves.save_packages(changed,True)
        u.log_warning('CORNER saved '+str(len(changed)))
