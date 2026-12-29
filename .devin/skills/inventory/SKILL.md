---
name: inventory
description: Use when changing inventory, pickups, dropping, ammunition or weapon profiles.
---

# Inventory and weapon profiles

For weapon profiles or changes affecting weapon meshes, rigs, animations, optics,
attachments or handling, also invoke `weapon-work` and read
`Docs/WeaponStandards.md`. Invoke `asset-work` for asset changes. This reference
does not activate those skills. Keep inventory/equip checks alongside the
weapon-specific acceptance coverage; neither substitutes for the other.

After a kit reinstall, follow "Inventory after a kit reinstall" in `Docs/VendorContent.md`.

- Modular gun profiles: `Docs/WeaponProfiles.md`. After restoring the kit inventory edits, close Unreal and run `Tools\InstallWeaponProfiles.bat` to rebuild and restore the swap, grip drop, reload notify and support-hand curve hooks. `BP_Weapon_ColtACR` uses `DA_ColtACR` -> `DA_AR15`.
- Tab opens the body-slot display. X drops the active gun via the kit's `SpawnPickup` and `SwapWeapon`; F picks up. Spare magazines are derived from `DT_Item.ItemData.MaxAmmo` and the weapon's `WeaponCapacity`, not stored separately.
