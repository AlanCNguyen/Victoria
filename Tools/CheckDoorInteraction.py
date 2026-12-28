"""Run in a dedicated Apartment editor with -DoorPIE and -ExecCmds="py .../CheckDoorInteraction.py"."""
import time
import traceback

import unreal as u


def wrist_in_grip(player,lever):
    wrist = player.mesh.get_socket_transform('hand_l')
    return wrist.make_relative(lever.get_socket_transform('None')).rotation.to_tuple()


def check_turn(player,lever,at_contact):
    # Less than two degrees of relative drift through the lever press.
    current = wrist_in_grip(player,lever)
    assert abs(sum(a*b for a,b in zip(current,at_contact)))>.99984,(at_contact,current)


def check_mirrored(door,p,pc,arms,cmd):
    # Move the hinge to the other jamb and flip the spindle on this PIE copy.
    parts = {c.get_name():c for c in door.get_components_by_class(u.SceneComponent)}
    hinge,leaf,lever = [parts[k] for k in ('Hinge','DoorMesh','HandlePivot')]
    base = leaf.get_socket_transform('None')
    hinge.set_world_location(base.transform_location(u.Vector(-10.5,57.8,-111)),False,True)
    leaf.set_world_location(base.translation,False,True)
    lever.set_relative_location(u.Vector(0,-47,-9),False,True)
    lever.set_relative_rotation(u.Rotator(180,0,0),False,True)
    for side in (1,-1):
        pos = base.transform_location(u.Vector(side*55,-30,-18))
        target = base.transform_location(u.Vector(side*9,-41,-9))
        p.set_actor_location(pos,False,True)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pos+u.Vector(0,0,67),target))
        yield .8
        door.interface_interact()
        yield .9
        assert arms.get_current_active_montage()
        contact = wrist_in_grip(p,lever)
        yield .34
        check_turn(p,lever,contact)
        grip = lever.get_socket_transform('None').transform_location(u.Vector(side*9,-6,0))
        assert grip.z<target.z-2.5,(target,grip)
        yield .08
        cmd('Shot filename=MirroredGrip'+('Front' if side>0 else 'Back')+'.png')
        yield 1.5
        yaw = hinge.get_editor_property('relative_rotation').yaw
        assert abs(yaw+side*10)<.1,(yaw,door.get_editor_property('bOpen'),hinge.get_world_location(),
                                    leaf.get_world_location(),p.get_actor_location())
        pos = leaf.get_socket_transform('None').transform_location(u.Vector(side*55,-30,-18))
        p.set_actor_location(pos,False,True)
        yield .5
        door.interface_interact()
        yield 2.5
        assert not door.get_editor_property('bOpen')
        u.log('DOOR MIRRORED PASS '+str(side))
    cmd('slomo 1')
    p.set_actor_location(u.Vector(555,65,94),False,True)
    pc.set_control_rotation(u.Rotator(0,-32,-90))
    yield .65
    cmd('Input.+key F 1')
    yield .14
    cmd('Input.-key F')
    yield 1.1
    assert door.get_editor_property('bOpen')
    pc.set_control_rotation(u.Rotator(0,-12,-90))
    cmd('Input.+key W 1')
    for _ in range(12):
        yield .25
        u.log('MIRROR WALK '+str((hinge.get_editor_property('relative_rotation').yaw,p.get_actor_location(),
            leaf.get_socket_transform('None').inverse_transform_location(p.get_actor_location()),p.get_last_movement_input_vector())))
        if p.get_actor_location().y<-55:
            break
    cmd('Input.-key W')
    assert p.get_actor_location().y<-50


def check_custom(door,p,pc,arms):
    # Replace only the PIE copy with a plain 5 x 100 x 220 cm slab. None of
    # these tests can rely on a DA_DoorHardware row for the leaf.
    parts = {c.get_name():c for c in door.get_components_by_class(u.SceneComponent)}
    leaf,pivot,handle,surface = [parts[k] for k in ('DoorMesh','HandlePivot','Handle','PushSurface')]
    leaf.set_static_mesh(u.load_asset('/Engine/BasicShapes/Cube'))
    leaf.set_relative_scale3d(u.Vector(.05,1,2.2))
    pivot.set_static_mesh(None)
    pivot.set_relative_location(u.Vector(0,35,0),False,True)
    handle.set_relative_location(u.Vector(160,0,0),False,True)
    surface.set_relative_location(u.Vector(90,24,12),False,True)
    kind = u.VictoriaDoorHandleType
    for mode,take,travel in [(kind.ROUND_KNOB,'Knob',50),(kind.PULL_BAR,'Bar',0),
                             (kind.PUSH_ONLY,'PushThrough',0),(kind.LEVER,'Push',32)]:
        # Editor property notifications would reconstruct this PIE actor.
        pivot.handle_type = mode
        target = surface if mode==kind.PUSH_ONLY else handle
        pos = leaf.get_socket_transform('None').transform_location(u.Vector(1080,32,-9))
        p.set_actor_location(pos,False,True)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pos+u.Vector(0,0,67),target.get_world_location()))
        yield .5
        u.log('RIG SETUP '+str((take,p.get_actor_location(),target.get_world_location(),leaf.static_mesh,
                               pivot.handle_type,arms.get_current_active_montage(),
                               u.VictoriaDoorLibrary.can_reach_door(arms,leaf))))
        door.interface_interact()
        yield .5
        assert arms.is_playing_slot_animation(u.load_asset('/Game/Player/Anim_Door'+take),'DefaultSlot'),take
        palm = (p.mesh.get_socket_location('middle_02_l')+p.mesh.get_socket_location('thumb_02_l'))*.5
        assert (palm-target.get_world_location()).length()<2.5,(take,palm,target.get_world_location())
        roll = abs(pivot.get_editor_property('relative_rotation').roll)
        assert (roll>travel*.4 if travel else roll<.1),(take,roll)
        yield .65
        assert door.get_editor_property('bOpen'),take
        assert abs(pivot.get_editor_property('relative_rotation').roll)<.1
        door.interface_interact()
        yield 1.15
        assert not door.get_editor_property('bOpen'),take
        u.log('DOOR CUSTOM PASS '+take)


def test():
    level.editor_request_begin_play()
    yield 5
    world = editor.get_game_world()
    p = u.GameplayStatics.get_player_character(world,0)
    pc = u.GameplayStatics.get_player_controller(world,0)
    arms = p.mesh.get_anim_instance().get_linked_anim_graph_instance_by_tag('upperbody')
    assert isinstance(arms,u.VictoriaDoorAnimInstance)
    doors = u.GameplayStatics.get_all_actors_of_class(world,u.load_class(None,'/Game/Blueprints/BP_Door.BP_Door_C'))
    cmd = lambda text:u.SystemLibrary.execute_console_command(world,text)
    now = lambda:u.GameplayStatics.get_time_seconds(world)
    if '-CustomDoorOnly' in u.SystemLibrary.get_command_line():
        yield from check_custom(next(d for d in doors if 'PrivacyBath' in str(d.get_editor_property('DoorAsset'))),p,pc,arms)
        return
    front_door = next(d for d in doors if 'ThreeB' in str(d.get_editor_property('DoorAsset')))
    if '-MirroredDoorOnly' in u.SystemLibrary.get_command_line():
        cmd('slomo 0.45')
        yield from check_mirrored(front_door,p,pc,arms,cmd)
        return
    parts = {c.get_name():c for c in front_door.get_components_by_class(u.SceneComponent)}
    for point,parent in [('HandlePivot','DoorMesh'),('Handle','HandlePivot'),('PushSurface','DoorMesh')]:
        u.log('DOOR ANCHOR '+str((point,parts[point].get_world_location(),parts[point].get_attach_parent())))
        assert parts[point].get_attach_parent()==parts[parent]
    # Within the kit's trace, outside physical reach: even a direct interface call must fail.
    far = u.Vector(499,146,94)
    p.set_actor_location(far,False,True)
    pc.set_control_rotation(u.Rotator(0,-26,-90))
    yield .6
    front_door.interface_interact()
    yield .75
    assert not arms.get_current_active_montage() and not front_door.get_editor_property('bOpen')
    p.set_actor_location(u.Vector(499,65,94),False,True)
    pc.set_control_rotation(u.Rotator(0,-46,-90))
    yield .6
    front_door.interface_interact()
    yield .25
    assert arms.get_current_active_montage()
    p.set_actor_location(far,False,True)
    yield .28
    assert abs(parts['HandlePivot'].get_editor_property('relative_rotation').roll)<.1
    yield .67
    assert not front_door.get_editor_property('bOpen')
    assert abs(parts['Hinge'].get_editor_property('relative_rotation').yaw)<.1
    u.log('DOOR REACH PASS')
    cmd('slomo 0.45')
    for name,side,distance,offset in [('ThreeB',1,62,0),('ThreeB',-1,53,-12),
                                      ('PrivacyBath',1,54,-8),('PrivacyBedroom',1,58,8)]:
        door = next(d for d in doors if name in str(d.get_editor_property('DoorAsset')))
        leaf = next(c for c in door.get_components_by_class(u.StaticMeshComponent) if c.get_name()=='DoorMesh')
        if name == 'ThreeB' and side < 0:
            # A barely positive residual from closing must not force a positive swing.
            leaf.get_attach_parent().set_relative_rotation(u.Rotator(0,0,.001),False,True)
        base = leaf.get_socket_transform('None')
        front = name=='ThreeB'
        local = u.Vector(side*(9 if front else 8),41 if front else (35 if name=='PrivacyBath' else 37),
                         -9 if front else -11)
        target = base.transform_location(local)
        pos = base.transform_location(u.Vector(side*distance,local.y+offset,-18))
        p.set_actor_location(pos,False,True)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pos+u.Vector(0,0,67),target))
        yield 1.2
        u.log('DOOR TEST '+str((name,side,p.get_actor_location(),target)))
        start = now()
        if front:
            cmd('Input.+key F 1')
        else:
            door.interface_interact()
        yield .3
        if front:
            cmd('Input.-key F')
        lever, = [c for c in door.get_components_by_class(u.StaticMeshComponent) if '_Lever' in str(c.static_mesh)]
        hinge = leaf.get_attach_parent()
        angle = lambda:hinge.get_editor_property('relative_rotation').yaw
        assert '_Leaf' in str(leaf.static_mesh)
        assert not lever.is_collision_enabled()
        motion = arms.get_current_active_montage()
        assert motion
        errors = []
        for frame in (12,15,17):
            while arms.montage_get_position(motion)*30 < frame and now()-start<.85:
                yield 0
            joint = lever.get_socket_transform('None').transform_location(u.Vector(local.x,-6 if front else -5,0))
            palm = (p.mesh.get_socket_location('middle_02_l')+p.mesh.get_socket_location('thumb_02_l'))*.5
            error = (palm-joint).length()
            errors.append(error)
            if frame==12:
                contact = wrist_in_grip(p,lever)
            else:
                check_turn(p,lever,contact)
            u.log('DOOR CONTACT '+str((frame,round(now()-start,3),round(error,2),joint,palm,
                                        lever.get_editor_property('relative_rotation'),door.get_editor_property('bOpen'))))
            if frame==17:
                cmd('Shot filename=Grip'+name+('Push' if side>0 else 'Pull')+'.png')
                assert joint.z<target.z-2
        while now()-start<1.65:
            yield 0
        assert door.get_editor_property('bOpen')
        assert abs(lever.get_editor_property('relative_rotation').roll)<.1
        assert max(errors)<2.5,errors
        assert abs(angle()-side*10)<.1,angle()
        if front and side>0:
            pc.set_control_rotation(u.Rotator(0,-20,-90))
            cmd('Input.+key W 1')
            start = now()
            while angle()<29 and now()-start<1.5:
                yield 0
            cmd('Input.-key W')
            u.log('DOOR PRESSURE '+str((angle(),p.get_actor_location())))
            assert 25<angle()<50
            push = u.load_asset('/Game/Player/Anim_DoorPushThrough')
            assert arms.is_playing_slot_animation(push,'DefaultSlot')
            yield .26
            cmd('Shot filename=DoorPushThrough.png')
            yield .35
            stopped = angle()
            yield 1.5
            assert abs(angle()-stopped)<.1
        close_side = 1
        ajar = leaf.get_socket_transform('None')
        pos = ajar.transform_location(u.Vector(close_side*61,local.y,-18))
        target = ajar.transform_location(u.Vector(abs(local.x),local.y,local.z))
        p.set_actor_location(pos,False,True)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pos+u.Vector(0,0,67),target))
        yield 1.2
        before = angle()
        start = now()
        if front:
            cmd('Input.+key F 1')
        else:
            door.interface_interact()
        yield .3
        if front:
            cmd('Input.-key F')
        take = 'ClosePull' if side==close_side else 'ClosePush'
        u.log('DOOR CLOSING '+str((name,take,before,p.get_actor_location(),target)))
        assert arms.is_playing_slot_animation(u.load_asset('/Game/Player/Anim_Door'+take),'DefaultSlot')
        while now()-start<.41:
            yield 0
        assert abs(angle()-before)<.1
        joint = lever.get_socket_transform('None').transform_location(u.Vector(abs(local.x),-6 if front else -5,0))
        palm = (p.mesh.get_socket_location('middle_02_l')+p.mesh.get_socket_location('thumb_02_l'))*.5
        u.log('DOOR CLOSE GRIP '+str((palm-joint).length()))
        assert (palm-joint).length()<2.5
        cmd('Shot filename=Door'+take+name+'.png')
        while now()-start<.63:
            yield 0
        assert abs(angle())<abs(before)
        p.set_actor_location(u.Vector(540,155,94),False,True)
        yield 2.4
        assert not door.get_editor_property('bOpen')
        assert (leaf.get_world_location()-base.translation).length()<.1
    yield from check_mirrored(front_door,p,pc,arms,cmd)
    yield 1.
    bath = next(d for d in doors if 'PrivacyBath' in str(d.get_editor_property('DoorAsset')))
    yield from check_custom(bath,p,pc,arms)
    u.log('DOOR TEST PASS')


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


if '-DoorPIE' not in u.SystemLibrary.get_command_line():
    raise RuntimeError('Use a dedicated editor with -DoorPIE')
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
level = u.get_editor_subsystem(u.LevelEditorSubsystem)
steps = test()
done = False
resume = 0
handle = u.register_slate_post_tick_callback(tick)
