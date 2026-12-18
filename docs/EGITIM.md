# İsteğe bağlı QLoRA pilotu

Web uygulaması için bu eğitim gerekli değildir. Pilot, Qwen3 8B üzerinde küçük adaptörlerle Türkçe talimat uyarlamasını denemek içindir.

1. Ana README'deki Python 3.12 / CUDA ortamını ve model indirmelerini tamamla.
2. `python scripts/indir.py --veri` ile sabit sürümlü MercanAI verisini indir.
3. Eğitim için `datasets`, `pyarrow`, `trl` ve Windows/CUDA ortamına uygun `unsloth` kurulumu gerekir. `gereksinimler-kilit.txt` ilk deneyin tam ortam kaydıdır; web kurulumu için gereksiz eğitim paketleri içerir.
4. `python hazirla_veri.py` ile aday havuzunu, `python tokenize_veri.py` ile tokenlaştırılmış train/validation dosyalarını oluştur.
5. `egitim_ayarlari.json` dosyasını incele. İlk pilot 512 token uzunluk, LoRA r=8, alpha=16 ve 100 adım kullandı.
6. `python egit.py --help` ile seçenekleri gör; bellek denetiminden sonra eğitimi başlat. Tam veri eğitimi 8 GB GPU için bu pilotla aynı iş yükü değildir.

Hazırlanan veri ve adaptörler `.gitignore` kapsamındadır. `docs/pilot-sonuclari.json` ilk deneyin eğitim metriklerini içerir; düşük loss genel doğruluk garantisi değildir.
