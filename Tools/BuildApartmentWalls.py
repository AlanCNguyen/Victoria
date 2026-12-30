"""Rebuild the Apartment's interior walls, columns and screens as destructible assemblies.

Run in a commandlet: -run=pythonscript -script=<repo>/Tools/BuildApartmentWalls.py
Converts /Game/Maps/Apartment in place and does nothing once it has been converted.
"""
import unreal as u

LEVEL = '/Game/Maps/Apartment'
ROOT = '/Game/Apartment/DamageWalls/Meshes/'
WALLS = ('Divider', 'Bath', 'Bedroom', 'Closet', 'Storage', 'StoreSide', 'Utility', 'WetWall', 'WD', 'Linen')
V = u.Vector
lib = u.EditorAssetLibrary
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)


def asset(path):
    result = u.load_asset(path)
    assert result, path
    return result


def mesh(name, core, parts, jambs=()):
    """parts and jambs hold center/size. A damage layer gets one box; trim keeps the original jamb boxes."""
    path = ROOT + 'SM_Apt_Damage' + name
    dm = u.DynamicMesh()
    dm.enable_material_i_ds()
    materials = []
    for material, center, size in parts:
        if material not in materials:
            materials.append(material)
        options = u.GeometryScriptPrimitiveOptions()
        options.material_id = materials.index(material)
        dm.append_box(options, u.Transform(location=center), size.x, size.y, size.z,
                      origin=u.GeometryScriptPrimitiveOriginMode.CENTER)
    if lib.does_asset_exist(path):
        result = asset(path)
        _, outcome = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(
            dm, result, u.GeometryScriptCopyMeshToAssetOptions(), u.GeometryScriptMeshWriteLOD(), False)
    else:
        result, outcome = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(
            dm, path, u.GeometryScriptCreateNewStaticMeshAssetOptions())
    assert outcome == u.GeometryScriptOutcomePins.SUCCESS, path
    result.set_editor_property('static_materials', [
        u.StaticMaterial(material_interface=m, material_slot_name=m.get_name()) for m in materials])
    body = result.get_editor_property('body_setup')
    geometry = u.KAggregateGeom()
    if core:
        box = u.KBoxElem()
        _, center, size = parts[0]
        for key, value in dict(center=center, x=size.x, y=size.y, z=size.z).items():
            box.set_editor_property(key, value)
        geometry.set_editor_property('box_elems', [box])
        body.set_editor_property('phys_material', asset('/Game/Gameplay/Surfaces/PhysicalMaterials/PM_' + core))
    if jambs:
        geometry.set_editor_property('box_elems', list(jambs))
        body.set_editor_property('phys_material', asset('/Game/Gameplay/Surfaces/PhysicalMaterials/PM_WoodSoft'))
    body.set_editor_property('agg_geom', geometry)
    nanite = result.get_editor_property('nanite_settings')
    nanite.set_editor_property('enabled', True)
    result.set_editor_property('nanite_settings', nanite)
    result.set_editor_property('allow_cpu_access', True)
    assert lib.save_loaded_asset(result, False)
    return result


def trim_parts(source):
    """Baseboards and door trim: every 12-triangle box of the source that is not wall paint."""
    dm = u.DynamicMesh()
    u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(
        source, dm, u.GeometryScriptCopyMeshFromAssetOptions(), u.GeometryScriptMeshReadLOD())
    positions = u.GeometryScript_MeshQueries.get_all_vertex_positions(dm, False)
    positions = u.GeometryScript_List.convert_vector_list_to_array(
        next(x for x in positions if isinstance(x, u.GeometryScriptVectorList)))
    triangles = u.GeometryScript_MeshQueries.get_all_triangle_indices(dm, False)
    triangles = u.GeometryScript_List.convert_triangle_list_to_array(
        next(x for x in triangles if isinstance(x, u.GeometryScriptTriangleList)))
    parts = []
    for first in range(0, len(triangles), 12):
        slot = u.GeometryScript_Materials.get_triangle_material_id(dm, first)
        slot = slot[0] if isinstance(slot, tuple) else slot
        if slot == 0:
            continue
        points = [positions[i] for t in triangles[first:first + 12] for i in (t.x, t.y, t.z)]
        low = [min(getattr(p, a) for p in points) for a in 'xyz']
        high = [max(getattr(p, a) for p in points) for a in 'xyz']
        size = [b - a for a, b in zip(low, high)]
        if min(size) > .5:
            parts.append((source.get_material(slot), V(*[(a + b) / 2 for a, b in zip(low, high)]), V(*size)))
    return parts


# Label: screen centre, outward normal, half size (mesh space) and the slots that go dark.
ELECTRONICS = {
    'Media': ((-8, -1, 145), (1, 0, 0), (75.5, 42.5), [1, 2]),
    'OrbitMonitor': ((0, -1.8, .3), (0, -1, 0), (30, 16.9), [1, 3]),
    'DesktopPC': ((0, -23.6, 24), (0, -1, 0), (8, 18), [4, 5]),
}


def electronics(existing, chip):
    """Swap the fixed screens for breakable, penetrable ones that keep their mesh and collision."""
    plastic = asset('/Game/Gameplay/Surfaces/PhysicalMaterials/PM_Plastic')
    for name, (center, normal, half, slots) in ELECTRONICS.items():
        old = existing[name]
        device = actors.spawn_actor_from_class(u.VictoriaElectronics, old.get_actor_location(), old.get_actor_rotation())
        device.set_actor_label(name)
        component = device.static_mesh_component
        assert component.set_static_mesh(old.static_mesh_component.static_mesh)
        for slot, material in enumerate(old.static_mesh_component.get_materials()):
            component.set_material(slot, material)
        component.set_collision_profile_name(old.static_mesh_component.get_collision_profile_name())
        component.set_phys_material_override(plastic)
        for key, value in dict(screen_center=V(*center), screen_normal=V(*normal), screen_half_size=u.Vector2D(*half),
                               powered_slots=slots, dead_material=asset('/Game/Apartment/M_Apt_Tar'),
                               crack_material=asset('/Game/Apartment/M_Apt_Porcelain'),
                               shard_material=asset('/Game/Apartment/M_Apt_Glass'), shard_mesh=chip,
                               impact_sound=asset('/Game/BodycamFPSKIT/Demo/Lyra_Content/Audio/Sounds/Impacts/Lyra_ImpactGlass_01')
                               ).items():
            device.set_editor_property(key, value)
        assert actors.destroy_actor(old)


# Outer concrete shell and landing: recorded exceptions to the destructible interior wall rule.
PERIMETER = ('FlatNorth', 'FlatSouth', 'FlatEast', 'FlatWest', 'ThirdFloorLanding')


def columns(builtins, assembly):
    """Turn the full-height painted columns merged into the built-ins into hollow drywall."""
    source = builtins.static_mesh_component.static_mesh
    path = ROOT + 'SM_Apt_DamageBuiltIns'
    if lib.does_asset_exist(path):
        assert lib.delete_asset(path)
    result = lib.duplicate_asset(source.get_path_name().split('.')[0], path)
    body = result.get_editor_property('body_setup')
    geometry = body.get_editor_property('agg_geom')
    boxes = list(geometry.get_editor_property('box_elems'))
    tall = [b for b in boxes if b.get_editor_property('z') > 240]
    assert len(tall) == 4, len(tall)

    dm = u.DynamicMesh()
    u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(
        source, dm, u.GeometryScriptCopyMeshFromAssetOptions(), u.GeometryScriptMeshReadLOD())
    positions = u.GeometryScript_List.convert_vector_list_to_array(next(
        x for x in u.GeometryScript_MeshQueries.get_all_vertex_positions(dm, False)
        if isinstance(x, u.GeometryScriptVectorList)))
    triangles = u.GeometryScript_List.convert_triangle_list_to_array(next(
        x for x in u.GeometryScript_MeshQueries.get_all_triangle_indices(dm, False)
        if isinstance(x, u.GeometryScriptTriangleList)))

    def inside(point, box):
        center = box.get_editor_property('center')
        return all(abs(getattr(point, k) - getattr(center, k)) <= box.get_editor_property(k) / 2 + 3 for k in 'xyz')

    removed = 0
    for index, triangle in enumerate(triangles):
        corners = [positions[i] for i in (triangle.x, triangle.y, triangle.z)]
        if any(all(inside(p, box) for p in corners) for box in tall):
            u.GeometryScript_Materials.set_triangle_material_id(dm, index, 99, True)
            removed += 1
    assert removed == 4 * 156, removed
    u.GeometryScript_Materials.delete_triangles_by_material_id(dm, 99)
    _, outcome = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(
        dm, result, u.GeometryScriptCopyMeshToAssetOptions(), u.GeometryScriptMeshWriteLOD(), False)
    assert outcome == u.GeometryScriptOutcomePins.SUCCESS
    geometry.set_editor_property('box_elems', [b for b in boxes if b.get_editor_property('z') <= 240])
    body.set_editor_property('agg_geom', geometry)
    result.set_editor_property('static_materials', source.get_editor_property('static_materials'))
    assert lib.save_loaded_asset(result, False)
    component = builtins.static_mesh_component
    component.modify()
    assert component.set_static_mesh(result)

    built = 0
    for index, box in enumerate(tall):
        x, y, height = (box.get_editor_property(k) for k in 'xyz')
        center = builtins.get_actor_location() + box.get_editor_property('center')
        along_y = x <= y
        thickness, length = (x, y) if along_y else (y, x)
        assembly('Column_%d' % index, center, 0 if along_y else 90, length, height, thickness, True)
        assembly('Column_%d_Caps' % index, center, 90 if along_y else 0, thickness - 4, height, length, False)
        built += 2
    return built


def build():
    assert not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world(), 'Stop PIE first'
    assert levels.load_level(LEVEL)
    existing = {a.get_actor_label(): a for a in actors.get_all_level_actors()}
    if 'FlatDivider' not in existing:
        return u.log('APARTMENT WALLS BUILD PASS: already converted')
    paint, oak = asset('/Game/Apartment/M_Apt_Chalk'), asset('/Game/Apartment/M_Apt_Oak')
    chip = asset('/Game/Gameplay/Surfaces/Meshes/SM_Surface_Chip')
    panels = 0
    def assembly(label, center, yaw, length, height, thickness, studded):
        """Two 2 cm drywall faces on the outside of a hollow wall, centred on `center`."""
        axis = V(1, 0, 0) if yaw == 0 else V(0, 1, 0)
        face = mesh(label + '_Face', 'Drywall', [(paint, V(0, 0, 0), V(2, length, height))])
        actor = actors.spawn_actor_from_class(u.VictoriaDamageableWall, center - axis * (thickness / 2 - 1),
                                              u.Rotator(roll=0, pitch=0, yaw=yaw))
        actor.set_actor_label('DamageWall ' + label)
        actor.set_editor_property('tags', ['ApartmentDamageWall'])
        actor.wall_damage.set_editor_property('chip_mesh', chip)
        layers = [(actor.static_mesh_component, face, True), (actor.backing, face, True)]
        # A header over a doorway and a narrow return get no stud.
        if studded and length >= 40 and height >= 200:
            layers.append((actor.framing, mesh(label + '_Stud', 'WoodSoft',
                                               [(oak, V(0, 0, 0), V(min(thickness - 4.4, 9.6), 4, height))]), False))
        for component, part, grid in layers:
            component.modify()
            assert component.set_static_mesh(part)
            component.set_collision_profile_name('BlockAll')
            if grid:
                component.set_editor_property('component_tags', ['VictoriaWallGrid'])
        actor.backing.set_relative_location(V(thickness - 2, 0, 0), False, True)
        actor.framing.set_relative_location(V((thickness - 2) / 2, 0, 0), False, True)

    for name in PERIMETER:
        wall = existing[name]
        wall.modify()
        wall.set_editor_property('tags', list(wall.get_editor_property('tags')) + ['PerimeterWall'])
    for name in WALLS:
        wall = existing['Flat' + name]
        source = wall.static_mesh_component.static_mesh
        rotation = wall.get_actor_rotation()
        assert max(abs(rotation.roll), abs(rotation.pitch), abs(rotation.yaw)) < .01, name
        origin = wall.get_actor_location()
        boxes = source.get_editor_property('body_setup').get_editor_property('agg_geom').get_editor_property('box_elems')
        slabs = [b for b in boxes if 14 in (round(b.get_editor_property('x')), round(b.get_editor_property('y')))]
        for index, box in enumerate(slabs):
            x, y, height = (box.get_editor_property(k) for k in 'xyz')
            along_y = round(x) == 14
            assembly('%s_%d' % (name, index), origin + box.get_editor_property('center'),
                     0 if along_y else 90, y if along_y else x, height, 14, True)
            panels += 1
        parts = trim_parts(source)
        if parts:
            trim = actors.spawn_actor_from_class(u.StaticMeshActor, origin)
            trim.set_actor_label('DamageWall ' + name + '_Trim')
            component = trim.static_mesh_component
            jambs = [b for b in boxes if 14 not in (round(b.get_editor_property('x')), round(b.get_editor_property('y')))]
            assert component.set_static_mesh(mesh(name + '_Trim', None, parts, jambs))
            component.set_collision_profile_name('BlockAll' if jambs else 'NoCollision')
        assert actors.destroy_actor(wall)
    panels += columns(existing['BuiltIns'], assembly)
    electronics(existing, chip)
    assert levels.save_current_level()
    u.log('APARTMENT WALLS BUILD PASS: %d partitions, %d wall assemblies' % (len(WALLS), panels))


build()
