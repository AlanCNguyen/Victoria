import argparse
import json
import os
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def export(root, name, meshes, scale=1):
    bpy.ops.object.select_all(action='DESELECT')
    for mesh in meshes:
        mesh.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    matrix = obj.matrix_world.copy()
    points = [matrix @ Vector(p) for p in obj.bound_box]
    origin = Vector(((min(p.x for p in points) + max(p.x for p in points)) / 2,
                     (min(p.y for p in points) + max(p.y for p in points)) / 2,
                     min(p.z for p in points)))
    for vertex in obj.data.vertices:
        vertex.co = (matrix @ vertex.co - origin) * scale
    obj.matrix_world.identity()
    obj.name = 'SM_Pinecrest_Fab' + name
    obj.data.name = obj.name
    if len(obj.data.polygons) > 48000:
        modifier = obj.modifiers.new('Realtime', 'DECIMATE')
        modifier.ratio = 48000 / len(obj.data.polygons)
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    for image in bpy.data.images:
        if image.size[0] and max(image.size) > 2048:
            ratio = 2048 / max(image.size)
            image.scale(round(image.size[0] * ratio), round(image.size[1] * ratio))
    output = root / f'Saved/Front/Pinecrest_Fab{name}.glb'
    bpy.ops.export_scene.gltf(filepath=str(output), export_format='GLB', use_selection=True,
                              export_yup=True, export_apply=True)
    print(f'PINECREST SOURCE: {output}; {len(obj.data.polygons)} polygons')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--inspect', action='store_true')
    parser.add_argument('--curtain', default='curtain-243977_red.blend')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    root = Path(__file__).resolve().parent.parent
    library = Path(os.environ['LOCALAPPDATA']) / 'com.epicgames.eglv2/FabLibrary'
    source = library / 'Curtain Pack Vol. 602-6206beac/10_7785'
    if args.inspect:
        results = []
        for path in sorted(source.glob('*.blend')):
            bpy.ops.wm.open_mainfile(filepath=str(path), use_scripts=False)
            meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
            results.append({'file': path.name, 'meshes': [(o.name, list(o.dimensions), len(o.data.polygons)) for o in meshes]})
        print(json.dumps(results, indent=2))
        return
    path = source / args.curtain
    assert path.is_file(), f'Download Curtain Pack Vol. 602 first: {path}'
    bpy.ops.wm.open_mainfile(filepath=str(path), use_scripts=False)
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    assert len(meshes) == 1, 'Review changed vendor source before rebuilding'
    export(root, 'Curtain', meshes, 1.55)
    for name, relative, count, scale in [
            ('Sink', 'Modern Rectangular Bathroom Sink with Chrome Faucet Set-295a050e/fbx.glb', 4, 1),
            ('Bench', 'Cream Upholstered Bench with Pale Frame-1bc941b6/model.glb', 1, .5)]:
        path = library / relative
        assert path.is_file(), f'Download the approved {name} source first: {path}'
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(path))
        meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
        assert len(meshes) == count, f'Review changed {name} source before rebuilding'
        export(root, name, meshes, scale)


if __name__ == '__main__':
    main()
