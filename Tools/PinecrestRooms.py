"""Furnish guest bays from the finished Room 106, after PinecrestScans.py."""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
from AuditSurfaces import audit
from PinecrestHub import LEVEL, PM, ROOT, actors, asset, fixed, lamp, loose, put, spawn


BASE = ('DoubleBed', 'WritingDesk', 'KitchenChair')
FIXTURES = ('East panel', 'West panel', 'Study wall', 'Landscape', 'Bench', 'Blinds',
            'Nightstand 1', 'Nightstand 2', 'Reading light 1', 'Reading light 2',
            'Wall clock', 'Desk lamp', 'Dresser', 'carpet')
PROPS = {'CRT':'Plastic', 'Radio':'WoodHard', 'Hardbacks':'Solid', 'Alarm':'MetalThin', 'Pen':'Plastic'}
LIGHTS = ('Main', 'Amber 1', 'Amber 2', 'Work light')
ITEMS = BASE + FIXTURES + tuple(PROPS) + LIGHTS
SEATING = ('Window chair 1', 'Window chair 2', 'Window table')
CHAIR_ROOMS = (101, 103, 105, 106, 108)
LOUNGE = ('TV console', 'Loveseat', 'End table', 'Lounge chair')


def rooms():
    # Use the existing room lights as anchors, skipping both reception bays.
    level = actors.get_all_level_actors()
    lights = {a.get_actor_label(): a for a in level if isinstance(a, u.PointLight)}
    for number in range(101, 110):
        prefix = f'Pinecrest {number} '
        center = lights[prefix+'Main'].get_actor_location()
        contents = {}
        for a in level:
            pos = a.get_actor_location()
            if abs(pos.x-center.x) >= 270 or not -640 < pos.y < 0:
                continue
            label = a.get_actor_label()
            key = label.removeprefix(prefix) if label.startswith(prefix) else label.removeprefix('Pinecrest ')
            if key in ITEMS or key in SEATING or key in LOUNGE or key in ('Media', 'Aubusson'):
                assert key not in contents, (number, key)
                contents[key] = a
        yield number, contents


def furnish():
    bays = dict(rooms())
    template = bays[106]
    assert set(template) == set(ITEMS)
    for key in ITEMS:
        expected = u.PointLight if key in LIGHTS else u.VictoriaLooseProp if key in PROPS else u.StaticMeshActor
        assert isinstance(template[key], expected), key
    for number, room in bays.items():
        if number == 106:
            continue
        assert set(room) - {'Aubusson'} == set(BASE + ('Media', 'Main')), number
        room['Dresser'] = room.pop('Media')
        if 'Aubusson' in room:
            room['carpet'] = room.pop('Aubusson')
        offset = room['Main'].get_actor_location() - template['Main'].get_actor_location()
        for key in ITEMS:
            source = template[key]
            dest = room.get(key)
            p = source.get_actor_location() + offset
            yaw = source.get_actor_rotation().yaw
            if key in LIGHTS:
                original = source.get_component_by_class(u.PointLightComponent)
                power = original.get_editor_property('intensity')
                temp = original.get_editor_property('temperature')
                if dest:
                    dest.modify()
                    light = dest.get_component_by_class(u.PointLightComponent)
                    light.modify()
                    light.set_intensity(power)
                    light.set_temperature(temp)
                else:
                    dest = lamp(f'{number} {key}',p.x,p.y,p.z,power,original.get_editor_property('attenuation_radius'),temp)
            elif key in PROPS:
                mesh = source.get_editor_property('visual').static_mesh
                support = p.z - mesh.get_bounds().box_extent.z - .15
                dest = loose(key,mesh,p.x,p.y,support,yaw,source.get_editor_property('mass_kg'),PROPS[key],number)
            elif isinstance(source, u.VictoriaImpactSurface):
                dest = fixed(key,source.static_mesh_component.static_mesh,p.x,p.y,p.z,yaw,number)
                if key == 'Wall clock':
                    dest.static_mesh_component.set_phys_material_override(asset(PM+'Plastic'))
            else:
                mesh = source.static_mesh_component
                if not dest:
                    assert key == 'carpet'
                    dest = spawn(u.StaticMeshActor,f'{number} carpet',p.x,p.y,p.z)
                comp = put(dest, mesh.static_mesh, p.x, p.y, p.z, yaw)
                comp.set_editor_property('override_materials', mesh.get_editor_property('override_materials'))
                if key in ('KitchenChair', 'WritingDesk', 'Dresser'):
                    comp.set_phys_material_override(asset(PM+('Fabric' if key == 'KitchenChair' else 'WoodHard')))
            dest.set_actor_label(f'Pinecrest {number} {key}')
            assert (dest.get_actor_location()-source.get_actor_location()-offset).length() < .01, (number,key)


def verify():
    bays = dict(rooms())
    upgraded = any('Window table' in room for room in bays.values())
    chair = 'Lounge chair' if 'Lounge chair' in bays[106] else 'Loveseat'
    lounge = any('TV console' in room for room in bays.values())
    for number, room in bays.items():
        expected = set(ITEMS)
        if lounge:
            expected.remove('Dresser')
            expected.update(('TV console', chair))
            if number in CHAIR_ROOMS:
                expected.add('End table')
        elif upgraded and number in CHAIR_ROOMS:
            expected.remove('Bench')
            expected.update(SEATING)
        assert set(room) == expected, (number, set(room) ^ expected)
        papers = {room[key].static_mesh_component.get_material(0)
                  for key in ('East panel', 'West panel', 'Study wall')}
        assert len(papers) == 1 and None not in papers, (number, papers)
        for key in expected.intersection(BASE + FIXTURES + SEATING + LOUNGE):
            comp = room[key].static_mesh_component
            ref = bays[102 if key=='Bench' else 106][key].static_mesh_component
            assert comp.static_mesh and comp.static_mesh == ref.static_mesh, (number, key)
            for i, material in enumerate(comp.get_materials()):
                if material != ref.get_material(i):
                    assert key in ('East panel', 'West panel', 'Study wall', 'carpet')
                    assert material and material.get_path_name().startswith('/Game/Env/Pinecrest/Finishes/')
        for key in PROPS:
            assert room[key].get_editor_property('visual').static_mesh, (number,key)
    zones = [a for a in actors.get_all_level_actors() if isinstance(a, u.TriggerBox)
             and a.actor_has_tag('PlayerSafeRoom')]
    assert sorted(a.get_actor_label() for a in zones) == ['Pinecrest Room 106', 'Pinecrest Room 106 bath']
    report = audit(ROOT.rstrip('/'))
    u.log_warning('GUEST ROOMS '+str(report))
    assert report['doors'] == 20 and report['loose_props'] == 45 and not report['review']


if __name__ == '__main__':
    cmd = u.SystemLibrary.get_command_line()
    assert '-run=pythonscript' in cmd.lower()
    saves = u.EditorLoadingAndSavingUtils
    world = saves.load_map(LEVEL)
    assert world
    wp = u.WorldPartitionBlueprintLibrary
    wp.pin_actors([d.guid for d in wp.get_actor_descs()])
    if '-VerifyRooms' not in cmd:
        furnish()
    verify()
    if '-VerifyRooms' not in cmd:
        packages = list(saves.get_dirty_map_packages()) + list(saves.get_dirty_content_packages())
        changed = [p for p in packages if 'PinecrestMotel' in p.get_path_name()]
        assert saves.save_packages(changed, True)
        u.log_warning('GUEST ROOMS saved '+str(len(changed)))
