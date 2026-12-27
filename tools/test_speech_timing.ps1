# Local test with the six-second English train sample and Whisper Small.
param([string]$Sample="$PSScriptRoot/../bin/sd-guest-sample.wav")
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$out=Join-Path $root ('bin/stt-test/timing-'+[Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $out | Out-Null
& python -X utf8 "$PSScriptRoot/check_cue_mix.py" $root $Sample $out
if($LASTEXITCODE){throw 'Python cue mix'}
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
