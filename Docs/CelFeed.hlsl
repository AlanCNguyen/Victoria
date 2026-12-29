// M_CameraFeed_Cel Custom node, Scene Color Before DOF. Work in exposed
// HDR like raw PP0 fetches, then return to the material's scene-linear units.
float3 rgb = max(Scene.rgb * View.PreExposure, 0.0);
float z = max(Depth.r, 1.0);
float3 sum = rgb * 2.0;
float weights = 2.0;
float silhouette = 0.0;
float crease = 0.0;
// Stencil 6 marks damaged walls: no ink on them, no crease beside their cuts.
float damagedCenter = step(abs(Stencil.r - 6.0), 0.5);
float damagedNear = damagedCenter;
const float2 offsets[4] = {float2(1,0), float2(-1,0), float2(0,1), float2(0,-1)};
[unroll]
for (int i = 0; i < 4; ++i)
{
    float2 p = offsets[i];
    float dz = (SceneTextureFetchFunc(Parameters, PPI_SceneDepth, p).r - z) / z;
    float3 n = SceneTextureFetchFunc(Parameters, PPI_WorldNormal, p).xyz;
    float3 dn = NormalWS.xyz - n;
    // Ink the foreground side only. Downweight fine normal-map detail.
    silhouette = max(silhouette, smoothstep(0.035, 0.14, dz));
    damagedNear = max(damagedNear, step(abs(SceneTextureFetchFunc(Parameters, PPI_CustomStencil, p).r - 6.0), 0.5));
    crease = max(crease, smoothstep(0.65, 1.65, dot(dn,dn)));
    float w = (1.0 - smoothstep(0.015, 0.06, abs(dz))) * saturate(1.0 - dot(dn,dn));
    sum += SceneTextureFetchFunc(Parameters, PPI_PostProcessInput0, p).rgb * w;
    weights += w;
}
rgb = lerp(rgb, sum / weights, saturate(Smoothing));
float3 skyColor = rgb;

// Step perceptual brightness, retaining hue and the HDR highlight tail.
float y = max(dot(rgb, float3(0.2126, 0.7152, 0.0722)), 0.00001);
float count = clamp(round(Bands), 2.0, 12.0);
float x = sqrt(y / (y + 0.65)) * count + 0.5;
float q = clamp(floor(x) - 0.5 + smoothstep(0.34, 0.66, frac(x)), 0.5, count - 0.5) / count;
float target = 0.65 * q*q / (1.0 - q*q);
float gain = clamp(target / y, 0.42, 1.85);
rgb *= lerp(1.0, gain, saturate(BandStrength) * (1.0 - smoothstep(1.4, 5.0, y)));

// Roll bright surfaces into the film curve without clipping individual channels.
float peak = max(rgb.r, max(rgb.g, rgb.b));
float excess = max(peak - 0.85, 0.0);
rgb *= (0.85 + excess / (1.0 + 0.42 * excess)) / max(peak, 0.85);

// Keep the sky gradient continuous. Compress only distant HDR highlights
// beyond the playable streets (depth in cm), preserving their color ratios.
float skyMask = smoothstep(100000.0, 200000.0, z);
float skyPeak = max(skyColor.r, max(skyColor.g, skyColor.b));
float skyExcess = max(skyPeak - 0.32, 0.0);
skyColor *= (0.32 + skyExcess / (1.0 + 1.25 * skyExcess)) / max(skyPeak, 0.32);
rgb = lerp(rgb, skyColor, skyMask);

float detail = crease * saturate(CreaseStrength) * (1.0 - smoothstep(500, 2800, z));
detail *= 1.0 - damagedNear;
float contour = (1.0 - damagedCenter) * max(silhouette, detail) * (1.0 - smoothstep(2200, 7500, z));
float3 ink = float3(0.006, 0.009, 0.011);
return lerp(rgb, min(rgb, ink), saturate(contour * InkStrength)) * View.OneOverPreExposure;
