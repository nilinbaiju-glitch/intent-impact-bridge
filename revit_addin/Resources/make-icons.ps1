# Draws the 8 ribbon icons (4 buttons at 16 and 32 px) as PNG files in this folder.
# Each icon is drawn on a 32-unit grid and scaled, so both sizes come from the same shapes.
# Coloured tiles with white symbols read well on both the light and dark Revit themes.
# Usage: .\make-icons.ps1   (then rebuild the add-in; the PNGs are embedded in the DLL)
Add-Type -AssemblyName System.Drawing
$ErrorActionPreference = 'Stop'

function New-Tile($g, [string]$hex) {
    $fill = [System.Drawing.ColorTranslator]::FromHtml($hex)
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    $r = 6; $x = 2; $y = 2; $w = 28; $h = 28
    $path.AddArc($x, $y, $r * 2, $r * 2, 180, 90)
    $path.AddArc($x + $w - $r * 2, $y, $r * 2, $r * 2, 270, 90)
    $path.AddArc($x + $w - $r * 2, $y + $h - $r * 2, $r * 2, $r * 2, 0, 90)
    $path.AddArc($x, $y + $h - $r * 2, $r * 2, $r * 2, 90, 90)
    $path.CloseFigure()
    $g.FillPath((New-Object System.Drawing.SolidBrush $fill), $path)
    $edge = [System.Drawing.Color]::FromArgb(140, 0, 0, 0)   # dark rim keeps the tile edge visible on light themes
    $g.DrawPath((New-Object System.Drawing.Pen $edge, 1.5), $path)
}

function Pts([float[]]$xy) {
    $list = New-Object 'System.Collections.Generic.List[System.Drawing.PointF]'
    for ($i = 0; $i -lt $xy.Length; $i += 2) { $list.Add((New-Object System.Drawing.PointF $xy[$i], $xy[$i + 1])) }
    return $list.ToArray()
}

$white = [System.Drawing.Brushes]::White
$icons = @{
    launch   = { param($g) New-Tile $g '#2E9E5B'; $g.FillPolygon($white, (Pts @(12, 8, 12, 24, 24, 16))) }
    baseline = { param($g) New-Tile $g '#2F6FDE'
                 $g.FillRectangle($white, 14, 6, 4, 10)
                 $g.FillPolygon($white, (Pts @(9, 14, 23, 14, 16, 21)))
                 $g.FillRectangle($white, 8, 23, 16, 3) }
    stop     = { param($g) New-Tile $g '#C9661E'; $g.FillRectangle($white, 10, 9, 4, 14); $g.FillRectangle($white, 18, 9, 4, 14) }
    scope    = { param($g) New-Tile $g '#7650C8'
                 $pen = New-Object System.Drawing.Pen ([System.Drawing.Color]::White), 2
                 $pen.DashPattern = @(2, 1.5)
                 $g.DrawRectangle($pen, 9, 9, 14, 14)
                 foreach ($c in @(@(7, 7), @(21, 7), @(7, 21), @(21, 21))) { $g.FillRectangle($white, $c[0], $c[1], 4, 4) } }
}

foreach ($name in $icons.Keys) {
    foreach ($size in 16, 32) {
        $bmp = New-Object System.Drawing.Bitmap $size, $size
        $g = [System.Drawing.Graphics]::FromImage($bmp)
        $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
        $g.ScaleTransform($size / 32, $size / 32)
        & $icons[$name] $g
        $out = Join-Path $PSScriptRoot ("{0}_{1}.png" -f $name, $size)
        $bmp.Save($out, [System.Drawing.Imaging.ImageFormat]::Png)
        $g.Dispose(); $bmp.Dispose()
        Write-Host "Wrote $out"
    }
}
