param([string]$Configuration='Release')
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$release=Join-Path $root "bin/$Configuration"
$exe=Join-Path $release 'SD Studio.exe'
$dir=Join-Path $root ('bin/boot-test-'+[Guid]::NewGuid().ToString('N'))
[IO.Directory]::CreateDirectory($dir)|Out-Null
$start=[Diagnostics.ProcessStartInfo]::new($exe)
$start.UseShellExecute=$false
$start.WorkingDirectory=$dir
$start.EnvironmentVariables['LOCALAPPDATA']=$dir
$start.EnvironmentVariables.Remove('PYTHONPATH')
$start.EnvironmentVariables.Remove('PYTHONHOME')
$p=[Diagnostics.Process]::Start($start)
$end=[datetime]::UtcNow.AddSeconds(45)
while([datetime]::UtcNow -lt $end){
    $p.Refresh()
    if($p.HasExited){throw "Early exit $($p.ExitCode)"}
    if($p.MainWindowTitle -eq 'SD Studio' -and $p.Responding){break}
    if($p.MainWindowTitle -like '*Unhandled exception*'){break}
    Start-Sleep -Milliseconds 250
}
Start-Sleep -Seconds 3
$p.Refresh()
Write-Output "PID $($p.Id) title=$($p.MainWindowTitle) responding=$($p.Responding)"
$ready=($p.MainWindowTitle -eq 'SD Studio' -and $p.Responding -and !$p.HasExited)
if(!$p.HasExited -and $p.MainWindowHandle -ne 0){[void]$p.CloseMainWindow()}
if(!$p.WaitForExit(15000)){throw 'Test window did not close'}
if(!$ready -or $p.ExitCode -ne 0){throw "Startup failed, code $($p.ExitCode)"}
'PASS: Release startup and shutdown'
