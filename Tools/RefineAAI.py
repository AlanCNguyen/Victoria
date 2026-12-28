"""Bake the supplied FBX for BuildAAI.py. Run with Python 3.13 and bpy 5.3.1."""
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
import bmesh
import numpy as np


def trim(bm, axis, limit):
    plane = [0.,0.,0.]
    plane[axis] = 1.
    cut = bmesh.ops.bisect_plane(bm, geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                                 plane_co=np.array(plane)*limit, plane_no=plane,
                                 clear_inner=True, dist=.00001)
    rim = [e for e in cut['geom_cut'] if isinstance(e,bmesh.types.BMEdge) and e.is_boundary]
    if rim:
        bmesh.ops.holes_fill(bm, edges=rim)
    bm.normal_update()


def shell(bm, stations, power, slot=0, vertical=False, rake=0):
    # Re-loft the FBX silhouettes rather than subdividing long, skinny triangles.
    # Station, center, half-height, half-width. Rake follows the sloping buttpad.
    rings = []
    for station, mid, h, width in stations:
        ring = []
        for j in range(48):
            a = math.tau*j/48
            c,s = (math.copysign(abs(v)**power,v) for v in (math.cos(a),math.sin(a)))
            if vertical:
                p = (mid+h*c, width*s, station+rake*h*c)
            else:
                p = (station+rake*h*s, width*c, mid+h*s)
            ring.append(bm.verts.new(p))
        rings.append(ring)
    for a,b in zip(rings,rings[1:]):
        for i in range(len(a)):
            bm.faces.new((a[i-1],a[i],b[i],b[i-1])).material_index = slot
    bm.faces.new(rings[0][::-1]).material_index = slot
    bm.faces.new(rings[-1]).material_index = slot


def receiver_tail(bm):
    # Cut only the raised back of the receiver, keeping the integral lower.
    for axis, distance in [(0,-8.92),(2,-.54)]:
        n = [0.,0.,0.]
        n[axis] = 1.
        bmesh.ops.bisect_plane(bm, geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                               plane_co=np.array(n)*distance, plane_no=n, dist=.00001)
    remove = [f for f in bm.faces if f.calc_center_median().x < -8.92
              and f.calc_center_median().z > -.54]
    bmesh.ops.delete(bm,geom=remove,context='FACES')

    # Cubic profile rolls up off the stock wrist and flattens under the optic.
    # Loft mirrored sections so the side ledge blends into the rounded crown.
    sections = [(-13.66,1.925,1.45,1.51,.49),(-13.63,1.946,1.46,1.54,.5),
                (-13.56,1.96,1.49,1.58,.53),(-13.39,1.99,1.52,1.67,.63),
                (-13.11,2.06,1.555,1.76,.79)]
    for i in range(25):
        t = i/24
        u = 1-t
        x = -12.88*u**3-3*11.66*u*u*t-3*11.93*u*t*t-9.52*t**3
        top = 2.15*u**3+3*2.79*u*u*t+3*5.01*u*t*t+5.01*t**3
        k = 1-max(0,1-t*1.85)**3
        sections.append((x,top,1.575+.04*k,1.81+.055*k,.9+.34*k))
    sections.extend([(-9.12,5.01,1.615,1.865,1.24),(-8.96,5.015,1.62,1.87,1.24),
                     (-8.88,5.02,1.625,1.875,1.24),(-8.81,4.99,1.602,1.851,1.23)])
    rings = []
    for x,top,w,lip,ledge in sections:
        rise = min(1.28,(top-ledge)*.54)
        side = [(0,-.59),(lip-.15,-.59),(lip-.07,-.57),(lip-.018,-.52),
                (lip,-.46),(lip,ledge-.09),(lip-.014,ledge),(lip-.048,ledge+.065)]
        side += [(w+.044,ledge+.22),(w+.012,ledge+.28),(w,ledge+.34)]
        for i in range(13):
            a = math.pi*i/24
            side.append((w*math.cos(a),top-rise+rise*math.sin(a)))
        outline = side+[(-y,z) for y,z in reversed(side[1:-1])]
        rings.append([bm.verts.new((x,y,z)) for y,z in outline])
    for a,b in zip(rings,rings[1:]):
        for i in range(len(a)):
            bm.faces.new((a[i-1],a[i],b[i],b[i-1])).material_index = 2
    bm.faces.new(rings[0][::-1]).material_index = 2
    bm.faces.new(rings[-1]).material_index = 2


def round_shell(bm, part):
    if part == 0:
        # Retain the slotted lower rail beyond the forearm.
        trim(bm,0,32.94)
        shell(bm,[(9.81,.88,.72,1.49),(9.93,.78,1.08,1.68),
                  (10.22,.45,1.43,1.86),(10.88,-.12,2.02,2.04),
                  (11.43,-.38,2.27,2.16),(11.88,-.44,2.35,2.22),
                  (12.49,-.42,2.34,2.25),(15,-.34,2.26,2.26),
                  (28,.07,1.85,2.26),(30.48,.15,1.77,2.23),
                  (31.17,.2,1.72,2.15),(31.88,.35,1.56,1.99),
                  (32.61,.61,1.31,1.82),(33.18,.76,1.17,1.72)],.39)
    if part == 474:
        trim(bm,0,-15.18)
        trim(bm,2,-6.16)
        # Isolate the shoulder roll from the much smaller vent lips.
        edges = [e for e in bm.edges if e.is_manifold and .26 < e.calc_face_angle() < 1.85
                 and min(v.co.z for v in e.verts)>3.3 and abs(e.verts[0].co.x-e.verts[1].co.x)>2]
        bmesh.ops.bevel(bm, geom=edges, offset=.18, segments=6, affect='EDGES',
                        clamp_overlap=True, material=-1)
        receiver_tail(bm)
        for f in bm.faces:
            if f.material_index == 0:
                x, _, z = f.calc_center_median()
                f.material_index = 2 if z > -.54 and x > -14 else 0
        shell(bm,[(-30.43,-3.8,5.51,1.4),(-30.28,-3.8,5.62,1.46),
                  (-29.79,-3.72,5.55,1.52),(-28.88,-3.56,5.39,1.55),
                  (-24,-2.68,4.51,1.57),(-19,-1.79,3.62,1.54),
                  (-16,-1.24,3.07,1.53),(-15.32,-1.11,2.94,1.525),
                  (-14.3,-.93,2.8,1.51),(-13.52,-.79,2.65,1.49),
                  (-13.36,-.77,2.62,1.47),(-13.28,-.76,2.52,1.42),
                  (-13.17,-.74,2.31,1.32)],.36,rake=-.096)
        shell(bm,[(-31.14,-3.8,4.79,1.06),(-31.10752,-3.8,5.13,1.25),
                  (-31.04,-3.8,5.36,1.38),(-30.94,-3.8,5.51,1.44),
                  (-30.8,-3.8,5.59,1.47),(-30.48,-3.8,5.59,1.47),
                  (-30.4,-3.8,5.55,1.43),(-30.36,-3.8,5.47,1.39)],.4,1,rake=-.096)
        shell(bm,[(-12.11,-11.6,1.62,1.17),(-12.08,-11.6,1.78,1.29),
                  (-11.98,-11.6,1.94,1.4),(-11.79,-11.59,2.06,1.46),
                  (-11.53,-11.5,2.09,1.47),(-11.09,-11.28,1.99,1.44),
                  (-10.4,-11,1.93,1.41),(-8.5,-10.14,1.91,1.45),
                  (-7.2,-9.55,1.94,1.48),(-6.27,-9.08,1.97,1.49),
                  (-5.63,-8.78,1.96,1.48),(-5.25,-8.64,1.91,1.46),
                  (-5.04,-8.55,1.79,1.39)],.59,vertical=True,rake=-.29)
    bm.normal_update()


def shroud(bm):
    # Revolve the stepped profile around the socket axis. Bridge the inside
    # and outside of both side windows so the bore remains open at the crown.
    profile = [(9.14,1.02),(15,1.02),(16.8,1.14),(48,1.14),(51.5,1.06),
               (53.93,1.06),(54.05,1.09),(55,1.49),(55.13,1.52),
               (68.6,1.52),(69.4,1.52),(69.54,1.52),(69.64,1.49),
               (69.94,1.3),(70,1.22),(70,.64),(69.94,.56),(69.59,.56),
               (69.5,1.14),(69.4,1.18),(68.6,1.18),(55.18,1.18),
               (54,.5),(9.14,.5)]
    count = 64
    rings = [[bm.verts.new((x,r*math.cos(j*math.tau/count),2.05+r*math.sin(j*math.tau/count)))
              for j in range(count)] for x,r in profile]
    for i,a in enumerate(rings):
        b = rings[(i+1)%len(rings)]
        for j in range(count):
            if i in (9,19) and (j+7)%32 < 14:
                continue
            k = (j+1)%count
            bm.faces.new((a[j],a[k],b[k],b[j])).material_index = 3 if i < 4 else 1
    for center in (0,32):
        for j in range(center-7,center+7):
            for a,b in [(9,20),(19,10)]:
                bm.faces.new((rings[a][j],rings[b][j],rings[b][j+1],rings[a][j+1])).material_index = 1
        for j in (center-7,center+7):
            bm.faces.new([rings[i][j] for i in (9,10,19,20)]).material_index = 1
    assert all(e.is_manifold for e in bm.edges)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.normal_update()


def bake(path):
    # The Blender importer's connected component IDs below belong to this export.
    assert hashlib.sha256(path.read_bytes()).hexdigest() == '6158ccf84da7ebae3db6fc6fb970325b10302eadd75aeed00740ff0e053775af'
    bpy.ops.wm.fbx_import(filepath=str(path), use_anim=False)
    obj, = [o for o in bpy.context.selected_objects if o.type == 'MESH']
    mesh = obj.data
    assert len(mesh.vertices) == 4211
    islands = [{v.index} for v in mesh.vertices]
    for edge in mesh.edges:
        a, b = edge.vertices
        if islands[a] is not islands[b]:
            joined = islands[a] | islands[b]
            for i in joined:
                islands[i] = joined

    # Register butt, selector, well, front sight and muzzle to the kit in cm.
    xyz = np.array([obj.matrix_world @ v.co for v in mesh.vertices])
    xyz[:, 0] = np.interp(xyz[:, 0], [-4.8275,-1.60,-.81,-.18,3.4,4.9188],
                          [-31.6,-4.79,2.55,9.25,53,70])
    xyz[:, 1] = (.00022 - xyz[:, 1]) * 10.35
    xyz[:, 2] = np.interp(xyz[:, 2], [.47,1.19,1.60,1.943,2.269,2.51],
                          [-12.8,-5.2,-1.51,2.05,5.01,7.49])
    groups = {}
    for face in mesh.polygons:
        part = min(islands[face.vertices[0]])
        # Replace rear sight, selector, paddle, catch and ammunition with kit parts.
        if 278 <= part < 412 or part in (1016,1148,1258,1274,1330,1342) or 1390 <= part <= 1454 or part >= 3463:
            continue
        bone = {1310:'w_trigger',825:'w_charginghandle',861:'w_charginghandle',
                873:'w_charginghandle',921:'w_bolt',933:'w_bolt',945:'w_bolt',
                993:'w_bolt',1001:'w_bolt'}.get(part,'w_frame')
        # Reverse winding after reflecting Blender's lateral axis.
        groups.setdefault((bone, part), []).append(face)
    assert sum(map(len, groups.values())) > 4500
    result = {}
    for (bone, part), faces in groups.items():
        bm = bmesh.new()
        verts = {}
        for face in faces:
            for i in face.vertices:
                if i not in verts:
                    verts[i] = bm.verts.new(xyz[i])
            f = bm.faces.new([verts[i] for i in reversed(face.vertices[:])])
            x = f.calc_center_median().x
            if part == 474:
                slot = 1 if face.material_index == 0 else 0
            elif part in (0,3361,1926):
                slot = 0
            elif part in (1040,1052,1076,1124,1136,921,933,945):
                slot = 4
            else:
                slot = 1
            f.material_index = slot
        bm.normal_update()
        bmesh.ops.dissolve_limit(bm, angle_limit=.001, verts=list(bm.verts),
                                 edges=list(bm.edges), delimit={'MATERIAL'})
        bm.normal_update()
        if part in (0,474):
            round_shell(bm, part)
        elif part == 525:
            bm.clear()
            shroud(bm)
        edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle() > .55]
        bmesh.ops.bevel(bm, geom=edges, offset=.045 if bone == 'w_frame' else .022,
                        segments=3, affect='EDGES', clamp_overlap=True, material=-1)
        bm.normal_update()
        for f in bm.faces:
            f.smooth = True
        for e in bm.edges:
            e.smooth = e.is_manifold and e.calc_face_angle() < math.radians(55)
        data = bpy.data.meshes.new(bone)
        bm.to_mesh(data)
        bm.free()
        refined = bpy.data.objects.new(bone, data)
        bpy.context.collection.objects.link(refined)
        if part not in (0,474,525):
            normals = refined.modifiers.new('Panel normals', 'WEIGHTED_NORMAL')
            normals.keep_sharp = True
            normals.mode = 'FACE_AREA_WITH_ANGLE'
        evaluated = refined.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        evaluated.calc_loop_triangles()
        for tri in evaluated.loop_triangles:
            if tri.area < 1e-6:
                continue
            corners = []
            for v, loop in zip(tri.vertices, tri.loops):
                pos = evaluated.vertices[v].co
                normal = evaluated.corner_normals[loop].vector.normalized()
                # Across the interrupted outer skin use the same crown normal
                # on every rib. Leave the inward-facing cut walls sharp.
                if part == 474 and 12 < pos.x < 52 and abs(pos.y)>1.22 and 2 < pos.z < 4.28 and normal.y*pos.y>.86:
                    angle = min(.44,max(0.,(pos.z-2.96)*.39))
                    normal = (0.,math.copysign(math.cos(angle),pos.y),math.sin(angle))
                corners.append([round(c, 5) for c in (*pos, *normal)])
            result.setdefault(f'{tri.material_index}:{bone}', []).extend(corners)
    # A tiny bevel can collapse when positions are quantized for the bake.
    for key, rows in result.items():
        tris = np.asarray(rows).reshape(-1,3,6)
        a,b,c = tris[:,:,:3].transpose(1,0,2)
        area = np.linalg.norm(np.cross(b-a,c-a),axis=1)*.5
        result[key] = tris[area>1e-8].reshape(-1,6).tolist()
    print({key:len(rows)//3 for key,rows in result.items()})
    with gzip.GzipFile(str(Path(__file__).with_name('AAI.geometry.gz')), 'wb', mtime=0) as stream:
        stream.write(json.dumps(result, separators=(',', ':')).encode())


if __name__ == '__main__':
    bake(Path(sys.argv[-1]).resolve())
