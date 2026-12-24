param([string]$Configuration='Release')
$ErrorActionPreference='Stop'
$project=Split-Path $PSScriptRoot -Parent
$python=Get-Command python -ErrorAction Stop
$output=Join-Path $project ("bin/"+$Configuration)
$work=Join-Path $project 'bin/QtRuntimeBuild'
& $python.Source -m PyInstaller --noconfirm --onedir --windowed --name SDVideoQt `
    --distpath $output --workpath $work --specpath $work `
    --add-data ((Join-Path $project "AI/comic_ocr.ps1")+";.") `
    --paths (Join-Path $project 'editor') `
    --add-data ((Join-Path $project 'editor/vieneu_voice_catalog.json')+';.') `
    --add-data ((Join-Path $project 'editor/review_context_catalog.json')+';.') `
    --icon (Join-Path $project 'assets/app-icon.ico') `
    --add-data ((Join-Path $project 'assets/studio/desktop/features/tts/assets/audio-ready.png')+';action-icons') `
    --add-data ((Join-Path $project 'assets/app-icon.ico')+';.') `
    --add-data ((Join-Path $project 'assets/studio/desktop/features/download/assets/platforms')+';platform-icons') `
    --add-data ((Join-Path $project 'assets/platform-icons')+';platform-icons') `
    --add-data ((Join-Path $project 'assets/studio/desktop/features/download/assets/platforms/hongguo.webp')+';.') `
    --add-data ((Join-Path $project 'assets/studio/desktop/assets/icons')+';action-icons') `
    (Join-Path $PSScriptRoot 'video_page.py')
if($LASTEXITCODE){throw 'Không đóng gói được Qt.'}
$exe=Join-Path $output 'SDVideoQt/SDVideoQt.exe'
if(!(Test-Path -LiteralPath $exe)){throw 'Không tìm thấy EXE Qt sau khi đóng gói.'}
Write-Output $exe

& (Join-Path $PSScriptRoot 'build_guest.ps1') -Configuration $Configuration
