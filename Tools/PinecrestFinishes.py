"""Apply the 2K Fab scans to the saved motel after PinecrestRooms.py."""
import sys
from collections import Counter
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
from AuditSurfaces import audit
from PinecrestHub import LEVEL, PM, actors, asset, lib, me, mp, save, tools
from PinecrestRooms import verify


ROOT = '/Game/Env/Pinecrest/Finishes'
FAB = '/Game/Fab/Megascans/Surfaces/'
# Vendor folder, physical repeat in centimetres.
SCANS = {
    'Floral': ('Old_Decorative_Wallpaper_uf2vbflaw', 100, 100),
    'Forest': ('Old_Decorative_Wallpaper_ufsnfccfw', 200, 100),
    'Stucco': ('Stucco_Wall_thqifbfg', 200, 200),
    'Paint': ('Worn_Painted_Plaster_Wall_tlomdhrqx', 100, 100),
    'Walnut': ('Walnut_Veneer_tfdoebqc', 100, 200),
    'Carpet': ('Patterned_Carpet_Tiles_tespdll', 200, 200),
    'Quarry': ('Dirty_Ceramic_Tiles_tlzkfewew', 100, 100),
    'Glaze': ('Ceramic_Tiles_ui5ibbxg', 200, 200),
    'Trim': ('Painted_Wooden_Planks_veviddydy', 200, 200),
}
# Scan, finish PM, linear color multiplier, retained chroma, normal strength, roughness floor.
LOOKS = {
    'Marigold': ('Floral','Plaster',(1.09,1,.86),.65,.43,.69),
    'Sage': ('Floral','Plaster',(.83,1.02,.94),.28,.43,.69),
    'Pines': ('Forest','Plaster',(2.5,2.48,2.12),.81,.4,.68),
    'Sand': ('Stucco','Plaster',(.73,.61,.47),.6,.8,.76),
    'Cream': ('Paint','Plaster',(1.13,1,.79),.09,.28,.75),
    'Walnut': ('Walnut','WoodHard',(.83,.71,.61),.92,.45,.51),
    'Honey': ('Walnut','WoodHard',(1.45,1.36,1.17),.85,.4,.48),
    'Claret': ('Carpet','Fabric',(.072,.033,.023),.04,.74,.86),
    'Spruce': ('Carpet','Fabric',(.027,.054,.044),.1,.74,.86),
    'Terracotta': ('Quarry','Ceramic',(1,.88,.76),.57,.56,.56),
    'Ivory': ('Glaze','Ceramic',(.77,.79,.72),.38,.56,.39),
    'Evergreen': ('Trim','WoodHard',(.125,.26,.21),.18,.64,.56),
    'Linen': ('Trim','WoodHard',(1.05,.94,.79),.54,.57,.61),
    'Clay': ('Trim','WoodHard',(.72,.32,.2),.52,.58,.65),
}


def texture(scan, channel):
    folder = SCANS[scan][0]
    code = folder.rsplit('_',1)[1]
    return asset(f'{FAB}{folder}/Medium/{code}_tier_2/Textures/T_{code}_2K_{channel}')


def master():
    name = 'M_Pinecrest_Scan'
    if lib.does_asset_exist(ROOT+'/'+name):
        mat = asset(ROOT+'/'+name)
        me.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name,ROOT,u.Material,u.MaterialFactoryNew())
    mat.set_editor_property('used_with_nanite',True)
    mat.set_editor_property('tangent_space_normal',False)
    mat.set_editor_property('phys_material',asset(PM+'Plaster'))

    def node(cls,x,y,**params):
        obj = me.create_material_expression(mat,cls,x,y)
        for k,v in params.items():
            obj.set_editor_property(k,v)
        return obj

    def custom(x,y,code,**sources):
        pins = []
        for key in sources:
            pin = u.CustomInput()
            pin.set_editor_property('input_name',key)
            pins.append(pin)
        obj = node(u.MaterialExpressionCustom,x,y,code=code,inputs=pins)
        for key,source in sources.items():
            assert me.connect_material_expressions(source,'',obj,key)
        return obj

    def vector(key,x,y,values):
        return node(u.MaterialExpressionVectorParameter,x,y,parameter_name=key,
                    default_value=u.LinearColor(*values,1))

    pos = node(u.MaterialExpressionWorldPosition,-1870,-120)
    face = node(u.MaterialExpressionVertexNormalWS,-1870,120)
    size = vector('Repeat',-1870,330,(100,100,0))
    # These modules are axis-aligned. Project the broad face, including panels
    # rotated through 90 degrees, with one shared origin across adjacent pieces.
    uv = custom(-1490,0,"""
        float2 q = abs(F.z) > .7 ? P.xy :
                   float2(abs(F.x) > .7 ? P.y : P.x, -P.z);
        // Use the interior of one painted board for milled trim. The scan
        // has a joint every 20 cm; the casing already models its own edges.
        if (Scale.z == 2.) {
            bool upright = abs(F.z)<.7 && P.z<223.5;
            float2 grain = upright ? q.yx : q;
            return float2(grain.x/200.,.06+.037*sin(grain.y/10.));
        }
        return q / Scale.xy;
    """,P=pos,F=face,Scale=size)
    uv.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT2)
    samples = []
    for i,(channel,sampler) in enumerate([('B','COLOR'),('N','NORMAL'),('ORM','MASKS')]):
        sample = node(u.MaterialExpressionTextureSampleParameter2D,-1100,i*410,
                      parameter_name=channel,texture=texture('Floral',channel),
                      sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+sampler))
        assert me.connect_material_expressions(uv,'',sample,'UVs')
        samples.append(sample)
    diff,nor,orm = samples
    tint = vector('Tint',-1060,-290,(1,1,1))
    response = vector('Response',-680,970,(1,.55,.5))
    color = custom(-480,-120,"""
        float luma = dot(D.rgb,float3(.3,.59,.11));
        float3 base = lerp(luma.xxx,D.rgb,R.x)*Tint.rgb;
        // Retain the weave without amplifying the near-black directional bands.
        if (Scale.z == 1.) base = Tint.rgb*(.72+.45*luma/(luma+.006));
        float bay = frac(P.x/540.)*540.;
        float edge = min(min(bay,540.-bay),min(abs(P.y+9.),abs(P.y+634.)));
        float noise = .5+.25*sin(.039*P.x+.011*P.z+sin(.04*P.y))+.25*cos(.065*P.y+.03*P.z);
        float grime = (1.-smoothstep(0.,37.,abs(P.z)))*(.08+.16*noise);
        grime += (1.-smoothstep(0.,32.,edge))*(.05+.11*noise);
        float traffic = (1.-smoothstep(24.,86.,abs(bay-156.)))*step(-630.,P.y)*step(P.y,0.);
        float worn = traffic*(1.-smoothstep(1.,4.,abs(P.z)))*(.06+.12*noise);
        return saturate(base*(1.-grime+worn)+float3(.013,.008,.004)*worn);
    """,P=pos,D=diff,R=response,Tint=tint,Scale=size)
    bump = custom(-480,340,"""
        float3 U = abs(F.x)>.7 ? float3(0,1,0) : float3(1,0,0);
        float3 V = abs(F.z)>.7 ? float3(0,-1,0) : float3(0,0,1);
        float2 slope = N.xy;
        if (Scale.z == 2.) {
            bool upright = abs(F.z)<.7 && P.z<223.5;
            float across = upright ? (abs(F.x)>.7 ? P.y : P.x) : (abs(F.z)>.7 ? P.y : -P.z);
            slope.y *= .74*cos(across/10.);
            if (upright) slope = -slope.yx;
        }
        return normalize(F + R.y*(U*slope.x+V*slope.y));
    """,F=face,N=nor,R=response,Scale=size,P=pos)
    rough = custom(-480,710,'return clamp(M.g,R.z,.96);',M=orm,R=response)
    rough.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT1)
    for source,pin,prop in [(color,'',mp.MP_BASE_COLOR),(bump,'',mp.MP_NORMAL),
                            (rough,'',mp.MP_ROUGHNESS),(orm,'R',mp.MP_AMBIENT_OCCLUSION),
                            (orm,'B',mp.MP_METALLIC)]:
        assert me.connect_material_property(source,pin,prop)
    return save(mat)


def finishes():
    parent = master()
    result = {}
    for key,(scan,core,tint,chroma,bump,rough) in LOOKS.items():
        name = 'MI_Pinecrest_'+key
        path = ROOT+'/'+name
        mat = asset(path) if lib.does_asset_exist(path) else tools.create_asset(
            name,ROOT,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
        me.set_material_instance_parent(mat,parent)
        for channel in ('B','N','ORM'):
            assert me.set_material_instance_texture_parameter_value(mat,channel,texture(scan,channel))
        _,w,h = SCANS[scan]
        mode = 1 if scan=='Carpet' else 2 if key in ('Evergreen','Linen') else 0
        for param,values in [('Repeat',(w,h,mode)),('Tint',tint),('Response',(chroma,bump,rough))]:
            assert me.set_material_instance_vector_parameter_value(mat,param,u.LinearColor(*values,1))
        mat.set_editor_property('phys_material',asset(PM+core))
        mat.set_editor_property('override_phys_material',True)
        me.set_material_usage_override(mat,u.MaterialUsage.MATUSAGE_NANITE)
        me.update_material_instance(mat)
        result[key] = save(mat)
    return result


def treatments(a, kind):
    x = a.get_actor_location().x
    if kind in ('Panel','DeskPanel','Carpet'):
        number = a.get_actor_label().split()[1]
        sage = int(number) in (102,104,107,109)
        if kind == 'Carpet':
            return {'Tread':'Spruce' if sage else 'Claret'}
        paper = 'Sage' if sage else 'Marigold'
        if int(number) in (103,106,108):
            paper = 'Pines'
        return {'Papering':paper,'Millwork':'Honey','Walnut':'Walnut'}
    if kind == 'Floor':
        return {'Oak':'Spruce' if abs(x)<540 else 'Walnut','Glaze':'Terracotta'}
    return {
        'Facade': {'Chalk':'Sand','Rust':'Clay','Linen':'Linen'},
        'Casings': {'Wainscot':'Evergreen','SoftWhite':'Linen','Walnut':'Honey'},
        'Column': {'Wainscot':'Evergreen','Chalk':'Sand'},
        'Nightstand': {'Millwork':'Honey','Walnut':'Walnut'},
        'Bath': {'Glaze':'Ivory'},
        'LobbyBack': {'Bone':'Cream'},
        'Reception': {'Walnut':'Walnut','Wainscot':'Honey','Ash':'Walnut'},
        'Divider': {'Bone':'Cream','Walnut':'Walnut'},
    }.get(kind,{})


def apply(mats, check):
    counts = Counter()
    for a in actors.get_all_level_actors():
        if not isinstance(a,u.StaticMeshActor):
            continue
        c = a.static_mesh_component
        mesh = c.static_mesh
        if not mesh or not mesh.get_path_name().startswith('/Game/Env/Pinecrest/'):
            continue
        kind = mesh.get_name().removeprefix('SM_Pinecrest_').removeprefix('SM_Hub_')
        wanted = treatments(a,kind)
        if not wanted:
            continue
        slots = {str(s.get_editor_property('material_slot_name')):i
                 for i,s in enumerate(mesh.get_editor_property('static_materials'))}
        for slot,key in wanted.items():
            idx = slots[slot]
            if c.get_material(idx) != mats[key]:
                assert not check, (a.get_actor_label(),slot,key)
                a.modify()
                c.modify()
                c.set_material(idx,mats[key])
            counts[key] += 1
    assert counts['Pines']==9 and counts['Ivory']==9 and counts['Sand']>=11, counts
    u.log_warning('FINISHES '+str(counts))


if __name__ == '__main__':
    cmd = u.SystemLibrary.get_command_line()
    assert '-run=pythonscript' in cmd.lower()
    check = '-CheckFinishes' in cmd
    reuse = check or '-ApplyExistingFinishes' in cmd
    mats = {k:asset(ROOT+'/MI_Pinecrest_'+k) for k in LOOKS} if reuse else finishes()
    saves = u.EditorLoadingAndSavingUtils
    assert saves.load_map(LEVEL)
    wp = u.WorldPartitionBlueprintLibrary
    wp.pin_actors([d.guid for d in wp.get_actor_descs()])
    apply(mats,check)
    verify()
    report = audit(ROOT)
    assert not report['review'], report
    if not check:
        packages = list(saves.get_dirty_map_packages())+list(saves.get_dirty_content_packages())
        changed = [p for p in packages if 'PinecrestMotel' in p.get_path_name()]
        if changed:
            assert saves.save_packages(changed,True)
        u.log_warning('FINISHES saved '+str(len(changed)))
