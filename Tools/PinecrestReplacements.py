import asyncio
import math
import sys
from pathlib import Path

import unreal as u


TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
from BuildDoorHardware import read
from PinecrestFurniture import model
from PinecrestHub import PM, ROOT, actors, asset, configure, fixed, lib, put, save

V, R = u.Vector, u.Rotator
LOCAL = ROOT + 'Vendor/'
CURTAIN = LOCAL + 'ReplacementCurtain/Pinecrest_FabCurtain/StaticMeshes/Pinecrest_FabCurtain'
SINK = LOCAL + 'ReplacementSink/Pinecrest_FabSink/StaticMeshes/Pinecrest_FabSink'
BENCH = LOCAL + 'ReplacementBench/Pinecrest_FabBench/StaticMeshes/Pinecrest_FabBench'
FREE = '/Game/FreeFurniturePack/Meshes/'
WASH = 'PinecrestFabWashstand'
DRAPE = 'PinecrestFabDrape'


def import_sources(reimport=False):
    for name, target in [('Curtain', CURTAIN), ('Sink', SINK), ('Bench', BENCH)]:
        if lib.does_asset_exist(target) and not reimport:
            continue
        source = TOOLS.parent / f'Saved/Front/Pinecrest_Fab{name}.glb'
        assert source.is_file(), f'Run PinecrestFabSources.py with Blender first: {source}'
        task = u.AssetImportTask()
        task.filename = str(source)
        task.destination_path = LOCAL + 'Replacement' + name
        task.automated = True
        task.replace_existing = reimport
        task.save = False
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        assert lib.does_asset_exist(target), target


def finish(mesh, core, two_sided=False):
    for slot in mesh.static_materials:
        mat = slot.material_interface
        if isinstance(mat, u.MaterialInstanceConstant):
            mat.set_editor_property('override_phys_material', True)
            u.MaterialEditingLibrary.set_material_usage_override(mat, u.MaterialUsage.MATUSAGE_NANITE)
            if two_sided:
                overrides = mat.get_editor_property('base_property_overrides')
                overrides.set_editor_property('override_two_sided', True)
                overrides.set_editor_property('two_sided', True)
                overrides.set_editor_property('override_blend_mode', True)
                overrides.set_editor_property('blend_mode', u.BlendMode.BLEND_OPAQUE)
                mat.set_editor_property('base_property_overrides', overrides)
            masks = {p.parameter_value for p in mat.texture_parameter_values
                     if str(p.parameter_info.name) in ('OcclusionTexture', 'MetallicRoughnessTexture')}
            for texture in masks:
                texture.set_editor_property('srgb', False)
                texture.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_MASKS)
                save(texture)
            u.MaterialEditingLibrary.update_material_instance(mat)
        mat.set_editor_property('phys_material', asset(PM + core))
        if two_sided and isinstance(mat, u.Material):
            mat.set_editor_property('two_sided', True)
            u.MaterialEditingLibrary.recompile_material(mat)
        save(mat)


def vanity_finish():
    texture_path = LOCAL + 'Textures/T_Hub_FabVanity_R'
    material_path = LOCAL + 'Materials/M_Hub_FabVanity'
    texture = (asset(texture_path) if lib.does_asset_exist(texture_path) else
               lib.duplicate_asset('/Game/FreeFurniturePack/Textures/T_Wood_R', texture_path))
    texture.modify()
    texture.set_editor_property('srgb', False)
    texture.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_MASKS)
    save(texture)
    material = (asset(material_path) if lib.does_asset_exist(material_path) else
                lib.duplicate_asset('/Game/FreeFurniturePack/Materials/M_Commode', material_path))
    material.modify()
    node = u.MaterialEditingLibrary.get_material_property_input_node(material, u.MaterialProperty.MP_ROUGHNESS)
    assert isinstance(node, u.MaterialExpressionTextureSample) and node.get_path_name().startswith(material_path)
    node.set_editor_property('texture', texture)
    node.set_editor_property('sampler_type', u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    material.set_editor_property('phys_material', asset(PM + 'WoodHard'))
    if '-nullrhi' not in u.SystemLibrary.get_command_line().lower():
        u.MaterialEditingLibrary.recompile_material(material)
    save(material)
    return material


def models():
    curtain = asset(CURTAIN)
    finish(curtain, 'Fabric', True)
    configure(curtain, 'Fabric')
    sink = asset(SINK)
    finish(sink, 'Ceramic')
    dm = read(sink)
    dm.transform_mesh(u.Transform(rotation=R(0, 0, -90)))
    sink = model('FabSink', dm,
                 {str(s.material_slot_name): s.material_interface for s in sink.static_materials},
                 'Ceramic', [(0, 0, 2, 39, 52, 4), (-20, 0, 8, 3, 54, 16),
                             (20, 0, 8, 3, 54, 16), (0, -26, 8, 40, 3, 16),
                             (0, 26, 8, 40, 3, 16)])
    source = asset(FREE + 'SM_Commode')
    b = source.get_bounding_box()
    dm = read(source)
    dm.translate_mesh(V(-(b.min.x + b.max.x) / 2, -(b.min.y + b.max.y) / 2, -b.min.z))
    dm.scale_mesh(V(.78, .78, .78))
    dm.transform_mesh(u.Transform(rotation=R(0, 0, -90)))
    cabinet = model('FabVanity', dm, {'Handles': asset('/Game/Apartment/M_Apt_Nickel'),
                                    'Wood': asset('/Game/Env/Pinecrest/Finishes/MI_Pinecrest_Walnut')},
                    'WoodHard', [(0, 0, 36, 45, 113, 64)])
    material = vanity_finish()
    for i, slot in enumerate(cabinet.static_materials):
        if str(slot.material_slot_name) == 'Commode':
            cabinet.set_material(i, material)
    save(cabinet)
    source = asset(FREE + 'SM_Classic_Picture')
    mirror = model('FabMirror', read(source),
                   {'Frame': source.static_materials[0].material_interface,
                    'Mirror': asset('/Game/Apartment/M_Apt_Silvering')},
                   'Glass', [(0, 0, 0, 2.7, 85, 62)])
    source = asset(BENCH)
    finish(source, 'Fabric')
    dm = read(source)
    dm.transform_mesh(u.Transform(rotation=R(0, 0, 90)))
    bench = model('FabBench', dm,
                  {str(s.material_slot_name): s.material_interface for s in source.static_materials},
                  'WoodHard', [(0, 0, 42, 39.5, 150, 11), (0, 0, 17.5, 5, 125, 6)] +
                  [(0, y, z, width, 9, height) for y in (-64.5, 64.5)
                   for z, width, height in [(3.75, 36, 7.5), (17.5, 29, 6)]])
    body = bench.get_editor_property('body_setup')
    agg = body.get_editor_property('agg_geom')
    boxes = list(agg.get_editor_property('box_elems'))[:6]
    for x in (-1, 1):
        for y in (-1, 1):
            box = u.KBoxElem()
            box.set_editor_property('center', V(x * 14.5, y * 62.25, 19.125))
            box.set_editor_property('rotation', u.MathLibrary.make_rot_from_z(V(-x * 11.8, -y * 11.5, 36.75)))
            for key, value in [('x', 4.4), ('y', 4.4), ('z', 40.8)]:
                box.set_editor_property(key, value)
            boxes.append(box)
    agg.set_editor_property('box_elems', boxes)
    body.set_editor_property('agg_geom', agg)
    save(bench)
    return curtain, cabinet, sink, mirror, bench


def tagged(a, tag):
    return tag in [str(t) for t in a.tags]


def mark(a, tag):
    if not tagged(a, tag):
        a.tags = list(a.tags) + [tag]


def restore(reimport=False):
    import_sources(reimport)
    result = models()
    packages = list(u.EditorLoadingAndSavingUtils.get_dirty_content_packages())
    changed = [p for p in packages if '/Hub/Vendor/Replacement' in p.get_path_name()
               or '/Hub/Vendor/Meshes/SM_Hub_Fab' in p.get_path_name()]
    if changed:
        assert u.EditorLoadingAndSavingUtils.save_packages(changed, True)
    return result


def build(save_packages=True, reimport=False):
    assert not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world(), 'Stop PIE first'
    curtain, cabinet, sink, mirror, bench = restore(reimport)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if world.get_name() != 'PinecrestMotel':
        assert u.get_editor_subsystem(u.LevelEditorSubsystem).load_level(
            '/Game/Maps/PinecrestMotel', u.LevelEditorUnsavedChangesPolicy.FAIL)
    u.WorldPartitionBlueprintLibrary.pin_actors([d.guid for d in u.WorldPartitionBlueprintLibrary.get_actor_descs()])
    level = list(actors.get_all_level_actors())
    drapes, washstands, benches = [], [], []
    for a in level:
        if not isinstance(a, u.StaticMeshActor):
            continue
        c = a.static_mesh_component
        name = c.static_mesh.get_name() if c.static_mesh else ''
        if name in ('SM_Hub_PleatedDrapes', 'SM_Pinecrest_Drapes') or tagged(a, DRAPE):
            drapes.append(a)
        if name == 'SM_Apt_Washstand' or tagged(a, WASH):
            washstands.append(a)
        if name == 'SM_Hub_Bench' or tagged(a, 'PinecrestFabBench'):
            benches.append(a)
    assert (len(drapes), len(washstands), len(benches)) == (11, 9, 9), (len(drapes), len(washstands), len(benches))
    children = {a.get_actor_label(): a for a in level if tagged(a, 'PinecrestFabFixture')}
    changed = []
    for a in drapes:
        p = a.get_actor_location()
        a.modify()
        c = put(a, curtain, p.x, -55, 238.2 - curtain.get_bounding_box().max.z)
        a.set_actor_scale3d(V(1, 1, 1))
        c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        mark(a, DRAPE)
        changed.append(a)
    for a in benches:
        assert isinstance(a, u.VictoriaImpactSurface), a.get_actor_label()
        p = a.get_actor_location()
        yaw = a.get_actor_rotation().yaw
        c = put(a, bench, p.x, p.y, .3, yaw)
        c.set_editor_property('surface_decals', {})
        a.set_actor_scale3d(V(1, 1, 1))
        mark(a, 'PinecrestFabBench')
        changed.append(a)
    cabinet_top = cabinet.get_bounding_box().max.z
    for a in washstands:
        p = a.get_actor_location()
        yaw = a.get_actor_rotation().yaw
        a.modify()
        c = a.static_mesh_component
        c.modify()
        c.set_static_mesh(None)
        c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        a.set_actor_scale3d(V(1, 1, 1))
        mark(a, WASH)
        changed.append(a)
        transform = u.Transform(location=V(p.x, p.y, 0), rotation=R(0, 0, yaw))
        for role, mesh, offset in [('Cabinet', cabinet, V(0, 0, 0)),
                                   ('Sink', sink, V(0, 0, cabinet_top)),
                                   ('Mirror', mirror, V(-26, 0, 166))]:
            label = f'Pinecrest Fab {role} {round(p.x)}'
            pos = transform.transform_location(offset)
            child = children.get(label)
            if child:
                put(child, mesh, pos.x, pos.y, pos.z, yaw)
            else:
                child = fixed(role, mesh, pos.x, pos.y, pos.z, yaw)
                child.set_actor_label(label)
                mark(child, 'PinecrestFabFixture')
            child.set_actor_scale3d(V(1, 1, 1))
            changed.append(child)
    if save_packages:
        packages = list(u.EditorLoadingAndSavingUtils.get_dirty_map_packages())
        packages += list(u.EditorLoadingAndSavingUtils.get_dirty_content_packages())
        names = {u.SystemLibrary.get_path_name(a).split(':')[0] for a in changed}
        targets = [p for p in packages if '/Hub/Vendor/Replacement' in p.get_path_name()
                   or '/Hub/Vendor/Meshes/SM_Hub_Fab' in p.get_path_name()
                   or p.get_path_name() in names]
        targets += [p for p in packages if 'PinecrestMotel' in p.get_path_name()]
        assert u.EditorLoadingAndSavingUtils.save_packages(list(set(targets)), True)
    return {'drapes': len(drapes), 'washstands': len(washstands), 'benches': len(benches),
            'fixture_actors': len(washstands) * 3, 'changed_actors': len(changed)}


async def walk_route(number):
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
    assert world and world.get_name().endswith('PinecrestMotel'), 'Start Pinecrest PIE first'
    pawn = u.GameplayStatics.get_player_character(world, 0)
    level = u.GameplayStatics.get_all_actors_of_class(world, u.Actor)
    doors = {kind: next(a for a in level if a.get_actor_label() == f'Pinecrest {kind} {number}')
             for kind in ('Entry', 'Bathroom')}
    centers = {101: -2970, 102: -2430, 103: -1890, 104: -1350, 105: -810,
               106: 810, 107: 1350, 108: 1890, 109: 2430}
    center = centers[number]
    pawn.character_movement.stop_movement_immediately()
    pawn.set_actor_location(V(center - 114, 78, 100), False, True)
    await asyncio.sleep(.5)

    async def release(door):
        if door.get_editor_property('bOpen'):
            return
        handle = next(c for c in door.get_components_by_class(u.SceneComponent) if c.get_name() == 'HandlePivot')
        pawn.get_controller().set_control_rotation(u.MathLibrary.find_look_at_rotation(
            pawn.get_actor_location() + V(0, 0, 67), handle.get_world_location()))
        await asyncio.sleep(.5)
        u.SystemLibrary.execute_console_command(world, 'Input.+key F 1')
        try:
            await asyncio.sleep(.14)
        finally:
            u.SystemLibrary.execute_console_command(world, 'Input.-key F')
        await asyncio.sleep(2)

    async def walk(x, y):
        loop = asyncio.get_running_loop()
        deadline = loop.time() + 12
        u.SystemLibrary.execute_console_command(world, 'Input.+key W 1')
        try:
            while loop.time() < deadline:
                p = pawn.get_actor_location()
                dx, dy = x - p.x, y - p.y
                if math.hypot(dx, dy) < 12:
                    pawn.character_movement.stop_movement_immediately()
                    return
                pawn.get_controller().set_control_rotation(R(0, 0, math.degrees(math.atan2(dy, dx))))
                await asyncio.sleep(.02)
        finally:
            u.SystemLibrary.execute_console_command(world, 'Input.-key W')
        raise AssertionError(f'Room {number}: route blocked before {(x, y)}, at {pawn.get_actor_location()}')

    await walk(center - 114, 40)
    await release(doors['Entry'])
    await walk(center - 114, -510)
    assert doors['Entry'].get_editor_property('bOpen'), f'Room {number}: entry did not open after push'
    await walk(center - 88, -600)
    await release(doors['Bathroom'])
    await walk(center - 88, -730)
    assert doors['Bathroom'].get_editor_property('bOpen'), f'Room {number}: bathroom did not open after push'
    await walk(center - 88, -800)
    pawn.get_controller().set_control_rotation(R(0, 0, 0))
    return {'room': number, 'walk': 'passed', 'position': str(pawn.get_actor_location())}


async def walk_fixture(number, bench=False):
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
    assert world and world.get_name().endswith('PinecrestMotel'), 'Start Pinecrest PIE first'
    pawn = u.GameplayStatics.get_player_character(world, 0)
    center = {101: -2970, 102: -2430, 103: -1890, 104: -1350, 105: -810,
              106: 810, 107: 1350, 108: 1890, 109: 2430}[number]
    pawn.character_movement.stop_movement_immediately()
    pawn.set_actor_location(V(center + 126, -170, 100) if bench else V(center - 88, -723, 100), False, True)
    pawn.get_controller().set_control_rotation(R(0, 0, 90 if bench else -90))
    await asyncio.sleep(.3)
    loop = asyncio.get_running_loop()
    deadline = loop.time() + 6
    u.SystemLibrary.execute_console_command(world, 'Input.+key W 1')
    try:
        while loop.time() < deadline:
            pos = pawn.get_actor_location()
            reached = pos.y > -136 if bench else pos.y < -793
            if reached:
                pawn.character_movement.stop_movement_immediately()
                pawn.get_controller().set_control_rotation(R(0, -35, 90 if bench else 0))
                return {'room': number, 'bench_walk' if bench else 'fixture_walk': 'passed', 'position': str(pos)}
            await asyncio.sleep(.02)
    finally:
        u.SystemLibrary.execute_console_command(world, 'Input.-key W')
    raise AssertionError(f'Room {number}: fixture approach blocked at {pawn.get_actor_location()}')


if __name__ == '__main__':
    if '-HubRestoreFab' in u.SystemLibrary.get_command_line():
        restore()
    else:
        print(build())
