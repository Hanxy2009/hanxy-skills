#requires -Version 5.1
# Night mode calibration: steady-load temperature at different PROCTHROTTLEMAX caps
$ErrorActionPreference = 'Stop'
$base = '<home>\bin\nightmode'
$logDir = Join-Path $base 'logs'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$txt = Join-Path $logDir 'calibrate.log.txt'
Set-Content -Path $txt -Value '' -Encoding UTF8

# refuse to run while the night controller is active: both would overwrite PROCTHROTTLEMAX
if (Test-Path '<home>\bin\nightmode\state\power_original.json') {
    Write-Host 'ERROR: night controller is active. Run night_cpu_ctl.ps1 -Action stop first.'
    exit 1
}

function Log($m) {
    $line = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $m
    Add-Content -Path $txt -Value $line -Encoding UTF8
    Write-Host $line
}

Add-Type -Path (Join-Path $base 'vendor\lhm\LibreHardwareMonitorLib.dll')
$computer = New-Object LibreHardwareMonitor.Hardware.Computer
$computer.IsCpuEnabled = $true
$computer.Open()

function Get-Temp {
    foreach ($h in $computer.Hardware) {
        $h.Update()
        foreach ($s in $h.Sensors) {
            if ($s.SensorType.ToString() -eq 'Temperature' -and $s.Name -eq 'CPU Package' -and $null -ne $s.Value) { return [double]$s.Value }
        }
    }
    return $null
}
function Get-Perf {
    try { return [math]::Round((Get-Counter '\Processor Information(_Total)\% Processor Performance' -MaxSamples 1).CounterSamples[0].CookedValue, 1) } catch { return $null }
}
function Set-Cap($v) {
    powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMAX $v | Out-Null
    powercfg /setdcvalueindex SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMAX $v | Out-Null
    powercfg /setactive SCHEME_CURRENT | Out-Null
}
function Start-Burners {
    return 1..4 | ForEach-Object {
        Start-Job -ScriptBlock {
            $end = (Get-Date).AddSeconds(40); $x = 0
            while ((Get-Date) -lt $end) { for ($i = 0; $i -lt 400000; $i++) { $x = ($x + $i) % 1000003 } }
        }
    }
}

$results = @()
try {
    Log 'Start calibration (original cap: 100%)'
    foreach ($cap in @(20, 25, 30, 35, 40, 45, 50)) {
        Set-Cap $cap
        Start-Sleep -Seconds 6
        $jobs = Start-Burners
        $temps = @(); $perfs = @()
        for ($i = 0; $i -lt 12; $i++) {
            Start-Sleep -Seconds 2
            $t = Get-Temp; $p = Get-Perf
            if ($null -ne $t) { $temps += $t }
            if ($null -ne $p) { $perfs += $p }
        }
        $jobs | Wait-Job -Timeout 20 | Out-Null
        $jobs | Remove-Job -Force -ErrorAction SilentlyContinue
        $avgT = if ($temps.Count) { [math]::Round(($temps | Measure-Object -Average).Average, 1) } else { $null }
        $maxT = if ($temps.Count) { ($temps | Measure-Object -Maximum).Maximum } else { $null }
        $avgP = if ($perfs.Count) { [math]::Round(($perfs | Measure-Object -Average).Average, 1) } else { $null }
        $results += [pscustomobject]@{ cap = $cap; avg_temp = $avgT; max_temp = $maxT; avg_perf = $avgP; samples = $temps }
        Log ("cap={0}%  temp avg={1} max={2}  perf avg={3}%" -f $cap, $avgT, $maxT, $avgP)
        Set-Cap 20
        for ($w = 0; $w -lt 15; $w++) { Start-Sleep -Seconds 2; if ((Get-Temp) -le 46) { break } }
    }
}
catch {
    Log ('ERROR: ' + $_.Exception.Message)
    Log ($_.ScriptStackTrace)
}
finally {
    Log 'Restore cap 100%'
    Set-Cap 100
    $computer.Close()
    $out = Join-Path $logDir 'calibration.json'
    [pscustomobject]@{ time = (Get-Date).ToString('o'); results = $results } | ConvertTo-Json -Depth 5 | Out-File -FilePath $out -Encoding UTF8
    Log ('Result: ' + $out)
}
