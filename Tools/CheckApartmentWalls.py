"""Run in a dedicated Apartment editor with -ApartmentWallsPIE. Nothing is saved."""
import time
import traceback

import unreal as u


editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
level = u.get_editor_subsystem(u.LevelEditorSubsystem)


def test():
    assert '-ApartmentWallsPIE' in u.SystemLibrary.get_command_line(), 'Use a dedicated editor'
    # A health target for the see-through checks, parked out of the way until needed. Never saved.
    target = u.load_class(None, '/Game/Env/WallDamage/Blueprints/BP_WallDamage_Target.BP_WallDamage_Target_C')
    dummy = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(target, u.Vector(0, 0, -3000))
    body = dummy.static_mesh_component
    body.set_mobility(u.ComponentMobility.MOVABLE)
    body.set_static_mesh(u.load_asset('/Engine/BasicShapes/Cube'))
    body.set_collision_profile_name('BlockAll')
    dummy.set_actor_scale3d(u.Vector(.1, .4, .4))
    dummy.set_editor_property('tags', ['AptTarget'])
    level.editor_request_begin_play()
    yield 5
    world = editor.get_game_world()
    game = u.GameplayStatics
    player = game.get_player_character(world, 0)
    pc = game.get_player_controller(world, 0)
    gun = player.get_editor_property('SpawnedItem')
    walls = game.get_all_actors_with_tag(world, 'ApartmentDamageWall')
    assert len(walls) == 28, len(walls)
    door = u.load_class(None, '/Game/Blueprints/BP_Door.BP_Door_C')
    ignore = [player, gun] + list(game.get_all_actors_of_class(world, door))

    def trace(a, b, extra=()):
        return u.SystemLibrary.line_trace_single(world, a, b, u.TraceTypeQuery.ECC_CAMERA, False,
                                                 ignore + list(extra), u.DrawDebugTrace.NONE, True)

    # With room for only four editable layers, every partition must still take and keep its holes.
    settings = u.load_asset('/Game/Gameplay/Surfaces/DA_Ballistics')
    budget = settings.get_editor_property('wall')
    slots = budget.get_editor_property('max_modified_layers')
    try:
        budget.set_editor_property('max_modified_layers', 4)
        settings.set_editor_property('wall', budget)
        yield from persistence(trace, gun, [w for w in walls
                                          if 'Column' not in str(w.static_mesh_component.static_mesh.get_name())])
    finally:
        budget.set_editor_property('max_modified_layers', slots)
        settings.set_editor_property('wall', budget)
    for wall in walls:
        wall.wall_damage.reset_damage()
    yield .5

    # Every partition must take a hole on both faces. Aim above the furniture.
    checked = []
    for wall in sorted(walls, key=lambda a: a.get_name()):
        mesh, backing, damage = wall.static_mesh_component, wall.backing, wall.wall_damage
        label = str(mesh.static_mesh.get_name())
        forward = wall.get_actor_forward_vector()
        depth = backing.get_editor_property('relative_location').x
        center = wall.get_actor_location() + forward * (depth / 2)
        _, extent, _ = u.SystemLibrary.get_component_bounds(mesh)
        header = extent.z < 100
        side = wall.get_actor_right_vector() * (0 if max(extent.x, extent.y) < 30 else 14)
        point = u.Vector(center.x + side.x, center.y + side.y, center.z if header else 225)
        # Columns can back onto the outer shell, so shoot from whichever face is open.
        for direction, near, far in ((forward, mesh, backing), (forward * -1, backing, mesh)):
            hit = trace(point - direction * (depth / 2 + 30), point + direction * (depth / 2 + 30))
            if hit and hit.to_dict()['hit_component'] == near:
                break
        else:
            u.log_warning('APT WALLS unshootable %s at %s' % (label, point))
            continue
        u.VictoriaBallistics.continue_shot(gun, hit, False, False)
        for _ in range(100):
            if not damage.has_pending_work():
                break
            yield .02
        entry = hit.to_dict()['impact_point']
        for layer, start in ((near, entry), (far, entry + direction * depth)):
            assert damage.get_work_stats(layer).grid_cells > 0, (label, 'not on the grid backend')
            assert damage.trace_opening(layer, start, direction, start + direction * 30) is not None, (label, 'no hole')
        assert mesh.get_collision_response_to_channel(u.CollisionChannel.ECC_PAWN) == u.CollisionResponseType.ECR_BLOCK
        checked.append(label)
        damage.reset_damage()
    u.log('APT WALLS %d of %d assemblies cut on both faces' % (len(checked), len(walls)))
    assert len(checked) == len(walls), 'some assemblies were not verified'

    # A cluster on the bedroom/living room divider, viewed from the living room side.
    divider = next(w for w in walls if 'Divider' in w.static_mesh_component.static_mesh.get_name())
    # Put the cluster where the living room side of the divider is clear of furniture.
    x = divider.get_actor_location().x
    face = divider.static_mesh_component

    def clear(y, z):
        hit = trace(u.Vector(x + 100, y, z), u.Vector(x - 60, y, z))
        return hit and hit.to_dict()['hit_component'] in (face, divider.backing)

    spot = next(((y, z) for z in (170, 150, 200, 230) for y in range(530, 780, 20)
                 if all(clear(y + i % 6 * 15, z + i // 6 * 17) for i in range(24))), None)
    assert spot, 'no clear stretch of divider'
    u.log('APT WALLS cluster at y=%d z=%d' % spot)
    player.set_actor_location(u.Vector(x + 150, spot[0] + 40, 100), False, True)
    yield .5
    camera = game.get_player_camera_manager(world, 0).get_camera_location()
    pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera, u.Vector(x, spot[0] + 40, spot[1] + 25)))
    yield 1
    u.SystemLibrary.execute_console_command(world, 'Shot filename=AptWallsIntact.png')
    # A round too weak to get through must leave the panel able to take grid holes later.
    divider.wall_damage.reset_damage()
    weak = trace(u.Vector(x + 100, spot[0], spot[1]), u.Vector(x - 60, spot[0], spot[1]))
    rifle = u.load_asset('/Game/Gameplay/Surfaces/DA_Ballistics')
    shot = rifle.get_editor_property('rifle')
    strength = shot.get_editor_property('budget')
    try:
        shot.set_editor_property('budget', .5)
        rifle.set_editor_property('rifle', shot)
        u.VictoriaBallistics.continue_shot(gun, weak, False, False)
    finally:
        shot.set_editor_property('budget', strength)
        rifle.set_editor_property('rifle', shot)
    yield .5
    yield .5

    for i in range(24):
        y, z = spot[0] + i % 6 * 15, spot[1] + i // 6 * 17
        hit = trace(u.Vector(x + 100, y, z), u.Vector(x - 60, y, z))
        if hit:
            u.VictoriaBallistics.continue_shot(gun, hit, False, False)
        yield .1
    yield 3
    for layer in (divider.static_mesh_component, divider.backing):
        stats = divider.wall_damage.get_work_stats(layer)
        assert stats.grid_cells > 0 and not stats.boolean_operations, 'a weak round locked the panel out of the grid'
    u.SystemLibrary.execute_console_command(world, 'Shot filename=AptWallsDamaged.png')
    yield .5
    yield from devices(world, player, pc, gun, trace)
    yield from clutter(world, player, pc, gun, trace)
    yield from marks(world, player, pc, gun, trace)
    u.log('APT WALLS PASS')


def clutter(world, player, pc, gun, trace):
    """A shot removes one item from merged clutter and breaks a loose can; the rest stays."""
    game = u.GameplayStatics
    scenery = {a.get_actor_label(): a for a in game.get_all_actors_with_tag(world, 'VictoriaClutter')}
    assert len(scenery) == 10, sorted(scenery)

    def triangles(actor):
        return sum(c.get_dynamic_mesh().get_triangle_count()
                   for c in actor.get_components_by_class(u.DynamicMeshComponent))

    broken = []
    for name in ('DinnerParty', 'CoffeeMess', 'PCMeal', 'HotBirdDinner'):
        actor = scenery[name]
        mesh = actor.get_component_by_class(u.StaticMeshComponent)
        total = mesh.static_mesh.get_num_triangles(0)
        center, extent, _ = u.SystemLibrary.get_component_bounds(mesh)
        for dx, dy in ((0, 0), (.5, .5), (-.5, -.5), (.5, -.5), (-.5, .5), (.25, 0), (0, .25), (-.7, 0), (.7, 0)):
            top = center + u.Vector(extent.x * dx, extent.y * dy, extent.z + 40)
            hit = trace(top, top - u.Vector(0, 0, 140))
            if not hit:
                continue
            u.VictoriaBallistics.continue_shot(gun, hit, False, False)
            left = triangles(actor)
            if 0 < left < total:
                assert not mesh.is_visible()
                u.log('APT WALLS clutter %s removed %d of %d triangles' % (name, total - left, total))
                broken.append(name)
                break
    assert len(broken) >= 3, broken
    can = next(p for p in game.get_all_actors_of_class(world, u.VictoriaLooseProp)
               if 'food_can' in p.get_component_by_class(u.StaticMeshComponent).static_mesh.get_name())
    can.set_actor_location(u.Vector(700, 620, 220), False, True)
    at = can.get_actor_location()
    hit = trace(at + u.Vector(0, -60, 0), at + u.Vector(0, 60, 0))
    assert hit and hit.to_dict()['hit_actor'] == can
    u.VictoriaBallistics.continue_shot(gun, hit, False, False)
    yield .5
    assert can.get_editor_property('hidden'), 'loose can did not break'
    u.log('APT WALLS clutter items removed and loose can broke')


def persistence(trace, gun, walls):
    def aim(wall, shift):
        mesh = wall.static_mesh_component
        forward = wall.get_actor_forward_vector()
        center = wall.get_actor_location() + forward * 6
        _, extent, _ = u.SystemLibrary.get_component_bounds(mesh)
        wide = max(extent.x, extent.y)
        side = wall.get_actor_right_vector() * (0 if wide < 30 else 14 + shift)
        point = u.Vector(center.x + side.x, center.y + side.y, center.z if extent.z < 100 else 225)
        return point, forward

    def shoot(wall, shift):
        point, forward = aim(wall, shift)
        hit = trace(point - forward * 40, point + forward * 40)
        assert hit and hit.to_dict()['hit_component'] == wall.static_mesh_component, wall.get_name()
        u.VictoriaBallistics.continue_shot(gun, hit, False, False)

    def is_open(wall, layer, shift):
        point, forward = aim(wall, shift)
        start = point - forward * (7 if layer == wall.static_mesh_component else -5)
        return wall.wall_damage.trace_opening(layer, start, forward, start + forward * 30) is not None

    def drain():
        for _ in range(300):
            if not any(w.wall_damage.has_pending_work() for w in walls):
                return
            yield .02

    for wall in walls:
        shoot(wall, 0)
        yield from drain()
    layers = [(w, c) for w in walls for c in (w.static_mesh_component, w.backing)]
    frozen = [(w, c) for w, c in layers if w.wall_damage.get_work_stats(c).get_editor_property("frozen")]
    assert len(frozen) >= len(layers) - 4, ('old layers were not frozen', len(frozen))
    for wall, layer in layers:
        assert is_open(wall, layer, 0), ('hole lost', wall.get_name())
        assert wall.wall_damage.get_damage_visuals(layer) and not layer.is_visible(), 'damaged visual lost'
    u.log('APT WALLS %d layers took holes with 4 slots, %d frozen, all still open' % (len(layers), len(frozen)))

    # A frozen wall wakes on the next hit, keeping the old hole and adding the new one.
    wall = next(w for w in walls if 'Divider' in w.static_mesh_component.static_mesh.get_name())
    mesh = wall.static_mesh_component
    before = wall.wall_damage.get_work_stats(mesh)
    assert before.get_editor_property("frozen")
    shoot(wall, 25)
    yield from drain()
    after = wall.wall_damage.get_work_stats(mesh)
    assert not after.get_editor_property("frozen") and not after.failed_jobs and after.removed_cells > before.removed_cells
    assert is_open(wall, mesh, 0) and is_open(wall, mesh, 25), 'woken wall lost a hole'
    assert after.built_tiles - before.built_tiles <= 4, ('waking rebuilt the whole panel', after.built_tiles - before.built_tiles)
    u.log('APT WALLS frozen wall woke with both holes, rebuilding %d tiles' % (after.built_tiles - before.built_tiles))


def marks(world, player, pc, gun, trace):
    """Posters, ceramics, furniture and appliances each take a mark on their visible surface."""
    game = u.GameplayStatics
    actors = {}
    for actor in game.get_all_actors_of_class(world, u.Actor):
        actors[actor.get_actor_label()] = actor

    def marks_on(actor):
        return [c for c in actor.get_components_by_class(u.DynamicMeshComponent) if c.component_has_tag('VictoriaHitMark')]

    def shoot(name):
        actor = actors[name]
        mesh = actor.get_component_by_class(u.StaticMeshComponent)
        center, extent, _ = u.SystemLibrary.get_component_bounds(mesh)
        axes = sorted(range(3), key=lambda i: extent.to_tuple()[i])
        before = len(marks_on(actor))
        for axis in axes:
            for sign in (1, -1):
                for du, dv in ((0, 0), (.4, .4), (-.4, -.4), (.4, -.4), (-.4, .4)):
                    offset = [0., 0., 0.]
                    others = [i for i in range(3) if i != axis]
                    offset[others[0]], offset[others[1]] = extent.to_tuple()[others[0]] * du, extent.to_tuple()[others[1]] * dv
                    aim = center + u.Vector(*offset)
                    step = [0., 0., 0.]
                    step[axis] = sign * (extent.to_tuple()[axis] + 25)
                    hit = trace(aim + u.Vector(*step), aim - u.Vector(*step))
                    if not hit:
                        continue
                    u.VictoriaBallistics.continue_shot(gun, hit, False, False)
                    if len(marks_on(actor)) > before:
                        return marks_on(actor)[-1]
        return None

    names = ['StarCat', 'CatPrint', 'Pilot', 'NightPrint', 'EntryVase', 'KitchenChair', 'PackingCases',
             'CometVinyl', 'Kettle', 'SwivelChair', 'WasherDryer']
    missed = []
    for name in names:
        mark = shoot(name)
        if not mark:
            missed.append(name)
            continue
        assert mark.get_collision_enabled() == u.CollisionEnabled.NO_COLLISION
        assert mark.get_attach_parent() == actors[name].get_component_by_class(u.StaticMeshComponent)
        u.log('APT WALLS mark on %s rim=%s' % (name, mark.get_material(0).get_name()))
    assert not missed, ('no visible mark', missed)
    for name in ('StarCat', 'CatPrint', 'Pilot', 'NightPrint'):
        mesh = actors[name].get_component_by_class(u.StaticMeshComponent)
        assert mesh.get_collision_enabled() == u.CollisionEnabled.NO_COLLISION, (name, 'collision not restored')

    yield .3
    decal = 'M_Impact_Decal'
    for name in names:
        assert not [d for d in actors[name].get_components_by_class(u.DecalComponent)
                    if d.get_decal_material() and d.get_decal_material().get_name() == decal], (name, 'smudge remains')

    settings = u.load_asset('/Game/Gameplay/Surfaces/DA_Ballistics')
    saved = settings.get_editor_property('max_hit_marks')
    try:
        settings.set_editor_property('max_hit_marks', 6)
        for name in names:
            shoot(name)
        yield .2
        total = sum(len(marks_on(a)) for a in actors.values())
        assert total <= 6, ('mark budget', total)
    finally:
        settings.set_editor_property('max_hit_marks', saved)
    u.log('APT WALLS marks: %d objects, budget and smudge removal passed' % len(names))

    # Each shot looks for visible surfaces across the whole loaded level; record what that costs.
    calls = []
    hit = trace(u.Vector(600, 450, 200), u.Vector(30, 450, 200))
    assert hit
    for _ in range(100):
        started = time.perf_counter()
        u.VictoriaBallistics.continue_shot(gun, hit, False, False)
        calls.append((time.perf_counter() - started) * 1000)
    u.log('APT WALLS 100 shots call avg/max %.3f/%.3f ms' % (sum(calls) / len(calls), max(calls)))

    # Capture a poster with a few hits.
    poster = actors['StarCat']
    center, extent, _ = u.SystemLibrary.get_component_bounds(poster.get_component_by_class(u.StaticMeshComponent))
    flat = 0 if extent.x < extent.y else 1
    out = u.Vector(1, 0, 0) if flat == 0 else u.Vector(0, 1, 0)
    across = u.Vector(0, 1, 0) if flat == 0 else u.Vector(1, 0, 0)
    probe = shoot('StarCat')
    bounds = u.SystemLibrary.get_component_bounds(probe)[0]
    side = 1 if (bounds - center).dot(out) >= 0 else -1
    for du, dv in ((-.5, .4), (.3, .1), (0, -.4), (.5, .5)):
        aim = center + across * ((extent.y if flat == 0 else extent.x) * du) + u.Vector(0, 0, extent.z * dv)
        hit = trace(aim + out * (side * 40), aim - out * (side * 40))
        if hit:
            u.VictoriaBallistics.continue_shot(gun, hit, False, False)
    player.set_actor_location(u.Vector(center.x, center.y, 100) + out * (side * 110), False, True)
    yield .6
    camera = game.get_player_camera_manager(world, 0).get_camera_location()
    pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera, center + u.Vector(0, 0, 8)))
    yield 1.2
    u.SystemLibrary.execute_console_command(world, 'Shot filename=AptPoster.png')
    yield .5


def devices(world, player, pc, gun, trace):
    """Shoot each screen from the front, then check that rounds carry on behind it and that loose items pass."""
    game = u.GameplayStatics
    found = game.get_all_actors_of_class(world, u.VictoriaElectronics)
    assert len(found) == 3, len(found)
    for device in found:
        mesh = device.static_mesh_component
        name = str(mesh.static_mesh.get_name())
        transform = mesh.get_world_transform()
        normal = transform.transform_direction(device.get_editor_property('screen_normal'))
        center = transform.transform_location(device.get_editor_property('screen_center'))
        half = device.get_editor_property('screen_half_size')
        side = u.Vector(0, 0, 1).cross(normal)
        hit = None
        for du, dv in ((.3, .3), (-.3, .3), (.3, -.3), (-.3, -.3), (0, .5), (0, 0)):
            aim = center + side * (half.x * du) + u.Vector(0, 0, half.y * dv)
            candidate = trace(aim + normal * 6, aim - normal * 80)
            if candidate and candidate.to_dict()['hit_component'] == mesh:
                hit = candidate
                break
        assert hit, (name, 'screen cannot be hit')
        u.VictoriaBallistics.continue_shot(gun, hit, False, False)
        assert device.cracks == 1 and not device.destroyed, (name, device.cracks)
        assert str(mesh.get_material(device.get_editor_property('powered_slots')[0]).get_name()) == 'M_Apt_Tar'
        assert game.get_all_actors_with_tag(world, 'VictoriaGlassShard'), 'no glass'
        for _ in range(2):
            u.VictoriaBallistics.continue_shot(gun, hit, False, False)
        assert device.destroyed and device.cracks > 5, (name, 'not destroyed', device.cracks)
        u.log('APT WALLS %s cracked then destroyed, cracks=%d' % (name, device.cracks))

    # A round through the television must reach what stands behind it.
    tv = next(d for d in found if 'Media' in d.static_mesh_component.static_mesh.get_name())
    divider_and_walls = list(game.get_all_actors_with_tag(world, 'ApartmentDamageWall'))
    hit = trace(u.Vector(470, 640, 150), u.Vector(300, 640, 150), divider_and_walls)
    assert hit and hit.to_dict()['hit_actor'] == tv
    dummy = game.get_all_actors_with_tag(world, 'AptTarget')[0]
    dummy.set_actor_location(u.Vector(380, 640, 150), False, True)
    health = dummy.get_component_by_class(u.VictoriaHealthComponent)
    before = health.get_health()
    # Just behind the divider, clear of the collector cabinet on the bedroom side.
    dummy.set_actor_location(u.Vector(395, 565, 150), False, True)
    probe = trace(u.Vector(470, 565, 150), u.Vector(300, 565, 150))
    assert probe and probe.to_dict()['hit_actor'] == tv
    u.VictoriaBallistics.continue_shot(gun, probe, False, False)
    assert health.get_health() < before, 'the television stopped the round'
    u.log('APT WALLS round passed through the television, damage %.1f' % (before - health.get_health()))

    # A loose item must not end the shot either.
    prop = next(p for p in game.get_all_actors_of_class(world, u.VictoriaLooseProp)
                if 'trashbag' in p.get_component_by_class(u.StaticMeshComponent).static_mesh.get_name())
    # Lift it into clear air so no furniture or wall shares the test line.
    at = u.Vector(700, 620, 220)
    prop.set_actor_location(at, False, True)
    start, end = at + u.Vector(0, -70, 0), at + u.Vector(0, 70, 0)
    dummy.set_actor_rotation(u.Rotator(roll=0, pitch=0, yaw=90), True)
    dummy.set_actor_location(at + u.Vector(0, 48, 0), False, True)
    first = trace(start, end)
    assert first and first.to_dict()['hit_actor'] == prop, ('prop probe', first and first.to_dict()['hit_actor'])
    before = health.get_health()
    u.VictoriaBallistics.continue_shot(gun, first, False, False)
    assert health.get_health() < before, 'the loose item stopped the round'
    u.log('APT WALLS round passed through a loose item')

    # Leave a screen capture of a freshly cracked monitor.
    monitor = next(d for d in found if 'Orbit' in d.static_mesh_component.static_mesh.get_name())
    at = monitor.get_actor_location()
    player.set_actor_location(u.Vector(at.x, at.y - 85, 100), False, True)
    yield .5
    camera = game.get_player_camera_manager(world, 0).get_camera_location()
    pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera, at + u.Vector(14, 0, 6)))
    yield .8
    u.SystemLibrary.execute_console_command(world, 'Shot filename=AptElectronics.png')
    yield .5
    player.set_actor_location(u.Vector(590, 621, 100), False, True)
    yield 1
    camera = game.get_player_camera_manager(world, 0).get_camera_location()
    pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera, u.Vector(428, 660, 135)))
    yield 1.5
    u.SystemLibrary.execute_console_command(world, 'Shot filename=AptTelevision.png')
    yield .5


def tick(dt):
    global done, resume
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


steps = test()
done = False
resume = 0
handle = u.register_slate_post_tick_callback(tick)
