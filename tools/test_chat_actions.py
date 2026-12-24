"""Check intent recognition in the built SD Studio assembly without changing preferences."""
import base64,subprocess
from pathlib import Path

SCRIPT = r"""
$ErrorActionPreference="Stop"
$assembly=[Reflection.Assembly]::LoadFrom((Resolve-Path 'bin/Release/SD Studio.exe'))
$flags=[Reflection.BindingFlags]'NonPublic,Static'
$intent=$assembly.GetType('StudioClone').GetMethod('ChatShortcut',$flags)
$reply=$assembly.GetType('AssistantReply')
$labels=$reply.GetField('Labels',$flags).GetValue($null)
$parse=$reply.GetMethod('Parse',$flags)
$field=$reply.GetField('Action','NonPublic,Instance')
foreach($key in $labels.Keys){
    $name=$labels[$key]
    foreach($request in @("Mở $name","Xem $name nhé!","Chuyển sang $name")){
        if($intent.Invoke($null,@($request)) -ne $key){throw $request}
    }
    $json=ConvertTo-Json @{action=$key}
    if($field.GetValue($parse.Invoke($null,@([string]$json))) -ne $key){throw $key}
}
foreach($request in @("Đừng mở Kho","Mở kho video và xóa tệp","Tên phim có chữ mở kho video","Mở TTS rồi ghi đè","Mở kho video không?")){
    if($intent.Invoke($null,@($request))){throw $request}
}
foreach($request in @("Mở Kho","Xem danh sách các video đã tải","mo kho video nhe")){
    if($intent.Invoke($null,@($request)) -ne 'open-library'){throw $request}
}
if($field.GetValue($parse.Invoke($null,@('{"action":"unknown"}')))){throw 'unknown'}
Write-Output "OK $($labels.Count) actions, 3 phrasings each, aliases and negative cases"
"""
if __name__=="__main__":
    subprocess.run(["powershell.exe","-NoProfile","-EncodedCommand",base64.b64encode(SCRIPT.encode("utf-16le")).decode()],check=True,cwd=Path(__file__).resolve().parents[1])
