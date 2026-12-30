# Create the bootstrap EXE. Publishing is a separate operation.
param(
    [Parameter(Mandatory)][uri]$Feed,
    [Parameter(Mandatory)][ValidatePattern('^\d{1,8}(\.\d{1,8}){3}$')][string]$Version
)
$ErrorActionPreference='Stop'
if (!$Feed.IsAbsoluteUri -or $Feed.Scheme -ne 'https' -or $Feed.UserInfo -or $Feed.Query -or $Feed.Fragment) {
    throw 'Use an HTTPS feed directory without credentials, query, or fragment.'
}
Push-Location (Join-Path $PSScriptRoot '..\..')
try {
    python -B -X utf8 tools/setup/test_release.py
    if ($LASTEXITCODE) { throw 'Release tests failed' }
    python -B -X utf8 tools/setup/build_feed.py studio runtime vieneu local-tts312 vision cuda
    if ($LASTEXITCODE) { throw 'Failed to package SD Studio' }
    python -B -X utf8 tools/setup/build_feed.py sign $Version
    if ($LASTEXITCODE) { throw 'Failed to sign SD Studio' }
    $dest=(Resolve-Path -LiteralPath 'bin\Setup223').Path
    [System.IO.File]::WriteAllText((Join-Path $dest 'endpoint.txt'),$Feed.AbsoluteUri)
    $options=@('--onefile','--windowed','--noconfirm','--name','SD Studio Setup',
        '--icon','bin\Release\app-icon.ico','--specpath',$dest,'--distpath',$dest,'--workpath',"$dest\work",
        '--add-data',"$dest\publisher.pub;.",'--add-data',"$dest\endpoint.txt;.",'tools/setup/launcher.py')
    python -B -m PyInstaller @options
    if ($LASTEXITCODE) { throw 'Failed to build launcher' }
    Write-Output "Installer: $dest\SD Studio Setup.exe"
    Write-Output "Server files only: $dest\feed (publish release.signed last)"
} finally {
    Pop-Location
}
