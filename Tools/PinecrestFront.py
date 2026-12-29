"""Dress the motel front after the roadside-motel reference. Run in the editor outside PIE.

Rebuildable: removes the actors tagged PinecrestFront and places them again.
Fab sources and licenses are listed in Docs/PinecrestMotel.md.
"""
import json
import math
import os
import random
import runpy
from pathlib import Path

import unreal as u


TOOLS = Path(u.Paths.project_dir())/'Tools'
ROOT = '/Game/Env/Pinecrest/Front/'
TAG = 'PinecrestFront'
BUILD = runpy.run_path(str(TOOLS/'BuildPinecrest.py'))
module, asset = BUILD['module'], BUILD['asset']
V, R = u.Vector, u.Rotator
lib = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
SURFACES = '/Game/Fab/Megascans/Surfaces/'
SCANS = {'gravel': ('Gravel_Ground_vi0maebg', 'Gravel Ground-c19d425f'),
         'shingle': ('Wood_Roof_Shingles_tmllfixn', 'Wood Roof Shingles-b629335f'),
         'brick': ('Pink_Brick_Wall_ugfnch2lw', 'Pink Brick Wall-d589ca39'),
         'road': ('Asphalt_Road_tiggcjdo', 'Asphalt Road-fc52e5d3'),
         'walk': ('Concrete_Sidewalk_uhrofcig', 'Concrete Sidewalk-c6ceb7d9')}
FENCE = '/Game/Fab/Megascans/Models/Modular_Wooden_Fence/xfrobaziy_tier_2/StaticMeshes/xfrobaziy_LOD0_TIER2_000'
BAYS = [-2970+540*i for i in range(11)]
NEWS = '/Game/Fab/NewspaperBox/newspaper_box_with_mat/StaticMeshes/Object_4'
POT = '/Game/Fab/PottedPlants/optimized_potted_plants/StaticMeshes/Pot_1_Low_PolyPlant_0'
PAINTS = {
    # name: colour, roughness, glow
    'Siding': ((.66, .61, .47), .62, 0), 'Trim': ((.055, .030, .022), .55, 0),
    'White': ((.74, .73, .68), .5, 0), 'SignRed': ((.33, .016, .012), .42, 0),
    'SignBoard': ((.62, .57, .43), .6, 0), 'Black': ((.012, .012, .013), .32, 0),
    'PaperRed': ((.30, .015, .012), .45, 0), 'Metal': ((.22, .23, .22), .35, 0),
    'Label': ((.36, .24, .10), .4, 0), 'Yellow': ((.80, .50, .02), .5, 0),
    'Green': ((.03, .34, .11), .5, 0), 'Soil': ((.035, .042, .014), .97, 0),
    'NeonOrange': ((1., .23, .01), .3, 6.), 'NeonRed': ((1., .015, .01), .3, 6.),
}


def paint(name):
    return ROOT+'MI_Front_'+name


def surface(name):
    return asset('/Game/Gameplay/Surfaces/PhysicalMaterials/PM_'+name)


def set_surface(instance, name):
    """An instance inherits its parent's surface unless the override flag is set too."""
    instance.set_editor_property('override_phys_material', True)
    instance.set_editor_property('phys_material', surface(name))


# Penetration and impact response of each finish.
FINISH_SURFACE = {'Siding': 'WoodSoft', 'Trim': 'WoodSoft', 'White': 'WoodSoft', 'SignBoard': 'WoodSoft',
                  'SignRed': 'MetalThin', 'Black': 'MetalThin', 'PaperRed': 'MetalThin', 'Metal': 'MetalThin',
                  'Label': 'Plastic', 'Yellow': 'MetalThin', 'Green': 'MetalThin', 'Soil': 'Solid',
                  'NeonOrange': 'Glass', 'NeonRed': 'Glass'}


def import_sources():
    """Bring in the downloaded files the Fab launcher does not add to a project itself."""
    library = Path(os.environ['LOCALAPPDATA'])/'com.epicgames.eglv2/FabLibrary'
    wanted = []
    for name, listing in SCANS.values():
        files = next(library.glob(listing+'/*_2k'), library)
        wanted += [(SURFACES+name+'/'+name+'_2K_BaseColor', files/(name+'_2K_BaseColor.jpg')),
                   (SURFACES+name+'/'+name+'_2K_Normal', files/(name+'_2K_Normal.jpg')),
                   (SURFACES+name+'/'+name+'_2K_ORM', TOOLS.parent/('Saved/Front/%s_2K_ORM.png' % name))]
    wanted += [(NEWS, library/'Newspaper Box With Mat-a9f12ef1/newspaper_box_with_mat.glb'),
               (POT, library/'Optimized Potted Plants-f37cf699/optimized_potted_plants.glb'),
               (FENCE, library/'Modular Wooden Fence-117eb23f/modular_wooden_fence_xfrobaziy_ue_mid/xfrobaziy_tier_2.gltf')]
    for target, source in wanted:
        if lib.does_asset_exist(target):
            continue
        assert source.exists(), 'Download from Fab first: %s' % source
        folder = (FENCE.split('/xfrobaziy_')[0] if target == FENCE else
                  target.rsplit('/', 1)[0] if target.startswith(SURFACES)
                  else target.split('/optimized_')[0].split('/newspaper_')[0])
        task = u.AssetImportTask()
        for key, value in dict(filename=str(source), destination_path=folder, automated=True, save=True).items():
            task.set_editor_property(key, value)
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])


def scan_textures(key):
    name = SCANS[key][0]
    return {slot: SURFACES+name+'/'+name+'_2K_'+suffix
            for slot, suffix in [('B', 'BaseColor'), ('N', 'Normal'), ('ORM', 'ORM')]}


def scan_instance(instance, name, textures, tint, repeat, response=None, hard=None):
    mi = instance(ROOT+'MI_Front_'+name, '/Game/Env/Pinecrest/Finishes/M_Pinecrest_Scan')
    for key, path in textures.items():
        MEL.set_material_instance_texture_parameter_value(mi, key, asset(path))
    MEL.set_material_instance_vector_parameter_value(mi, 'Tint', u.LinearColor(*tint, 1))
    MEL.set_material_instance_vector_parameter_value(mi, 'Repeat', u.LinearColor(repeat, repeat, 0, 1))
    if response:
        MEL.set_material_instance_vector_parameter_value(mi, 'Response', u.LinearColor(*response, 1))
    if hard:
        set_surface(mi, hard)
    assert lib.save_loaded_asset(mi, False)


def make_materials():
    base = ROOT+'M_Front_Paint'
    tools = u.AssetToolsHelpers.get_asset_tools()
    if not lib.does_asset_exist(base):
        mat = tools.create_asset('M_Front_Paint', ROOT[:-1], u.Material, u.MaterialFactoryNew())
        colour = MEL.create_material_expression(mat, u.MaterialExpressionVectorParameter, -500, 0)
        colour.set_editor_property('parameter_name', 'Color')
        rough = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -500, 250)
        rough.set_editor_property('parameter_name', 'Roughness')
        glow = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -500, 400)
        glow.set_editor_property('parameter_name', 'Glow')
        emit = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -200, 300)
        assert MEL.connect_material_expressions(colour, '', emit, 'A')
        assert MEL.connect_material_expressions(glow, '', emit, 'B')
        assert MEL.connect_material_property(colour, '', u.MaterialProperty.MP_BASE_COLOR)
        assert MEL.connect_material_property(rough, '', u.MaterialProperty.MP_ROUGHNESS)
        assert MEL.connect_material_property(emit, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
        MEL.set_material_usage(mat, u.MaterialUsage.MATUSAGE_NANITE)
        MEL.recompile_material(mat)
        assert lib.save_loaded_asset(mat, False)
    master = asset(base)
    master.set_editor_property('phys_material', surface('WoodSoft'))
    assert lib.save_loaded_asset(master, False)

    def instance(path, parent):
        if lib.does_asset_exist(path):
            return u.load_asset(path)
        folder, name = path.rsplit('/', 1)
        made = tools.create_asset(name, folder, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(made, asset(parent))
        return made

    for name, (rgb, rough, glow) in PAINTS.items():
        mi = instance(paint(name), base)
        MEL.set_material_instance_vector_parameter_value(mi, 'Color', u.LinearColor(*rgb, 1))
        MEL.set_material_instance_scalar_parameter_value(mi, 'Roughness', rough)
        MEL.set_material_instance_scalar_parameter_value(mi, 'Glow', glow)
        set_surface(mi, FINISH_SURFACE[name])
        assert lib.save_loaded_asset(mi, False)
    for key in SCANS:
        for slot, path in scan_textures(key).items():
            tex = asset(path)
            props = dict(srgb=slot == 'B')
            if slot == 'N':
                props.update(flip_green_channel=True,
                             compression_settings=u.TextureCompressionSettings.TC_NORMALMAP)
            if slot == 'ORM':
                props.update(compression_settings=u.TextureCompressionSettings.TC_MASKS)
            for prop, value in props.items():
                tex.set_editor_property(prop, value)
            assert lib.save_loaded_asset(tex, False)
    scan_instance(instance, 'Gravel', scan_textures('gravel'), (1.25, 1.08, .88), 260., hard='Solid')
    scan_instance(instance, 'Shingle', scan_textures('shingle'), (.58, .46, .40), 200., hard='WoodSoft')
    scan_instance(instance, 'Road', scan_textures('road'), (.80, .80, .82), 200., hard='Concrete')
    scan_instance(instance, 'Walk', scan_textures('walk'), (1., .97, .92), 200., hard='Concrete')
    # The pink brick scan, drained to a plain cream.
    scan_instance(instance, 'BrickCream', scan_textures('brick'), (1.5, 1.44, 1.3), 130.,
                  response=(.08, .55, .5), hard='Brick')
    # Painted planks already in the project; scaled so a board is one 12 cm course.
    planks = '/Game/Env/Pinecrest/Finishes/MI_Pinecrest_Linen'
    textures = {key: MEL.get_material_instance_texture_parameter_value(asset(planks), key).get_path_name()
                for key in ('B', 'N', 'ORM')}
    scan_instance(instance, 'Clapboard', textures, (1.5, 1.4, 1.14), 120., response=(.12, .45, .5),
                  hard='WoodSoft')


def spans(low, high, gaps):
    """Parts of [low, high] left over after cutting out the gaps."""
    out = []
    for a, b in sorted(gaps):
        if min(a, high) > low:
            out.append((low, min(a, high)))
        low = max(low, b)
    if low < high:
        out.append((low, high))
    return out


DOOR, WINDOW = (-183, -45), (30, 222)


def front_module(name, core, parts):
    """module() keeps a mesh's slot list, so update it first when a rebuild changes finishes."""
    path = BUILD['ROOT']+'SM_Pinecrest_'+name
    if lib.does_asset_exist(path):
        slots = list(dict.fromkeys(p[0].split('/')[-1] for p in parts))
        u.load_asset(path).set_editor_property('static_materials',
                                               [u.StaticMaterial(material_slot_name=k) for k in slots])
    return module(name, core, parts, True)


def shell_modules():
    wall = []
    for x0, x1 in spans(-270, 270, [DOOR]):
        wall += [(paint('SignBoard'), (x0+x1)/2, 10, 44, x1-x0, 4, 88),
                 (paint('White'), (x0+x1)/2, 13, 89.5, x1-x0, 10, 3)]
    for x0, x1 in spans(-270, 270, [DOOR]):
        wall.append((ROOT+'MI_Front_BrickCream', (x0+x1)/2, 13, 44, x1-x0, 4, 88))
    for z in range(84, 296, 12):
        height = min(12, 296-z)
        gaps = ([DOOR] if z < 233 else []) + ([WINDOW] if z < 229 and z+height > 90 else [])
        for x0, x1 in spans(-270, 270, gaps):
            wall.append((ROOT+'MI_Front_Clapboard', (x0+x1)/2, 10, z+height/2, x1-x0, 2, height+.6, -6))
    slope = math.tan(math.radians(10))
    roof = [(ROOT+'MI_Front_Shingle', 0, -44, 381-6*slope+3.2, 540, 678, 1.6, 10)]
    roof += [(paint('Trim'), 0, 299, 309, 540, 5, 24), (paint('Trim'), 0, 305, 317, 540, 9, 8)]
    return front_module('FrontWall', 'WoodSoft', wall), front_module('FrontRoof', 'WoodSoft', roof)


def gable_module():
    parts = []
    for z in range(312, 750, 12):
        width = 900 if z < 594 else 900*(752-z-6)/152
        if width <= 20:
            continue
        parts += [(ROOT+'MI_Front_Clapboard', 0, 142, z+6, width, 8, 12),
                  (ROOT+'MI_Front_Clapboard', 0, 148, z+6, width, 2, 12.6, -6)]
    for side in (-1, 1):
        parts += [(ROOT+'MI_Front_Clapboard', side*444, -130, 460, 12, 540, 284),
                  (paint('White'), side*450, 152, 462, 12, 8, 288),
                  (paint('Trim'), side*247, -117, 681, 520, 608, 13, 0, -side*18.1),
                  (paint('White'), side*243, 172, 667, 500, 24, 7, 0, -side*18.1)]
    parts.append((paint('Trim'), 0, 156, 351, 760, 14, 12))
    for x in range(-340, 341, 170):
        parts += [(paint('Black'), x, 165, 362, 9, 16, 9), (paint('Black'), x, 160, 357, 3, 5, 8)]
    parts.append((paint('SignBoard'), 0, 153, 505, 650, 5, 152))
    return front_module('FrontGable', 'WoodSoft', parts)


def prop_modules():
    downspout = [(paint('Trim'), 0, 19, 135, 7, 7, 270),
                 (paint('Trim'), 0, 158, 285, 7, 284, 7, -6)]
    meter = [(paint('Metal'), 0, 14, 150, 24, 8, 34), (paint('Black'), 0, 21, 156, 17, 6, 17),
             (paint('White'), 0, 24.5, 156, 12, 2, 12), (paint('Metal'), 0, 14, 196, 4, 4, 60)]
    sign = [(paint('Black'), 0, 0, 0, 128, 3, 34)]
    return (front_module('FrontDownspout', 'MetalThin', downspout),
            front_module('FrontMeter', 'MetalThin', meter),
            front_module('FrontNeonBoard', 'MetalThin', sign))


def lettering_mesh(name, contours, finish, width, height, depth):
    """Extruded glyph outlines, centred on the origin, reading toward +Y."""
    path = ROOT+'SM_Front_'+name
    lists = u.GeometryScript_PolygonList
    shape = None
    for contour in contours:
        points = [V(p[0], p[1], 0) for p in contour]
        if (points[0]-points[-1]).length() < .05:
            points.pop()
        simple = u.GeometryScript_SimplePolygon.conv_array_to_geometry_script_simple_polygon(points)
        single = lists.create_polygon_list_from_simple_polygons([simple])
        # Even-odd fill: counters inside letters become holes.
        shape = single if shape is None else lists.polygons_exclusive_or(shape, single)
    flat = u.DynamicMesh()
    u.GeometryScript_Primitives.append_polygon_list_triangulation(
        flat, u.GeometryScriptPrimitiveOptions(), u.Transform(), shape,
        u.GeometryScriptPolygonsTriangulationOptions())
    extrude = u.GeometryScriptMeshLinearExtrudeOptions()
    extrude.set_editor_property('distance', 1.)
    extrude.set_editor_property('direction_mode', u.GeometryScriptLinearExtrudeDirection.FIXED_DIRECTION)
    extrude.set_editor_property('direction', V(0, 0, 1))
    u.GeometryScript_MeshModeling.apply_mesh_linear_extrude_faces(flat, extrude, u.GeometryScriptMeshSelection())
    box = u.GeometryScript_MeshQueries.get_mesh_bounding_box(flat)
    size, centre = box.max-box.min, (box.max+box.min)*.5
    u.GeometryScript_MeshTransforms.translate_mesh(flat, V(-centre.x, -centre.y, -centre.z))
    sx = width/size.x
    sy = height/size.y if height else sx
    u.GeometryScript_MeshTransforms.scale_mesh(flat, V(sx, sy, depth/size.z), V(0, 0, 0), True)
    u.GeometryScript_MeshTransforms.rotate_mesh(flat, R(-90, 0, 0), V(0, 0, 0))
    u.GeometryScript_Normals.set_per_face_normals(flat)
    if lib.does_asset_exist(path):
        mesh = u.load_asset(path)
        u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(
            flat, mesh, u.GeometryScriptCopyMeshToAssetOptions(), u.GeometryScriptMeshWriteLOD(), False)
    else:
        mesh, _ = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(
            flat, path, u.GeometryScriptCreateNewStaticMeshAssetOptions())
    mesh.set_editor_property('static_materials', [u.StaticMaterial(material_interface=asset(paint(finish)))])
    mesh.get_editor_property('body_setup').set_editor_property('phys_material', surface(FINISH_SURFACE[finish]))
    nanite = mesh.get_editor_property('nanite_settings')
    nanite.set_editor_property('enabled', True)
    mesh.set_editor_property('nanite_settings', nanite)
    assert lib.save_loaded_asset(mesh, False)
    return mesh


def place(mesh, label, x, y, z=0, yaw=0, scale=None, finishes=None, solid=True, hit=None):
    a = actors.spawn_actor_from_class(u.StaticMeshActor, V(x, y, z), R(0, 0, yaw))
    a.set_actor_label('Pinecrest Front '+label)
    a.set_editor_property('tags', [TAG])
    a.set_folder_path('Pinecrest/Front')
    comp = a.static_mesh_component
    comp.set_static_mesh(mesh)
    if scale:
        a.set_actor_scale3d(V(*scale))
    for slot, finish in (finishes or {}).items():
        comp.set_material(slot, asset(finish))
    if not solid:
        comp.set_collision_profile_name('NoCollision')
    if hit:
        comp.set_phys_material_override(surface(hit))
    return a


def set_hidden(a):
    a.modify()
    a.set_actor_hidden_in_game(True)
    for comp in a.get_components_by_class(u.PrimitiveComponent):
        comp.modify()
        comp.set_visibility(False)
        comp.set_collision_profile_name('NoCollision')


def office_casings():
    """The guest casings without their number plaque; the office has its own sign."""
    path = BUILD['ROOT']+'SM_Pinecrest_FrontOfficeCasings'
    if lib.does_asset_exist(path):
        return u.load_asset(path)
    assert lib.duplicate_asset(BUILD['ROOT']+'SM_Pinecrest_Casings', path)
    mesh = u.load_asset(path)
    dm = u.DynamicMesh()
    u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(
        mesh, dm, u.GeometryScriptCopyMeshFromAssetOptions(), u.GeometryScriptMeshReadLOD())
    # Plaque box: 60 x 5 x 31 cm centred on (-9, 11, 159); nothing else lies in it.
    found = u.GeometryScript_MeshSelection.select_mesh_elements_in_box(
        dm, u.Box(V(-41, 7, 141), V(23, 15, 177)), u.GeometryScriptMeshSelectionType.TRIANGLES, False, 3)
    selection = next(v for v in (found if isinstance(found, tuple) else [found])
                     if isinstance(v, u.GeometryScriptMeshSelection))
    u.GeometryScript_MeshEdits.delete_selected_triangles_from_mesh(dm, selection)
    u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(
        dm, mesh, u.GeometryScriptCopyMeshToAssetOptions(), u.GeometryScriptMeshWriteLOD(), False)
    body = mesh.get_editor_property('body_setup')
    agg = body.get_editor_property('agg_geom')
    agg.set_editor_property('box_elems', [
        box for box in agg.get_editor_property('box_elems')
        if not (abs(box.get_editor_property('center').z-159) < 1 and abs(box.get_editor_property('x')-60) < 1)])
    body.set_editor_property('agg_geom', agg)
    assert lib.save_loaded_asset(mesh, False)
    return mesh


def fence_run():
    """A 20 m run of the scanned post-and-rail fence, matching one boundary segment."""
    path = ROOT+'SM_Front_FenceRun'
    if lib.does_asset_exist(path):
        return u.load_asset(path)
    panel = asset(FENCE)
    source = u.DynamicMesh()
    u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(
        panel, source, u.GeometryScriptCopyMeshFromAssetOptions(), u.GeometryScriptMeshReadLOD())
    run = u.DynamicMesh()
    step = 2000./12
    for i in range(12):
        u.GeometryScript_MeshEdits.append_mesh(
            run, source, u.Transform(location=V(-1000+i*step, 0, 0), scale=V(step/166., 1, 1)))
    mesh, _ = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(
        run, path, u.GeometryScriptCreateNewStaticMeshAssetOptions())
    mesh.set_editor_property('static_materials', [
        u.StaticMaterial(material_interface=panel.static_materials[0].material_interface)])
    mesh.get_editor_property('body_setup').set_editor_property('phys_material', surface('WoodHard'))
    nanite = mesh.get_editor_property('nanite_settings')
    nanite.set_editor_property('enabled', True)
    mesh.set_editor_property('nanite_settings', nanite)
    assert lib.save_loaded_asset(mesh, False)
    return mesh


def override(a, finishes):
    a.modify()
    comp = a.get_component_by_class(u.StaticMeshComponent)
    comp.modify()
    names = [str(s.material_slot_name) for s in comp.static_mesh.static_materials]
    assert set(names) & set(finishes), (a.get_actor_label(), names, list(finishes))
    for i, name in enumerate(names):
        if name in finishes:
            comp.set_material(i, asset(ROOT+'MI_Front_'+finishes[name]))


def grounds(level):
    """Scanned road and walkway, and a real fence on the boundary. The tall collision wall stays."""
    fence = fence_run()
    for a in level:
        label = a.get_actor_label()
        if label == 'Pinecrest Highway':
            override(a, {'Tar': 'Road', 'Slate': 'Gravel'})
        elif label.startswith('Pinecrest Walk'):
            override(a, {'Linen': 'Walk', 'Mustard': 'Walk'})
        elif label.startswith('Pinecrest Casings'):
            override(a, {'Wainscot': 'White', 'Walnut': 'White', 'SoftWhite': 'White'})
        elif label == 'Pinecrest Gable':
            override(a, {'Bone': 'Clapboard'})
        elif label.startswith('Pinecrest Boundary'):
            a.modify()
            comp = a.get_component_by_class(u.StaticMeshComponent)
            comp.modify()
            comp.set_visibility(False)
            p = a.get_actor_location()
            place(fence, 'Fence', p.x, p.y, -22, a.get_actor_rotation().yaw, solid=False)


def retire(level):
    """Hide what the new front replaces, and repaint the doors and the lot."""
    old = ('Pinecrest P I N E C R E S T', 'Pinecrest M O T E L', 'Pinecrest OFFICE', 'Pinecrest LOBBY',
           'Pinecrest SAFE ROOM', 'Pinecrest CHECK IN   /   ROOM 106  >')
    office = office_casings()
    for a in level:
        label = a.get_actor_label()
        if label == 'Pinecrest Window' and round(a.get_actor_location().x) in (-144, 396):
            # Office panes were opaque slate; VACANCY has to read through them.
            a.modify()
            comp = a.get_component_by_class(u.StaticMeshComponent)
            comp.modify()
            # Translucency needs the conventional render path, as on the guest panes.
            comp.set_editor_property('disallow_nanite', True)
            comp.set_material(0, asset('/Game/Env/Pinecrest/Hub/Materials/M_Hub_SmokedGlass'))
        elif label == 'Pinecrest Casings' and abs(a.get_actor_location().x) == 270:
            a.modify()
            comp = a.get_component_by_class(u.StaticMeshComponent)
            comp.modify()
            comp.set_static_mesh(office)
        elif label in old or label.startswith(('Pinecrest Marquee', 'Pinecrest Column', 'Pinecrest Stall')):
            set_hidden(a)
        elif label.startswith('Pinecrest Entry '):
            leaf = next(c for c in a.get_components_by_class(u.StaticMeshComponent) if c.get_name() == 'DoorMesh')
            a.modify()
            leaf.modify()
            for i, material in enumerate(leaf.get_materials()):
                name = material.get_name() if material else ''
                if not any(k in name for k in ('Nickel', 'Steel', 'Brass', 'Glass', 'Graphite', 'Tar')):
                    leaf.set_material(i, asset(paint('White')))
        elif label.endswith(' Porch'):
            comp = a.get_component_by_class(u.PointLightComponent)
            a.modify()
            comp.modify()
            comp.set_intensity(.5)
        elif label.startswith('Pinecrest Court'):
            a.modify()
            comp = a.get_component_by_class(u.StaticMeshComponent)
            comp.modify()
            comp.set_material(0, lot_material())


def vending(x, y):
    """The pack's stocked machine. Its interaction needs the pack's own pawn component, so it is set dressing."""
    bp = asset('/Game/SocketAndPivot/Vending/Blueprints/BP_Vend_Machine')
    a = actors.spawn_actor_from_class(bp.generated_class(), V(x, y, 0))
    a.set_actor_label('Pinecrest Front Vending machine')
    a.set_editor_property('tags', [TAG])
    a.set_folder_path('Pinecrest/Front')
    for comp in a.get_components_by_class(u.StaticMeshComponent):
        if comp.static_mesh and comp.static_mesh.get_name() in ('SM_Vend_Cabinet', 'SM_Vend_Door'):
            comp.set_phys_material_override(surface('MetalThin'))
    # The pack's lights are tuned for its dark demo room; at dusk exposure they white out the porch.
    for light in a.get_components_by_class(u.RectLightComponent):
        light.modify()
        light.set_intensity(light.intensity*.008)
        light.set_cast_shadows(False)


LOT_SHADER = r'''
struct F {
    float h(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
    float n(float2 p) {
        float2 i = floor(p), t = frac(p); t = t*t*(3.-2.*t);
        return lerp(lerp(h(i), h(i+float2(1,0)), t.x), lerp(h(i+float2(0,1)), h(i+float2(1,1)), t.x), t.y);
    }
    float fbm(float2 p) { float v = 0, a = .5; for (int k = 0; k < 4; k++) { v += a*n(p); p = p*2.07+17.3; a *= .5; } return saturate((v/.9375-.5)*2.1+.5); }
} f;
float2 p = P.xy;
float2 warp = float2(f.fbm(p/420.), f.fbm(p/420.+31.7)) - .5;
float2 q = p + warp*260.;
// Loose stone breaks up the repeat: the same scan at two unrelated scales and angles.
float2 uvA = p/230., uvB = float2(p.x*.8+p.y*.6, p.y*.8-p.x*.6)/610.;
float pick = smoothstep(.38, .62, f.fbm(q/330.));
// Two pairs of compacted tyre tracks curving in from the road.
float lane = q.y - 1350. - 260.*sin(q.x/900.);
float turn = abs(length(q-float2(-900., 2300.)) - 1250.);
float track = max(1.-smoothstep(22., 70., abs(abs(lane)-85.)), 1.-smoothstep(22., 70., abs(turn-90.)));
track *= smoothstep(.25, .6, f.fbm(p/520.+9.));
float damp = smoothstep(.55, .72, f.fbm(q/540.+4.2));
float pud = smoothstep(.79, .83, f.fbm(q/240.+11.) * .76 + damp*.09 + track*.09);
// Dead grass: along the walk, ragged at both ends, and in scattered islands.
float ragged = (f.fbm(p/170.+2.)-.5)*330.;
float edge = max(max(1.-smoothstep(380., 470., p.y+ragged), smoothstep(2030., 2100., p.y-ragged*.4)),
                 max(1.-smoothstep(-3300., -2900., p.x+ragged*2.), smoothstep(2350., 2750., p.x+ragged*2.)));
float islands = smoothstep(.69, .75, f.fbm(q/640.+23.)) * smoothstep(.3, .55, f.fbm(p/60.));
float grass = saturate(max(edge, islands));
// Keep the two office paths worn bare.
grass *= smoothstep(65., 105., abs(p.x+384.)) * smoothstep(65., 105., abs(p.x-156.)) + smoothstep(470., 520., p.y);
'''


def lot_material():
    path = ROOT+'M_Front_Lot'
    if lib.does_asset_exist(path):
        mat = u.load_asset(path)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset('M_Front_Lot', ROOT[:-1], u.Material,
                                                                 u.MaterialFactoryNew())
    textures = scan_textures('gravel')

    def texture(key, y, sampler):
        node = MEL.create_material_expression(mat, u.MaterialExpressionTextureObject, -900, y)
        node.set_editor_property('texture', asset(textures[key]))
        node.set_editor_property('sampler_type', sampler)
        return node

    position = MEL.create_material_expression(mat, u.MaterialExpressionWorldPosition, -900, -200)
    kinds = u.MaterialSamplerType
    outputs = [
        ('B', kinds.SAMPLERTYPE_COLOR, u.CustomMaterialOutputType.CMOT_FLOAT3, u.MaterialProperty.MP_BASE_COLOR, '''
float3 a = Texture2DSample(Tex, TexSampler, uvA).rgb, b = Texture2DSample(Tex, TexSampler, uvB).rgb;
float3 g = lerp(a, b, pick);
float luma = dot(g, float3(.3,.59,.11));
// Pale limestone dust, mottled at truck and pothole scale.
float3 c = lerp(g, luma.xxx, .45) * float3(1.62, 1.52, 1.36);
c *= .55 + .85*f.fbm(q/620.) + .30*(f.fbm(p/95.)-.5);
c = lerp(c, c*1.22+.025, smoothstep(.55,.8,f.fbm(q/380.+51.))*.7);
c = lerp(c, c*.55*float3(1.03,.97,.90), track);
c = lerp(c, c*.45*float3(1.05,.96,.86), damp*.9);
float3 straw = lerp(float3(.13,.105,.055), float3(.29,.25,.135), f.fbm(p/31.)) * (.55+1.6*luma);
c = lerp(c, straw, grass);
return lerp(c, float3(.085,.066,.045), pud);'''),
        ('ORM', kinds.SAMPLERTYPE_MASKS, u.CustomMaterialOutputType.CMOT_FLOAT1, u.MaterialProperty.MP_ROUGHNESS, '''
float r = max(Texture2DSample(Tex, TexSampler, uvA).g, .72);
r = lerp(r, .55, damp*.7);
return lerp(r, .04, pud*(1.-grass));'''),
        ('N', kinds.SAMPLERTYPE_NORMAL, u.CustomMaterialOutputType.CMOT_FLOAT3, u.MaterialProperty.MP_NORMAL, '''
float3 a = UnpackNormalMap(Texture2DSample(Tex, TexSampler, uvA));
float2 slope = a.xy * lerp(1.25, .5, track) * (1.-pud);
return normalize(float3(slope, max(a.z, .35)));'''),
    ]
    for i, (key, sampler, kind, target, code) in enumerate(outputs):
        custom = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -350, i*260)
        pins = []
        for name in ('P', 'Tex'):
            pin = u.CustomInput()
            pin.import_text(f'(InputName="{name}")')
            pins.append(pin)
        custom.set_editor_property('inputs', pins)
        custom.set_editor_property('output_type', kind)
        custom.set_editor_property('code', LOT_SHADER+code)
        assert MEL.connect_material_expressions(position, '', custom, 'P')
        assert MEL.connect_material_expressions(texture(key, i*260, sampler), '', custom, 'Tex')
        assert MEL.connect_material_property(custom, '', target)
    mat.set_editor_property('tangent_space_normal', False)
    mat.set_editor_property('phys_material', surface('Solid'))
    MEL.recompile_material(mat)
    assert lib.save_loaded_asset(mat, False)
    return mat


def dry_grass():
    path = ROOT+'MI_Front_DryGrass'
    if lib.does_asset_exist(path):
        mi = u.load_asset(path)
    else:
        mi = u.AssetToolsHelpers.get_asset_tools().create_asset(
            'MI_Front_DryGrass', ROOT[:-1], u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, asset('/Game/Env/Materials/MI_Grass_Cards'))
    MEL.set_material_instance_vector_parameter_value(mi, 'Tint', u.LinearColor(1.9, 1.35, .7, 1))
    set_surface(mi, 'Solid')
    assert lib.save_loaded_asset(mi, False)
    return path


def parking_lot():
    """Ragged clumps of dead grass where the lot material turns to straw."""
    # retire() has already built the lot material.
    tint = dry_grass()
    rng = random.Random(106)
    grass = asset('/Game/Env/Meshes/SM_Grass')
    height = grass.get_bounding_box().max.z - grass.get_bounding_box().min.z
    clumps = [(rng.uniform(-3200, 2650), rng.uniform(285, 390), 4) for _ in range(95)]
    clumps += [(rng.choice((rng.uniform(-3600, -3050), rng.uniform(2500, 3300))), rng.uniform(300, 2050), 7)
               for _ in range(75)]
    for x, y, count in clumps:
        for _ in range(count):
            px, py = x+rng.gauss(0, 35), y+rng.gauss(0, 22)
            if abs(px+384) < 95 or abs(px-156) < 95 or py < 275:
                continue
            s = rng.uniform(20, 46)/max(height, 1)
            place(grass, 'Dry grass', px, py, -12, rng.uniform(0, 360), scale=(s*.9, s*.9, s),
                  finishes={0: tint}, solid=False)


# Generated room and lobby props, replaced by models from the owned Fab packs.
# label suffix or mesh: (replacement, extra yaw, scale)
PACK = '/Game/FreeFurniturePack/Meshes/'
SWAPS = {
    'SM_Apt_WC': (PACK+'SM_Toilet', -90, (1.15, 1.15, 1.15)),
    'SM_Hub_Nightstand': ('/Game/TableSet01/Meshes/Sm_TableFurniture12', 90, (.95, 1.2, 1.02)),
    'SM_Hub_Landscape': (PACK+'SM_Classic_Picture', 0, (1.4, 1.5, 1.45)),
    'SM_Apt_Settee': (PACK+'SM_Classic_Leather_sofa_2', 0, (1.08, .8, .95)),
    'SM_Apt_KitchenChair': (PACK+'SM_Old_Chair', 0, (1, 1, 1)),
    'SM_Apt_WritingDesk': (PACK+'SM_Old_Table', 0, (1.05, .78, 1.05)),
    'SM_Apt_Aubusson': ('/Game/OldFurniturePack_01/Meshes/SM_Carpet_01', 0, (.72, 1.1, 1)),
}


def find_mesh(path):
    """Vendor packs file their meshes in differing subfolders."""
    if lib.does_asset_exist(path):
        return asset(path)
    root, name = path.split('/')[2], path.rsplit('/', 1)[1]
    hits = [a for a in u.AssetRegistryHelpers.get_asset_registry().get_assets_by_path('/Game/'+root, recursive=True)
            if str(a.asset_name) == name]
    assert hits, 'Restore the Fab pack with '+name
    return asset(str(hits[0].package_name))


def stand_in(mesh, label, box_centre, bottom, yaw, scale):
    """Place a pack mesh so its bounds sit on the old prop's footprint. Purely visual."""
    b = mesh.get_bounding_box()
    mid = (b.min+b.max)*.5
    offset = R(0, 0, yaw).transform().transform_location(V(mid.x*scale[0], mid.y*scale[1], 0))
    return place(mesh, label, box_centre.x-offset.x, box_centre.y-offset.y, bottom-b.min.z*scale[2], yaw,
                 scale=scale, solid=False)


def furnish(level):
    """Hide each generated prop but keep it as the collision and surface proxy."""
    for a in level:
        comp = a.get_component_by_class(u.StaticMeshComponent) if isinstance(a, u.StaticMeshActor) else None
        if not comp or not comp.static_mesh or a.actor_has_tag(TAG):
            continue
        name = comp.static_mesh.get_name()
        if name not in SWAPS and name != 'SM_Pinecrest_Reception':
            continue
        a.modify()
        comp.modify()
        comp.set_visibility(False)
        centre, extent = a.get_actor_bounds(False)
        yaw = a.get_actor_rotation().yaw
        label = a.get_actor_label().removeprefix('Pinecrest ')
        if name == 'SM_Pinecrest_Reception':
            # A row of wooden commodes makes the counter, with one as its return.
            chest = find_mesh(PACK+'SM_Classic_Commode')
            for x in (-147, -49, 49, 147):
                stand_in(chest, 'Counter', V(-192+x, -408, 0), 0, 180, (1.08, 1.2, 1.08))
            stand_in(chest, 'Counter return', V(-356, -521, 0), 0, -90, (1.8, 1.2, 1.08))
            continue
        path, turn, scale = SWAPS[name]
        mesh = find_mesh(path)
        bottom = centre.z-extent.z
        if name == 'SM_Hub_Landscape':
            bounds = mesh.get_bounding_box()
            bottom = centre.z-(bounds.max.z-bounds.min.z)*scale[2]/2
        stand_in(mesh, label, centre, bottom, yaw+turn, scale)


def dress():
    wall, roof = shell_modules()
    for x in BAYS:
        place(wall, 'Wall', x, 0)
        place(roof, 'Roof', x, 0)
    place(gable_module(), 'Gable', 0, 0)
    downspout, meter, board = prop_modules()
    for x in (-458, 458, -2430, 1890):
        place(downspout, 'Downspout', x, 0)
    place(meter, 'Meter', -497, 0)

    glyphs = json.loads((TOOLS/'PinecrestSignGlyphs.json').read_text())
    motel = lettering_mesh('SignMotel', glyphs['MOTEL'], 'SignRed', 605, 124, 13)
    script = lettering_mesh('SignScript', glyphs['Pinecrest'], 'SignRed', 390, 0, 10)
    office = lettering_mesh('NeonOffice', glyphs['OFFICE'], 'NeonOrange', 112, 22, 2.5)
    vacancy = lettering_mesh('NeonVacancy', glyphs['VACANCY'], 'NeonRed', 72, 14, 1.5)
    place(motel, 'Sign MOTEL', 0, 163, 500, solid=False)
    place(script, 'Sign Pinecrest', -8, 164, 612, solid=False)
    place(board, 'Office board', -384, 14, 264, solid=False)
    place(office, 'Neon OFFICE', -384, 17.5, 264, solid=False)
    # Inside one pane (84 cm clear between the frames), left of the newspaper box.
    place(vacancy, 'Neon VACANCY', -189, -5, 166, solid=False)
    star = [[((16 if i % 2 == 0 else 9)*math.cos(i*math.pi/8),
              (16 if i % 2 == 0 else 9)*math.sin(i*math.pi/8)) for i in range(16)]]
    rosette = lettering_mesh('Rosette', star, 'SignRed', 32, 32, 5)
    for x in (-487, 42):
        place(rosette, 'Rosette', x, 18, 214, solid=False)

    vending(32, 56)

    place(asset(NEWS), 'Newspaper box', -42, 40, 0, 90, finishes={0: paint('PaperRed')}, hit='MetalThin')
    for x in (-475, -290):
        pot = asset(POT)
        box = pot.get_bounding_box()
        place(pot, 'Planter', x-1.05*(box.min.x+box.max.x)/2, 58-1.05*(box.min.y+box.max.y)/2, 0,
              scale=(1.05, 1.05, .8), solid=False)
    place(asset('/Game/StaticMeshes/SM_OldConditioner'), 'Window AC', 884, -1, 95, scale=(.7, .45, .55), hit='MetalThin')
    place(asset('/Game/PlasticChair/StaticMesh/SM_PlasticChair'), 'White chair', 1098, 66, 0,
          scale=(.8, .8, .8), finishes={0: paint('White')}, hit='Plastic')
    wicker = asset('/Game/ZD_Patio_Collection01/Mesh/Folding_Chair')
    for x, colour, yaw in [(-1205, 'Yellow', 115), (1450, 'Green', 65)]:
        place(wicker, colour+' chair', x, 90, 0, yaw,
              finishes={i: paint(colour) for i in range(len(wicker.static_materials))}, hit='MetalThin')

    parking_lot()


def build():
    assert not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world(), 'Stop PIE first'
    replacements = runpy.run_path(str(TOOLS/'PinecrestReplacements.py'))
    replacements['restore']()
    if u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world().get_name() != 'PinecrestMotel':
        assert u.get_editor_subsystem(u.LevelEditorSubsystem).load_level(BUILD['LEVEL'])
    wp = u.WorldPartitionBlueprintLibrary
    wp.pin_actors([d.guid for d in wp.get_actor_descs()])
    import_sources()
    make_materials()
    for a in [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]:
        actors.destroy_actor(a)
    retire(actors.get_all_level_actors())
    grounds(actors.get_all_level_actors())
    furnish(actors.get_all_level_actors())
    dress()
    replacements['build'](save_packages=False)
    # Save only what belongs to this pass; other dirty packages are left alone.
    saves = u.EditorLoadingAndSavingUtils
    packages = list(saves.get_dirty_map_packages()) + list(saves.get_dirty_content_packages())
    mine = [p for p in packages if any(k in p.get_path_name() for k in
                                       ('PinecrestMotel', '/Env/Pinecrest/', '/Fab/Megascans/'))]
    assert saves.save_packages(mine, True)
    u.log_warning('PINECREST front dressed: %d packages' % len(mine))


if __name__ == '__main__':
    build()
