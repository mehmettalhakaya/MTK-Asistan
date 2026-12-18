# Projeye sabitlenmiş Python'u kullanıyoruz; sistemdeki Python 3.14 ortamını değiştirmiyoruz.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$pythonYolu = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
try {
    $yanit = Invoke-RestMethod -Uri 'http://127.0.0.1:7860/api/durum' -TimeoutSec 2
    if ($yanit.uygulama -eq 'teknofest-rehberi') {
        Start-Process 'http://127.0.0.1:7860'
        Write-Host 'Uygulama zaten açık. Tarayıcıya geçebilirsin.'
        exit 0
    }
} catch {
    # Sunucu henüz açık değilse aşağıdaki komutla başlatılır.
}
Write-Host 'Yerel arayüz: http://127.0.0.1:7860'
Write-Host 'Tarayıcıda bu adresi aç. Gerektiğinde model otomatik yüklenir.'
Write-Host 'Sunucuyu kapatmak için bu terminalde Ctrl+C kullan.'
& $pythonYolu -u (Join-Path $PSScriptRoot 'web_app.py')
