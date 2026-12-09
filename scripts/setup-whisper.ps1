$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $PSScriptRoot
$voiceRoot = Join-Path $projectRoot '.local/whisper.cpp'
$releasePath = Join-Path $voiceRoot 'b5907'
$archive = Join-Path $voiceRoot 'whisper-bin-x64-b5907.zip'
$modelsPath = Join-Path $projectRoot '.local/models'
$model = Join-Path $modelsPath 'ggml-base.bin'

function Save-VerifiedArtifact {
    param([string]$Url, [string]$Path, [string]$Sha256)
    if (Test-Path -LiteralPath $Path -PathType Leaf) {
        if ((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -ne $Sha256) {
            throw "The existing artifact has an unexpected checksum: $Path"
        }
        return
    }
    $partial = "$Path.partial"
    curl.exe --fail --location --silent --show-error --retry 2 --connect-timeout 20 --max-time 600 `
        --proto '=https' --proto-redir '=https' --output $partial -- $Url
    if ($LASTEXITCODE -ne 0) {
        throw "Could not download $(Split-Path -Leaf $Path)."
    }
    if ((Get-FileHash -LiteralPath $partial -Algorithm SHA256).Hash -ne $Sha256) {
        throw "The downloaded artifact has an unexpected checksum: $partial"
    }
    Move-Item -LiteralPath $partial -Destination $Path
}

New-Item -ItemType Directory -Path $voiceRoot, $modelsPath -Force | Out-Null
Save-VerifiedArtifact `
    -Url 'https://github.com/ggml-org/whisper.cpp/releases/download/b5907/whisper-bin-x64.zip' `
    -Path $archive -Sha256 'ecca07b277d943e9b9f4712856a144b857271a6b333104e511e1988e80db582b'
Save-VerifiedArtifact `
    -Url 'https://huggingface.co/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-base.bin' `
    -Path $model -Sha256 '60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe'

$engine = Join-Path $releasePath 'Release/whisper-cli.exe'
$marker = Join-Path $releasePath '.prepared'
if (-not (Test-Path -LiteralPath $engine -PathType Leaf) -or -not (Test-Path -LiteralPath $marker -PathType Leaf)) {
    Expand-Archive -LiteralPath $archive -DestinationPath $releasePath -Force
    if (-not (Test-Path -LiteralPath $engine -PathType Leaf)) {
        throw 'The verified x64 archive did not contain Release/whisper-cli.exe.'
    }
    New-Item -ItemType File -Path $marker -Force | Out-Null
}
Write-Output 'Verified and prepared whisper.cpp b5907 and Whisper base multilingual.'
