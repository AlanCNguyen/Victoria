"""Apartment PIE reload checks. Launch a dedicated editor with -VictoriaMagazineTest."""
import time
import traceback

import unreal as u


def test():
    level.editor_request_begin_play()
    yield 5
    w = editor.get_game_world()
    player = u.GameplayStatics.get_player_character(w,0)
    controller = u.GameplayStatics.get_player_controller(w,0)
    cmd = lambda key:u.SystemLibrary.execute_console_command(w,key)
    now = lambda:u.GameplayStatics.get_time_seconds(w)
    for name in ('ColtACR','AAI','LR300','G36K','Pistol'):
        folder = 'G36' if name=='G36K' else name
        root = '/Game/Weapons/'+folder+'/'
        pistol = name=='Pistol'
        if pistol:
            cmd('Input.+key Two 1')
            yield .2
            cmd('Input.-key Two')
            yield 2
        elif name!='ColtACR':
            player.call_method('SpawnPickup')
            cls = u.load_asset(root+'BP_Weapon_Pickup_'+name).generated_class()
            actor, = u.GameplayStatics.get_all_actors_of_class(w,cls)
            actor.call_method('Interface_Interact')
            yield 3
        gun = player.get_editor_property('SpawnedItem')
        controller.set_control_rotation(u.Rotator(0,3,29))
        mesh = gun.get_editor_property('Item_Mesh')
        view = gun.get_component_by_class(u.VictoriaWeaponComponent)
        asset = mesh.get_skeletal_mesh_asset().get_name()
        expected = {'Pistol':'SKM_Pistol_Magazine','ColtACR':'SKM_ColtACR_M16A2'}
        assert asset==expected.get(name,'SKM_'+name),(asset,gun)
        capacity = gun.get_editor_property('WeaponCapacity')
        ammo = lambda:gun.get_editor_property('AmmoCount')
        assert view and view.displayed_rounds==ammo()==capacity,(name,view,ammo())
        if not pistol:
            other = gun.get_editor_property('SpareMag')
            assert other.static_mesh==u.load_asset(root+'SM_'+name+'_Spare')
            for part in (mesh,other):
                materials = {part.get_material(i).get_name() for i in range(part.get_num_materials())
                             if part.get_material(i)}
                assert 'M_Fab_556' in materials,(name,part,materials)
                if name!='G36K':
                    assert 'M_Fab_STANAG' in materials,(name,part,materials)
                if name=='AAI':
                    assert {'M_AAI_Flechette','M_AAI_PolymerCase'}<=materials,materials
        for empty in (False,True):
            for _ in range(capacity if empty else 1):
                gun.call_method('BeginFire')
                yield .09 if pistol else .22 if name=='AAI' else 2.85 if empty else .55
                gun.call_method('StopFire')
                yield .21
                if not ammo():
                    break
            yield .55
            before = ammo()
            assert (before==0)==empty and before<capacity and view.displayed_rounds==before,(name,before)
            incoming = min(capacity,before+gun.get_editor_property('MaxAmmo'))
            u.log('MAG TEST start '+str((name,before,incoming)))
            cmd('Input.+key R 1')
            yield .13
            cmd('Input.-key R')
            deadline = now()+4
            # Sample the falling magazine after it clears the well, before
            # the clip repurposes its bone for the replacement off camera.
            out_at = (.25 if pistol else .29) if empty else .38 if pistol else .77
            if name=='ColtACR':
                out_at = .32 if empty else .43
            in_at = (.68 if empty else .91) if pistol else (.87 if empty else 1.24)
            samples = [(out_at,before,incoming,'Out'),(in_at,incoming,before,'In')]
            while now()<deadline and samples:
                yield 0
                if not gun.get_editor_property('Reloading'):
                    continue
                t = mesh.get_position()
                if empty and .15<t<.37:
                    assert view.displayed_rounds==0 and not gun.get_editor_property('SpareMag').is_visible(),(name,t)
                if t<samples[0][0]:
                    continue
                _,live,spare,phase = samples.pop(0)
                snapshot = (name,empty,phase,round(mesh.get_position(),3),view.displayed_rounds,view.spare_rounds,ammo())
                u.log('MAG TEST sample '+str(snapshot))
                assert view.displayed_rounds==live and ammo()==before,snapshot
                if not empty and not pistol:
                    assert other.is_visible() and view.spare_rounds==spare,snapshot
                cmd('Shot filename=Mag'+name+('Empty' if empty else 'Partial')+phase+'.png')
            assert not samples,(name,samples)
            yield 2.6
            assert ammo()==view.displayed_rounds==incoming,(name,ammo(),view.displayed_rounds)
            u.log('MAG TEST passed '+str((name,empty,incoming)))
    u.log('MAG TEST PASS')


def tick(dt):
    global resume,done
    if done:
        if not editor.get_game_world():
            u.unregister_slate_post_tick_callback(handle)
            u.SystemLibrary.quit_editor()
        return
    if time.monotonic()<resume:
        return
    try:
        resume = time.monotonic()+next(steps)
        return
    except StopIteration:
        pass
    except Exception:
        u.log_error(traceback.format_exc())
    done = True
    if editor.get_game_world():
        level.editor_request_end_play()


if '-VictoriaMagazineTest' not in u.SystemLibrary.get_command_line():
    raise RuntimeError('Use a dedicated editor with -VictoriaMagazineTest')
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
level = u.get_editor_subsystem(u.LevelEditorSubsystem)
steps = test()
done = False
resume = 0
handle = u.register_slate_post_tick_callback(tick)
