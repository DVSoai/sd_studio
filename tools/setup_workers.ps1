# Run on the packaging machine only. The portable build never installs anything system-wide.
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$runtime=Join-Path $root 'AI/runtime'
$libs=Join-Path $runtime 'worker-libs'
$tts=Join-Path $runtime 'local-tts312/Lib/site-packages'
$python=(Get-Command python.exe -ErrorAction Stop).Source
& $python -c "import sys,struct;assert sys.version_info[:2]==(3,14) and struct.calcsize('P')==8"
if($LASTEXITCODE){throw 'Build requires Python 3.14 x64.'}
if(!(Test-Path "$runtime/stt-embedded/python314.zip")){& "$PSScriptRoot/setup_whisper.ps1"}
if(!(Test-Path "$libs/edge_tts/__init__.py")){
    & $python -B -m pip install --only-binary=:all: --no-compile --target $libs -r "$PSScriptRoot/worker-requirements.txt"
    if($LASTEXITCODE){throw 'Worker packages failed.'}
}
if(!(Test-Path "$libs/piper/__init__.py")){
    # The worker shares the portable RapidOCR copy of onnxruntime.
    & $python -B -m pip install --no-deps --only-binary=:all: --no-compile --target $libs piper-tts==1.3.0
    if($LASTEXITCODE){throw 'Piper runtime failed.'}
}
if((Test-Path "$runtime/local-tts312/python.exe") -and !(Test-Path "$tts/sentencepiece/__init__.py")){
    & $python -B -m pip install --no-deps --only-binary=:all: --no-compile --platform=win_amd64 --python-version=312 --target $tts sentencepiece==0.2.1
    if($LASTEXITCODE){throw 'M2M100 runtime failed.'}
}
& $python -B -X utf8 "$PSScriptRoot/stage_workers.py"
if($LASTEXITCODE){throw 'Staging embedded workers failed.'}
