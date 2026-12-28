// Reference-pose coordinates in cm: X across, Y forward, Z up.
// The FBX has per-triangle UVs. Blend in object space instead of stretching
// the same square over every triangle or sliding it over the moving controls.
float3 w = pow(abs(RestN), 5.0);
w /= max(dot(w, float3(1,1,1)), .0001);
float3 uv = P / (IsColt ? 24.0 : (IsPolymer ? 19.0 : 26.0));
float4 mask = Texture2DSample(FinishTex,FinishTexSampler,uv.yz)*w.x
            + Texture2DSample(FinishTex,FinishTexSampler,uv.xz)*w.y
            + Texture2DSample(FinishTex,FinishTexSampler,uv.yx)*w.z;
float grain = mask.r-.5;
float rub = mask.g-.5;
float score = mask.b;
float mottle = mask.a-.5;
float3 tint = BaseTint;
float wear = saturate(.14 + rub*.6 + mottle*.26);
float depth = .003;
float roughness = BaseRough;

if (IsColt)
{
    // The Colt has a continuous molded surface, not the AAI forearm insert.
    float stock = 1-smoothstep(-18,-16,P.y);
    float guard = smoothstep(10,11,P.y)*(1-smoothstep(37.8,38.5,P.y))
                * (1-smoothstep(3.55,3.9,P.z));
    float2 cheek = (P.yz-float2(-25.5,2.8))/float2(6.4,1.55);
    float2 palm = (P.yz-float2(20,.5))/float2(6.8,1.85);
    float contact = saturate(stock*exp(-dot(cheek,cheek)) + guard*exp(-dot(palm,palm)));
    float molded = saturate(stock+guard);
    float polish = contact*saturate(.7+rub+mottle*.45);
    depth = molded*(.017-.005*polish);
    tint *= 1 + molded*(.58*grain+.085*mottle+.06*rub+.32*score)-.035*polish;
    roughness = lerp(BaseRough,.56-.13*polish,molded);
    grain *= molded;
    rub *= molded;
    mottle *= .55*molded;
}
else if (IsPolymer)
{
    // Broad satin patches on the cheek rest and grip; a recessed-looking
    // pebbled insert inside the smooth forearm rim in the side photograph.
    float2 cheek = (P.yz-float2(-25,.12))/float2(10,2.15);
    float2 grip = float2(P.y-.47*P.z+6.3,P.z+8.7)/float2(2.2,3.6);
    wear += .53*exp(-dot(cheek,cheek)) + .65*exp(-dot(grip,grip));
    float2 q = abs(float2(P.y-20.1,P.z+.68-.048*(P.y-20.1))) - float2(6.45,.45);
    float d = length(max(q,0)) + min(max(q.x,q.y),0) - .66;
    float side = smoothstep(1.99,2.21,abs(P.x));
    float pad = side*(1-smoothstep(-.05,.05,d));
    float lip = side*(1-smoothstep(.025,.095,abs(d)));
    tint *= 1-.38*pad+.19*lip;
    depth = .008+.007*pad;
    roughness += .10*pad-.11*wear;
    tint *= 1 + .43*grain + .16*mottle + .12*rub + .39*score;
}
else
{
    // Interrupted burnishing along the receiver shoulder and muzzle collar.
    float edge = exp(-18*abs(P.z-1.56)) + exp(-10*abs(P.z-4.51));
    edge += exp(-7*abs(P.y-62.55)) + exp(-7*abs(P.y-48.9));
    float polish = saturate(score*1.4 + edge*saturate(.32+rub+mottle));
    tint *= 1 + .19*grain + .24*mottle + .12*rub;
    tint = lerp(tint,float3(.22,.21,.18),polish*.58);
    roughness -= .12*wear + .12*polish;
    if (IsUpper)
    {
        // The diagonal cut walls face along the rifle, not out to the sides.
        float cut = 1-smoothstep(.08,.35,abs(RestN.x));
        cut *= smoothstep(2.36,2.54,P.z)*(1-smoothstep(4.08,4.23,P.z));
        cut *= smoothstep(14,20,P.y)*(1-smoothstep(46,51,P.y));
        tint = lerp(tint,float3(.39,.111,.033)*(1+.75*mottle),cut);
    }
    if (IsCopper)
    {
        float heat = saturate(.42 + 1.3*mottle + .65*rub + .16*sin(P.y*.49));
        tint = lerp(tint,float3(.14,.055,.025),heat*.73);
        roughness += heat*.12;
    }
}
FinishRough = clamp(roughness + .16*grain + .12*mottle - .09*rub,.24,.85);

// A small surface gradient from the filtered height, independent of UV seams.
float height = depth*(grain-.68*score);
float3 dx = ddx(Parameters.WorldPosition_CamRelative);
float3 dy = ddy(Parameters.WorldPosition_CamRelative);
float3 n = Parameters.TangentToWorld[2];
float3 a = cross(dy,n), b = cross(n,dx);
float det = dot(dx,a);
float3 gradient = (ddx(height)*a + ddy(height)*b)*sign(det)/max(abs(det),.00001);
FinishNormal = normalize(float3(-dot(gradient,Parameters.TangentToWorld[0]),
                                -dot(gradient,Parameters.TangentToWorld[1]),1));
return max(tint,.001);
