import math
import time
import traceback

import unreal as u


editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
level = u.get_editor_subsystem(u.LevelEditorSubsystem)


def many():
    """48 two-layer walls: three times the 32 editable layers, so most end up frozen. Nothing is saved."""
    global capture
    subsystem = u.get_editor_subsystem(u.EditorActorSubsystem)
    sample = next(a for a in subsystem.get_all_level_actors() if a.actor_has_tag('WallDamageSample'))
    for i in range(48):
        copy = subsystem.duplicate_actor(sample)
        copy.set_actor_location(u.Vector(400, 1000 + i * 290, 130), False, True)
        copy.set_editor_property('tags', ['WallGridMany'])
    level.editor_request_begin_play()
    yield 6
    world = editor.get_game_world()
    game = u.GameplayStatics
    player = game.get_player_character(world, 0)
    gun = player.get_editor_property('SpawnedItem')
    walls = sorted(game.get_all_actors_with_tag(world, 'WallGridMany'), key=lambda a: a.get_actor_location().y)
    assert len(walls) == 48
    middle = 1000 + 23.5 * 290
    player.character_movement.disable_movement()
    player.set_actor_location(u.Vector(-7200, middle, 130), False, True)
    yield 1
    camera = game.get_player_camera_manager(world, 0).get_camera_location()
    game.get_player_controller(world, 0).set_control_rotation(u.MathLibrary.find_look_at_rotation(camera, u.Vector(400, middle, 130)))

    def sample_frames(name, seconds):
        global capture
        frames.clear()
        capture = True
        yield seconds
        capture = False
        ordered = sorted(frames)
        u.log('WALL GRID MANY %s frames=%d avg/p99/max=%.3f/%.3f/%.3f ms' %
              (name, len(ordered), sum(ordered) / len(ordered), ordered[int(len(ordered) * .99)], ordered[-1]))

    yield 3
    yield from sample_frames('intact', 5)
    frames.clear()
    capture = True
    # Rifle cadence (about 10 shots/s), visiting every wall in turn, clear of the centre stud.
    for i in range(48 * 24):
        wall = walls[i % 48]
        n = i // 48
        y = wall.get_actor_location().y + (-70 + n % 6 * 11 if n % 12 < 6 else 20 + n % 6 * 11)
        z = 70 + n // 6 * 38
        a, b = u.Vector(0, y, z), u.Vector(1000, y, z)
        hit = u.SystemLibrary.line_trace_single(world, a, b, u.TraceTypeQuery.ECC_CAMERA,
                                                False, [player, gun], u.DrawDebugTrace.NONE, True)
        assert hit and hit.to_dict()['hit_actor'] == wall
        u.VictoriaBallistics.continue_shot(gun, hit, False, False)
        yield .1
    capture = False
    ordered = sorted(frames)
    u.log('WALL GRID MANY firing frames=%d avg/p99/max=%.3f/%.3f/%.3f ms' %
          (len(ordered), sum(ordered) / len(ordered), ordered[int(len(ordered) * .99)], ordered[-1]))
    for _ in range(600):
        if not any(w.wall_damage.has_pending_work() for w in walls):
            break
        yield .01
    layers = [(w.wall_damage, c) for w in walls for c in (w.static_mesh_component, w.backing)]
    stats = [d.get_work_stats(c) for d, c in layers]
    assert all(s.grid_cells and not s.failed_jobs for s in stats), 'a layer was refused or rejected'
    u.log('WALL GRID MANY frozen=%d' % sum(s.get_editor_property('frozen') for s in stats))
    u.log('WALL GRID MANY layers=%d components=%d triangles=%d cache_bytes=%d worker_total/max=%.1f/%.1f ms' %
          (len(layers), sum(len(d.get_damage_visuals(c)) for d, c in layers), sum(s.result_triangles for s in stats),
           sum(s.grid_bytes for s in stats), sum(s.worker_milliseconds for s in stats),
           max(s.max_worker_milliseconds for s in stats)))
    yield 3
    yield from sample_frames('damaged', 5)
    u.AutomationLibrary.take_high_res_screenshot(1280, 720, 'WallGridMany')
    yield 1
    u.log('WALL GRID MANY PASS')


def test():
    global capture
    assert '-WallGridPIE' in u.SystemLibrary.get_command_line(), 'Use a dedicated WallDamage editor'
    if '-WallGridMany' in u.SystemLibrary.get_command_line():
        yield from many()
        return
    level.editor_request_begin_play()
    yield 4
    world = editor.get_game_world()
    game = u.GameplayStatics
    player = game.get_player_character(world, 0)
    gun = player.get_editor_property('SpawnedItem')
    wall = next(a for a in game.get_all_actors_of_class(world, u.VictoriaDamageableWall) if a.actor_has_tag('WallDamageSample'))
    mesh, backing, damage = wall.static_mesh_component, wall.backing, wall.wall_damage
    game.get_all_actors_with_tag(world, 'WallDamageTarget')[0].set_actor_enable_collision(False)
    layers_mode = '-WallGridLayers' in u.SystemLibrary.get_command_line()
    if not layers_mode:
        mesh.set_editor_property('component_tags', list(mesh.get_editor_property('component_tags')) + ['VictoriaWallGrid'])
        backing.set_phys_material_override(u.load_asset('/Game/Gameplay/Surfaces/PhysicalMaterials/PM_Steel'))

    def shoot(y, z, a=None, b=None):
        a, b = a or u.Vector(0,y,z), b or u.Vector(1000,y,z)
        hit = u.SystemLibrary.line_trace_single(world, a, b, u.TraceTypeQuery.ECC_CAMERA,
                                              False, [player, gun], u.DrawDebugTrace.NONE, True)
        assert hit and hit.to_dict()['hit_component'] == mesh
        u.VictoriaBallistics.continue_shot(gun, hit, False, False)
        return hit

    def opening(y, z, reverse=False):
        return damage.trace_opening(mesh, u.Vector(401 if reverse else 399,y,z),
                                    u.Vector(-1 if reverse else 1,0,0), u.Vector(0 if reverse else 1000,y,z)) is not None

    def drain():
        for _ in range(600):
            if not damage.has_pending_work():
                return
            yield .01
        raise AssertionError('grid worker exceeded drain budget')

    def triangles():
        result = []
        for visual in damage.get_damage_visuals(mesh):
            assert visual.get_editor_property('render_custom_depth')
            assert visual.get_editor_property('custom_depth_stencil_value') == 6, 'damaged tile is not ink masked'
            dm, transform = visual.get_dynamic_mesh(), visual.get_socket_transform('None')
            if not dm.get_triangle_count():
                continue
            vertices = [transform.transform_location(p) for p in dm.get_all_vertex_positions(False)[1].convert_vector_list_to_array()]
            result += [tuple(vertices[j] for j in dm.get_triangle_indices(i)[0].to_tuple()) for i in
                       dm.get_all_triangle_i_ds()[1].convert_index_list_to_array()]
        return result
    def solid(parts, y, z):
        for a,b,c in parts:
            edges = [(q.y-p.y)*(z-p.z)-(q.z-p.z)*(y-p.y) for p,q in ((a,b),(b,c),(c,a))]
            if (min(edges) >= 0 or max(edges) <= 0) and abs(sum(edges)) > .00001:
                return True
        return False

    if layers_mode:
        for component in (mesh,backing):
            assert 'VictoriaWallGrid' in [str(t) for t in component.get_editor_property('component_tags')], 'saved demo lacks opt-in'
        for y in range(0,112,14):
            shoot(y,155)
            yield from drain()
            for component,x in ((mesh,399),(backing,409)):
                assert damage.get_work_stats(component).grid_cells > 0, 'prepared layer used legacy backend'
                assert damage.trace_opening(component,u.Vector(x,y,155),u.Vector(1,0,0),u.Vector(1000,y,155)) is not None
        damage.reset_damage()
        assert mesh.is_visible() and backing.is_visible() and not damage.has_pending_work()
        u.log('WALL GRID SAVED LAYERS TEST PASS')
        return

    decal = u.load_asset('/Game/BodycamFPSKIT/ParticleEffects/Materials/M_Impact_Decal')

    def mark(component, location):
        u.GameplayStatics.spawn_decal_attached(decal, u.Vector(2.5,8.5,8.5), component, 'None', location,
                                               u.Rotator(pitch=0,yaw=180,roll=0), u.AttachLocation.KEEP_WORLD_POSITION, 15)

    def marks(actor, component):
        return [d for d in actor.get_components_by_class(u.DecalComponent) if d.get_attach_parent() == component]

    gun.call_method('BeginFire')
    yield .25
    gun.call_method('StopFire')
    yield 1
    assert damage.get_work_stats(mesh).grid_cells > 0, 'live fire did not cut the panel'
    assert not marks(wall, mesh), 'live fire left bullet marks around real holes'
    hard = next(a for a in game.get_all_actors_of_class(world, u.VictoriaDamageableWall) if a.actor_has_tag('WallDamageHardCover'))
    solid_wall = hard.static_mesh_component
    mark(solid_wall, u.Vector(390,500,155))
    shot = u.SystemLibrary.line_trace_single(world, u.Vector(0,500,155), u.Vector(1000,500,155), u.TraceTypeQuery.ECC_CAMERA,
                                             False, [player, gun], u.DrawDebugTrace.NONE, True)
    u.VictoriaBallistics.continue_shot(gun, shot, False, False)
    yield .3
    assert marks(hard, solid_wall), 'solid hard cover lost its only impact feedback'
    u.log('WALL GRID bullet marks removed on holed layers and kept on solid cover')
    # A hit beside a hole tears out clearly more than a lone one; a distant hit stays small.
    damage.reset_damage()
    removed = [0]
    for y in (0, 4, -4, 40):
        shoot(y,155)
        yield from drain()
        removed.append(damage.get_work_stats(mesh).removed_cells)
    lone, second, third, far = [b - a for a, b in zip(removed, removed[1:])]
    u.log('WALL GRID cluster growth cells lone=%d beside=%d again=%d distant=%d' % (lone, second, third, far))
    assert second > lone * 1.5 and third > lone * 1.5, 'clustered hits did not grow'
    assert far < lone * 1.3, 'a distant hit grew'
    damage.reset_damage()
    mark(mesh, u.Vector(399,0,155))
    shoot(0,155)
    yield from drain()
    yield .1
    assert not marks(wall, mesh), 'bullet mark remains around a hole'
    stats = damage.get_work_stats(mesh)
    assert stats.grid_cells > 0, 'eligible panel did not enter occupancy backend'
    assert opening(0,155) and opening(0,155,True)
    assert not opening(6,155)
    assert not damage.trace_opening(backing,u.Vector(409,0,155),u.Vector(1,0,0),u.Vector(1000,0,155))
    visual = damage.get_damage_visual(mesh)
    assert visual.get_collision_enabled() == u.CollisionEnabled.NO_COLLISION
    assert mesh.get_collision_response_to_channel(u.CollisionChannel.ECC_PAWN) == u.CollisionResponseType.ECR_BLOCK
    assert mesh.get_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY) == u.CollisionResponseType.ECR_BLOCK
    before = damage.get_work_stats(mesh)
    for _ in range(256):
        shoot(0,155)
    yield .2
    after = damage.get_work_stats(mesh)
    assert after.jobs == before.jobs and after.removed_cells == before.removed_cells and after.grid_bytes == before.grid_bytes

    settings = u.load_asset('/Game/Gameplay/Surfaces/DA_Ballistics')
    budget = settings.get_editor_property('wall')
    saved = budget.get_editor_property('max_result_triangles')
    try:
        budget.set_editor_property('max_result_triangles',12)
        settings.set_editor_property('wall',budget)
        shoot(15,155)
        yield from drain()
        assert opening(0,155) and not opening(15,155), 'rejected snapshot changed committed cover'
        assert damage.get_work_stats(mesh).failed_jobs > 0
    finally:
        budget.set_editor_property('max_result_triangles',saved)
        settings.set_editor_property('wall',budget)
    shoot(15,155)
    yield from drain()
    assert opening(15,155) and opening(0,155), 'rejected occupancy did not recover'
    u.log('WALL GRID atomic failure/recovery, air repeats, reverse queries, backing and collision passed')

    damage.reset_damage()
    oblique = shoot(0,155,u.Vector(0,-60,155),u.Vector(1000,90,155))
    yield from drain()
    assert damage.trace_opening(mesh,oblique.to_dict()['impact_point'],u.Vector(1,.15,0)/math.sqrt(1.0225),u.Vector(1000,90,155)) is not None
    assert damage.trace_opening(mesh,oblique.to_dict()['impact_point'],u.Vector(0,1,0),u.Vector(1000,90,155)) is None
    u.log('WALL GRID oblique traversal and tangential rejection passed')
    damage.reset_damage()
    for i in range(24):
        a = i*math.tau/32
        shoot(-2+7*math.cos(a),160+7*math.sin(a))
    yield from drain()
    assert not opening(-2,160), 'partial ring lost connected centre'
    for i in range(24,32):
        a = i*math.tau/32
        shoot(-2+7*math.cos(a),160+7*math.sin(a))
    yield from drain()
    assert opening(-2,160), 'cross-tile detached centre remained'
    pieces = game.get_all_actors_with_tag(world,'VictoriaWallIsland')
    assert pieces and all(p.get_editor_property('root_component').is_simulating_physics() for p in pieces)
    assert all(p.get_editor_property('root_component').get_collision_response_to_channel(u.CollisionChannel.ECC_PAWN) == u.CollisionResponseType.ECR_IGNORE for p in pieces)
    piece = pieces[0]
    height = piece.get_actor_location().z
    yield .2
    assert piece.get_actor_location().z < height, 'detached grid piece did not fall'
    shoot(30,170)
    yield from drain()
    assert opening(-2,160) and len(game.get_all_actors_with_tag(world,'VictoriaWallIsland')) == len(pieces)
    yield budget.get_editor_property('detached_seconds') + .2
    assert not game.get_all_actors_with_tag(world,'VictoriaWallIsland'), 'grid piece did not expire'
    assert opening(-2,160), 'released gap healed on expiry'
    u.log('WALL GRID partial/cross-tile ring, falling physics, independent backing, deduplication and expiry passed')

    damage.reset_damage()
    frames.clear()
    capture = True
    started = time.perf_counter()
    locations = [(-105+i%16*14,60+i//16*20) for i in range(128)] + [(-98+i%16*14,60+i//16*20) for i in range(64)]
    for index,(y,z) in enumerate(locations,1):
        shoot(y,z)
        yield from drain()
        if index in (16,64,128):
            sample = damage.get_work_stats(mesh)
            u.log('WALL GRID checkpoint holes=%d triangles=%d worker_total/max=%.3f/%.3f ms' %
                  (index,sample.result_triangles,sample.worker_milliseconds,sample.max_worker_milliseconds))
    elapsed = time.perf_counter()-started
    capture = False
    stats = damage.get_work_stats(mesh)
    assert stats.failed_jobs == 0 and stats.grid_cells == before.grid_cells and stats.boolean_operations == 0
    tiles = len(damage.get_damage_visuals(mesh))
    assert 1 < tiles <= 36, ('render tile count', tiles)
    assert stats.published_tiles == stats.built_tiles and stats.published_tiles < stats.jobs * 4 + tiles, \
        'tile publication was not local'
    assert stats.connectivity_passes == 0, 'isolated punctures triggered global connectivity'
    assert stats.result_triangles <= saved and stats.grid_bytes < 8*1024*1024
    for y,z in locations:
        assert opening(y,z) and opening(y,z,True), ('missing grid hole',y,z)
    parts = triangles()
    for y,z in locations[::12]:
        assert not solid(parts,y,z), ('render/query disagreement',y,z)
    assert solid(parts,-101.5,60) and not opening(-101.5,60), 'unhit bridge was erased'
    u.log('WALL GRID render tiles=%d published=%d labeled=%d' % (tiles, stats.published_tiles, stats.labeled_tiles))
    u.log('WALL GRID 192 serial shots: cells=%d cache_bytes=%d tiles_built=%d triangles=%d worker_total/max=%.3f/%.3f ms elapsed=%.3f s frame_avg/max=%.3f/%.3f ms' %
          (stats.grid_cells,stats.grid_bytes,stats.built_tiles,stats.result_triangles,stats.worker_milliseconds,
           stats.max_worker_milliseconds,elapsed,sum(frames)/len(frames),max(frames)))
    player.set_actor_location(u.Vector(180,0,94),False,True)
    u.AutomationLibrary.take_high_res_screenshot(1280,720,'WallGridReview')
    yield .5
    shoot(120,245)
    damage.reset_damage()
    yield .2
    assert mesh.is_visible() and not damage.get_damage_visual(mesh) and not damage.has_pending_work()
    assert damage.get_work_stats(mesh).grid_cells == 0
    u.log('WALL GRID PIE TEST PASS')


def tick(dt):
    global done, resume
    if capture:
        frames.append(dt*1000)
    if done:
        if not editor.get_game_world():
            u.unregister_slate_post_tick_callback(handle)
            u.SystemLibrary.quit_editor()
        return
    if time.monotonic() < resume:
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


steps = test()
done = capture = False
frames = []
resume = 0
handle = u.register_slate_post_tick_callback(tick)
