$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::InputEncoding = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)

try {
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime] | Out-Null
    [Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType=WindowsRuntime] | Out-Null
    [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType=WindowsRuntime] | Out-Null
    [Windows.Graphics.Imaging.SoftwareBitmap, Windows.Foundation, ContentType=WindowsRuntime] | Out-Null
    [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime] | Out-Null
    [Windows.Media.Ocr.OcrResult, Windows.Foundation, ContentType=WindowsRuntime] | Out-Null
    [Windows.Globalization.Language, Windows.Foundation, ContentType=WindowsRuntime] | Out-Null
    $asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq 'AsTask' -and $_.IsGenericMethodDefinition -and
        $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
    } | Select-Object -First 1
    $request = ConvertFrom-Json -InputObject ([Console]::In.ReadToEnd())
    $recognizer = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new($request.language))
    if ($null -eq $recognizer) { exit 3 }
} catch { exit 3 }

function Wait-WindowsOperation($operation, [Type]$resultType) {
    $task = $asTask.MakeGenericMethod($resultType).Invoke($null, @($operation))
    return $task.GetAwaiter().GetResult()
}

$source = $null
$bitmap = $null
try {
    $file = Wait-WindowsOperation ([Windows.Storage.StorageFile]::GetFileFromPathAsync($request.path)) ([Windows.Storage.StorageFile])
    $source = Wait-WindowsOperation ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $decoderId = if ($request.format -eq 'png') { [Windows.Graphics.Imaging.BitmapDecoder]::PngDecoderId }
        else { [Windows.Graphics.Imaging.BitmapDecoder]::JpegDecoderId }
    $decoder = Wait-WindowsOperation ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($decoderId, $source)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $side = [Math]::Min([long]$request.max_side, [long][Windows.Media.Ocr.OcrEngine]::MaxImageDimension)
    $width = [long]$decoder.PixelWidth
    $height = [long]$decoder.PixelHeight
    if ($width -lt 1 -or $height -lt 1) { exit 2 }
    if ($width -gt $side -or $height -gt $side -or $width * $height -gt $request.max_pixels) { exit 4 }
    $decode = $decoder.GetSoftwareBitmapAsync(
        [Windows.Graphics.Imaging.BitmapPixelFormat]::Bgra8,
        [Windows.Graphics.Imaging.BitmapAlphaMode]::Ignore
    )
    $bitmap = Wait-WindowsOperation $decode ([Windows.Graphics.Imaging.SoftwareBitmap])
} catch { exit 2 }

try {
    $result = Wait-WindowsOperation ($recognizer.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
    $lines = @($result.Lines | ForEach-Object { $_.Text })
    [Console]::WriteLine((ConvertTo-Json -InputObject @{text = ($lines -join "`n")} -Compress))
} catch { exit 5 }
finally {
    if ($null -ne $bitmap) { $bitmap.Dispose() }
    if ($null -ne $source) { $source.Dispose() }
}
