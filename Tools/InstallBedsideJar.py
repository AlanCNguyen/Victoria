"""Import the baked bedside prop and place it as a single loose glass object."""
from pathlib import Path

import unreal as u


root = '/Game/Apartment/BedsideJar'
stage = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / 'Cabinet'
lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
me = u.MaterialEditingLibrary
mp = u.MaterialProperty
u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')


def import_asset(filename):
    task = u.AssetImportTask()
    task.filename = str(stage / filename)
    task.destination_path = root
    task.automated = task.replace_existing = True
    if filename.endswith('.fbx'):
        opt = u.FbxImportUI()
        opt.import_materials = opt.import_textures = opt.import_as_skeletal = False
        opt.automated_import_should_detect_type = False
        opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        opt.static_mesh_import_data.set_editor_property('auto_generate_collision', False)
        opt.static_mesh_import_data.set_editor_property('build_nanite', False)
        task.options = opt
        task.factory = u.FbxFactory()
    tools.import_asset_tasks([task])
    asset, = task.get_objects()
    return asset


def finish(part):
    name = 'M_Jar' + part
    path = root + '/' + name
    m = lib.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset(
        name, root, u.Material, u.MaterialFactoryNew())
    m.modify()
    me.delete_all_material_expressions(m)
    physical = {'Glass': 'Glass', 'Girl': 'Plastic', 'Lid': 'WoodHard'}[part]
    m.set_editor_property('phys_material', lib.load_asset('/Game/Gameplay/Surfaces/PhysicalMaterials/PM_' + physical))

    def node(cls, x, y):
        return me.create_material_expression(m, cls, x, y)

    if part == 'Glass':
        m.set_editor_property('blend_mode', u.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property('translucency_lighting_mode', u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        color = node(u.MaterialExpressionConstant3Vector, -450, 0)
        color.set_editor_property('constant', u.LinearColor(.52, .76, .79, 1))
        fresnel = node(u.MaterialExpressionFresnel, -480, 300)
        fresnel.set_editor_property('exponent', 2.8)
        fresnel.set_editor_property('base_reflect_fraction', .075)
        assert me.connect_material_property(fresnel, '', mp.MP_OPACITY)
        assert me.connect_material_property(color, '', mp.MP_BASE_COLOR)
    else:
        tex = import_asset('T_Jar' + part + '_D.png')
        tex.set_editor_property('srgb', True)
        assert lib.save_loaded_asset(tex, False)
        color = node(u.MaterialExpressionTextureSample, -430, 0)
        color.set_editor_property('texture', tex)
        assert me.connect_material_property(color, 'RGB', mp.MP_BASE_COLOR)
    rough = node(u.MaterialExpressionConstant, -190, 230)
    rough.set_editor_property('r', {'Glass': .12, 'Girl': .46, 'Lid': .68}[part])
    assert me.connect_material_property(rough, '', mp.MP_ROUGHNESS)
    assert lib.save_loaded_asset(m, False)
    return m


world = u.EditorLoadingAndSavingUtils.load_map('/Game/Maps/Apartment')
ed = u.get_editor_subsystem(u.EditorActorSubsystem)
actors = {a.get_actor_label(): a for a in ed.get_all_level_actors()}
mesh = import_asset('SM_BedsideJar.fbx')
slots = [str(slot.material_slot_name) for slot in mesh.get_editor_property('static_materials')]
u.log('JAR slots ' + str(slots))
assert sorted(slots) == ['Girl', 'Glass', 'Lid']
for i, part in enumerate(slots):
    mesh.set_material(i, finish(part))
assert lib.save_loaded_asset(mesh, False)

# Window-side nightstand: clear the lamp foot and keep the jar on its tabletop.
half = mesh.get_bounds().box_extent.z
assert 12 < half < 13
location = u.Vector(51, 825, 58.16 + half)
actor = actors.get('BedsideJar') or ed.spawn_actor_from_class(u.VictoriaLooseProp, location)
actor.modify()
actor.set_actor_label('BedsideJar')
actor.set_actor_location_and_rotation(location, u.Rotator(0, 0, -101), False, True)
actor.set_editor_property('tags', ['Loose', 'BedsideJar', 'Breakable'])
actor.set_editor_property('mass_kg', 1.1)
actor.set_editor_property('fragment_mesh', lib.load_asset('/Game/Apartment/SM_Apt_Chip'))
actor.set_editor_property('fragment_material', lib.load_asset('/Game/Apartment/M_Apt_Glass'))
actor.set_editor_property('break_sound', actors['BedroomVase'].get_editor_property('break_sound'))
actor.set_editor_property('break_speed', 210.)
body = actor.get_editor_property('body')
body.modify()
body.set_box_extent(u.Vector(8.6, 8.6, half), False)
body.set_phys_material_override(lib.load_asset('/Game/Gameplay/Surfaces/PhysicalMaterials/PM_Glass'))
visual = actor.get_editor_property('visual')
visual.modify()
visual.set_static_mesh(mesh)
visual.set_relative_location(u.Vector(0, 0, -half), False, False)
visual.set_editor_property('receives_decals', False)
assert u.EditorLoadingAndSavingUtils.save_map(world, '/Game/Maps/Apartment')
