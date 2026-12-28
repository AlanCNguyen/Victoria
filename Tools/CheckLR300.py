"""Dedicated Apartment editor smoke test using the foyer LR-300."""
import time
import traceback

import unreal as u


ROOT = '/Game/Weapons/LR300/'


def test():
    pickup = u.load_asset(ROOT+'BP_Weapon_Pickup_LR300').generated_class()
    gun = u.load_asset(ROOT+'BP_Weapon_LR300').generated_class()
    mesh = u.load_asset(ROOT+'SKM_LR300')
    donor = u.load_asset('/Game/m16A2/Meshes/SK_m16A2')
    slots = mesh.get_editor_property('materials')
    for i,source in enumerate(donor.get_editor_property('materials')[:4]):
        assert slots[9+i].material_interface==source.material_interface
    assert abs(mesh.find_socket('Muzzle').get_editor_property('relative_location').y+42)<.01
    assert u.get_default_object(gun).weapon_pickup_ref == pickup
    assert u.get_default_object(pickup).item_data_weapon_data == gun
    fixture, = u.GameplayStatics.get_all_actors_of_class(editor.get_editor_world(),pickup)
    bounds = mesh.get_bounds()
    assert abs(bounds.origin.z+bounds.box_extent.z-8.35)<.02
    assert fixture.get_editor_property('PickupRearSight').static_mesh
    assert not fixture.get_editor_property('PickupOptic').static_mesh
    level.editor_request_begin_play()
    for _ in range(120):
        yield .25
        world = editor.get_game_world()
        player = u.GameplayStatics.get_player_character(world,0) if world else None
        if player and player.get_editor_property('SpawnedItem'):
            break
    else:
        raise RuntimeError('Apartment player did not equip a weapon')
    yield 2
    slot = player.get_editor_property('EquippedWeapon')
    if player.get_editor_property('PrimarySlot') and slot != type(slot).PRIMARY:
        player.call_method('SwapWeapon',(type(slot).PRIMARY,True))
        yield 2
    if player.get_editor_property('PrimarySlot'):
        player.call_method('SpawnPickup')
    actor, = u.GameplayStatics.get_all_actors_of_class(world,pickup)
    # The placed editor actor can retain an old attachment until PIE construction.
    assert not actor.get_editor_property('PickupFrontSight').static_mesh
    assert actor.get_editor_property('PickupRearSight').static_mesh
    actor.call_method('Interface_Interact')
    yield 3
    weapon = player.get_editor_property('SpawnedItem')
    assert weapon.get_class() == gun and str(weapon.name) == 'LR-300'
    assert weapon.get_editor_property('Item_Mesh').get_skeletal_mesh_asset() == mesh
    profile = weapon.get_component_by_class(u.VictoriaWeaponComponent)
    assert profile.profile == u.load_asset(ROOT+'DA_LR300') and profile.active.reload
    front = weapon.get_editor_property('FrontSight')
    assert front.static_mesh==u.load_asset(ROOT+'SM_LR300_SightCollar')
    assert front.does_socket_exist('FrontAimpoint')
    assert weapon.get_editor_property('RearSight').static_mesh
    assert weapon.get_editor_property('AmmoCount') == 30
    u.log('LR300 PASS: pickup, equip, profile and iron sights')
    if '-LRView' in u.SystemLibrary.get_command_line():
        pc = u.GameplayStatics.get_player_controller(world,0)
        pc.set_ignore_look_input(True)
        pc.set_control_rotation(u.Rotator(0,0,29))
        yield .8
        u.SystemLibrary.execute_console_command(world,'Input.+key RightMouseButton 1')
        yield 1.5
        cam = player.get_editor_property('FirstPersonCamera').get_socket_transform('None')
        aim = cam.inverse_transform_location(front.get_socket_location('FrontAimpoint'))
        u.log('LR AIM '+str(aim))
        u.SystemLibrary.execute_console_command(world,'Shot filename=LR300TowerAim.png')
        yield .4
        u.SystemLibrary.execute_console_command(world,'Input.-key RightMouseButton')
        yield 1
    mode = type(weapon.fire_mode)
    body = weapon.get_editor_property('Item_Mesh')
    def check_mode(expected):
        assert weapon.fire_mode == expected, weapon.fire_mode
        assert weapon.get_editor_property('SelectedFireMode') == expected.value
        assert body.get_morph_target('SelectorSingle') == float(expected == mode.SINGLE)

    def toggle():
        u.SystemLibrary.execute_console_command(world,'Input.+key B 1')
        yield .15
        u.SystemLibrary.execute_console_command(world,'Input.-key B')
        yield .3

    check_mode(mode.AUTO)
    assert abs(60/weapon.weapon_fire_rate - 950) < .01
    yield from toggle()
    check_mode(mode.SINGLE)
    weapon.call_method('BeginFire')
    yield .35
    weapon.call_method('StopFire')
    assert weapon.get_editor_property('AmmoCount') == 29
    yield from toggle()
    check_mode(mode.AUTO)
    start = u.GameplayStatics.get_time_seconds(world)
    weapon.call_method('BeginFire')
    weapon.call_method('ChangeFireMode')
    check_mode(mode.AUTO)
    while u.GameplayStatics.get_time_seconds(world)-start < 1.0:
        yield 0
    elapsed = u.GameplayStatics.get_time_seconds(world)-start
    weapon.call_method('StopFire')
    count = 29-weapon.get_editor_property('AmmoCount')
    assert abs(count-elapsed*950/60) <= 1, (count,elapsed)
    u.log(f'LR300 PASS: single/auto selector, {count} auto shots in {elapsed:.3f}s')
    yield .5
    remaining = weapon.get_editor_property('AmmoCount')
    assert remaining == 29-count and remaining > 0, remaining
    player.call_method('SpawnPickup')
    dropped, = u.GameplayStatics.get_all_actors_of_class(world,pickup)
    assert not dropped.get_editor_property('PickupFrontSight').static_mesh
    assert dropped.get_editor_property('PickupRearSight').static_mesh
    stats = dropped.get_editor_property('WeaponStats').get_editor_property('ItemData')
    assert stats.ammo_count == remaining and stats.max_ammo == 90
    assert dropped.get_editor_property('Weapon').get_skeletal_mesh_asset() == mesh
    for index,finish in enumerate(['Polymer','Black']):
        assert dropped.get_editor_property('Weapon').get_material(index) == u.load_asset(ROOT+'M_LR300_World'+finish)
        assert mesh.get_editor_property('materials')[index].material_interface == u.load_asset(ROOT+'M_LR300_'+finish)
    yield 1
    dropped.call_method('Interface_Interact')
    yield 2
    recovered = player.get_editor_property('SpawnedItem')
    assert recovered.get_class() == gun and recovered.get_editor_property('AmmoCount') == remaining
    u.SystemLibrary.execute_console_command(world,'Input.+key R 1')
    yield .3
    u.SystemLibrary.execute_console_command(world,'Input.-key R')
    yield 4
    assert recovered.get_editor_property('AmmoCount') == 30
    u.log('LR300 PASS: fired, dropped, recovered and reloaded')


def tick(dt):
    global resume, done
    if done:
        if not editor.get_game_world():
            u.unregister_slate_post_tick_callback(handle)
            u.SystemLibrary.quit_editor()
        return
    if time.monotonic() < resume:
        return
    try:
        resume = time.monotonic() + next(steps)
        return
    except StopIteration:
        pass
    except Exception:
        u.log_error(traceback.format_exc())
    done = True
    if editor.get_game_world():
        level.editor_request_end_play()


if '-VictoriaLR300Test' not in u.SystemLibrary.get_command_line():
    raise RuntimeError('Use a dedicated editor with -VictoriaLR300Test')
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
level = u.get_editor_subsystem(u.LevelEditorSubsystem)
steps = test()
done = False
resume = 0
handle = u.register_slate_post_tick_callback(tick)
