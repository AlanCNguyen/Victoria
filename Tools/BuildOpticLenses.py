"""Keep every optic darkened glass until the player aims. Run in Unreal outside PIE."""
import unreal as u


LENSES = ('ColtACR/M_ACR_Lens', 'AAI/M_AAI_Lens', 'G36/M_G36_3x')
# 0 at the hip, 1 once the kit has narrowed the FOV for aiming.
ADS = 'smoothstep(1.05,1.39,ResolvedView.ViewToClip[0][0])'
EYEBOX = '(1.0-smoothstep(.075,.14,length(Eye.xy)/max(abs(Eye.z),.01)))'


def uv_code(zoom):
    return f'''
float focal = ResolvedView.ViewToClip[0][0];
float fraction = focal * tan(radians(50.0)) / {zoom};
float2 scale = .5 * float2(focal,-ResolvedView.ViewToClip[1][1]);
float2 rearUV = .5 + scale * Eye.xy / max(Eye.z,.01);
float2 boreUV = .5 + scale * Bore.xy / max(Bore.z,.01);
float2 sight = saturate(boreUV + (UV.xy-rearUV)*fraction);
return sight;'''


def glass_code(code):
    # Keeps each optic's reticle. Only the final composite changes.
    start = code.find('float ads =')
    if start < 0:
        start = code.index('float aimed =')
    return code[:start] + f'''float ads = {ADS};
float eyebox = {EYEBOX};
float glint = pow(saturate(.5-.5*q.y+.2*q.x),5.);
float tilt = smoothstep(.05,.6,length(Eye.xy)/max(abs(Eye.z),.01));
float coating = glint*lerp(.25,1.,tilt) + .12*smoothstep(.55,1.,radius);
float3 shadow = float3(.0006,.0012,.0016)+float3(.003,.006,.008)*glint;
// No picture until the player aims: darkened glass with its coating reflection.
// Exposure-independent, so the glass reads the same grey in every map.
float3 clear = (float3(.028,.034,.038) + float3(.055,.068,.078)*coating) * ResolvedView.OneOverPreExposure;
float3 ink = lerp(.0001,float3(.05,.8,.10),tip);
float3 sighted = lerp(shadow,lerp(image,ink,max(marks,post)),eyebox);
return lerp(clear,sighted,ads);'''


def reflex_window(mat):
    """The G36K top dot: dark at the hip, clear when aiming, with its collimated dot."""
    lib = u.MaterialEditingLibrary
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property('two_sided',True)

    def node(kind,**props):
        made = lib.create_material_expression(mat,getattr(u,'MaterialExpression'+kind))
        for key,value in props.items():
            made.set_editor_property(key,value)
        return made

    def custom(code,output,**inputs):
        pins = []
        for key in inputs:
            pin = u.CustomInput()
            pin.import_text(f'(InputName="{key}")')
            pins.append(pin)
        made = node('Custom',code=code,inputs=pins,output_type=output)
        for key,source in inputs.items():
            assert lib.connect_material_expressions(source,'',made,key)
        return made

    ray = node('Transform',transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
               transform_type=u.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
    assert lib.connect_material_expressions(node('CameraVectorWS'),'',ray,'')
    aiming = node('ScalarParameter',parameter_name='ClearSight',use_custom_primitive_data=True,primitive_data_index=1)
    out = custom('''
float dot_ = step(length(Ray.xz), .0048 * max(-Ray.y,0.));
float3 glass = lerp(float3(.032,.039,.044)*ResolvedView.OneOverPreExposure, Image.rgb*float3(.93,.975,.965), Aiming);
return lerp(glass, float3(3.,.002,.001), dot_);''',u.CustomMaterialOutputType.CMOT_FLOAT3,
        Image=node('SceneColor'),Ray=ray,Aiming=aiming)
    assert lib.connect_material_property(out,'',u.MaterialProperty.MP_EMISSIVE_COLOR)
    assert lib.connect_material_property(node('Constant',r=1.),'',u.MaterialProperty.MP_OPACITY)
    lib.set_material_usage(mat,u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    assert not lib.recompile_material(mat)
    assert u.EditorAssetLibrary.save_loaded_asset(mat,False)


def build():
    assert not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world(), 'Stop PIE first'
    lib = u.MaterialEditingLibrary
    for name in LENSES:
        lens = u.load_asset('/Game/Weapons/'+name)
        lens.modify()
        patched = 0
        for node in lib.get_material_expressions(lens):
            if not isinstance(node,u.MaterialExpressionCustom):
                continue
            code = node.get_editor_property('code')
            if 'float fraction =' in code:
                zoom = code.split('tan(radians(50.0)) / ')[1].split(';')[0]
                node.set_editor_property('code',uv_code(zoom))
            elif 'float2 q =' in code:
                pins = list(node.get_editor_property('inputs'))
                if 'Bore' not in [str(p.get_editor_property('input_name')) for p in pins]:
                    pin = u.CustomInput()
                    pin.import_text('(InputName="Bore")')
                    pins.append(pin)
                    node.set_editor_property('inputs',pins)
                    bore = next(n for n in lib.get_material_expressions(lens)
                                if isinstance(n,u.MaterialExpressionTransformPosition)
                                and 'bore' in n.get_editor_property('desc').lower())
                    assert lib.connect_material_expressions(bore,'',node,'Bore')
                node.set_editor_property('code',glass_code(code))
            else:
                continue
            patched += 1
        assert patched == 2, (name,patched)
        assert not lib.recompile_material(lens)
        assert u.EditorAssetLibrary.save_loaded_asset(lens,False)
    reflex_window(u.load_asset('/Game/Weapons/G36/M_G36_Glass'))
    u.log('Dynamic optic lenses installed')


if __name__ == '__main__':
    build()
