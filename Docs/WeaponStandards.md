# Weapon Standards

Applies to new or revised playable weapons, their pickups, rigs, animations,
optics, attachments, profiles and handling. These are acceptance requirements,
not a claim that every existing weapon already passes. Changes to these
requirements and exceptions require owner approval.

Related: [Asset Creation Standards](AssetCreationStandards.md),
[asset acceptance record](AssetAcceptance.md),
[Health and Damage Standards](HealthDamageStandards.md),
[Environment Gameplay Standards](EnvironmentGameplayStandards.md), and
[Map Standards](MapStandards.md) §9 for the cel camera feed.

Workflow: `.devin/skills/weapon-work/SKILL.md`. Implementation and rebuilding:
[WeaponProfiles.md](WeaponProfiles.md), [RifleArt.md](RifleArt.md), and the
individual weapon guides. Exact offsets and script parameters belong there,
not in these requirements.

## 1. Geometry, rig and materials

- Use credible real-world dimensions, orientation and proportions. Record the
  reference and any deliberate fit adjustment; do not compensate for a bad
  mesh fit by distorting the character skeleton or the weapon mount scale.
- Animation skeletons must be compatible with the meshes that play them.
  Retarget incompatible source animations rather than assigning them directly.
- Muzzle, optic, grip and magazine mounts must align with the visible parts
  throughout supported actions. Geometry changes must preserve or update the
  associated sockets, animated pivots, mounts and animations together.
- Equipped and pickup variants must represent the same weapon and finish.
  Intentional differences, such as a removed attachment, must match game state.
- Follow the asset standard for materials, texture budgets, source licensing,
  vendor variants and dependency restoration. Inspect close-up surfaces and
  silhouettes through the standard cel feed, not just studio renders.

## 2. Animation and handling

- Arms and weapon tracks must remain synchronized during fire, reload, draw,
  holster and inspection, wherever those actions are supported.
- Preserve the gameplay timing and required sound, magazine, casing and reload
  notifications when replacing animation. A visual replacement must not
  silently change ammunition consumption, reload completion or swap timing.
- Hands must remain aligned with grips and controls. Temporary IK release must
  follow the action without persistent detachment or incorrect support poses.
- Inspection must not trigger reload or ammunition events. Its additive or
  absolute playback must match the animation system that consumes it.
- Recoil and handling changes must preserve intended aim alignment and gameplay
  behavior. Shared assets require regression checks on every affected weapon;
  a weapon-specific fix must not silently retune unrelated weapons.

## 3. First-person camera clearance

- No weapon or attachment may be visibly sliced by the camera near plane or
  intersect the camera during supported idle, hip fire, ADS, sustained fire,
  reload, inspection, draw, holster or transitions between them.
- Judge clearance against the active first-person camera and its actual
  near-plane and FOV settings. Verify project settings take effect in a fresh
  process; an in-session console adjustment is not a persistent fix.
- Cover the complete motion, including peak recoil and transitions. Test the
  supported attachment combinations that can change clearance, not only the
  bare weapon or a single still frame.
- Record the minimum measured clearance where measurements are available and
  inspect it visually in PIE. No universal recoil cap or inspection offset is
  prescribed; retain margin for the motion and geometry being tested.
- Do not change shared camera settings merely to hide a weapon-specific fit
  issue without owner approval and regression checks on affected weapons.

## 4. Optics and attachments

- Non-aimed lenses show darkened grey glass with no rendered scene picture or
  active aiming reticle. They must not become featureless black solely because
  scene exposure changes. This includes non-aimed red-dot windows.
- Aimed magnified optics show the intended magnification and aligned reticle;
  aimed non-magnifying sights show a clear window and aligned dot or reticle.
  Entering and leaving ADS must transition consistently, without a hip-state
  magnified picture or stale reticle.
- Scope shadow and eye alignment must remain credible for magnified optics.
  Check both bright and dark scenes; do not judge lens brightness in isolation.
- Attachments must mount correctly and apply only their intended overrides.
  Removing or changing an attachment must not leave stale poses, offsets or
  materials after the normal equip flow.
- Each supported optic needs its own aimed/non-aimed verification. Sharing a
  shader is not evidence that every mesh, lens slot or aim socket works.

## 5. Profiles and gameplay integration

- Weapon and pickup class references, meshes, capacity and identity must agree.
  Equip, swap, drop and pickup must preserve the intended state and visuals.
- Use the existing profile inheritance and kit integration rather than parallel
  inventory or timing systems. Keep one authoritative Victoria Weapon component
  per weapon; inherit or override it instead of adding duplicates.
- Profile and attachment overrides must resolve predictably, and unspecified
  values must retain the existing fallback behavior.
- Damage, fire modes, ammunition and reload behavior must match their tuning
  contracts. Damage-system or environment-impact changes also require the
  corresponding health or environment standards and tests.

## 6. Persistence and reproducibility

- Save changed assets and retain rebuild steps for generated content. Rebuilding
  affected meshes, lenses or animations must preserve the accepted fixes.
- Record vendor changes and their restoration mechanism. A kit reinstall must
  not silently lose required weapon hooks without a documented recovery path.
- Runtime code must compile in a game target, not only an editor target. Assets
  resolved by string or soft path must be available in the cooked package.
- Startup-sensitive, cooking and runtime-code changes require a fresh-process
  or packaged smoke test as appropriate. Live Coding alone is not acceptance.

## 7. Acceptance evidence

- Record coverage per weapon, optic/attachment configuration and action. Include
  idle, hip fire, ADS, sustained fire, reload, inspection, draw/holster and
  transitions where supported. Mark unsupported actions N/A with a reason.
- Validate changed assets and their relevant dependencies with the appropriate
  asset profiles. Review the actual equipped weapon in PIE through the cel feed.
  A mesh preview, studio render or successful compile alone is insufficient.
- Shared changes require an explicit affected-weapon list and regression
  coverage. An untested weapon remains unverified, even if another weapon passes.
- Record results as passed, failed, not run or N/A, with evidence and reasons.
  Attach asset-validation review dispositions and owner-approved exceptions.
  Do not claim complete acceptance while required checks remain unresolved.
- Keep evidence with the review, including weapon/configuration names, map,
  active camera settings, script commands, relevant logs and captures. Files in
  a transient `Saved/` folder alone are not a durable acceptance record.
