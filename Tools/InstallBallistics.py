"""Install only the hitscan hook in a UE Python commandlet."""
import unreal as u


base = u.load_asset('/Game/BodycamFPSKIT/Blueprints/Interactables/BP_Item_Base')
if not u.VictoriaBallistics.install_shot_hooks(base):
    raise RuntimeError('Unexpected Fire_HitScan graph; no changes saved')
if not u.EditorAssetLibrary.save_loaded_asset(base, True):
    raise RuntimeError('Failed to save BP_Item_Base')
u.log('BALLISTICS installed')
