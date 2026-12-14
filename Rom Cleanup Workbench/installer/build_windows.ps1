# Builds RomCleanupWorkbench.exe (PyInstaller) and its Setup (Inno Setup) for Windows (Merkliste 114).
#
#   powershell -ExecutionPolicy Bypass -File installer\build_windows.ps1 [-Version 1.0]
#
# Needs: Python with PyInstaller, Pillow and tkinter (python -m pip install pyinstaller pillow) and
# Inno Setup 6 (winget install JRSoftware.InnoSetup). Without -Version the last Git tag gives it (v0.32 -> 0.32).
# Results: installer\dist\RomCleanupWorkbench (the program folder, also as ZIP) and
# installer\Output\RomCleanupWorkbench-<version>-Setup.exe. Nothing of it belongs in the repository.
param([string]$Version = "")
$ErrorActionPreference = "Stop"
$here = $PSScriptRoot
$program = Split-Path $here -Parent

if (-not $Version) {
    $tag = (git -C $program describe --tags --abbrev=0 2>$null)
    $Version = if ($tag) { $tag.TrimStart("v") } else { "0.0" }
}
Write-Host "Rom Cleanup Workbench $Version"

$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
          "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "Inno Setup 6 is missing: winget install JRSoftware.InnoSetup" }

Push-Location $here
try {
    python -m PyInstaller --noconfirm --clean --distpath dist --workpath build RomCleanupWorkbench.spec
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
    $zip = "Output\RomCleanupWorkbench-$Version.zip"
    New-Item -ItemType Directory -Force Output | Out-Null
    if (Test-Path $zip) { Remove-Item $zip }
    Compress-Archive -Path "dist\RomCleanupWorkbench" -DestinationPath $zip
    & $iscc "/DAppVersion=$Version" RomCleanupWorkbench.iss
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }
    Get-ChildItem Output | Format-Table Name, @{n = "MB"; e = { [math]::Round($_.Length / 1MB, 1) } }
} finally {
    Pop-Location
}
