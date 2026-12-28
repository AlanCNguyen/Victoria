"""Build the Colt variant from AB3DX's Fab M16A2 in Unreal, outside PIE."""
import math
import runpy
from pathlib import Path

import unreal as u


ROOT = '/Game/Weapons/ColtACR/'
PACK = '/Game/m16A2/'
KIT = '/Game/BodycamFPSKIT/Character/Animations/WeaponAnims/Rifle/'
MESH = ROOT+'SKM_ColtACR_M16A2'
TOOLS = Path(u.Paths.project_dir())/'Tools'
V = u.Vector
WORLD = u.AnimPoseSpaces.WORLD
RAW = u.AnimPoseEvaluationOptions(should_retarget=False)
GEO = u.GeometryScript_AssetUtils
OK = u.GeometryScriptOutcomePins.SUCCESS
ASSETS = u.EditorAssetLibrary
OFFSET = V(0,-9.65,-10.755)
MUZZLE = 3.77 + 20*2.54  # Kit reference pose, cm along mesh Y, before the device.
TIP = MUZZLE+2.94
INSPECT_PUSH = 8.  # cm, see inspect_clearance
BRAKE_SLOT = 11
RIB_TOP = 6.85
POST_TOP = RIB_TOP+.48
BORE = 2.055
# Seated cross-sections at kit Z=-4: leave a little clearance for the
# steel shell. Keep the rail, controls and stock neck in the same frame.
LENGTH = (6.41+.26)/7.85
WIDTH = (2.24+.14)/2.92
FAB_CENTER = (1.46+9.31)/2
STEEL_CENTER = (2.62+9.03)/2
ARM_KEYS = runpy.run_path(str(TOOLS/'BuildRifleInspect.py'))['arm_keys']


def asset(path,source):
    obj = u.load_asset(path) if ASSETS.does_asset_exist(path) else ASSETS.duplicate_asset(source.get_path_name(),path)
    assert obj and obj != source,path
    return obj


def read(sk):
    mesh = u.DynamicMesh()
    # The two source models have unrelated imported vertex-ID maps. Render
    # vertices can be merged without retaining stale IDs in the morph target.
    lod = u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA)
    assert GEO.copy_mesh_from_skeletal_mesh(sk,mesh,u.GeometryScriptCopyMeshFromAssetOptions(),lod)[1]==OK
    return mesh


def points(mesh):
    return list(mesh.get_all_vertex_positions(False)[1].convert_vector_list_to_array())


def furniture(sk):
    mesh = read(sk)
    verts = points(mesh)
    for tid in reversed(range(mesh.get_triangle_count())):
        mat = mesh.get_triangle_material_id(tid)[0]
        tri = mesh.get_triangle_indices(tid)[0]
        face = [verts[i] for i in (tri.x,tri.y,tri.z)]
        depth = min(v.y for v in face)
        if mat==1 and depth>=10.6 and all(abs(v.x)<.51 for v in face) and (
                min(v.z for v in face)>3.53 or (depth>37.1 and min(v.z for v in face)>.99)):
            mesh.delete_triangle_from_mesh(tid,True)
            continue
        if mat in (4,5) or (mat==1 and 10.6<=depth<38.46):
            continue
        mesh.delete_triangle_from_mesh(tid,True)
    mesh.compact_mesh()
    assert max(v.z for v in points(mesh))<4
    return mesh


def kit_stock(base):
    # Retain only the American Rifle extension tube. The kit's shell and
    # release lever would protrude through the slimmer reference profile.
    mesh = read(u.load_asset(KIT+'Weapon/SKM_AmericanRifle'))
    verts = points(mesh)
    keys = [tuple(round(x,3) for x in p.to_tuple()) for p in verts]
    graph = {}
    faces = []
    for tid in range(mesh.get_triangle_count()):
        tri = mesh.get_triangle_indices(tid)[0]
        ids = [keys[j] for j in (tri.x,tri.y,tri.z)]
        faces.append(ids[0])
        for key in ids:
            graph.setdefault(key,set()).update(ids)
    def connected(pending):
        found = set()
        while pending:
            key = pending.pop()
            if key not in found:
                found.add(key)
                pending.extend(graph[key])
        return found
    tube = connected([key for key in graph if abs(key[1]+23.712)<.002 and key[2]>0])
    assert len(tube)==48 and -8.6<max(p[1] for p in tube)<-8.5
    for tid in reversed(range(len(faces))):
        if faces[tid] not in tube:
            mesh.delete_triangle_from_mesh(tid,True)
        else:
            mesh.set_triangle_material_id(tid,1,True)
    mesh.compact_mesh()
    points_kit = points(mesh)
    for i,p in enumerate(points_kit):
        p.y = -12.1 if p.y>-9 else -24.
        p.z += BORE-1.801
        mesh.set_vertex_position(i,p,True)
    base.append_mesh(mesh,u.Transform())
    model = runpy.run_path(str(TOOLS/'RifleGeometry.py'))['Model'](True)
    stock_shell(model)

    front_sight(model)
    muzzle_detail(model)
    # Append separately to preserve the magazine's UV1 round identifiers.
    base.append_mesh(model.build(u.load_asset(ROOT+'SKM_ColtACR')),u.Transform())


def stock_shell(model):
    # Stations trace the side photo (1024 x 679). Remove its slight tilt
    # and anchor the shoulder end rather than moving the weapon in hand.
    # In the full side reference, the shell occupies 135 of 719 pixels
    # and the butt is 96 pixels tall. Scale the paddle and pin with it.
    profile = TIP+34.46
    length = profile*(135/719)/699
    height = profile*(96/719)/461
    width = length/.021
    def x(u):
        return -34.46+(950-u)*length

    def z(u,v):
        return BORE+(193-v-.031*(u-250))*height

    def skin(stations,roundness):
        sections = [(x(u),z(u,(top+bottom)/2),(bottom-top)*height/2,w*width)
                    for u,top,bottom,w in reversed(stations)]
        model.molded(1,sections,power=roundness)

    # Cheekpiece and tapered web. The step in the web leaves a real
    # opening below the rear of the cheekpiece, not a dark painted line.
    skin([(251,132,264,1.46),(256,123,276,1.64),(271,122,278,1.7),
          (864,103,263,1.7),(925,100,251,1.55),(938,117,244,1.42)],.54)
    skin([(274,262,351,.64),(280,258,357,.71),(358,256,357,.71),
          (360,256,340,.71),(407,254,340,.71),(410,254,353,.73),
          (516,252,355,.73),(773,245,454,.73),(784,244,459,.73),
          (786,283,460,.73),(797,284,465,.73),(875,281,503,.73),
          (900,280,522,.73),(911,264,531,.7)],.17)
    skin([(894,102,507,.78),(902,84,529,1.12),(914,75,536,1.48),
          (937,77,534,1.55),(946,91,488,1.52),(950,134,315,1.4)],.3)
    # Open sling loop above the heel.
    skin([(776,94,112,.32),(780,81,112,.35),(790,80,110,.35),(793,93,109,.33)],.35)
    skin([(783,83,94,.33),(794,80,93,.35),(904,76,90,.35),(915,78,93,.33)],.31)
    # A single curved paddle, with the vertical plunger visible on both sides.
    skin([(294,341,371,1.08),(299,319,371,1.15),(316,309,370,1.2),
          (432,303,364,1.2),(449,303,365,1.2),(466,310,372,1.2),
          (544,349,416,1.2),(565,364,429,1.15),(571,399,432,1.08)],.3)
    def plunger(profile,side,v):
        model.turned(1,[(h*height/.021,r*width) for h,r in profile],
                     (x(384),side*width,z(384,v)),2,32)
    plunger([(-.07,0),(-.07,.36),(0,.41),(.62,.41),(.66,.49),(2.95,.49),(2.95,0)],0,396)
    for side in (-1,1):
        plunger([(0,.34),(.04,.38),(.71,.38),(.74,.34)],side*.51,307)
        model.turned(1,[(-.025,0),(-.025,.112),(.025,.112),(.025,0)],
                     (x(384),side*.404*width,z(384,383)),1,20)


def front_sight(model):
    # Eleven round openings on the taller rib; leave the grip untouched.
    pitch = 27.55/11
    mid = (RIB_TOP+3.49)/2
    for k in range(11):
        def loop(side,r=None):
            result = []
            for j in range(32):
                a = math.tau*j/32
                c,s = math.cos(a),math.sin(a)
                scale = r or 1/max(abs(c),abs(s))
                result.append((10.9+pitch*(k+.5)+c*scale*(1 if r else pitch*.5),
                               side,mid+s*scale*(1 if r else RIB_TOP-mid)))
            return result
        rings = [loop(-.48),loop(-.48,.84),loop(-.41,.75),
                 loop(.41,.75),loop(.48,.84),loop(.48)]
        for j in range(32):
            for a,b in zip(rings,rings[1:]):
                model.face(1,'w_frame',a[j-1],a[j],b[j],b[j-1])
            a,b = rings[-1],rings[0]
            if abs(a[j-1][0]-a[j][0])>.001 or (k==0 and a[j][0]<11) or (k==10 and a[j][0]>38.4):
                model.face(1,'w_frame',a[j-1],a[j],b[j],b[j-1])
    for side in (-1,1):
        for i in range(6):
            model.fastener(1,1,11.13+2*pitch*i,side*.49,RIB_TOP-.38,.19)
    model.box(1,38.25,39.16,4.78,5.83,.52)
    model.turned(1,[(38.32,.81),(38.32,1.28),(38.56,1.42),(40.38,1.42),
                    (40.53,1.27),(40.53,.81)])
    model.panel(1,[(38.58,2.91),(40.22,2.91),(40.22,POST_TOP-.12),
                   (40.1,POST_TOP),(38.71,POST_TOP),(38.58,POST_TOP-.12)],.48,bevel=.07)
    for side in (-1,1):
        model.panel(1,[(39.38,3.11),(40.04,3.11),(40.76,POST_TOP-.96),
                       (40.42,POST_TOP-.76),(39.78,POST_TOP-1.37)],.11,side*.52,bevel=.04)
        model.fastener(1,1,39.56,side*1.37,BORE,.23)


def muzzle_detail(model):
    # Trace the side photo in pixel coordinates, anchoring the rim to the
    # original socket. The perforated sleeve overlaps the barrel.
    sleeve = 1.09*LENGTH*1.10
    def point(x,r,angle):
        r *= sleeve/1.38
        return (TIP+(x-106)*.092,r*math.cos(angle),BORE+r*math.sin(angle))

    def ring(profile):
        model.turned(BRAKE_SLOT,[((x-106)*.092,r) for x,r in profile],(TIP,0,BORE),steps=64)

    def quad(*vertices):
        model.face(BRAKE_SLOT,'w_frame',*vertices)

    ring([(21,.84),(21,sleeve),(22,sleeve+.026),(24,sleeve+.026),(25,sleeve),(26,sleeve),(26,.86)])
    ring([(56,.86),(56,sleeve),(59,sleeve),(63,.96),(67,.96),
          (68,1.0),(70,1.0),(71,.95),(74,.95),(75,.99),(77,.99),
          (78,.88),(78,.56),(75,.56),(75,.38)])

    # Wrap each rectangular patch onto the sleeve, beveling its opening
    # inward so the recessed edges catch light from oblique angles.
    def loop(center,angle,radius,hole=None):
        result = []
        for i in range(12):
            a = math.tau*(i/12+1/8)
            c,s = math.cos(a),math.sin(a)
            size = hole or 1/max(abs(c),abs(s))
            result.append(point(center+1.875*c*size,radius,angle+math.pi/16*s*size))
        return result

    verts,normals,_,_ = model.parts[BRAKE_SLOT,'w_frame']
    sleeve_start = len(verts)
    for row in range(16):
        for column in range(8):
            center = 27.875+3.75*column
            angle = row*math.tau/16
            outer = loop(center,angle,1.38)
            if column in (3,4):
                for i in range(12):
                    model.face(BRAKE_SLOT,'w_frame',point(center,1.38,angle),outer[i],outer[i-1])
                continue
            loops = [outer,loop(center,angle,1.38,.72),loop(center,angle,1.34,.61),
                     loop(center,angle,1.16,.61)]
            for a,b in zip(loops,loops[1:]):
                for i in range(12):
                    quad(a[i-1],b[i-1],b[i],a[i])
    # Shade the outer skin as one cylinder, retaining sharp vent bevels.
    for i in range(sleeve_start,len(verts)):
        v = verts[i]
        radial = V(v.x,0,v.z-BORE)
        if abs(radial.length()-sleeve)<.001 and normals[i].dot(radial)>sleeve*.97:
            normals[i] = radial/radial.length()
    for j in range(6):
        angle = math.tau*j/6
        sections = []
        for x,width,r in [(78,.43,1.18),(80,.27,1.1),(83,.19,1.07),
                          (98,.19,1.07),(100,.26,1.1),(101,.42,1.19)]:
            sections.append([point(x,r,angle-width),point(x,r,angle+width),
                             point(x,.68,angle+width),point(x,.68,angle-width)])
        for a,b in zip(sections,sections[1:]):
            for i in range(4):
                quad(a[i-1],a[i],b[i],b[i-1])
    ring([(101,.49),(101,.9),(102,.95),(104.8,.95),(106,.85),
          (106,.62),(105,.49),(101,.49)])


def brake_finish():
    path = ROOT+'M_ACR_Brake'
    if ASSETS.does_asset_exist(path):
        return u.load_asset(path)
    mat = u.AssetToolsHelpers.get_asset_tools().create_asset('M_ACR_Brake',ROOT[:-1],
        u.Material,u.MaterialFactoryNew())
    mat.set_editor_property('used_with_skeletal_mesh',True)
    mat.set_editor_property('used_with_morph_targets',True)
    lib = u.MaterialEditingLibrary
    prop = u.MaterialProperty
    for i,(key,value) in enumerate([(prop.MP_BASE_COLOR,u.LinearColor(.054,.059,.066,1)),
                                   (prop.MP_METALLIC,.68),(prop.MP_ROUGHNESS,.43)]):
        node = lib.create_material_expression(mat,u.MaterialExpressionConstant if i else
                                              u.MaterialExpressionConstant3Vector,-360,i*150)
        node.set_editor_property('r' if i else 'constant',value)
        assert lib.connect_material_property(node,'',key)
    assert not lib.recompile_material(mat)
    assert ASSETS.save_loaded_asset(mat,False)
    return mat


def charcoal():
    finish = runpy.run_path(str(TOOLS/'BuildAAI.py'))['textured_surface']
    mask = u.load_asset('/Game/Weapons/AAI/T_AAI_PolymerFinish')
    lib = u.MaterialEditingLibrary
    for name in ('M_ACR_Polymer','M_ACR_PickupPolymer'):
        mat = u.load_asset(ROOT+name)
        color, = [n for n in lib.get_material_expressions(mat) if isinstance(n,u.MaterialExpressionConstant3Vector)]
        rough = lib.get_material_property_input_node(mat,u.MaterialProperty.MP_ROUGHNESS)
        if isinstance(rough,u.MaterialExpressionCustom):
            rough, = [n for n in lib.get_inputs_for_material_expression(mat,rough)
                      if isinstance(n,u.MaterialExpressionConstant)]
        assert mask and isinstance(rough,u.MaterialExpressionConstant)
        mat.modify()
        color.set_editor_property('constant',u.LinearColor(.049,.049,.052,1))
        finish(mat,name,mask,color,rough,colt=True)
        assert not lib.recompile_material(mat)
        assert ASSETS.save_loaded_asset(mat,False)


def receiver_point(point):
    p = point+OFFSET
    return V(p.x*WIDTH,STEEL_CENTER+(p.y-FAB_CENTER)*LENGTH,BORE+(p.z-BORE)*LENGTH)


def fit_part(point,end):
    p = receiver_point(point)
    if point.y>42.5:
        # The barrel is a separate island. Seat its rear ring inside the
        # handguard, extending the straight span but not the crown.
        p.y = MUZZLE-(end-point.y)-6.25*min(1.,max(0.,(52.-point.y)/3.8))
    return p


def append_m16(base, donor, slot_offset, receiver_only=False):
    """Fit the Fab action and its controls to the kit skeleton in AUTO."""
    mesh = read(donor)
    slots = donor.get_editor_property('materials')
    assert str(slots[5].material_slot_name)=='M_Moe'
    assert str(slots[6].material_slot_name)=='M_m16_A2'
    source = points(mesh) if receiver_only else None
    # The A-frame shares its material with the barrel. Remove both sight
    # joints by skin weights, not the entire section.
    sights = set()
    for name in ('Sight','Sight_Adjustment'):
        _,valid,bone = mesh.get_bone_index(name)
        assert valid,name
        sights.add(bone)
    for tid in reversed(range(mesh.get_triangle_count())):
        slot = mesh.get_triangle_material_id(tid)[0]
        tri = mesh.get_triangle_indices(tid)[0]
        vertex = tri.x
        # The two grip islands end at Z=5.663; the same material also
        # covers the curved receiver tang starting at Z=5.665.
        grip = receiver_only and slot==0 and max(source[i].z for i in (tri.x,tri.y,tri.z))<5.664
        if grip or slot in (5,6) or (slot==4 and (receiver_only or mesh.get_vertex_bone_weights(vertex)[1][0].bone_index in sights)):
            mesh.delete_triangle_from_mesh(tid,True)
        else:
            mesh.set_triangle_material_id(tid,slot_offset+slot,True)
    mesh.compact_mesh()
    bones = {'Trigger':'w_trigger','Magazine':'w_magazine','charging_handle':'w_charginghandle',
             'Door':'w_bolt','Sliderelease':'w_selector','MagRelase':'w_magrelease',
             'Relase':'w_boltrelease','RelaseMag':'w_magrelease','Cover':'w_dustcover'}
    indices = {}
    for key,value in bones.items():
        _,found,index = mesh.get_bone_index(key)
        assert found and base.get_bone_index(value)[1],key
        indices[index] = base.get_bone_index(value)[2]
    verts = points(mesh)
    end = max(v.y for v in verts)
    assert (20.<end<20.1 if receiver_only else 53.<end<55.),end
    weights = [indices.get(mesh.get_vertex_bone_weights(i)[1][0].bone_index,0) for i in range(len(verts))]
    base.copy_bones_from_mesh(mesh)
    for i,v in enumerate(verts):
        mesh.set_vertex_position(i,fit_part(v,end),True)
        assert mesh.set_vertex_bone_weights(i,[u.GeometryScriptBoneWeight(bone_index=weights[i],weight=1)])[1]
    if not receiver_only:
        assert abs(max(v.y for v in points(mesh))-MUZZLE)<.001
        assert min(fit_part(v,end).y for v in verts if v.y>42.5)<38.1
        assert max(v.z for v in points(mesh) if v.y>30)<RIB_TOP
    else:
        assert max(v.y for v in points(mesh))<10.1
    first = base.get_vertex_count()
    base.append_mesh(mesh,u.Transform())
    assert base.get_vertex_count()==first+len(weights)
    selector_bone = base.get_bone_index('w_selector')[2]
    selector = [first+i for i,b in enumerate(weights) if b==selector_bone]
    assert selector and base.get_vertex_bone_weights(selector[0])[1][0].bone_index==selector_bone
    # Fab ships in SAFE. The small pointer faces aft in AUTO, up in SEMI;
    # the long paddle points the opposite way.
    pivot = receiver_point(V(0,2.89,7.24))
    selection = base.convert_index_array_to_mesh_selection(selector,u.GeometryScriptMeshSelectionType.VERTICES)[1]
    base.rotate_mesh_selection(selection,u.Rotator(180,0,0),pivot)
    auto = points(base)
    assert max(auto[i].y for i in selector)>pivot.y+2*LENGTH
    return selection,pivot,selector


def build_art():
    donor = u.load_asset(PACK+'Meshes/SK_m16A2')
    old = u.load_asset(ROOT+'SKM_ColtACR')
    assert donor and old
    base = furniture(old)
    kit_stock(base)
    charcoal()
    slots = donor.get_editor_property('materials')
    selection,pivot,selector = append_m16(base,donor,6)
    out = asset(MESH,old)
    materials = list(old.get_editor_property('materials'))+list(slots)[:5]
    assert len(materials)==BRAKE_SLOT and abs(max(v.y for v in points(base))-TIP)<.001
    assert str(materials[5].material_slot_name)=='STANAG'
    options = u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_tangents=True,replace_materials=True,use_original_vertex_order=False,
        new_materials=[m.material_interface for m in materials]+[brake_finish()],
        new_material_slot_names=[m.material_slot_name for m in materials]+['Brake'])
    lod = u.GeometryScriptMeshWriteLOD()
    assert GEO.copy_mesh_to_skeletal_mesh(base,out,options,lod)[1]==OK
    u.log('COLT FAB copied skeletal mesh')
    base.rotate_mesh_selection(selection,u.Rotator(90,0,0),pivot)
    single = points(base)
    assert min(single[i].z for i in selector)<pivot.z-2*LENGTH
    morph = u.GeometryScriptCopyMorphTargetToAssetOptions(overwrite_existing_target=True,copy_normals=True)
    assert GEO.copy_morph_target_to_skeletal_mesh(base,out,'SelectorSingle',morph,lod)[1]==OK
    socket = out.find_socket('Muzzle')
    assert socket and abs(socket.get_editor_property('relative_location').y+TIP)<.01
    assert ASSETS.save_loaded_asset(out,False)
    runpy.run_path(str(TOOLS/'BuildMagazineVisuals.py'))['spare'](ROOT,'ColtACR',out)
    u.log('COLT FAB mesh '+str((base.get_vertex_count(),MUZZLE-3.77)))
    return out


def hand_keys(base,first,pose,reload,grip=None,push=None):
    # AB3DX leaves ik_hand_gun stationary. Transfer the right hand's rigid
    # motion to the kit gun target, then solve both arms at their own lengths.
    keys = {}
    gun = base.get_bone_pose('ik_hand_gun',WORLD)
    for side in ('r','l'):
        bone = 'hand_'+side
        start = first.get_bone_pose(bone,WORLD)
        hand = pose.get_bone_pose(bone,WORLD)
        rest = base.get_bone_pose(bone,WORLD)
        turn = (hand.rotation*start.rotation.inversed()).normalized()
        shift = hand.translation-start.translation
        if side=='r' and push:
            shift += push
        if side=='r':
            gun.translation = rest.translation+shift+turn.rotate_vector(gun.translation-rest.translation)
            gun.rotation = (turn*gun.rotation).normalized()
            keys['ik_hand_gun'] = gun
        elif not reload:
            # A rigid two-hand hold during inspection and recoil.
            turn = gun.rotation*base.get_bone_pose('ik_hand_gun',WORLD).rotation.inversed()
            shift = gun.translation+turn.rotate_vector(rest.translation-
                base.get_bone_pose('ik_hand_gun',WORLD).translation)-rest.translation
        elif grip:
            local,weight = grip
            target = gun.transform_location(local.translation)
            shift += (target-rest.translation-shift)*weight
            goal = gun.rotation*local.rotation*rest.rotation.inversed()
            turn = turn.slerp_quat(goal,weight).normalized()
        keys.update(ARM_KEYS(base,side,rest.translation,shift,turn))
        if side=='l':
            rest.translation += shift
            rest.rotation = (turn*rest.rotation).normalized()
            keys['ik_hand_l'] = rest.make_relative(gun)
        if reload:
            for finger in ('thumb','index','middle','ring','pinky'):
                for joint in range(1,4):
                    name = f'{finger}_0{joint}_{side}'
                    key = base.get_bone_pose(name)
                    key.rotation = (pose.get_bone_pose(name).rotation*
                        first.get_bone_pose(name).rotation.inversed()*key.rotation).normalized()
                    keys[name] = key
    return keys


def weapon_keys(base,first,pose):
    frame = base.get_bone_pose('w_frame',WORLD)
    keys = {}
    for source,target in [('Magazine','w_magazine'),('Door','w_bolt'),('Trigger','w_trigger'),
                          ('Relase','w_boltrelease'),('MagRelase','w_magrelease'),
                          ('Cover','w_dustcover'),('charging_handle','w_charginghandle')]:
        a = first.get_bone_pose(source,WORLD)
        b = pose.get_bone_pose(source,WORLD)
        joint = base.get_ref_bone_pose(target,WORLD)
        rotation = (b.rotation*a.rotation.inversed()).normalized()
        pivot = receiver_point(a.translation)
        motion = receiver_point(b.translation)-pivot
        if source=='Magazine':
            # Do not shrink the free hand's travel to the belt.
            motion = b.translation-a.translation
        joint.translation = pivot+motion+rotation.rotate_vector(joint.translation-pivot)
        joint.rotation = (rotation*joint.rotation).normalized()
        keys[target] = joint.make_relative(frame)
    # The pack uses one magazine track, exchanging it out of view.
    keys['w_sparemag'] = base.get_bone_pose('w_sparemag')
    return keys


def magazine_grip(source,base,first,weapon):
    # Sample the Fab grasp once while seated. Express it in magazine space
    # so changing the receiver or fore-end cannot make the wrist slide.
    seated = source.get_anim_pose_at_time(1.46,RAW)
    palm = hand_keys(base,first,seated,True)['ik_hand_l']
    mag = weapon.get_anim_pose_at_frame(0,RAW).get_bone_pose('w_magazine',WORLD)
    palm.translation = mag.translation+V(6.,-3.4,-10.4)
    return palm.make_relative(mag)


def grip_at(weapon,relative,elapsed,t):
    def ease(a,b):
        f = min(1.,max(0.,(t-a)/(b-a)))
        return f*f*(3.-2.*f)
    # The old and replacement magazines exchange off camera. Let the
    # original hand take play freely there and during the bolt release.
    weight = ease(.06,.21)*(1-ease(.46,.59))+ease(.71,.88)*(1-ease(1.53,1.68))
    if not weight:
        return None
    mag = weapon.get_anim_pose_at_time(elapsed,RAW).get_bone_pose('w_magazine',WORLD)
    return relative*mag,weight


def inspect_clearance(elapsed,duration):
    # The Fab inspect swings the long C79 eyecup through the camera. Carry the
    # whole rigid hold forward (+Y), easing from and back to the ready pose.
    t = min(1.,max(0.,min(elapsed,duration-elapsed)/.5))
    return V(0,INSPECT_PUSH*t*t*(3-2*t),0)


def bake(template,source,action,arms,clock=None,weapon=None):
    # AN_WeaponAnim starts both tracks at t=0. The kit gun templates end
    # early. UE requires integer multiples of their native frame rate, so
    # sample by elapsed seconds and pad only the final fractional gun frame.
    clip = asset(ROOT+'Anim_ACR_'+('Arms_' if arms else 'Weapon_')+action,template)
    duration = (clock or template).get_play_length()
    rate = (template.data_model_interface.get_number_of_keys()-1)/template.get_play_length()
    count = math.ceil(duration*rate)+1 if clock else template.data_model_interface.get_number_of_keys()
    base = template.get_anim_pose_at_frame(0,RAW)
    first = source.get_anim_pose_at_frame(0,RAW) if arms else u.load_asset(
        PACK+'Animations/Gun/A_Reload_weapon').get_anim_pose_at_frame(0,RAW)
    relative = magazine_grip(source,base,first,weapon) if weapon else None
    tracks = {}
    for i in range(count):
        elapsed = min(i/rate,duration)
        t = source.get_play_length()*elapsed/duration
        pose = source.get_anim_pose_at_time(t,RAW)
        grip = grip_at(weapon,relative,elapsed,t) if weapon else None
        push = inspect_clearance(elapsed,duration) if action=='Inspect' else None
        keys = hand_keys(base,first,pose,action.startswith('Reload'),grip,push) if arms else weapon_keys(base,first,pose)
        for name,key in keys.items():
            tracks.setdefault(name,[]).append(key)
    ctrl = clip.controller
    ctrl.open_bracket('Transfer M16A2 '+action,False)
    try:
        if clock:
            ctrl.set_number_of_frames(u.FrameNumber(value=count-1),False)
        for name,track in tracks.items():
            assert ctrl.set_bone_track_keys(name,[t.translation for t in track],
                [t.rotation for t in track],[t.scale3d for t in track],False),name
    finally:
        ctrl.close_bracket(False)
    assert clip.get_editor_property('skeleton')==template.get_editor_property('skeleton')
    if clock:
        assert 0<=clip.get_play_length()-duration<1/rate
    assert len(u.AnimationLibrary.get_animation_notify_events(clip))==len(u.AnimationLibrary.get_animation_notify_events(template))
    assert ASSETS.save_loaded_asset(clip,False)
    u.log('COLT FAB animation '+clip.get_name())
    return clip


def install(sk):
    profile = u.load_asset(ROOT+'DA_ColtACR')
    layer = profile.defaults
    family = profile.parent.resolve([])
    for action,attr,arm,gun in [
            ('Fire','Fire','Fire_Hip','Fire_Hip_Weapon'),
            ('Reload','Reload','Reload','Reload_weapon'),
            ('ReloadEmpty','ReloadEmpty','Reload_From_dry','Reload_from_dry_weapon'),
            ('Inspect','Inspect','inspect',None)]:
        arm_source = u.load_asset(PACK+'Animations/Arms/A_'+arm+'_m16A2')
        clock = family.get_editor_property(attr)
        weapon = None
        if gun:
            source = u.load_asset(PACK+'Animations/Gun/A_'+gun)
            template = u.load_asset(KIT+'Weapon/Anim_Weapon_AmericanRifle_'+action)
            if action.startswith('Reload'):
                assert abs(source.get_play_length()-arm_source.get_play_length())<.001
                weapon = bake(template,source,action,False,clock=clock)
            layer.set_editor_property('Weapon'+attr,weapon or bake(template,source,action,False))
        layer.set_editor_property(attr,bake(clock,arm_source,action,True,weapon=weapon))
    profile.set_editor_property('defaults',layer)
    profile.set_editor_property('magazine_exchange_time',layer.reload.get_play_length()*.32)
    profile.set_editor_property('empty_magazine_exchange_time',layer.reload_empty.get_play_length()*.24)
    assert ASSETS.save_loaded_asset(profile,False)
    scope = runpy.run_path(str(TOOLS/'BuildColtScope026.py'))
    for name,field in [('BP_Weapon_ColtACR','Mesh'),('BP_Weapon_Pickup_ColtACR','WeaponMesh')]:
        bp = u.load_asset(ROOT+name)
        bp.modify()
        scope['set_mount'](bp,'OpticSight' if field=='Mesh' else 'PickupOptic')
        u.get_default_object(bp.generated_class()).set_editor_property(field,sk)
        assert u.BlueprintEditorLibrary.compile_blueprint(bp)
        assert u.get_default_object(bp.generated_class()).get_editor_property(field)==sk
        assert ASSETS.save_loaded_asset(bp,False)
    u.log('COLT FAB installed')


if __name__=='__main__':
    install(build_art())
