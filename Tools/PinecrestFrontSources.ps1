# Rebuilds the two generated inputs of PinecrestFront.py. Run from the repo root:
#   powershell -ExecutionPolicy Bypass -File Tools/PinecrestFrontSources.ps1
# Sign outlines use Lobster (SIL OFL, Google Fonts) and the engine's Roboto Black.
New-Item -ItemType Directory -Force 'Saved\Front' | Out-Null
if (-not (Test-Path 'Saved\Front\Lobster-Regular.ttf')) {
  Invoke-WebRequest -UseBasicParsing 'https://raw.githubusercontent.com/google/fonts/main/ofl/lobster/Lobster-Regular.ttf' -OutFile 'Saved\Front\Lobster-Regular.ttf'
}
Add-Type -AssemblyName System.Drawing
$out=[ordered]@{}
function Glyphs($font,$text){
  $pfc=New-Object Drawing.Text.PrivateFontCollection; $pfc.AddFontFile($font); $fam=$pfc.Families[0]
  $style=[Drawing.FontStyle]::Regular; if(-not $fam.IsStyleAvailable($style)){$style=[Drawing.FontStyle]::Bold}
  $p=New-Object Drawing.Drawing2D.GraphicsPath
  $p.AddString($text,$fam,[int]$style,200,(New-Object Drawing.PointF 0,0),[Drawing.StringFormat]::GenericTypographic)
  $p.Flatten($null,0.4)
  $pts=$p.PathPoints; $types=$p.PathTypes
  $contours=New-Object Collections.ArrayList; $c=New-Object Collections.ArrayList
  for($i=0;$i -lt $pts.Length;$i++){
    if(($types[$i] -band 7) -eq 0){ $c=New-Object Collections.ArrayList }
    [void]$c.Add(@([math]::Round($pts[$i].X,2),[math]::Round(-$pts[$i].Y,2)))
    if($types[$i] -band 128){ [void]$contours.Add($c.ToArray()) }
  }
  return ,$contours.ToArray()
}
$script=(Resolve-Path "Saved\Front\Lobster-Regular.ttf").Path
$block="D:\Games\UE_5.9\Engine\Content\Slate\Fonts\Roboto-Black.ttf"
$out.Pinecrest=Glyphs $script "Pinecrest"
$out.MOTEL=Glyphs $block "MOTEL"
$out.OFFICE=Glyphs $block "OFFICE"
$out.VACANCY=Glyphs $block "VACANCY"
ConvertTo-Json $out -Depth 6 -Compress | Set-Content -Encoding ascii Tools\PinecrestSignGlyphs.json
foreach($k in $out.Keys){ "$k $($out[$k].Length)" }
# Occlusion, roughness and (zero) metallic packed into one linear texture per scan.
$fmt=[Drawing.Imaging.PixelFormat]::Format24bppRgb
foreach($scan in @(@('Gravel Ground-c19d425f','Gravel_Ground_vi0maebg'),
                   @('Wood Roof Shingles-b629335f','Wood_Roof_Shingles_tmllfixn'),
                   @('Pink Brick Wall-d589ca39','Pink_Brick_Wall_ugfnch2lw'),
                   @('Asphalt Road-fc52e5d3','Asphalt_Road_tiggcjdo'),
                   @('Concrete Sidewalk-c6ceb7d9','Concrete_Sidewalk_uhrofcig'))){
  $name=$scan[1]
  $dir=(Get-ChildItem "$env:LOCALAPPDATA\com.epicgames.eglv2\FabLibrary\$($scan[0])" -Directory -Filter '*_2k').FullName
  $ao=New-Object Drawing.Bitmap "$dir\${name}_2K_AO.jpg"; $r=New-Object Drawing.Bitmap "$dir\${name}_2K_Roughness.jpg"
  $w=$ao.Width;$h=$ao.Height; $rect=New-Object Drawing.Rectangle 0,0,$w,$h
  $a=$ao.LockBits($rect,'ReadOnly',$fmt); $b=$r.LockBits($rect,'ReadOnly',$fmt)
  $orm=New-Object Drawing.Bitmap $w,$h,$fmt; $c=$orm.LockBits($rect,'WriteOnly',$fmt)
  $n=$a.Stride*$h; $x=New-Object byte[] $n; $y=New-Object byte[] $n; $z=New-Object byte[] $n
  [Runtime.InteropServices.Marshal]::Copy($a.Scan0,$x,0,$n); [Runtime.InteropServices.Marshal]::Copy($b.Scan0,$y,0,$n)
  for($i=0;$i -lt $n-2;$i+=3){ $z[$i+2]=$x[$i]; $z[$i+1]=$y[$i] }
  [Runtime.InteropServices.Marshal]::Copy($z,0,$c.Scan0,$n); $orm.UnlockBits($c); $ao.UnlockBits($a); $r.UnlockBits($b)
  $orm.Save("$PWD\Saved\Front\${name}_2K_ORM.png",[Drawing.Imaging.ImageFormat]::Png); "orm $name $w"
}
