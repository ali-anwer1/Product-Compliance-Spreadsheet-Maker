# Creates a "Compliance Agent" shortcut on the desktop that starts the window with the project's venv
# (pythonw.exe - no console window). Run once from the project folder:
#     powershell -ExecutionPolicy Bypass -File tools\make_shortcut.ps1
# Run it again after moving the project folder.

$root = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $root ".venv\Scripts\pythonw.exe"
$script = Join-Path $root "Compliance Agent.pyw"
$icon = Join-Path $root "app\gui\icon.ico"

if (-not (Test-Path $pythonw)) { Write-Error "Not found: $pythonw - create the venv first (see README, Setup)."; exit 1 }
if (-not (Test-Path $script)) { Write-Error "Not found: $script"; exit 1 }

$desktop = [Environment]::GetFolderPath("Desktop")   # also a OneDrive-redirected desktop
$link = Join-Path $desktop "Compliance Agent.lnk"
$shell = New-Object -ComObject WScript.Shell
$s = $shell.CreateShortcut($link)
$s.TargetPath = $pythonw
$s.Arguments = '"' + $script + '"'
$s.WorkingDirectory = $root
$s.Description = "Compliance Agent - product compliance against client requirements"
if (Test-Path $icon) { $s.IconLocation = "$icon,0" }
$s.Save()
Write-Host "Shortcut created: $link"
