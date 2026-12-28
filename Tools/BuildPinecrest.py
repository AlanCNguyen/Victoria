"""Generate Pinecrest in a dedicated Unreal Python commandlet, on a fresh path."""
import random
from functools import lru_cache

import unreal as u


LEVEL = '/Game/Maps/PinecrestMotel'
ROOT = '/Game/Env/Pinecrest/Meshes/'
V, R = u.Vector, u.Rotator
lib = u.EditorAssetLibrary
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)


def begin():
    assert '-run=pythonscript' in u.SystemLibrary.get_command_line().lower()
    if lib.does_asset_exist(LEVEL):
        assert levels.load_level(LEVEL)
        descs = u.WorldPartitionBlueprintLibrary.get_actor_descs()
        assert not any(str(d.label).startswith('Pinecrest') for d in descs), 'Map already populated'
    else:
        assert levels.new_level(LEVEL, True)
    u.log_warning('MOTEL ' + str(editor.get_editor_world()))


@lru_cache(None)
def asset(path):
    obj = u.load_asset(path)
    assert obj, path
    return obj


def spawn(cls, label, x, y, z, yaw=0, pitch=0):
    a = actors.spawn_actor_from_class(cls, V(x, y, z), R(0, pitch, yaw))
    a.modify()
    a.set_actor_label('Pinecrest ' + label)
    return a


def place(mesh, label, x, y, z=0, yaw=0):
    a = spawn(u.StaticMeshActor, label, x, y, z, yaw)
    a.static_mesh_component.set_static_mesh(mesh)
    return a


def module(name, core, parts, rebuild=False):
    """Boxes are finish, center XYZ, full dimensions XYZ, optional roll and pitch."""
    path = ROOT + 'SM_Pinecrest_' + name
    existing = lib.does_asset_exist(path)
    if existing and not rebuild:
        return asset(path)
    dm = u.DynamicMesh()
    dm.enable_material_i_ds()
    slots, hulls = [], []
    for finish, x, y, z, w, d, h, *angles in parts:
        if finish not in slots:
            slots.append(finish)
        op = u.GeometryScriptPrimitiveOptions()
        op.material_id = slots.index(finish)
        p = V(x, y, z)
        r = R(*(angles + [0, 0])[:2], 0)
        dm.append_box(op, u.Transform(location=p, rotation=r), w, d, h,
                      origin=u.GeometryScriptPrimitiveOriginMode.CENTER)
        box = u.KBoxElem()
        for k, v in dict(center=p, rotation=r, x=w, y=d, z=h).items():
            box.set_editor_property(k, v)
        hulls.append(box)
    if existing:
        mesh = asset(path)
        assert [str(s.get_editor_property('material_slot_name')) for s in
                mesh.get_editor_property('static_materials')] == [k.split('/')[-1] for k in slots]
        _, result = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(
            dm, mesh, u.GeometryScriptCopyMeshToAssetOptions(), u.GeometryScriptMeshWriteLOD(), False)
    else:
        mesh, result = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(
            dm, path, u.GeometryScriptCreateNewStaticMeshAssetOptions())
    assert result == u.GeometryScriptOutcomePins.SUCCESS
    mesh.set_editor_property('static_materials', [
        u.StaticMaterial(material_interface=asset('/Game/Apartment/M_Apt_' + k if not k.startswith('/') else k),
                         material_slot_name=k.split('/')[-1]) for k in slots])
    body = mesh.get_editor_property('body_setup')
    agg = u.KAggregateGeom()
    agg.set_editor_property('box_elems', hulls)
    body.set_editor_property('agg_geom', agg)
    body.set_editor_property('phys_material', asset('/Game/Gameplay/Surfaces/PhysicalMaterials/PM_' + core))
    nanite = mesh.get_editor_property('nanite_settings')
    nanite.set_editor_property('enabled', True)
    mesh.set_editor_property('nanite_settings', nanite)
    assert lib.save_loaded_asset(mesh, False)
    return mesh


def kit(rebuild_casings=False):
    # Positive Y faces the road. Each 5.4 m bay has a recessed bathroom at the back.
    shapes = {
        'Facade': ('Brick', [
            ('Chalk', -222, 0, 150, 96, 16, 300), ('Chalk', -114, 0, 262, 120, 16, 76),
            ('Chalk', -9, 0, 150, 90, 16, 300), ('Chalk', 243, 0, 150, 54, 16, 300),
            ('Chalk', 126, 0, 48, 180, 16, 96), ('Chalk', 126, 0, 262, 180, 16, 76),
            *[('Rust', x, 9, 45, w, 3, 90) for x, w in [(-222, 96), (108, 324)]],
            *[('Linen', x, 11, 92, w, 6, 5) for x, w in [(-222, 96), (108, 324)]],
            *[('Linen', x, 11, z, w, 1, 1) for x, w in [(-222, 96), (108, 324)]
              for z in range(9, 90, 9)]]),
        'Window': ('Glass', [('Slate', 0, 0, 160, 180, 1.5, 128)]),
        'Drapes': ('Fabric', [
            ('Velour', x, -12-(j % 2)*3, 158, 8, 5, 162)
            for j, x in enumerate(range(-94, 95, 7)) if abs(x) > 44]),
        'Gable': ('WoodSoft', [
            ('Bone', 0, -390, 318+i*6, 10, 1240-i*68, 6) for i in range(19)]),
        'Boundary': ('WoodHard', [
            ('Walnut', 0, 0, 90, 2000, 12, 220),
            *[('Ash', x, 0, 95, 22, 26, 230) for x in range(-900, 1000, 200)]]),
        'Casings': ('WoodHard', [
            # Stand proud of the 14 cm sill cap and 11.5 cm siding strips.
            # Return the jambs and underside 5 mm into the rough opening.
            *[('Wainscot', x, 1.5, 111.75, 8.5, 27, 223.5) for x in (-177.75, -50.25)],
            ('Wainscot', -114, 1.5, 227.75, 144, 27, 8.5),
            *[('SoftWhite', x, 0, 160, 6, 21, 128) for x in (36, 126, 216)],
            *[('SoftWhite', 126, 0, z, 192, 22, 6) for z in (96, 224)],
            ('SoftWhite', 126, 0, 188, 180, 6, 4), ('Walnut', 126, 6, 93, 204, 24, 5),
            ('Graphite', -9, 11, 159, 60, 5, 31), ('Graphite', -9, 14, 212, 20, 14, 34),
            ('Bulb', -9, 22, 212, 14, 6, 25)]),
        'Divider': ('Drywall', [('Bone', 0, 0, 150, 14, 884, 300),
                                 ('Walnut', 0, 0, 7, 18, 884, 14)]),
        'Bath': ('Plaster', [('Glaze', -205, 0, 150, 130, 14, 300),
                             ('Glaze', -88, 0, 262, 104, 14, 76),
                             ('Glaze', 117, 0, 150, 306, 14, 300),
                             ('Glaze', 48, -125, 150, 14, 236, 300),
                             ('Glaze', -107, -250, 150, 326, 14, 300)]),
        'Floor': ('Concrete', [('Oak', 0, -445, -15, 540, 910, 30),
                               ('Glaze', -110, -766, .2, 300, 228, .4)]),
        'Ceiling': ('Plaster', [('Chalk', 0, -352, 308, 540, 1110, 16),
                                ('Bulb', 0, -310, 298, 48, 48, 4)]),
        'Roof': ('MetalThin', [
            ('Rust', 0, -50, 374, 540, 692, 14, 10),
            ('Rust', 0, -730, 374, 540, 692, 14, -10),
            ('Wine', 0, -390, 436, 540, 24, 12),
            ('Wainscot', 0, 289, 309, 540, 15, 22),
            ('Chalk', 0, 288, 295, 540, 16, 6),
            *[('Wine', x, -50, 382, 3, 690, 3, 10) for x in range(-255, 270, 45)]]),
        'Walk': ('Concrete', [('Linen', 0, 136, -11, 539.8, 252, 22),
                              ('Mustard', 0, 262, -6, 539.8, 2, 12)]),
        'Column': ('WoodHard', [('Wainscot', 0, 0, 149, 15, 15, 298),
                                ('Chalk', 0, 0, 37, 24, 24, 74),
                                ('Rust', 0, 0, 75, 27, 27, 5)]),
        'Reception': ('WoodHard', [('Walnut', 0, 0, 53, 390, 58, 106),
                                   ('Wainscot', 0, 31, 52, 374, 5, 88),
                                   ('Ash', 0, 0, 109, 405, 76, 6),
                                   ('Walnut', -164, -113, 53, 62, 168, 106),
                                   ('Ash', -164, -119, 109, 76, 162, 6)]),
        'Marquee': ('WoodHard', [
            ('Chalk', 0, 0, 110, 830, 44, 220),
            *[('Chalk', 0, 0, 224+i*8, 820-i*54, 44, 8) for i in range(15)],
            *[('Wine', s*215, 0, 283, 460, 76, 17, 0, -s*16) for s in (-1, 1)],
            ('Wainscot', 0, 0, 0, 860, 60, 18),
            *[('Bulb', x, 32, 0, 8, 6, 8) for x in range(-405, 406, 30)]]),
        'Ground': ('Solid', [('/Game/Env/Materials/MI_Forest', 0, 0, -72, 40000, 40000, 100)]),
        'Court': ('Concrete', [('Graphite', 0, 0, -20, 7800, 1890, 16)]),
        'Stall': ('Concrete', [('Linen', 0, 0, 0, 8, 515, 1),
                               ('Linen', 135, -205, 7, 166, 16, 14)]),
        'Highway': ('Concrete', [('Tar', 0, 0, -20, 40000, 820, 16),
                                 *[('Slate', 0, s*535, -20, 40000, 250, 16) for s in (-1, 1)],
                                 *[('Linen', 0, s*394, -11.7, 40000, 10, .6) for s in (-1, 1)],
                                 *[('Mustard', 0, s*10, -11.7, 40000, 9, .6) for s in (-1, 1)]]),
    }
    if rebuild_casings:
        return module('Casings', *shapes['Casings'], rebuild=True)
    return {k: module(k, *spec) for k, spec in shapes.items()}


def door(label, x, y, bath=False):
    a = spawn(lib.load_blueprint_class('/Game/Blueprints/BP_Door'), label, x, y, 1, -90)
    a.set_editor_property('OpenAngle', 98.)
    a.set_editor_property('DoorAsset', asset('/Game/Apartment/SM_Apt_' + ('PrivacyBath' if bath else 'ThreeB')))
    leaf = next(c for c in a.get_components_by_class(u.StaticMeshComponent) if c.get_name() == 'DoorMesh')
    center = u.SystemLibrary.get_component_bounds(leaf)[0]
    a.set_actor_location(a.get_actor_location() + V(x, y, 112) - center, False, True)
    area = a.get_component_by_class(u.ChildActorComponent)
    area.modify()
    area.set_relative_scale3d(V(1, 4 if bath else 4.6, 8.8))
    assert abs(u.SystemLibrary.get_component_bounds(leaf)[0].x - x) < 1


def lettering(text, x, y, z, size, color=(255, 237, 182)):
    a = spawn(u.TextRenderActor, text, x, y, z, 90)
    c = a.get_component_by_class(u.TextRenderComponent)
    c.set_horizontal_alignment(u.HorizTextAligment.EHTA_CENTER)
    c.set_vertical_alignment(u.VerticalTextAligment.EVRTA_TEXT_CENTER)
    c.set_world_size(size)
    c.set_text_render_color(u.Color(r=color[0], g=color[1], b=color[2], a=255))
    c.set_text(text)


def lamp(label, x, y, z, power, radius, temperature):
    a = spawn(u.PointLight, label, x, y, z)
    c = a.get_component_by_class(u.PointLightComponent)
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_editor_property('intensity_units', u.LightUnits.CANDELAS)
    c.set_intensity(power)
    c.set_attenuation_radius(radius)
    c.set_source_radius(12)
    c.set_editor_property('use_temperature', True)
    c.set_temperature(temperature)
    c.set_cast_shadows(False)
    return a


def safe_area(name, x, y, width, depth):
    zone = spawn(u.TriggerBox, name, x, y, 150)
    zone.set_editor_property('tags', ['PlayerSafeRoom'])
    c = zone.get_component_by_class(u.BoxComponent)
    c.modify()
    c.set_box_extent(V(width/2, depth/2, 150), True)
    c.set_collision_profile_name('Trigger')
    c.set_editor_property('generate_overlap_events', True)


def build():
    meshes = kit()

    def put(name, x, y=0, z=0, yaw=0):
        return place(meshes[name], name, x, y, z, yaw)

    def furniture(name, x, y, yaw=0):
        return place(asset('/Game/Apartment/SM_Apt_' + name), name, x, y, 0, yaw)

    put('Ground', 0)
    put('Court', -270, 1207)
    put('Highway', 0, 2812)
    for x in (-3240, 2700):
        put('Gable', x)
    for p in range(-19000, 20000, 2000):
        for side in (-19985, 19985):
            put('Boundary', p, side, -15)
            put('Boundary', side, p, -15, 90)
    for x in range(-3240, 2700, 270):
        if not -540 <= x < 540:
            put('Stall', x, 590, -12)
    for x in range(-3240, 2701, 540):
        if x:
            put('Divider', x, -450)
            put('Column', x, 188)

    for i in range(11):
        x = -2970 + 540*i
        office = i in (5, 6)
        number = 101 + i - (2 if i > 6 else 0)
        label = ('OFFICE' if i == 5 else 'LOBBY') if office else str(number)
        for part in ('Floor', 'Ceiling', 'Roof', 'Walk', 'Facade', 'Casings'):
            put(part, x)
        put('Window', x+126)
        put('Drapes', x+126)
        lettering(label, x-9, 14, 159, 14 if office else 22)
        door('Entry ' + label, x-114, 0)
        lamp(label + ' Porch', x-9, 44, 212, 4, 225, 2600)
        lamp(label + ' Main', x, -310, 263, 45, 490, 3400 if i % 2 else 3000)
        if office:
            place(module('LobbyBack', 'Brick', [('Bone', 0, 0, 150, 540, 16, 300)]),
                  'Office wall', x, -892)
            continue
        put('Bath', x, -642)
        door('Bathroom ' + label, x-88, -642, True)
        lamp(label + ' Bath', x-95, -760, 246, 45, 245, 4300)
        furniture('WC', x-206, -820)
        furniture('Washstand', x+8, -808, 180)
        furniture('DoubleBed', x+136, -300, 90)
        furniture('WritingDesk', x-217, -342, 90)
        furniture('KitchenChair', x-147, -342, -90)
        furniture('Media', x-228, -535)
        if i in (1, 3, 7, 9):
            furniture('Aubusson', x+30, -490)
        if number == 106:
            safe_area('Room 106', x, -325, 526, 634)
            safe_area('Room 106 bath', x-111, -763, 304, 242)
            lettering('SAFE ROOM', x-114, 14, 261, 24, (14, 65, 58))

    put('Reception', -192, -408)
    furniture('WritingDesk', -249, -840, 180)
    furniture('KitchenChair', -245, -768)
    furniture('Settee', 475, -331, -90)
    furniture('Aubusson', 271, -333)
    furniture('Settee', 270, -824, 180)
    lettering('CHECK IN   /   ROOM 106  >', -192, -370, 70, 22)
    put('Marquee', 0, 238, 332)
    lettering('P I N E C R E S T', 0, 262, 513, 65, (23, 72, 62))
    lettering('M O T E L', 0, 262, 409, 142, (182, 14, 5))
    spawn(u.PlayerStart, 'Arrival', 0, 2070, 90, -90, 2)

    rng = random.Random(104)
    for i in range(360):
        x, y = rng.uniform(-18400, 18400), rng.uniform(-18400, 18400)
        if abs(y-2812) < 1100 or (-4350 < x < 3950 and -1650 < y < 2300):
            continue
        kind = rng.choice(('OakA', 'OakB', 'PineA', 'PineB', 'PineC'))
        tree = place(asset('/Game/Env/Meshes/SM_' + kind), kind, x, y, -25, rng.uniform(0, 360))
        tree.static_mesh_component.set_phys_material_override(
            asset('/Game/Gameplay/Surfaces/PhysicalMaterials/PM_WoodHard'))
    sun = spawn(u.DirectionalLight, 'Evening sun', 0, 0, 900, -124, -22)
    light = sun.get_component_by_class(u.DirectionalLightComponent)
    light.set_mobility(u.ComponentMobility.MOVABLE)
    light.set_editor_property('atmosphere_sun_light', True)
    light.set_intensity(1.25)
    light.set_light_color(u.LinearColor(1, .9, .77, 1))
    spawn(u.SkyAtmosphere, 'Sky', 0, 0, 0)
    sky = spawn(u.SkyLight, 'Ambient', 0, 0, 600).get_component_by_class(u.SkyLightComponent)
    sky.set_mobility(u.ComponentMobility.MOVABLE)
    sky.set_editor_property('real_time_capture', True)
    fog = spawn(u.ExponentialHeightFog, 'Haze', 0, 0, -20)
    fog.get_component_by_class(u.ExponentialHeightFogComponent).set_fog_density(.025)
    u.log_warning('MOTEL saving ' + str(len(actors.get_all_level_actors())))
    saves = u.EditorLoadingAndSavingUtils
    packages = list(saves.get_dirty_map_packages()) + list(saves.get_dirty_content_packages())
    assert saves.save_packages([p for p in packages if 'PinecrestMotel' in p.get_path_name()], True)
    u.log_warning('MOTEL saved')


if __name__ == '__main__':
    begin()
    build()
