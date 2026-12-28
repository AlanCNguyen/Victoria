"""Replace the first furniture pass's window chairs and TV dressers."""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
from BuildDoorHardware import read
from PinecrestFurniture import FINISH, FREE, model
from PinecrestHub import LEVEL, PM, ROOT, R, V, actors, asset, fixed, lib, me, put, save, tools
from PinecrestRooms import CHAIR_ROOMS, rooms, verify


# Local cm: top, base, center shelf and back, plus paired sides, dividers,
# doors and feet. Leave the two central cubbies open to impact traces.
CONSOLE_BOXES = [(0,0,60.05,155.8,53.8,1.3),(0,0,12.35,155.8,53.8,1.3),
                 (0,0,36.25,57.6,53.2,1.5),(0,-26.25,36.2,153.6,1.3,46.4)]
for side in (-1,1):
    CONSOLE_BOXES.extend([(side*77.35,0,36.2,1.1,53.8,46.4),
                          (side*29.5,.65,36.2,1.4,52.5,46.4),
                          (side*53.4,26.3,36.2,46.4,1,46.4)])
    for end in (-1,1):
        CONSOLE_BOXES.append((side*73,end*23,5.9,4,4,11.6))


def models():
    source = asset(FREE+'Classic_Leather_sofa_2')
    name = 'MI_Hub_Oxblood'
    path = ROOT+'Materials/'+name
    if not lib.does_asset_exist(path):
        mat = tools.create_asset(name,ROOT+'Materials',u.MaterialInstanceConstant,
                                 u.MaterialInstanceConstantFactoryNew())
        me.set_material_instance_parent(mat,source.get_material(0))
        mat.set_editor_property('phys_material',asset(PM+'Fabric'))
        mat.set_editor_property('override_phys_material',True)
        me.set_material_usage_override(mat,u.MaterialUsage.MATUSAGE_NANITE)
        me.update_material_instance(mat)
        save(mat)
    sofa = model('Loveseat',read(source),{'Leather':asset(path)},'Fabric',
                 [(0,3,23,190,106,38),(0,-43,67,178,30,57),
                  (-92,7,60,29,98,41),(92,7,60,29,98,41)])
    console = model('Console',read(asset('/Game/TableSet01/Meshes/Sm_TableFurniture05')),
                    {'Trim':asset('/Game/Apartment/M_Apt_Ink'),'Case':asset(FINISH+'Walnut'),
                     'Base':asset(FINISH+'Walnut'),'Doors':asset(FINISH+'Honey')},'WoodHard',CONSOLE_BOXES)
    return sofa,console


def place(sofa,console):
    bays = dict(rooms())
    bench = bays[102]['Bench'].static_mesh_component.static_mesh
    for number,room in bays.items():
        x = room['Main'].get_actor_location().x
        stand = room['Dresser']
        put(stand,console,x-227,-211,.3,-90)
        stand.set_actor_label(f'Pinecrest {number} TV console')
        tv = room['CRT']
        tv.modify()
        half = tv.get_editor_property('visual').static_mesh.get_bounds().box_extent
        assert half.x<26 and half.y<77
        tv.set_actor_location_and_rotation(V(x-227,-211,61.15+half.z),R(),False,True)
        # Reuse the external actors, keeping the aisle and both door sweeps clear.
        if number in CHAIR_ROOMS:
            seat = room['Window chair 1']
            put(seat,bench,x+130,-63,.3,90)
            seat.set_actor_scale3d(V(1,1,1))
            seat.set_actor_label(f'Pinecrest {number} Bench')
            end = room['Window table']
            end.modify()
            end.set_actor_location(V(x-213,-322,.3),False,True)
            end.set_actor_label(f'Pinecrest {number} End table')
            couch = room['Window chair 2']
            put(couch,sofa,x-210,-445,.3,-90)
            couch.set_actor_label(f'Pinecrest {number} Loveseat')
        else:
            couch = fixed('Loveseat',sofa,x-210,-445,.3,-90,number)
        scale = V(.82,.74,.87)
        b = sofa.get_bounds()
        couch.set_actor_scale3d(scale)
        couch.set_actor_location(V(x-210,-445,.3+(b.box_extent.z-b.origin.z)*scale.z),False,True)


if __name__ == '__main__':
    cmd = u.SystemLibrary.get_command_line()
    assert '-run=pythonscript' in cmd.lower()
    furniture = models()
    if '-HubRestoreFab' not in cmd:
        saves = u.EditorLoadingAndSavingUtils
        assert saves.load_map(LEVEL)
        wp = u.WorldPartitionBlueprintLibrary
        wp.pin_actors([d.guid for d in wp.get_actor_descs()])
        place(*furniture)
        verify()
        dirty = list(saves.get_dirty_map_packages())+list(saves.get_dirty_content_packages())
        changed = [p for p in dirty if 'PinecrestMotel' in p.get_path_name()]
        assert saves.save_packages(changed,True)
        u.log_warning('LOUNGE saved '+str(len(changed)))
