param([switch]$IncludeEmbeddings)

$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $PSScriptRoot
$localRoot = Join-Path $projectRoot '.local'
$engineRoot = Join-Path $localRoot 'llama.cpp'
$enginePath = Join-Path $engineRoot 'b13045'
$engineArchive = Join-Path $engineRoot 'llama-b13045-bin-win-cpu-x64.zip'
$modelsPath = Join-Path $localRoot 'models'
$modelPath = Join-Path $modelsPath 'qwen2.5-1.5b-instruct-q4_k_m.gguf'

function Save-VerifiedDownload {
    param([string]$Url, [string]$Path, [string]$Sha256)

    if (Test-Path -LiteralPath $Path -PathType Leaf) {
        if ((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -ne $Sha256) {
            throw "The existing file has an unexpected checksum: $Path"
        }
        return
    }

    $partialPath = "$Path.partial"
    Write-Host "Downloading $(Split-Path -Leaf $Path)..."
    curl.exe --fail --location --progress-bar --retry 2 --connect-timeout 20 --max-time 600 `
        --proto '=https' --proto-redir '=https' --output $partialPath -- $Url
    if ($LASTEXITCODE -ne 0) { throw "Download failed with curl exit code $LASTEXITCODE." }
    if ((Get-FileHash -LiteralPath $partialPath -Algorithm SHA256).Hash -ne $Sha256) {
        throw "The downloaded file has an unexpected checksum: $partialPath"
    }
    Move-Item -LiteralPath $partialPath -Destination $Path
}

New-Item -ItemType Directory -Path $engineRoot, $modelsPath -Force | Out-Null
Save-VerifiedDownload `
    -Url 'https://github.com/ggml-org/llama.cpp/releases/download/b13045/llama-b13045-bin-win-cpu-x64.zip' `
    -Path $engineArchive `
    -Sha256 '02c73a47eb518f9ccb4b1f6bff6e37114da92013d7397df17fc2ab4c9b5145b6'
Save-VerifiedDownload `
    -Url 'https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf' `
    -Path $modelPath `
    -Sha256 '6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e'

$serverPath = Join-Path $enginePath 'llama-server.exe'
$completionPath = Join-Path $enginePath 'llama-completion.exe'
$tokenizerPath = Join-Path $enginePath 'llama-tokenize.exe'
$installationMarker = Join-Path $enginePath '.prepared'
if (-not (Test-Path -LiteralPath $installationMarker -PathType Leaf) -or
    -not (Test-Path -LiteralPath $serverPath -PathType Leaf) -or
    -not (Test-Path -LiteralPath $completionPath -PathType Leaf) -or
    -not (Test-Path -LiteralPath $tokenizerPath -PathType Leaf)) {
    Expand-Archive -LiteralPath $engineArchive -DestinationPath $enginePath -Force
    if (-not (Test-Path -LiteralPath $serverPath -PathType Leaf) -or
        -not (Test-Path -LiteralPath $completionPath -PathType Leaf) -or
        -not (Test-Path -LiteralPath $tokenizerPath -PathType Leaf)) {
        throw 'The CPU archive did not contain the required server, completion, and tokenizer executables.'
    }
    New-Item -ItemType File -Path $installationMarker -Force | Out-Null
}
Write-Output 'Verified and prepared llama.cpp b13045 and Qwen2.5-1.5B-Instruct Q4_K_M.'
if ($IncludeEmbeddings) {
    Save-VerifiedDownload `
        -Url 'https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF/resolve/main/Qwen3-Embedding-0.6B-Q8_0.gguf' `
        -Path (Join-Path $modelsPath 'Qwen3-Embedding-0.6B-Q8_0.gguf') `
        -Sha256 '06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439'
    Write-Output 'Verified and prepared Qwen3-Embedding-0.6B Q8_0.'
}
