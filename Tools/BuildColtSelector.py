"""Refresh the Colt furniture and two-position selector in a renderer-enabled editor."""
import math
import runpy
from pathlib import Path

import unreal as u


ROOT = '/Game/Weapons/ColtACR/'
GUN = ROOT+'BP_Weapon_ColtACR'
ASSETS = u.EditorAssetLibrary
GEO = u.GeometryScript_AssetUtils
OK = u.GeometryScriptOutcomePins.SUCCESS
# The modeled hub is offset slightly from the kit skeleton's selector joint.
HUB = u.Vector(0,-4.03553,-1.4294)
Model = runpy.run_path(str(Path(u.Paths.project_dir())/'Tools/RifleGeometry.py'))['Model']
fab = runpy.run_path(str(Path(u.Paths.project_dir())/'Tools/FabMagazine.py'))
STAMP = 3


def stamp_material():
    path = ROOT+'M_ACR_Stamp'
    if ASSETS.does_asset_exist(path):
        return u.load_asset(path)
    mat = ASSETS.duplicate_asset('/Game/Weapons/AAI/M_AAI_Paint',path)
    lib = u.MaterialEditingLibrary
    for node in lib.get_material_expressions(mat):
        if isinstance(node,u.MaterialExpressionConstant3Vector):
            node.set_editor_property('constant',u.LinearColor(.003,.003,.003,1))
    prop = u.MaterialProperty
    for slot,value in [(prop.MP_METALLIC,0.),(prop.MP_SPECULAR,.025),(prop.MP_ROUGHNESS,.86)]:
        node = lib.create_material_expression(mat,u.MaterialExpressionConstant)
        node.set_editor_property('r',value)
        assert lib.connect_material_property(node,'',slot)
    assert not lib.recompile_material(mat)
    assert ASSETS.save_loaded_asset(mat,False)
    return mat


def receiver_marks(m):
    # The magwell and rear receiver have different face depths. Keep the
    # etched lines just proud of each face without covering its texture.
    center, depth = 7.13,1.358
    for text,z,size in [('COLT',-1.87,.058),('A.C.R.',-2.53,.079),
                        ('CAL. 5.56 MM.',-3.08,.05),('CACR014',-3.61,.058)]:
        m.legend(STAMP,text,center,depth,z,size,.66)
    for text,x,z,size in [("COLT'S FIREARMS DIVISION",-.95,-.14,.031),
                          ('COLT INDUSTRIES',-.38,-.48,.034),
                          ('HARTFORD, CONN.',-.38,-.82,.034),('U.S.A.',-.43,-1.16,.034),
                          ('SAFE',-2.52,-2.23,.048),('FIRE',-4.04,-.34,.048),
                          ('AUTO',-5.58,-1.57,.048)]:
        m.legend(STAMP,text,x,1.197,z,size,.73)

    # Outline the rearing horse and lance inside the circular Colt stamp.
    def stroke(points,width=.026):
        for (x,y),(a,b) in zip(points,points[1:]):
            k = width*.5/math.hypot(a-x,b-y)
            dx,dy = (b-y)*k,(x-a)*k
            m.face(STAMP,'w_frame',*((center-.82*h,-depth,-.47+.82*v) for h,v in
                [(x-dx,y-dy),(a-dx,b-dy),(a+dx,b+dy),(x+dx,y+dy)]))
    def ring(x,y,r,n):
        stroke([(x+r*math.cos(math.tau*i/n),y+r*math.sin(math.tau*i/n)) for i in range(n+1)])
    ring(0,0,1,64)
    ring(.95,.94,.105,16)
    m.legend(STAMP,'R',center-.779,depth,.247,.016,.77)
    stroke([(-.57,.33),(-.35,.53),(-.36,.68),(-.23,.57),(-.08,.53),
            (.06,.37),(.13,.21),(.42,.09),(.51,-.06),(.46,-.22),(.62,-.41),
            (.51,-.67),(.38,-.68),(.48,-.43),(.24,-.29),(.11,-.19),(-.15,-.1),
            (-.33,.04),(-.32,.27),(-.28,.39),(-.5,.25),(-.57,.33)],.036)
    stroke([(-.29,.19),(-.54,.13),(-.72,-.14),(-.67,-.23),(-.49,.02),(-.29,.03)])
    stroke([(-.19,.02),(-.35,-.15),(-.51,-.32),(-.5,-.44),(-.26,-.26),(-.03,-.08)])
    stroke([(.32,-.18),(.12,-.44),(.26,-.66),(.14,-.68),(-.01,-.46),(.11,-.19)])
    stroke([(.38,.09),(.6,.07),(.78,-.12),(.77,-.35),(.6,-.09),(.49,-.03)])
    stroke([(-.83,.3),(.08,.4)],.035)
    stroke([(-.37,-.72),(.57,-.72)],.041)
    stroke([(-.21,-.8),(.36,-.8)])


def furniture(mesh):
    # Replace only our slot-1 additions behind the barrel shoulder. Retain the
    # original textured kit geometry, selector paint, muzzle and barrel UVs.
    points = mesh.get_all_vertex_positions(False)[1].convert_vector_list_to_array()
    replace = []
    # The kit round stays in the receiver instead of following the magazine.
    replace_bones = {mesh.get_bone_index(b)[2] for b in ('w_bullet','w_magazine')}
    fixed = {i for i in range(len(points)) if mesh.get_vertex_bone_weights(i)[1][0].bone_index in replace_bones}
    for tid in range(mesh.get_triangle_count()):
        mat = mesh.get_triangle_material_id(tid)[0]
        if mat>=STAMP or mesh.get_triangle_indices(tid)[0].x in fixed:
            replace.append(tid)
            continue
        if mat not in (1,2):
            continue
        tri = mesh.get_triangle_indices(tid)[0]
        depths = [points[i].y for i in (tri.x,tri.y,tri.z)]
        if (mat==1 and min(depths)<38.46) or (mat==2 and min(depths)>0):
            replace.append(tid)
    assert replace
    for tid in replace:
        mesh.delete_triangle_from_mesh(tid,True)
    mesh.compact_mesh()
    m = Model(True)
    m.molded(1,[(-29.72,-2.68,5.91,1.42),(-29.41,-2.64,6.16,1.69),
                (-28.81,-2.6,6.07,1.64),(-28.51,-2.59,5.77,1.49)],power=.35)
    m.molded(1,[(-29.48,2.2,1.18,1.63),(-28.97,2.23,1.26,1.77),
                (-17.35,2.22,1.19,1.7),(-16.57,2.21,1.02,1.52)],power=.46)
    m.molded(1,[(-29.33,-4.77,3.72,1.21),(-28.47,-4.63,3.48,1.26),
                (-18.67,-2.12,1.05,1.13),(-17.36,-1.78,.64,1.04)],power=.31)
    m.molded(1,[(-11.89,-8.73,1.87,1.24,-.69),(-11.62,-8.63,2.26,1.52,-.77),
                (-11.12,-8.38,2.08,1.46,-.74),(-7.33,-6.29,2.12,1.53,-.43),
                (-5.36,-5.26,1.94,1.44,-.24),(-3.61,-4.97,1.75,1.39,0),
                (-2.39,-5.05,2.45,1.42,0)],True,.64)
    for side in (-1,1):
        for x,z in [(-27.98,-2.23),(-19.56,-1.97)]:
            m.fastener(1,1,x,side*1.24,z,.28)
    m.molded(1,[(10.65,1.36,2.08,2.04),(10.8,1.36,2.43,2.36),(11.22,1.36,2.45,2.39),
                (11.39,1.36,2.35,2.28),(37.65,1.36,2.35,2.28),(37.9,1.36,2.45,2.39),
                (38.18,1.36,2.43,2.36),(38.4,1.36,2.14,2.09)],power=.68)
    m.panel(1,[(37.16,1),(38.45,1),(38.45,6.09),(38.19,6.36),(37.25,6.36)],.49,bevel=.12)
    m.turned(1,[(38.11,1.04),(38.28,1.18),(38.72,1.08),(38.43,.91)],steps=48)
    # Circular vents with rolled lips. Join adjacent cells without internal end walls.
    pitch = 2.04
    for k in range(13):
        def loop(y,r=None):
            ring = []
            for j in range(32):
                a = math.tau*j/32
                c,s = math.cos(a),math.sin(a)
                scale = r or 1/max(abs(c),abs(s))
                ring.append((10.9+pitch*(k+.5)+c*scale*(1 if r else pitch*.5),y,4.58+s*scale*(1 if r else 1.04)))
            return ring
        rings = [loop(-.48),loop(-.48,.64),loop(-.4,.56),loop(.4,.56),loop(.48,.64),loop(.48)]
        for j in range(32):
            for a,b in zip(rings,rings[1:]):
                m.face(1,'w_frame',a[j-1],a[j],b[j],b[j-1])
            a,b = rings[-1],rings[0]
            if abs(a[j-1][0]-a[j][0])>.001 or (k==0 and a[j][0]<11) or (k==12 and a[j][0]>37):
                m.face(1,'w_frame',a[j-1],a[j],b[j],b[j-1])
    receiver_marks(m)
    fab['append'](m,5,4,5.83,1.12)
    return m.build(target=mesh)


def selector_pose(sk, single):
    mesh = u.DynamicMesh()
    lod = u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL)
    assert GEO.copy_mesh_from_skeletal_mesh(sk,mesh,u.GeometryScriptCopyMeshFromAssetOptions(),lod)[1] == OK
    _,valid,bone = mesh.get_bone_index('w_selector')
    assert valid
    points = mesh.get_all_vertex_positions(False)[1].convert_vector_list_to_array()
    ids = [i for i,v in enumerate(points) if v.x > 0 and mesh.get_vertex_bone_weights(i)[1][0].bone_index == bone]
    # The original mesh has a downward paddle. Re-running on the installed
    # auto pose must not rotate it a second time or duplicate the paint.
    down = min(points[i].z for i in ids) < -3.4
    if not any(str(m.material_slot_name)=='SelectorPaint' for m in sk.get_editor_property('materials')):
        assert down
        start = mesh.get_vertex_count()
        verts = [HUB+u.Vector(1.464,y,z) for y,z in [(-.18,.47),(.18,.47),(0,.84)]]
        mesh.append_buffers_to_mesh(u.GeometryScriptSimpleMeshBuffers(
            vertices=verts,normals=[u.Vector(1,0,0)]*3,triangles=[u.IntVector(0,2,1)],
            uv0=[u.Vector2D(0,0),u.Vector2D(1,0),u.Vector2D(.5,1)]),2)
        for i in range(start,start+3):
            assert mesh.set_vertex_bone_weights(i,[u.GeometryScriptBoneWeight(bone_index=bone,weight=1)])[1]
            ids.append(i)
    if down != single:
        selection = mesh.convert_index_array_to_mesh_selection(ids,u.GeometryScriptMeshSelectionType.VERTICES)[1]
        mesh.rotate_mesh_selection(selection,u.Rotator(90 if single else -90,0,0),HUB)
    result = mesh.get_all_vertex_positions(False)[1].convert_vector_list_to_array()
    assert (min(result[i].z for i in ids) < -3.4) == single
    assert (max(result[i].y for i in ids) > -2) != single
    return mesh


def build_art():
    assert not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
    sk = u.load_asset(ROOT+'SKM_ColtACR')
    gun = u.load_asset(GUN)
    live = u.get_default_object(gun.generated_class())
    assert live.fire_mode == type(live.fire_mode).AUTO
    auto = furniture(selector_pose(sk,False))
    single = furniture(selector_pose(sk,True))
    assert auto.get_vertex_count()==single.get_vertex_count()
    slots = sk.get_editor_property('materials')
    names = [str(m.material_slot_name) for m in slots]
    mats = [m.material_interface for m in slots]
    if 'SelectorPaint' not in names:
        names.append('SelectorPaint')
        mats.append(u.load_asset('/Game/Weapons/AAI/M_AAI_Paint'))
    if 'ReceiverStamp' not in names:
        names.append('ReceiverStamp')
        mats.append(None)
    assert names[:4] == ['Mat_Weapon','Polymer','SelectorPaint','ReceiverStamp']
    names[4:] = ['Fab556','STANAG']
    mats[4:] = [fab['standard'](),fab['steel']()]
    mats[STAMP] = stamp_material()
    for mat in (mats[0],mats[2]):
        if not mat.get_editor_property('used_with_morph_targets'):
            mat.set_editor_property('used_with_morph_targets',True)
            assert not u.MaterialEditingLibrary.recompile_material(mat)
            assert ASSETS.save_loaded_asset(mat,False)
    opts = u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_tangents=True,
        replace_materials=True,new_materials=mats,new_material_slot_names=names)
    lod = u.GeometryScriptMeshWriteLOD()
    assert GEO.copy_mesh_to_skeletal_mesh(auto,sk,opts,lod)[1] == OK
    morph = u.GeometryScriptCopyMorphTargetToAssetOptions(overwrite_existing_target=True,copy_normals=True)
    assert GEO.copy_morph_target_to_skeletal_mesh(single,sk,'SelectorSingle',morph,lod)[1] == OK
    assert ASSETS.save_loaded_asset(sk,False)


def build():
    build_art()
    gun = u.load_asset(GUN)
    tool = u.get_default_object(u.BlueprintDslToolset)
    scope = 'EventGraph/self.ChangeFireMode'
    graph = tool.call_method('Read',(GUN,scope,False)).get_editor_property('Dsl')
    if 'SelectorSingle' not in graph:
        for mode,weight in [('NewEnumerator4',0),('NewEnumerator0',1)]:
            key = f'(set `self.FireMode` "{mode}")'
            assert graph.count(key) == 1
            graph = graph.replace(key,key+f'\n      (`SkeletalMeshComponent.SetMorphTarget` (`self.Item_Mesh`) "SelectorSingle" {weight}.0 true)')
        tool.call_method('Write',(GUN,graph,scope))
        assert u.BlueprintEditorLibrary.compile_blueprint(gun)
        assert ASSETS.save_loaded_asset(gun,False)


if __name__ == '__main__':
    build()
