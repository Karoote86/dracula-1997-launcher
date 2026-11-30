# Builds the download package DraculaLauncher-<version>.zip (the release asset players download):
# DraculaLauncher.exe + data\ + bundle\ + encoder\dracenc.exe + the docs. No game data.
# Usage: powershell -ExecutionPolicy Bypass -File tools\make_release.ps1 -Version 0.9-beta
param([string]$Version = "0.9-beta")
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
& (Join-Path $root "build.cmd")
if ($LASTEXITCODE -ne 0) { throw "launcher build failed" }
if (-not (Test-Path (Join-Path $root "encoder\dracenc.exe"))) { throw "encoder\dracenc.exe missing (encoder\build.cmd)" }
$stage = Join-Path ([IO.Path]::GetTempPath()) ("dracula_release_" + [Guid]::NewGuid().ToString("N"))
$top = Join-Path $stage "DraculaLauncher"
New-Item -ItemType Directory -Force (Join-Path $top "encoder") | Out-Null
Copy-Item (Join-Path $root "DraculaLauncher.exe") $top
Copy-Item (Join-Path $root "data") $top -Recurse
Copy-Item (Join-Path $root "bundle") $top -Recurse
Copy-Item (Join-Path $root "encoder\dracenc.exe") (Join-Path $top "encoder")
foreach ($f in "README.md", "CHANGES.md", "THIRD_PARTY.md", "LICENSE") { Copy-Item (Join-Path $root $f) $top }
$zip = Join-Path $root ("DraculaLauncher-" + $Version + ".zip")
if (Test-Path $zip) { Remove-Item $zip }
Compress-Archive -Path $top -DestinationPath $zip
Remove-Item $stage -Recurse -Force
Get-FileHash $zip -Algorithm SHA256 | ForEach-Object { "{0}  {1}" -f $_.Hash.ToLower(), (Split-Path $zip -Leaf) }
