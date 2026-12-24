<#
.SYNOPSIS
    Safely stops all native Windows Cloud Monitoring Dashboard processes started by start_monitoring.ps1.
#>
[CmdletBinding()]
param()

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PidDir  = Join-Path $ProjectRoot "data\pids"
$LogDir  = Join-Path $ProjectRoot "logs"
$LogFile = Join-Path $LogDir "monitoring.log"

if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir -Force | Out-Null }

function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $ts = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    $line = "$ts | $Level | $Message"
    Add-Content -Path $LogFile -Value $line
    Write-Host $line
}

Write-Log "=== Stopping Cloud Monitoring Dashboard (Native Windows) ==="

$Names = @("grafana", "prometheus", "alertmanager", "windows-exporter", "python-exporter")
foreach ($name in $Names) {
    $pidFile = Join-Path $PidDir "$name.pid"
    if (Test-Path $pidFile) {
        $procId = (Get-Content $pidFile -Raw).Trim()
        if ($procId -match '^\d+$') {
            $proc = Get-Process -Id ([int]$procId) -ErrorAction SilentlyContinue
            if ($proc) {
                Stop-Process -Id $proc.Id -Force
                Write-Log "Stopped $name (PID=$($proc.Id))."
            } else {
                Write-Log "$name (PID=$procId) was not running."
            }
        }
        Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
    }
}

Write-Log "All tracked monitoring processes stopped. (Persistent data in data/ preserved.)"
