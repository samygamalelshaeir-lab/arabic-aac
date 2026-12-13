$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
[Console]::InputEncoding = [System.Text.UTF8Encoding]::new($false)
$text = [Console]::In.ReadToEnd()
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $voices = @($synth.GetInstalledVoices() | Where-Object {
        $_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq 'ar'
    })
    if ($voices.Count -eq 0) { exit 3 }
    $chosen = $voices | Where-Object { $_.VoiceInfo.Culture.Name -eq 'ar-EG' } | Select-Object -First 1
    if (-not $chosen) { $chosen = $voices[0] }
    $synth.SelectVoice($chosen.VoiceInfo.Name)
    $synth.SetOutputToDefaultAudioDevice()
    $synth.Speak($text)
    exit 0
} finally {
    $synth.Dispose()
}
