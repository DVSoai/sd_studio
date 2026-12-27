param([string]$Configuration='Release')
$ErrorActionPreference='Stop'
$project=Split-Path $PSScriptRoot -Parent
$python=Get-Command python -ErrorAction Stop
$output=Join-Path $project ("bin/"+$Configuration)
$work=Join-Path $project 'bin/QtRuntimeBuild'
& $python.Source -m PyInstaller --noconfirm --onedir --console --name SDGeminiQt `
    --distpath $output --workpath $work --specpath $work `
    --paths (Join-Path $project "editor") `
    --icon (Join-Path $project 'assets/app-icon.ico') `
    (Join-Path $PSScriptRoot 'gemini_guest.py')
if($LASTEXITCODE){throw 'Không đóng gói được Gemini Qt.'}
