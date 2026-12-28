"""UE 5.9 editor source for Victoria's AAI ACR. Run outside PIE."""
import gzip
import json
import math
import runpy
from pathlib import Path

import unreal as u


Model = runpy.run_path(str(Path(u.Paths.project_dir()) / 'Tools/RifleGeometry.py'))['Model']
fab = runpy.run_path(str(Path(u.Paths.project_dir())/'Tools/FabMagazine.py'))
ROOT = '/Game/Weapons/AAI/'
# The ACOG projects behind the rear iron. Keep the live lens beyond the
# camera near plane during ADS without changing the game's camera settings.
OPTIC_MOUNT = (0,1.240806-3.95,4.769827)
REAR_Y = -8.4
# The exposed stock spans roughly 156/647 of the full side reference.
STOCK_GAIN = 6.5
MUZZLE_Y = 70-STOCK_GAIN
COLT = '/Game/Weapons/ColtACR/'
KIT = '/Game/BodycamFPSKIT/'
assets = u.EditorAssetLibrary
geo = u.GeometryScript_AssetUtils
lib = u.MaterialEditingLibrary
success = u.GeometryScriptOutcomePins.SUCCESS


def asset(name, source):
    path = ROOT + name
    if assets.does_asset_exist(path):
        return u.load_asset(path)
    result = assets.duplicate_asset(source, path)
    assert result, path
    return result


def finish(obj):
    if isinstance(obj, u.Blueprint):
        assert u.BlueprintEditorLibrary.compile_blueprint(obj)
    assert assets.save_loaded_asset(obj, False), obj


def finish_texture(polymer, refresh):
    stem = 'T_AAI_' + ('Polymer' if polymer else 'Metal') + 'Finish'
    if refresh or not assets.does_asset_exist(ROOT+stem):
        file = Path(u.Paths.project_saved_dir()).resolve()/(stem+'.png')
        if not file.exists():
            raise FileNotFoundError('Run Tools/BakeAAIFinishes.py outside Unreal first')
        task = u.AssetImportTask()
        task.set_editor_property('filename',str(file))
        task.set_editor_property('destination_path',ROOT[:-1])
        task.set_editor_property('automated',True)
        task.set_editor_property('replace_existing',True)
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        tex = u.load_asset(ROOT+stem)
        tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property('srgb',False)
        finish(tex)
    return u.load_asset(ROOT+stem)


def textured_surface(mat, name, tex, color, rough, colt=False):
    nodes = lib.get_material_expressions(mat)
    def tagged(cls, label, x, y):
        node = next((n for n in nodes if n.get_editor_property('desc') == label),None)
        if not node:
            node = lib.create_material_expression(mat,cls,x,y)
            node.set_editor_property('desc',label)
        return node

    def interpolate(cls, label, y):
        src = tagged(cls,label,-1440,y)
        interp = tagged(u.MaterialExpressionVertexInterpolator,label+' interpolator',-1090,y)
        assert lib.connect_material_expressions(src,'',interp,'')
        return interp

    sample = tagged(u.MaterialExpressionTextureObject,'AAI masks',-1090,-780)
    sample.set_editor_property('texture',tex)
    sample.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    shader = tagged(u.MaterialExpressionCustom,'AAI PBR',-410,-530)
    inputs = [('FinishTex',sample),('P',interpolate(u.MaterialExpressionPreSkinnedPosition,'AAI rest position',-500)),
              ('RestN',interpolate(u.MaterialExpressionPreSkinnedNormal,'AAI rest normal',-280)),
              ('BaseTint',color),('BaseRough',rough)]
    pins = []
    for label,_ in inputs:
        pin = u.CustomInput()
        pin.import_text(f'(InputName="{label}")')
        pins.append(pin)
    outputs = []
    for label,size in [('FinishRough',1),('FinishNormal',3)]:
        pin = u.CustomOutput()
        pin.import_text(f'(OutputName="{label}",OutputType=CMOT_Float{size})')
        outputs.append(pin)
    # Replacing a connected pin array triggers a compile with empty inputs.
    if shader not in nodes:
        shader.set_editor_property('inputs',pins)
        shader.set_editor_property('additional_outputs',outputs)
    shader.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
    flags = (f"const bool IsColt = {int(colt)};\n"
             f"const bool IsPolymer = {int(tex.get_name()=='T_AAI_PolymerFinish')};\n"
             f"const bool IsCopper = {int(name=='Liner')};\n"
             f"const bool IsUpper = {int(name=='Olive')};\n")
    shader.set_editor_property('code',flags+(Path(u.Paths.project_dir())/'Tools/AAIFinish.hlsl').read_text())
    for label,node in inputs:
        assert lib.connect_material_expressions(node,'',shader,label)
    for label,prop in [('',u.MaterialProperty.MP_BASE_COLOR),('FinishRough',u.MaterialProperty.MP_ROUGHNESS),
                       ('FinishNormal',u.MaterialProperty.MP_NORMAL)]:
        assert lib.connect_material_property(shader,label,prop),label
    # Retire only the old hash-grain branch; keep the kit's ADS mask intact.
    for old in nodes:
        if old.get_editor_property('desc') == 'AAI finish':
            branch = [n for n in nodes if isinstance(n,u.MaterialExpressionMultiply)
                      and old in lib.get_inputs_for_material_expression(mat,n)]
            for n in branch+list(lib.get_inputs_for_material_expression(mat,old))+[old]:
                lib.delete_material_expression(mat,n)


def surface(name, rgb, metal, rough, clipped=False, tex=None):
    mat = asset('M_AAI_' + name, COLT + ('M_ACR_Polymer' if clipped else 'M_ACR_PickupPolymer'))
    mat.modify()
    nodes = lib.get_material_expressions(mat)
    color, = [n for n in nodes if isinstance(n,u.MaterialExpressionConstant3Vector)]
    color.set_editor_property('constant', u.LinearColor(*rgb, 1))
    for prop, value in [(u.MaterialProperty.MP_METALLIC, metal), (u.MaterialProperty.MP_ROUGHNESS, rough)]:
        node = lib.get_material_property_input_node(mat, prop)
        if not isinstance(node,u.MaterialExpressionConstant):
            node = next(n for n in lib.get_inputs_for_material_expression(mat,node)
                        if isinstance(n,u.MaterialExpressionConstant))
        node.set_editor_property('r', value)
        if prop == u.MaterialProperty.MP_ROUGHNESS and tex:
            textured_surface(mat,name,tex,color,node)
    mat.set_editor_property('used_with_skeletal_mesh', True)
    if name in ('Black','WorldBlack','Paint'):
        mat.set_editor_property('used_with_morph_targets', True)
    assert not lib.recompile_material(mat)
    finish(mat)
    return mat


def fit_profile(rows):
    # Keep the pad, receiver, hand contacts and front sight rigid. Redistribute
    # length over the stock taper and the slotted span forward of the hand.
    verts,normals = [],[]
    for x,y,z,nx,ny,nz in rows:
        scale = 1.
        if x < -14.3:
            if x <= -29.4:
                x -= STOCK_GAIN
            else:
                scale += STOCK_GAIN/15.1
                x = -14.3+(x+14.3)*scale
        elif x > 24:
            if x >= 49:
                x -= STOCK_GAIN
            else:
                scale -= STOCK_GAIN/25
                x = 24+(x-24)*scale
        verts.append(u.Vector(-y,x,z))
        n = u.Vector(-ny,nx/scale,nz)
        normals.append(n/n.length() if scale!=1. else n)
    return verts,normals


def body(single=False):
    m = Model(True)
    p, b, t = m.panel, m.box, m.turned
    with gzip.open(Path(u.Paths.project_dir())/'Tools/AAI.geometry.gz') as src:
        for key, rows in json.load(src).items():
            slot, bone = key.split(':')
            # Match Model.face's profile-to-kit rotation and Unreal winding.
            verts,normals = fit_profile(rows)
            uv = [u.Vector2D(0,0),u.Vector2D(1,0),u.Vector2D(1,1)]*(len(rows)//3)
            tris = [u.IntVector(i,i+2,i+1) for i in range(0,len(rows),3)]
            m.parts[int(slot),bone] = verts,normals,uv,tris
    # Stop at the flat top before the receiver rolls down into the wrist.
    back,front = -9.48,OPTIC_MOUNT[1]+6.85
    b(1,back,front,4.58,5.17,1.49)
    b(4,back+.23,front-.22,5.12,5.21,1.52)
    m.legend(5,'S',-5.83,1.435,-1.33,.058)
    m.legend(5,'3',-3.77,1.435,-1.33,.058)
    for x in (back+.73,front-.72):
        m.fastener(4,1,x,-1.51,4.87,.17)
        m.fastener(4,1,x,1.51,4.87,.17)
    p(1,[(1.43,-6.98),(2.12,-7.09),(2.64,-4.73),(1.76,-4.54)],.93,bone='w_magrelease')
    for j in range(4):
        b(2,1.44+.05*j,2.17+.05*j,-6.89+j*.38,-6.76+j*.38,.96,bone='w_magrelease')
    fab['append'](m,8,6,5.65,1.12,case=7,tip=9)
    b(2,1.33,2.38,-.33,1.3,.23,-1.91,bone='w_boltrelease')
    for j in range(4):
        b(4,1.41,2.28,.15+j*.21,.23+j*.21,.07,-2.14,bone='w_boltrelease')
    for side in [-1,1]:
        t(1,[(-.37,0),(-.37,.45),(-.31,.49),(.25,.49),(.29,.45),(.29,0)],
          (-4.79,side*1.67,-1.51),1,32,'w_selector')
        # Keep vertex order identical in the two selector poses.
        angle = math.radians(-12 if single else -168)
        def lever(mat, outline, width, depth):
            c,s = math.cos(angle),math.sin(angle)
            p(mat,[(-4.79+x*c-z*s,-1.51+x*s+z*c) for x,z in outline],
              width,side*depth,bone='w_selector',bevel=min(.04,width*.4))
        lever(1,[(-.16,-.22),(1.17,-.19),(1.29,-.09),(1.29,.09),
                 (1.17,.19),(-.16,.22)],.16,2.02)
        lever(5,[(.58,-.047),(1.12,-.047),(1.12,.047),(.58,.047)],.018,2.18)
        t(4,[(-.14,0),(-.14,.18),(.14,.18),(.14,0)],(-4.79,side*2.09,-1.51),1,12,'w_selector')
    return m


def optic():
    m = Model()
    def tube(slot, profile):
        m.turned(slot,profile,(0,0,4.48),steps=64)
    tube(2,[(-7.93,1.9),(-7.93,2.27),(-7.71,2.39),(-5.19,2.39),(-4.64,1.93),
            (3.2,1.93),(4.85,2.53),(6,2.53),(6.19,2.39),(6.19,2.18),(5.92,2.11),(-7.93,1.9)])
    tube(4,[(-8,1.89),(-8,2.39),(-7.76,2.41),(-7.76,1.89)])
    for x,r in [(-6.41,2.4),(-5.98,2.4),(-5.52,2.4),(-3.72,2),(.26,2),(5.64,2.56)]:
        tube(4,[(x,r-.14),(x,r+.04),(x+.16,r+.04),(x+.16,r-.14)])
    tube(4,[(-7.86,1.92),(-7.86,2.22),(-7.54,2.22)])
    tube(3,[(-7.98,2.27),(-7.98,2.31),(-7.88,2.31)])
    for i in range(36):
        a = i*math.tau/36
        m.turned(4,[(-7.57,0),(-7.5,.056),(-6.79,.056),(-6.72,0)],
                 (0,2.377*math.cos(a),4.48+2.377*math.sin(a)),steps=6)
    m.box(4,-6.31,4.7,.19,.82,1.52)
    m.panel(2,[(-5.99,.71),(4.31,.71),(3.15,1.66),(-4.47,1.66)],1.28)
    m.panel(3,[(-4.75,1.64),(3.1,1.64),(2.7,2.83),(-4.1,2.83)],1.04)
    # SceneColor sees opaque parts behind the lens. Stop the mount and
    # turret bases at the tube wall rather than extending them into the bore.
    tube_radius = 1.93
    for x in (-3.74,1.88):
        tube(2,[(x,1.91),(x,2.04),(x+.55,2.04),(x+.55,1.91)])
        m.box(4,x,x+.56,.37,4.48-tube_radius,1.44)
        m.turned(3,[(-1.75,0),(-1.75,.39),(1.75,.39),(1.75,0)],(x+.27,0,1.16),1,16)
        m.turned(4,[(-1.78,0),(-1.78,.21),(1.78,.21),(1.78,0)],(x+.27,0,1.16),1,6)
    m.panel(4,[(-3.36,.78),(-.25,.55),(.82,.86),(.71,1.23),(-3.36,1.3)],.17,-1.53)
    for axis, center in [(2,(-1,0,4.48)),(1,(-1,0,4.48))]:
        m.turned(3,[(tube_radius-.04,1.05),(1.97,1.05),(2.04,.94),(2.4,.94),(2.4,1.12),
                    (2.83,1.12),(2.98,1.04),(2.98,0)],center,axis)
        m.turned(4,[(2.01,.92),(2.01,.98),(2.34,.98),(2.34,.92)],center,axis)
        for i in range(24):
            angle = i*math.tau/24
            offset = list(center)
            offset[(axis+1)%3] += 1.114*math.cos(angle)
            offset[(axis+2)%3] += 1.114*math.sin(angle)
            m.turned(4,[(2.41,0),(2.45,.061),(2.81,.061),(2.85,0)],offset,axis,6)
    for j in range(9):
        m.box(6,-1.77+j*.18,-1.72+j*.18,6.54,6.8 if j%4==0 else 6.69,.02,-.986)
    tube(5,[(-7.84,0),(-7.84,1.934)])
    return m


def write_rifle():
    names = ['Polymer','Black','Olive','Liner','Steel','Paint']
    sk = asset('SKM_AAI',COLT+'SKM_ColtACR')
    # Well lip midpoint 5.885 cm, unadjusted magazine center 5.65 cm.
    offset = .23
    mesh = body().build(sk,magazine_forward=offset)
    options = u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,
        new_materials=[u.load_asset(ROOT+'M_AAI_'+name) for name in names]+
                      [fab['standard'](),fab['finish'](),fab['steel'](),fab['finish'](tip=True)],
        new_material_slot_names=names+['Fab556','PolymerCase','STANAG','Flechette'],enable_recompute_tangents=True)
    lod = u.GeometryScriptMeshWriteLOD()
    assert geo.copy_mesh_to_skeletal_mesh(mesh,sk,options,lod)[1] == success
    # A mesh morph stays active while the kit plays single-node fire/reload clips.
    single = body(single=True).build(sk,magazine_forward=offset)
    morph = u.GeometryScriptCopyMorphTargetToAssetOptions(overwrite_existing_target=True,copy_normals=True)
    assert geo.copy_morph_target_to_skeletal_mesh(single,sk,'SelectorSingle',morph,lod)[1] == success
    socket = sk.find_socket('Muzzle')
    assert socket.get_outer() == sk
    socket.set_editor_property('relative_location',u.Vector(0,-MUZZLE_Y,2.05))
    finish(sk)
    bounds = sk.get_bounds()
    assert abs(bounds.box_extent.y*2-101.6)<.01 and abs(bounds.origin.y+bounds.box_extent.y-MUZZLE_Y)<.01


def build_art():
    write_rifle()


# Keep the original slot name so existing rifle and pickup references resolve.
UPPER = ('Olive',(.038,.04,.042),.74,.46)


def write_finishes(refresh=False):
    polymer, metal = finish_texture(True,refresh), finish_texture(False,refresh)
    colors = [('Polymer',(.029,.027,.023),.015,.56),('Black',(.035,.039,.038),.61,.46),
              UPPER,('Liner',(.55,.176,.058),.72,.38),
              ('Steel',(.105,.114,.111),.73,.43)]
    for i,c in enumerate(colors):
        tex = polymer if c[0]=='Polymer' else metal
        surface(*c,clipped=i<2,tex=tex)
        if i<2:
            surface('World'+c[0], *c[1:],tex=tex)


def write_models():
    write_finishes()
    surface('Paint',(.64,.61,.49),.06,.58)
    write_rifle()
    runpy.run_path(str(Path(u.Paths.project_dir())/'Tools/BuildAAIACOG.py'))['build']()


def write_lens():
    lens = asset('M_AAI_Lens',COLT+'M_ACR_Lens')
    nodes = lib.get_material_expressions(lens)
    eye = next(n for n in nodes if isinstance(n,u.MaterialExpressionTransformPosition)
               and n.get_editor_property('desc')!='AAI bore')
    bore = next((n for n in nodes if n.get_editor_property('desc')=='AAI bore'),None)
    if bore is None:
        # Project a second point near the far end of the narrow tube. The
        # eyepiece and the clear opening can move independently on screen.
        center = lib.create_material_expression(lens,u.MaterialExpressionConstant3Vector,-1740,-520)
        center.set_editor_property('constant',u.LinearColor(3.2,0,4.48,1))
        bore = lib.create_material_expression(lens,u.MaterialExpressionTransformPosition,-1410,-520)
        bore.set_editor_property('desc','AAI bore')
        for prop in ('transform_source_type','transform_type'):
            bore.set_editor_property(prop,eye.get_editor_property(prop))
        assert lib.connect_material_expressions(center,'',bore,'')
    for n in lib.get_material_expressions(lens):
        if not isinstance(n,u.MaterialExpressionCustom):
            continue
        code = n.get_editor_property('code')
        if 'float fraction =' in code:
            if len(n.get_editor_property('inputs')) == 1:
                pins = list(n.get_editor_property('inputs'))
                for name in ('Eye','Bore'):
                    pin = u.CustomInput()
                    pin.import_text(f'(InputName="{name}")')
                    pins.append(pin)
                n.set_editor_property('inputs',pins)
                assert lib.connect_material_expressions(eye,'',n,'Eye')
                assert lib.connect_material_expressions(bore,'',n,'Bore')
            code = runpy.run_path(str(Path(u.Paths.project_dir())/'Tools/BuildOpticLenses.py'))['uv_code'](4.0)
        if 'float dash =' in code:
            code = code[:code.index('float dash =')] + '''
float marks = (1.-smoothstep(.002,.002+aa,a.y))*step(.035,a.x);
float post = (1.-smoothstep(.002,.002+aa,a.x))*step(.02,q.y);
for (int i=1;i<=3;i++)
    marks=max(marks, (1.-smoothstep(.002,.002+aa,abs(q.y-.09*i)))*step(a.x,.14-.028*i));
float tip=1.-smoothstep(.009,.009+aa,radius);
post=max(post,tip);
''' + code[code.index('float edge ='):]
        n.set_editor_property('code',code)
    assert not lib.recompile_material(lens)
    finish(lens)
    return lens


def set_sights(bp,pickup):
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    parts = {str(lib.get_variable_name(lib.get_data(h))):lib.get_object_for_blueprint(lib.get_data(h),bp)
             for h in sub.k2_gather_subobject_data_for_blueprint(bp)}
    # Equipped rear sight is relative to FrontSight; pickup is mesh-relative.
    targets = {'PickupRearSight':(0,REAR_Y,5),'PickupOptic':OPTIC_MOUNT} if pickup else {
        'RearSight':(0,REAR_Y-30,0),'OpticSight':OPTIC_MOUNT}
    targets['PickupMuzzle' if pickup else 'Muzzle'] = (0,MUZZLE_Y,2.05)
    targets['PickupLaser' if pickup else 'Laser'] = (-3.13,32-8*STOCK_GAIN/25,2.25)
    bp.modify()
    for name,xyz in targets.items():
        parts[name].modify()
        parts[name].set_editor_property('relative_location',u.Vector(*xyz))


def configure():
    sk = u.load_asset(ROOT+'SKM_AAI')
    optic_mesh = u.load_asset(ROOT+'SM_AAI_4x')
    # Copy compatible clips, not the AR15 family relationship. Both ACRs
    # use the stabilized handling preset that the player AnimBP recognizes.
    profile = asset('DA_AAI', '/Game/Weapons/Profiles/DA_AR15')
    defaults = profile.defaults
    defaults.set_editor_property('handling', u.load_asset(COLT+'DA_ACR_Handling'))
    profile.set_editor_property('defaults', defaults)
    layers = dict(profile.attachments)
    layers[u.VictoriaAccessory.SCOPE] = u.VictoriaAttachmentLayer(mesh=optic_mesh)
    profile.set_editor_property('attachments', layers)
    # Reference metadata only: the kit resolves shots by hitscan, not flight time.
    assets.set_metadata_tag(profile,'Cartridge','5.56x45 mm sub-calibre flechette')
    assets.set_metadata_tag(profile,'ReferenceVelocityMps','1402')
    assets.set_metadata_tag(profile,'ReferenceBarrelLengthCm','54')
    assets.set_metadata_tag(profile,'ReferenceSource','https://en.wikipedia.org/wiki/AAI_ACR')
    finish(profile)

    gun = asset('BP_Weapon_AAI', COLT+'BP_Weapon_ColtACR')
    pickup = asset('BP_Weapon_Pickup_AAI', COLT+'BP_Weapon_Pickup_ColtACR')
    set_sights(gun,False)
    set_sights(pickup,True)
    tool = u.get_default_object(u.BlueprintDslToolset)
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    data = u.SubobjectDataBlueprintFunctionLibrary

    def components(bp):
        return {str(data.get_variable_name(data.get_data(h))):data.get_object_for_blueprint(data.get_data(h),bp)
                for h in sub.k2_gather_subobject_data_for_blueprint(bp)}

    def mount(obj, xyz):
        obj.modify()
        obj.set_editor_property('relative_location', u.Vector(*xyz))

    gun_parts = components(gun)
    pickup_parts = components(pickup)
    component = gun_parts['WeaponProfile']
    component.modify()
    component.set_editor_property('profile',profile)
    mount(gun_parts['Grip'],(0,19.92,-3.06))
    mount(pickup_parts['PickupGrip'],(0,19.92,-3.06))
    # The front sight is integral to the shroud.
    gun_cdo = u.get_default_object(gun.generated_class())
    mode = type(gun_cdo.fire_mode)
    for prop, value in [('Name','AAI ACR'),('Mesh',sk),('WeaponPickupRef',pickup.generated_class()),
                        ('ScopeSightMesh',optic_mesh),('FrontSightMesh',None),('CanAkimbo',False),
                        ('WeaponFireRate',60/1800),('WeaponCapacity',30),('AmmoCount',30),
                        ('FireMode',mode.BURST),('SelectedFireMode',1),('FireModNotChangable',False)]:
        gun_cdo.set_editor_property(prop,value)
    write_selector(gun)
    world_cdo = u.get_default_object(pickup.generated_class())
    for prop, value in [('Item Data Weapon Data',gun.generated_class()),('WeaponMesh',sk),
                        ('Item Data Ammo Count',30),('Item Data Max Ammo',90),
                        ('Material_0',u.load_asset(ROOT+'M_AAI_WorldPolymer')),
                        ('Material_1',u.load_asset(ROOT+'M_AAI_WorldBlack'))]:
        world_cdo.set_editor_property(prop,value)
    scope = 'UserConstructionScript'
    source = tool.call_method('Read',(COLT+'BP_Weapon_Pickup_ColtACR',scope,False)).get_editor_property('Dsl')
    for name in ('SM_ACR_Scope026','SM_ACR_Scope'):
        source = source.replace(COLT+name+'.'+name, optic_mesh.get_path_name())
    source = '\n'.join(line for line in source.splitlines() if 'self.PickupFrontSight' not in line)
    assert optic_mesh.get_path_name() in source
    tool.call_method('Write',(ROOT+'BP_Weapon_Pickup_AAI',source,scope))
    # Use nominal empty weight for dropped rifles. Don't change the shared physics asset.
    mass = '''(event `self.ReceiveBeginPlay`
  (`parent.ReceiveBeginPlay`)
  (`PrimitiveComponent.SetMassOverrideInKg` (`self.Weapon`) "None" 3.53 true))'''
    tool.call_method('Write',(ROOT+'BP_Weapon_Pickup_AAI',mass,'EventGraph/self.ReceiveBeginPlay'))
    finish(pickup)
    assert u.get_default_object(gun.generated_class()).weapon_pickup_ref == pickup.generated_class()


def write_selector(gun):
    # The kit owns the shot timer until the burst finishes.
    selector = '''(event `self.ChangeFireMode`
  (if (not (`self.IsFire`))
    (if (`|EnumEquality` (`self.FireMode`) "NewEnumerator0")
      (set `self.SelectedFireMode` 1)
      (set `self.FireMode` "NewEnumerator2")
      (`SkeletalMeshComponent.SetMorphTarget` (`self.Item_Mesh`) "SelectorSingle" 0.0 true)
      (else
        (set `self.SelectedFireMode` 0)
        (set `self.FireMode` "NewEnumerator0")
        (`SkeletalMeshComponent.SetMorphTarget` (`self.Item_Mesh`) "SelectorSingle" 1.0 true)))))'''
    tool = u.get_default_object(u.BlueprintDslToolset)
    scope = 'EventGraph/self.ChangeFireMode'
    tool.call_method('Write',(ROOT+'BP_Weapon_AAI',selector,scope))
    graph = tool.call_method('Read',(ROOT+'BP_Weapon_AAI',scope,False)).get_editor_property('Dsl')
    assert graph.count('SelectorSingle') == 2, graph
    finish(gun)


if __name__ == '__main__':
    assert not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world(), 'Stop PIE before rebuilding'
    write_models()
    configure()
