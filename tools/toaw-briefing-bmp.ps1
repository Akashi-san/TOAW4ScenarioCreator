param(
    [Parameter(Mandatory)][string]$Source,
    [Parameter(Mandatory)][string]$Output,
    [ValidateRange(0,254)][int]$Black = 0,
    [ValidateRange(1,255)][int]$White = 255,
    [ValidateRange(0,65535)][int]$CropTop = 0,
    [ValidateSet('Left','Center','Right')][string]$HorizontalAnchor = 'Center'
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
if ($White -le $Black) {throw 'White must exceed Black'}
$target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Output)
if ([IO.Path]::GetExtension($target) -ine '.bmp') {throw 'Use a .bmp output'}
$w=295
$h=298
$src=[Drawing.Bitmap]::FromFile((Resolve-Path -LiteralPath $Source).Path)
$fit=[Drawing.Bitmap]::new($w,$h)
$format=[Drawing.Imaging.PixelFormat]::Format8bppIndexed
$bmp=[Drawing.Bitmap]::new($w,$h,$format)
try {
    $g=[Drawing.Graphics]::FromImage($fit)
    try {
        $g.InterpolationMode=[Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $g.PixelOffsetMode=[Drawing.Drawing2D.PixelOffsetMode]::HighQuality
        if ($CropTop -ge $src.Height) {throw 'CropTop exceeds source bounds'}
        $k=[Math]::Max($w/$src.Width,$h/($src.Height-$CropTop))
        $dw=[Math]::Ceiling($src.Width*$k)
        $dh=[Math]::Ceiling($src.Height*$k)
        # Choose which edge stays visible for off-centre subjects and photo credits.
        $offset = switch ($HorizontalAnchor) {
            'Left' { 0 }
            'Right' { $w-$dw }
            'Center' { [int](($w-$dw)/2) }
        }
        $g.DrawImage($src,[int]$offset,[int](($h-$dh-$CropTop*$k)/2),[int]$dw,[int]$dh)
    } finally {$g.Dispose()}
    # The supplied template is #333A2A at the midpoint of the dark olive ramp.
    $pal=$bmp.Palette
    for ($j=0;$j -lt 256;$j++) {
        $gain=$j/128.0
        $pal.Entries[$j]=[Drawing.Color]::FromArgb([int](51*$gain),[int](58*$gain),[int](42*$gain))
    }
    $bmp.Palette=$pal
    $bits=$bmp.LockBits([Drawing.Rectangle]::new(0,0,$w,$h),[Drawing.Imaging.ImageLockMode]::WriteOnly,$format)
    try {
        $buf=[byte[]]::new($bits.Stride*$h)
        for($y=0;$y -lt $h;$y++){
            for($x=0;$x -lt $w;$x++){
                $p=$fit.GetPixel($x,$y)
                $luma=(0.299*$p.R + 0.587*$p.G + 0.114*$p.B)
                $buf[$y*$bits.Stride+$x]=[byte][Math]::Max(0.0,[Math]::Min(255.0,255.0*($luma-$Black)/($White-$Black)))
            }
        }
        [Runtime.InteropServices.Marshal]::Copy($buf,0,$bits.Scan0,$buf.Length)
    } finally {$bmp.UnlockBits($bits)}
    $stream=[IO.File]::Open($target,[IO.FileMode]::CreateNew)
    try {$bmp.Save($stream,[Drawing.Imaging.ImageFormat]::Bmp)} finally {$stream.Dispose()}
} finally {$src.Dispose();$fit.Dispose();$bmp.Dispose()}
