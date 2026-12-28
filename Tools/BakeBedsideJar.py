"""Bake two owned Fab GLBs into a single three-slot bedside prop."""
import io
import os
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector
from PIL import Image


library = Path(os.environ['LOCALAPPDATA']) / 'com.epicgames.eglv2/FabLibrary'
stage = Path(__file__).resolve().parents[1] / 'Saved/Cabinet'
stage.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)


def select(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    if len(objects) > 1:
        bpy.ops.object.join()
    return objects[0]


def load(suffix):
    source, = library.glob(f'*-{suffix}/*.glb')
    bpy.ops.import_scene.gltf(filepath=str(source))
    bpy.context.view_layer.update()
    objects = [o for o in bpy.context.selected_objects if o.type == 'MESH']
    for obj in objects:
        world = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_world = Matrix.Identity(4)
        obj.data.transform(world)
    return objects


def simplify(obj, name, budget):
    select([obj])
    mat = obj.active_material
    mat.name = name
    if name != 'Glass':
        tex = next(n.image for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image.colorspace_settings.name == 'sRGB')
        image = Image.open(io.BytesIO(tex.packed_file.data)).convert('RGB')
        image.resize((1024, 1024), Image.Resampling.LANCZOS).save(stage / f'T_Jar{name}_D.png')
    # Weld GLB primitive boundaries before simplifying, keeping UVs per loop.
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.remove_doubles(threshold=.000001)
    if name == 'Lid':
        # The lid has overlapping triangulations. Retain its outer bevel profile.
        bm = bmesh.from_edit_mesh(obj.data)
        coords = [v.co.copy() for v in bm.verts]
        bm.clear()
        for co in coords:
            bm.verts.new(co)
        bmesh.ops.convex_hull(bm, input=list(bm.verts), use_existing_faces=False)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bmesh.update_edit_mesh(obj.data)
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.cube_project(cube_size=.17)
    bpy.ops.object.mode_set(mode='OBJECT')
    mod = obj.modifiers.new('Display scale', 'DECIMATE')
    mod.ratio = min(1., budget / len(obj.data.polygons))
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.shade_smooth()
    print(name, len(obj.data.polygons), flush=True)


parts = load('1e05cb57')
glass, = [o for o in parts if o.active_material.name == 'GlassJar']
lid = select([o for o in parts if o != glass])
bottom = min(v.co.z for v in glass.data.vertices)
scale = .19 / glass.dimensions.x
for part in (glass, lid):
    part.data.transform(Matrix.Scale(scale, 4) @ Matrix.Translation((0, 0, -bottom)))
simplify(glass, 'Glass', 1550)
simplify(lid, 'Lid', 1120)
figure, = load('6cbc3511')
simplify(figure, 'Girl', 7100)
low = Vector(tuple(min(c) for c in zip(*(v.co for v in figure.data.vertices))))
high = Vector(tuple(max(c) for c in zip(*(v.co for v in figure.data.vertices))))
center = (high + low) / 2
center.z = low.z
figure.data.transform(Matrix.Translation((0, 0, .011)) @ Matrix.Scale(.197 / (high.z-low.z), 4)
                      @ Matrix.Translation(-center))
prop = select([glass, lid, figure])
print('Jar', prop.dimensions[:], len(prop.data.polygons))
assert len(prop.data.polygons) <= 10000
bpy.ops.export_scene.fbx(filepath=str(stage / 'SM_BedsideJar.fbx'), use_selection=True,
                         object_types={'MESH'}, bake_anim=False, mesh_smooth_type='FACE')
