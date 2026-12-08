# TurboOCR silent-background ensure script (ASCII only: PS5.1 parses no-BOM UTF-8 as GBK).
# Idempotent: starts TurboOCR if missing, waits for :19527 health, then hides any visible
# window (Qt may ignore -WindowStyle Hidden; re-running TurboOCR.exe also re-shows it via
# the single-instance "show window" message, so hiding is done on EVERY call).
$ErrorActionPreference = 'SilentlyContinue'
$exe = 'I:\AI\TurboOCR\TurboOCR.exe'
$dir = 'I:\AI\TurboOCR'
$base = 'http://127.0.0.1:19527'

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class Win32Hide {
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
}
"@

if (-not (Get-Process TurboOCR -ErrorAction SilentlyContinue)) {
    Start-Process -FilePath $exe -WorkingDirectory $dir -WindowStyle Hidden
}

$ok = $false
foreach ($i in 1..40) {
    try {
        $r = Invoke-RestMethod -Uri "$base/api/health" -TimeoutSec 3
        if ($r.status -eq 'ok') { $ok = $true; break }
    } catch { Start-Sleep -Milliseconds 1000 }
}

foreach ($p in (Get-Process TurboOCR -ErrorAction SilentlyContinue)) {
    if ($p.MainWindowHandle -ne 0 -and [Win32Hide]::IsWindowVisible($p.MainWindowHandle)) {
        [Win32Hide]::ShowWindow($p.MainWindowHandle, 0)  # SW_HIDE
    }
}

if ($ok) { Write-Output 'TURBOOCR_READY_HIDDEN' } else { Write-Output 'TURBOOCR_NOT_READY'; exit 1 }
