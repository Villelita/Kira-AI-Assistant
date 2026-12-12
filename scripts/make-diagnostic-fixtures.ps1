param(
    [string]$OutputDirectory = (Join-Path $PSScriptRoot '..\.local\engine-diagnostics')
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Speech
$destination = (New-Item -Path $OutputDirectory -ItemType Directory -Force).FullName
$phrase = 'Local test passed.'

$synth = [System.Speech.Synthesis.SpeechSynthesizer]::new()
try {
    $voice = $synth.GetInstalledVoices() | Where-Object {
        $_.Enabled -and $_.VoiceInfo.Culture.Name -eq 'en-US'
    } | Select-Object -First 1
    if (-not $voice) { throw 'An English (US) Windows speech voice is required.' }
    $synth.SelectVoice($voice.VoiceInfo.Name)
    $audio = [System.Speech.AudioFormat.SpeechAudioFormatInfo]::new(16000, 'Sixteen', 'Mono')
    $synth.SetOutputToWaveFile((Join-Path $destination 'speech.wav'), $audio)
    $synth.Speak($phrase)
    $synth.SetOutputToNull()
    Write-Output "Speech fixture voice: $($voice.VoiceInfo.Name)"
} finally {
    $synth.Dispose()
}

$bitmap = [System.Drawing.Bitmap]::new(420, 100)
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
$font = [System.Drawing.Font]::new('Segoe UI', 36, 'Regular', 'Pixel')
try {
    $graphics.Clear([System.Drawing.Color]::White)
    $graphics.DrawString($phrase, $font, [System.Drawing.Brushes]::Black, 16, 20)
    $bitmap.Save((Join-Path $destination 'notice.png'), [System.Drawing.Imaging.ImageFormat]::Png)
} finally {
    $font.Dispose()
    $graphics.Dispose()
    $bitmap.Dispose()
}
