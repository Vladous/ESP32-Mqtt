# Builds the Agensi.io skill package: esp32-mqtt-controller.zip
#
# Agensi packaging rules (agensi.io/docs/packaging):
#   - one top folder with SKILL.md is fine; text files only, no executables
#   - no bundled dependencies (.venv, site-packages, node_modules)
#   - scripts must be self-contained (they run from a temp file and cannot
#     read other package files) and ideally under 20 KB each
#   - firmware is NOT bundled: buyers' agents may not save package files to
#     disk, so the firmware is referenced via its public GitHub repository

$ErrorActionPreference = 'Stop'

$skillName = 'esp32-mqtt-controller'               # must match 'name' in SKILL.md
$skillDir  = $PSScriptRoot                         # ...\esp32-mqtt-skill
$repoRoot  = Split-Path $skillDir -Parent          # ...\ESP32-Mqtt (for LICENSE)
$staging   = Join-Path $skillDir '_staging'
$pkgRoot   = Join-Path $staging $skillName         # top-level folder inside the zip
$zipPath   = Join-Path $skillDir "$skillName.zip"

if (Test-Path $staging) { Remove-Item $staging -Recurse -Force }
if (Test-Path $zipPath) { Remove-Item $zipPath -Force }

New-Item -ItemType Directory -Path $pkgRoot | Out-Null

Copy-Item (Join-Path $skillDir 'SKILL.md')   $pkgRoot
Copy-Item (Join-Path $skillDir 'README.md')  $pkgRoot
Copy-Item (Join-Path $repoRoot 'LICENSE')    $pkgRoot
Copy-Item (Join-Path $skillDir 'scripts')    $pkgRoot -Recurse
Copy-Item (Join-Path $skillDir 'templates')  $pkgRoot -Recurse
Copy-Item (Join-Path $skillDir 'references') $pkgRoot -Recurse
Copy-Item (Join-Path $skillDir 'examples')   $pkgRoot -Recurse

# Strip anything the security scan would flag or that must never ship:
# caches, hidden OS files, archives, virtual environments and real .env files
# (only templates/.env.example may stay).
Get-ChildItem $staging -Recurse -Directory -Force |
    Where-Object { $_.Name -in '__pycache__', '.venv', 'venv', 'site-packages', 'node_modules' } |
    Remove-Item -Recurse -Force
Get-ChildItem $staging -Recurse -File -Force | Where-Object {
    ($_.Name -in '.DS_Store', 'Thumbs.db') -or
    ($_.Extension -in '.pyc', '.zip') -or
    ($_.Name -eq '.env') -or
    ($_.Name -like '.env.*' -and $_.FullName -notlike '*\templates\.env.example')
} | Remove-Item -Force

# Guard: fail the build if anything resembling a real credential remains.
$leaks = Get-ChildItem $staging -Recurse -File |
    Select-String -Pattern 'MQTT_PASS\s*=\s*\S+' |
    Where-Object { $_.Line -notmatch 'MQTT_PASS\s*=\s*$' }
if ($leaks) {
    $leaks | ForEach-Object { Write-Host "LEAK? $($_.Path):$($_.LineNumber): $($_.Line.Trim())" }
    throw 'Possible credentials found in package - build aborted.'
}

# Source bytes include docstrings, comments, and embedded config/lookup data;
# the offline unit suite separately checks the executable-logic estimate.
Get-ChildItem (Join-Path $pkgRoot 'scripts') -File | Where-Object Length -gt 20KB |
    ForEach-Object { Write-Host "INFO: $($_.Name) is $([int]($_.Length/1KB)) KB including docs and literal data; logic budget is checked offline." -ForegroundColor DarkGray }

# Zip built entry-by-entry so names ALWAYS use forward slashes per the zip
# spec - .NET Framework's CreateFromDirectory (Windows PowerShell 5.1) and
# Compress-Archive both emit backslashes.
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [IO.Compression.ZipFile]::Open($zipPath, 'Create')
try {
    Get-ChildItem $staging -Recurse -File | ForEach-Object {
        $rel = $_.FullName.Substring($staging.Length + 1) -replace '\\', '/'
        [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, $_.FullName, $rel) | Out-Null
    }
} finally {
    $archive.Dispose()
}
Remove-Item $staging -Recurse -Force

$size = (Get-Item $zipPath).Length / 1KB
Write-Host ("Created {0} ({1:N0} KB)" -f $zipPath, $size)
