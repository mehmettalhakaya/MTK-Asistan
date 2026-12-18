param([ValidateSet('deneme', 'tam')][string]$Mod = 'deneme')
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
# Ortamı aktive etmeden doğru Python'u tam yoluyla çağırıyoruz.
# Ollama'da yüklü modellerin VRAM'i eğitimle paylaşmasını önlemek için boşaltıyoruz.
& '.\.venv\Scripts\python.exe' -X utf8 'egit.py' '--baslat' '--mod' $Mod
if ($LASTEXITCODE -ne 0) { throw 'Eğitim hata verdi. Terminaldeki ilk hata mesajını paylaş.' }
