"""Make the Apartment's clutter destructible. Idempotent.

Run in a commandlet: -run=pythonscript -script=<repo>/Tools/InstallClutter.py
Loose items break in one hit; merged set-dressing meshes lose the item that is hit; furniture stays sturdy.
"""
import unreal as u

MERGED = ('HotBirdDinner', 'DinnerParty', 'CoffeeMess', 'ChickenCrumbs', 'PCMeal', 'Wrappers', 'Errands',
          'PrepMess', 'LastNight', 'InputDevices')
STURDY = ('painted_wooden_chair_01_mesh', 'SM_Apt_SwivelChair')

levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
assert levels.load_level('/Game/Maps/Apartment')
actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
chip = u.load_asset('/Game/Apartment/SM_Apt_Chip')
merged, loose = [], 0


def tag(actor, name):
    tags = list(actor.get_editor_property('tags'))
    if name not in [str(t) for t in tags]:
        actor.modify()
        actor.set_editor_property('tags', tags + [name])


for actor in actors:
    if isinstance(actor, u.VictoriaLooseProp):
        mesh = actor.get_editor_property('visual').static_mesh
        if mesh.get_name() in STURDY:
            tag(actor, 'Sturdy')
        elif not actor.get_editor_property('fragment_mesh'):
            actor.modify()
            actor.set_editor_property('fragment_mesh', chip)
            actor.set_editor_property('fragment_material', actor.get_editor_property('visual').get_material(0))
            actor.set_editor_property('durability', 1.)
            # Shot, not dropped: a knocked-over can must not burst.
            actor.set_editor_property('break_speed', 0.)
            loose += 1
        if mesh.get_name() not in STURDY and actor.get_editor_property('fragment_mesh') == chip \
                and actor.get_editor_property('break_speed') == 0.:
            # Boxes, bags and pots take two rifle rounds; cans and wrappers one.
            _, extent = actor.get_actor_bounds(False)
            actor.modify()
            actor.set_editor_property('durability', 40. if max(extent.x, extent.y, extent.z) > 14 else 1.)
    elif actor.get_actor_label() in MERGED:
        tag(actor, 'VictoriaClutter')
        mesh = actor.static_mesh_component.static_mesh
        if not mesh.get_editor_property('allow_cpu_access'):
            mesh.set_editor_property('allow_cpu_access', True)
        assert u.EditorAssetLibrary.save_loaded_asset(mesh, False)
        merged.append(actor.get_actor_label())
assert len(merged) == len(MERGED), sorted(set(MERGED) - set(merged))
assert levels.save_current_level()
u.log('CLUTTER INSTALL PASS merged=%d newly_breakable=%d' % (len(merged), loose))
