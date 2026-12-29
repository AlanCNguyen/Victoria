import runpy
from pathlib import Path

import unreal as u


ROOT = '/Game/Env/WallDamage/'
LEVEL = '/Game/Maps/WallDamage'
PM = '/Game/Gameplay/Surfaces/PhysicalMaterials/PM_'
FINISH = '/Game/Env/Pinecrest/Finishes/MI_Pinecrest_'
lib = u.EditorAssetLibrary
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
V = u.Vector


def asset(path):
    result = u.load_asset(path)
    assert result, path
    return result


def models():
    module = runpy.run_path(str(Path(__file__).with_name('BuildPinecrest.py')))['module']
    module.__globals__['ROOT'] = ROOT + 'Meshes/'
    data = {
        'Facing': ('Drywall', 'Cream', (2, 260, 260)),
        'Backing': ('Drywall', 'Cream', (2, 260, 260)),
        'Stud': ('WoodSoft', 'Walnut', (8, 4, 260)),
        'Timber': ('WoodHard', 'Walnut', (4, 260, 260)),
        'HardCover': ('Concrete', 'Cream', (20, 260, 260)),
        'Floor': ('Concrete', 'Walnut', (1600, 1800, 20)),
        'Target': ('Solid', 'Walnut', (2, 80, 120)),
    }
    result = {}
    for name, (core, finish, size) in data.items():
        mesh = module('WallDamage' + name, core, [(FINISH + finish, 0, 0, 0, *size)])
        if not mesh.get_editor_property('allow_cpu_access'):
            mesh.set_editor_property('allow_cpu_access', True)
        assert lib.save_loaded_asset(mesh, False)
        result[name] = mesh
    chip = '/Game/Gameplay/Surfaces/Meshes/SM_Surface_Chip'
    if not lib.does_asset_exist(chip):
        assert lib.duplicate_asset('/Game/Apartment/SM_Apt_Chip', chip)
    result['Chip'] = asset(chip)
    return result


def target_class():
    path = ROOT + 'Blueprints/BP_WallDamage_Target'
    if not lib.does_asset_exist(path):
        factory = u.BlueprintFactory()
        factory.set_editor_property('parent_class', u.StaticMeshActor)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset('BP_WallDamage_Target', ROOT + 'Blueprints',
                                                               u.Blueprint, factory)
    else:
        bp = asset(path)
    subsystem = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    api = u.SubobjectDataBlueprintFunctionLibrary
    handles = subsystem.k2_gather_subobject_data_for_blueprint(bp)
    if not any(isinstance(api.get_object_for_blueprint(api.get_data(h), bp), u.VictoriaHealthComponent) for h in handles):
        handle, reason = subsystem.add_new_subobject(u.AddNewSubobjectParams(
            parent_handle=handles[0], new_class=u.VictoriaHealthComponent, blueprint_context=bp))
        assert not str(reason), reason
        subsystem.rename_subobject(handle, 'AC_Health')
    assert u.BlueprintEditorLibrary.compile_blueprint(bp)
    assert lib.save_loaded_asset(bp, False)
    return lib.load_blueprint_class(path)


def tuning():
    settings = asset('/Game/Gameplay/Surfaces/DA_Ballistics')
    settings.modify()
    wall = settings.get_editor_property('wall')
    for name, values in [('drywall', (1, 2.5, .12, 1.5, 2.4)), ('timber', (.7, 1.8, .05, 1, 1.875)), ('masonry', (1, 2, .08, .6, 1.3125))]:
        profile = wall.get_editor_property(name)
        for key, value in zip(('influence_radius', 'max_radius', 'growth_area', 'max_depth', 'radius_scale'), values):
            profile.set_editor_property(key, value)
        wall.set_editor_property(name, profile)
    for key, value in [('max_cuts_per_layer', 128), ('grid_cell_size', .25), ('max_grid_cells', 2097152), ('grid_tile_cells', 256), ('max_detached_pieces_per_layer', 32), ('max_detached_extent', 12), ('detached_seconds', 2.5)]:
        wall.set_editor_property(key, value)
    settings.set_editor_property('wall', wall)
    assert lib.save_loaded_asset(settings, False)
    u.log('WALL DAMAGE TUNING PASS: restrained punctures and bounded detached facing pieces')


def build():
    assert not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world(), 'Stop PIE first'
    tuning()
    meshes = models()
    if lib.does_asset_exist(LEVEL):
        assert levels.load_level(LEVEL)
    else:
        assert levels.new_level(LEVEL, False)
    existing = {a.get_actor_label(): a for a in actors.get_all_level_actors()}

    def put(cls, name, pos):
        label = 'WallDamage ' + name
        actor = existing.get(label)
        if actor is None:
            actor = actors.spawn_actor_from_class(cls, V(*pos))
            actor.set_actor_label(label)
        assert actor.get_class() == (cls.static_class() if isinstance(cls, type) else cls), label
        actor.modify()
        actor.set_actor_location(V(*pos), False, True)
        return actor

    def mesh(component, source):
        component.modify()
        if component.static_mesh != source:
            assert component.set_static_mesh(source)
        component.set_collision_profile_name('BlockAll')

    floor = put(u.StaticMeshActor, 'Floor', (400, 0, -10))
    mesh(floor.static_mesh_component, meshes['Floor'])
    for name, y, source in [('Sample', 0, 'Facing'), ('HardCover', 500, 'HardCover'), ('Timber', -500, 'Timber')]:
        wall = put(u.VictoriaDamageableWall, name, (400, y, 130))
        wall.set_editor_property('tags', ['WallDamage' + name])
        mesh(wall.static_mesh_component, meshes[source])
        wall.wall_damage.set_editor_property('chip_mesh', meshes['Chip'])
        if name == 'Sample':
            mesh(wall.backing, meshes['Backing'])
            wall.backing.set_relative_location(V(10, 0, 0), False, True)
            mesh(wall.framing, meshes['Stud'])
            wall.framing.set_relative_location(V(5, 0, 0), False, True)
    target = put(target_class(), 'Target', (700, 0, 155))
    target.set_editor_property('tags', ['WallDamageTarget'])
    mesh(target.static_mesh_component, meshes['Target'])
    put(u.PlayerStart, 'PlayerStart', (0, 0, 94))
    sun = put(u.DirectionalLight, 'Sun', (0, 0, 600))
    sun.set_actor_rotation(u.Rotator(pitch=-45, yaw=-30), False)
    sun.get_component_by_class(u.DirectionalLightComponent).set_intensity(8)
    sky = put(u.SkyLight, 'Sky', (0, 0, 500)).get_component_by_class(u.SkyLightComponent)
    sky.set_mobility(u.ComponentMobility.MOVABLE)
    sky.set_editor_property('real_time_capture', True)
    put(u.SkyAtmosphere, 'Atmosphere', (0, 0, 0))
    assert u.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    u.log('WALL DAMAGE BUILD PASS: layered drywall/stud, timber and painted concrete samples')


def grid_demo():
    assert not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world(), 'Stop PIE first'
    source = Path(u.Paths.project_content_dir()) / 'Maps/WallDamage.umap'
    original = source.read_bytes()
    tuning()
    assert levels.load_level(LEVEL)
    assert u.EditorLoadingAndSavingUtils.save_map(u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world(), '/Game/Maps/WallGrid')
    assert levels.load_level('/Game/Maps/WallGrid')
    wall = next(a for a in actors.get_all_level_actors() if a.actor_has_tag('WallDamageSample'))
    for component in (wall.static_mesh_component, wall.backing):
        component.modify()
        tags = list(component.get_editor_property('component_tags'))
        if 'VictoriaWallGrid' not in [str(t) for t in tags]:
            tags.append('VictoriaWallGrid')
        component.set_editor_property('component_tags', tags)
    wall.modify()
    assert levels.save_current_level()
    assert source.read_bytes() == original, 'WallGrid preparation modified the legacy map'
    u.log('WALL GRID DEMO PASS: separate opt-in WallGrid map; WallDamage remains unchanged')


if '-WallGridDemo' in u.SystemLibrary.get_command_line():
    grid_demo()
elif '-BuildWallDamage' in u.SystemLibrary.get_command_line():
    build()
elif '-WallDamageTuning' in u.SystemLibrary.get_command_line():
    tuning()
