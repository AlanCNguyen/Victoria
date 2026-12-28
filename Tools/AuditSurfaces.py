"""Read-only UE asset and loaded-level audit. Use -SurfaceRoot=/Game/Folder or audit('/Game/Folder')."""
import json
import re
from pathlib import Path

import unreal as u


ROOT = '/Game/Gameplay/Surfaces'
HINTS = {
    'Drywall': 'drywall gypsum plasterboard sheetrock',
    'Plaster': 'plaster stucco',
    'WoodHard': 'wood woodwork timber hardwood walnut oak maple plywood',
    'WoodSoft': 'pine softwood',
    'Glass': 'glass glazing',
    'Concrete': 'concrete cement',
    'Brick': 'brick brickwork masonry',
    'Steel': 'steel iron metal',
    'Plastic': 'plastic pvc',
    'Fabric': 'cloth fabric velvet upholstery',
    'Ceramic': 'ceramic china porcelain',
}


def suggest(name):
    words = set(re.sub(r'([a-z])([A-Z])', r'\1 \2', name).lower().replace('_', ' ').split())
    matches = [kind for kind, keys in HINTS.items() if words.intersection(keys.split())]
    return ROOT + '/PhysicalMaterials/PM_' + matches[0] if len(matches) == 1 else None


def inherited_pm(mat):
    while isinstance(mat, u.MaterialInstanceConstant) and not mat.get_editor_property('override_phys_material'):
        mat = mat.get_editor_property('parent')
    return mat.get_editor_property('phys_material') if mat else None


def audit(folder, assets=None, check_level=True):
    if not folder.startswith('/Game/'):
        raise ValueError('Select a content folder under /Game/')
    settings = u.load_asset(ROOT + '/DA_Ballistics')
    costs = settings.get_editor_property('surfaces').get_editor_property('resistance')
    report = {'folder': folder, 'review': [], 'assigned': 0, 'doors': 0, 'loose_props': 0}
    missing = {}

    def check(asset, physical, finish=None):
        if physical and physical.get_editor_property('surface_type') in costs:
            report['assigned'] += 1
            return
        reason = 'unregistered PM' if physical else 'no PM'
        path = asset.get_path_name()
        row = missing.setdefault((path, reason), {'asset': path, 'reason': reason,
                                                  'suggestion': suggest(asset.get_name())})
        if finish:
            row.setdefault('finishes', {})[finish.get_path_name()] = suggest(finish.get_name())

    if assets is None:
        registry = u.AssetRegistryHelpers.get_asset_registry()
        registry.wait_for_completion()
        assets = registry.get_assets_by_path(folder, recursive=True)
    for data in assets:
        kind = str(data.asset_class_path.asset_name)
        if kind in ('Material', 'MaterialInstanceConstant'):
            asset = data.get_asset()
            if isinstance(asset, u.Material) and asset.get_editor_property('material_domain') != u.MaterialDomain.MD_SURFACE:
                continue
            check(asset, inherited_pm(asset))
        elif kind == 'StaticMesh':
            asset = data.get_asset()
            body = asset.get_editor_property('body_setup')
            core = body.get_editor_property('phys_material') if body else None
            if core:
                check(asset, core)
            else:
                slots = asset.get_editor_property('static_materials')
                if not slots:
                    check(asset, None)
                for slot in slots:
                    finish = slot.get_editor_property('material_interface')
                    check(asset, inherited_pm(finish), finish)

    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    world = editor.get_editor_world() if check_level else None
    report['world'] = world.get_path_name() if world else None
    if world:
        def flag(actor, reason):
            report['review'].append({'actor': actor.get_actor_label(), 'reason': reason})

        door_class = u.load_class(None, '/Game/Blueprints/BP_Door.BP_Door_C')
        hardware = u.load_asset('/Game/Apartment/Hardware/DA_DoorHardware')
        split_leaves = {p.get_editor_property('source'): p.get_editor_property('leaf')
                        for p in hardware.get_editor_property('parts')} if hardware else {}
        # Commandlets can load serialized instances before construction has
        # materialized newer marker components. Validate their SCS definitions.
        markers = {'HandlePivot', 'Handle', 'PushSurface'}
        templates = set()
        if '-run=pythonscript' in u.SystemLibrary.get_command_line().lower():
            bp = u.load_asset('/Game/Blueprints/BP_Door')
            sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
            lib = u.SubobjectDataBlueprintFunctionLibrary
            templates = {str(lib.get_variable_name(lib.get_data(h)))
                         for h in sub.k2_gather_subobject_data_for_blueprint(bp)}
        for actor in u.GameplayStatics.get_all_actors_of_class(world, door_class):
            report['doors'] += 1
            parts = {c.get_name(): c for c in actor.get_components_by_class(u.SceneComponent)}
            if not {'DoorMesh', 'Hinge'} <= parts.keys() or not markers <= parts.keys() | templates:
                flag(actor, 'missing door component; found ' + ', '.join(sorted(parts)))
                continue
            leaf = parts['DoorMesh']
            if not leaf.static_mesh or leaf.get_attach_parent() != parts['Hinge']:
                flag(actor, 'missing leaf or incorrect pivot')
            elif not (actor.actor_has_tag('Bulletproof') or leaf.component_has_tag('Bulletproof')):
                mesh = leaf.static_mesh
                pivot = parts.get('HandlePivot')
                if not pivot or (pivot.handle_type == u.VictoriaDoorHandleType.AUTOMATIC and not pivot.static_mesh):
                    mesh = split_leaves.get(mesh, mesh)
                body = mesh.get_editor_property('body_setup')
                core = body.get_editor_property('phys_material') if body else None
                if not core:
                    flag(actor, 'assign a physical core to ' + mesh.get_name())
                elif costs.get(core.get_editor_property('surface_type'), 0) > 0 and not mesh.get_editor_property('allow_cpu_access'):
                    flag(actor, 'enable Allow CPU Access for bullet holes on ' + mesh.get_name())
            if not actor.get_component_by_class(u.ChildActorComponent):
                flag(actor, 'missing interaction child')
            for channel in (u.CollisionChannel.ECC_CAMERA, u.CollisionChannel.ECC_PAWN):
                if leaf.get_collision_response_to_channel(channel) != u.CollisionResponseType.ECR_BLOCK:
                    flag(actor, 'door does not block ' + str(channel))
        for actor in u.GameplayStatics.get_all_actors_of_class(world, u.VictoriaLooseProp):
            report['loose_props'] += 1
            body = actor.get_component_by_class(u.BoxComponent)
            if not body or actor.get_editor_property('mass_kg') <= 0:
                flag(actor, 'missing prop body or invalid mass')
            if body and body.get_collision_response_to_channel(u.CollisionChannel.ECC_CAMERA) != u.CollisionResponseType.ECR_BLOCK:
                flag(actor, 'prop does not block weapon traces')
            if body and body.get_collision_response_to_channel(u.CollisionChannel.ECC_PAWN) != u.CollisionResponseType.ECR_OVERLAP:
                flag(actor, 'prop should overlap the player')
            if actor.get_editor_property('fragment_mesh') and not actor.get_editor_property('break_sound'):
                flag(actor, 'missing fracture sound')

    report['review'].extend(missing.values())
    path = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / 'SurfaceAudit.json'
    path.write_text(json.dumps(report, indent=2), encoding='utf8')
    u.log('SURFACES audit: %d assignments, %d doors, %d props, %d to review: %s' %
          (report['assigned'], report['doors'], report['loose_props'], len(report['review']), path))
    return report


if __name__ == '__main__':
    command = u.SystemLibrary.get_command_line()
    level = re.search(r'-SurfaceMap=(\S+)', command)
    if level and '-run=pythonscript' in command.lower():
        if not u.EditorLoadingAndSavingUtils.load_map(level.group(1)):
            raise RuntimeError('Could not load ' + level.group(1))
    arg = re.search(r'-SurfaceRoot=(\S+)', command)
    audit(arg.group(1) if arg else '/Game/Apartment')
