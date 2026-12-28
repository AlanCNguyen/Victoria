"""Run in a dedicated Apartment editor with -VictoriaG36Test."""
import time
import traceback

import unreal as u


ROOT = '/Game/Weapons/G36/'


def check_reload(w,p,weapon,empty):
    mesh = weapon.get_editor_property('Item_Mesh')
    anim = p.mesh.get_anim_instance().get_linked_anim_graph_instance_by_tag('upperbody')
    suffix = 'Empty' if empty else ''
    gun = u.load_asset(ROOT+'Anim_G36K_Weapon_Reload'+suffix)
    active = weapon.get_component_by_class(u.VictoriaWeaponComponent).active
    assert (active.weapon_reload_empty if empty else active.weapon_reload)==gun
    arms = u.load_asset(ROOT+'Anim_G36K_Arms_Reload'+suffix)
    assert weapon.get_editor_property('Arms_EmptyReloadAnim' if empty else 'Arms_ReloadAnim')==arms
    cmd = lambda text:u.SystemLibrary.execute_console_command(w,text)
    now = lambda:u.GameplayStatics.get_time_seconds(w)
    start = now()
    sample = {}
    release = .23 if empty else .58
    frames = [(release,'Paddle'),(.83,'Exchange'),(1.23,'Seat')]
    if empty:
        frames += [(1.76,'Catch'),(1.9,'Closed')]
    cmd('Input.+key R 1')
    key_down = True
    while now()-start<3.3:
        yield 0
        if key_down and now()-start>.16:
            cmd('Input.-key R')
            key_down = False
        montage = anim.get_current_active_montage()
        if not montage or not frames:
            continue
        t = anim.montage_get_position(montage)
        if t<frames[0][0]:
            continue
        _,name = frames.pop(0)
        assert abs(mesh.get_position()-min(t,gun.get_play_length()))<.1,(mesh.get_position(),t)
        tr = mesh.get_socket_transform('None')
        def local(bone):
            return tr.inverse_transform_location(mesh.get_socket_location(bone))
        def point(bone,offset):
            tip = p.mesh.get_socket_transform(bone).transform_location(offset)
            return tr.inverse_transform_location(tip)
        thumb = point('thumb_03_l',u.Vector(1.95,0,0))
        pad = point('index_03_r',u.Vector(-1.78,0,0)) if name=='Catch' else thumb
        sample[name] = (pad,local('w_magrelease'),local('w_boltrelease'),local('w_bolt'),local('w_magazine'))
        if name=='Paddle':
            assert (pad-u.Vector(.56,1.70,-6.68)).length()<.55,pad
            if not empty:
                assert weapon.get_editor_property('SpareMag').static_mesh==u.load_asset(ROOT+'SM_G36K_Spare')
        if name=='Catch':
            camera = p.get_editor_property('FirstPersonCamera').get_socket_transform('None')
            u.log('G36 catch view '+str(tr.make_relative(camera))+' arms '+str(p.mesh.get_socket_transform('None').make_relative(camera)))
            u.log('G36 catch index '+str(pad)+' left thumb '+str(thumb))
            assert (pad-u.Vector(-.08,.86,-3.61)).length()<.55,pad
            assert thumb.y>9,thumb
        u.log('G36 MOTION '+str((suffix,name,round(t,3),round(mesh.get_position(),3),
              [tuple(round(x,2) for x in v.to_tuple()) for v in sample[name]])))
        cmd('Shot filename=G36'+('Empty' if empty else 'Tactical')+name+'.png')
    assert not frames,frames
    assert weapon.get_editor_property('AmmoCount')==30
    assert (sample['Paddle'][1]-sample['Seat'][1]).length()>.4
    assert (sample['Exchange'][4]-sample['Seat'][4]).length()>3
    if empty:
        assert sample['Catch'][2].z<sample['Seat'][2].z-.28
        assert sample['Catch'][3].y<sample['Closed'][3].y-4
    else:
        assert abs(sample['Paddle'][3].y-sample['Seat'][3].y)<.1
    cmd('Input.+key RightMouseButton 1')
    yield 1.15
    scope = weapon.get_editor_property('ScopeRef').get_editor_property('Scope')
    cam = p.get_editor_property('FirstPersonCamera')
    aim = cam.get_socket_transform('None').inverse_transform_location(scope.get_socket_location('OpticAimPoint'))
    assert abs(aim.y)<.6 and abs(aim.z)<.6,aim
    cmd('Input.-key RightMouseButton')
    yield .55


def test():
    pickup = u.load_asset(ROOT+'BP_Weapon_Pickup_G36K').generated_class()
    gun = u.load_asset(ROOT+'BP_Weapon_G36K').generated_class()
    optic = u.load_asset(ROOT+'SM_G36_3x')
    sk = u.load_asset(ROOT+'SKM_G36K')
    assert u.get_default_object(gun).weapon_pickup_ref == pickup
    assert u.get_default_object(pickup).item_data_weapon_data == gun
    fixture, = u.GameplayStatics.get_all_actors_of_class(editor.get_editor_world(),pickup)
    assert fixture.get_editor_property('PickupOptic').static_mesh==optic
    assert not fixture.get_editor_property('PickupRearSight').static_mesh
    assert not fixture.get_editor_property('PickupFrontSight').static_mesh
    level.editor_request_begin_play()
    yield 5
    w = editor.get_game_world()
    p = u.GameplayStatics.get_player_character(w,0)
    pc = u.GameplayStatics.get_player_controller(w,0)
    assert 'ColtACR' in str(p.get_editor_property('SpawnedItem'))
    actor, = u.GameplayStatics.get_all_actors_of_class(w,pickup)
    cmd = lambda text:u.SystemLibrary.execute_console_command(w,text)
    cam = p.get_editor_property('FirstPersonCamera')
    target = actor.get_actor_location()+u.Vector(0,3,4)
    pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(cam.get_socket_location('None'),target))
    yield .7
    cmd('Shot filename=G36Foyer.png')
    yield .4
    u.log('G36 TEST pickup '+str(actor.get_actor_location()))
    finder = u.get_engine_subsystem(u.WidgetFinderSubsystem)
    finder.start_service()
    cmd('Input.+key Tab 1')
    yield .16
    cmd('Input.-key Tab')
    yield .5
    panels = finder.query(u.WidgetFinderQueryRequest(query='type(SVictoriaInventoryPanel)')).results
    assert panels, 'Equipment panel did not open'
    keys = u.get_engine_subsystem(u.WidgetExecutorSubsystem)
    reply = keys.press_key(u.WidgetExecutorPressKeyRequest(key='X',ref=panels[0].ref))
    u.log('G36 TEST equipment drop '+str(reply))
    yield 2
    assert not p.get_editor_property('PrimarySlot')
    pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(cam.get_socket_location('None'),target))
    yield .65
    cmd('Shot filename=G36Target.png')
    yield .3
    cmd('Input.+key F 1')
    yield .35
    cmd('Input.-key F')
    yield 3
    u.log('G36 TEST after F '+str((p.get_editor_property('PrimarySlot'),p.get_editor_property('SpawnedItem'))))
    if p.get_editor_property('PrimarySlot') and p.get_editor_property('EquippedWeapon')!=type(p.get_editor_property('EquippedWeapon')).PRIMARY:
        cmd('Input.+key One 1')
        yield .2
        cmd('Input.-key One')
        yield 2
    weapon = p.get_editor_property('SpawnedItem')
    assert weapon.get_class()==gun and str(weapon.name)=='HK G36K'
    mesh = weapon.get_editor_property('Item_Mesh')
    assert mesh.get_skeletal_mesh_asset()==sk and mesh.does_socket_exist('Muzzle')
    profile = weapon.get_component_by_class(u.VictoriaWeaponComponent)
    assert profile.profile==u.load_asset(ROOT+'DA_G36K') and profile.active.reload and profile.active.reload_empty
    assert weapon.get_editor_property('AmmoCount')==30 and abs(60/weapon.weapon_fire_rate-750)<.01
    pc.set_control_rotation(u.Rotator(0,2,29))
    yield .75
    cmd('Shot filename=G36Held.png')
    yield .4
    cmd('Input.+key RightMouseButton 1')
    yield 1.4
    scope = weapon.get_editor_property('ScopeRef').get_editor_property('Scope')
    assert scope.static_mesh==optic
    aim = cam.get_socket_transform('None').inverse_transform_location(scope.get_socket_location('OpticAimPoint'))
    u.log('G36 TEST aim '+str(aim)+' '+str(scope.get_socket_transform('None').make_relative(mesh.get_socket_transform('None'))))
    cmd('Shot filename=G36ADS.png')
    yield .6
    assert aim.x>0 and abs(aim.y)<.5 and abs(aim.z)<.5
    assert profile.displayed_rounds==30 and not profile.upper_sight
    for step,key,upper,fov in [('Dot','N',True,85),('Hip','Up',True,100),
                               ('Reaim','Down',True,85),('Lower','N',False,70)]:
        if key=='N':
            # Forced keys inject IE_Pressed every frame, unlike physical keys.
            cmd('Input.+key N 1')
            yield 0
            cmd('Input.-key N')
        else:
            cmd('Input.-key RightMouseButton' if key=='Up' else 'Input.+key RightMouseButton 1')
        yield 1.15
        pos = cam.get_socket_transform('None').inverse_transform_location(scope.get_socket_location('OpticAimPoint'))
        u.log('G36 TEST optic '+str((step,profile.upper_sight,cam.field_of_view,pos)))
        assert profile.upper_sight==upper and abs(cam.field_of_view-fov)<.2,step
        if key!='Up':
            height = profile.profile.upper_sight_height if upper else 0
            assert abs(pos.z+height)<.5 and abs(pos.y)<.5,pos
            cmd('Shot filename=G36Sight'+step+'.png')
            yield .6
    # Check the actual lens plane, not the kit hand-alignment socket.
    def lens_depth():
        lens = scope.get_socket_transform('None').transform_location(optic.get_bounds().origin)
        return cam.get_socket_transform('None').inverse_transform_location(lens).x
    assert lens_depth()>10
    weapon.call_method('BeginFire')
    depths = []
    deadline = u.GameplayStatics.get_time_seconds(w)+.44
    while u.GameplayStatics.get_time_seconds(w)<deadline:
        depths.append(lens_depth())
        if len(depths)==8:
            cmd('Shot filename=G36Recoil.png')
        yield 0
    weapon.call_method('StopFire')
    assert min(depths)>10.2,min(depths)
    u.log('G36 TEST minimum recoil lens depth '+str(min(depths)))
    yield .6
    cmd('Input.-key RightMouseButton')
    yield .65
    mode = type(weapon.fire_mode)
    assert weapon.fire_mode==mode.AUTO
    for single in [True,False]:
        weapon.call_method('ChangeFireMode')
        yield .3
        assert weapon.fire_mode==(mode.SINGLE if single else mode.AUTO)
        assert mesh.get_morph_target('SelectorSingle')==float(single)
        start = weapon.get_editor_property('AmmoCount')
        weapon.call_method('BeginFire')
        yield .55
        weapon.call_method('StopFire')
        yield .4
        shots = start-weapon.get_editor_property('AmmoCount')
        assert profile.displayed_rounds==start-shots
        assert shots==1 if single else 5<=shots<=9
        u.log('G36 TEST shots '+str((single,shots)))
    remaining = weapon.get_editor_property('AmmoCount')
    p.call_method('SpawnPickup')
    yield .6
    dropped, = u.GameplayStatics.get_all_actors_of_class(w,pickup)
    assert dropped.get_editor_property('Weapon').get_skeletal_mesh_asset()==sk
    assert dropped.get_editor_property('PickupOptic').static_mesh==optic
    dropped.call_method('Interface_Interact')
    yield 3
    weapon = p.get_editor_property('SpawnedItem')
    assert weapon.get_class()==gun and weapon.get_editor_property('AmmoCount')==remaining
    profile = weapon.get_component_by_class(u.VictoriaWeaponComponent)
    assert profile.displayed_rounds==remaining
    assert weapon.get_editor_property('ScopeRef').get_editor_property('Scope').static_mesh==optic
    u.log('G36 TEST recovered '+str(remaining))
    for empty in [False,True]:
        if empty:
            weapon.call_method('BeginFire')
            yield 3.1
            weapon.call_method('StopFire')
            yield .65
            assert weapon.get_editor_property('AmmoCount')==0
            assert profile.displayed_rounds==0
        yield from check_reload(w,p,weapon,empty)
        assert profile.displayed_rounds==30
        u.log('G36 TEST reload empty='+str(empty))
    u.log('G36 TEST PASS')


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


if '-VictoriaG36Test' not in u.SystemLibrary.get_command_line():
    raise RuntimeError('Use a dedicated editor with -VictoriaG36Test')
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
level = u.get_editor_subsystem(u.LevelEditorSubsystem)
steps = test()
resume = 0
done = False
handle = u.register_slate_post_tick_callback(tick)
