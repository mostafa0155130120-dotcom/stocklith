[CmdletBinding()]
param([switch]$CheckOnly)
$ErrorActionPreference='Stop'
$target=Join-Path $env:LOCALAPPDATA 'MalekInventory'
$desktop=[Environment]::GetFolderPath('DesktopDirectory')
$shortcut=Join-Path $desktop 'Malek.lnk'
$files=@('Malek.exe','server.py','catalog.gz','web\app.js','runtime\native\bin\pg_ctl.exe','runtime\ai\whisper-cli.exe')
foreach($file in $files) {
    if(!(Test-Path -LiteralPath (Join-Path $PSScriptRoot $file))) { throw "Missing file $file. Extract the full private Windows ZIP first." }
}
if($CheckOnly){ Write-Output "Package OK. Destination $target";return }
if(Test-Path -LiteralPath $target){throw "Existing installation at $target. Your inventory was not changed."}
if(Test-Path -LiteralPath $shortcut){throw "Desktop shortcut already exists. Your files were not changed."}
if(Test-Path -LiteralPath (Join-Path $PSScriptRoot 'data\pg\PG_VERSION')){throw "This is an active shop. Use Malek.exe here. Install only from a fresh extract on a new PC."}
New-Item -ItemType Directory -Path $target | Out-Null
Get-ChildItem -LiteralPath $PSScriptRoot -Force | Where-Object {$_.Name -notin @('data','testdata','__pycache__','.git')} | ForEach-Object {
    Copy-Item -LiteralPath $_.FullName -Destination $target -Recurse
}
$shell=New-Object -ComObject WScript.Shell
$link=$shell.CreateShortcut($shortcut)
$link.TargetPath=Join-Path $target 'Malek.exe'
$link.WorkingDirectory=$target
$link.Save()
Write-Output "Installed. Open Malek from your desktop."

