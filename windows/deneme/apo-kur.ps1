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
python "$PSScriptRoot\apo_ac.py"
if ($LASTEXITCODE) { throw "Cihazlarda açılamadı" }
Set-ItemProperty HKLM:\SOFTWARE\EqualizerAPO EnableTrace "true"
Restart-Service AudioEndpointBuilder -Force
Start-Service Audiosrv
Get-Service AudioEndpointBuilder, Audiosrv | Format-Table Name, Status
