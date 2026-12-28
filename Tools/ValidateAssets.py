"""Read-only Victoria acceptance checks. Invoke via ValidateAssets.bat."""
import json
import os
import re
import runpy
from functools import cache
from pathlib import Path

import unreal as u


PREFIX = {
    'StaticMesh': 'SM', 'SkeletalMesh': 'SKM', 'Skeleton': 'SKEL', 'PhysicsAsset': 'PHYS',
    'Material': 'M', 'MaterialInstanceConstant': 'MI', 'MaterialFunction': 'MF',
    'PhysicalMaterial': 'PM', 'Texture2D': 'T', 'TextureRenderTarget2D': 'RT',
    'Blueprint': 'BP', 'WidgetBlueprint': 'WBP', 'AnimBlueprint': 'ABP',
    'AnimSequence': 'Anim', 'AnimMontage': 'AM', 'DataTable': 'DT',
    'SoundWave': 'S', 'SoundCue': 'SC', 'MetaSoundSource': 'MS', 'NiagaraSystem': 'NS',
    'InputAction': 'IA', 'InputMappingContext': 'IMC',
}
BUDGET = {'prop': (10000, 3), 'environment': (50000, 6), 'hero': (120000, 8)}
REPORT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / 'AssetValidation.json'


def check_texture(data, issue):
    # Registry dimensions are imported source size, unaffected by the global mip cap.
    dimensions = re.fullmatch(r'(\d+)x(\d+)', str(data.get_tag_value('Dimensions')))
    if not dimensions or min(map(int, dimensions.groups())) <= 0:
        issue('texture.source', 'Cannot verify imported dimensions')
    elif max(map(int, dimensions.groups())) > 2048:
        issue('texture.size', 'Source exceeds 2048: ' + dimensions.group())
    suffix = str(data.asset_name).split('_')[-1]
    if suffix not in ('D', 'BC', 'N', 'ORM', 'ARM', 'AO', 'R', 'M', 'Mask'):
        issue('texture.channel', 'Verify packing, color space and compression manually', 'review')
        return
    texture = data.get_asset()
    color = suffix in ('D', 'BC')
    if texture.get_editor_property('srgb') != color:
        issue('texture.srgb', 'Expected sRGB ' + ('on' if color else 'off'))
    if suffix == 'N' and texture.get_editor_property('compression_settings') != u.TextureCompressionSettings.TC_NORMALMAP:
        issue('texture.normal', 'Expected normal-map compression')


def check_mesh(data, profile, issue):
    # Commandlets do not initialize the interactive static mesh editor.
    mesh = data.get_asset()
    lods = int(data.get_tag_value('LODs') or mesh.get_num_lods())
    triangles = int(data.get_tag_value('Triangles') or mesh.get_num_triangles(0)) if lods else 0
    slots = mesh.get_editor_property('static_materials')
    if triangles <= 0:
        issue('mesh.geometry', 'Missing LOD0 geometry')
    if not slots or any(not slot.get_editor_property('material_interface') for slot in slots):
        issue('mesh.material', 'Missing material assignment')
    if profile in BUDGET:
        max_triangles, max_slots = BUDGET[profile]
        if triangles > max_triangles or len(slots) > max_slots:
            issue('mesh.budget', f'LOD0: {triangles} triangles, {len(slots)} slots; attach capture', 'review')
    nanite = mesh.get_editor_property('nanite_settings').get_editor_property('enabled')
    if profile == 'environment' and not nanite:
        issue('mesh.nanite', 'Static environment mesh has Nanite disabled')
    if not nanite and triangles > 10000 and lods < 2:
        issue('mesh.lods', 'High-poly non-Nanite mesh has no lower LOD')
    if profile == 'environment' and not int(data.get_tag_value('CollisionPrims') or 0):
        issue('mesh.collision', 'Verify complex collision or intentional nonblocking decoration', 'review')


def inspect(data, report, data_classes):
    package = str(data.package_name)
    name = str(data.asset_name)
    kind = str(data.asset_class_path.asset_name)
    profile = report['profile']

    def issue(rule, message, severity='error'):
        report[severity].append({'asset': package, 'rule': rule, 'message': message})

    if kind == 'ObjectRedirector':
        issue('package.redirector', 'Review references and resolve redirector')
        return
    if package.startswith(('/Game/Developers/', '/Game/Collections/')):
        issue('package.staging', 'Not a production content path')
    if not report['vendor']:
        prefix = PREFIX.get(kind)
        if not prefix and (str(data.asset_class_path.package_name), kind) in data_classes:
            prefix = 'DA'
        if prefix and not name.startswith(prefix + '_'):
            issue('name.prefix', f'{kind} requires {prefix}_')
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)*', name):
            issue('name.format', 'Use alphanumeric segments with single underscores')
        if re.search(r'(^|_)(temp|copy|new|final|placeholder)\d*(_|$)', name, re.I):
            issue('name.temporary', 'Replace temporary name')
    if kind == 'Texture2D':
        check_texture(data, issue)
    elif kind == 'StaticMesh':
        check_mesh(data, profile, issue)
    elif kind == 'SkeletalMesh':
        mesh = data.get_asset()
        if not mesh.get_editor_property('skeleton'):
            issue('rig.skeleton', 'Missing skeleton')
        if profile == 'character' and int(data.get_tag_value('LODs') or 0) < 2:
            issue('rig.lods', 'Characters require a real LOD chain')
    elif kind == 'MaterialInstanceConstant' and not data.get_asset().get_editor_property('parent'):
        issue('material.parent', 'Missing parent material')
    elif kind == 'PhysicalMaterial':
        if data.get_asset().get_editor_property('surface_type') not in report_costs():
            issue('surface.type', 'Surface type absent from DA_SurfaceProperties')


@cache
def report_costs():
    tuning = u.load_asset('/Game/Gameplay/Surfaces/DA_Ballistics')
    return tuning.get_editor_property('surfaces').get_editor_property('resistance')


def validate(report):
    root, profile, level = report['root'], report['profile'], report['map']
    if profile not in (*BUDGET, 'general', 'character'):
        raise ValueError('Unknown validation profile: ' + profile)
    for path in (root, level):
        if path is not None and not re.fullmatch(r'/Game/(?:[A-Za-z0-9_]+/)*[A-Za-z0-9_]+', path):
            raise ValueError('Expected /Game/Folder or /Game/Folder/Package, got ' + path)
    registry = u.AssetRegistryHelpers.get_asset_registry()
    registry.wait_for_completion()
    assets = registry.get_assets_by_package_name(root) or registry.get_assets_by_path(root, recursive=True)
    if not assets:
        raise ValueError('No registered assets under ' + root)
    report['count'] = len(assets)
    base = u.TopLevelAssetPath('/Script/Engine', 'DataAsset')
    data_classes = {(str(c.package_name), str(c.asset_name)) for c in registry.get_derived_class_names([base], [])}
    dependencies = u.AssetRegistryDependencyOptions(include_hard_package_references=True,
                                                    include_soft_package_references=True)
    for data in sorted(assets, key=lambda item: str(item.package_name)):
        inspect(data, report, data_classes)
        for dep in registry.get_dependencies(data.package_name, dependencies) or []:
            if str(dep).startswith(('/Game/Developers/', '/Game/Collections/')):
                report['error'].append({'asset': str(data.package_name), 'rule': 'package.dependency',
                                        'message': 'References staging content: ' + str(dep)})

    if level and not u.EditorLoadingAndSavingUtils.load_map(level):
        raise RuntimeError('Cannot load ' + level)
    if level or profile in ('environment', 'prop'):
        audit = runpy.run_path(str(Path(__file__).with_name('AuditSurfaces.py')))['audit']
        results = audit(root, assets if profile in ('environment', 'prop') else [], bool(level))
        report['level_checks'] = {k: results[k] for k in ('world', 'doors', 'loose_props')}
        if level and not results['world']:
            raise RuntimeError('No editor world for map checks')
        for row in results['review']:
            if 'actor' in row:
                report['error'].append({'asset': row['actor'], 'rule': 'level.actor', 'message': row['reason']})
            else:
                report['review'].append({'asset': row['asset'], 'rule': 'surface.assignment',
                                         'message': row['reason'] + '; see SurfaceAudit.json'})


def main():
    level = os.getenv('VICTORIA_ASSET_MAP', '')
    report = {'root': os.getenv('VICTORIA_ASSET_ROOT', '').rstrip('/'),
              'profile': os.getenv('VICTORIA_ASSET_PROFILE', '').lower(),
              'vendor': os.getenv('VICTORIA_ASSET_VENDOR', '').lower() == 'vendor',
              'map': None if level in ('', '-') else level,
              'count': 0, 'error': [], 'review': [], 'status': 'incomplete'}
    try:
        validate(report)
        report['status'] = 'failed' if report['error'] else 'review' if report['review'] else 'passed'
    except Exception as exc:
        report['error'].append({'rule': 'execution', 'message': str(exc)})
        raise
    finally:
        REPORT.write_text(json.dumps(report, indent=2), encoding='utf8')
        for finding in report['error'][:20]:
            u.log_warning('%s: %s: %s' % (finding.get('asset', report['root']),
                                          finding['rule'], finding['message']))
        u.log('ASSET VALIDATION %s: %d assets, %d errors, %d reviews. %s' %
              (report['status'], report['count'], len(report['error']), len(report['review']), REPORT))
    if report['error']:
        raise RuntimeError('Asset checks failed; see ' + str(REPORT))


if __name__ == '__main__':
    main()
