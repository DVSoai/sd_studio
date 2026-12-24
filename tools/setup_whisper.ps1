# Prepare only the SD Studio recognition runtime. Install models in Resource Center.
$ErrorActionPreference = 'Stop'
$ai = Join-Path (Split-Path $PSScriptRoot -Parent) 'AI'
$runtime = Join-Path $ai 'runtime'
$python = Join-Path $runtime 'python/python.exe'
$lib = Join-Path $ai 'lib'
if (!(Test-Path -LiteralPath $python)) {
    & python -m venv --without-pip $runtime
    if ($LASTEXITCODE) { throw 'Failed to create speech runtime' }
    New-Item -ItemType Directory -Force (Split-Path $python -Parent) | Out-Null
    Copy-Item -LiteralPath (Join-Path $runtime 'Scripts/python.exe') -Destination $python
}
& python -m pip --python $python install --target $lib --only-binary=:all: ctranslate2==4.9.4 tokenizers==1.0.0 numpy==2.5.5 huggingface-hub tqdm
if ($LASTEXITCODE) { throw 'Failed to install Whisper dependencies' }
& python -m pip --python $python install --target $lib --no-deps faster-whisper==1.2.1
if ($LASTEXITCODE) { throw 'Failed to install Faster-Whisper' }
& $python -I -B -c "import sys,types;sys.path.insert(0,sys.argv[1]);import ctranslate2,numpy,tokenizers;sys.modules['av']=types.ModuleType('av');from faster_whisper import WhisperModel" $lib
if ($LASTEXITCODE) { throw 'Whisper runtime check failed' }
