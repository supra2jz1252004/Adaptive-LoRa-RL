param([string]$Python = 'C:\Python313\python.exe')
$ErrorActionPreference = 'Stop'
$foundationRoot = $PSScriptRoot
$foundationVenv = Join-Path $foundationRoot '.venv'
$foundationInterpreter = Join-Path $foundationVenv 'Scripts\python.exe'
if (-not (Test-Path -LiteralPath $foundationVenv)) {
    & $Python -c "import sys; assert sys.version_info >= (3, 13), 'Python 3.13+ required'"
    if ($LASTEXITCODE -ne 0) { throw 'Compatible base Python unavailable.' }
    & $Python -m venv $foundationVenv
    if ($LASTEXITCODE -ne 0) { throw 'Virtual environment creation failed.' }
}
if (-not (Test-Path -LiteralPath $foundationInterpreter)) { throw 'Existing .venv is incomplete; it was not overwritten.' }
& $foundationInterpreter -c "import sys; assert sys.prefix != sys.base_prefix and sys.version_info >= (3,13), 'Isolated Python 3.13+ required'"
if ($LASTEXITCODE -ne 0) { throw 'Existing environment is incompatible.' }
if (-not (Select-String -LiteralPath (Join-Path $foundationVenv 'pyvenv.cfg') -Pattern '^include-system-site-packages = false$' -Quiet)) { throw 'System site packages must be disabled.' }
& $foundationInterpreter -m pip install --disable-pip-version-check --no-index --find-links (Join-Path $foundationRoot 'Tools\Dependencies') --require-hashes -r (Join-Path $foundationRoot 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Pinned dependency installation failed.' }
& $foundationInterpreter -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed.' }
Write-Output ('Isolated environment ready: ' + $foundationInterpreter)
