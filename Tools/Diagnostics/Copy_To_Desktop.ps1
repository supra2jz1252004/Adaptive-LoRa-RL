# Optional portable copy into a NEW Desktop folder; never replace an existing project.
# Rebuild each local .venv with Setup_Environment.ps1 at the destination.
$ErrorActionPreference = 'Stop'
$portableSource = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
$portableDesktop = [Environment]::GetFolderPath('Desktop')
if ([string]::IsNullOrWhiteSpace($portableDesktop)) { throw 'Windows Desktop cannot be resolved.' }
$portableTarget = Join-Path $portableDesktop 'Adaptive-LoRa-Project'
$portableVersion = 2
while (Test-Path -LiteralPath $portableTarget) {
    $portableTarget = Join-Path $portableDesktop ("Adaptive-LoRa-Project-v" + $portableVersion)
    $portableVersion++
}
New-Item -ItemType Directory -Path $portableTarget -ErrorAction Stop | Out-Null
function Copy-PortableTree([string]$Source, [string]$Destination) {
    foreach ($portableItem in Get-ChildItem -LiteralPath $Source -Force) {
        if ($portableItem.Name -in @('.venv', 'venv', '.git', '__pycache__')) { continue }
        if ($portableItem.Extension -in @('.pyc', '.pyo')) { continue }
        $portableNewPath = Join-Path $Destination $portableItem.Name
        if ($portableItem.PSIsContainer) {
            if ($portableItem.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Refusing to traverse a linked directory.' }
            New-Item -ItemType Directory -Path $portableNewPath -ErrorAction Stop | Out-Null
            Copy-PortableTree $portableItem.FullName $portableNewPath
        } else {
            Copy-Item -LiteralPath $portableItem.FullName -Destination $portableNewPath -ErrorAction Stop
            if ((Get-FileHash -LiteralPath $portableItem.FullName).Hash -ne (Get-FileHash -LiteralPath $portableNewPath).Hash) {
                throw ('Copy verification failed: ' + $portableItem.FullName)
            }
        }
    }
}
Copy-PortableTree $portableSource $portableTarget
$portableReceipt = [ordered]@{
    source = $portableSource
    destination = $portableTarget
    copied_utc = [DateTime]::UtcNow.ToString('o')
    file_hashes_verified = $true
    environment_copied = $false
    next_step = 'Run Setup_Environment.ps1 in this new copy. Initial phase delivery records remain historical.'
}
$portableReceipt | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $portableTarget 'Documentation\Portable_Copy_Record.json') -Encoding utf8
Write-Output ('Portable copy verified at ' + $portableTarget)
