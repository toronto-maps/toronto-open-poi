$taskName   = "kk-TorontoOpenPoi"
$projectDir = $PSScriptRoot
$logFile    = "$projectDir\logs\scheduler.log"

if (-not (Test-Path "$projectDir\logs")) {
    New-Item -ItemType Directory -Path "$projectDir\logs" | Out-Null
}

$action = New-ScheduledTaskAction `
    -Execute "cmd.exe" `
    -Argument "/c `"`"$projectDir\run-scheduled.cmd`" >> `"$logFile`" 2>&1`""

# Tuesday 10:00: after the parks layers, and before ontario-address-changes updates
# the gazetteer this build reads (kk-ontario-update, daily at 11:00).
$trigger  = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Tuesday -At "10:00"
# Retries live in run-scheduled.cmd; the 3-hour limit leaves room for them.
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours 3) -StartWhenAvailable `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 30)

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -Force

Write-Host "Scheduled '$taskName' to run Tuesdays at 10:00."
Write-Host "Log: $logFile"
