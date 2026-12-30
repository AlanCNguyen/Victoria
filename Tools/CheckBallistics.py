"""Run with -BallisticsPIE in a dedicated Apartment editor. No assets saved."""
import time
import traceback

import unreal as u


def test():
    level.editor_request_begin_play()
    yield 5
    world = editor.get_game_world()
    game = u.GameplayStatics
    player = game.get_player_character(world, 0)
    pc = game.get_player_controller(world, 0)
    pc.set_ignore_look_input(True)
    gun = player.get_editor_property('SpawnedItem')
    u.log('BALLISTICS weapon ' + str(gun))
    doors = game.get_all_actors_of_class(world, u.load_class(None, '/Game/Blueprints/BP_Door.BP_Door_C'))

    def door(name):
        return next(d for d in doors if name in str(d.get_editor_property('DoorAsset')))

    def trace(start, end):
        return u.SystemLibrary.line_trace_single(world, start, end, u.TraceTypeQuery.ECC_CAMERA,
                                                False, [player, gun], u.DrawDebugTrace.NONE, True)

    def shoot(hit, melee=False):
        assert hit
        u.VictoriaBallistics.continue_shot(gun, hit, melee, False)

    front = door('ThreeB')
    player.set_actor_location(u.Vector(540, 155, 94), False, True)
    pc.set_control_rotation(u.Rotator(0, -6, -90))
    yield 1
    gun.call_method('BeginFire')
    yield .04
    gun.call_method('StopFire')
    yield .4
    assert front.get_component_by_class(u.VictoriaDoorDamage), 'kit trace hook'
    assert front.get_component_by_class(u.DynamicMeshComponent), 'entry door cut did not finish'
    # A real hole through both faces replaces the bullet marks.
    def covered(cut):
        mesh = cut.get_dynamic_mesh()
        transform = cut.get_socket_transform('None')
        points = [transform.transform_location(p)
                  for p in mesh.get_all_vertex_positions(False)[1].convert_vector_list_to_array()]
        triangles = [[points[j] for j in mesh.get_triangle_indices(i)[0].to_tuple()]
                     for i in mesh.get_all_triangle_i_ds()[1].convert_index_list_to_array()]

        def solid(x, z):
            for a, b, c in triangles:
                edges = [(q.x-p.x)*(z-p.z) - (q.z-p.z)*(x-p.x) for p, q in ((a,b), (b,c), (c,a))]
                if (min(edges) >= 0 or max(edges) <= 0) and abs(sum(edges)) > .00001:
                    return True
            return False
        return solid

    camera = game.get_player_camera_manager(world, 0)
    forward = camera.get_camera_rotation().get_forward_vector()
    aim = trace(camera.get_camera_location(), camera.get_camera_location() + forward * 600)
    point = aim.to_dict()['impact_point']
    solid = covered(front.get_component_by_class(u.DynamicMeshComponent))
    holes = [(dx, dz) for dx in range(-24, 25) for dz in range(-24, 25) if not solid(point.x+dx*.6, point.z+dz*.6)]
    assert holes, 'no opening through both faces near the live-fire shot'
    assert not [d for d in front.get_components_by_class(u.DecalComponent)
                if d.get_decal_material() and d.get_decal_material().get_name() == 'M_Impact_Decal'], 'smudge remains'
    assert front.get_component_by_class(u.DynamicMeshComponent).get_editor_property('custom_depth_stencil_value') == 6
    u.log('BALLISTICS live fire passed')

    if '-DoorBurst' in u.SystemLibrary.get_command_line():
        times, frames, burst = [], [], time.perf_counter()
        all_frames, previous = [], burst
        for i in range(24):
            x, z = 526 + 5*(i % 6), 145 + 6*(i // 6)
            hit = trace(u.Vector(x, 45, z), u.Vector(x, -30, z))
            assert hit and hit.to_dict()['hit_actor'] == front
            start = time.perf_counter()
            shoot(hit)
            times.append((time.perf_counter() - start)*1000)
            yield 0
            frames.append((time.perf_counter() - start)*1000)
            stop = time.perf_counter() + .06
            while True:
                now = time.perf_counter()
                all_frames.append((now - previous)*1000)
                previous = now
                if now >= stop:
                    break
                yield 0
        u.log('DOOR BURST 24 shots: call avg/max %.2f/%.2f ms, frame avg/max %.2f/%.2f ms' %
              (sum(times)/len(times), max(times), sum(frames)/len(frames), max(frames)))
        u.log('DOOR BURST including delayed updates: %d frames, avg/max %.2f/%.2f ms' %
              (len(all_frames), sum(all_frames)/len(all_frames), max(all_frames)))
        yield .25
        assert front.get_actor_enable_collision()
        assert front.get_component_by_class(u.DynamicMeshComponent).is_visible()

    bath = door('PrivacyBath')
    parts = {c.get_name(): c for c in bath.get_components_by_class(u.SceneComponent)}
    leaf = parts['DoorMesh']
    pins = [c for c in bath.get_components_by_class(u.StaticMeshComponent)
            if c.component_has_tag('VictoriaHinge') and 'Cylinder' in str(c.static_mesh)]
    assert len(pins) == 6
    closed = [pin.get_world_location() for pin in pins]
    normal = leaf.get_forward_vector()
    grip = parts['HandlePivot'].get_world_location()
    hit = trace(grip + normal*35, grip - normal*60)
    shoot(hit, True)
    assert not bath.get_component_by_class(u.VictoriaDoorDamage)
    shoot(hit)
    yield .45
    assert bath.get_editor_property('bOpen') and abs(parts['Hinge'].get_editor_property('relative_rotation').yaw) > 5, 'latch'
    straps = [c for c in bath.get_components_by_class(u.StaticMeshComponent)
              if c.component_has_tag('VictoriaHinge') and c.get_attach_parent()==leaf]
    assert len(straps)==3
    for angle in (-98, -45, 0, 45, 98, 90):
        parts['Hinge'].set_relative_rotation(u.Rotator(0,0,angle),False,True)
        assert all((pin.get_world_location()-pos).length()<.01 for pin,pos in zip(pins,closed)), 'pins moved'
        for strap in straps:
            joint = strap.get_world_location() - leaf.get_right_vector()*3.5
            assert any((pin.get_attach_parent().get_world_location()-joint).length()<.01
                       for pin in pins), ('disconnected hinge',angle,joint)
    # Aim from the side opposite the open panel, in the original frame coordinates.
    side = -1 if (leaf.get_world_location()-parts['Hinge'].get_world_location()).dot(normal)>0 else 1
    exposed = [pin for pin in pins if (pin.get_world_location()-pin.get_attach_parent().get_world_location()).dot(normal)*side>0]
    for pin in (max(exposed,key=lambda p:p.get_world_location().z), min(exposed,key=lambda p:p.get_world_location().z)):
        point = pin.get_world_location()
        hit = trace(point + normal*(side*30), point - normal*(side*30))
        assert hit and hit.to_dict()['hit_component']==pin, 'open door pin'
        shoot(hit)
        if point.z>leaf.get_world_location().z:
            assert bath.get_actor_enable_collision() and not pin.is_visible(), 'one hinge must hold'
    assert not bath.get_actor_enable_collision(), 'hinges'
    assert not bath.get_component_by_class(u.ChildActorComponent).get_editor_property('child_actor')
    u.log('BALLISTICS hardware passed')

    bedroom = door('PrivacyBedroom')
    for z in (145, 145, 150, 155, 160, 165):
        shoot(trace(u.Vector(242, 460, z), u.Vector(242, 540, z)))
        assert bedroom.get_actor_enable_collision(), 'panel'
    chips = [a for a in game.get_all_actors_of_class(world, u.StaticMeshActor)
             if 'SM_Apt_Chip' in str(a.static_mesh_component.static_mesh)
             and a.static_mesh_component.is_simulating_physics()
             and (a.get_actor_location() - u.Vector(242, 495, 155)).length() < 30]
    assert 0 < len(chips) <= 24, 'wood chips'
    yield .25
    cut = bedroom.get_component_by_class(u.DynamicMeshComponent)
    assert cut and cut.is_visible(), 'missing perforated panel'
    mesh = cut.get_dynamic_mesh()
    # Project the triangles onto the wall. A decal or a cut on one side only
    # would still leave a triangle across the shot line.
    transform = cut.get_socket_transform('None')
    points = [transform.transform_location(p)
              for p in mesh.get_all_vertex_positions(False)[1].convert_vector_list_to_array()]
    triangles = [mesh.get_triangle_indices(i)[0].to_tuple()
                 for i in mesh.get_all_triangle_i_ds()[1].convert_index_list_to_array()]

    def solid(x, z):
        for tri in triangles:
            a, b, c = [points[j] for j in tri]
            edges = [(q.x-p.x)*(z-p.z) - (q.z-p.z)*(x-p.x) for p, q in ((a,b), (b,c), (c,a))]
            if (min(edges) >= 0 or max(edges) <= 0) and abs(sum(edges)) > .00001:
                return True
        return False
    for z in range(145, 166, 5):
        assert not solid(242, z) and solid(245, z), ('through-hole', z)
    yield .5
    u.log('BALLISTICS panel passed')

    # A round through an existing hole is free; beside it, the wood still costs the round its strength.
    health_target = game.get_all_actors_of_class(world, u.VictoriaNPC)[0]
    health = health_target.get_component_by_class(u.VictoriaHealthComponent)
    home = health_target.get_actor_location()
    lose = []
    for x in (242, 256):
        health_target.set_actor_location(u.Vector(x, 560, 100), False, True)
        channel = u.CollisionChannel.ECC_CAMERA
        health_target.capsule_component.set_collision_response_to_channel(channel, u.CollisionResponseType.ECR_BLOCK)
        before = health.get_health()
        hit = trace(u.Vector(x, 460, 150), u.Vector(x, 620, 150))
        assert hit.to_dict()['hit_actor'] == bedroom, ('door probe', x, hit.to_dict()['hit_actor'])
        shoot(hit)
        lose.append(before - health.get_health())
    u.log('BALLISTICS through hole damage %.2f, through wood %.2f' % tuple(lose))
    assert lose[0] > lose[1] > 0, ('holes should pass freely', lose)
    health_target.set_actor_location(home, False, True)

    # Aim at the rendered pins from both sides, not at an interior proxy point.
    def at_pin(height, side):
        pin = next(p for p in pins if abs(p.get_world_location().z - height) < 1
                   and (p.get_world_location().y - 495)*side > 0)
        point = pin.get_world_location()
        hit = trace(point + u.Vector(0, side*40, 0), point - u.Vector(0, side*40, 0))
        assert hit and hit.to_dict()['hit_component'] == pin, ('missed pin', point)
        return hit

    pins = [c for c in bedroom.get_components_by_class(u.StaticMeshComponent)
            if c.component_has_tag('VictoriaHinge') and 'Cylinder' in str(c.static_mesh)]
    assert len(pins) == 6
    bedroom.set_editor_property('tags', ['Bulletproof'])
    shoot(at_pin(112, 1))
    assert all(p.is_visible() for p in pins)
    bedroom.set_editor_property('tags', [])
    shoot(at_pin(112, 1))
    assert bedroom.get_actor_enable_collision() and sum(p.is_visible() for p in pins) == 4
    assert any('M_Apt_Graphite' in str(c.get_material(0)) for c in bedroom.get_components_by_class(u.StaticMeshComponent)
               if c.component_has_tag('VictoriaHinge'))
    shoot(at_pin(201, -1))
    assert not bedroom.get_actor_enable_collision(), 'middle and upper rifle hits'
    u.log('BALLISTICS hinge seam and break feedback passed')
    resident = game.get_all_actors_of_class(world, u.VictoriaNPC)[0]
    # Probe above furniture so decorative collision cannot mask the partition.
    resident.set_actor_location(u.Vector(475, 660, 225), False, True)
    camera = u.CollisionChannel.ECC_CAMERA
    resident.capsule_component.set_collision_response_to_channel(camera, resident.mesh.get_collision_response_to_channel(camera))
    health = resident.get_component_by_class(u.VictoriaHealthComponent)
    initial = health.get_health()
    wall = trace(u.Vector(390, 660, 245), u.Vector(510, 660, 245))
    assert wall
    divider = next(a for a in game.get_all_actors_of_class(world, u.VictoriaDamageableWall)
                   if 'Divider' in str(a.static_mesh_component.static_mesh))
    divider.set_editor_property('tags', ['Bulletproof'])
    shoot(wall)
    assert health.get_health() == initial, 'solid cover'
    divider.set_editor_property('tags', [])
    shoot(wall)
    loss = initial - health.get_health()
    assert 0 < loss < 20, loss
    u.log('BALLISTICS reduced damage ' + str(loss))

    # The same neutral mesh must change behavior with its inherited finish.
    # Place a second layer between the divider and resident on this PIE copy.
    panel = next(c for c in front.get_components_by_class(u.StaticMeshComponent) if c.get_name() == 'DoorMesh')
    assert panel.set_static_mesh(u.load_asset('/Engine/BasicShapes/Cube'))
    panel.set_world_scale3d(u.Vector(.04, .6, .6))
    panel.set_world_rotation(u.Rotator(), False, True)
    panel.set_world_location(u.Vector(430, 660, 245), False, True)
    panel.create_dynamic_material_instance(0, u.load_asset('/Game/Apartment/M_Apt_Steel'))
    after_wall = health.get_health()
    shoot(wall)
    assert health.get_health() == after_wall, 'steel finish'
    panel.create_dynamic_material_instance(0, u.load_asset('/Game/Apartment/M_Apt_Glass'))
    shoot(wall)
    glass_loss = after_wall - health.get_health()
    assert 0 < glass_loss < loss, glass_loss
    # The divider is two 2 cm drywall faces (2 resistance plus 2 exit each), then 4 cm of glass.
    assert abs(glass_loss - 20*(38-8-3.4)/38) < .1, ('glass should not use wood fallback', glass_loss)
    u.log('BALLISTICS inherited finish + two layers passed')

    prop = next(a for a in game.get_all_actors_of_class(world, u.VictoriaLooseProp)
                if a.get_editor_property('fragment_mesh') and a.get_editor_property('durability') <= 25)
    assert prop.get_editor_property('body').is_simulating_physics()
    prop.set_actor_location(u.Vector(350, 660, 230), False, True)
    hit = trace(u.Vector(320, 660, 230), u.Vector(380, 660, 230))
    assert hit and hit.to_dict()['hit_actor'] == prop
    shoot(hit)
    yield .3
    assert not u.SystemLibrary.is_valid(prop), 'fragile prop'
    u.log('BALLISTICS physics and fracture passed')
    u.log('BALLISTICS TEST PASS')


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


if '-BallisticsPIE' not in u.SystemLibrary.get_command_line():
    raise RuntimeError('Use a dedicated editor with -BallisticsPIE')
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
level = u.get_editor_subsystem(u.LevelEditorSubsystem)
steps = test()
done = False
resume = 0
handle = u.register_slate_post_tick_callback(tick)
