"""Run on /Engine/Maps/Entry in a dedicated UE editor with -VictoriaRifleStudio."""
import runpy
import time
import traceback
from pathlib import Path

import unreal as u


ROOT = Path(u.Paths.project_dir()).resolve()
V, R = u.Vector, u.Rotator
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()


def spawn(asset, pos, rot=R()):
    location = V(*pos)+V(0,0,5000)
    if isinstance(asset,str):
        return actors.spawn_actor_from_object(u.load_asset(asset),location,rot,transient=True)
    return actors.spawn_actor_from_class(asset,location,rot,transient=True)


def studio():
    wall = spawn('/Engine/BasicShapes/Cube',(-65,0,0))
    wall.set_actor_scale3d(V(.04,7,7))
    for pos,color,power in [((85,0,0),(1,.98,.93),38),((52,32,68),(1,.87,.72),68),
                            ((48,-55,5),(.64,.8,1),25),((-15,5,45),(.58,.78,1),55),
                            ((24,5,-40),(.8,.88,1),8),((-41,9,5),(1,.98,.93),12)]:
        lamp = spawn(u.PointLight,pos).get_component_by_class(u.PointLightComponent)
        lamp.set_mobility(u.ComponentMobility.MOVABLE)
        lamp.set_editor_property('intensity_units',u.LightUnits.CANDELAS)
        lamp.set_editor_property('source_radius',9)
        lamp.set_light_color(u.LinearColor(*color,1))
        lamp.set_intensity(power)
    camera = spawn(u.SceneCapture2D,(180,0,0),R(0,0,180))
    cap = camera.get_component_by_class(u.SceneCaptureComponent2D)
    cap.set_mobility(u.ComponentMobility.MOVABLE)
    cap.set_editor_property('capture_every_frame',False)
    cap.set_editor_property('always_persist_rendering_state',True)
    target = u.RenderingLibrary.create_render_target2d(world,2000,900,u.TextureRenderTargetFormat.RTF_RGBA8)
    cap.set_editor_property('texture_target',target)
    cap.set_editor_property('capture_source',u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property('fov_angle',31)
    pp = cap.get_editor_property('post_process_settings')
    for key,value in [('auto_exposure_method',u.AutoExposureMethod.AEM_MANUAL),
                      ('auto_exposure_apply_physical_camera_exposure',False),('auto_exposure_bias',-3.5),
                      ('bloom_intensity',0.),('vignette_intensity',.38)]:
        pp.set_editor_property('override_'+key,True)
        pp.set_editor_property(key,value)
    cap.set_editor_property('post_process_settings',pp)
    for cmd in ('r.ScreenPercentage.MaxResolution 0','r.DynamicGlobalIlluminationMethod 0'):
        u.SystemLibrary.execute_console_command(world,cmd)
    return camera,cap,target


def run():
    folder = ROOT/'Saved/Shots'
    folder.mkdir(exist_ok=True)
    camera,cap,target = studio()
    for name,mesh,optic in [('LR300','LR300',None),('AAI','AAI','SM_AAI_4x'),
                            ('ColtACR','ColtACR_M16A2','SM_ACR_Scope026'),('G36','G36K','SM_G36_3x')]:
        root = '/Game/Weapons/'+name+'/'
        path = root+'SKM_'+mesh
        selected = u.SystemLibrary.get_command_line().partition('-ArtOnly=')[2].split(' ')[0]
        if selected and name not in selected.split(','):
            continue
        if '-RebuildRifleArt' in u.SystemLibrary.get_command_line():
            source = 'BuildM16Colt' if name=='ColtACR' else 'Build'+name
            module = runpy.run_path(str(ROOT/'Tools'/(source+'.py')))
            module['build_art']()
        sk = u.load_asset(path)
        bounds = sk.get_bounds()
        assert sk.find_socket('Muzzle')
        u.log(f'RIFLE STUDIO {name}: {bounds}')
        items = [spawn(path,(0,0,0))]
        body = items[0].get_component_by_class(u.SkeletalMeshComponent)
        if name in ('AAI','LR300'):
            for i,finish in enumerate(('WorldPolymer','WorldBlack')):
                body.set_material(i,u.load_asset(root+'M_'+name+'_'+finish))
        if name=='ColtACR':
            body.set_material(1,u.load_asset(root+'M_ACR_PickupPolymer'))
        if optic:
            mount = (0,-5.05,3.51) if name=='G36' else (0,1.24,4.77)
            if name=='AAI':
                mount = runpy.run_path(str(ROOT/'Tools/BuildAAI.py'))['OPTIC_MOUNT']
            if name=='ColtACR':
                scope = runpy.run_path(str(ROOT/'Tools/BuildColtScope026.py'))
                mount = (0,scope['MOUNT_Y'],scope['MOUNT_Z'])
            items.append(spawn(root+optic,mount,R(0,0,90)))
        if name=='LR300':
            body.prestream_textures(60.,True,0)
            items.append(spawn('/Game/BodycamFPSKIT/Character/Animations/WeaponAnims/Rifle/Weapon/SM_Rifle_Sight_2',(0,-2.5,5),R(0,0,90)))
        yield 4
        center = V(0,bounds.origin.y,-3.6)
        distance = max(158,bounds.box_extent.y*4.15)
        views = [('Profile',center,V(distance,0,0)),
                                   ('Angle',center,V(distance*.83,distance*.5,distance*.21)),
                                   ('Detail',V(0,-1,-3.8),V(88,11,6))]
        if name=='AAI':
            views.append(('Sight',V(0,-9,5),V(62,0,1)))
        if name=='LR300':
            views.append(('Grip',V(0,-7,-8),V(48,-9,3)))
            views.append(('GripSeat',V(0,-5.5,-5.3),V(32,0,0)))
            views.append(('Front',V(0,26,2.6),V(67,0,0)))
            views.append(('GuardEnd',V(0,27,1.55),V(13,40,10)))
            views.append(('Tower',V(0,30,4.6),V(37,16,7)))
            views.append(('Guard',V(0,20,1.6),V(47,24,18)))
            views.append(('GuardReverse',V(0,21,1.6),V(-48,12,-9)))
            views.append(('Stock',V(0,-21,-2.74),V(53,-6,3)))
            views.append(('Hinge',V(0,-13,1),V(37,-14,8)))
            views.append(('Selector',V(0,1,-1.32),V(37,0,1)))
            views.append(('Reverse',V(0,1,-1.32),V(-37,0,1)))
            views.append(('Auto',V(0,-4.79,-1.42),V(20,0,0)))
        if name=='ColtACR':
            # Stay beyond the kit's near-camera cutout on the Colt receiver.
            views.append(('Receiver',V(0,1.5,-1.9),V(105,9,3)))
            views.append(('StockLever',V(0,-26,-1.4),V(58,0,0)))
            views.append(('Polymer',V(0,23,1.65),V(36,9,5)))
            views.append(('StockAngle',V(0,-26,-1.4),V(53,-24,8)))
            views.append(('FrontPost',V(0,38.6,3),V(-28,7,3)))
            views.append(('Brake',V(0,53.25,2.05),V(27,0,0)))
            views.append(('BrakeAngle',V(0,53.25,2.05),V(17,13,5)))
        if name=='G36':
            fill = spawn(u.PointLight,(14,-45,20))
            items.append(fill)
            lamp = fill.get_component_by_class(u.PointLightComponent)
            lamp.set_mobility(u.ComponentMobility.MOVABLE)
            lamp.set_editor_property('intensity_units',u.LightUnits.CANDELAS)
            lamp.set_editor_property('source_radius',8)
            lamp.set_intensity(32)
            views.append(('Handle',V(0,5,8.5),V(37,-53,21)))
            views.append(('Hood',V(0,-3.6,9.5),V(18,-26,9)))
            views.append(('Reflex',V(0,-5.5,10.84),V(2,-20,3)))
            views.append(('Handguard',V(0,26,2),V(56,37,12)))
            views.append(('Controls',V(0,-5,-1.3),V(21,0,0)))
            for count in (30,15,0):
                views.append(('Rounds'+str(count),V(0,7.5,-11),V(71,3,0)))
        for label,focus,offset in views:
            if label.startswith('Rounds'):
                body.set_custom_primitive_data_float(0,30-int(label[6:]))
            cap.set_editor_property('fov_angle',10.55 if label=='Receiver' else 31.)
            aim = focus+V(0,0,5000)
            camera.set_actor_location_and_rotation(aim+offset,u.MathLibrary.find_look_at_rotation(aim+offset,aim),False,True)
            for _ in range(6):
                cap.capture_scene()
                yield .23
            u.RenderingLibrary.export_render_target(world,target,str(folder),mesh+'-Studio-'+label+'.png')
        for item in items:
            actors.destroy_actor(item)
        yield .2
    u.log('RIFLE STUDIO PASS')


def tick(dt):
    global resume
    if time.monotonic()<resume:
        return
    try:
        delay = next(steps)
        resume = time.monotonic()+delay
        return
    except StopIteration:
        pass
    except Exception:
        u.log_error(traceback.format_exc())
    u.unregister_slate_post_tick_callback(handle)
    u.SystemLibrary.quit_editor()


if '-VictoriaRifleStudio' not in u.SystemLibrary.get_command_line() or world.get_name()!='Entry':
    raise RuntimeError('Use a dedicated Entry editor with -VictoriaRifleStudio')
steps = run()
resume = 0
handle = u.register_slate_post_tick_callback(tick)
