"""Prepare Dev Row's G36 Modular 3D Model for BuildG36.py (standalone bpy)."""
import gzip
import json
import os
from pathlib import Path

import bpy
from PIL import Image


OUT = Path(__file__).resolve().parents[1]/'Saved/G36Fab'
PARTS = {'Body':'G36_Body_Base','Stock':'G36_Buttstock','Guard':'G36C_Handguard',
         'Barrel':'G36C_Barrel','Handle':'G36_Rail','Dot':'G36E_Scope','Magazine':'G36_Magazin'}


def textures(folder,part):
    size = 2048 if part in ('Body','Stock','Guard','Handle','Dot') else 1024
    for tag,suffix in [('Diffuse','D'),('Normal','N'),('Packed_AO*','ORM')]:
        image = Image.open(next(folder.glob('*_PBR_'+tag+'.*'))).convert('RGB')
        image.thumbnail((size,size),Image.Resampling.LANCZOS)
        image.save(OUT/f'T_G36K_{part}_{suffix}.png',compress_level=2)


def islands(mesh):
    # FBX splits vertices along UV seams; reconnect only for part selection.
    links = {}
    coords = [tuple(round(v,4) for v in vert.co) for vert in mesh.vertices]
    for a,b in mesh.edge_keys:
        links.setdefault(coords[a],set()).add(coords[b])
        links.setdefault(coords[b],set()).add(coords[a])
    bounds = {}
    for p in links:
        if p in bounds:
            continue
        group = set()
        stack = [p]
        while stack:
            q = stack.pop()
            if q not in group:
                group.add(q)
                stack.extend(links[q])
        box = tuple((min(c),max(c)) for c in zip(*group))
        bounds.update(dict.fromkeys(group,box))
    return [bounds.get(p) for p in coords]  # some FBXs include loose vertices


def assign(part,box):
    (left,right),(rear,front),(bottom,top) = box
    if part=='Magazine':
        return 'w_magazine'
    if part=='Guard' and rear>20:
        return None  # accessory rails and screws
    if part=='Body':
        if 1.5<rear<1.7 and 3.1<front<3.2:
            return 'w_selector'
        if 3.5<rear<3.7 and front<5.2:
            return 'w_trigger'
        if 7.2<rear<7.8 and top<2.3:
            return 'w_magrelease'
        if bottom>9 and front<23:
            return 'w_charginghandle' if rear>16 else 'w_bolt'
    if part=='Handle' and ((rear>-2.3 and front<-2.1) or bottom>14.9 or
                           (bottom>12.5 and top<14.5 and right<1 and left> -1)):
        return None  # replace the opaque baked glass with the kit's live lens
    return 'w_frame'


def fit(part,x,y,z):
    # The FBXs share a common origin. Preserve the grip and socket positions
    # on the existing animation rig, extending only the straight barrel run.
    if part=='Barrel':
        y += 1.78*max(0,min(1,(y-38.9)/2.75))
    if part in ('Handle','Dot'):
        x -= .015
        y = y*.37 if y<0 else y
        z = 7.99+(z-13.46)*.99
        if part=='Dot':
            z -= 1.08
        return x*1.12,y*1.12-6.5,z
    if part=='Magazine':
        z += min(0,z-1)*.12
    return x*1.12,y*1.12-6.5,z*1.12-6.05


def bake():
    source = os.getenv('VICTORIA_G36_DIR')
    library = Path(os.environ['LOCALAPPDATA'])/'com.epicgames.eglv2/FabLibrary'
    root = Path(source) if source else next(library.glob('*-0958445b/**/G36_Body_Base.fbx')).parents[1]
    OUT.mkdir(parents=True,exist_ok=True)
    data = {}
    for part,name in PARTS.items():
        folder = root/name
        textures(folder,part)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.wm.fbx_import(filepath=str(folder/(name+'.fbx')))
        obj, = bpy.context.selected_objects
        mesh = obj.data
        mesh.transform(obj.matrix_world)
        mesh.update()
        normals = [(n.vector.x,-n.vector.y,n.vector.z) for n in mesh.corner_normals]
        for v in mesh.vertices:
            v.co = (v.co.x*100,-v.co.y*100,v.co.z*100)
        boxes = islands(mesh)
        mesh.update()
        uv = mesh.uv_layers.active.data
        groups = data[part] = {}
        for tri in mesh.loop_triangles:
            bone = assign(part,boxes[tri.vertices[0]])
            if not bone or tri.area<1e-7:
                continue
            rows = groups.setdefault(bone,[])
            for index in tri.loops:
                loop = mesh.loops[index]
                pos = fit(part,*mesh.vertices[loop.vertex_index].co)
                normal = normals[index]
                u,v = uv[index].uv
                rows.append([round(n,6) for n in (*pos,*normal,u,1-v)])
        print(part,{k:len(v)//3 for k,v in groups.items()},flush=True)
    with gzip.open(OUT/'G36K.json.gz','wt',compresslevel=4) as stream:
        json.dump(data,stream,separators=(',',':'))


if __name__=='__main__':
    bake()
