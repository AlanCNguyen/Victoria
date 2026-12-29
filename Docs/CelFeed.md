# Cel camera feed

Cel is the default in `Config/DefaultEngine.ini`. To restore it after a
comparison, run this in the Unreal Output Log before starting Play:

```text
victoria.CameraFeedPreset /Game/CameraFeed/DA_CameraFeed_Cel.DA_CameraFeed_Cel
```

To compare with KL2, stop Play, run the following and start Play again:

```text
victoria.CameraFeedPreset /Game/CameraFeed/DA_CameraFeed_KL2.DA_CameraFeed_KL2
```

The camera reads the preset at spawn. Restarting the editor also restores
Cel. Neither preset changes the global 75% render scale. For a native-resolution
comparison try `r.ScreenPercentage 100` and restore it to `r.ScreenPercentage 75`
afterward. Leave `r.ScreenPercentage.MaxResolution` at `0` (uncapped).

Tune `/Game/CameraFeed/MI_CameraFeed_Cel` while playing. `Bands` is an
integer count (2-12). Lower it for larger tonal steps. `BandStrength`,
`InkStrength`, `CreaseStrength` (internal edges) and `Smoothing` range
from 0 to 1. The effect steps image luminance, not lighting alone, so it
also affects painted surfaces and textures. Beyond 1-2 km, the shader
fades to a continuous sky gradient with stronger highlight compression.
This depth mask also affects geometry that far away.

Damaged walls (custom stencil 6) are excluded from ink. Apply that shader input
and the matching kit outline mask with `Tools/MaskDamageOutlines.py`.

`CelFeed.hlsl` is a readable copy of the Custom node in `M_CameraFeed_Cel`,
not a runtime include. When editing it, update the node's Code and apply
and save the material. Keep the Scene Color Before DOF location, default
pre-exposure scaling, and SceneTexture inputs for PP0, depth and world normal.
