param([Parameter(Mandatory=$true)][string]$InputFile,[Parameter(Mandatory=$true)][string]$OutputFile,[switch]$Regions,[string]$Language="auto")
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$null=[Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null=[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
$null=[Windows.Media.Ocr.OcrResult, Windows.Foundation, ContentType=WindowsRuntime]
$null=[Windows.Media.Ocr.OcrLine, Windows.Foundation, ContentType=WindowsRuntime]
$null=[Windows.Media.Ocr.OcrWord, Windows.Foundation, ContentType=WindowsRuntime]
$transform=[System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.IsGenericMethodDefinition -and $_.GetParameters().Count -eq 1 -and
  $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
} | Select-Object -First 1
function Await-Operation($op,[Type]$result) {
  $task=$transform.MakeGenericMethod($result).Invoke($null,@($op))
  $task.GetAwaiter().GetResult()
}
$file=Await-Operation ([Windows.Storage.StorageFile]::GetFileFromPathAsync([IO.Path]::GetFullPath($InputFile))) ([Windows.Storage.StorageFile])
$stream=Await-Operation ($file.OpenAsync([Windows.Storage.FileAccessMode, Windows.Storage, ContentType=WindowsRuntime]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
try{
  $decoder=Await-Operation ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
  $bitmap=Await-Operation ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
  try{
    $engine=[Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
    if($Language -ne "auto"){
      $null=[Windows.Globalization.Language, Windows.Globalization, ContentType=WindowsRuntime]
      $engine=[Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new($Language))
    }
    if($null -eq $engine){throw 'No Windows OCR language is installed.'}
    if($bitmap.PixelWidth -gt [Windows.Media.Ocr.OcrEngine]::MaxImageDimension -or $bitmap.PixelHeight -gt [Windows.Media.Ocr.OcrEngine]::MaxImageDimension){throw 'Image exceeds Windows OCR dimensions.'}
    $result=Await-Operation ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
    $content=$result.Lines.Text -join [Environment]::NewLine
    if($Regions){
      $texts=@($result.Lines.Text);$idx=0;$lines=@(foreach($line in $result.Lines){
        $words=@(foreach($word in $line.Words){
          $b=$word.BoundingRect
          @{x=$b.X;y=$b.Y;w=$b.Width;h=$b.Height}
        })
        @{text=$texts[$idx];words=$words};$idx++
      })
      $content=ConvertTo-Json -InputObject $lines -Depth 5 -Compress
    }
    [IO.File]::WriteAllText($OutputFile,$content,[Text.UTF8Encoding]::new($false))
  }finally{$bitmap.Dispose()}
}finally{$stream.Dispose()}
