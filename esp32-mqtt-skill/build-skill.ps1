# Builds the Agensi.io skill package: esp32-mqtt-controller.zip
#
# Agensi zip structure requirement (see agensi.io/learn/skill-md-creator-checklist):
#   - ONE top-level folder named after the skill, with SKILL.md at the root of
#     that folder (NOT at the zip root, NOT double-nested)
#   - text files only, no __pycache__/.DS_Store/Thumbs.db, no binaries
#
# Firmware sources are copied from the repository root into firmware/.

$ErrorActionPreference = 'Stop'

$skillName = 'esp32-mqtt-controller'               # must match 'name' in SKILL.md
$skillDir  = $PSScriptRoot                         # ...\esp32-mqtt-skill
$repoRoot  = Split-Path $skillDir -Parent          # ...\ESP32-Mqtt
$staging   = Join-Path $skillDir '_staging'
$pkgRoot   = Join-Path $staging $skillName         # top-level folder inside the zip
$zipPath   = Join-Path $skillDir "$skillName.zip"

if (Test-Path $staging) { Remove-Item $staging -Recurse -Force }
if (Test-Path $zipPath) { Remove-Item $zipPath -Force }

New-Item -ItemType Directory -Path $pkgRoot, (Join-Path $pkgRoot 'firmware') | Out-Null

# Skill files
Copy-Item (Join-Path $skillDir 'SKILL.md')   $pkgRoot
Copy-Item (Join-Path $skillDir 'README.md')  $pkgRoot
Copy-Item (Join-Path $skillDir 'scripts')    $pkgRoot -Recurse
Copy-Item (Join-Path $skillDir 'templates')  $pkgRoot -Recurse
Copy-Item (Join-Path $skillDir 'references') $pkgRoot -Recurse
Copy-Item (Join-Path $skillDir 'examples')   $pkgRoot -Recurse

# Firmware sources from the repository root
$firmwareFiles = @('*.ino', '*.cpp', '*.h') | ForEach-Object {
    Get-ChildItem -Path $repoRoot -Filter $_ -File
}
$firmwareDocs = @('README.md', 'README.en.md', 'Parts-List.md', 'MODULE_VERSION_HISTORY.md') |
    ForEach-Object { Join-Path $repoRoot $_ } | Where-Object { Test-Path $_ }

$firmwareFiles | Copy-Item -Destination (Join-Path $pkgRoot 'firmware')
$firmwareDocs  | Copy-Item -Destination (Join-Path $pkgRoot 'firmware')

# Strip caches and hidden OS files the security scan would flag
Get-ChildItem $staging -Recurse -Directory -Filter '__pycache__' | Remove-Item -Recurse -Force
Get-ChildItem $staging -Recurse -File -Force |
    Where-Object { $_.Name -in '.DS_Store', 'Thumbs.db' -or $_.Extension -in '.pyc', '.zip' } |
    Remove-Item -Force

# Zip with the skill folder as the single top-level entry
Compress-Archive -Path $pkgRoot -DestinationPath $zipPath
Remove-Item $staging -Recurse -Force

$size = (Get-Item $zipPath).Length / 1MB
Write-Host ("Created {0} ({1:N2} MB)" -f $zipPath, $size)
