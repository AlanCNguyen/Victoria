"""Audit a whole map for destructible walls and doors, object hit feedback and breakable screens. Read-only.

Run in a commandlet: -run=pythonscript -script=<repo>/Tools/AuditDestructibles.py -DestructibleMap=/Game/Maps/MyMap
Every actor is loaded first, including all World Partition cells; an actor that fails to load fails the audit.

- Walls: blocking boxes at least 240 cm tall and 40 cm long are damage-ready assemblies, or tagged
  PerimeterWall (outer shell) or SolidStructure (recorded exception).
- Low objects: thin, long blocking boxes under 240 cm may be low walls or furniture panels; they are
  listed for review.
- Doors: CPU-readable leaf and penetrable core, or tagged Bulletproof.
- Objects, props and posters of any height: every visible finish has a physical material (its own, the
  mesh core or a component override). Untyped finishes only take a generic mark and are reported for information.
- Clutter: loose props break (fragment mesh) or are tagged Sturdy. Merged scenery clutter must be tagged
  VictoriaClutter, which the audit cannot detect for you.
- Screens: anything named like a TV, monitor or computer is a configured AVictoriaElectronics, or is
  tagged NoScreen. A screen with an unrelated name is not detected.
Characters are not judged (health system). Actors spawned during play are not in the saved map.
"""
import json
import re
from pathlib import Path

import unreal as u

EXCEPTIONS = ('PerimeterWall', 'SolidStructure')
PENETRABLE = ('10', '11', '12', '13')
SCREEN = re.compile(r'(?<![a-z])(tv|pc)(?![a-z])|televis|monitor|screen|computer|desktop|laptop|media|tablet', re.I)


def load_all():
    """Returns (number of placed actors, the ones that did not load)."""
    editor = u.get_editor_subsystem(u.EditorActorSubsystem)
    descs = u.WorldPartitionBlueprintLibrary.get_actor_descs()
    if descs is None:  # Not World Partition: opening the level loads everything.
        return len(editor.get_all_level_actors()), []
    descs = descs[1] if isinstance(descs, tuple) else descs
    u.WorldPartitionBlueprintLibrary.load_actors([d.guid for d in descs])
    names = {a.get_name() for a in editor.get_all_level_actors()}
    return len(descs), [str(d.label) for d in descs if str(d.name) not in names]


def surface_number(physical):
    if not physical:
        return ''
    text = str(physical.get_editor_property('surface_type'))
    found = re.search(r'SURFACE_?(?:TYPE)?(\d+)', text.upper())
    return found.group(1) if found else ''


def core_of(mesh):
    body = mesh.get_editor_property('body_setup')
    return body.get_editor_property('phys_material') if body else None


def door_problem(actor):
    if actor.actor_has_tag('Bulletproof'):
        return None
    leaf = actor.get_editor_property('DoorAsset')
    # Play swaps hardware doors to a stripped, damage-ready leaf.
    hardware = u.load_asset('/Game/Apartment/Hardware/DA_DoorHardware')
    for part in hardware.get_editor_property('parts') if hardware else []:
        if part.get_editor_property('source') == leaf:
            leaf = part.get_editor_property('leaf')
    if leaf and leaf.get_editor_property('allow_cpu_access') and surface_number(core_of(leaf)) in PENETRABLE:
        return None
    return 'leaf=%s' % (leaf.get_name() if leaf else None)


def audit(level):
    assert u.get_editor_subsystem(u.LevelEditorSubsystem).load_level(level), level
    total, missing = load_all()
    fail = {'unloaded': missing, 'walls': [], 'doors': [], 'screens': [], 'clutter': []}
    untyped = {}
    review, counts = [], {'actors': total, 'doors': 0, 'meshes': 0, 'characters_skipped': 0}
    for actor in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        label = actor.get_actor_label()
        if isinstance(actor, u.Pawn):
            counts['characters_skipped'] += 1
            continue
        if actor.get_class().get_name() == 'BP_Door_C':
            counts['doors'] += 1
            problem = door_problem(actor)
            if problem:
                fail['doors'].append('%s: %s' % (label, problem))
            continue
        if isinstance(actor, u.VictoriaDamageableWall) or actor.get_editor_property('hidden'):
            continue
        if (isinstance(actor, u.VictoriaLooseProp) and not actor.get_editor_property('fragment_mesh')
                and not actor.actor_has_tag('Sturdy')):
            fail['clutter'].append('%s: loose item neither breaks nor is tagged Sturdy' % label)
        electronics = isinstance(actor, u.VictoriaElectronics)
        if electronics:
            half = actor.get_editor_property('screen_half_size')
            if not (half.x > 0 and half.y > 0 and actor.get_editor_property('crack_material')
                    and actor.get_editor_property('dead_material')):
                fail['screens'].append('%s: screen or damage materials not configured' % label)
        for component in actor.get_components_by_class(u.StaticMeshComponent):
            mesh = component.static_mesh
            if not mesh or not component.get_editor_property('visible') or component.get_editor_property('hidden_in_game'):
                continue
            counts['meshes'] += 1
            if not electronics and not actor.actor_has_tag('NoScreen') and SCREEN.search(label + ' ' + mesh.get_name()):
                fail['screens'].append('%s: %s is not breakable electronics' % (label, mesh.get_name()))
            override = component.get_editor_property('body_instance').get_editor_property('phys_material_override')
            if not actor.actor_has_tag('NoHitMarks') and not surface_number(override) and not surface_number(core_of(mesh)):
                for material in component.get_materials():
                    if material and not surface_number(material.get_physical_material()):
                        untyped.setdefault(mesh.get_name(), set()).add(material.get_name())

            body = mesh.get_editor_property('body_setup')
            if (not body or any(actor.actor_has_tag(t) for t in EXCEPTIONS) or isinstance(actor, u.VictoriaLooseProp)
                    or component.get_collision_enabled() == u.CollisionEnabled.NO_COLLISION):
                continue
            scale = component.get_world_scale()
            for box in body.get_editor_property('agg_geom').get_editor_property('box_elems'):
                x = box.get_editor_property('x') * abs(scale.x)
                y = box.get_editor_property('y') * abs(scale.y)
                z = box.get_editor_property('z') * abs(scale.z)
                entry = '%s: %s %.0f x %.0f x %.0f' % (label, mesh.get_name(), x, y, z)
                if z >= 240 and max(x, y) >= 40:
                    fail['walls'].append(entry)
                elif 60 <= z < 240 and min(x, y) <= 20 and max(x, y) >= 60:
                    review.append(entry)

    status = 'failed' if any(fail.values()) else 'review' if review else 'passed'
    report = {'map': level, 'status': status, 'checked': counts, 'failures': fail, 'low_object_review': review,
              'generic_mark_finishes': {name: sorted(materials) for name, materials in sorted(untyped.items())}}
    (Path(u.Paths.project_saved_dir()) / 'DestructibleAudit.json').write_text(json.dumps(report, indent=2))
    u.log('DESTRUCTIBLE AUDIT %s %s: actors=%d meshes=%d doors=%d unloaded=%d walls=%d bad_doors=%d '
          'generic_mark_meshes=%d screens=%d low_review=%d clutter=%d' %
          (status.upper(), level, total, counts['meshes'], counts['doors'], len(missing), len(fail['walls']),
           len(fail['doors']), len(untyped), len(fail['screens']), len(review), len(fail['clutter'])))
    return report


match = re.search(r'-DestructibleMap=(\S+)', u.SystemLibrary.get_command_line())
if match:
    audit(match.group(1))
