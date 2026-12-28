"""Bake the G36K hand/weapon reload pairs in Unreal outside PIE."""
import math
import runpy
from pathlib import Path

import unreal as u


shared = runpy.run_path(str(Path(u.Paths.project_dir())/'Tools/BuildAAIReloads.py'))
arm_keys = runpy.run_path(str(Path(u.Paths.project_dir())/'Tools/BuildRifleInspect.py'))['arm_keys']
ROOT = '/Game/Weapons/G36/'
V = u.Vector
WORLD = shared['WORLD']
RAW = shared['RAW']
PADDLE = V(.56,1.16,-6.47)
PIVOT = V(0,2.38,-4.12)
CATCH = V(-.08,.86,-3.58)
INDEX_TIP = V(-shared['PAD_LENGTHS'][0],0,0)
PAD_OFFSET = V(0,0,-.4)


def paddle_turn(t,empty):
    half = math.radians(12.5)*shared['paddle'](t,empty)/2
    return u.Quat(math.sin(half),0,0,math.cos(half))


def catch_travel(t):
    return V(0,0,-.43*shared['catch'](t))


class G36Fit:
    root = ROOT
    press_tracks = ('index_01_r','index_02_r','index_03_r')

    @staticmethod
    def present(pose,keys,t,empty):
        if not empty:
            return None
        # Retain the left-side paddle presentation, then cant the other way
        # so the firing hand is visible as the new magazine locks in.
        paddle = shared['pulse'](t,0,.20,.30,.79)
        press = shared['pulse'](t,1.32,1.64,1.83,2.18)
        amount = paddle+press
        if not amount:
            return None
        gun = keys['ik_hand_gun']
        pivot = gun.translation
        turn = u.Rotator(-5*press,28*paddle-12*press,-9*paddle+48*press).quaternion()
        shift = V(-1.05,3.5,2.3)*paddle+V(7.2,4,4.2)*press
        keys.update(arm_keys(pose,'r',pivot,shift,turn))
        gun.translation = pivot+shift
        gun.rotation = (turn*gun.rotation).normalized()
        return gun

    @staticmethod
    def front(z):
        # Match the 43 cm magazine sweep, including glove clearance.
        return 6.24+43-math.sqrt((43-3.48)**2-min(14.3,max(0.,-4-z))**2)+.38

    @staticmethod
    def thumb(t,empty):
        turn = paddle_turn(t,empty)
        return PIVOT+turn.rotate_vector(PADDLE-PIVOT), V(-.28,.76,.59)

    @staticmethod
    def return_hand(pose,start,keys,t,wrist,rot,pole):
        # Skip the donor AR's left-hand bolt slap. Pass outside the magazine
        # before blending to the ready grip, then rejoin the last source keys.
        blend = shared['pulse'](t,1.39,1.94,2.12,2.25)
        if not blend:
            return wrist,rot,pole
        ready = shared['in_gun'](start,'hand_l')
        wrist = shared['mix'](wrist,ready.translation,blend)
        if t<1.94:
            wrist += V(3.6,1.8,-1.3)*math.sin(math.pi*blend)
        rot = rot.slerp_quat(ready.rotation,blend)
        pole = shared['mix'](pole,shared['in_gun'](start,'lowerarm_l').translation,blend)
        for name,key in keys.items():
            if name.endswith('_l') and name.startswith(('thumb_','index_','middle_','ring_','pinky_')):
                key.rotation = key.rotation.slerp_quat(start.get_bone_pose(name).rotation,blend)
        return wrist,rot,pole

    @staticmethod
    def finish_hand(pose,keys,t):
        blend = shared['pulse'](t,1.43,1.65,1.86,2.08)
        if not blend:
            return
        # Solve the first two links for the last knuckle, keeping the tip
        # angled onto the near edge of the catch. Right digits point down -X.
        chain = [shared['in_gun'](pose,n) for n in G36Fit.press_tracks]
        a,b,c = [joint.translation for joint in chain]
        direction = V(.96,.28,-.12).normal()
        target = CATCH+catch_travel(t)-PAD_OFFSET-direction*INDEX_TIP.length()
        axis = (target-a).normal()
        distance = (target-a).length()
        upper,lower = (b-a).length(),(c-b).length()
        assert abs(upper-lower)<distance<upper+lower
        along = (upper**2-lower**2+distance**2)/(2*distance)
        pole = V(-1,0,.24)
        bend = (pole-axis*pole.dot(axis)).normal()
        joint = a+axis*along+bend*math.sqrt(upper**2-along**2)
        parent = chain[0].rotation*keys['index_01_r'].rotation.inversed()
        for name,bone,ray in zip(G36Fit.press_tracks,chain,(joint-a,target-joint,direction)):
            turn = shared['swing'](bone.rotation,-bone.rotation.get_axis_x(),ray)
            key = keys[name]
            key.rotation = key.rotation.slerp_quat((parent.inversed()*turn).normalized(),blend)
            parent = turn

    @staticmethod
    def extra_tracks(empty):
        return ['w_bolt'] if empty else []

    @staticmethod
    def animate_gun(pose,keys,t,empty):
        frame = pose.get_bone_pose('w_frame',WORLD)
        turn = paddle_turn(t,empty)
        latch = pose.get_ref_bone_pose('w_magrelease',WORLD)
        latch.translation = PIVOT+turn.rotate_vector(latch.translation-PIVOT)
        latch.rotation = turn*latch.rotation
        keys['w_magrelease'] = latch.make_relative(frame)
        mag = pose.get_bone_pose('w_magazine',WORLD)
        mag.translation += V(0,0,.24*shared['pulse'](t,1.15,1.218,1.233,1.31))
        keys['w_magazine'] = mag.make_relative(frame)
        if empty:
            lever = pose.get_ref_bone_pose('w_boltrelease',WORLD)
            lever.translation += catch_travel(t)
            keys['w_boltrelease'] = lever.make_relative(frame)
            # Hold open until the catch bottoms out, then spring forward.
            bolt = pose.get_ref_bone_pose('w_bolt',WORLD)
            bolt.translation += V(0,-9.87*(1-shared['ramp'](t,1.755,1.83)),0)
            keys['w_bolt'] = bolt.make_relative(frame)


def verify(arms,gun,empty):
    contacts = [('w_magrelease',PADDLE,.23 if empty else .58)]
    if empty:
        contacts.extend(('w_boltrelease',CATCH,t) for t in (1.75,1.76,1.79))
    for bone,point,t in contacts:
        arm = arms.get_anim_pose_at_time(t,RAW)
        item = gun.get_anim_pose_at_time(t,RAW)
        if bone=='w_boltrelease':
            pad = shared['in_gun'](arm,'index_03_r').transform_location(INDEX_TIP)+PAD_OFFSET
            assert shared['in_gun'](arm,'thumb_03_l').translation.y>9
        else:
            pad = shared['in_gun'](arm,'thumb_03_l').transform_location(shared['THUMB_PAD'])
        local = item.get_ref_bone_pose(bone,WORLD).inverse_transform_location(point)
        control = item.get_bone_pose(bone,WORLD).transform_location(local)
        u.log(f'G36 contact {bone} at {t}: pad={pad} control={control}')
        assert (pad-control).length()<.4 and (control-point).length()>.35
        assert (shared['in_gun'](arm,'hand_l').translation-arm.get_bone_pose('ik_hand_l').translation).length()<.1
    for t in (1.28,1.73,1.88):
        pose = gun.get_anim_pose_at_time(min(t,gun.get_play_length()),RAW)
        for bone in ('w_bolt','w_magazine'):
            delta = pose.get_bone_pose(bone,WORLD).translation-pose.get_ref_bone_pose(bone,WORLD).translation
            if empty and bone=='w_bolt' and t<1.75:
                assert delta.y<-9
            else:
                assert delta.length()<.3,(t,bone,delta)


def update_empty_arms():
    """Rebake only the hand clip, leaving the magazine and bolt timing intact."""
    assert not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
    source = shared['RIFLE']+'Anim_Arms_AmericanRifle_Reload'
    grip = u.load_asset(source).get_anim_pose_at_time(.565,RAW)
    clip = u.load_asset(source+'Empty')
    arms = shared['bake'](clip,'Anim_G36K_Arms_ReloadEmpty',True,grip,G36Fit,save=False)
    verify(arms,u.load_asset(ROOT+'Anim_G36K_Weapon_ReloadEmpty'),True)
    for i in range(clip.data_model_interface.get_number_of_keys()):
        before = clip.get_anim_pose_at_frame(i,RAW)
        after = arms.get_anim_pose_at_frame(i,RAW)
        for bone in ('hand_r','middle_03_r','ring_03_r','pinky_03_r'):
            a,b = [shared['in_gun'](p,bone).translation for p in (before,after)]
            assert (a-b).length()<.15,(i,bone,a,b)
    assert u.EditorAssetLibrary.save_loaded_asset(arms,False)
    u.log('G36 empty hand bake passed')


def build(profile=None):
    assert not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
    profile = profile or u.load_asset(ROOT+'DA_G36K')
    layer = profile.defaults
    arms = shared['RIFLE']+'Anim_Arms_AmericanRifle_Reload'
    gun = shared['RIFLE']+'Weapon/Anim_Weapon_AmericanRifle_Reload'
    grip = u.load_asset(arms).get_anim_pose_at_time(.565,RAW)
    for empty in (False,True):
        suffix = 'Empty' if empty else ''
        field = '_empty' if empty else ''
        hand = shared['bake'](u.load_asset(arms+suffix),'Anim_G36K_Arms_Reload'+suffix,empty,grip,G36Fit)
        item = shared['bake'](u.load_asset(gun+suffix),'Anim_G36K_Weapon_Reload'+suffix,empty,fit=G36Fit)
        verify(hand,item,empty)
        layer.set_editor_property('reload'+field,hand)
        layer.set_editor_property('weapon_reload'+field,item)
    profile.set_editor_property('defaults',layer)
    assert u.EditorAssetLibrary.save_loaded_asset(profile,False)
    u.log('G36 RELOAD BAKE PASS')


if __name__=='__main__':
    build()
