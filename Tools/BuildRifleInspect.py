"""Bake the two-handed rifle inspection for the kit's IA_Inspect montage."""
import math

import unreal as u


ROOT = '/Game/Weapons/'
CLIP = ROOT+'Profiles/Anim_Rifle_Inspect'
POSE = '/Game/BodycamFPSKIT/Character/Animations/WeaponAnims/Rifle/Anim_Arms_AmericanRifle_Pose'
WORLD = u.AnimPoseSpaces.WORLD
V = u.Vector
FRAMES = 90


def motion(frame):
    # Move the receiver across the chest, roll it to show the controls, then
    # look over the rail. Keep a few neutral frames for the kit's slot blends.
    def ease(start, end):
        t = min(1.,max(0.,(frame-start)/(end-start)))
        return t*t*(3-2*t)

    lift = ease(3,23)-ease(65,86)
    turn = ease(6,26)-ease(61,82)
    roll = ease(11,30)-ease(39,57)
    tip = ease(39,58)-ease(62,79)
    settle = ease(76,84)-ease(84,90)
    position = V(6*turn,10*lift+2*tip,10*lift-2*tip-.7*settle)
    rotation = u.Rotator(-9*turn+4*tip+1.5*settle,18*roll-25*tip,-62*turn+8*tip)
    return position,rotation.quaternion()


def arm_keys(pose, side, pivot, shift, turn):
    # The visible chain and the procedural hand targets share a rigid grip.
    bones = [name+'_'+side for name in ('upperarm','lowerarm','hand')]
    upper,fore,hand = [pose.get_bone_pose(b,WORLD) for b in bones]
    a,b,c = upper.translation,fore.translation,hand.translation
    target = pivot+shift+turn.rotate_vector(c-pivot)
    axis = (target-a).normal()
    l1,l2 = (b-a).length(),(c-b).length()
    reach = min((target-a).length(),l1+l2-.01)
    along = (l1*l1-l2*l2+reach*reach)/(2*reach)
    pole = (b-a-axis*(b-a).dot(axis)).normal()
    elbow = a+axis*along+pole*math.sqrt(max(0.,l1*l1-along*along))
    shoulder = (b-a).normal().find_quat_between_normals((elbow-a).normal())*upper.rotation
    lower = (c-b).normal().find_quat_between_normals((a+axis*reach-elbow).normal())*fore.rotation
    local = [pose.get_bone_pose(bone) for bone in bones]
    parent = upper.rotation*local[0].rotation.inversed()
    local[0].rotation = (parent.inversed()*shoulder).normalized()
    local[1].rotation = (shoulder.inversed()*lower).normalized()
    local[2].rotation = (lower.inversed()*turn*hand.rotation).normalized()
    return dict(zip(bones,local))


def bake():
    assets = u.EditorAssetLibrary
    source = u.load_asset(POSE)
    clip = u.load_asset(CLIP) if assets.does_asset_exist(CLIP) else assets.duplicate_asset(POSE,CLIP)
    pose = source.get_anim_pose_at_frame(0,u.AnimPoseEvaluationOptions(should_retarget=False))
    pivot = pose.get_bone_pose('ik_hand_gun',WORLD).translation
    tracks = {}
    for frame in range(FRAMES+1):
        shift,turn = motion(frame)
        gun = pose.get_bone_pose('ik_hand_gun')
        gun.translation = pivot+shift
        gun.rotation = (turn*gun.rotation).normalized()
        keys = {'ik_hand_gun':gun}
        for side in ('l','r'):
            keys.update(arm_keys(pose,side,pivot,shift,turn))
        for bone,key in keys.items():
            tracks.setdefault(bone,[]).append(key)

    # Start with the clean rifle pose, never a reload with magazine notifies.
    clip.set_editor_property('additive_anim_type',u.AdditiveAnimationType.AAT_LOCAL_SPACE_BASE)
    clip.set_editor_property('ref_pose_type',u.AdditiveBasePoseType.ABPT_LOCAL_ANIM_FRAME)
    clip.set_editor_property('ref_frame_index',0)
    ctrl = clip.controller
    ctrl.open_bracket('Rifle inspection',False)
    try:
        ctrl.set_number_of_frames(u.FrameNumber(value=FRAMES),False)
        for bone,keys in tracks.items():
            assert ctrl.set_bone_track_keys(bone,[k.translation for k in keys],
                [k.rotation for k in keys],[k.scale3d for k in keys],False), bone
    finally:
        ctrl.close_bracket(False)
    assert abs(clip.get_play_length()-3.) < .01
    assert not u.AnimationLibrary.get_animation_notify_events(clip)
    assert assets.save_loaded_asset(clip,False)
    return clip


def install(clip):
    # AAI is a standalone profile; Colt and LR-300 inherit from AR15.
    for path in ['Profiles/DA_AR15','AAI/DA_AAI']:
        profile = u.load_asset(ROOT+path)
        layer = profile.defaults
        if layer.inspect != clip:
            layer.set_editor_property('inspect',clip)
            profile.set_editor_property('defaults',layer)
            assert u.EditorAssetLibrary.save_loaded_asset(profile,False)
    for name in ('ColtACR','AAI','LR300'):
        assert u.load_asset(ROOT+name+'/DA_'+name).resolve([]).inspect == clip
    u.log('Rifle inspection installed')


if __name__ == '__main__':
    assert not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world(), 'Stop PIE first'
    install(bake())
