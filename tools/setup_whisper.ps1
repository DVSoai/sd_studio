# Prepare private Windows x64 Whisper packages on a build machine only.
$ErrorActionPreference = 'Stop'
$ai = Join-Path (Split-Path $PSScriptRoot -Parent) 'AI'
$runtime = Join-Path $ai 'runtime'
$python = Join-Path $runtime 'stt-embedded/python.exe'
$lib = Join-Path $ai 'lib'
[IO.Directory]::CreateDirectory($runtime) | Out-Null
if (!(Test-Path -LiteralPath $python)) {
    $archive = Join-Path $runtime 'python-3.14.3-embed-amd64.zip'
    Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.14.3/python-3.14.3-embed-amd64.zip' -OutFile $archive
    if ((Get-FileHash $archive).Hash -ne 'AD4961A479DEDBEB7C7D113253F8DB1B1935586B73C27488712BEEC4F2C894E6') {
        throw 'Unexpected embedded Python archive'
    }
    Expand-Archive -LiteralPath $archive -DestinationPath (Split-Path $python -Parent)
}
function Install-WhisperPackages([string]$Folder, [string[]]$Packages) {
    & python -m pip install --only-binary=:all: --python-version 3.14 --platform win_amd64 --implementation cp --abi cp314 --target $Folder --no-compile --no-deps @Packages
    if ($LASTEXITCODE) {throw "Failed to install Whisper dependencies in $Folder"}
}
if (!(Test-Path "$lib/faster_whisper/__init__.py")) {
    & python -m pip install --only-binary=:all: --python-version 3.14 --platform win_amd64 --implementation cp --abi cp314 --target $lib --no-compile ctranslate2==4.9.4 tokenizers==1.0.0 numpy==2.5.5 huggingface-hub==2.8.0 tqdm
    if ($LASTEXITCODE) {throw 'Failed to install Whisper dependencies'}
    Install-WhisperPackages $lib @('faster-whisper==1.2.1')
}
if (!(Test-Path "$runtime/stt-vad/onnxruntime/__init__.py")) {
    Install-WhisperPackages "$runtime/stt-vad" @('onnxruntime==1.31.1','flatbuffers==25.12.19','protobuf==7.36.2')
}
if (!(Test-Path "$runtime/stt-gpu/nvidia/cublas/bin/cublas64_12.dll")) {
    Install-WhisperPackages "$runtime/stt-gpu" @('nvidia-cublas-cu12==12.9.2.10')
}
& $python -I -B -c "import sys,types;sys.path.insert(0,sys.argv[1]);import ctranslate2,numpy,tokenizers;sys.modules['av']=types.ModuleType('av');from faster_whisper import WhisperModel" $lib
if ($LASTEXITCODE) {throw 'Whisper runtime check failed'}
