# Runs "manage.py build_summaries" every minute, so the dashboards show new activity.
# The dashboards read daily totals, and this command builds them from the raw events.
#
#   .\monitoring-platform\scripts\schedule_summaries.ps1            create the task (runs as you, only while you are signed in)
#   .\monitoring-platform\scripts\schedule_summaries.ps1 -Remove    delete the task
#
# For a real server use the server's own scheduler (cron or a systemd timer) with the same command.

param([switch]$Remove)

$ErrorActionPreference = "Stop"
$TaskName = "WinAgent-BuildSummaries"
$Server = Split-Path -Parent $PSScriptRoot          # monitoring-platform\
$Python = Join-Path $Server ".venv\Scripts\python.exe"

if ($Remove) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Removed the $TaskName task."
    exit 0
}

if (-not (Test-Path $Python)) { throw "Virtual environment not found. Create it in monitoring-platform\.venv first (see monitoring-platform\README.md)." }

# manage.py uses the local settings, the same as the development server. A real server uses its own environment instead.
$Command = "`"$Python`" manage.py build_summaries"
$Action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c $Command" -WorkingDirectory $Server
$Trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1)
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 4) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Force | Out-Null
Write-Host "Created the $TaskName task. It runs build_summaries every minute while you are signed in."
Write-Host "Remove it with: .\monitoring-platform\scripts\schedule_summaries.ps1 -Remove"
