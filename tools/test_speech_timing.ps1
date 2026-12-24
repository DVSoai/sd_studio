# Local test with the six-second English train sample and Whisper Small.
param([string]$Sample="$PSScriptRoot/../bin/sd-guest-sample.wav")
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$out=Join-Path $root ('bin/stt-test/timing-'+[Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $out | Out-Null
$release=[Reflection.Assembly]::LoadFrom("$root/bin/Release/SD Studio.exe")
$flags=[Reflection.BindingFlags]'Static,NonPublic'
$cue=$release.GetType('SpeechCue')
$parse=$cue.GetMethod('ParseForVoice',$flags)
$mix=$release.GetType('VoiceWorkbench').GetMethod('MixCue',$flags)
$rows=$parse.Invoke($null,@(("2|00:00:06,000 --> 00:00:07,000|other||1|00:00:00,500 --> 00:00:04,500|{\an8}<b>A &amp; B</b>").Replace('|',[Environment]::NewLine)))
if($cue.GetField('Text','Instance,NonPublic').GetValue($rows[0]) -ne 'A & B'){throw 'SRT parse/order'}
$stream=[IO.File]::Create("$out/timeline.f32")
try {
    $stream.SetLength(5*44100*2*4)
    $mix.Invoke($null,@($stream,$Sample,$rows[0],'aresample=44100,aformat=channel_layouts=stereo',$out.psobject.BaseObject,[Threading.CancellationToken]::None))
    foreach($offset in @(0,4500)){
        $stream.Position=$offset*44100*2*4/1000
        $silence=New-Object byte[] 176400
        if($stream.Read($silence,0,176400) -ne 176400 -or ($silence -ne 0).Count){throw 'Silence outside cue changed'}
    }
} finally {$stream.Dispose()}
& ffmpeg.exe -v error -f f32le -ar 44100 -ac 2 -i "$out/timeline.f32" "$out/fitted.wav"
if($LASTEXITCODE){throw 'Decode mix'}
$previous=$env:RINACHI_WHISPER_VARIANT
try {
    $env:RINACHI_WHISPER_VARIANT='small'
    foreach($item in @(@('original',$Sample),@('fitted',"$out/fitted.wav"))){
        $srt="$out/$($item[0]).srt"
        & "$root/AI/runtime/python/python.exe" -I -B -X utf8 "$root/editor/review_transcribe.py" --stt "$root/AI" $item[1] $srt en
        if($LASTEXITCODE){throw 'Transcribe'}
        $text=Get-Content -LiteralPath $srt -Raw
        if($text -notmatch 'Thank you for your help'){throw 'Missing last sentence'}
        if($item[0] -eq 'original' -and $text -notmatch '00:00:04,000 --> 00:00:06,000'){throw 'Unexpected timing'}
    }
} finally {$env:RINACHI_WHISPER_VARIANT=$previous}
Write-Output "PASS $out"
