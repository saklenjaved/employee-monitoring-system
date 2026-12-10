# Starts the development server on http://127.0.0.1:8000/ and refuses to start if another server already uses the port.
# Run from the repo root: .\monitoring-platform\scripts\start_local.ps1
#
# Why: on Windows a second "runserver" can share the port with an old one, and then some requests go to the
# old server (which may have old settings, for example mail). Stop the old server first.

$ErrorActionPreference = "Stop"
$Server = Split-Path -Parent $PSScriptRoot          # monitoring-platform\
$Python = Join-Path $Server ".venv\Scripts\python.exe"
$Port = 8000

if (-not (Test-Path $Python)) { throw "Virtual environment not found. Run .\monitoring-platform\scripts\setup_local.ps1 first." }

$listeners = netstat -ano | Select-String ":$Port\s" | Select-String "LISTENING"
if ($listeners) {
    $owner = ($listeners[0].Line.Trim() -split "\s+")[-1]
    throw "Port $Port is already in use by process $owner. Close the terminal that runs the old server, or stop that process, then run this script again."
}

# The installed Windows agent connects to the HTTPS API on port 8443, not to this server. Without that API a new
# PC cannot register, so the Employee Dashboard never shows the approval (password) card. It opens in its own
# window and keeps running until that window is stopped with Ctrl+C.
if (netstat -ano | Select-String ":8443\s" | Select-String "LISTENING") {
    Write-Host "The agent API is already running on port 8443."
} else {
    $AgentApi = Join-Path $PSScriptRoot "run_https.ps1"
    Start-Process -FilePath "powershell.exe" -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-File", "`"$AgentApi`"")
    Write-Host "Started the agent API (https://127.0.0.1:8443/) in a new window. Keep that window open."
}

Push-Location $Server
# runserver also builds the dashboard totals by itself, every 15 seconds.
try {
    # --insecure serves the CSS and scripts when DJANGO_DEBUG=0. This script is for a developer computer only.
    & $Python manage.py runserver "127.0.0.1:$Port" --insecure
}
finally {
    Pop-Location
}
