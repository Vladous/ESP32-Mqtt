# Reproducible test suite for the esp32-mqtt-controller skill package.
# Not part of the ZIP. Requires: python with paho-mqtt installed.
#
# Usage:  .\tests\run-tests.ps1            (offline tests only)
#         .\tests\run-tests.ps1 -Online    (adds broker tests via public MQTT)
# Set MQTT_TEST_BROKER to override the default test.mosquitto.org endpoint.

param([switch]$Online)

$ErrorActionPreference = 'Stop'
$skillDir = Split-Path $PSScriptRoot -Parent
$mqttTestBroker = if ($env:MQTT_TEST_BROKER) { $env:MQTT_TEST_BROKER } else { 'test.mosquitto.org' }
$failures = 0

function Assert($name, [bool]$cond) {
    if ($cond) { Write-Host "PASS  $name" }
    else { Write-Host "FAIL  $name" -ForegroundColor Red; $script:failures++ }
}

# --- Build the zip and verify its contents -------------------------------
& (Join-Path $skillDir 'build-skill.ps1') | Out-Host
$zipPath = Join-Path $skillDir 'esp32-mqtt-controller.zip'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [IO.Compression.ZipFile]::OpenRead($zipPath)
$rawNames = $zip.Entries.FullName
$zip.Dispose()
# Separator check runs on RAW names; later checks may use either form.
Assert 'zip: forward slashes only' (-not ($rawNames | Where-Object { $_ -match '\\' }))
$names = $rawNames -replace '\\', '/'

Assert 'zip: SKILL.md inside top folder' ($names -contains 'esp32-mqtt-controller/SKILL.md')
Assert 'zip: LICENSE included'            ($names -contains 'esp32-mqtt-controller/LICENSE')
Assert 'zip: requirements.txt included'   ($names -contains 'esp32-mqtt-controller/scripts/requirements.txt')
Assert 'zip: no firmware bundled'         (-not ($names -like '*firmware*'))
Assert 'zip: no real .env'                (-not ($names | Where-Object { $_ -match '/\.env$' }))
Assert 'zip: no venv/pycache'             (-not ($names -match '\.venv|__pycache__|site-packages'))

# --- Extract to a temp dir and test the CLI ------------------------------
$t = Join-Path $env:TEMP "esp32-skill-selftest-$(Get-Random)"
Expand-Archive $zipPath $t
$script = Join-Path $t 'esp32-mqtt-controller\scripts\mqtt_control.py'
$cfg = Join-Path $t 'test.env'
$topic = "esp32mqtt-selftest-$(Get-Random)"

$unitOut = python (Join-Path $PSScriptRoot 'test_cli_unit.py') 2>&1 | Out-String
Assert 'cli: executable logic estimate below 20 KiB' ($LASTEXITCODE -eq 0 -and $unitOut -match 'PASS  cli logic estimate: \d+ bytes \(<20 KiB\)')
Assert 'cli unit: delayed DB-sync state and correlated NVS verification' ($LASTEXITCODE -eq 0 -and $unitOut -match 'PASS  cli unit: delayed DB-sync state')

# Native commands write errors to stderr; with EAP=Stop Windows PowerShell
# would turn redirected stderr into a terminating NativeCommandError.
$ErrorActionPreference = 'Continue'

python $script --help *> $null
Assert 'cli: --help works' ($LASTEXITCODE -eq 0)

$out = python $script --config "$t\missing.env" relay on 2>&1
Assert 'cli: missing config -> helpful error' ($LASTEXITCODE -eq 1 -and "$out" -match 'init')

python $script --config $cfg init | Out-Null
Assert 'cli: init creates config' (Test-Path $cfg)

@("MQTT_BROKER=$mqttTestBroker", "DEVICE_TOPIC=$topic") | Set-Content $cfg

$out = python $script --config $cfg set NightStartHour 999 2>&1
Assert 'cli: hour range rejected' ($LASTEXITCODE -eq 1 -and "$out" -match 'out of range')
$out = python $script --config $cfg set KalibrT 0 2>&1
Assert 'cli: zero divisor rejected' ($LASTEXITCODE -eq 1)
$out = python $script --config $cfg set ClapThreshold 4095 2>&1
Assert 'cli: ClapThreshold 4095 rejected (delta over average)' ($LASTEXITCODE -eq 1)
$out = python $script --config $cfg set CekejDetectClap 100 2>&1
Assert 'cli: unused key rejected' ($LASTEXITCODE -eq 1 -and "$out" -match 'Unknown setting')
# Windows PowerShell 5.1 and PowerShell 7 serialize native arguments differently.
$rawPayload = '{"settings":"set","KalibrT":0}'
if ($PSVersionTable.PSVersion.Major -le 5) {
    $rawPayload = '{\"settings\":\"set\",\"KalibrT\":0}'
}
$out = python $script --config $cfg raw $rawPayload 2>&1
Assert 'cli: raw settings:set refused' ($LASTEXITCODE -eq 1 -and "$out" -match 'Refusing')
$out = python $script --config $cfg status --timeout nan 2>&1
Assert 'cli: nan timeout rejected' ($LASTEXITCODE -eq 1 -and "$out" -match 'positive finite')
@("MQTT_BROKER=$mqttTestBroker", "MQTT_PORT=abc", "DEVICE_TOPIC=$topic") | Set-Content $cfg
$out = python $script --config $cfg relay on 2>&1
Assert 'cli: invalid port -> friendly error' ($LASTEXITCODE -eq 1 -and "$out" -match '1-65535' -and "$out" -notmatch 'Traceback')
@("MQTT_BROKER=$mqttTestBroker", "DEVICE_TOPIC=$topic") | Set-Content $cfg
$out = python $script --config $cfg check-config 2>&1 | Out-String
Assert 'cli: check-config passes and hides password' ($LASTEXITCODE -eq 0 -and $out -match 'Config OK' -and $out -notmatch 'secret')

if ($Online) {
    $out = python $script --config $cfg set CekejOdeslat 60 --no-verify 2>&1 | Out-String
    Assert 'cli: restart hint printed' ($out -match 'restart')

    # Full status scenario against a fake device
    $resp = Start-Process python -ArgumentList "$PSScriptRoot\fake_device.py", $topic, 'full', $mqttTestBroker -PassThru -NoNewWindow
    Start-Sleep 5
    $json = python $script --config $cfg status --timeout 15 | ConvertFrom-Json
    Assert 'status full: settings received' ($null -ne $json.settings)
    Assert 'status full: state received'    ($null -ne $json.state)
    Assert 'status full: devices decoded'   ("$($json.enabled_devices)" -match 'RGB')
    Assert 'status full: note is null'      ($null -eq $json.note)
    $out = python $script --config $cfg set NightStartHour 22 2>&1 | Out-String
    Assert 'cli: night hour verifies in NVS and runtime while night mode is off' ($out -match 'NightStartHour = 22 - runtime and NVS read-back confirmed')
    $out = python $script --config $cfg set NightKontrolLed false 2>&1 | Out-String
    Assert 'cli: disabled night mode value verifies in NVS and runtime' ($out -match 'NightKontrolLed = False - runtime and NVS read-back confirmed')
    $out = python $script --config $cfg rgb on --color 128 0 255 2>&1 | Out-String
    Assert 'cli: control subscribes first and captures immediate state' ($out -match 'State report observed after command' -and $out -match 'spectrumRGB')
    Stop-Process -Id $resp.Id -ErrorAction SilentlyContinue
    Start-Sleep 2

    # The fake emits firmware-shaped DB-sync request/fallback messages and
    # accelerates report cycles; the production gate itself has a C++ host test.
    $topicBoot = "$topic-boot"
    @("MQTT_BROKER=$mqttTestBroker", "DEVICE_TOPIC=$topicBoot") | Set-Content $cfg
    $resp = Start-Process python -ArgumentList "$PSScriptRoot\fake_device.py", $topicBoot, 'boot', $mqttTestBroker -PassThru -NoNewWindow
    Start-Sleep 5
    $json = python $script --config $cfg status --timeout 1 | ConvertFrom-Json
    Assert 'status boot: extends short timeout through deferred state window' ($null -ne $json.settings -and $null -ne $json.state)
    Stop-Process -Id $resp.Id -ErrorAction SilentlyContinue
    Start-Sleep 2

    # A control command during DB sync ends the gate, then its immediate state
    # report must reach the already-subscribed CLI.
    $topicBootControl = "$topic-boot-control"
    @("MQTT_BROKER=$mqttTestBroker", "DEVICE_TOPIC=$topicBootControl") | Set-Content $cfg
    $resp = Start-Process python -ArgumentList "$PSScriptRoot\fake_device.py", $topicBootControl, 'boot', $mqttTestBroker -PassThru -NoNewWindow
    Start-Sleep 5
    $out = python $script --config $cfg rgb on --color 128 0 255 2>&1 | Out-String
    Assert 'cli: control receives immediate state during boot DB sync' ($LASTEXITCODE -eq 0 -and $out -match 'State report observed after command' -and $out -match 'spectrumRGB')
    Stop-Process -Id $resp.Id -ErrorAction SilentlyContinue
    Start-Sleep 2

    # Partial status scenario (settings only -> note)
    $topic2 = "$topic-p"
    @("MQTT_BROKER=$mqttTestBroker", "DEVICE_TOPIC=$topic2") | Set-Content $cfg
    $resp = Start-Process python -ArgumentList "$PSScriptRoot\fake_device.py", $topic2, 'partial', $mqttTestBroker -PassThru -NoNewWindow
    Start-Sleep 5
    $json = python $script --config $cfg status --timeout 8 | ConvertFrom-Json
    Assert 'status partial: settings received' ($null -ne $json.settings)
    Assert 'status partial: state null'        ($null -eq $json.state)
    Assert 'status partial: note set'          ($null -ne $json.note)
    Stop-Process -Id $resp.Id -ErrorAction SilentlyContinue
}

Remove-Item $t -Recurse -Force
if ($failures -gt 0) { Write-Host "`n$failures test(s) FAILED" -ForegroundColor Red; exit 1 }
Write-Host "`nAll tests passed." -ForegroundColor Green
