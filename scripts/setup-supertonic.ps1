$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $PSScriptRoot
$modelRoot = Join-Path $projectRoot '.local/models'
$release = 'sherpa-onnx-supertonic-3-tts-int8-2026-05-11'
$archive = Join-Path $modelRoot "$release.tar.bz2"
$unpacked = Join-Path $modelRoot $release
$digest = '82fa96f91c4ef8abaae3a14a3f4153facf88bed821d1f7331cec2700f432c427'
$files = @('duration_predictor.int8.onnx', 'text_encoder.int8.onnx', 'vector_estimator.int8.onnx',
    'vocoder.int8.onnx', 'tts.json', 'unicode_indexer.bin', 'voice.bin')

New-Item -ItemType Directory -Path $modelRoot -Force | Out-Null
if (-not (Test-Path -LiteralPath $archive -PathType Leaf)) {
    $partial = "$archive.partial"
    $uri = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/$release.tar.bz2"
    curl.exe --fail --location --silent --show-error --retry 2 --connect-timeout 20 --max-time 600 `
        --proto '=https' --proto-redir '=https' --output $partial -- $uri
    if ($LASTEXITCODE -ne 0) { throw 'The Supertonic 3 archive download failed.' }
    if ((Get-FileHash -LiteralPath $partial -Algorithm SHA256).Hash -ne $digest) {
        throw 'The downloaded Supertonic 3 archive has an unexpected checksum.'
    }
    Move-Item -LiteralPath $partial -Destination $archive
}
if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $digest) {
    throw 'The existing Supertonic 3 archive has an unexpected checksum.'
}

$missing = @($files | Where-Object { -not (Test-Path -LiteralPath (Join-Path $unpacked $_) -PathType Leaf) })
if ($missing.Count) {
    tar.exe -xjf $archive -C $modelRoot
    if ($LASTEXITCODE -ne 0) { throw 'Could not extract the verified Supertonic 3 archive.' }
    foreach ($file in $missing) {
        if (-not (Test-Path -LiteralPath (Join-Path $unpacked $file) -PathType Leaf)) {
            throw "The verified archive is missing $file."
        }
    }
}
Write-Output 'Verified and prepared the Supertonic 3 INT8 speech synthesis model.'
