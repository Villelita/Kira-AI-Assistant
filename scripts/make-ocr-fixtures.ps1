param([string]$OutputDirectory = (Join-Path (Split-Path -Parent $PSScriptRoot) '.local/ocr-eval'))

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$null = New-Item -ItemType Directory -Path $OutputDirectory -Force
$format = [System.Drawing.Imaging.PixelFormat]::Format24bppRgb

function New-TextBitmap([string]$Text, [int]$Width, [int]$Height) {
    $canvas = [System.Drawing.Bitmap]::new($Width, $Height, $format)
    $graphics = [System.Drawing.Graphics]::FromImage($canvas)
    $font = [System.Drawing.Font]::new('Segoe UI', 34, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
    try {
        $graphics.Clear([System.Drawing.Color]::White)
        $graphics.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
        $graphics.DrawString($Text, $font, [System.Drawing.Brushes]::Black, 38, 29)
    } finally {
        $font.Dispose()
        $graphics.Dispose()
    }
    return $canvas
}

$spanish = "Confirmación de reunión`nMartes 17 de marzo, 09:30`nSala 12. Llevar identificación."
$english = "Service notice`nYour appointment is on Tuesday at 9:30 AM.`nPlease bring a photo ID."
$clean = New-TextBitmap $spanish 1120 228
$englishImage = New-TextBitmap $english 1120 228
$blank = New-TextBitmap '' 790 190
$large = New-TextBitmap 'Oversized fixture' 4097 120
$reduced = [System.Drawing.Bitmap]::new($clean, 224, 46)
$blurred = [System.Drawing.Bitmap]::new($reduced, 1120, 228)
try {
    $clean.Save((Join-Path $OutputDirectory 'spanish.png'), [System.Drawing.Imaging.ImageFormat]::Png)
    $englishImage.Save((Join-Path $OutputDirectory 'english.jpg'), [System.Drawing.Imaging.ImageFormat]::Jpeg)
    $blurred.Save((Join-Path $OutputDirectory 'blurred.png'), [System.Drawing.Imaging.ImageFormat]::Png)
    $blank.Save((Join-Path $OutputDirectory 'blank.png'), [System.Drawing.Imaging.ImageFormat]::Png)
    $large.Save((Join-Path $OutputDirectory 'oversized.png'), [System.Drawing.Imaging.ImageFormat]::Png)
    [System.IO.File]::WriteAllBytes((Join-Path $OutputDirectory 'corrupt.png'), [byte[]]@(137,80,78,71,13,10,26,10,0))
} finally {
    foreach ($bitmap in @($clean, $englishImage, $blank, $large, $reduced, $blurred)) { $bitmap.Dispose() }
}

@(
    @{file='spanish.png'; language='es'; mime='image/png'; text=$spanish},
    @{file='english.jpg'; language='en'; mime='image/jpeg'; text=$english},
    @{file='blurred.png'; language='es'; mime='image/png'; text=$spanish},
    @{file='blank.png'; language='es'; mime='image/png'; error='imageNoText'},
    @{file='oversized.png'; language='en'; mime='image/png'; error='imageDimensions'},
    @{file='corrupt.png'; language='en'; mime='image/png'; error='imageInvalid'}
) | ConvertTo-Json | Set-Content -Encoding utf8 (Join-Path $OutputDirectory 'manifest.json')
