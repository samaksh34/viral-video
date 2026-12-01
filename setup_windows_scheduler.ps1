<#
.SYNOPSIS
Registers a Windows Task Scheduler job ("HiddenAtlas_TwiceDaily") with weekday-optimized
2x/day triggers for peak YouTube Shorts reach and engagement (IST / +05:30 local time):
  - Mon-Thu: 17:00 & 21:00 (after work/school + global prime evening)
  - Friday:  15:30 & 20:30 (early weekend scroll + Friday night peak)
  - Sat-Sun: 11:00 & 19:30 (weekend morning + Sunday/Saturday evening peak)
.EXAMPLE
powershell -ExecutionPolicy Bypass -File setup_windows_scheduler.ps1
#>
param(
    [string]$TaskName = "HiddenAtlas_TwiceDaily"
)

$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BatPath = Join-Path $ProjectDir "run_daily.bat"

$Action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$BatPath`"" -WorkingDirectory $ProjectDir

$Triggers = @(
    # Monday - Thursday (17:00 & 21:00 local time)
    (New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday -At "17:00"),
    (New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday -At "21:00"),
    # Friday (15:30 & 20:30 local time)
    (New-ScheduledTaskTrigger -Weekly -DaysOfWeek Friday -At "15:30"),
    (New-ScheduledTaskTrigger -Weekly -DaysOfWeek Friday -At "20:30"),
    # Saturday - Sunday (11:00 & 19:30 local time)
    (New-ScheduledTaskTrigger -Weekly -DaysOfWeek Saturday,Sunday -At "11:00"),
    (New-ScheduledTaskTrigger -Weekly -DaysOfWeek Saturday,Sunday -At "19:30")
)

$Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1)

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Triggers `
    -Settings $Settings `
    -Description "Hidden Atlas automated 2x/day weekday-optimized YouTube Shorts generator and uploader" `
    -Force

Write-Host "Scheduled task '$TaskName' registered with 2x/day weekday-optimized triggers:"
Write-Host "  Mon-Thu : 17:00 & 21:00"
Write-Host "  Friday  : 15:30 & 20:30"
Write-Host "  Sat-Sun : 11:00 & 19:30"
