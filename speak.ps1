param([string]$InputFile,[string]$OutputFile)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$synth=[Windows.Media.SpeechSynthesis.SpeechSynthesizer,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]::new()
try {
 $voices=[Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices
 $v=$voices | Where-Object Language -eq 'ar-EG' | Select-Object -First 1
 if(!$v){$v=$voices | Where-Object Language -like 'ar-*' | Select-Object -First 1}
 if(!$v){throw 'Arabic speech pack missing'}
 $synth.Voice=$v
 $synth.Voice.DisplayName
 $text=[IO.File]::ReadAllText($InputFile,[Text.Encoding]::UTF8)
 $method=[System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {$_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation'+[char]96+'1'} | Select-Object -First 1
 $type=[Windows.Media.SpeechSynthesis.SpeechSynthesisStream,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]
 $task=$method.MakeGenericMethod($type).Invoke($null,@($synth.SynthesizeTextToStreamAsync($text)))
 $stream=$task.GetAwaiter().GetResult()
 $inStream=[IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($stream)
 $file=[IO.File]::Create($OutputFile)
 try{$inStream.CopyTo($file)}finally{$file.Dispose();$inStream.Dispose();$stream.Dispose()}
}finally{$synth.Dispose()}
