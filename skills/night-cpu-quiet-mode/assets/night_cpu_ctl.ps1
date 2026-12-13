#requires -Version 5.1
<#
Night CPU quiet-mode controller for WU machine.
Actions:
  start   - enter night mode now (applies cap, runs control loop until window end)
  stop    - restore original power settings and process priorities
  status  - print current state
  auto    - start if inside the night window, otherwise stop/restore
  install - register scheduled tasks (23:30 start, 06:40 stop, boot check)
  uninstall - remove scheduled tasks
All log/config files live under <home>\bin\nightmode.
#>
param(
    [ValidateSet('start', 'stop', 'status', 'auto', 'install', 'uninstall')]
    [string]$Action = 'status',
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$Base = $PSScriptRoot
if (-not $Base) { $Base = '<home>\bin\nightmode' }
$StateDir = Join-Path $Base 'state'
$LogDir = Join-Path $Base 'logs'
New-Item -ItemType Directory -Force -Path $StateDir, $LogDir | Out-Null
$StateFile = Join-Path $StateDir 'power_original.json'
$StopFlag = Join-Path $StateDir 'stop.flag'
$PidFile = Join-Path $StateDir 'watch.pid'
$ThrottleFile = Join-Path $StateDir 'throttled.json'
$MicPidFile = Join-Path $StateDir 'mic.pid'
$FanLevelFile = Join-Path $StateDir 'fan_level.json'
$LatestLog = Join-Path $LogDir 'night-latest.log'
$PolicyFile = '<home>\bin\power_policy.json'
$Utf8NoBom = New-Object System.Text.UTF8Encoding($false)

# ---------- defaults / config ----------
$Cfg = [ordered]@{
    enabled                    = $true
    window_start               = '23:30'
    window_end                 = '06:40'
    target_temp_c              = 48
    hard_temp_c                = 50
    initial_cap                = 40
    min_cap                    = 20
    max_cap                    = 45
    step                       = 5
    sample_seconds             = 20
    adjust_cooldown_seconds    = 60
    reapply_seconds            = 300
    fallback_cap               = 35
    process_rules_enabled      = $true
    process_refresh_seconds    = 60
    process_priority           = 'BelowNormal'
    process_ecoqos             = $true
    log_retention_days         = 30
    mic_enabled                = $true
    mic_python                 = 'C:\Program Files\Python312\python.exe'
    mic_interval               = 10
    mic_guard_level            = 4
    mic_guard_consecutive      = 2
}

function Merge-Cfg($obj, $prefix) {
    if ($null -eq $obj) { return }
    foreach ($p in $obj.PSObject.Properties) {
        $key = $p.Name
        if ($key.StartsWith('_')) { continue }
        if ($null -eq $Cfg[$key]) { continue }
        $Cfg[$key] = $p.Value
    }
}
if (Test-Path $PolicyFile) {
    try {
        $policy = Get-Content -Path $PolicyFile -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($policy.PSObject.Properties.Name -contains 'cpu_night') {
            Merge-Cfg $policy.cpu_night 'cpu_night'
        }
    } catch {
        Write-Host ("WARN: cannot parse policy file: " + $_.Exception.Message)
    }
}

function Log($msg, $level = 'INFO') {
    $line = "[{0}] [{1}] {2}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $level, $msg
    try { [System.IO.File]::AppendAllText($LatestLog, $line + "`r`n", $Utf8NoBom) } catch {}
    Write-Host $line
}

function Log-Json($obj) {
    try {
        $day = Get-Date -Format 'yyyy-MM-dd'
        $path = Join-Path $LogDir ("night-{0}.jsonl" -f $day)
        $line = $obj | ConvertTo-Json -Compress -Depth 5
        [System.IO.File]::AppendAllText($path, $line + "`r`n", $Utf8NoBom)
    } catch {}
}

function Get-ActiveSchemeGuid {
    $out = powercfg /getactivescheme 2>$null
    if ($out -match '([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})') {
        return $Matches[1]
    }
    return $null
}

function Get-PowerMax {
    $out = powercfg /q SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMAX 2>&1 | Out-String
    $m = [regex]::Matches($out, '0x([0-9a-fA-F]{1,8})')
    $vals = @()
    foreach ($x in $m) { $vals += [Convert]::ToInt32($x.Groups[1].Value, 16) }
    if ($vals.Count -ge 2) {
        return [pscustomobject]@{ ac = $vals[$vals.Count - 2]; dc = $vals[$vals.Count - 1] }
    }
    return [pscustomobject]@{ ac = 100; dc = 100 }
}

function Set-PowerMax([int]$ac, [int]$dc) {
    powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMAX $ac | Out-Null
    powercfg /setdcvalueindex SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMAX $dc | Out-Null
    powercfg /setactive SCHEME_CURRENT | Out-Null
}

function Test-InWindow([datetime]$now) {
    $start = $now.Date + [timespan]::Parse($Cfg.window_start)
    $end = $now.Date + [timespan]::Parse($Cfg.window_end)
    if ($start -lt $end) {
        return ($now -ge $start -and $now -lt $end)
    }
    return ($now -ge $start -or $now -lt $end)
}

function Get-WindowEnd([datetime]$now) {
    $start = $now.Date + [timespan]::Parse($Cfg.window_start)
    $end = $now.Date + [timespan]::Parse($Cfg.window_end)
    if ($start -lt $end) {
        if ($now -lt $end) { return $end }
        return $end.AddDays(1)
    }
    if ($now -lt $end) { return $end }
    return $end.AddDays(1)
}

# ---------- LHM temperature ----------
$script:Computer = $null
$script:TempAvailable = $false

function Init-Temp {
    try {
        Add-Type -Path (Join-Path $Base 'vendor\lhm\LibreHardwareMonitorLib.dll')
        $script:Computer = New-Object LibreHardwareMonitor.Hardware.Computer
        $script:Computer.IsCpuEnabled = $true
        $script:Computer.Open()
        $t = Get-Temp
        if ($null -ne $t) {
            $script:TempAvailable = $true
            Log ("temperature sensor ready: {0} C" -f $t)
        } else {
            Log 'temperature sensor returned null; run in open-loop fallback' 'WARN'
        }
    } catch {
        Log ("temperature init failed: " + $_.Exception.Message) 'WARN'
        $script:TempAvailable = $false
    }
}

function Get-Temp {
    if ($null -eq $script:Computer) { return $null }
    try {
        foreach ($h in $script:Computer.Hardware) {
            $h.Update()
            foreach ($s in $h.Sensors) {
                if ($s.SensorType.ToString() -eq 'Temperature' -and $s.Name -eq 'CPU Package' -and $null -ne $s.Value) {
                    return [double]$s.Value
                }
            }
        }
        $vals = @()
        foreach ($h in $script:Computer.Hardware) {
            $h.Update()
            foreach ($s in $h.Sensors) {
                if ($s.SensorType.ToString() -eq 'Temperature' -and $s.Name -match 'CPU Core #\d' -and $null -ne $s.Value) {
                    $vals += [double]$s.Value
                }
            }
        }
        if ($vals.Count -gt 0) { return [math]::Round(($vals | Measure-Object -Average).Average, 1) }
    } catch {}
    return $null
}

function Close-Temp {
    try { if ($null -ne $script:Computer) { $script:Computer.Close() } } catch {}
    $script:Computer = $null
}

function Get-Perf {
    try {
        return [math]::Round((Get-Counter '\Processor Information(_Total)\% Processor Performance' -MaxSamples 1).CounterSamples[0].CookedValue, 1)
    } catch { return $null }
}

function Get-Load {
    try {
        return [math]::Round((Get-Counter '\Processor Information(_Total)\% Processor Time' -MaxSamples 1).CounterSamples[0].CookedValue, 1)
    } catch { return $null }
}

# ---------- process rules ----------
$EcoQosCode = @'
using System;
using System.Runtime.InteropServices;
public static class EcoQos {
    [StructLayout(LayoutKind.Sequential)]
    public struct State { public uint Version; public uint ControlMask; public uint StateMask; }
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool SetProcessInformation(IntPtr hProcess, int infoClass, ref State info, uint size);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern IntPtr OpenProcess(uint access, bool inherit, uint pid);
    [DllImport("kernel32.dll")]
    private static extern bool CloseHandle(IntPtr h);
    public static bool Set(uint pid, bool on) {
        IntPtr h = OpenProcess(0x0200, false, pid);
        if (h == IntPtr.Zero) return false;
        State s = new State();
        s.Version = 1;
        s.ControlMask = 1;
        s.StateMask = on ? 1u : 0u;
        bool ok = SetProcessInformation(h, 4, ref s, (uint)Marshal.SizeOf(typeof(State)));
        CloseHandle(h);
        return ok;
    }
}
'@
try { Add-Type -TypeDefinition $EcoQosCode -ErrorAction Stop } catch {}

# adopt pids throttled by a previous (crashed) watcher so restore can reach them
$script:ThrottledPids = @{}
if (Test-Path $ThrottleFile) {
    try {
        $arr = Get-Content -Path $ThrottleFile -Raw -Encoding UTF8 | ConvertFrom-Json
        foreach ($x in @($arr)) { $script:ThrottledPids[[string]$x] = $true }
    } catch {}
}

function Get-ZCodeDescendants {
    $procs = Get-CimInstance Win32_Process -Property ProcessId, ParentProcessId, Name -ErrorAction SilentlyContinue
    if ($null -eq $procs) { return @() }
    $children = @{}
    foreach ($p in $procs) {
        $pp = [int]$p.ParentProcessId
        if (-not $children.ContainsKey($pp)) { $children[$pp] = New-Object System.Collections.ArrayList }
        [void]$children[$pp].Add($p)
    }
    $roots = @($procs | Where-Object { $_.Name -match '^(ZCode|zcode)\.exe$' } | Select-Object -ExpandProperty ProcessId)
    $seen = @{}
    $result = New-Object System.Collections.ArrayList
    $queue = New-Object System.Collections.Queue
    foreach ($r in $roots) { $queue.Enqueue([int]$r) }
    while ($queue.Count -gt 0) {
        $id = [int]$queue.Dequeue()
        if ($seen.ContainsKey($id)) { continue }
        $seen[$id] = $true
        if ($children.ContainsKey($id)) {
            foreach ($c in $children[$id]) {
                if (-not $seen.ContainsKey([int]$c.ProcessId)) {
                    [void]$result.Add($c)
                    $queue.Enqueue([int]$c.ProcessId)
                }
            }
        }
    }
    return @($result)
}

function Apply-ProcessRules([bool]$enable) {
    if (-not $Cfg.process_rules_enabled) { return 0 }
    $names = @('node.exe', 'zcode-runtime-host.exe', 'python.exe', 'pythonw.exe', 'rg.exe', 'ugrep.exe')
    if ($enable) {
        $targets = @(Get-ZCodeDescendants | Where-Object { $names -contains $_.Name -and $_.ProcessId -ne $PID })
        $count = 0
        foreach ($p in $targets) {
            $id = [int]$p.ProcessId
            try {
                $proc = Get-Process -Id $id -ErrorAction Stop
                if ($proc.PriorityClass -ne [System.Diagnostics.ProcessPriorityClass]::BelowNormal) {
                    $proc.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::BelowNormal
                }
                if ($Cfg.process_ecoqos -and ('EcoQos' -as [type])) { [void][EcoQos]::Set([uint32]$id, $true) }
                $script:ThrottledPids[[string]$id] = $true
                $count++
            } catch {}
        }
        if ($count -gt 0) {
            try {
                $arr = @($script:ThrottledPids.Keys | ForEach-Object { [int]$_ })
                [System.IO.File]::WriteAllText($ThrottleFile, ($arr | ConvertTo-Json -Compress), (New-Object System.Text.UTF8Encoding($false)))
            } catch {}
        }
        return $count
    }

    # restore: tracked pids (survives reparenting) + current descendants
    $pids = @{}
    if (Test-Path $ThrottleFile) {
        try {
            $arr = Get-Content -Path $ThrottleFile -Raw -Encoding UTF8 | ConvertFrom-Json
            foreach ($x in @($arr)) { $pids[[string]$x] = $true }
        } catch {}
    }
    foreach ($k in @($script:ThrottledPids.Keys)) { $pids[[string]$k] = $true }
    $targets2 = @(Get-ZCodeDescendants | Where-Object { $names -contains $_.Name -and $_.ProcessId -ne $PID })
    foreach ($p in $targets2) { $pids[[string]$p.ProcessId] = $true }

    $count = 0
    foreach ($k in @($pids.Keys)) {
        $id = 0
        if (-not [int]::TryParse([string]$k, [ref]$id)) { continue }
        if ($id -eq $PID) { continue }
        try {
            $proc = Get-Process -Id $id -ErrorAction Stop
            $proc.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::Normal
            if ('EcoQos' -as [type]) { [void][EcoQos]::Set([uint32]$id, $false) }
            $count++
        } catch {}
    }
    $script:ThrottledPids = @{}
    if (Test-Path $ThrottleFile) { Remove-Item $ThrottleFile -Force -ErrorAction SilentlyContinue }
    return $count
}

# ---------- state ----------
function Read-State {
    if (Test-Path $StateFile) {
        try { return (Get-Content -Path $StateFile -Raw -Encoding UTF8 | ConvertFrom-Json) } catch {}
    }
    return $null
}

function Write-State($obj) {
    $json = $obj | ConvertTo-Json -Depth 5
    [System.IO.File]::WriteAllText($StateFile, $json, (New-Object System.Text.UTF8Encoding($false)))
}

function Remove-State { if (Test-Path $StateFile) { Remove-Item $StateFile -Force -ErrorAction SilentlyContinue } }

function Restore-Original {
    $st = Read-State
    if ($null -ne $st -and $st.active) {
        Log ("restore power cap: AC={0} DC={1}" -f $st.ac, $st.dc)
        Set-PowerMax ([int]$st.ac) ([int]$st.dc)
    } else {
        # no saved state: only lift a cap we may have applied
        $cur = Get-PowerMax
        if ($cur.ac -lt 100 -or $cur.dc -lt 100) {
            Log 'no saved state, restore cap to 100'
            Set-PowerMax 100 100
        }
    }
    $n = Apply-ProcessRules $false
    if ($n -gt 0) { Log ("process rules cleared on {0} processes" -f $n) }
    Remove-State
}

function Cleanup-OldLogs {
    try {
        $cutoff = (Get-Date).AddDays(-1 * [int]$Cfg.log_retention_days)
        Get-ChildItem -Path $LogDir -Filter 'night-*.jsonl' -ErrorAction SilentlyContinue |
            Where-Object { $_.LastWriteTime -lt $cutoff } |
            Remove-Item -Force -ErrorAction SilentlyContinue
        $micDir = Join-Path $Base 'mic'
        if (Test-Path $micDir) {
            Get-ChildItem -Path $micDir -Filter 'fan_monitor_*.jsonl' -ErrorAction SilentlyContinue |
                Where-Object { $_.LastWriteTime -lt $cutoff } |
                Remove-Item -Force -ErrorAction SilentlyContinue
        }
    } catch {}
}

# ---------- main loop ----------
function Start-MicMonitor([int]$durationSeconds) {
    if (-not $Cfg.mic_enabled) { return }
    $python = [string]$Cfg.mic_python
    $script = Join-Path $Base 'fan_noise.py'
    if (-not (Test-Path $python) -or -not (Test-Path $script)) {
        Log 'mic monitor prerequisites missing; fan guard disabled' 'WARN'
        return
    }
    Stop-MicMonitor
    $sec = [math]::Max(60, $durationSeconds - 60)
    $outLog = Join-Path $LogDir 'mic-monitor.out.txt'
    $errLog = Join-Path $LogDir 'mic-monitor.err.txt'
    try {
        $p = Start-Process -FilePath $python -ArgumentList @('-u', $script, 'monitor', '--duration', [string]$sec, '--interval', [string]$Cfg.mic_interval) -WindowStyle Hidden -RedirectStandardOutput $outLog -RedirectStandardError $errLog -PassThru
        [System.IO.File]::WriteAllText($MicPidFile, [string]$p.Id, (New-Object System.Text.UTF8Encoding($false)))
        Start-Sleep -Seconds 2
        if (Get-Process -Id $p.Id -ErrorAction SilentlyContinue) {
            Log ("mic monitor started pid={0} duration={1}s" -f $p.Id, $sec)
        } else {
            Log 'mic monitor exited immediately' 'WARN'
        }
    } catch {
        Log ("mic monitor start failed: " + $_.Exception.Message) 'WARN'
    }
}

function Stop-MicMonitor {
    if (Test-Path $MicPidFile) {
        $mp = 0
        try { $mp = [int](Get-Content $MicPidFile -Raw) } catch {}
        if ($mp -gt 0) {
            $p = Get-Process -Id $mp -ErrorAction SilentlyContinue
            if ($null -ne $p) {
                Stop-Process -Id $mp -Force -ErrorAction SilentlyContinue
                Log ("mic monitor stopped pid=" + $mp)
            }
        }
        Remove-Item $MicPidFile -Force -ErrorAction SilentlyContinue
    }
    if (Test-Path $FanLevelFile) { Remove-Item $FanLevelFile -Force -ErrorAction SilentlyContinue }
}

function Read-FanLevel {
    if (-not (Test-Path $FanLevelFile)) { return $null }
    try { return (Get-Content -Path $FanLevelFile -Raw -Encoding UTF8 | ConvertFrom-Json) } catch { return $null }
}

function Invoke-Start {
    if (-not $Cfg.enabled) { Log 'night CPU mode disabled in config'; return }
    $mtx = New-Object System.Threading.Mutex($false, 'Global\ZCodeNightCpu')
    $owned = $false
    try { $owned = $mtx.WaitOne(0) } catch { $owned = $false }
    if (-not $owned) {
        Log 'another night controller is already running; exit'
        return
    }
    try {
        Cleanup-OldLogs
        if (Test-Path $StopFlag) { Remove-Item $StopFlag -Force -ErrorAction SilentlyContinue }

        $now = Get-Date
        $end = Get-WindowEnd $now
        if (-not (Test-InWindow $now) -and -not $Force) {
            Log ("outside night window ({0}-{1}); use -Force to start anyway" -f $Cfg.window_start, $Cfg.window_end) 'WARN'
            return
        }

        $state = Read-State
        if ($null -eq $state -or -not $state.active) {
            $cur = Get-PowerMax
            $state = [pscustomobject]@{
                active     = $true
                scheme_guid = (Get-ActiveSchemeGuid)
                ac         = [int]$cur.ac
                dc         = [int]$cur.dc
                started_at = (Get-Date).ToString('o')
                initial_cap = [int]$Cfg.initial_cap
            }
            Write-State $state
            Log ("saved original cap: AC={0} DC={1} scheme={2}" -f $state.ac, $state.dc, $state.scheme_guid)
        } else {
            Log 'adopt existing night state (controller restart)'
        }

        [System.IO.File]::WriteAllText($PidFile, [string]$PID, (New-Object System.Text.UTF8Encoding($false)))
        Init-Temp

        $cap = [int]$Cfg.initial_cap
        if ($null -eq $cap -or $cap -le 0) { $cap = 40 }
        Set-PowerMax $cap $cap
        $lastApply = Get-Date
        $lastAdjust = (Get-Date).AddSeconds(-999)
        $lastProc = (Get-Date).AddSeconds(-999)
        $temps = New-Object System.Collections.ArrayList
        $capChanges = 0
        $fallback = -not $script:TempAvailable
        if ($fallback) {
            $cap = [int]$Cfg.fallback_cap
            Set-PowerMax $cap $cap
            Log ("open-loop fallback cap = {0}%" -f $cap) 'WARN'
        }
        Start-MicMonitor ([int](($end - (Get-Date)).TotalSeconds))
        $fanHigh = 0
        Log ("night mode started: cap={0}% target={1}C window until {2}" -f $cap, $Cfg.target_temp_c, $end.ToString('yyyy-MM-dd HH:mm:ss'))

        while ($true) {
            $now = Get-Date
            if ($now -ge $end) { Log 'window end reached'; break }
            if (Test-Path $StopFlag) { Log 'stop flag detected'; break }

            $temp = Get-Temp
            $perf = Get-Perf
            $load = Get-Load
            if ($null -ne $temp) {
                [void]$temps.Add($temp)
                while ($temps.Count -gt 3) { $temps.RemoveAt(0) }
            }

            $action = 'hold'
            if (-not $fallback -and $temps.Count -ge 2) {
                $avg = ($temps | Measure-Object -Average).Average
                $sinceAdjust = ($now - $lastAdjust).TotalSeconds
                if ($avg -ge [double]$Cfg.hard_temp_c) {
                    if ($cap -gt [int]$Cfg.min_cap) {
                        $cap = [math]::Max([int]$Cfg.min_cap, $cap - 10)
                        $action = 'drop_hard'
                    }
                } elseif ($sinceAdjust -ge [double]$Cfg.adjust_cooldown_seconds) {
                    if ($avg -ge [double]$Cfg.target_temp_c -and $cap -gt [int]$Cfg.min_cap) {
                        $cap = [math]::Max([int]$Cfg.min_cap, $cap - [int]$Cfg.step)
                        $action = 'drop'
                    } elseif ($avg -le ([double]$Cfg.target_temp_c - 4) -and $cap -lt [int]$Cfg.max_cap) {
                        $cap = [math]::Min([int]$Cfg.max_cap, $cap + [int]$Cfg.step)
                        $action = 'raise'
                    }
                }
                if ($action -ne 'hold') {
                    Set-PowerMax $cap $cap
                    $lastApply = $now
                    $lastAdjust = $now
                    $capChanges++
                    Log ("adjust cap -> {0}% (avg {1:N1}C, temp {2}C, load {3}%)" -f $cap, $avg, $temp, $load)
                }
            }

            # reapply the cap periodically in case the power plan was changed
            if (($now - $lastApply).TotalSeconds -ge [double]$Cfg.reapply_seconds) {
                Set-PowerMax $cap $cap
                $lastApply = $now
            }

            $throttled = 0
            if (($now - $lastProc).TotalSeconds -ge [double]$Cfg.process_refresh_seconds) {
                $throttled = Apply-ProcessRules $true
                $lastProc = $now
            }

            # microphone fan guard: if the fan stays at >= guard level, drop one more step
            $fan = Read-FanLevel
            $fanLevel = $null
            $fanCent = $null
            $fanReason = $null
            if ($null -ne $fan) {
                if ($null -ne $fan.level) { $fanLevel = [int]$fan.level }
                $fanCent = $fan.centroid_hi
                $fanReason = $fan.reason
            }
            if ($null -ne $fanLevel -and $fanLevel -ge [int]$Cfg.mic_guard_level) {
                $fanHigh++
            } else {
                $fanHigh = 0
            }
            if ($fanHigh -ge [int]$Cfg.mic_guard_consecutive) {
                if ($cap -gt [int]$Cfg.min_cap) {
                    $cap = [math]::Max([int]$Cfg.min_cap, $cap - [int]$Cfg.step)
                    Set-PowerMax $cap $cap
                    $lastApply = $now
                    $lastAdjust = $now
                    $action = 'fan_guard'
                    Log ("fan guard: level {0} centroid={1}Hz -> cap {2}%" -f $fanLevel, $fanCent, $cap)
                } else {
                    $action = 'fan_guard_min'
                }
                $fanHigh = 0
            }

            Log-Json ([pscustomobject]@{
                ts           = $now.ToString('o')
                temp         = $temp
                temp_avg     = if ($temps.Count) { [math]::Round((($temps | Measure-Object -Average).Average), 1) } else { $null }
                perf         = $perf
                load         = $load
                cap          = $cap
                action       = $action
                throttled    = $throttled
                fallback     = $fallback
                fan_level    = $fanLevel
                fan_centroid = $fanCent
                fan_reason   = $fanReason
            })

            Start-Sleep -Seconds ([int]$Cfg.sample_seconds)
        }

        Restore-Original
        Log ("night mode stopped; cap changes={0}" -f $capChanges)
    } finally {
        Stop-MicMonitor
        Close-Temp
        if (Test-Path $PidFile) { Remove-Item $PidFile -Force -ErrorAction SilentlyContinue }
        if (Test-Path $StopFlag) { Remove-Item $StopFlag -Force -ErrorAction SilentlyContinue }
        if ($owned) { try { $mtx.ReleaseMutex() } catch {} }
        $mtx.Dispose()
    }
}

function Invoke-Stop {
    Log 'stop requested'
    [System.IO.File]::WriteAllText($StopFlag, (Get-Date).ToString('o'), (New-Object System.Text.UTF8Encoding($false)))
    $deadline = (Get-Date).AddSeconds(35)
    while ((Get-Date) -lt $deadline) {
        if (-not (Test-Path $PidFile)) { break }
        $wp = 0
        try { $wp = [int](Get-Content $PidFile -Raw) } catch {}
        if ($wp -le 0) { break }
        $p = Get-Process -Id $wp -ErrorAction SilentlyContinue
        if ($null -eq $p) { break }
        Start-Sleep -Seconds 2
    }
    if (Test-Path $PidFile) {
        try {
            $wp = [int](Get-Content $PidFile -Raw)
            $p = Get-Process -Id $wp -ErrorAction SilentlyContinue
            if ($null -ne $p) {
                Log ("force stopping watcher pid {0}" -f $wp) 'WARN'
                Stop-Process -Id $wp -Force -ErrorAction SilentlyContinue
            }
        } catch {}
        Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
    }
    Stop-MicMonitor
    Restore-Original
    if (Test-Path $StopFlag) { Remove-Item $StopFlag -Force -ErrorAction SilentlyContinue }
    Log 'stop complete'
}

function Invoke-Status {
    $st = Read-State
    $cur = Get-PowerMax
    $inWin = Test-InWindow (Get-Date)
    Write-Host ("in_window      : {0}" -f $inWin)
    Write-Host ("night_state    : {0}" -f $(if ($null -ne $st -and $st.active) { 'ACTIVE since ' + $st.started_at } else { 'inactive' }))
    Write-Host ("current_cap    : AC={0}% DC={1}%" -f $cur.ac, $cur.dc)
    Write-Host ("saved_original : {0}" -f $(if ($st) { "AC=$($st.ac)% DC=$($st.dc)%" } else { 'none' }))
    $wp = 0
    if (Test-Path $PidFile) { try { $wp = [int](Get-Content $PidFile -Raw) } catch {} }
    Write-Host ("watcher_pid    : {0}" -f $wp)
    if ($wp -gt 0 -and (Get-Process -Id $wp -ErrorAction SilentlyContinue)) { Write-Host 'watcher        : running' } else { Write-Host 'watcher        : not running' }
    $isAdmin = $false
    try { $isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) } catch {}
    if ($isAdmin) {
        Init-Temp
        $t = Get-Temp
        Write-Host ("cpu_package    : {0} C" -f $t)
        Close-Temp
    } else {
        Write-Host 'cpu_package    : n/a (status not elevated; watcher reads it fine)'
    }
    Write-Host ("cpu_perf       : {0} %" -f (Get-Perf))
    Write-Host ("cpu_load       : {0} %" -f (Get-Load))
}

function Invoke-Install {
    $ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $script = Join-Path $Base 'night_cpu_ctl.ps1'
    $user = "$env:USERDOMAIN\$env:USERNAME"
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest

    $startAction = New-ScheduledTaskAction -Execute $ps -Argument ('-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}" -Action start' -f $script)
    $startTrigger = New-ScheduledTaskTrigger -Daily -At $Cfg.window_start
    $startSettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 8) -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName '_NightCpu_Start' -Action $startAction -Trigger $startTrigger -Settings $startSettings -Principal $principal -Force | Out-Null

    $stopAction = New-ScheduledTaskAction -Execute $ps -Argument ('-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}" -Action stop' -f $script)
    $stopTrigger = New-ScheduledTaskTrigger -Daily -At $Cfg.window_end
    $stopSettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName '_NightCpu_Stop' -Action $stopAction -Trigger $stopTrigger -Settings $stopSettings -Principal $principal -Force | Out-Null

    $bootAction = New-ScheduledTaskAction -Execute $ps -Argument ('-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}" -Action auto' -f $script)
    $bootTrigger = New-ScheduledTaskTrigger -AtLogOn -User $user
    $bootSettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName '_NightCpu_BootCheck' -Action $bootAction -Trigger $bootTrigger -Settings $bootSettings -Principal $principal -Force | Out-Null

    Log ("tasks installed: _NightCpu_Start@{0}, _NightCpu_Stop@{1}, _NightCpu_BootCheck@logon" -f $Cfg.window_start, $Cfg.window_end)
}

function Invoke-Uninstall {
    foreach ($n in @('_NightCpu_Start', '_NightCpu_Stop', '_NightCpu_BootCheck')) {
        try { Unregister-ScheduledTask -TaskName $n -Confirm:$false -ErrorAction Stop; Log ("removed task " + $n) } catch {}
    }
}

switch ($Action) {
    'start' { Invoke-Start }
    'stop' { Invoke-Stop }
    'status' { Invoke-Status }
    'auto' {
        if (Test-InWindow (Get-Date)) { Invoke-Start } else { Invoke-Stop }
    }
    'install' { Invoke-Install }
    'uninstall' { Invoke-Uninstall }
}
