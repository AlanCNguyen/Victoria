"""Bake owned Fab GLBs to static, atlas-mapped display models (bpy 4.3, Pillow)."""
import io
import math
import os
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from PIL import Image


library = Path(os.environ['LOCALAPPDATA']) / 'com.epicgames.eglv2/FabLibrary'
output = Path(__file__).resolve().parents[1] / 'Saved/Cabinet'
output.mkdir(exist_ok=True)


def around(point, axis, angle):
    return Matrix.Translation(point) @ Matrix.Rotation(math.radians(angle), 4, axis) @ Matrix.Translation(-point)


def pose(rig, name):
    # Use the bind mesh: the converted GLBs have collapsed pose transforms.
    transforms = {}
    def joint(prefix):
        return next(b for b in rig.data.bones if b.name.startswith(prefix + '_'))

    def apply(bone, transform):
        for b in [bone] + bone.children_recursive:
            transforms[b.name] = transform

    def turn(prefix, z=0, x=0, y=0):
        bone = joint(prefix)
        p = rig.matrix_world @ bone.head_local
        parent = transforms.get(bone.name, Matrix.Identity(4))
        apply(bone, parent @ around(p, 'Z', z) @ around(p, 'X', x) @ around(p, 'Y', y))

    def arm(side, upper, fore, hand, reach=0, roll=0):
        # Absolute frontal angles measured outward from each shoulder.
        s = 1 if side == 'Left' else -1
        turn(side + ' arm', s * upper)
        turn(side + ' elbow', s * (fore - upper), y=-s * reach)
        turn(side + ' wrist', s * (hand - fore), x=roll)

    if name == 'Youko':
        turn('Spine', -5, -6)
        turn('Head', 13, 8)
        arm('Left', 34, 39, 3, 6, -22)
        arm('Right', 31, 38, 0, 8, 21)
        turn('Left leg', -4, -12)
        turn('Left knee', -9, 33)
        turn('Left ankle', 6, -15)
        turn('Right leg', -4)
        turn('Right ankle', 4)
    elif name == 'Emily':
        turn('Spine', 11, -5, -9)
        turn('Head', -19, 6, 12)
        arm('Left', 41, 163, 193, -30)
        arm('Right', -43, -143, -163, 17)
        turn('Left leg', 17, -10)
        turn('Left knee', -6, 14)
        turn('Left ankle', -8, -13)
        turn('Right leg', 4)
        turn('Right ankle', -4)
    else:
        turn('Spine', -9, -3, 8)
        turn('Head', 17, 4, -9)
        arm('Left', -42, -143, -107, 19)
        arm('Right', -21, 130, 88, 30, -90)
        # Open the V and fold the other fingers against the palm.
        turn('IndexFinger1_R', y=13)
        turn('MiddleFinger1_R', y=-13)
        for finger in ('RingFinger', 'LittleFinger'):
            for i, curl in enumerate((75, 80, 36), 1):
                turn(f'{finger}{i}_R', curl)
        turn('Thumb0_R', 42, -25)
        turn('Left leg', 6)
        turn('Left ankle', -6)
        turn('Right leg', -17, -17)
        turn('Right knee', 4, 26)
        turn('Right ankle', 8, -12)
    return transforms


def bake(name, suffix, height, accent):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    source, = library.glob(f'*-{suffix}/*.glb')
    bpy.ops.import_scene.gltf(filepath=str(source))
    scene = bpy.context.scene
    transforms = pose(next(o for o in scene.objects if o.type == 'ARMATURE'), name)
    meshes = [o for o in scene.objects if o.type == 'MESH' and o.active_material and o.data.uv_layers.active]
    atlas = Image.new('RGBA', (2048, 2048), (27, 29, 39, 255))
    tile = 512
    verts, faces, uvs = [], [], []
    for i, obj in enumerate(meshes):
        mat = obj.active_material
        tex = next(n.image for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image.colorspace_settings.name == 'sRGB')
        image = Image.open(io.BytesIO(tex.packed_file.data)).convert('RGBA')
        if not any(
                n.inputs['Alpha'].is_linked for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'):
            image.putalpha(255)
        size = tile
        x, y = i * tile % 2048, i * tile // 2048 * tile
        assert y + size <= 2048
        layer = obj.data.uv_layers.active.data
        repeat = max(1, max(v.uv.x for v in layer))
        width = int((size - 8) / repeat)
        patch = image.resize((width, size - 8), Image.Resampling.LANCZOS)
        atlas.paste(patch, (x+4, y+4))
        if repeat > 1:
            atlas.paste(patch.crop((0, 0, size-8-width, size-8)), (x+4+width, y+4))
        start = len(verts)
        groups = {g.index: transforms[g.name] for g in obj.vertex_groups if g.name in transforms}
        for v in obj.data.vertices:
            p = obj.matrix_world @ v.co
            p += sum(((groups[g.group] @ p - p) * g.weight for g in v.groups if g.group in groups), Vector())
            verts.append(Vector((p.x, -p.z, p.y)))
        for poly in obj.data.polygons:
            faces.append([start + v for v in poly.vertices])
        uvs.extend(((x+4+v.uv.x*width)/2048, 1-(y+4+(1-v.uv.y)*(size-8))/2048) for v in layer)

    bottom = min(p.z for p in verts)
    scale = height / (max(p.z for p in verts) - bottom)
    for p in verts:
        p.z -= bottom
        p *= scale
        p.z += .016
    if name == 'Emily':
        # Center the stance on the disk, not the tilted upper body.
        soles = [p.x for p in verts if p.z < .029]
        offset = (min(soles) + max(soles)) / 2
        for p in verts:
            p.x -= offset
    atlas.paste((27, 29, 39, 255), (1880, 1880, 1980, 1980))
    atlas.paste(accent, (1980, 1980, 2048, 2048))
    atlas.save(output / f'T_{name}_D.png')
    bpy.ops.object.select_all(action='DESELECT')
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.uv_layers.new().data.foreach_set('uv', [c for pair in uvs for c in pair])
    model = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(model)
    for poly in mesh.polygons:
        poly.use_smooth = True
    mount(name, model)


def mount(name, model, stretch=(1, 1)):
    bases = []
    for radius, z, depth, uv in ((.092, .006, .012, .06), (.089, .014, .004, .016)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=radius, depth=depth, location=(0, 0, z))
        base = bpy.context.object
        base.scale = (*stretch, 1)
        for v in base.data.uv_layers.active.data:
            v.uv = (1-uv, uv)
        bases.append(base)
    bpy.context.view_layer.objects.active = model
    for obj in bases + [model]:
        obj.select_set(True)
    bpy.ops.object.join()
    print(name, model.dimensions[:])
    bpy.ops.export_scene.fbx(filepath=str(output / f'SM_{name}.fbx'), use_selection=True,
                             object_types={'MESH'}, bake_anim=False, mesh_smooth_type='FACE')


def bake_1137():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    source, = library.glob('*-d3af2b00/*.glb')
    bpy.ops.import_scene.gltf(filepath=str(source))
    obj, = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    tex = next(n.image for n in obj.active_material.node_tree.nodes
               if n.type == 'TEX_IMAGE' and n.image.colorspace_settings.name == 'sRGB')
    atlas = Image.new('RGB', (1024, 1024), (27, 29, 39))
    atlas.paste(Image.open(io.BytesIO(tex.packed_file.data)).resize((1024, 928), Image.Resampling.LANCZOS))
    atlas.paste('#42517C', (980, 980, 1024, 1024))
    atlas.save(output / 'T_Plan1137_D.png')
    obj.data.materials.clear()
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.remove_doubles(threshold=.000001)
    bpy.ops.object.mode_set(mode='OBJECT')
    decimate = obj.modifiers.new('Shelf scale', 'DECIMATE')
    decimate.ratio = 9300 / len(obj.data.polygons)
    bpy.ops.object.modifier_apply(modifier=decimate.name)
    for loop in obj.data.uv_layers.active.data:
        loop.uv.y = 1 - (1 - loop.uv.y) * 928 / 1024
    # The source reclines along Y. Turn it along the shelf, feet to the right.
    low = Vector(tuple(min(c) for c in zip(*(v.co for v in obj.data.vertices))))
    high = Vector(tuple(max(c) for c in zip(*(v.co for v in obj.data.vertices))))
    center = (high + low) / 2
    center.z = low.z
    obj.data.transform(Matrix.Translation((0, 0, .016)) @ Matrix.Rotation(math.pi/2, 4, 'Z')
                       @ Matrix.Scale(.312 / (high.y-low.y), 4) @ Matrix.Translation(-center))
    mount('Plan1137', obj, (1.92, 1.12))


if not os.getenv('VICTORIA_LOWER_ONLY'):
    bake('Youko', 'a0fd35a4', .419, '#CF3940')
    bake('Emily', '1d921bb4', .355, '#D5AB59')
    bake('Arisa', 'cafc2e64', .387, '#598FC5')
bake_1137()
