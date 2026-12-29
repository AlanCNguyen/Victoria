---
name: asset-work
description: Use when creating, importing, revising or validating an asset, including Fab downloads, textures, meshes and materials.
---

# Asset work

The naming, art limits, gameplay contract and acceptance rules are in `Docs/AssetCreationStandards.md`. Read it first. This skill holds the how-to.

## Before creating anything
1. Search the Content Browser by class, function, size and finish, including existing kits.
2. Record what standard §1 asks for: use, source, license and import or regeneration command.
3. Pick the validation profile (standard §3). Split mixed deliveries by role.

## Validate
Run the read-only check against saved content, using the narrowest folder
or package covering the change. Build VictoriaEditor first. Set `UE_ROOT`
if needed. Examples from the repository root:

```bat
Tools\ValidateAssets.bat /Game/Gameplay/Surfaces general
Tools\ValidateAssets.bat /Game/Apartment/SM_Apt_FlatDivider environment /Game/Maps/Apartment
Tools\ValidateAssets.bat /Game/Apartment/Salvage prop /Game/Maps/Apartment vendor
```

Argument order: Unreal folder or package (not an object path), profile,
optional map (`-` to skip), optional `vendor` to skip local naming only.
The tool checks registered packages, names for recognized classes, texture
source dimensions and channel settings, direct staging references, mesh geometry and slots, and
selected profile requirements. `environment` and `prop` also run the
surface audit; a supplied map adds loaded door and loose-prop checks.
Pin World Partition cells and run the interactive audit for unloaded regions.
Validate referenced dependencies outside the chosen scope separately.

Then read the findings as standard §5 requires, and copy `Docs/AssetAcceptance.md` into the change review.
