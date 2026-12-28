"""Run in a separate editor with Apartment loaded via -ExecCmds="py .../CheckWeaponProfiles.py"."""
import time
import traceback
from pathlib import Path

import unreal as u


def check_layers():
    family = u.load_asset('/Game/Weapons/Profiles/DA_AR15')
    colt = u.load_asset('/Game/Weapons/ColtACR/DA_ColtACR')
    assert colt.parent == family
    base = colt.resolve([])
    assert base.reload and base.fire and base.handling
    test = u.VictoriaWeaponProfile()
    test.set_editor_property('Parent', colt)
    test.set_editor_property('Defaults', u.VictoriaWeaponLayer(fire=base.melee, support_offset=u.Vector(1, 0, 0)))
    scope, grip = u.VictoriaAccessory.SCOPE, u.VictoriaAccessory.VERTICAL_GRIP
    test.set_editor_property('Attachments', {
        scope: u.VictoriaAttachmentLayer(overrides=u.VictoriaWeaponLayer(support_offset=u.Vector(0, 1, 0))),
        grip: u.VictoriaAttachmentLayer(overrides=u.VictoriaWeaponLayer(fire=base.reload, support_offset=u.Vector(0, 0, 1)))})
    result = test.resolve([grip, scope, scope])
    assert result.fire == base.reload and result.reload == base.reload
    assert result.support_offset == base.support_offset + u.Vector(1, 1, 1)
    assert test.resolve([scope]).fire == base.melee
    assert colt.resolve([]).fire == base.fire
    u.log('PROFILE PASS: inheritance, multiple attachments, removal, no asset mutation')


def place_pickup():
    pickup = u.load_asset('/Game/Weapons/ColtACR/BP_Weapon_Pickup_ColtACR')
    actor = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(
        pickup.generated_class(), u.Vector(200, 200, 300))
    grip = type(actor.get_editor_property('Item Data Attachments Grip'))
    actor.set_editor_property('Item Data Ammo Count', 24)
    actor.set_editor_property('Item Data Max Ammo', 60)
    actor.set_editor_property('Item Data Attachments Grip', grip.VERTICAL)
    return actor


def begin_test(player):
    pickup = u.load_asset('/Game/Weapons/ColtACR/BP_Weapon_Pickup_ColtACR')
    actors = u.GameplayStatics.get_all_actors_of_class(player, pickup.generated_class())
    u.log('PROFILE actors: ' + str(list(actors)))
    actor = next(a for a in actors if a.get_editor_property('Item Data Ammo Count') == 24)
    stats = actor.get_editor_property('WeaponStats')
    u.log('PROFILE fixture: ' + str(stats.get_editor_property('ItemData')))
    if player.get_editor_property('PrimarySlot'):
        assert player.get_editor_property('PrimarySlot') == player.get_editor_property('SpawnedItemRef')
        player.call_method('SpawnPickup')
    hint = str(u.VictoriaInventory.pickup_hint(player, stats))
    assert hint == 'SLING', hint
    actor.call_method('Interface_Interact')


def check_equipped(player):
    weapon = player.get_editor_property('SpawnedItem')
    u.log('PROFILE equipped: ' + str(weapon))
    component = weapon.get_component_by_class(u.VictoriaWeaponComponent)
    assert component and component.profile
    u.log('PROFILE attachments: ' + str(component.equipped))
    assert u.VictoriaAccessory.SCOPE in component.equipped
    assert u.VictoriaAccessory.VERTICAL_GRIP in component.equipped
    assert weapon.get_editor_property('Arms_ReloadAnim') == component.active.reload
    assert weapon.get_editor_property('AmmoCount') == 24
    grip_mesh = weapon.get_editor_property('Grip').static_mesh
    scope_mesh = weapon.get_editor_property('ScopeRef').get_editor_property('Scope').static_mesh
    assert grip_mesh and scope_mesh
    u.log('PROFILE PASS: equipped Colt ACR, sling, grip, optic, reload and ammo')
    player.call_method('SpawnPickup')
    pickup = u.load_asset('/Game/Weapons/ColtACR/BP_Weapon_Pickup_ColtACR')
    # The starting rifle may also be a dropped ACR. Identify the test magazine.
    dropped, = (actor for actor in u.GameplayStatics.get_all_actors_of_class(player, pickup.generated_class())
                if actor.get_editor_property('WeaponStats').get_editor_property('ItemData').ammo_count == 24)
    item = dropped.get_editor_property('WeaponStats').get_editor_property('ItemData')
    assert item.attachments.grip == type(item.attachments.grip).VERTICAL
    assert item.attachments.sight == type(item.attachments.sight).SCOPE
    assert item.ammo_count == 24
    body = dropped.get_editor_property('Weapon')
    assert body.get_material(1) == u.load_asset('/Game/Weapons/ColtACR/M_ACR_PickupPolymer')
    for name, mesh in [('PickupOptic', scope_mesh), ('PickupGrip', grip_mesh)]:
        mount = dropped.get_editor_property(name)
        assert mount.static_mesh == mesh and mount.is_visible() and mount.get_attach_parent() == body
    assert not dropped.get_editor_property('PickupMuzzle').static_mesh
    assert not dropped.get_editor_property('PickupLaser').static_mesh
    u.log('PROFILE PASS: dropped weapon retains grip, optic and ammo')


def tick(dt):
    global stage, start, fixture
    try:
        if stage == 0:
            if '-TestUnsavedHooks' in u.SystemLibrary.get_command_line():
                script = Path(u.Paths.project_dir()) / 'Tools/InstallWeaponProfiles.py'
                hooks = {'__name__': 'hooks'}
                exec(script.read_text(), hooks)
                for bp in hooks['patch_graphs']():
                    assert u.BlueprintEditorLibrary.compile_blueprint(bp)
            check_layers()
            fixture = place_pickup()
            level.editor_request_begin_play()
        elif stage in (1, 2, 3):
            if time.monotonic() - start < 3:
                return
            player = u.GameplayStatics.get_player_character(editor.get_game_world(), 0)
            if stage == 1:
                slot = player.get_editor_property('EquippedWeapon')
                if player.get_editor_property('PrimarySlot') and slot != type(slot).PRIMARY:
                    player.call_method('SwapWeapon', (type(slot).PRIMARY, True))
            elif stage == 2:
                begin_test(player)
            else:
                check_equipped(player)
                level.editor_request_end_play()
        else:
            if editor.get_game_world():
                return
            u.unregister_slate_post_tick_callback(handle)
            if fixture:
                u.get_editor_subsystem(u.EditorActorSubsystem).destroy_actor(fixture)
            u.SystemLibrary.quit_editor()
        stage += 1
        start = time.monotonic()
    except Exception:
        u.log_error(traceback.format_exc())
        if editor.get_game_world():
            level.editor_request_end_play()
        stage = 4


if '-VictoriaProfileTest' not in u.SystemLibrary.get_command_line():
    raise RuntimeError('Launch a dedicated editor with -VictoriaProfileTest. This test exits the editor.')
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
level = u.get_editor_subsystem(u.LevelEditorSubsystem)
stage = 0
fixture = None
handle = u.register_slate_post_tick_callback(tick)
