<#
.SYNOPSIS
Registers a Windows Task Scheduler job to run Hidden Atlas automated Short creation & upload daily.
.EXAMPLE
powershell -ExecutionPolicy Bypass -File setup_windows_scheduler.ps1 -RunTime "18:30"
#>
param(
    [string]$TaskName = "HiddenAtlas_DailyShort",
    [string]$RunTime = "18:30"
)

$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BatPath = Join-Path $ProjectDir "run_daily.bat"

$Action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$BatPath`"" -WorkingDirectory $ProjectDir
$Trigger = New-ScheduledTaskTrigger -Daily -At $RunTime
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Description "Hidden Atlas automated YouTube Shorts generator and uploader" -Force
Write-Host "Scheduled task '$TaskName' registered to run daily at $RunTime."
