<#
.SYNOPSIS
    Starts all native Windows Cloud Monitoring Dashboard services in order.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$DataDir = Join-Path $ProjectRoot "data"
$PidDir  = Join-Path $DataDir "pids"
$LogDir  = Join-Path $ProjectRoot "logs"
$LogFile = Join-Path $LogDir "monitoring.log"

foreach ($dir in @($DataDir, $PidDir, $LogDir, (Join-Path $DataDir "prometheus"), (Join-Path $DataDir "alertmanager"), (Join-Path $DataDir "grafana"))) {
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
}

function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $ts = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    $line = "$ts | $Level | $Message"
    Add-Content -Path $LogFile -Value $line
    Write-Host $line
}

function Load-DotEnv {
    $envPath = Join-Path $ProjectRoot ".env"
    if (Test-Path $envPath) {
        Get-Content $envPath | ForEach-Object {
            if ($_ -match '^\s*([^#=\s]+)\s*=\s*(.*)\s*$') {
                $name = $matches[1]
                $val  = $matches[2].Trim('"').Trim("'")
                if (-not [Environment]::GetEnvironmentVariable($name, "Process")) {
                    [Environment]::SetEnvironmentVariable($name, $val, "Process")
                }
            }
        }
    }
}

function Find-Binary {
    param([string]$ExeName, [string[]]$Candidates)
    foreach ($c in $Candidates) {
        if ($c -and (Test-Path $c)) { return (Resolve-Path $c).Path }
    }
    $cmd = Get-Command $ExeName -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    return $null
}

function Test-PortListening {
    param([int]$Port)
    return [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

function Start-TrackedProcess {
    param(
        [string]$Name,
        [int]$Port,
        [string]$FilePath,
        [string[]]$ArgumentList,
        [string]$WorkingDirectory = $ProjectRoot
    )
    if (Test-PortListening -Port $Port) {
        Write-Log "$Name already listening on port $Port - skipping duplicate start." "WARN"
        return
    }
    $stdout = Join-Path $LogDir "$Name.out.log"
    $stderr = Join-Path $LogDir "$Name.err.log"
    $proc = Start-Process -FilePath $FilePath `
        -ArgumentList $ArgumentList `
        -WorkingDirectory $WorkingDirectory `
        -WindowStyle Hidden `
        -RedirectStandardOutput $stdout `
        -RedirectStandardError $stderr `
        -PassThru
    Set-Content -Path (Join-Path $PidDir "$Name.pid") -Value $proc.Id
    Write-Log "Started $Name (PID=$($proc.Id)) on port $Port."
}

Load-DotEnv
Write-Log "=== Starting Cloud Monitoring Dashboard (Native Windows) ==="

# 1. Custom Python Exporter (:8000)
$PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    Write-Log "Virtual environment python not found at $PythonExe" "ERROR"
    exit 1
}
$env:EXPORTER_HOST = if ($env:EXPORTER_HOST) { $env:EXPORTER_HOST } else { "127.0.0.1" }
$ExporterPort = if ($env:EXPORTER_PORT) { [int]$env:EXPORTER_PORT } else { 8000 }
Start-TrackedProcess -Name "python-exporter" -Port $ExporterPort -FilePath $PythonExe -ArgumentList @("-m", "exporter.server")

# 2. Windows Exporter (:9182)
$WinExpPort = if ($env:WINDOWS_EXPORTER_PORT) { [int]$env:WINDOWS_EXPORTER_PORT } else { 9182 }
$WinExpSvc = Get-Service -Name "windows_exporter" -ErrorAction SilentlyContinue
if ($WinExpSvc) {
    if ($WinExpSvc.Status -ne "Running") {
        Write-Log "Starting windows_exporter Windows service..."
        Start-Service -Name "windows_exporter"
    } else {
        Write-Log "windows_exporter Windows service is already running."
    }
} else {
    $WinExpExe = Find-Binary "windows_exporter.exe" @(
        (Join-Path $ProjectRoot "bin\windows_exporter\windows_exporter.exe"),
        (Join-Path $ProjectRoot "bin\windows_exporter.exe"),
        "C:\Program Files\windows_exporter\windows_exporter.exe"
    )
    if ($WinExpExe) {
        Start-TrackedProcess -Name "windows-exporter" -Port $WinExpPort -FilePath $WinExpExe -ArgumentList @("--web.listen-address=127.0.0.1:$WinExpPort")
    } else {
        Write-Log "windows_exporter not installed yet (skipping). See docs/deployment_and_security.md." "WARN"
    }
}

# 3. Alertmanager (:9093)
$AmPort = if ($env:ALERTMANAGER_PORT) { [int]$env:ALERTMANAGER_PORT } else { 9093 }
$AmExe = Find-Binary "alertmanager.exe" @(
    (Join-Path $ProjectRoot "bin\alertmanager\alertmanager.exe"),
    (Join-Path $ProjectRoot "bin\alertmanager.exe"),
    "C:\Program Files\Alertmanager\alertmanager.exe"
)
if ($AmExe) {
    $AmCfg = Join-Path $ProjectRoot "alertmanager\alertmanager.windows.yml"
    $AmData = Join-Path $DataDir "alertmanager"
    Start-TrackedProcess -Name "alertmanager" -Port $AmPort -FilePath $AmExe -ArgumentList @(
        "--config.file=`"$AmCfg`"",
        "--storage.path=`"$AmData`"",
        "--web.listen-address=127.0.0.1:$AmPort"
    )
} else {
    Write-Log "alertmanager.exe not installed yet (skipping)." "WARN"
}

# 4. Prometheus (:9090)
$PromPort = if ($env:PROMETHEUS_PORT) { [int]$env:PROMETHEUS_PORT } else { 9090 }
$PromExe = Find-Binary "prometheus.exe" @(
    (Join-Path $ProjectRoot "bin\prometheus\prometheus.exe"),
    (Join-Path $ProjectRoot "bin\prometheus.exe"),
    "C:\Program Files\Prometheus\prometheus.exe"
)
if ($PromExe) {
    $PromCfg = Join-Path $ProjectRoot "prometheus\prometheus.windows.yml"
    $PromData = Join-Path $DataDir "prometheus"
    $Retention = if ($env:PROMETHEUS_RETENTION_TIME) { $env:PROMETHEUS_RETENTION_TIME } else { "15d" }
    Start-TrackedProcess -Name "prometheus" -Port $PromPort -FilePath $PromExe -ArgumentList @(
        "--config.file=`"$PromCfg`"",
        "--storage.tsdb.path=`"$PromData`"",
        "--storage.tsdb.retention.time=$Retention",
        "--web.listen-address=127.0.0.1:$PromPort",
        "--web.enable-lifecycle"
    )
} else {
    Write-Log "prometheus.exe not installed yet (skipping)." "WARN"
}

# 5. Grafana (:3000)
$GrafPort = if ($env:GRAFANA_PORT) { [int]$env:GRAFANA_PORT } else { 3000 }
$GrafExe = Find-Binary "grafana-server.exe" @(
    (Join-Path $ProjectRoot "bin\grafana\bin\grafana-server.exe"),
    "C:\Program Files\GrafanaLabs\grafana\bin\grafana-server.exe"
)
$GrafArgsPrefix = @()
if (-not $GrafExe) {
    $GrafExe = Find-Binary "grafana.exe" @(
        (Join-Path $ProjectRoot "bin\grafana\bin\grafana.exe"),
        "C:\Program Files\GrafanaLabs\grafana\bin\grafana.exe"
    )
    if ($GrafExe) { $GrafArgsPrefix = @("server") }
}
if ($GrafExe) {
    $GrafHome = Split-Path -Parent (Split-Path -Parent $GrafExe)
    $GrafData = Join-Path $DataDir "grafana"
    $GrafProv = Join-Path $ProjectRoot "grafana\windows\provisioning"
    $env:DASHBOARDS_PATH = Join-Path $ProjectRoot "grafana\dashboards"
    $env:GF_USERS_ALLOW_SIGN_UP = "false"
    $env:GF_SERVER_HTTP_ADDR = "127.0.0.1"
    $env:GF_SERVER_HTTP_PORT = "$GrafPort"
    if ($env:GRAFANA_ADMIN_USER) { $env:GF_SECURITY_ADMIN_USER = $env:GRAFANA_ADMIN_USER }
    if ($env:GRAFANA_ADMIN_PASSWORD) { $env:GF_SECURITY_ADMIN_PASSWORD = $env:GRAFANA_ADMIN_PASSWORD }

    $GrafArgs = $GrafArgsPrefix + @(
        "--homepath=`"$GrafHome`"",
        "cfg:paths.data=`"$GrafData`"",
        "cfg:paths.logs=`"$LogDir`"",
        "cfg:paths.plugins=`"$GrafData\plugins`"",
        "cfg:paths.provisioning=`"$GrafProv`""
    )
    Start-TrackedProcess -Name "grafana" -Port $GrafPort -FilePath $GrafExe -WorkingDirectory $GrafHome -ArgumentList $GrafArgs
} else {
    Write-Log "grafana-server.exe / grafana.exe not installed yet (skipping)." "WARN"
}

Start-Sleep -Seconds 2
& (Join-Path $PSScriptRoot "check_monitoring.ps1")
