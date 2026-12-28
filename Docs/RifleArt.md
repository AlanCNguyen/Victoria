# Rifle art

`Tools/RifleGeometry.py` provides the common mesh helpers. Use `molded`
for continuous profiles, `sweep` for shaped sections, and `loft` for
hard-edged rail teeth and small parts. End caps have separate normals.
Keep the topology of both selector poses identical.

Run the studio in a separate rendering editor, not the working map. Replace
`<root>` with the absolute project directory. The studio quits on completion.

```text
UnrealEditor.exe "<root>/Victoria.uproject" /Engine/Maps/Entry -VictoriaRifleStudio -ExecCmds="py <root>/Tools/PreviewRifles.py" -unattended -nop4 -nosound
```

By default this only reads the saved meshes and writes profile, angled and
detail images to `Saved/Shots`. Use `-ArtOnly=LR300,AAI,ColtACR,G36` with a
subset to limit the run. `-RebuildRifleArt` also overwrites the selected
skeletal meshes and G36 finishes. It requires the existing materials and
does not rebuild gameplay Blueprints, profiles, scopes or animation clips.
## Colt ACR

The active mesh is `SKM_ColtACR_M16A2`. `SKM_ColtACR` remains the source
for the lower foregrip, count-aware cartridges and kit
socket layout. Both seated and spare magazines use the original Black Forge
steel STANAG at its imported scale. The short selector pointer faces aft
in automatic and up in semi-automatic.
The barrel ends 50.8 cm from the kit's reference bolt face; the device
extends past that point. Other rifles still use the old rig as a template.

The Colt fit is a visual calibration, not a factory drawing. At mesh Z=-4
the steel shell spans 6.41 by 2.24 cm; the original pack shell spanned
7.85 by 2.92 cm. `receiver_point` fits the receiver, controls and animated
pivots together around the bore and seated magazine. `fit_part` preserves
the stock's shoulder position and the muzzle endpoint. Rebuild the clips
and optic mounts with the mesh after changing those measurements.

The rear stock uses the Bodycam FPS Kit's `SKM_AmericanRifle` extension
tube. `stock_shell` traces the side reference for the cheekpiece, tapered
web, open sling loop, curved paddle and buttplate. The lever is cosmetic.
`charcoal` keeps the equipped and pickup polymer colors in sync.
It uses the shared `T_AAI_PolymerFinish` mask in reference-pose space
with a Colt-specific finish for the handguard and cheekpiece. Run
`charcoal()` in a rendering editor to refresh both without rebuilding the mesh.
`front_sight` builds the taller eleven-hole rib and its raised post.
`muzzle_detail` places a perforated sleeve and open tip at the unchanged
`Muzzle` socket. The sleeve overlaps the barrel rather than extending it.

1. Install AB3DX **m16A2 Weapon (Fps - Tps)** (Fab `651a472c-c867-4934-ad66-683bfa868472`)
   to `/Game/m16A2`. Keep it installed: the Colt references its materials.
2. Run `Tools/BuildM16Colt.py` in a rendering editor outside PIE. This
   rebuilds the mesh, paired fire and reload clips, and arm inspection,
   then links the profile, weapon and pickup. Both reload tracks use the
   kit arm duration and the Fab pair's shared timing. The weapon holds its
   last pose for any fractional frame. The wrist follows the magazine
   during removal and insertion, releasing for the off-camera exchange.
3. For the optic, download RDColorStudios **Scope 026 - Scope** (Fab
   `7f564df4-4895-46d1-b771-7ebbf7d4fc9f`) as GLB to the Fab library.
   Run `Tools/BuildColtScope026.py` in the rendering editor. The GLB is
   only required for rebuilding. The flared eyecup faces local -X, with
   the lens centered on `OpticAimPoint` and the live reticle in slot 5.
4. Verify in a dedicated Apartment editor with
   `-ColtPIE -ExecCmds="py <root>/Tools/CheckM16Colt.py"`.
