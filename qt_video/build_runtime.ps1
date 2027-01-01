param([string]$Configuration='Release',[switch]$DeployOnly,[switch]$StageOnly)
if($StageOnly -and $DeployOnly){throw 'Choose one build step.'}
$ErrorActionPreference='Stop'
$project=Split-Path $PSScriptRoot -Parent
$python=Get-Command python -ErrorAction Stop
$output=Join-Path $project ("bin/"+$Configuration)
$work=Join-Path $project 'bin/QtRuntimeBuild'
if(!$DeployOnly){
# Keep the --serve protocol and the main executable in the same build.
& (Join-Path $PSScriptRoot 'build_guest.ps1') -Configuration 'QtRuntimeBuild/dist'
& $python.Source -c "from PIL import Image, ImageFilter; assert hasattr(Image, 'Resampling')"
if($LASTEXITCODE){throw 'Cần Pillow 9.1 trở lên để đóng gói công cụ tách nền ảnh.'}
& $python.Source -c "import websocket; assert hasattr(websocket,'create_connection')"
if($LASTEXITCODE){throw 'Cần cài websocket-client để chạy AI Web.'}
& $python.Source -m PyInstaller --clean --noconfirm --onedir --windowed --name 'SD Studio' --contents-directory SDStudioRuntime `
    --distpath (Join-Path $work 'dist') --workpath $work --specpath $work `
    --add-data ((Join-Path $project "AI/comic_ocr.ps1")+";.") `
    --add-data ((Join-Path $PSScriptRoot 'resource_catalog.json')+';.') `
    --paths (Join-Path $project 'editor') `
    --add-data ((Join-Path $project 'editor/title_presets.json')+';.') `
    --add-data ((Join-Path $project 'editor/music_presets.json')+';.') `
    --add-data ((Join-Path $project 'editor/vieneu_voice_catalog.json')+';.') `
    --add-data ((Join-Path $project 'editor/review_context_catalog.json')+';.') `
    --icon (Join-Path $project 'assets/app-icon.ico') `
    --add-data ((Join-Path $project 'assets/studio/desktop/features/tts/assets/audio-ready.png')+';action-icons') `
    --add-data ((Join-Path $project 'assets/studio/desktop/features/manga_download/assets/navigation')+';navigation') `
    --add-data ((Join-Path $project 'assets/studio/desktop/assets/tab-art/srt.png')+';tab-art') `
    --add-data ((Join-Path $project 'assets/studio/desktop/assets/tab-art/transcript.png')+';tab-art') `
    --add-data ((Join-Path $project 'assets/app-icon.ico')+';.') `
    --add-data ((Join-Path $project 'assets/OFL-BeVietnamPro.txt')+';.') `
    --add-data ((Join-Path $project 'assets/fast-fonts')+';fast-fonts') `
    --add-data ((Join-Path $project 'assets/effect-art')+';effect-art') `
    --add-data ((Join-Path $project 'assets/editor-icons')+';editor-icons') `
    --add-data ((Join-Path $project 'assets/studio/desktop/features/download/assets/platforms')+';platform-icons') `
    --add-data ((Join-Path $project 'assets/platform-icons')+';platform-icons') `
    --add-data ((Join-Path $project 'assets/studio/desktop/features/download/assets/platforms/hongguo.webp')+';.') `
    --add-data ((Join-Path $project 'assets/studio/desktop/assets/icons')+';action-icons') `
    (Join-Path $PSScriptRoot 'desktop_main.py')
if($LASTEXITCODE){throw 'Không đóng gói được Qt.'}
}
$stage=Join-Path $work 'dist/SD Studio'
$exe=Join-Path $output 'SD Studio.exe'
$runtime=Join-Path $output 'SDStudioRuntime'
if(!(Test-Path "$stage/SD Studio.exe") -or !(Test-Path "$stage/SDStudioRuntime")){throw 'Gói Qt chưa đủ.'}
foreach($name in 'title_presets.json','music_presets.json','review_context_catalog.json','vieneu_voice_catalog.json'){
    $source=Join-Path $project "editor/$name"
    $packed=Join-Path $stage "SDStudioRuntime/$name"
    if(!(Test-Path -LiteralPath $packed -PathType Leaf) -or
       (Get-FileHash -LiteralPath $source).Hash -ne (Get-FileHash -LiteralPath $packed).Hash){
        throw "Missing or outdated editor catalog: $name"
    }
}
& $python.Source -B -X utf8 (Join-Path $project 'tools/stage_whisper.py') (Join-Path $stage 'SDStudioRuntime')
if($LASTEXITCODE){throw 'Failed to stage portable Whisper runtime.'}
& $python.Source -B -X utf8 (Join-Path $project 'tools/stage_workers.py')
if($LASTEXITCODE){throw 'Failed to stage portable Python workers.'}
& $python.Source -B -X utf8 (Join-Path $project "tools/verify_qt_build.py") (Join-Path $stage "SD Studio.exe")
if($LASTEXITCODE){throw 'Qt inputs changed during packaging. Rebuild before deployment.'}
if($StageOnly){Write-Output $stage;return}
[IO.Directory]::CreateDirectory($output)|Out-Null
$backup=Join-Path $work ('previous-'+[guid]::NewGuid().ToString('N'))
[IO.Directory]::CreateDirectory($backup)|Out-Null
# On Windows Move-Item can leave a partially moved runtime if a worker
# holds a DLL. Use same-volume renames and roll back only completed steps.
if (Get-Process -Name 'SD Studio' -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $exe }) {
    throw 'SD Studio đang chạy. Đợi tải xong và đóng ứng dụng trước khi cập nhật.'
}
$oldRuntime=Join-Path $backup 'SDStudioRuntime'
$oldExe=Join-Path $backup 'SD Studio.exe'
$stageRuntime=Join-Path $stage 'SDStudioRuntime'
$stageExe=Join-Path $stage 'SD Studio.exe'
$guest=Join-Path $output 'SDGeminiQt'
$stageGuest=Join-Path $work 'dist/SDGeminiQt'
$oldGuest=Join-Path $backup 'SDGeminiQt'
if(!(Test-Path -LiteralPath (Join-Path $stageGuest 'SDGeminiQt.exe') -PathType Leaf)){throw 'Thiếu gói SDGeminiQt.'}
if(Get-Process -Name 'SDGeminiQt' -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq (Join-Path $guest 'SDGeminiQt.exe') }){throw 'Gemini Qt đang chạy.'}
try {
    if(Test-Path -LiteralPath $exe){[IO.File]::Move($exe,$oldExe)}
    if(Test-Path -LiteralPath $runtime){[IO.Directory]::Move($runtime,$oldRuntime)}
    if(Test-Path -LiteralPath $guest){[IO.Directory]::Move($guest,$oldGuest)}
    [IO.Directory]::Move($stageGuest,$guest)
    [IO.Directory]::Move($stageRuntime,$runtime)
    # Keep catalog result fields and the Node adapter on the same revision.
    $bridge=Join-Path $output 'HongguoBridge'
    if(Test-Path -LiteralPath $bridge -PathType Container){
        Copy-Item -LiteralPath (Join-Path $project 'src/Tools/HongguoBridge/dramabox.cjs') -Destination (Join-Path $bridge 'dramabox.cjs') -Force
    }
    [IO.File]::Move($stageExe,$exe)
} catch {
    if(!(Test-Path -LiteralPath $stageGuest) -and (Test-Path -LiteralPath $guest)){
        [IO.Directory]::Move($guest,$stageGuest)
    }
    if(Test-Path -LiteralPath $oldGuest){[IO.Directory]::Move($oldGuest,$guest)}
    if(!(Test-Path -LiteralPath $stageRuntime) -and (Test-Path -LiteralPath $runtime)){
        [IO.Directory]::Move($runtime,$stageRuntime)
    }
    if(Test-Path -LiteralPath $oldRuntime){[IO.Directory]::Move($oldRuntime,$runtime)}
    if(Test-Path -LiteralPath $oldExe){[IO.File]::Move($oldExe,$exe)}
    throw
}
# Roll back only to the most recent complete Release. Never prune a staged build.
if ($Configuration -eq 'Release' -and (Test-Path -LiteralPath $oldExe) -and (Test-Path -LiteralPath $oldRuntime -PathType Container)) {
    try {
        $base = (Get-Item -LiteralPath $work).FullName
        $expected = [IO.Path]::GetFullPath((Join-Path $project 'bin\QtRuntimeBuild'))
        if ($base -ne $expected) { throw 'Unexpected Qt build directory' }
        foreach ($dir in @($base, (Split-Path $base -Parent))) {
            if ((Get-Item -LiteralPath $dir).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked build directory' }
        }
        foreach ($prior in Get-ChildItem -LiteralPath $base -Directory -Filter 'previous-*') {
            if ($prior.Name -notmatch '^previous-[0-9a-f]{32}$' -or $prior.Name -eq (Split-Path -Leaf $backup) -or
                $prior.Parent.FullName -ne $base -or ($prior.Attributes -band [IO.FileAttributes]::ReparsePoint)) { continue }
            if ((Resolve-Path -LiteralPath $prior.FullName).ProviderPath -ne $prior.FullName) { continue }
            $items = @(Get-ChildItem -LiteralPath $prior.FullName -Force)
            if ($items | Where-Object { $_.Name -notin @('SD Studio.exe','SDStudioRuntime','SDGeminiQt') }) { continue }
            if ($items.Count -and ($items.Count -notin @(2,3) -or !(Test-Path -LiteralPath (Join-Path $prior.FullName 'SD Studio.exe') -PathType Leaf))) { continue }
            if (Get-ChildItem -LiteralPath $prior.FullName -Recurse -Force | Where-Object {
                ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $_.Extension -in @('.rnc','.rcomic','.sdproject','.sdfast','.mp4','.mov','.mkv','.srt','.wav','.db','.sqlite','.key','.hex')
            } | Select-Object -First 1) { continue }
            if (!(Test-Path -LiteralPath $oldExe) -or !(Test-Path -LiteralPath $oldRuntime)) { throw 'Backup missing' }
            Remove-Item -LiteralPath $prior.FullName -Recurse
        }
    } catch { Write-Warning "Skipped Qt build cleanup. $_" }
}
Write-Output $exe
