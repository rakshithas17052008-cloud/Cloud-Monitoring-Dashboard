<#
.SYNOPSIS
    Restarts all native Windows Cloud Monitoring Dashboard services cleanly.
#>
[CmdletBinding()]
param()

& (Join-Path $PSScriptRoot "stop_monitoring.ps1")
Start-Sleep -Seconds 2
& (Join-Path $PSScriptRoot "start_monitoring.ps1")
