---
name: inventory
description: Use when changing inventory, pickups, dropping, ammunition or weapon profiles.
---

# Inventory and weapon profiles

After a kit reinstall, follow "Inventory after a kit reinstall" in `Docs/VendorContent.md`.

- Modular gun profiles: `Docs/WeaponProfiles.md`. After restoring the kit inventory edits, close Unreal and run `Tools\InstallWeaponProfiles.bat` to rebuild and restore the swap, grip drop, reload notify and support-hand curve hooks. `BP_Weapon_ColtACR` uses `DA_ColtACR` -> `DA_AR15`.
- Tab opens the body-slot display. X drops the active gun via the kit's `SpawnPickup` and `SwapWeapon`; F picks up. Spare magazines are derived from `DT_Item.ItemData.MaxAmmo` and the weapon's `WeaponCapacity`, not stored separately.
