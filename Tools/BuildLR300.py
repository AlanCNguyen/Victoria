"""Rebuild the extended-stock LR-300 in Unreal Editor with PIE stopped."""
import math
import runpy
from pathlib import Path

import unreal as u


Model = runpy.run_path(str(Path(u.Paths.project_dir()) / 'Tools/RifleGeometry.py'))['Model']
fab = runpy.run_path(str(Path(u.Paths.project_dir())/'Tools/FabMagazine.py'))
m16 = runpy.run_path(str(Path(u.Paths.project_dir())/'Tools/BuildM16Colt.py'))
ROOT = '/Game/Weapons/LR300/'
COLT = '/Game/Weapons/ColtACR/'
AAI = '/Game/Weapons/AAI/'
RPM = 950
assets = u.EditorAssetLibrary


def asset(name, source):
    path = ROOT + name
    obj = u.load_asset(path) if assets.does_asset_exist(path) else assets.duplicate_asset(source, path)
    assert obj, path
    obj.modify()
    return obj


def finish(name, color, texture, surface=None):
    # Keep the kit's first-person masking and its unmasked pickup counterpart.
    mat = asset('M_LR300_'+name, AAI+'M_AAI_'+('WorldPolymer' if surface else name))
    lib = u.MaterialEditingLibrary
    nodes = lib.get_material_expressions(mat)
    for node in nodes:
        if isinstance(node, u.MaterialExpressionConstant3Vector):
            node.set_editor_property('constant', u.LinearColor(*color, 1))
    grain = next(n for n in nodes if n.get_editor_property('desc') == 'AAI finish')
    if surface:
        for prop,value in zip((u.MaterialProperty.MP_METALLIC,u.MaterialProperty.MP_ROUGHNESS),surface):
            scalar = lib.get_material_property_input_node(mat,prop)
            if isinstance(scalar,u.MaterialExpressionMultiply):
                scalar = next(n for n in lib.get_inputs_for_material_expression(mat,scalar)
                              if isinstance(n,u.MaterialExpressionConstant))
            scalar.set_editor_property('r',value)
    grain.set_editor_property('code', '''
float3 cell = frac(floor(P.xyz*16.) * float3(.1031,.1030,.0973));
cell += dot(cell,cell.yzx+33.33);
float grit = (frac((cell.x+cell.y)*cell.z)-.5) *
    (1.-smoothstep(.35,1.5,length(fwidth(P.xyz*16.))));
''' + texture)
    if name in ('Black','WorldBlack','Steel'):
        mat.set_editor_property('used_with_morph_targets',True)
    assert not lib.recompile_material(mat)
    assert assets.save_loaded_asset(mat,False)
    return mat


def polymer_finish():
    # Fade the moulded diamonds before they alias in the low-resolution feed.
    polymer = '''
float2 uv = float2(P.y,2.23*atan2(P.z-1.32,abs(P.x)+.001)) * float2(5.8,6.4);
if (P.y < 0.) uv = float2(P.y-.44*P.z,P.z)*4.4;
float2 q = float2(uv.x+uv.y,uv.x-uv.y);
float2 slope = frac(q)-.5;
float relief = max(abs(slope.x),abs(slope.y));
float light = (abs(slope.x)>abs(slope.y) ? -sign(slope.x) : sign(slope.y));
float2 panel = abs(float2(P.y-20.03,P.z-.96))-float2(6.78,1.46);
float inset = (1.-smoothstep(.24,.33,length(max(panel,0.))))*smoothstep(1.1,1.42,abs(P.x));
float2 grip = abs(float2(P.y-.51*P.z+2.86,P.z+10.13))-float2(1.42,2.58);
inset += (1.-smoothstep(.15,.25,length(max(grip,0.))))*smoothstep(.97,1.31,abs(P.x));
float fade = 1.-smoothstep(.32,1.05,max(fwidth(q.x),fwidth(q.y)));
return 1.+grit*.16+inset*(-.17+fade*(.21*light+.35*(.33-relief)));
'''
    return {name:finish(name,(.032,.034,.036),polymer) for name in ('Polymer','WorldPolymer')}


def finishes():
    metal = '''
float satin = sin(P.z*41.+P.y*.16)*.028*(1.-smoothstep(.4,2.,fwidth(P.z)*41.));
return 1.+grit*.12+satin;
'''
    mats = polymer_finish()
    for prefix in ['', 'World']:
        mats[prefix+'Black'] = finish(prefix+'Black',(.022,.025,.029),metal)
    mats['Steel'] = finish('Steel',(.185,.193,.184),'return 1.+grit*.1;')
    return mats


STOCK, PAD, JOINT = 4,5,6


def cutout(m, x, z, width, height, depth, radius, length=0, vertical=False, ends=(True,True), mat=STOCK):
    """A through bore or round-ended slot with a rolled lip on each side."""
    steps = 64
    def ring(y,r):
        pts = []
        for i in range(steps):
            a = math.tau*i/steps
            c,s = math.cos(a),math.sin(a)
            if r:
                u,v = c*r,s*r
                if vertical:
                    v += math.copysign(length,s)
                else:
                    u += math.copysign(length,c)
            else:
                edge = max(abs(c),abs(s))
                u,v = width*c/edge,height*s/edge
            pts.append((x+u,y,z+v))
        return pts
    bevel = min(.065,radius*.2)
    loops = [ring(-depth,0),ring(-depth,radius+bevel),ring(-depth+bevel*.3,radius+bevel*.3),
             ring(-depth+bevel,radius),ring(depth-bevel,radius),
             ring(depth-bevel*.3,radius+bevel*.3),ring(depth,radius+bevel),ring(depth,0)]
    for i in range(steps):
        for j,(a,b) in enumerate(zip(loops,loops[1:])):
            m.face(JOINT if j==3 else mat,'w_frame',a[i-1],a[i],b[i],b[i-1])
        a,b = loops[-1],loops[0]
        if abs(a[i][0]-a[i-1][0])>.001 or ends[int(a[i][0]>x)]:
            m.face(mat,'w_frame',a[i-1],a[i],b[i],b[i-1])


def stock(m):
    # Retain the LR folding beam, not the Fab buttstock. The hinge is extended.
    rear,front = -31.1,-16.75
    pitch = (front-rear)/5
    for j in range(5):
        cutout(m,rear+(j+.5)*pitch,.58,pitch/2,1.11,1.035,.94,ends=(j==0,j==4))
    m.molded(STOCK,[(rear,2.18,.54,1.18),(front,2.18,.54,1.18)],power=.43)
    m.box(STOCK,rear,front,-1.69,-.51,1.17,bevel=.095)
    for side in (-1,1):
        m.box(JOINT,rear,front,1.65,1.72,.035,side*1.046,bevel=.015)
        m.box(JOINT,rear,front,-.56,-.49,.035,side*1.046,bevel=.015)
    # The heel has two open sling slots, not dark decals.
    cutout(m,-27.65,-2.18,3.4,.55,.84,.265,2.04)
    cutout(m,-30.08,-4.99,.96,2.26,.84,.24,1.57,True)
    m.panel(STOCK,[(-29.12,-7.25),(-24.1,-3.4),(-23.84,-2.73),(-29.12,-2.73)],.84,bevel=.035)
    m.panel(STOCK,[(-31.07,-8.6),(-29.12,-7.25),(-31.07,-7.25)],.84)
    m.panel(STOCK,[(-27.97,-6.32),(-27.54,-6.96),(-24.17,-3.66),(-24.14,-3.25)],.6)
    m.molded(STOCK,[(-3.43,-24.23,.22,.81),(-2.79,-24.21,.38,.85),
                    (-2.12,-23.95,.49,.88),(-1.64,-23.62,.97,.92)],True)
    for side in (-1,1):
        for x,z in [(-28.69,-3.02),(-28.69,-6.46),(-24.95,-3.09)]:
            m.turned(JOINT,[(-.02,0),(-.02,.17),(.02,.17),(.02,0)],(x,side*.846,z),1,24)
    m.molded(PAD,[(-32,-2.83,5.71,1.28),(-31.91,-2.83,5.94,1.46),
                  (-31.73,-2.83,6.04,1.54),(-31.08,-2.83,6.05,1.54),
                  (-30.89,-2.83,5.91,1.43),(-30.84,-2.83,5.78,1.29)],power=.32)
    for i in range(18):
        z = -8.28+i*.64
        m.box(PAD,-32.16,-31.93,z,z+.21,1.18,bevel=.065)

    # Overlapping knuckles, pin and recessed locking paddle.
    m.turned(JOINT,[(-13.13,0),(-13.13,1.37),(-12.93,1.49),(-12.48,1.49),
                    (-12.38,1.4),(-12.38,0)],axis=0,steps=48)
    m.box(JOINT,-14.91,-12.93,-1.29,2.59,1.22,bevel=.16)
    m.box(STOCK,-17.25,-15.12,-1.66,2.72,1.24,bevel=.13)
    m.box(JOINT,-15.28,-14.62,-.72,1.52,1.08)
    m.box(JOINT,-15.06,-13.08,2.43,3.43,.79,bevel=.15)
    for side in (-1,1):
        for z in (-1.24,1.52):
            m.box(JOINT,-15.86,-14.27,z,z+.89,.31,side*1.025,bevel=.095)
        m.turned(JOINT,[(-1.37,0),(-1.37,.35),(-1.27,.41),(2.44,.41),(2.55,.33),(2.55,0)],
                 (-15.08,side*1.05,0),2,32)
        m.fastener(2,PAD,-13.86,side*1.21,.28,.23)
        m.box(PAD,-17.18,-15.99,-.39,1.39,.04,side*1.23)
        m.box(JOINT,-16.73,-15.92,-.31,1.28,.08,side*1.24)


def curved_skin(m,mat,center,r,coords,inward=False):
    # Radial normals keep the highlights continuous around cutouts.
    if inward:
        coords = coords[::-1]
    m.face(mat,'w_frame',*((x,r*math.cos(a),center+r*math.sin(a)) for x,a in coords))
    sign = -1 if inward else 1
    m.parts[mat,'w_frame'][1][-4:] = [
        u.Vector(-sign*math.cos(a),0,sign*math.sin(a)) for x,a in coords]


def heat_shroud(m,rear,front):
    # A thin half cylinder bridges the split in the polymer. Each slot is
    # cut through both walls, leaving the crown uninterrupted along its length.
    center,outer,inner = 3.72,1.055,.959
    pitch = (front-rear)/7
    def edge(p,q):
        def pt(pos,r):
            x,a = pos
            return (x,r*math.cos(a),center+r*math.sin(a))
        m.face(1,'w_frame',pt(q,outer),pt(p,outer),pt(p,inner),pt(q,inner))

    def strip(left,right):
        for i in range(1,len(left)):
            quad = [left[i-1],left[i],right[i],right[i-1]]
            curved_skin(m,1,center,outer,quad)
            curved_skin(m,1,center,inner,quad,True)
            if left[i][0]==rear:
                edge(left[i-1],left[i])
            if right[i][0]==front:
                edge(right[i],right[i-1])

    half = .21
    for j in range(7):
        lo = rear+j*pitch
        hi = rear+(j+1)*pitch if j<6 else front
        x = (lo+hi)/2
        last = 0.
        for mid in (.56,math.pi-.56):
            angles = [last+(mid-half-last)*i/16 for i in range(17)]
            left = [(x-.68-half*math.cos(t),mid+half*math.sin(t))
                    for t in [math.pi*(i/12-.5) for i in range(13)]]
            right = [(2*x-u,a) for u,a in left]
            strip([(lo,a) for a in angles],[(hi,a) for a in angles])
            strip([(lo,a) for _,a in left],left)
            strip(right,[(hi,a) for _,a in right])
            loop = left+right[::-1]
            for i,p in enumerate(loop):
                edge(p,loop[i-1])
            last = mid+half
        angles = [last+(math.pi-last)*i/8 for i in range(9)]
        strip([(lo,a) for a in angles],[(hi,a) for a in angles])
        edge((hi,0),(lo,0))
        edge((lo,math.pi),(hi,math.pi))


def handguard(m):
    # Lay out openings in axial distance and angle on a split circular tube.
    rear,front = 10.025,29.83
    radius,inside,center = 2.59,2.41,1.32
    start,end = math.radians(110),math.radians(430)
    band = math.radians(48)
    pitch = (front-rear)/5
    steps = 16

    def point(x,a,r):
        return (x,r*math.cos(a),center+r*math.sin(a))

    line = [2*i/steps-1 for i in range(steps)]
    border = ([(t,-1) for t in line]+[(1,t) for t in line]+
              [(-t,1) for t in line]+[(-1,-t) for t in line])
    for j in range(5):
        x = rear+(j+.5)*pitch
        for a in (start+band/2,end-band/2):
            outer = [(x+s*pitch/2,a+t*band/2) for s,t in border]
            def circle(size):
                return [(x+size*s/math.hypot(s,t),a+size*t/(radius*math.hypot(s,t))) for s,t in border]
            rim,hole = circle(.415),circle(.36)
            for i in range(len(border)):
                curved_skin(m,0,center,radius,[outer[i],outer[i-1],rim[i-1],rim[i]])
                curved_skin(m,0,center,inside,[outer[i],outer[i-1],hole[i-1],hole[i]],True)
                for p,q,r,s in [(rim,hole,radius,radius-.05),(hole,hole,radius-.05,inside)]:
                    m.face(0,'w_frame',point(*p[i],r),point(*p[i-1],r),
                           point(*q[i-1],s),point(*q[i],s))

    # Close the annular ends and the two edges of the open longitudinal seam.
    for offset,span,n in [(start,band,steps),(start+band,end-start-2*band,80),(end-band,band,steps)]:
        for i in range(n):
            a,b = offset+span*i/n,offset+span*(i+1)/n
            if offset==start+band:
                for r in (radius,inside):
                    curved_skin(m,0,center,r,[(rear,a),(rear,b),(front,b),(front,a)],r==inside)
            for x in (rear,front):
                face = [point(x,a,inside),point(x,b,inside),point(x,b,radius),point(x,a,radius)]
                m.face(0,'w_frame',*(face if x==rear else face[::-1]))
    for a in (start,end):
        face = [point(rear,a,inside),point(front,a,inside),point(front,a,radius),point(rear,a,radius)]
        m.face(0,'w_frame',*(face if a==end else face[::-1]))
    m.turned(1,[(9.99,0),(9.99,2.16),(29.81,2.16),(29.81,0)],(0,0,center),steps=80)
    heat_shroud(m,rear,front)
    for side in (-1,1):
        for x in (11.58,28.46):
            m.fastener(1,PAD,x,side*(radius-.079),center,.218)


def front_sight(m):
    # Fixed LR tower: a narrow clamped foot, paired rounded wings and an
    # open centre. Keep the post on the kit's iron-sight centreline.
    m.box(1,29.76,31.21,.88,4.73,.93,bevel=.09)
    m.box(1,29.61,31.33,4.66,5.64,1.03,bevel=.065)
    m.box(JOINT,29.68,31.25,5.59,5.72,.98,bevel=.04)
    for side in (-1,1):
        outline = [(29.71,5.69),(31.23,5.69),(31.23,7.59)]
        for i in range(1,17):
            a = math.pi*i/16
            outline.append((30.47+.76*math.cos(a),7.59+.76*math.sin(a)))
        m.panel(1,outline,.105,side*.865,bevel=.04)
        for x in (30.08,30.86):
            m.fastener(JOINT,PAD,x,side*.992,5.16,.182)
        m.fastener(1,PAD,30.47,side*.886,3.85,.135)
    m.turned(1,[(5.7,.42),(5.95,.42),(6.13,.31),(6.18,.31),
                (6.18,.115),(7.70,.115),(7.70,0)],(30.47,0,0),2,32)
    cutout(m,31.83,3.42,.64,.59,.33,.28,mat=1)


def fore_end(m):
    t = m.turned
    handguard(m)
    front_sight(m)
    t(1,[(29.78,1.14),(31.04,1.14),(31.18,1.04),(31.26,.83),(36.4,.83),(36.7,1.13),
         (37.4,1.13),(37.6,.84),(38.1,.84),(38.38,1.03),(42,1.03),
         (42,.55),(39,.55),(39,0)])
    for j in range(5):
        x = 36.85+j*.29
        t(2,[(x,.86),(x,.98),(x+.11,.98),(x+.11,.86)])
    for i in range(8):
        angle = math.tau*i/8
        t(0,[(39.45,0),(39.45,.18),(41.79,.18),(41.79,0)],
          (0,.93*math.cos(angle),2.05+.93*math.sin(angle)),steps=10)


def grip(m):
    # The Fab tang ends at -4.02. Seat a square neck against it, then
    # rake the straps below the guard. Keep the bottom plane horizontal.
    sections = [(-13.18,-11.6,-6.6,1.39),(-13.14,-11.64,-6.58,1.44),
                (-13.04,-11.59,-6.78,1.49),(-12.83,-11.48,-6.99,1.5),
                (-12.59,-11.37,-7.06,1.5),(-12.38,-11.28,-7.02,1.49),
                (-9.25,-9.77,-5.39,1.48),(-7.97,-9.15,-4.72,1.46),
                (-7.77,-9.02,-4.53,1.45),(-7.56,-8.88,-4.14,1.44),
                (-7.38,-8.75,-3.69,1.41),(-7.24,-8.65,-3.46,1.36),
                (-7.13,-8.57,-3.41,1.31),(-5.48,-7.57,-3.41,1.25),
                (-4.18,-6.77,-3.41,1.19),(-4.09,-6.73,-3.41,1.18),
                (-3.99,-6.71,-3.41,1.17)]
    rings = []
    for z,rear,front,w in sections:
        ring = []
        for i in range(48):
            a = math.tau*i/48
            c,s = math.cos(a),math.sin(a)
            power = .31+.20*max(0.,min(1.,(-z-7.13)/.84))
            ring.append(((rear+front)/2+(front-rear)/2*math.copysign(abs(c)**power,c),
                         w*math.copysign(abs(s)**power,s),z))
        rings.append(ring)
    m.sweep(0,rings)
    m.panel(0,[(-5.52,-9.25),(-4.75,-9.24),(-4.88,-8.54),(-5.14,-8.41)],.94,bevel=.09)
    m.panel(0,[(-10.71,-11.72),(-10.43,-10),(-9.79,-9.61),(-9.63,-10.06)],1.02,bevel=.08)
    for side in (-1,1):
        for x,z,depth in [(-7.2,-8.58,1.47),(-8.77,-11.58,1.485)]:
            m.fastener(JOINT,PAD,x,side*depth,z,.21)


def rifle_pose(sk):
    model = Model(True)
    stock(model)
    grip(model)
    fab['append'](model,8,7,5.71,1.12)
    fore_end(model)
    return model.build(sk,magazine_forward=.23)


def write_rifle(mats):
    sk = asset('SKM_LR300',COLT+'SKM_ColtACR')
    slots = ['Polymer','Black','Steel','Markings','Stock','Buttpad','Hinge','Fab556','STANAG']
    mats['STANAG'] = fab['steel']()
    mats['Fab556'] = fab['standard']()
    for name,rgb,surface in [('Stock',(.023,.022,.025),(.09,.62)),
                             ('Buttpad',(.009,.009,.011),(0,.83)),
                             ('Hinge',(.048,.046,.047),(.58,.51))]:
        path = ROOT+'M_LR300_'+name
        mats[name] = u.load_asset(path) if assets.does_asset_exist(path) else finish(name,rgb,'return 1.+grit*.27;',surface)
    mats['Markings'] = u.load_asset(AAI+'M_AAI_Paint')
    donor = u.load_asset(m16['PACK']+'Meshes/SK_m16A2')
    receiver = list(donor.get_editor_property('materials'))[:4]
    base = rifle_pose(sk)
    selection,pivot,selector = m16['append_m16'](base,donor,len(slots),receiver_only=True)
    options = u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,use_original_vertex_order=False,
        new_materials=[mats[s] for s in slots]+[s.material_interface for s in receiver],
        new_material_slot_names=slots+[str(s.material_slot_name) for s in receiver],enable_recompute_tangents=True)
    geo = u.GeometryScript_AssetUtils
    lod = u.GeometryScriptMeshWriteLOD()
    success = u.GeometryScriptOutcomePins.SUCCESS
    assert geo.copy_mesh_to_skeletal_mesh(base,sk,options,lod)[1] == success
    base.rotate_mesh_selection(selection,u.Rotator(90,0,0),pivot)
    single = m16['points'](base)
    assert min(single[i].z for i in selector)<pivot.z-2*m16['LENGTH']
    morph = u.GeometryScriptCopyMorphTargetToAssetOptions(overwrite_existing_target=True,copy_normals=True)
    assert geo.copy_morph_target_to_skeletal_mesh(base,sk,'SelectorSingle',morph,lod)[1] == success
    socket = sk.find_socket('Muzzle')
    assert socket.get_outer() == sk
    socket.set_editor_property('relative_location',u.Vector(0,-42,2.05))
    assert assets.save_loaded_asset(sk,False)
    return sk


def configure_fire(gun):
    live = u.get_default_object(gun.generated_class())
    auto = type(live.fire_mode).AUTO
    for key,value in [('WeaponFireRate',60./RPM),('FireMode',auto),
                      ('SelectedFireMode',auto.value),('FireModNotChangable',False)]:
        live.set_editor_property(key,value)
    # Kit enum values 0 and 2 serialize as NewEnumerator0 and NewEnumerator4.
    # Changing mode mid-trigger would leave the auto timer running.
    selector = '''(event `self.ChangeFireMode`
  (if (not (`self.IsFire`))
    (if (`|EnumEquality` (`self.FireMode`) "NewEnumerator0")
      (set `self.SelectedFireMode` 2)
      (set `self.FireMode` "NewEnumerator4")
      (`SkeletalMeshComponent.SetMorphTarget` (`self.Item_Mesh`) "SelectorSingle" 0.0 true)
      (else
        (set `self.SelectedFireMode` 0)
        (set `self.FireMode` "NewEnumerator0")
        (`SkeletalMeshComponent.SetMorphTarget` (`self.Item_Mesh`) "SelectorSingle" 1.0 true)))))'''
    tool = u.get_default_object(u.BlueprintDslToolset)
    scope = 'EventGraph/self.ChangeFireMode'
    tool.call_method('Write',(ROOT+'BP_Weapon_LR300',selector,scope))
    graph = tool.call_method('Read',(ROOT+'BP_Weapon_LR300',scope,False)).get_editor_property('Dsl')
    assert graph.count('SelectorSingle') == 2 and 'NewEnumerator4' in graph, graph
    assert u.BlueprintEditorLibrary.compile_blueprint(gun)


def sight_collar():
    # The kit searches the tagged FrontSight component for FrontAimpoint.
    # Keep its socket and local axes on a small adjustment collar, not a
    # second set of wings. The tower and post remain visible in inventory.
    template = '/Game/BodycamFPSKIT/Character/Animations/WeaponAnims/Rifle/Weapon/SM_Rifle_Sight_1'
    collar = asset('SM_LR300_SightCollar',template)
    model = Model(False)
    model.turned(0,[(1.11,.13),(1.11,.33),(1.15,.37),(1.29,.37),
                    (1.33,.33),(1.33,.13),(1.11,.13)],(.47,0,0),2,32)
    opts = u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,
        new_materials=[u.load_asset(ROOT+'M_LR300_Black')],new_material_slot_names=['Black'],
        enable_recompute_tangents=True)
    result = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(model.build(),collar,opts,
        u.GeometryScriptMeshWriteLOD(),False)
    assert result[1]==u.GeometryScriptOutcomePins.SUCCESS
    assert abs(collar.find_socket('FrontAimpoint').get_editor_property('relative_location').z-2.7)<.01
    assert assets.save_loaded_asset(collar,False)
    return collar


def fixed_front_sight(gun,pickup):
    # Keep the kit's rear aperture and transforms; suppress only the duplicate
    # front mesh. The fixed tower is also visible in the bare inventory mesh.
    tool = u.get_default_object(u.BlueprintDslToolset)
    scope = 'UserConstructionScript'
    path = ROOT+'BP_Weapon_Pickup_LR300'
    source = tool.call_method('Read',(path,scope,False)).get_editor_property('Dsl')
    assert 'self.PickupRearSight' in source
    kit = '/Game/BodycamFPSKIT/Character/Animations/WeaponAnims/Rifle/Weapon/SM_Rifle_Sight_1.SM_Rifle_Sight_1'
    if kit in source:
        # Preserve the resolved Select nodes; only clear the iron option.
        assert source.count(kit)==1 and 'self.PickupFrontSight' in source
        text = source.replace(' :!type "StaticMesh Object Reference"','')
        tool.call_method('Write',(path,text.replace(kit,'None'),scope))
        assert kit not in tool.call_method('Read',(path,scope,False)).get_editor_property('Dsl')
        assert u.BlueprintEditorLibrary.compile_blueprint(pickup)
        assert assets.save_loaded_asset(pickup,False)
    live = u.get_default_object(gun.generated_class())
    collar = sight_collar()
    if live.get_editor_property('FrontSightMesh')!=collar:
        gun.modify()
        live.set_editor_property('FrontSightMesh',collar)
        assert u.BlueprintEditorLibrary.compile_blueprint(gun)
        assert assets.save_loaded_asset(gun,False)


def build_art():
    return write_rifle({name:u.load_asset(ROOT+'M_LR300_'+name) for name in ['Polymer','Black','Steel']})


def build():
    mats = finishes()
    sk = write_rifle(mats)

    profile = asset('DA_LR300',COLT+'DA_ColtACR')
    profile.set_editor_property('parent',u.load_asset('/Game/Weapons/Profiles/DA_AR15'))
    profile.set_editor_property('defaults',u.VictoriaWeaponLayer(handling=u.load_asset(COLT+'DA_ACR_Handling')))
    assert assets.save_loaded_asset(profile,False)
    gun = asset('BP_Weapon_LR300',COLT+'BP_Weapon_ColtACR')
    pickup = asset('BP_Weapon_Pickup_LR300',COLT+'BP_Weapon_Pickup_ColtACR')
    for bp in [gun,pickup]:
        lib = u.SubobjectDataBlueprintFunctionLibrary
        handles = u.get_engine_subsystem(u.SubobjectDataSubsystem).k2_gather_subobject_data_for_blueprint(bp)
        for handle in handles:
            data = lib.get_data(handle)
            name = str(lib.get_variable_name(data))
            obj = lib.get_object_for_blueprint(data,bp)
            if name == 'WeaponProfile':
                obj.modify()
                obj.set_editor_property('profile',profile)
            if name in ('Muzzle','PickupMuzzle'):
                obj.modify()
                obj.set_editor_property('relative_location',u.Vector(0,42,2.05))
    live = u.get_default_object(gun.generated_class())
    for key,value in [('Name','LR-300'),('Mesh',sk),('WeaponPickupRef',pickup.generated_class()),
                      ('WeaponCapacity',30),('AmmoCount',30),('CanAkimbo',False)]:
        live.set_editor_property(key,value)
    configure_fire(gun)
    world = u.get_default_object(pickup.generated_class())
    sight = type(world.get_editor_property('Item Data AttachmentsSight'))
    iron = sight.EMPTY  # No optic: the kit installs both iron sights.
    for key,value in [('Item Data Weapon Data',gun.generated_class()),('WeaponMesh',sk),
                      ('Item Data AttachmentsSight',iron),('Item Data Ammo Count',30),
                      ('Item Data Max Ammo',90),('Material_0',mats['WorldPolymer']),
                      ('Material_1',mats['WorldBlack'])]:
        world.set_editor_property(key,value)
    assert u.BlueprintEditorLibrary.compile_blueprint(pickup)
    assert assets.save_loaded_asset(gun,False) and assets.save_loaded_asset(pickup,False)
    fixed_front_sight(gun,pickup)
    u.log('LR300 built: '+str(iron))


if __name__ == '__main__':
    assert not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world(), 'Stop PIE before rebuilding'
    build()
