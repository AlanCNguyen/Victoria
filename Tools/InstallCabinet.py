"""Run via Unreal's PythonScript commandlet with -nullrhi after BakeCabinet.py."""
import os
from pathlib import Path

import unreal as u


root = '/Game/Apartment/Figures'
stage = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / 'Cabinet'
lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
me = u.MaterialEditingLibrary
u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')


def imported(filename):
    task = u.AssetImportTask()
    task.filename = str(stage / filename)
    task.destination_path = root
    task.automated = True
    task.replace_existing = True
    if filename.endswith('.fbx'):
        opt = u.FbxImportUI()
        opt.import_materials = opt.import_textures = opt.import_as_skeletal = False
        opt.automated_import_should_detect_type = False
        opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        data = opt.static_mesh_import_data
        data.set_editor_property('auto_generate_collision', False)
        data.set_editor_property('build_nanite', True)
        task.options = opt
        task.factory = u.FbxFactory()
    tools.import_asset_tasks([task])
    asset, = task.get_objects()
    return asset


def material(texture):
    name = 'M_Apt_Figure'
    if lib.does_asset_exist(root + '/' + name):
        m = lib.load_asset(root + '/' + name)
        if not m.get_editor_property('used_with_nanite'):
            m.modify()
            m.set_editor_property('used_with_nanite', True)
            assert lib.save_loaded_asset(m, False)
        return m
    m = tools.create_asset(name, root, u.Material, u.MaterialFactoryNew())
    m.set_editor_property('two_sided', True)
    m.set_editor_property('used_with_nanite', True)
    m.set_editor_property('blend_mode', u.BlendMode.BLEND_MASKED)
    m.set_editor_property('phys_material', lib.load_asset('/Game/Gameplay/Surfaces/PhysicalMaterials/PM_Plastic'))
    tex = me.create_material_expression(m, u.MaterialExpressionTextureSampleParameter2D, -400, 0)
    tex.set_editor_property('parameter_name', 'Atlas')
    tex.set_editor_property('texture', texture)
    assert me.connect_material_property(tex, 'RGB', u.MaterialProperty.MP_BASE_COLOR)
    assert me.connect_material_property(tex, 'A', u.MaterialProperty.MP_OPACITY_MASK)
    assert lib.save_loaded_asset(m, False)
    return m


def figure(name):
    tex = imported('T_' + name + '_D.png')
    tex.set_editor_property('srgb', True)
    tex.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_DEFAULT)
    assert lib.save_loaded_asset(tex, False)
    parent = material(tex)
    mi = 'MI_Apt_' + name
    instance = (lib.load_asset(root + '/' + mi) if lib.does_asset_exist(root + '/' + mi)
                else tools.create_asset(mi, root, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()))
    me.set_material_instance_parent(instance, parent)
    assert me.set_material_instance_texture_parameter_value(instance, 'Atlas', tex)
    me.update_material_instance(instance)
    assert lib.save_loaded_asset(instance, False)
    mesh = imported('SM_' + name + '.fbx')
    mesh.set_material(0, instance)
    u.log('CABINET ' + name + ' ' + str(mesh.get_bounds()))
    half = mesh.get_bounds().box_extent.z
    assert (7 < half < 9) if name == 'Plan1137' else (17 < half < 22)
    assert lib.save_loaded_asset(mesh, False)
    return mesh


world = u.EditorLoadingAndSavingUtils.load_map('/Game/Maps/Apartment')
ed = u.get_editor_subsystem(u.EditorActorSubsystem)
actors = {a.get_actor_label(): a for a in ed.get_all_level_actors()}
cabinet = actors['CollectorCabinet']
center, extent = cabinet.get_actor_bounds(False)
u.log('CABINET support ' + str((center, extent, cabinet.get_actor_rotation())))
assert extent.y > 60 and extent.x < 20
origin = cabinet.get_actor_location()
layout = [('SolarPrincess', 'Arisa', -37, -13), ('SignalPilot', 'Youko', 0, -3),
          ('FoxCourier', 'Emily', 37, 13)]
if os.getenv('VICTORIA_LOWER_ONLY'):
    layout = []
layout.append(('CometMidnight', 'Plan1137', 38, 175))
for old, name, offset, angle in layout:
    lower = name == 'Plan1137'
    support = origin.z + (58 if lower else 120) * cabinet.get_actor_scale3d().z + .16
    label = 'Cabinet_' + name
    actor = actors.get(label) or actors.get(old)
    mesh = figure(name)
    half = mesh.get_bounds().box_extent.z
    location = u.Vector(origin.x - 1.5, origin.y + offset, support + half)
    assert isinstance(actor, u.VictoriaLooseProp)
    actor.modify()
    actor.set_actor_label(label)
    actor.set_editor_property('tags', ['Loose', label, 'Breakable'])
    body = actor.get_editor_property('body')
    body.modify()
    body.set_box_extent(u.Vector(15.5, 8.6, half) if lower else u.Vector(7, 7, half), False)
    comp = actor.get_editor_property('visual')
    comp.modify()
    comp.set_editor_property('override_materials', [])
    comp.set_static_mesh(mesh)
    comp.set_relative_location(u.Vector(0, 0, -half), False, False)
    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    comp.set_editor_property('receives_decals', False)
    actor.set_actor_location_and_rotation(location, u.Rotator(0, 0, 90 + angle), False, True)
    u.log('CABINET ' + label + ' ' + str(actor.get_actor_bounds(False)))
mint = actors.get('Cabinet_Mint')
if mint and isinstance(mint, u.VictoriaLooseProp):
    assert mint.get_editor_property('visual').static_mesh.get_name() == 'SM_Mint'
    assert ed.destroy_actor(mint)
assert u.EditorLoadingAndSavingUtils.save_map(world, '/Game/Maps/Apartment')
