"""Shared rifle mesh generation for Unreal Editor."""
import math

import unreal as u


geo = u.GeometryScript_AssetUtils
success = u.GeometryScriptOutcomePins.SUCCESS


class Model:
    """Profile coordinates: forward, transverse, up. The kit's rifle points along +Y."""
    def __init__(self, rifle=False):
        self.mesh = u.DynamicMesh()
        self.rifle = rifle
        self.parts = {}
        self.rows = {}

    def face(self, mat, bone, *pts):
        verts, norms, uv, tris = self.parts.setdefault((mat, bone), ([], [], [], []))
        if self.rifle:
            pts = [(-y, x, z) for x, y, z in pts]
        a, b, c = [u.Vector(*p) for p in pts[:3]]
        n = (b-a).cross(c-a)
        if n.length() < 1e-6:
            return
        i = len(verts)
        verts.extend(u.Vector(*p) for p in pts)
        norms.extend([n/n.length()]*len(pts))
        uv.extend(u.Vector2D(*q) for q in [(0, 0), (1, 0), (1, 1), (0, 1)][:len(pts)])
        tris.append(u.IntVector(i, i+2, i+1))
        if len(pts) == 4:
            tris.append(u.IntVector(i, i+3, i+2))

    def panel(self, mat, outline, width, side=0, bone='w_frame', bevel=.06):
        # Convex side silhouettes with a small broken edge for grazing highlights.
        area = sum(outline[i-1][0]*z-outline[i-1][1]*x for i, (x, z) in enumerate(outline))
        if area < 0:
            outline = outline[::-1]
        cx, cz = [sum(a)/len(a) for a in zip(*outline)]
        b = min(width*.45, bevel)
        def loop(y, inset):
            return [(x+math.copysign(min(inset, abs(cx-x)*.3), cx-x), y+side,
                     z+math.copysign(min(inset, abs(cz-z)*.3), cz-z)) for x, z in outline]
        rings = [loop(width,b), loop(width-b,0), loop(b-width,0), loop(-width,b)]
        for a, h in zip(rings, rings[1:]):
            for i in range(len(a)):
                self.face(mat, bone, a[i-1], a[i], h[i], h[i-1])
        a, h = rings[0], rings[-1]
        for i in range(1,len(a)-1):
            self.face(mat, bone, a[0],a[i+1],a[i])
            self.face(mat, bone, h[0],h[i],h[i+1])

    def box(self, mat, x, end, z, top, width, side=0, **kw):
        self.panel(mat, [(x,z),(end,z),(end,top),(x,top)], width, side, **kw)

    def loft(self, mat, sections, vertical=False, bone='w_frame', open_end=False):
        """Rounded rectangular sections: station, side-view center, half-height, half-width."""
        rings = []
        for station,mid,h,w in sections:
            ring = []
            for i in range(24):
                angle = math.tau*i/24
                c,s = [math.copysign(abs(v)**.54,v) for v in (math.cos(angle),math.sin(angle))]
                ring.append((mid+h*c,w*s,station) if vertical else (station,w*c,mid+h*s))
            rings.append(ring)
        for a,b in zip(rings,rings[1:]):
            for i in range(len(a)):
                self.face(mat,bone,a[i-1],a[i],b[i],b[i-1])
        for i in range(1,len(rings[0])-1):
            self.face(mat,bone,rings[0][0],rings[0][i+1],rings[0][i])
            if not open_end:
                self.face(mat,bone,rings[-1][0],rings[-1][i],rings[-1][i+1])

    def magwell_edge(self, shell, trim, shoulder, rim):
        # Join the receiver to a narrow rolled edge, not a second box over it.
        # Stations are rear, front, half width, rear height and front height.
        def ring(station, inset=0, lift=0):
            rear,front,w,z,h = station
            rear += inset
            front -= inset
            w -= inset
            c = .12
            return [(x,y,z+lift+(h-z)*(x-rear)/(front-rear)) for x,y in
                    [(rear+c,-w),(front-c,-w),(front,-w+c),(front,w-c),
                     (front-c,w),(rear+c,w),(rear,w-c),(rear,-w+c)]]

        base = ring(rim,.025)
        prev = base
        for mat,row in [(trim,ring(rim,0,.04)),(trim,ring(rim,0,.14)),
                        (shell,ring(rim,.025,.18)),(shell,ring(shoulder))]:
            for i in range(len(row)):
                self.face(mat,'w_frame',prev[i-1],prev[i],row[i],row[i-1])
            prev = row
        for i in range(1,len(base)-1):
            self.face(trim,'w_frame',base[0],base[i+1],base[i])

    def turned(self, mat, profile, center=(0,0,2.05), axis=0, steps=40, bone='w_frame'):
        def pt(x, r, i):
            t = math.tau*i/steps
            p = [0.,0.,0.]
            p[axis] = x
            p[(axis+1)%3] = r*math.cos(t)
            p[(axis+2)%3] = r*math.sin(t)
            return tuple(a+b for a,b in zip(center,p))
        for (x,r),(y,s) in zip(profile,profile[1:]):
            for i in range(steps):
                a,b,c,h = pt(x,r,i),pt(x,r,i+1),pt(y,s,i+1),pt(y,s,i)
                self.face(mat,bone,*((a,c,h) if not r else (a,b,c) if not s else (a,b,c,h)))

    def legend(self, mat, text, center, depth, z, scale, thickness=.55, side=-1):
        """Centered lettering, readable from the chosen receiver side."""
        glyphs = {
            'A':'000415253430 0232','C':'3526160501102031','G':'35261605011020313313',
            'B':'00062635342303 2332312000','D':'00061635311000',
            'E':'360600 0323 0030','F':'360600 0323','M':'0006234640',
            'N':'00063036','P':'00062635342303','V':'061036','W':'0600234046',
            'Y':'061336 1310','Z':'06360030','1':'051610 0020','2':'05162635340030',
            '5':'3606032332312000','9':'00103235261605041333','.':'1011',',':'1100',
            '4':'3630 360232',"'":'1614',
            'H':'0600 3630 0333','I':'0626 1610 0020','K':'0600 0336 0330',
            'L':'060030','O':'162635312010010516','R':'00062635342303 1330',
            'S':'362616050413233231201000','T':'0646 2620','U':'060110203136',
            '0':'162635312010010516','3':'0626353423 132332312000','6':'26160501102031322303',
            '-':'0333',' ':''
        }
        start = center+(5*len(text)-2)*scale*.5
        for j,ch in enumerate(text):
            for path in glyphs[ch].split():
                pts = [(start-(5*j+int(a))*scale,z+int(b)*scale)
                       for a,b in zip(path[::2],path[1::2])]
                for (x,h),(a,k) in zip(pts,pts[1:]):
                    length = thickness*scale*.5/math.hypot(a-x,k-h)
                    dx,dz = (k-h)*length,(x-a)*length
                    corners = [(x+dx,h+dz),(a+dx,k+dz),(a-dx,k-dz),(x-dx,h-dz)]
                    self.face(mat,'w_frame',*((center+side*(center-p),side*depth,q) for p,q in corners))

    def pistol_round(self, brass, copper, center, index):
        # Shared magazine materials use UV.x as a one-based feed position.
        # Opaque bodies need only the rounds visible between the lips.
        case = [(-1.47,0),(-1.47,.46),(-1.36,.46),(-1.33,.38),(-1.24,.38),
                (-1.21,.46),(.44,.44),(.44,0)]
        tip = [(.43,.407),(.88,.397),(1.18,.32),(1.39,.18),(1.47,0)]
        bone = 'magazine'
        pieces = [(brass,case),(copper,tip)]
        for mat,profile in pieces:
            start = len(self.parts[mat,bone][2]) if (mat,bone) in self.parts else 0
            self.turned(mat,profile,center,steps=16,bone=bone)
            for uv in self.parts[mat,bone][2][start:]:
                uv.x = index

    def fastener(self, rim, socket, x, y, z, radius):
        side = math.copysign(1,y)
        self.turned(rim,[(-.09,0),(-.09,radius),(.09,radius),(.09,0)],(x,y,z),1,24)
        self.turned(socket,[(-.014,0),(-.014,radius*.53),(.014,radius*.53),(.014,0)],
                    (x,y+.09*side,z),1,6)

    def build(self, source=None, magazine_forward=0, target=None):
        if target is not None:
            self.mesh = target
        elif self.rifle:
            ref = u.DynamicMesh()
            read = u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA)
            assert geo.copy_mesh_from_skeletal_mesh(source,ref,u.GeometryScriptCopyMeshFromAssetOptions(),read)[1] == success
            ref.copy_bones_from_mesh(self.mesh)
            self.mesh.mesh_create_bone_weights()
        for (mat,bone),(verts,normals,uv,tris) in self.parts.items():
            first = self.mesh.get_vertex_count()
            # Seat every magazine part together, without changing the shared rig.
            if bone == 'w_magazine' and magazine_forward:
                verts = [v + u.Vector(0,magazine_forward,0) for v in verts]
            # AppendBuffersToMesh resets the mesh-wide UV count on each call.
            rows = self.rows.get((mat,bone))
            if self.rows and rows is None:
                rows = [u.Vector2D(0,0)]*len(verts)
            buf = u.GeometryScriptSimpleMeshBuffers(vertices=verts,normals=normals,uv0=uv,
                uv1=rows or [],triangles=tris)
            self.mesh.append_buffers_to_mesh(buf,mat)
            if self.rifle:
                _,valid,index = self.mesh.get_bone_index(bone)
                assert valid, bone
                weights = [u.GeometryScriptBoneWeight(bone_index=index,weight=1)]
                for i in range(first, self.mesh.get_vertex_count()):
                    assert self.mesh.set_vertex_bone_weights(i, weights)[1]
        return self.mesh

    def sweep(self, mat, rings, bone='w_frame', open_arc=False):
        # Share normals across the curved skin only; the end caps have a hard lip.
        count = len(rings[0])
        normals = []
        for j,ring in enumerate(rings):
            row = []
            for i in range(count):
                def vec(a,b):
                    x,y,z = (q-p for p,q in zip(a,b))
                    return u.Vector(-y,x,z)
                if open_arc and i in (0,count-1):
                    # The rolled edge meets the flat side wall, not the opposite edge.
                    row.append(u.Vector(-math.copysign(1,ring[i][1]),0,0))
                    continue
                tangent = vec(ring[i-1],ring[(i+1)%count])
                along = vec(rings[max(0,j-1)][i],rings[min(j+1,len(rings)-1)][i])
                n = tangent.cross(along)
                row.append(n/n.length())
            normals.append(row)
        for j in range(1,len(rings)):
            a,b = rings[j-1:j+1]
            for i in range(int(open_arc),count):
                self.face(mat,bone,a[i-1],a[i],b[i],b[i-1])
                dst = self.parts[mat,bone][1]
                dst[-4:] = [normals[j-1][i-1],normals[j-1][i],normals[j][i],normals[j][i-1]]
        for i in range(1,count-1):
            self.face(mat,bone,rings[0][0],rings[0][i+1],rings[0][i])
            self.face(mat,bone,rings[-1][0],rings[-1][i],rings[-1][i+1])

    def molded(self, mat, sections, vertical=False, power=.55, bone='w_frame'):
        # Corner cutting rounds the side profile without overshooting the design envelope.
        for _ in range(1 if len(sections)<5 else 2):
            rows = [sections[0]]
            for a,b in zip(sections,sections[1:]):
                for t in (.25,.75):
                    rows.append(tuple(x+(y-x)*t for x,y in zip(a,b)))
            sections = rows+[sections[-1]]
        rings = []
        for station,mid,h,w,*slope in sections:
            ring = []
            for i in range(32):
                angle = math.tau*i/32
                c,s = [math.copysign(abs(v)**power,v) for v in (math.cos(angle),math.sin(angle))]
                if vertical:
                    ring.append((mid+h*c,w*s,station+(slope[0]*c if slope else 0)))
                else:
                    ring.append((station,w*c,mid+h*s))
            rings.append(ring)
        self.sweep(mat,rings,bone)
