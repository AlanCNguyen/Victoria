"""Separate both levers and omit the privacy doors' baked copies of runtime pins."""
import unreal as u


ROOT = '/Game/Apartment/'
OUT = ROOT+'Hardware/'
DATA = OUT+'DA_DoorHardware'
ASSETS = u.EditorAssetLibrary
GEO = u.GeometryScript_AssetUtils
OK = u.GeometryScriptOutcomePins.SUCCESS


def read(source):
    mesh = u.DynamicMesh()
    assert GEO.copy_mesh_from_static_mesh(source,mesh,u.GeometryScriptCopyMeshFromAssetOptions(),
                                         u.GeometryScriptMeshReadLOD())[1]==OK
    return mesh


def extract(source, pivot):
    mesh = read(source)
    points = mesh.get_all_vertex_positions(False)[1].convert_vector_list_to_array()
    # Select whole connected pieces, never a slice through the spindle.
    links = {}
    for i in range(mesh.get_triangle_count()):
        tri = mesh.get_triangle_indices(i)[0].to_tuple()
        for v in tri:
            links.setdefault(v,set()).update(tri)
    bars, pins = set(), set()
    panels = 0
    pin_y = {'SM_Apt_PrivacyBath': -50, 'SM_Apt_PrivacyBedroom': -52}.get(source.get_name())
    for start in list(links):
        if start not in links:
            continue
        todo,group = [start],set()
        while todo:
            v = todo.pop()
            if v not in group:
                group.add(v)
                todo.extend(links.pop(v))
        verts = [points[v] for v in group]
        if (all(abs(p.x)>6 and abs(p.z-pivot.z)<2 and abs(p.y-pivot.y)<15 for p in verts)
                and max(p.y for p in verts)-min(p.y for p in verts)>10):
            bars.update(group)
        elif pin_y is not None and all(abs(p.y-pin_y)<1.5 and abs(p.x)<3.5 for p in verts):
            pins.update(group)
        elif source.get_name() == 'SM_Apt_ThreeB' and all(
                3 < abs(p.y) < 46.5 and 2 < abs(p.x) < 4.5 for p in verts):
            # Keep the raised panels inside the 43 cm lock-plate edge on
            # both faces. Butt the horizontal moldings against the stiles.
            panels += 1
            rail = max(p.y for p in verts)-min(p.y for p in verts) > 38 and (
                max(p.z for p in verts)-min(p.z for p in verts) < 3)
            for vertex in group:
                p = points[vertex]
                y = abs(p.y)
                if rail:
                    y = 6.325 + (y-5.5)*(37.35/39)
                y = 4 + (y-4)*.88
                assert mesh.set_vertex_position(vertex,u.Vector(p.x,y if p.y>0 else -y,p.z),True)[1]
    if source.get_name() == 'SM_Apt_ThreeB':
        assert panels == 48, panels
    if pin_y is not None:
        assert pins and {round(points[i].z/89) for i in pins} == {-1,0,1},source
    assert bars and min(points[i].x for i in bars)<0<max(points[i].x for i in bars),source
    arm = read(source)
    total = mesh.get_triangle_count()
    for i in range(total):
        vertex = mesh.get_triangle_indices(i)[0].x
        if vertex not in bars:
            arm.delete_triangle_from_mesh(i,True)
        if vertex in bars or vertex in pins:
            mesh.delete_triangle_from_mesh(i,True)
    for part in (mesh,arm):
        part.compact_mesh()
    assert (mesh.get_triangle_count()+arm.get_triangle_count()<total) == bool(pins)
    arm.transform_mesh(u.Transform(location=u.Vector(0,-pivot.y,-pivot.z)))
    u.log('HARDWARE '+str((source.get_name(),total,arm.get_triangle_count(),arm.get_mesh_bounding_box())))
    return mesh,arm


def write(source, mesh, suffix):
    path = OUT+source.get_name()+suffix
    asset = u.load_asset(path) if ASSETS.does_asset_exist(path) else ASSETS.duplicate_asset(source.get_path_name(),path)
    assert asset
    options = u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_tangents=True)
    assert GEO.copy_mesh_to_static_mesh(mesh,asset,options,u.GeometryScriptMeshWriteLOD(),False)[1]==OK
    source_body = source.get_editor_property('body_setup')
    body = asset.get_editor_property('body_setup')
    body.set_editor_property('agg_geom',source_body.get_editor_property('agg_geom') if suffix=='_Leaf' else u.KAggregateGeom())
    if suffix=='_Leaf':
        asset.set_editor_property('allow_cpu_access', True)
        body.set_editor_property('phys_material',source_body.get_editor_property('phys_material'))
    assert ASSETS.save_loaded_asset(asset,False)
    return asset


def build():
    parts = []
    for name,y,z,depth,reach in [('ThreeB',47,-9,9,6),('PrivacyBath',40,-11,8,5),
                                ('PrivacyBedroom',42,-11,8,5)]:
        source = u.load_asset(ROOT+'SM_Apt_'+name)
        pivot = u.Vector(0,y,z)
        leaf,lever = extract(source,pivot)
        assert pivot.y==y and pivot.z==z
        part = u.VictoriaDoorParts()
        part.set_editor_property('source',source)
        part.set_editor_property('leaf',write(source,leaf,'_Leaf'))
        part.set_editor_property('lever',write(source,lever,'_Lever'))
        part.set_editor_property('pivot',pivot)
        part.set_editor_property('grip',u.Vector(depth,-reach,0))
        parts.append(part)
    if ASSETS.does_asset_exist(DATA):
        data = u.load_asset(DATA)
    else:
        factory = u.DataAssetFactory()
        factory.set_editor_property('data_asset_class',u.VictoriaDoorHardware)
        data = u.AssetToolsHelpers.get_asset_tools().create_asset('DA_DoorHardware',OUT,u.VictoriaDoorHardware,factory)
    data.set_editor_property('parts',parts)
    for part in data.get_editor_property('parts'):
        u.log('SPINDLE '+str(part.get_editor_property('pivot')))
        assert part.get_editor_property('pivot').y>0
    assert ASSETS.save_loaded_asset(data,False)


if __name__=='__main__':
    build()
