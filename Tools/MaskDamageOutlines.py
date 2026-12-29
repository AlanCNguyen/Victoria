"""Removes camera ink and kit outlines from damaged walls (custom stencil 6).

Idempotent. Run with the editor commandlet:
  -run=pythonscript -script=<repo>/Tools/MaskDamageOutlines.py
Re-run after reinstalling the Bodycam kit, because M_Outline is a gitignored vendor asset.
"""
import unreal as u

lib = u.MaterialEditingLibrary
STENCIL = u.SceneTextureId.PPI_CUSTOM_STENCIL


def load(path, name):
    return u.load_object(None, '%s.%s:%s' % (path, path.rsplit('/', 1)[1], name))


def custom_input(name):
    value = u.CustomInput()
    value.set_editor_property('input_name', name)
    return value


def cel():
    path = '/Game/CameraFeed/M_CameraFeed_Cel'
    material = u.load_asset(path)
    node = load(path, 'MaterialExpressionCustom_0')
    code = node.get_editor_property('code').replace('\r\n', '\n')
    if 'damagedCenter' in code:
        return u.log('MASK cel already applied')
    taps = 'silhouette = max(silhouette, smoothstep(0.035, 0.14, dz));'
    ink = 'float contour = max(silhouette, detail)'
    assert taps in code and ink in code, 'cel shader changed; update this script'
    code = code.replace('float crease = 0.0;\n', 'float crease = 0.0;\n'
                        '// Stencil 6 marks damaged walls: no ink on them, no crease beside their cuts.\n'
                        'float damagedCenter = step(abs(Stencil.r - 6.0), 0.5);\n'
                        'float damagedNear = damagedCenter;\n')
    code = code.replace(taps, taps + '\n    damagedNear = max(damagedNear, '
                        'step(abs(SceneTextureFetchFunc(Parameters, PPI_CustomStencil, p).r - 6.0), 0.5));')
    code = code.replace(ink, 'detail *= 1.0 - damagedNear;\nfloat contour = (1.0 - damagedCenter) * max(silhouette, detail)')
    sample = lib.create_material_expression(material, u.MaterialExpressionSceneTexture, -700, 700)
    sample.set_editor_property('scene_texture_id', STENCIL)
    inputs = list(node.get_editor_property('inputs'))
    names = [str(i.get_editor_property('input_name')) for i in inputs]
    sources = lib.get_inputs_for_material_expression(material, node)
    outputs = [lib.get_input_node_output_name_for_material_expression(node, s) for s in sources]
    node.set_editor_property('inputs', inputs + [custom_input('Stencil')])
    node.set_editor_property('code', code)
    for name, source, output in zip(names, sources, outputs):
        assert lib.connect_material_expressions(source, output, node, name), name
    assert lib.connect_material_expressions(sample, 'Color', node, 'Stencil')
    finish(material)


def outline():
    path = '/Game/BodycamFPSKIT/Blueprints/Materials/M_Outline'
    material = u.load_asset(path)
    clamp = load(path, 'MaterialExpressionClamp_1')
    source = lib.get_inputs_for_material_expression(material, clamp)[0]
    if source.get_class().get_name() == 'MaterialExpressionCustom':
        return u.log('MASK kit outline already applied')
    assert source.get_name() == 'MaterialExpressionMultiply_4', 'kit outline changed; update this script'
    mask = lib.create_material_expression(material, u.MaterialExpressionCustom, -200, 900)
    names = ['Edge', 'S0', 'S1', 'S2', 'S3', 'S4']
    mask.set_editor_property('inputs', [custom_input(n) for n in names])
    mask.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT1)
    mask.set_editor_property('description', 'No outline beside damaged walls (stencil 6)')
    mask.set_editor_property('code', 'float d = min(min(min(abs(S0.r - 6), abs(S1.r - 6)), '
                             'min(abs(S2.r - 6), abs(S3.r - 6))), abs(S4.r - 6));\nreturn Edge * saturate(d);')
    assert lib.connect_material_expressions(source, '', mask, 'Edge')
    for index, name in enumerate(names[1:]):
        tap = load(path, 'MaterialExpressionSceneTexture_%d' % (6 + index))
        assert tap.get_editor_property('scene_texture_id') == STENCIL
        assert lib.connect_material_expressions(tap, 'Color', mask, name)
    assert lib.connect_material_expressions(mask, '', clamp, '')
    finish(material)


def finish(material):
    lib.recompile_material(material)
    errors = lib.get_material_compile_errors(material) if hasattr(lib, 'get_material_compile_errors') else []
    assert not errors, errors
    assert u.EditorAssetLibrary.save_loaded_asset(material, False)
    u.log('MASK PASS ' + material.get_name())


cel()
outline()
