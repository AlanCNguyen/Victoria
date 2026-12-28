"""Bake Misery Studio handle motions onto Victoria's first-person support arm."""
import runpy
from pathlib import Path

import unreal as u


rig = runpy.run_path(str(Path(u.Paths.project_dir())/'Tools/BuildRifleInspect.py'))
hardware = runpy.run_path(str(Path(u.Paths.project_dir())/'Tools/BuildDoorHardware.py'))
WORLD = u.AnimPoseSpaces.WORLD
V = u.Vector
RAW = u.AnimPoseEvaluationOptions(should_retarget=False)
PACK = '/Game/Door_Animation_Pack/Animations/AN_Door_Handle_'
DEST = '/Game/Player/Anim_Door'
DOOR = '/Game/Blueprints/BP_Door'
FRAMES = 30
CONTACT = 12
TURN = 17
CLOSE_START = 13


def ramp(frame, start, end):
    x = min(1., max(0., (frame-start)/(end-start)))
    return x*x*(3-2*x)


def bake(name, source, grip, release):
    pushing = name=='PushThrough'
    mirror = name=='ClosePush'
    wrist_bone = 'hand_r' if mirror else 'hand_l'
    motion = u.load_asset(PACK+source+'_01_ue5')
    base = u.load_asset(rig['POSE']).get_anim_pose_at_frame(0,RAW)
    wrist = base.get_bone_pose('hand_l',WORLD)
    pivot = base.get_bone_pose('ik_hand_gun',WORLD).translation
    contact = motion.get_anim_pose_at_time(grip,RAW).get_bone_pose(wrist_bone,WORLD)
    # The pull take wraps the far side of a projecting handle. Anchor its
    # relative wrist motion to the overhand grip on our shallow levers.
    grip_rotation = contact.rotation
    if name!='Push' and not pushing:
        push = u.load_asset(PACK+'Right_Outward_OpenPush_01_ue5')
        grip_rotation = push.get_anim_pose_at_time(2.4,RAW).get_bone_pose('hand_l',WORLD).rotation
    fingers = [f'{finger}_0{joint}_l' for finger in ('thumb','index','middle','ring','pinky')
               for joint in (1,2,3)]
    tracks = {}
    curves = {'VictoriaDoorGrip':[], 'VictoriaDoorTurn':[]}
    # A pull stays in reach longer; on a push the lever travels away immediately.
    hold,let_go = {'ClosePull':(18,24),'ClosePush':(15,20),'PushThrough':(17,23)}.get(name,(TURN,21))
    for frame in range(FRAMES+1):
        # Cut the walk-up and recovery. Keep the captured hand arc relative
        # to the latch and solve the elbow with the kit's own bone lengths.
        alpha = ramp(frame,0,CONTACT)*(1-ramp(frame,hold+2,FRAMES))
        curves['VictoriaDoorGrip'].append(ramp(frame,3,CONTACT)*(1-ramp(frame,hold,let_go)))
        turn = ramp(frame,CONTACT,TURN) if name in ('Pull','Push','Knob') else 0.
        curves['VictoriaDoorTurn'].append(turn*(1-ramp(frame,18,24)))
        t = grip + (frame-CONTACT)*(.045 if frame<CONTACT else (release-grip)/(FRAMES-CONTACT))
        pose = motion.get_anim_pose_at_time(t,RAW)
        hand = pose.get_bone_pose(wrist_bone,WORLD)
        offset = hand.translation-contact.translation
        delta = hand.rotation*contact.rotation.inversed()
        if mirror:
            # Manny faces +Y. Reflect the captured right wrist across the sagittal plane.
            offset = V(-offset.x,offset.y,offset.z)
            delta = u.Quat(delta.x,-delta.y,-delta.z,delta.w)
        target = (V(6,46,146) if name.endswith('Pull') else V(6,48,146))+offset*.5
        # Lever and knob travel comes from the actual spindle at runtime.
        twist = u.Rotator(0,75 if name=='Bar' else 0,0).quaternion()
        rotation = (twist*delta*grip_rotation*wrist.rotation.inversed()).normalized()
        keys = rig['arm_keys'](base,'l',wrist.translation,target-wrist.translation,rotation)
        for finger in fingers:
            key = base.get_bone_pose(finger)
            if pushing:
                key.rotation = base.get_ref_bone_pose(finger).rotation
            else:
                key.rotation = pose.get_bone_pose(finger[:-1]+'r' if mirror else finger).rotation
            keys[finger] = key
        # Tip the gun out of the reach path, keeping its grip intact.
        shift = V(-10,0,-17)
        keys.update(rig['arm_keys'](base,'r',pivot,shift,u.Quat()))
        gun = base.get_bone_pose('ik_hand_gun')
        gun.translation += shift
        keys['ik_hand_gun'] = gun
        for bone,key in keys.items():
            start = base.get_bone_pose(bone)
            a,b = start.rotation.to_tuple(),key.rotation.to_tuple()
            sign = 1 if sum(x*y for x,y in zip(a,b))>=0 else -1
            key.rotation = u.Quat(*(x*(1-alpha)+sign*y*alpha for x,y in zip(a,b))).normalized()
            key.translation = start.translation+(key.translation-start.translation)*alpha
            tracks.setdefault(bone,[]).append(key)

    assets = u.EditorAssetLibrary
    path = DEST+name
    clip = u.load_asset(path) if assets.does_asset_exist(path) else assets.duplicate_asset(rig['POSE'],path)
    clip.set_editor_property('additive_anim_type',u.AdditiveAnimationType.AAT_LOCAL_SPACE_BASE)
    clip.set_editor_property('ref_pose_type',u.AdditiveBasePoseType.ABPT_LOCAL_ANIM_FRAME)
    clip.set_editor_property('ref_frame_index',0)
    ctrl = clip.controller
    ctrl.open_bracket('First person door '+name,False)
    try:
        ctrl.set_number_of_frames(u.FrameNumber(value=FRAMES),False)
        for bone,keys in tracks.items():
            assert ctrl.set_bone_track_keys(bone,[k.translation for k in keys],
                [k.rotation for k in keys],[k.scale3d for k in keys],False),bone
        kind = u.RawCurveTrackTypes.RCT_FLOAT
        existing = set(map(str,u.AnimationLibrary.get_animation_curve_names(clip,kind)))
        curves['VictoriaReleaseLeftHand'] = [ramp(i,0,5)*(1-ramp(i,24,FRAMES)) for i in range(FRAMES+1)]
        for curve,values in curves.items():
            if curve in existing:
                u.AnimationLibrary.remove_curve(clip,curve,False)
            u.AnimationLibrary.add_curve(clip,curve,kind,False)
            u.AnimationLibrary.add_float_curve_keys(clip,curve,[i/30 for i in range(FRAMES+1)],values)
    finally:
        ctrl.close_bracket(False)
    assert abs(clip.get_play_length()-1.)<.01
    assert assets.save_loaded_asset(clip,False)


def install_anchors(bp,tool):
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    for name,parent,cls,location in [
            ('HandlePivot','DoorMesh',u.VictoriaDoorHandleComponent,V(0,40,-10)),
            ('Handle','HandlePivot',u.SceneComponent,V(9,-6,0)),
            ('PushSurface','DoorMesh',u.SceneComponent,V(5,0,33))]:
        handles = {str(lib.get_variable_name(lib.get_data(h))):h
                   for h in sub.k2_gather_subobject_data_for_blueprint(bp)}
        if name in handles:
            assert isinstance(lib.get_object_for_blueprint(lib.get_data(handles[name]),bp),cls)
            continue
        h,reason = sub.add_new_subobject(u.AddNewSubobjectParams(
            parent_handle=handles[parent],new_class=cls,blueprint_context=bp))
        if str(reason):
            raise RuntimeError(str(reason))
        assert sub.rename_subobject(h,name)
        obj = lib.get_object_for_blueprint(lib.get_data(h),bp)
        obj.set_editor_property('mobility',u.ComponentMobility.MOVABLE)
        obj.set_editor_property('relative_location',location)
    assert u.BlueprintEditorLibrary.compile_blueprint(bp)
    scope = 'UserConstructionScript'
    text = tool.call_method('Read',(DOOR,scope,False)).get_editor_property('Dsl')
    if 'VictoriaDoorLibrary.ConfigureDoor' not in text:
        marker = '  (`SceneComponent.K2_AttachToComponent` (`self.InteractionArea`)'
        assert text.count(marker)==1
        call = ('  (`VictoriaDoorLibrary.ConfigureDoor` (`self.DoorMesh`) (`self.HandlePivot`) '
                f'(`self.Handle`) (`self.PushSurface`) "{hardware["DATA"]}.DA_DoorHardware")\n')
        tool.call_method('Write',(DOOR,text.replace(marker,call+marker),scope))


def install():
    arms = u.load_asset('/Game/BodycamFPSKIT/Character/ABP_FP_ArmsProcedural')
    editor = u.BlueprintEditorLibrary
    if not isinstance(u.get_default_object(arms.generated_class()),u.VictoriaDoorAnimInstance):
        editor.reparent_blueprint(arms,u.VictoriaDoorAnimInstance.static_class())
        assert editor.compile_blueprint(arms)
        assert isinstance(u.get_default_object(arms.generated_class()),u.VictoriaDoorAnimInstance)
        assert u.EditorAssetLibrary.save_loaded_asset(arms,False)
    tool = u.get_default_object(u.BlueprintDslToolset)
    bp = u.load_asset(DOOR)
    install_anchors(bp,tool)
    def read():
        return tool.call_method('Read',(DOOR,'EventGraph',False)).get_editor_property('Dsl')
    text = read()
    if 'VictoriaDoorLibrary.HasDoorContact' in text:
        assert text.count('VictoriaDoorLibrary.BeginDoorGrip')==4
        return
    start = text.index('\n',text.index('INT_Interaction.Interface_Interact`'))+1
    end = text.index('\n\n(event',start)
    assert 'VictoriaDoorLibrary.SwingDoor' in text[start:end] or 'Timeline|DoorSwing' in text[start:end]
    data = hardware['DATA']+'.DA_DoorHardware'
    def play(name):
        var = '_motion'+name.lower()
        clips = ' '.join(f'"{DEST}{n}.Anim_Door{n}"' for n in [name,'PushThrough','Bar','Knob'])
        clip = f'(`VictoriaDoorLibrary.DoorClip` (`self.HandlePivot`) {clips} (`self.bOpen`))'
        return f'''(bind {var} (`AnimInstance.PlaySlotAnimationAsDynamicMontage` _arms {clip} "DefaultSlot" 0.08 0.1 1.0 1 -1.0 0.0))
          (`VictoriaDoorLibrary.BeginDoorGrip` _arms (`self.DoorMesh`) {var} "{data}")'''

    # The interface has no interactor parameter; Victoria is single player.
    # Use the swinging leaf normal, not the closed frame's forward axis.
    hook = f'''  (bind _player (`GameplayStatics.GetPlayerCharacter` 0))
  (bind _arms (`AnimInstance.GetLinkedAnimGraphInstanceByTag` (`SkeletalMeshComponent.GetAnimInstance` (`Character.Mesh` _player)) "upperbody"))
  (if (`VictoriaDoorLibrary.CanReachDoor` _arms (`self.DoorMesh`))
      (bind _pull (`VictoriaDoorLibrary.ShouldPullDoor` (`self.DoorMesh`) (`self.Hinge`) (`self.OpenAngle`) (`self.bOpen`)))
      (if (`self.bOpen`)
        (if (not _pull)
          {play('ClosePush')}
          (else {play('ClosePull')}))
        (else
          (if _pull
            {play('Pull')}
            (else {play('Push')}))))
      (`KismetSystemLibrary.Delay` (`KismetMathLibrary.SelectFloat` {CLOSE_START/30:.5f} {TURN/30:.5f} (`self.bOpen`)))
      (if (`VictoriaDoorLibrary.HasDoorContact` _arms (`self.DoorMesh`))
        (set `self.bOpen` (not (`self.bOpen`)))
        (`VictoriaDoorLibrary.SwingDoor` (`self.DoorMesh`) (`self.Hinge`) (`self.OpenAngle`) (`self.bOpen`) "{DEST}PushThrough.Anim_DoorPushThrough"))))'''
    tool.call_method('Write',(DOOR,text[:start]+hook+text[end:],'EventGraph'))
    assert editor.compile_blueprint(bp)
    result = read()
    u.log('DOOR GRAPH '+result)
    assert all(k in result for k in [DEST+'Push',DEST+'Pull',DEST+'ClosePush',DEST+'ClosePull',
                                     'VictoriaDoorLibrary.SwingDoor','Interface_ToggleFocus'])
    assert result.count('VictoriaDoorLibrary.BeginDoorGrip')==4
    assert u.EditorAssetLibrary.save_loaded_asset(bp,False)


if __name__=='__main__':
    hardware['build']()
    bake('Push','Right_Outward_OpenPush',2.4,3.35)
    bake('Pull','Left_Inward_OpenPull',2.1,2.9)
    bake('ClosePull','Right_Outward_ClosePull',2.45,3.55)
    bake('ClosePush','Left_Inward_ClosePush',1.55,2.55)
    bake('PushThrough','Right_Outward_OpenPush_WalkIn',2.12,2.85)
    bake('Knob','Right_Outward_OpenPush',2.4,3.15)
    bake('Bar','Right_Outward_ClosePull',2.45,3.4)
    install()
    u.log('DOOR installed')
