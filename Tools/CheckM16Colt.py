"""Run with -ColtPIE in a dedicated Apartment editor."""
import time
import traceback

import unreal as u


ROOT = '/Game/Weapons/ColtACR/'


def test():
    level.editor_request_begin_play()
    yield 5
    world = editor.get_game_world()
    player = u.GameplayStatics.get_player_character(world,0)
    pc = u.GameplayStatics.get_player_controller(world,0)
    # Do not let desktop mouse movement swing the camera during the ADS measurement.
    pc.set_ignore_look_input(True)
    cmd = lambda text:u.SystemLibrary.execute_console_command(world,text)
    pc.set_control_rotation(u.Rotator(0,1,29))
    gun = player.get_editor_property('SpawnedItem')
    body = gun.get_editor_property('Item_Mesh')
    scope = gun.get_editor_property('ScopeRef').get_editor_property('Scope')
    active = gun.get_component_by_class(u.VictoriaWeaponComponent).active
    arms = player.mesh.get_anim_instance().get_linked_anim_graph_instance_by_tag('upperbody')
    mesh = u.load_asset(ROOT+'SKM_ColtACR_M16A2')
    optic = u.load_asset(ROOT+'SM_ACR_Scope026')
    assert mesh and body.get_skeletal_mesh_asset()==mesh
    mag_material = u.load_asset('/Game/Weapons/Magazines/M_Fab_STANAG')
    assert mag_material and body.get_material(5)==mag_material
    spare = gun.get_editor_property('SpareMag')
    assert any(spare.get_material(i)==mag_material for i in range(spare.get_num_materials()))
    assert optic and scope.static_mesh==optic,scope.static_mesh
    mount = scope.get_socket_transform('None').make_relative(body.get_socket_transform('None')).translation
    u.log('COLT TEST mount '+str(mount))
    assert abs(mount.y+1.26)<.05 and abs(mount.z-4.30)<.05,mount
    assert 'M_ACR_Scope026' in str(scope.get_material(2)),scope.get_material(2)
    assert scope.get_material(5)==u.load_asset(ROOT+'M_ACR_Lens'),scope.get_material(5)
    yield 1.
    cmd('Shot filename=ColtFabReady.png')
    yield .4
    cmd('Input.+key RightMouseButton 1')
    yield 1.25
    aim = player.get_editor_property('FirstPersonCamera').get_socket_transform('None').inverse_transform_location(
        scope.get_socket_location('OpticAimPoint'))
    cmd('Shot filename=ColtFabAim.png')
    u.log('COLT TEST optic '+str(aim))
    assert abs(aim.y)<.65 and abs(aim.z)<.65
    yield .25
    cmd('Input.-key RightMouseButton')
    yield .75
    modes = type(gun.fire_mode)
    assert gun.fire_mode==modes.AUTO and body.get_morph_target('SelectorSingle')==0
    cmd('Input.+key B 1')
    yield .15
    cmd('Input.-key B')
    yield .45
    assert gun.fire_mode==modes.SINGLE and body.get_morph_target('SelectorSingle')==1
    cmd('Input.+key Z 1')
    yield .1
    cmd('Input.-key Z')
    yield .55
    assert arms.is_playing_slot_animation(u.load_asset(ROOT+'Anim_ACR_Arms_Inspect'),'DefaultSlot')
    cmd('Shot filename=ColtFabInspect.png')
    yield 2.85
    for empty in (False,True):
        if empty:
            cmd('Input.+key B 1')
            yield .15
            cmd('Input.-key B')
            yield .45
            assert gun.fire_mode==modes.AUTO and body.get_morph_target('SelectorSingle')==0
        gun.call_method('BeginFire')
        yield .12
        assert active.fire==u.load_asset(ROOT+'Anim_ACR_Arms_Fire')
        assert gun.get_editor_property('WeaponAnim')==u.load_asset(ROOT+'Anim_ACR_Weapon_Fire')
        if empty:
            yield 2.95
        gun.call_method('StopFire')
        yield .7
        count = gun.get_editor_property('AmmoCount')
        assert count==(0 if empty else 29),count
        suffix = 'Empty' if empty else ''
        cmd('slomo 0.4')
        cmd('Input.+key R 1')
        yield .12
        cmd('Input.-key R')
        yield .22
        arm_clip = u.load_asset(ROOT+'Anim_ACR_Arms_Reload'+suffix)
        assert arms.is_playing_slot_animation(arm_clip,'DefaultSlot')
        clip = active.weapon_reload_empty if empty else active.weapon_reload
        assert clip==u.load_asset(ROOT+'Anim_ACR_Weapon_Reload'+suffix)
        motion = arms.get_current_active_montage()
        assert 0<=clip.get_play_length()-arm_clip.get_play_length()<1/60
        times = [.26,.4,.92,1.08,1.25,1.46]
        seconds = 2.56923 if empty else 2.15215
        samples = []
        deadline = time.monotonic()+8
        while times and time.monotonic()<deadline:
            yield 0
            t = body.get_position()
            if t*seconds/arm_clip.get_play_length()<times[0]:
                continue
            phase = times.pop(0)
            assert abs(t-arms.montage_get_position(motion))<.035
            mag = body.get_socket_transform('w_magazine')
            wrist = mag.inverse_transform_location(player.mesh.get_socket_location('hand_l'))
            samples.append(wrist)
            u.log('COLT SYNC '+str((suffix,phase,round(t,3),wrist)))
            if phase in (.26,.92,1.25,1.46):
                cmd('Shot filename=ColtFabGrip'+suffix+str(int(phase*100))+'.png')
        assert not times,times
        # A matched playback clock alone does not catch a drifting grip.
        drift = max((sample-samples[-1]).length() for sample in samples)
        assert drift<1.,(suffix,drift)
        u.log('COLT TEST wrist drift cm '+str((suffix,drift)))
        cmd('slomo 1')
        yield 1.65
        assert gun.get_editor_property('AmmoCount')==30
    player.call_method('SpawnPickup')
    yield .5
    cls = u.load_asset(ROOT+'BP_Weapon_Pickup_ColtACR').generated_class()
    dropped = u.GameplayStatics.get_all_actors_of_class(world,cls)
    assert any(a.get_editor_property('Weapon').get_skeletal_mesh_asset()==mesh and
               a.get_editor_property('PickupOptic').static_mesh==optic and
               abs(a.get_editor_property('PickupOptic').get_editor_property('relative_location').y+1.26)<.05
               for a in dropped)
    u.log('COLT TEST PASS')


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


if '-ColtPIE' not in u.SystemLibrary.get_command_line():
    raise RuntimeError('Use a dedicated Apartment editor with -ColtPIE')
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
level = u.get_editor_subsystem(u.LevelEditorSubsystem)
steps = test()
resume = 0
done = False
handle = u.register_slate_post_tick_callback(tick)
