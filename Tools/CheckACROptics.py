"""Dedicated Apartment editor only; -ACROpticsPIE."""
import time
import traceback

import unreal as u


def check():
    level.editor_request_begin_play()
    yield 5
    world = editor.get_game_world()
    player = u.GameplayStatics.get_player_character(world,0)
    pc = u.GameplayStatics.get_player_controller(world,0)
    pc.set_ignore_look_input(True)
    cam = player.get_editor_property('FirstPersonCamera')
    cmd = lambda text:u.SystemLibrary.execute_console_command(world,text)
    for name,optic,body,lens in [('ColtACR','SM_ACR_Scope026','M_ACR_Scope026','M_ACR_Lens'),
                                  ('AAI','SM_AAI_4x','M_AAI_ACOG','M_AAI_Lens')]:
        root = '/Game/Weapons/'+name+'/'
        asset = u.load_asset(root+optic)
        if name=='AAI':
            player.call_method('SpawnPickup')
            cls = u.load_asset(root+'BP_Weapon_Pickup_AAI').generated_class()
            pickup = u.GameplayStatics.get_all_actors_of_class(world,cls)[0]
            assert pickup.get_editor_property('PickupOptic').static_mesh==asset
            for part,y in [('PickupOptic',-2.709),('PickupRearSight',-8.4),('PickupMuzzle',63.5)]:
                loc = pickup.get_editor_property(part).get_editor_property('relative_location')
                assert abs(loc.y-y)<.05,(part,loc)
            pickup.call_method('Interface_Interact')
            yield 3
        gun = player.get_editor_property('SpawnedItem')
        scope = gun.get_editor_property('ScopeRef').get_editor_property('Scope')
        if name=='AAI':
            mesh = gun.get_editor_property('Item_Mesh')
            frame = mesh.get_socket_transform('None')
            tip = frame.inverse_transform_location(mesh.get_socket_location('Muzzle'))
            assert abs(tip.y-63.5)<.1,tip
            for part,y in [(scope,-2.709),(gun.get_editor_property('RearSight'),-8.4),
                           (gun.get_editor_property('Muzzle'),63.5)]:
                loc = part.get_socket_transform('None').make_relative(frame).translation
                u.log('AAI MOUNT '+str((part.get_name(),loc)))
                assert abs(loc.y-y)<.05,loc
        assert scope.static_mesh==asset and scope.get_material(2)==u.load_asset(root+body)
        assert scope.get_material(5)==u.load_asset(root+lens)
        pc.set_control_rotation(u.Rotator(0,0,29))
        yield .9
        cmd('Shot filename='+name+'HipView.png')
        yield .45
        cmd('Input.+key RightMouseButton 1')
        yield 1.4
        for phase in ('Aim','Turn','Settle'):
            if phase=='Turn':
                for i in range(12):
                    pc.set_control_rotation(u.Rotator(0,0,30+i))
                    yield .014
            aim = cam.get_socket_transform('None').inverse_transform_location(scope.get_socket_location('OpticAimPoint'))
            u.log('ACR OPTICS '+str((name,phase,aim)))
            assert aim.x>10.4,aim
            cmd('Shot filename='+name+phase+'View.png')
            if phase!='Turn':
                assert abs(aim.y)<.55 and abs(aim.z)<.55,aim
            yield .95
        cmd('Input.-key RightMouseButton')
        yield .65
    u.log('ACR OPTICS PASS')


def tick(dt):
    global resume,done
    if done:
        if not editor.get_game_world():
            u.unregister_slate_post_tick_callback(handle)
            u.SystemLibrary.quit_editor()
        return
    if time.monotonic()<resume:
        return
    try:
        resume = time.monotonic()+next(steps)
        return
    except StopIteration:
        pass
    except Exception:
        u.log_error(traceback.format_exc())
    done = True
    if editor.get_game_world():
        level.editor_request_end_play()


if '-ACROpticsPIE' not in u.SystemLibrary.get_command_line():
    raise RuntimeError('Use a dedicated Apartment editor with -ACROpticsPIE')
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
level = u.get_editor_subsystem(u.LevelEditorSubsystem)
steps = check()
resume = 0
done = False
handle = u.register_slate_post_tick_callback(tick)
