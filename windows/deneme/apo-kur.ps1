# Yalnızca GitHub'daki deneme makinesi için: Equalizer APO'yu sessizce kurar ve cihazlarda açar.
$ErrorActionPreference = "Stop"
$exe = "$env:RUNNER_TEMP\apo.exe"
curl.exe -fsSL --retry 3 -o $exe "https://downloads.sourceforge.net/project/equalizerapo/1.4.2/EqualizerAPO-x64-1.4.2.exe"
if ((Get-FileHash $exe -Algorithm MD5).Hash -ne "410aab9749ae4673b950bc29a4eb226f") { throw "Equalizer APO dosyası beklenen dosya değil" }
$k = Start-Process $exe "/S" -PassThru
foreach ($i in 1..90) {
  Get-Process DeviceSelector -ErrorAction SilentlyContinue | ForEach-Object { Start-Sleep 2; Stop-Process $_ -Force }
  if ($k.HasExited) { break }
  Start-Sleep 1
}
if (-not $k.HasExited) { throw "Kurulum bitmedi" }
Get-ItemProperty HKLM:\SOFTWARE\EqualizerAPO | Format-List InstallPath, ConfigPath
$py = (Get-Command python).Source; $g = "$env:RUNNER_TEMP\apo-ac.txt"
schtasks /create /tn kulak-apo /ru SYSTEM /sc once /st 00:00 /f /tr "`"$py`" `"$PSScriptRoot\apo_ac.py`" `"$g`" 2" | Out-Null
schtasks /run /tn kulak-apo | Out-Null
foreach ($i in 1..30) { Start-Sleep 1; if ((Test-Path $g) -and ((Get-Content $g -Raw) -match "TAMAM|Error")) { break } }
Get-Content $g
if ((Get-Content $g -Raw) -notmatch "TAMAM") { throw "Cihazlarda açılamadı" }
Set-ItemProperty HKLM:\SOFTWARE\EqualizerAPO EnableTrace "true"
Restart-Service AudioEndpointBuilder -Force
Start-Service Audiosrv
Get-Service AudioEndpointBuilder, Audiosrv | Format-Table Name, Status
