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
if(Test-Path -LiteralPath $qtSource){
    $qtTarget=Join-Path $out 'qt_video'
    [IO.Directory]::CreateDirectory($qtTarget)|Out-Null
    foreach($name in @('video_page.py','link_dialog.py','transfer_dialog.py','qt_host.py','studio_workspace.py','gpu_monitor.py')){
        Copy-Item -LiteralPath (Join-Path $qtSource $name) -Destination (Join-Path $qtTarget $name) -Force
    }
}
$categoryMark='assets/studio/desktop/features/download/assets/platforms/hongguo.webp'
[IO.Directory]::CreateDirectory((Split-Path (Join-Path $out $categoryMark)))|Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot $categoryMark) -Destination (Join-Path $out $categoryMark) -Force
$originalActionIcons=Join-Path $PSScriptRoot 'assets/studio/desktop/assets/icons'
if(Test-Path -LiteralPath $originalActionIcons){
    $actionTarget=Join-Path $out 'action-icons'
    [IO.Directory]::CreateDirectory($actionTarget)|Out-Null
    Copy-Item "$originalActionIcons/*" -Destination $actionTarget -Recurse -Force
}
$plugin=Join-Path $out 'VideoPlugins/WeTV/yt_dlp_plugins/extractor'
[IO.Directory]::CreateDirectory($plugin)|Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'src/Tools/WeTV/yt_dlp_plugins/extractor/wetv.py') -Destination $plugin -Force
$bridgeSource=Join-Path $PSScriptRoot 'src/Tools/HongguoBridge'
$bridgeTarget=Join-Path $out 'HongguoBridge'
if(Test-Path -LiteralPath $bridgeSource){
    [IO.Directory]::CreateDirectory($bridgeTarget)|Out-Null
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











