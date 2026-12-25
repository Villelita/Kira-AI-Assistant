param(
    [string]$Destination = (Join-Path $PSScriptRoot "../.local/power-bi")
)

$ErrorActionPreference = "Stop"
$template = Join-Path $PSScriptRoot "../reports/power-bi"
$destinationPath = [IO.Path]::GetFullPath($Destination)
$snapshot = Join-Path $destinationPath "kira-simulated-calls.csv"
$project = Join-Path $destinationPath "KiraCalls.pbip"
$modelPath = "KiraCalls.SemanticModel/model.bim"

if (Test-Path -LiteralPath $project) {
    Write-Output "Existing Power BI project preserved at $project"
    return
}

$model = Get-Content -LiteralPath (Join-Path $template $modelPath) -Raw -Encoding UTF8 | ConvertFrom-Json
$parameter = $model.model.expressions | Where-Object name -eq "SnapshotPath"
if (-not $parameter) { throw "The report template has no SnapshotPath parameter." }
$escaped = $snapshot.Replace("#(", "#(#)(").Replace('"', '""')
$parameter.expression = '"' + $escaped + '" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=false]'

New-Item -ItemType Directory -Path $destinationPath -Force | Out-Null
foreach ($folder in @("KiraCalls.Report", "KiraCalls.SemanticModel")) {
    if (Test-Path -LiteralPath (Join-Path $destinationPath $folder)) {
        throw "The destination contains an existing Power BI folder. Choose an empty destination."
    }
}
$reportFolder = Join-Path $template "KiraCalls.Report"
foreach ($file in Get-ChildItem -LiteralPath $reportFolder -File -Recurse) {
    if ($file.Extension -notin ".json", ".pbir" -or $file.FullName -match '[\\/]\.pbi[\\/]') { continue }
    $relative = [IO.Path]::GetRelativePath($template, $file.FullName)
    $target = Join-Path $destinationPath $relative
    New-Item -ItemType Directory -Path (Split-Path $target) -Force | Out-Null
    Copy-Item -LiteralPath $file.FullName -Destination $target
}
New-Item -ItemType Directory -Path (Join-Path $destinationPath "KiraCalls.SemanticModel") | Out-Null
Copy-Item -LiteralPath (Join-Path $template "KiraCalls.SemanticModel/definition.pbism") -Destination (Join-Path $destinationPath "KiraCalls.SemanticModel")
$json = $model | ConvertTo-Json -Depth 50
[IO.File]::WriteAllText((Join-Path $destinationPath $modelPath), $json, [Text.UTF8Encoding]::new($false))
Copy-Item -LiteralPath (Join-Path $template "KiraCalls.pbip") -Destination $project
Write-Output "Power BI project prepared at $project"
Write-Output "Place the exported CSV at $snapshot and refresh the project in Power BI Desktop."
