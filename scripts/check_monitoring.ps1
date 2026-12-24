<#
.SYNOPSIS
    Checks process/port health and HTTP endpoints for all native Windows monitoring services.
#>
[CmdletBinding()]
param()

$GrafPort = if ($env:GRAFANA_PORT) { [int]$env:GRAFANA_PORT } else { 3000 }
$Checks = @(
    @{ Name = "Python Exporter";  Port = 8000; Url = "http://127.0.0.1:8000/health" },
    @{ Name = "Windows Exporter"; Port = 9182; Url = "http://127.0.0.1:9182/metrics" },
    @{ Name = "Prometheus";       Port = 9090; Url = "http://127.0.0.1:9090/-/healthy" },
    @{ Name = "Alertmanager";     Port = 9093; Url = "http://127.0.0.1:9093/-/healthy" },
    @{ Name = "Grafana";          Port = $GrafPort; Url = "http://127.0.0.1:$GrafPort/api/health" }
)

Write-Host ""
Write-Host "=== Cloud Monitoring Dashboard Status ===" -ForegroundColor Cyan
$results = foreach ($c in $Checks) {
    $listening = [bool](Get-NetTCPConnection -LocalPort $c.Port -State Listen -ErrorAction SilentlyContinue)
    $httpStatus = "DOWN"
    if ($listening) {
        try {
            $resp = Invoke-WebRequest -Uri $c.Url -UseBasicParsing -TimeoutSec 3
            $httpStatus = "OK ($($resp.StatusCode))"
        } catch {
            $httpStatus = "ERR"
        }
    }
    [PSCustomObject]@{
        Service   = $c.Name
        Port      = $c.Port
        Listening = if ($listening) { "YES" } else { "NO" }
        Health    = $httpStatus
        Endpoint  = $c.Url
    }
}
$results | Format-Table -AutoSize
