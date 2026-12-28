"""Bake AAI-specific reload pairs from the kit's original rifle clips in UE 5.9."""
import math

import unreal as u


ROOT = '/Game/Weapons/AAI/'
RIFLE = '/Game/BodycamFPSKIT/Character/Animations/WeaponAnims/Rifle/'
RAW = u.AnimPoseEvaluationOptions(should_retarget=False, retrieve_additive_as_full_pose=True)
WORLD = u.AnimPoseSpaces.WORLD
V = u.Vector
THUMB_PAD = V(1.95, 0, 0)
FINGERS = ('index','middle','ring','pinky')
PAD_LENGTHS = (1.78,1.86,1.73,1.48)


def ramp(t, start, end):
    x = min(1., max(0., (t-start)/(end-start)))
    return x*x*(3-2*x)


def pulse(t, start, peak, hold, end):
    return ramp(t, start, peak) * (1-ramp(t, hold, end))


def mix(a, b, alpha):
    return a + (b-a)*alpha


def paddle(t, empty):
    # Magazine departure is at .25 s empty and .62 s tactical.
    if empty:
        return pulse(t, .169, .222, .258, .348)
    return pulse(t, .502, .564, .622, .708)


def catch(t):
    return pulse(t, 1.66, 1.747, 1.795, 1.862)


def in_gun(pose, bone):
    return pose.get_bone_pose(bone, WORLD).make_relative(pose.get_bone_pose('ik_hand_gun', WORLD))


def swing(rotation, old, new):
    return (old.normal().find_quat_between_normals(new.normal()) * rotation).normalized()


def hinge(degrees):
    half = math.radians(degrees)*.5
    return u.Quat(0,0,math.sin(half),math.cos(half))


def wrap_fingers(pose, keys, wrist, rotation, t, empty, fit=None):
    """Fit glove pads to the magazine corners without stretching the phalanges."""
    for i, finger in enumerate(FINGERS):
        lag = i*.014
        reach = .18 if empty else .53
        grip = pulse(t,.055 if empty else .409,reach+lag,.254 if empty else .628,
                     (.346 if empty else .743)+lag)
        seat = pulse(t,1.105+lag,1.193+lag*.45,1.268+lag,1.369+lag)
        # Let the outside fingers peel away last, then curl loosely on the return.
        open_hand = pulse(t,reach-.138,reach-.08,reach-.067,reach+lag)
        open_hand += pulse(t,1.266+lag,1.36+lag,1.394+lag,1.52+lag)
        if empty:
            open_hand += pulse(t,.253+lag,.335+lag,.38+lag,.508+lag)
        else:
            open_hand += pulse(t,1.541+lag,1.623+lag,1.645+lag,1.79+lag)
        if not (grip or seat or open_hand):
            continue
        joints = [keys[f'{finger}_0{j}_l'] for j in (1,2,3)]
        for joint, degrees in zip(joints,(3,10,13)):
            joint.rotation = (joint.rotation*hinge(degrees*open_hand)).normalized()
        if not (grip or seat):
            continue
        meta = finger+'_metacarpal_l'
        base = keys[meta] if meta in keys else pose.get_bone_pose(meta)
        palm = rotation*base.rotation
        pivot = wrist+rotation.rotate_vector(base.translation)
        points, axes = [], []
        for joint in joints:
            # UE Vector += mutates all previously stored pivots in place.
            pivot = pivot + palm.rotate_vector(joint.translation)
            palm = palm*joint.rotation
            points.append(pivot)
            axes.append(palm.get_axis_z())
        tip = pivot+palm.get_axis_x()*PAD_LENGTHS[i]
        # The tactical hand holds the spare beside the old magazine. Leave the
        # outside two fingers on that side until the fresh magazine is seated.
        if grip and i>=2 and not empty:
            x,y = 2.14, 7.94+.29*(i-2)
        elif empty and i>=2:
            x,y = (-.38 if seat else .85), (10.04 if i==2 else 10.41)
        elif grip:
            x,y = -.48, 9.65
        else:
            x,y = -1.96, (9.07,8.61,8.86,9.25)[i]
        target = V(x,y,tip.z)
        # A bounded distal-to-proximal pass keeps the original grip silhouette.
        for j,limit in ((2,17),(1,14),(0,8)):
            arm, goal = tip-points[j],target-points[j]
            axis = axes[j]
            tangent = axis.cross(arm)
            # At the front lip, prioritize clearing the box over preserving
            # fingertip height. Do not force the entire finger into the corner.
            front = fit.front(tip.z) if fit else 9.56 + max(0.,-tip.z-8)*.135
            push = max(0.,front-tip.y) * ramp(2.05-abs(tip.x),0.,.75)
            error = goal-arm
            error.y += 3*push
            angle = math.degrees(tangent.dot(error)/(tangent.dot(tangent)+.4+3*tangent.y**2))
            delta = hinge(max(-limit,min(limit,angle))*(grip+seat)*.88)
            joints[j].rotation = (joints[j].rotation*delta).normalized()
            turn = u.Quat(axis.x*delta.z,axis.y*delta.z,axis.z*delta.z,delta.w)
            tip = points[j]+turn.rotate_vector(arm)
        # Spread at the knuckle to clear the rounded corner when hinge curl
        # alone cannot reach it. The falloff also avoids a snap across sides.
        lip = fit.front(tip.z)+.08 if fit else 9.64+max(0.,-tip.z-8)*.135
        clearance = max(0.,lip-tip.y)
        shift = min(1.65,clearance)*ramp(2.2-abs(tip.x),0.,.85)*(grip+seat)
        if shift:
            parent = rotation*base.rotation
            ray = tip-points[0]
            aligned = swing(parent*joints[0].rotation,ray,ray+V(0,shift,0))
            joints[0].rotation = (parent.inversed()*aligned).normalized()


def follow_through(t, empty):
    # Damped wrist response in gun space. Keep both thumb-contact windows still.
    release = .285 if empty else .657
    lag = pulse(t,release,release+.069,release+.078,release+.154)
    rebound = pulse(t,1.226,1.288,1.302,1.391)
    settle = pulse(t,1.303,1.382,1.401,1.49)
    if empty:
        settle += pulse(t,1.825,1.911,1.928,2.085)
    return (V(.33*lag+.16*settle,-.17*lag,-.34*rebound+.135*settle),
            u.Rotator(1.9*lag-1.45*rebound+.68*settle,
                      -1.05*lag+1.2*rebound-.54*settle,.84*lag-.64*rebound).quaternion())


def solve_arm(pose, wrist, orientation, pole, keys, gun=None):
    # Solve in ik_hand_gun space, preserving bone lengths and wrist orientation.
    shoulder, elbow, hand = [in_gun(pose, n) for n in ('upperarm_l','lowerarm_l','hand_l')]
    if gun:
        shoulder, elbow, hand = [pose.get_bone_pose(n,WORLD).make_relative(gun)
                                 for n in ('upperarm_l','lowerarm_l','hand_l')]
    a, b, c = shoulder.translation, elbow.translation, hand.translation
    upper, lower = (b-a).length(), (c-b).length()
    axis = (wrist-a).normal()
    reach = min((wrist-a).length(), upper+lower-.01)
    along = (upper**2-lower**2+reach**2)/(2*reach)
    bend = ((pole-a)-axis*(pole-a).dot(axis)).normal()
    joint = a + axis*along + bend*math.sqrt(max(0., upper**2-along**2))
    arm_rot = swing(shoulder.rotation, b-a, joint-a)
    fore_rot = swing(elbow.rotation, c-b, a+axis*reach-joint)
    parent = shoulder.rotation * keys['upperarm_l'].rotation.inversed()
    keys['upperarm_l'].rotation = (parent.inversed()*arm_rot).normalized()
    keys['lowerarm_l'].rotation = (arm_rot.inversed()*fore_rot).normalized()
    keys['hand_l'].rotation = (fore_rot.inversed()*orientation).normalized()
    # The kit re-solves the visible arm against this child of ik_hand_gun.
    keys['ik_hand_l'].translation = a+axis*reach
    keys['ik_hand_l'].rotation = orientation


def animate_arm(pose, grip, start, keys, t, empty, fit=None):
    press = paddle(t, empty)
    if empty:
        grasp = pulse(t, .01, .181, .26, .491)
        touch = pulse(t, .09, .175, .263, .386)
    else:
        grasp = pulse(t, .405, .526, .621, .765)
        touch = pulse(t, .416, .493, .621, .73)
    tap = pulse(t, 1.46, 1.665, 1.798, 1.943) if empty and not fit else 0.
    # Follow the magazine through its last few millimetres of seating.
    seat = pulse(t, 1.15, 1.218, 1.233, 1.31)
    hand = in_gun(pose, 'hand_l')
    elbow = in_gun(pose, 'lowerarm_l')
    wrist = hand.translation
    rot = hand.rotation
    pole = elbow.translation
    reference = pose
    if empty and grasp:
        # The empty AR clip goes straight to the belt. Borrow the two-magazine
        # grip shape, not the AR button press, before blending back to the belt.
        reference = grip
        # On approach interpolate from the ready pose, not from the original
        # belt reach: otherwise the wrist dips below the magazine and rebounds.
        entry = t < .181
        if entry:
            ready = in_gun(start, 'hand_l')
            wrist, rot = ready.translation, ready.rotation
            pole = in_gun(start, 'lowerarm_l').translation
        other = in_gun(grip, 'hand_l')
        wrist = mix(wrist, other.translation, grasp)
        if entry:
            wrist += V(3.8, 0, 0)*math.sin(math.pi*grasp)
        pole = mix(pole, in_gun(grip, 'lowerarm_l').translation, grasp)
        rot = rot.slerp_quat(other.rotation, grasp)
        for name, local in keys.items():
            if name.endswith('_l') and name.startswith(('thumb_','index_','middle_','ring_','pinky_')):
                initial = start.get_bone_pose(name).rotation if entry else local.rotation
                local.rotation = initial.slerp_quat(grip.get_bone_pose(name).rotation, grasp)
    if touch or tap:
        thumb = in_gun(reference, 'thumb_03_l')
        amount = touch or tap
        # Thumb pad meets the rear face of the paddle or the left catch plate.
        if fit:
            target, direction = fit.thumb(t,empty)
        elif tap:
            target = V(2.57-.26*catch(t),1.83,.44)
            direction = V(-.46,-.14,.87)
        else:
            target = V(.52,1.07+.37*press,-6.27)
            direction = V(-.26,.68,.69)
        distal = swing(thumb.rotation,thumb.rotation.get_axis_x(),direction)
        base = reference.get_bone_pose('thumb_03_l')
        parent = thumb.rotation * base.rotation.inversed()
        key = keys['thumb_03_l']
        key.rotation = key.rotation.slerp_quat(parent.inversed()*distal, amount)
        wrist += (target-thumb.translation-distal.rotate_vector(THUMB_PAD))*amount
    if empty:
        wrist += V(6,0,1)*pulse(t,.263,.325,.342,.49)
    wrist += V(0,0,.24*seat)
    offset, tilt = follow_through(t,empty)
    wrist += offset
    rot = (tilt*rot).normalized()
    if fit and empty:
        wrist,rot,pole = fit.return_hand(pose,start,keys,t,wrist,rot,pole)
    gun = fit.present(pose,keys,t,empty) if fit else None
    if gun or grasp or tap or touch or seat or offset.length() > 1.e-6:
        solve_arm(pose, wrist, rot, pole, keys,gun)
    wrap_fingers(pose,keys,wrist,rot,t,empty,fit)
    if fit and empty:
        fit.finish_hand(pose,keys,t)


def animate_gun(pose, keys, t, empty):
    # Pivot the visible paddle at its own hinge instead of sliding the M4 button.
    frame = pose.get_bone_pose('w_frame', WORLD)
    pivot = V(0,1.98,-4.65)
    angle = math.radians(13*paddle(t,empty))
    turn = u.Quat(math.sin(angle/2),0,0,math.cos(angle/2))
    release = pose.get_ref_bone_pose('w_magrelease', WORLD)
    release.translation = pivot + turn.rotate_vector(release.translation-pivot)
    release.rotation = turn*release.rotation
    keys['w_magrelease'] = release.make_relative(frame)
    mag = pose.get_bone_pose('w_magazine', WORLD)
    mag.translation += V(0,0,.24*pulse(t,1.15,1.218,1.233,1.31))
    keys['w_magazine'] = mag.make_relative(frame)
    if empty:
        lever = pose.get_ref_bone_pose('w_boltrelease', WORLD)
        angle = math.radians(-10*catch(t))
        lever.rotation = u.Quat(0,math.sin(angle/2),0,math.cos(angle/2))*lever.rotation
        keys['w_boltrelease'] = lever.make_relative(frame)


def bake(source, name, empty, grip=None, fit=None, save=True):
    path = (fit.root if fit else ROOT)+name
    if u.EditorAssetLibrary.does_asset_exist(path):
        clip = u.load_asset(path)
    else:
        clip = u.EditorAssetLibrary.duplicate_asset(source.get_path_name(),path)
    model = source.data_model_interface
    assert model.get_number_of_keys() == clip.data_model_interface.get_number_of_keys()
    if grip:
        bones = ['upperarm_l','lowerarm_l','hand_l','ik_hand_l','thumb_03_l']
        bones += [f'{finger}_0{i}_l' for finger in FINGERS for i in (1,2,3)]
        if empty:
            bones += ['thumb_01_l','thumb_02_l']+[f'{finger}_metacarpal_l' for finger in FINGERS]
        if fit:
            bones += ['ik_hand_gun','upperarm_r','lowerarm_r','hand_r']
            if empty:
                bones += list(fit.press_tracks)
    else:
        bones = ['w_magrelease','w_magazine'] + (['w_boltrelease'] if empty else [])
        if fit:
            bones += fit.extra_tracks(empty)
    start = source.get_anim_pose_at_frame(0,RAW)
    tracks = {bone:[] for bone in bones}
    for i in range(model.get_number_of_keys()):
        t = u.AnimationLibrary.get_time_at_frame(source,i)
        pose = source.get_anim_pose_at_frame(i,RAW)
        keys = {bone:pose.get_bone_pose(bone) for bone in bones}
        if grip:
            animate_arm(pose,grip,start,keys,t,empty,fit)
        elif fit:
            fit.animate_gun(pose,keys,t,empty)
        else:
            animate_gun(pose,keys,t,empty)
        for bone, transform in keys.items():
            assert transform.rotation.is_normalized() and math.isfinite(transform.translation.length()), (i,bone)
            tracks[bone].append(transform)
    controller = clip.controller
    controller.open_bracket('Rifle reload: '+name,False)
    try:
        for bone, track in tracks.items():
            assert controller.set_bone_track_keys(bone,[k.translation for k in track],
                [k.rotation for k in track],[k.scale3d for k in track],False), bone
    finally:
        controller.close_bracket(False)
    assert len(u.AnimationLibrary.get_animation_notify_events(clip)) == len(
        u.AnimationLibrary.get_animation_notify_events(source))
    if save:
        assert u.EditorAssetLibrary.save_loaded_asset(clip,False)
    return clip


def verify(arms, weapon, empty):
    # Compare the animated pad with a point on each moving control, in cm.
    contacts = [(.23 if empty else .58, 'w_magrelease', V(.52,1.51,-6.27))]
    if empty:
        contacts.append((1.76, 'w_boltrelease', V(2.21,1.83,.44)))
    for t, bone, point in contacts:
        pose = arms.get_anim_pose_at_time(t,RAW)
        pad = in_gun(pose,'thumb_03_l').transform_location(THUMB_PAD)
        item = weapon.get_anim_pose_at_time(t,RAW)
        local = item.get_ref_bone_pose(bone,WORLD).inverse_transform_location(point)
        control = item.get_bone_pose(bone,WORLD).transform_location(local)
        assert (pad-control).length() < .65, (t,bone,pad,control)
        assert (in_gun(pose,'hand_l').translation-pose.get_bone_pose('ik_hand_l').translation).length() < .1


def build():
    assert not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
    arm = RIFLE+'Anim_Arms_AmericanRifle_Reload'
    gun = RIFLE+'Weapon/Anim_Weapon_AmericanRifle_Reload'
    grip = u.load_asset(arm).get_anim_pose_at_time(.565,RAW)
    profile = u.load_asset(ROOT+'DA_AAI')
    layer = profile.defaults
    for empty in (False, True):
        suffix = 'Empty' if empty else ''
        field = '_empty' if empty else ''
        arms = bake(u.load_asset(arm+suffix),'Anim_AAI_Arms_Reload'+suffix,empty,grip)
        weapon = bake(u.load_asset(gun+suffix),'Anim_AAI_Weapon_Reload'+suffix,empty)
        verify(arms,weapon,empty)
        layer.set_editor_property('reload'+field,arms)
        layer.set_editor_property('weapon_reload'+field,weapon)
    profile.set_editor_property('defaults',layer)
    assert u.EditorAssetLibrary.save_loaded_asset(profile,False)


if __name__ == '__main__':
    build()
