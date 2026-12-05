# ADR 0008: Per-user auto-start; installer technology open

Status: **partly superseded.** Auto-start is unchanged. The installer is now chosen: a per-user Inno Setup installer (`agent/installer/winagent.iss`) that turns auto-start on during install. Code signing is still open.

Original status: accepted for POC (auto-start). Installer technology is open.

- Auto-start: `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`, value `WinAgent`. No admin rights (ASSUMPTION: TAD 13 leaves the method open).
- Installer: not chosen. The build produces a PyInstaller one-folder zip. See `build.ps1`.
