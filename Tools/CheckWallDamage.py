import math
import time
import traceback

import unreal as u


def missing_area(visual, y0, z0, half=6., step=.25):
    """Square centimetres of a wall's front face that are gone around (y0, z0)."""
    mesh, transform = visual.get_dynamic_mesh(), visual.get_socket_transform('None')
    points = [transform.transform_location(p)
              for p in mesh.get_all_vertex_positions(False)[1].convert_vector_list_to_array()]
    front = min(p.x for p in points)
    faces = []
    for index in mesh.get_all_triangle_i_ds()[1].convert_index_list_to_array():
        face = [points[j] for j in mesh.get_triangle_indices(index)[0].to_tuple()]
        if all(abs(p.x - front) < .01 for p in face) and \
                max(p.y for p in face) > y0 - half and min(p.y for p in face) < y0 + half and \
                max(p.z for p in face) > z0 - half and min(p.z for p in face) < z0 + half:
            faces.append(face)

    def covered(y, z):
        for a, b, c in faces:
            edges = [(q.y-p.y)*(z-p.z) - (q.z-p.z)*(y-p.y) for p, q in ((a,b), (b,c), (c,a))]
            if (min(edges) >= 0 or max(edges) <= 0) and abs(sum(edges)) > .00001:
                return True
        return False
    count = int(2 * half / step)
    return step * step * sum(not covered(y0 - half + (i + .5) * step, z0 - half + (j + .5) * step)
                             for i in range(count) for j in range(count))


def cluster_growth(walls, shoot_at, gun):
    """Timber splinters, concrete craters and a future penetrating round all tear out more beside damage."""
    table = u.load_asset('/Game/Gameplay/Surfaces/DA_SurfaceProperties')

    def measure(tag, y, offset):
        wall = next(a for a in walls if a.actor_has_tag(tag))
        component, damage = wall.static_mesh_component, wall.wall_damage

        def fire(dy):
            result = shoot_at(u.Vector(0, y + dy, 155), u.Vector(1000, y + dy, 155))
            assert result and result.to_dict()['hit_component'] == component, (tag, dy)
            u.VictoriaBallistics.continue_shot(gun, result, False, False)

        areas = []
        for shots in ((0,), (offset,), (30,)):
            for dy in shots:
                fire(dy)
            yield 1.5
            assert not damage.has_pending_work(), tag
            visual = damage.get_damage_visual(component)
            areas.append((missing_area(visual, y + offset / 2, 155, 8), missing_area(visual, y + 30, 155, 6)))
        lone = areas[0][0]
        beside = areas[1][0] - lone
        distant = areas[2][1] - areas[1][1]
        u.log('WALL CLUSTER %s area cm2 lone=%.2f beside=%.2f distant=%.2f' % (tag, lone, beside, distant))
        assert lone > 0 and beside > lone * 1.3, (tag, 'a clustered hit did not grow', lone, beside)
        assert distant < lone * 1.4, (tag, 'a distant hit grew', lone, distant)
        damage.reset_damage()
        yield .3

    yield from measure('WallDamageTimber', -500, 3.5)
    yield from measure('WallDamageHardCover', 500, 2.6)
    # Stand in for a future armour-piercing round: give concrete a finite resistance for this check only.
    hard = next(a for a in walls if a.actor_has_tag('WallDamageHardCover'))
    piercing = table.get_editor_property('resistance')
    keys = [k for k in piercing.keys() if '17' in str(k)]
    assert len(keys) == 1, list(piercing.keys())
    original = float(piercing[keys[0]])
    assert original == 0, 'concrete is expected to stop current rounds'

    def resist(value):
        entries = table.get_editor_property('resistance')
        entries[keys[0]] = value
        table.set_editor_property('resistance', entries)
    try:
        resist(1.)
        yield from measure('WallDamageHardCover', 500, 2.6)
        u.VictoriaBallistics.continue_shot(gun, shoot_at(u.Vector(0, 500, 155), u.Vector(1000, 500, 155)), False, False)
        yield 1.5
        assert hard.wall_damage.get_opening_count(hard.static_mesh_component) == 1, 'no through-hole in concrete'
        assert hard.wall_damage.trace_opening(hard.static_mesh_component, u.Vector(390, 500, 155),
                                              u.Vector(1, 0, 0), u.Vector(1000, 500, 155)) is not None
        u.log('WALL CLUSTER penetrating round opens concrete')
    finally:
        resist(original)
        hard.wall_damage.reset_damage()


def test():
    global capture_frames
    assert hasattr(u, 'VictoriaWallDamage'), 'Missing shared wall-damage implementation'
    budget = u.load_asset('/Game/Gameplay/Surfaces/DA_Ballistics').get_editor_property('wall')
    u.log('WALL BUDGET regions=%d triangles=%d layers=%d' % (budget.get_editor_property('max_cuts_per_layer'),
          budget.get_editor_property('max_result_triangles'), budget.get_editor_property('max_modified_layers')))
    level.editor_request_begin_play()
    yield 4
    world = editor.get_game_world()
    game = u.GameplayStatics
    player = game.get_player_character(world, 0)
    gun = player.get_editor_property('SpawnedItem')
    walls = game.get_all_actors_of_class(world, u.VictoriaDamageableWall)
    wall = next(a for a in walls if a.actor_has_tag('WallDamageSample'))
    mesh = wall.static_mesh_component
    damage = wall.get_component_by_class(u.VictoriaWallDamage)
    backing = wall.backing
    target = game.get_all_actors_with_tag(world, 'WallDamageTarget')[0]
    target.set_actor_enable_collision(False)
    start, end = u.Vector(0, 0, 155), u.Vector(1000, 0, 155)

    def hit(a=start, b=end):
        return u.SystemLibrary.line_trace_single(world, a, b, u.TraceTypeQuery.ECC_CAMERA,
                                                False, [player, gun], u.DrawDebugTrace.NONE, True)

    def shoot(a=start, b=end, shotgun=False, expected=None):
        result = hit(a, b)
        assert result and result.to_dict()['hit_component'] == (expected or mesh)
        u.VictoriaBallistics.continue_shot(gun, result, False, shotgun)
        return result

    gun.call_method('BeginFire')
    yield .25
    gun.call_method('StopFire')
    yield 1
    assert damage.get_opening_count(mesh) > 0, 'live weapon hook did not damage the wall'
    damage.reset_damage()
    yield from cluster_growth(walls, shoot_at=hit, gun=gun)

    assert mesh.get_collision_response_to_channel(u.CollisionChannel.ECC_PAWN) == u.CollisionResponseType.ECR_BLOCK
    assert mesh.get_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY) == u.CollisionResponseType.ECR_BLOCK
    assert damage.get_opening_count(mesh) == 0
    shoot()
    yield .05
    chips = game.get_all_actors_with_tag(world, 'VictoriaWallChip')
    assert chips and all(c.static_mesh_component.is_simulating_physics() for c in chips), 'missing physics fragments'
    assert all(c.get_editor_property('root_component').get_collision_enabled() == u.CollisionEnabled.PHYSICS_ONLY for c in chips)
    yield 2
    assert damage.get_opening_count(mesh) == 1, 'front face has no completed opening'
    assert damage.get_opening_count(backing) == 1, 'backing must be processed independently'
    assert damage.trace_opening(mesh, u.Vector(399, 0, 155), u.Vector(1, 0, 0), end) is not None
    assert damage.trace_opening(mesh, u.Vector(399, 5, 155), u.Vector(1, 0, 0), end) is None
    assert damage.get_damage_visual(mesh) and not mesh.is_visible()
    assert damage.get_damage_visual(mesh).get_collision_enabled() == u.CollisionEnabled.NO_COLLISION

    def surface_triangles(visual):
        dm = visual.get_dynamic_mesh()
        transform = visual.get_socket_transform('None')
        points = [transform.transform_location(p) for p in
                  dm.get_all_vertex_positions(False)[1].convert_vector_list_to_array()]
        return [tuple(points[j] for j in dm.get_triangle_indices(i)[0].to_tuple()) for i in
                dm.get_all_triangle_i_ds()[1].convert_index_list_to_array()]

    def solid(visual, y, z, triangles=None):
        for a, b, c in (surface_triangles(visual) if triangles is None else triangles):
            edges = [(q.y-p.y)*(z-p.z) - (q.z-p.z)*(y-p.y) for p, q in ((a,b), (b,c), (c,a))]
            if (min(edges) >= 0 or max(edges) <= 0) and abs(sum(edges)) > .00001:
                return True
        return False

    assert not solid(damage.get_damage_visual(mesh), 0, 155), 'front/back render faces still cover the bore'
    assert not solid(damage.get_damage_visual(backing), 0, 155), 'backing render faces still cover the bore'
    assert solid(damage.get_damage_visual(mesh), 5, 155), 'adjacent material was removed'
    visual = damage.get_damage_visual(mesh)
    points = [visual.get_socket_transform('None').transform_location(p) for p in
              visual.get_dynamic_mesh().get_all_vertex_positions(False)[1].convert_vector_list_to_array()]
    rim = [((p.y*p.y + (p.z-155)**2)**.5) for p in points if abs(p.x-399) < .01 and .2 < (p.y*p.y + (p.z-155)**2)**.5 < 5]
    assert len(rim) >= 8 and max(rim)/min(rim) > 1.07, 'wall rim is still a regular circle/polygon'
    assert 1.8 < max(rim) < 2.6, ('middle-size rifle puncture radius is outside the target', max(rim))
    balanced = u.load_asset('/Game/Gameplay/Surfaces/DA_Ballistics').get_editor_property('wall')
    for name, old_radius in [('drywall', 16), ('timber', 9), ('masonry', 7)]:
        profile = balanced.get_editor_property(name)
        fraction = profile.get_editor_property('max_radius') * profile.get_editor_property('radius_scale') / old_radius
        assert .35 <= fraction <= .40, ('hole-size calibration', name, fraction)
    u.log('WALL DAMAGE jagged rims and 35-40 percent size calibration passed')
    assert hit().to_dict()['hit_component'] == mesh, 'movement/query proxy must remain'
    before = damage.get_opening_count(mesh)
    def vertices():
        return [p.to_tuple() for p in damage.get_damage_visual(mesh).get_dynamic_mesh()
                .get_all_vertex_positions(False)[1].convert_vector_list_to_array()]
    unchanged = vertices()
    shoot()
    yield .2
    assert damage.get_opening_count(mesh) == before, 'same void must not accumulate cuts'
    assert vertices() == unchanged, 'shooting through empty air eroded the surrounding wall'
    shoot(u.Vector(1000, 15, 155), u.Vector(0, 15, 155), expected=backing)
    yield 1
    assert damage.get_opening_count(mesh) == before + 1, 'reverse face'
    u.log('WALL DAMAGE layered, repeated and reverse-face checks passed')

    damage.reset_damage()
    shoot()
    yield 1
    assert solid(damage.get_damage_visual(mesh), 12, 155)
    shoot(u.Vector(0, 12, 155), u.Vector(1000, 12, 155))
    yield 1
    assert damage.get_opening_count(mesh) == 2, 'spaced punctures were inflated into a broad cavity'
    assert solid(damage.get_damage_visual(mesh), 6, 155), 'unhit bridge between spaced punctures was erased'
    assert damage.trace_opening(mesh, u.Vector(399, 6, 155), u.Vector(1, 0, 0), end) is None
    shoot(u.Vector(0, 24, 155), u.Vector(1000, 24, 155))
    yield 1
    assert damage.get_opening_count(mesh) == 3
    for y in (6, 18):
        assert solid(damage.get_damage_visual(mesh), y, 155), 'separate impacts erased unhit material'
    assert solid(damage.get_damage_visual(mesh), 40, 155), 'local damage removed distant cover'
    player.set_actor_location(u.Vector(270, 12, 94), False, True)
    yield .1
    camera = game.get_player_camera_manager(world, 0).get_camera_location()
    game.get_player_controller(world, 0).set_control_rotation(u.MathLibrary.find_look_at_rotation(camera, u.Vector(400, 12, 155)))
    yield .2
    u.SystemLibrary.execute_console_command(world, 'Shot filename=WallBalancedReview.png')
    yield .2
    damage.reset_damage()
    shoot()
    yield .6
    tuning = u.load_asset('/Game/Gameplay/Surfaces/DA_Ballistics')
    limited = tuning.get_editor_property('wall')
    saved_limit = limited.get_editor_property('max_cuts_per_layer')
    saved_triangles = limited.get_editor_property('max_result_triangles')
    limited.set_editor_property('max_cuts_per_layer', 1)
    tuning.set_editor_property('wall', limited)
    try:
        shoot(u.Vector(0, 2.64, 155), u.Vector(1000, 2.64, 155))
        yield .8
        assert damage.get_damage_region_count(mesh) == 1
        assert damage.trace_opening(mesh, u.Vector(399, 2.64, 155), u.Vector(1, 0, 0), end) is not None, 'rim froze at capacity'
        shoot(u.Vector(0, -100, 155), u.Vector(1000, -100, 155))
        yield .2
        assert damage.get_damage_region_count(mesh) == 1, 'puncture cap exceeded'
        assert damage.trace_opening(mesh, u.Vector(399, -100, 155), u.Vector(1, 0, 0), end) is None
        limited.set_editor_property('max_result_triangles', 12)
        limited.set_editor_property('max_cuts_per_layer', saved_limit)
        tuning.set_editor_property('wall', limited)
        unchanged = vertices()
        shoot(u.Vector(0, 15, 155), u.Vector(1000, 15, 155))
        yield .8
        assert damage.trace_opening(mesh, u.Vector(399, 15, 155), u.Vector(1, 0, 0), end) is None, 'failed geometry update invented an opening'
        assert vertices() == unchanged, 'failed update replaced the previous damage mesh'
    finally:
        limited = tuning.get_editor_property('wall')
        limited.set_editor_property('max_cuts_per_layer', saved_limit)
        limited.set_editor_property('max_result_triangles', saved_triangles)
        tuning.set_editor_property('wall', limited)
    shoot(u.Vector(0, 15, 155), u.Vector(1000, 15, 155))
    yield .8
    assert damage.trace_opening(mesh, u.Vector(399, 15, 155), u.Vector(1, 0, 0), end) is not None, 'failed cut was incorrectly marked committed'
    assert damage.trace_opening(mesh, u.Vector(399, 0, 155), u.Vector(1, 0, 0), end) is not None, 'recovery restored an earlier hole'
    u.log('WALL DAMAGE restrained punctures, intact bridges, rim growth and fail-closed/recovered limits passed')

    damage.reset_damage()
    backing.set_phys_material_override(u.load_asset('/Game/Gameplay/Surfaces/PhysicalMaterials/PM_Steel'))
    def ring_shot(i):
        angle = 2*math.pi*i/32
        y, z = 30+12*math.cos(angle), 155+12*math.sin(angle)
        shoot(u.Vector(0, y, z), u.Vector(1000, y, z))
    for i in range(20):
        ring_shot(i)
        yield .08
    yield .5
    assert solid(damage.get_damage_visual(mesh), 30, 155), 'still-connected centre fell prematurely'
    assert damage.trace_opening(mesh, u.Vector(399, 30, 155), u.Vector(1, 0, 0), end) is None
    # Merged holes can leave a bridge between ring points, so sweep again half a step along.
    for i in list(range(20, 32)) + [k + .5 for k in range(32)]:
        ring_shot(i)
        yield .1
        if damage.trace_opening(mesh, u.Vector(399, 30, 155), u.Vector(1, 0, 0), end) is not None:
            break
    for _ in range(50):
        if not damage.has_pending_work():
            break
        yield .05
    assert not solid(damage.get_damage_visual(mesh), 30, 155), 'fully severed centre is still floating'
    assert damage.trace_opening(mesh, u.Vector(399, 30, 155), u.Vector(1, 0, 0), end) is not None, 'detached centre still charged cover'
    assert not damage.get_damage_visual(backing) and not damage.get_opening_count(backing), 'facing island removed solid backing'
    islands = game.get_all_actors_with_tag(world, 'VictoriaWallIsland')
    assert islands, 'removed centre did not spawn a falling fragment'
    assert all(a.get_editor_property('root_component').is_simulating_physics() for a in islands)
    assert all(a.get_editor_property('root_component').get_collision_response_to_channel(u.CollisionChannel.ECC_PAWN) == u.CollisionResponseType.ECR_IGNORE for a in islands)
    assert all(a.get_editor_property('root_component').get_collision_enabled() == u.CollisionEnabled.PHYSICS_ONLY for a in islands)
    heights = {a: a.get_actor_location().z for a in islands}
    yield .15
    assert any(u.SystemLibrary.is_valid(a) and a.get_actor_location().z < z-1 for a, z in heights.items()), 'detached pieces did not fall under gravity'
    assert mesh.get_collision_response_to_channel(u.CollisionChannel.ECC_PAWN) == u.CollisionResponseType.ECR_BLOCK
    shoot(u.Vector(0, 60, 155), u.Vector(1000, 60, 155))
    yield .6
    assert all(a in islands for a in game.get_all_actors_with_tag(world, 'VictoriaWallIsland')), 'same island was released twice'
    yield tuning.get_editor_property('wall').get_editor_property('detached_seconds') + .2
    assert not game.get_all_actors_with_tag(world, 'VictoriaWallIsland'), 'detached islands did not expire'
    assert damage.trace_opening(mesh, u.Vector(399, 30, 155), u.Vector(1, 0, 0), end) is not None, 'debris expiry restored removed cover'
    backing.set_phys_material_override(None)
    u.log('WALL DAMAGE connected bridge, fully severed island, gravity, deduplication and independent backing passed')

    damage.reset_damage()
    target.set_actor_enable_collision(True)
    health = target.get_component_by_class(u.VictoriaHealthComponent)
    initial = health.get_health()
    shoot()
    first = initial - health.get_health()
    assert 0 < first < 20, ('intact layers did not attenuate', first)
    yield 2
    before = health.get_health()
    shoot()
    through_air = before - health.get_health()
    assert abs(through_air - 20) < .1, ('completed openings charged resistance or lost target', through_air)
    backing.set_phys_material_override(u.load_asset('/Game/Gameplay/Surfaces/PhysicalMaterials/PM_Steel'))
    damage.reset_damage()
    before = health.get_health()
    shoot()
    yield 1
    assert health.get_health() == before, 'same-actor solid backing was bypassed'
    assert damage.get_opening_count(mesh) == 1 and damage.get_opening_count(backing) == 0
    backing.set_phys_material_override(None)
    target.destroy_actor()
    damage.reset_damage()
    hard = next(a for a in walls if a.actor_has_tag('WallDamageHardCover'))
    shoot(u.Vector(0, 500, 155), u.Vector(1000, 500, 155), expected=hard.static_mesh_component)
    yield .1
    assert hard.wall_damage.get_opening_count(hard.static_mesh_component) == 0, 'concrete breached'
    for _ in range(20):
        shoot(u.Vector(0, 500, 155), u.Vector(1000, 500, 155), expected=hard.static_mesh_component)
    yield 2
    crater = hard.wall_damage.get_damage_visual(hard.static_mesh_component)
    assert crater and hard.wall_damage.get_damage_region_count(hard.static_mesh_component) == 1, 'missing cumulative concrete crater'
    points = [crater.get_socket_transform('None').transform_location(p) for p in
              crater.get_dynamic_mesh().get_all_vertex_positions(False)[1].convert_vector_list_to_array()]
    assert any(390.3 < p.x < 392 and abs(p.y-500) < 8 and abs(p.z-155) < 8 for p in points), 'crater has no recessed floor'
    assert hard.wall_damage.trace_opening(hard.static_mesh_component, u.Vector(390, 500, 155),
                                         u.Vector(1, 0, 0), u.Vector(1000, 500, 155)) is None
    assert hard.wall_damage.get_opening_count(hard.static_mesh_component) == 0, 'repeated fire breached concrete'
    u.log('WALL DAMAGE through-opening damage, solid backing and hard-cover checks passed')

    shoot(u.Vector(0, 0, 155), u.Vector(1000, 0, 155))
    yield 1
    assert damage.get_opening_count(wall.framing) == 1, 'framing is not an independent softwood layer'
    damage.reset_damage()
    shoot(u.Vector(0, -90, 155), u.Vector(1000, -90, 155), shotgun=True)
    yield 1
    assert damage.get_opening_count(mesh) == 1 and damage.get_opening_count(backing) == 1, 'shotgun pellet layers'
    damage.reset_damage()
    timber = next(a for a in walls if a.actor_has_tag('WallDamageTimber'))
    a, b = u.Vector(0, -620, 155), u.Vector(1000, -320, 155)
    oblique = shoot(a, b, expected=timber.static_mesh_component)
    yield 1
    assert timber.wall_damage.get_opening_count(timber.static_mesh_component) == 1
    assert timber.wall_damage.trace_opening(timber.static_mesh_component, oblique.to_dict()['impact_point'], b-a, b) is not None
    u.log('WALL DAMAGE live rifle, softwood framing, pellet and oblique hardwood checks passed')

    if '-WallPerf' in u.SystemLibrary.get_command_line():
        target.set_actor_enable_collision(False)
        backing.set_phys_material_override(u.load_asset('/Game/Gameplay/Surfaces/PhysicalMaterials/PM_Steel'))
        limit = u.load_asset('/Game/Gameplay/Surfaces/DA_Ballistics').get_editor_property('wall').get_editor_property('max_cuts_per_layer')
        for count in ([16, 64, 128] if limit >= 128 else [16, 64]):
            damage.reset_damage()
            began = time.perf_counter()
            locations = [(-105 + i % 16 * 14, 60 + i // 16 * 20) for i in range(count)]
            for y, z in locations:
                shoot(u.Vector(0, y, z), u.Vector(1000, y, z))
                for _ in range(300):
                    if not damage.has_pending_work():
                        break
                    yield .01
                assert not damage.has_pending_work(), 'serial wall update exceeded drain budget'
            updates_elapsed = time.perf_counter() - began
            stats = damage.get_work_stats(mesh)
            triangles = surface_triangles(damage.get_damage_visual(mesh))
            assert damage.get_opening_count(mesh) == count, ('missing isolated holes', count, damage.get_opening_count(mesh))
            assert stats.failed_jobs == 0, ('isolated cuts failed', stats.failed_jobs)
            for y, z in locations:
                assert not solid(damage.get_damage_visual(mesh), y, z, triangles), ('old hole restored', y, z)
                assert damage.trace_opening(mesh, u.Vector(399, y, z), u.Vector(1, 0, 0), end) is not None
            u.log('WALL PERF count=%d jobs=%d booleans=%d retries=%d conversions=%d triangles=%d worker_total/max=%.3f/%.3f ms elapsed=%.3f s' %
                  (count, stats.jobs, stats.boolean_operations, stats.retried_operations, stats.source_conversions, stats.result_triangles,
                   stats.worker_milliseconds, stats.max_worker_milliseconds, updates_elapsed))
            if '-WallIncremental' in u.SystemLibrary.get_command_line():
                assert stats.source_conversions == 1, 'incremental updates reconverted the source'
                assert stats.boolean_operations - stats.retried_operations == count, 'unchanged holes were recut'
            if count == limit:
                shoot(u.Vector(0, -105, 220), u.Vector(1000, -105, 220))
                yield .1
                assert damage.get_opening_count(mesh) == count, 'region limit exceeded'
                assert damage.trace_opening(mesh, u.Vector(399, -105, 220), u.Vector(1, 0, 0), end) is None
            del triangles
        damage.reset_damage()
        backing.set_phys_material_override(None)
        yield .2

    calls, started = [], time.perf_counter()
    frame_samples.clear()
    capture_frames = True
    for i in range(160):
        a, b = u.Vector(0, -50 + i % 20 * 5, 100 + i // 20 * 5), u.Vector(1000, -50 + i % 20 * 5, 100 + i // 20 * 5)
        begin = time.perf_counter()
        shoot(a, b, i % 8 == 0)
        calls.append((time.perf_counter() - begin) * 1000)
        if i % 8 == 7:
            yield 0
    yield 3
    capture_frames = False
    assert frame_samples
    u.log('WALL BURST editor frame avg/max %.2f/%.2f ms, including delayed cuts' %
          (sum(frame_samples) / len(frame_samples), max(frame_samples)))
    settings = u.load_asset('/Game/Gameplay/Surfaces/DA_Ballistics').get_editor_property('wall')
    # Released facing pieces are recorded as openings on top of the cut regions.
    u.log('WALL BURST openings=%d' % damage.get_opening_count(mesh))
    assert damage.get_opening_count(mesh) <= settings.get_editor_property('max_cuts_per_layer') + settings.get_editor_property('max_detached_pieces_per_layer')
    assert not damage.has_pending_work(), 'worker did not drain'
    assert len(wall.get_components_by_class(u.DecalComponent)) <= settings.get_editor_property('max_impact_marks')
    chips = [a for a in game.get_all_actors_with_tag(world, 'VictoriaWallChip')]
    assert len(chips) <= settings.get_editor_property('max_active_chips')
    assert all(c.get_editor_property('root_component').get_collision_enabled() == u.CollisionEnabled.PHYSICS_ONLY for c in chips)
    u.log('WALL BURST 160 calls avg/max %.3f/%.3f ms, elapsed %.2f s' %
          (sum(calls) / len(calls), max(calls), time.perf_counter() - started))
    yield max(settings.get_editor_property('chip_seconds'), settings.get_editor_property('detached_seconds')) + .2
    assert not game.get_all_actors_with_tag(world, 'VictoriaWallChip'), 'debris did not expire'
    damage.reset_damage()
    assert mesh.is_visible() and backing.is_visible() and damage.get_opening_count(mesh) == 0
    assert not damage.get_damage_visual(mesh)
    shoot()
    assert damage.has_pending_work(), 'reset scenario did not queue damage'
    damage.reset_damage()
    yield .2
    assert mesh.is_visible() and not damage.has_pending_work() and not damage.get_damage_visual(mesh), 'pending work survived reset'
    u.log('WALL DAMAGE TEST PASS')


def tick(dt):
    global resume, done
    if capture_frames:
        frame_samples.append(dt * 1000)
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


if '-WallDamagePIE' not in u.SystemLibrary.get_command_line():
    raise RuntimeError('Use a dedicated editor with -WallDamagePIE')
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
level = u.get_editor_subsystem(u.LevelEditorSubsystem)
steps = test()
done = False
capture_frames = False
frame_samples = []
resume = 0
handle = u.register_slate_post_tick_callback(tick)
