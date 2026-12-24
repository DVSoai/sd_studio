param([ValidateSet('Release','Recovered','AutoProgress','AutoBoard','AutoReview','AutoWiring','AutoWireEdit','AutoReviewTrace','AutoCapCutWeb','TtsParity','CapCutParity','CapCutAudio','EditVideoLayout','EditVideoParity','VideoTransform','VideoPresets','VideoPresetParity','EditWaveParity','EditAudioLayer','EditTextParity','EditTextAdvanced','EditCropSubtitles','EditMusicWaveform','EditTransitions','StandaloneIcons','EditVisualEffects','EditVideoAudit','EditVideoAuditShort','EditVideoGroups','EditVideoTransformLayout','EditVideoPreviewToolbar','EditVideoSpeechSidebar','EditVideoRecording','EditVideoAutosave','EditVideoLayerOrder','ResourcesAudit','ResourceInstallers','MangaCpuLive','MangaPageLive','AiConfiguration','AiWebFallback','DubbingSettings','ComicSettings','DubbingForm','DubbingAudit','DubbingVieNeu','DubbingLogic','DubbingCapCutConnection','CapCutCatalog','CapCutVoiceCatalog','ComicSettingsV190','ReviewSettingsV190','TtsSettingsV190','SubtitleSettingsV190','DownloadSettingsV190','McpSettingsV190','McpWindowV190','KhoV190','MangaShelfV190','MangaChapterV190','RnvV190','RnvV191','RnvKey191','CapCutStream191','CapCutKuwacomV1','CapCutDirect192','CapCutDirect197','CapCutRoutes197')][string]$Configuration='Release')
$ErrorActionPreference='Stop'
$compiler=Join-Path $env:windir 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
$speech=Get-ChildItem (Join-Path $env:windir 'Microsoft.NET/assembly/GAC_MSIL/System.Speech') -Recurse -Filter System.Speech.dll |Select-Object -First 1
$out=Join-Path $PSScriptRoot "bin/$Configuration"
[IO.Directory]::CreateDirectory($out)|Out-Null
$sources=@(Get-ChildItem (Join-Path $PSScriptRoot 'src') -Filter *.cs -Recurse |ForEach-Object FullName)
$catalog=Join-Path $out 'capcut-voice-catalog.json'
& python.exe -I -B (Join-Path $PSScriptRoot 'editor/capcut_voice_catalog.py') $catalog
if($LASTEXITCODE){throw 'CapCut catalog generation failed'}
& $compiler /nologo /target:winexe "/out:$out/SD Studio.exe" "/win32icon:$(Join-Path $PSScriptRoot 'assets/app-icon.ico')" "/resource:$catalog,CapCutVoiceCatalog.json" "/reference:$($speech.FullName)" /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /reference:System.IO.Compression.dll /reference:System.Web.Extensions.dll /reference:System.Security.dll $sources
if($LASTEXITCODE){throw 'Build failed'}
Copy-Item (Join-Path $PSScriptRoot "assets/app-icon.ico") $out -Force
$platformIcons=Join-Path $PSScriptRoot 'assets/platform-icons'
if(Test-Path -LiteralPath $platformIcons){
    $iconOut=Join-Path $out 'platform-icons'
    [IO.Directory]::CreateDirectory($iconOut)|Out-Null
    foreach($site in 'facebook','youtube','tiktok'){
        Copy-Item (Join-Path $PSScriptRoot "assets/studio/desktop/features/download/assets/platforms/$site.svg") $iconOut -Force
    }
    Get-ChildItem -LiteralPath $platformIcons -File -Filter *.png | ForEach-Object {Copy-Item -LiteralPath $_.FullName -Destination $iconOut -Force}
}
$qtSource=Join-Path $PSScriptRoot 'qt_video'
if($Configuration -eq 'Release'){
    $guest=Join-Path $out 'SDGeminiQt/SDGeminiQt.exe'
    $inputs=Get-Item "$qtSource/gemini_guest.py","$qtSource/build_guest.ps1"
    if(!(Test-Path -LiteralPath $guest) -or ($inputs | Where-Object LastWriteTimeUtc -gt (Get-Item $guest).LastWriteTimeUtc)){
        & "$qtSource/build_guest.ps1" -Configuration $Configuration
    }
}
if(Test-Path -LiteralPath $qtSource){
    $qtTarget=Join-Path $out 'qt_video'
    [IO.Directory]::CreateDirectory($qtTarget)|Out-Null
    foreach($name in @('video_page.py','link_dialog.py','transfer_dialog.py','qt_host.py','studio_workspace.py','assistant_chat.py','general_settings.py','dubbing_settings.py','review_settings.py','tts_settings.py','tts_page.py','stt_page.py','automation_page.py','auto_canvas.py','auto_dialogs.py','subtitle_page.py','subtitle_document.py','subtitle_canvas.py','resource_center.py','voice_profiles.py','gpu_monitor.py','manga_sources.py','manga_library.py','manga_page.py','comic_page.py','comic_engine.py','comic_brush.py')){
        Copy-Item -LiteralPath (Join-Path $qtSource $name) -Destination (Join-Path $qtTarget $name) -Force
    }
}
Copy-Item "$PSScriptRoot/AI/comic_ocr.ps1" $qtTarget -Force
$comic=Join-Path $out 'ComicOCR'
[IO.Directory]::CreateDirectory($comic)|Out-Null
Copy-Item "$qtSource/comic_rapid.py" $comic -Force
Copy-Item "$qtSource/comic_clean.py","$PSScriptRoot/editor/manga_ocr_worker.py" $comic -Force
if(!(Test-Path "$comic/ocrdeps/rapidocr_onnxruntime")){
    if(Test-Path "$PSScriptRoot/bin/ocrdeps/rapidocr_onnxruntime"){
        Copy-Item "$PSScriptRoot/bin/ocrdeps" $comic -Recurse
    }else{
        & python -m pip install --only-binary=:all: --target "$comic/ocrdeps" -r "$qtSource/requirements-comic.txt"
        if($LASTEXITCODE){throw "RapidOCR setup failed"}
    }
}
$categoryMark='assets/studio/desktop/features/download/assets/platforms/hongguo.webp'
[IO.Directory]::CreateDirectory((Split-Path (Join-Path $out $categoryMark)))|Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot $categoryMark) -Destination (Join-Path $out $categoryMark) -Force
$originalActionIcons=Join-Path $PSScriptRoot 'assets/studio/desktop/assets/icons'
if(Test-Path -LiteralPath $originalActionIcons){
    $actionTarget=Join-Path $out 'action-icons'
    [IO.Directory]::CreateDirectory($actionTarget)|Out-Null
    Copy-Item (Join-Path $PSScriptRoot 'assets/studio/desktop/features/tts/assets/audio-ready.png') $actionTarget -Force
    Copy-Item "$originalActionIcons/*" -Destination $actionTarget -Recurse -Force
}
$plugin=Join-Path $out 'VideoPlugins/WeTV/yt_dlp_plugins/extractor'
[IO.Directory]::CreateDirectory($plugin)|Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'src/Tools/WeTV/yt_dlp_plugins/extractor/wetv.py') -Destination $plugin -Force
$bridgeSource=Join-Path $PSScriptRoot 'src/Tools/HongguoBridge'
$bridgeTarget=Join-Path $out 'HongguoBridge'
if(Test-Path -LiteralPath $bridgeSource){
    [IO.Directory]::CreateDirectory($bridgeTarget)|Out-Null
    $hgTools=Join-Path $PSScriptRoot 'tools/Hongguo'
    $sdk=Join-Path $hgTools 'node_modules/openhongguo'
    if (!(Test-Path "$sdk/dist/openhongguo.wasm") -or
        (Get-Content "$sdk/package.json" -Raw | ConvertFrom-Json).version -ne (Get-Content "$hgTools/package.json" -Raw | ConvertFrom-Json).dependencies.openhongguo) {
        npm.cmd ci --prefix $hgTools --ignore-scripts --no-audit --no-fund
        if ($LASTEXITCODE) {throw 'Missing Hongguo runtime'}
    }
    $hgModules=Join-Path $bridgeTarget 'node_modules'
    [IO.Directory]::CreateDirectory($hgModules)|Out-Null
    Copy-Item -LiteralPath $sdk -Destination $hgModules -Recurse -Force
    $animeTools=Join-Path $PSScriptRoot 'tools/Anime'
    if (!(Test-Path (Join-Path $animeTools 'node_modules/playwright-core/index.js'))) {
        npm.cmd ci --prefix $animeTools --ignore-scripts --no-audit --no-fund
        if ($LASTEXITCODE) {throw 'Anime player dependency missing'}
    }
    $animeTarget=Join-Path $bridgeTarget 'Anime'
    [IO.Directory]::CreateDirectory($animeTarget)|Out-Null
    Copy-Item -LiteralPath (Join-Path $animeTools 'public-playlist.cjs') -Destination $animeTarget -Force
    Copy-Item -LiteralPath (Join-Path $animeTools 'node_modules') -Destination $animeTarget -Recurse -Force
    Get-ChildItem -LiteralPath $bridgeSource -File |ForEach-Object {Copy-Item -LiteralPath $_.FullName -Destination $bridgeTarget -Force}
}











