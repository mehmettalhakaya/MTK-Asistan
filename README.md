# 🧠 MTK Asistan

**Yerel çalışan, resmi kaynaklarla yanıtlayan TEKNOFEST rehberi.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Qwen3](https://img.shields.io/badge/Qwen3-8B-7C3AED)
![RAG](https://img.shields.io/badge/Mimari-Hibrit_RAG-16A085)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

> 🏆 **BTK Akademi - Büyük Dil Modelleri ve NLP Uygulamaları (Kariyer Atölyesi), Elazığ:** Bu projeyle **2. olduk ve staj hakkı kazandık.**

TEKNOFEST yarışmalarının katılım koşullarını, takvimlerini ve şartnamelerini tek bir sohbet arayüzünde araştırmak için geliştirildi. Yanıtın yanında resmi sayfayı veya PDF'in ilgili sayfasını gösterir; token kullanımı ve bekleme süresini ölçer.

![MTK Asistan arayüzü](docs/images/ana-sayfa.png)

## 🎬 Kısa Arayüz Turu

Yarışma keşfi, kaynaklı soru-cevap ve çalışma ayrıntıları: gerçek uygulama ekranlarından 12 saniyelik GIF.

![MTK Asistan kısa arayüz turu](docs/images/arayuz-turu.gif)

## ✨ Özellikler

- Resmi yarışma sayfaları ve PDF şartnamelerini otomatik toplama ve yerelde saklama.
- Yarışma arama, kaynak bağlantıları ve ayrı **TEKNOFEST / normal sohbet** modları.
- **BM25 + E5 / ChromaDB + RRF** ile kelime ve anlam tabanlı hibrit arama.
- GPU üzerinde **Qwen3 8B, 4 bit NF4**; embedding için CPU üzerinde E5.
- Tarih ve bağlantı sorularında doğrudan veri yanıtı; aynı kaynaklı soruda önbellek.
- Giriş/çıkış tokenı, embedding tokenı ve süreleri ayrı gösterme.
- Kapsam dışı sorularda normal sohbete geçiş önerisi.

## 🧩 Nasıl çalışıyor?

```mermaid
flowchart LR
    S[Soru] --> K[Kapsam ve yanıt yolu]
    K --> D[Doğrudan veri / önbellek]
    K --> B[BM25 + E5 / ChromaDB]
    B --> R[RRF]
    R --> P[En fazla 2 kaynak parçası]
    P --> Q[Qwen3 8B]
    Q --> Y[Yanıt + resmi kaynaklar + ölçüm]
```

**BM25** kelime eşleşmelerini, **E5** anlamsal benzerliği kullanır. **ChromaDB** vektörleri kalıcı saklar; **RRF** iki sıralamayı birleştirir. Qwen yalnız seçilmiş kısa kanıtlarla cevap üretir. Bu sürümde TF-IDF kullanılmaz.

**0 LLM tokenı**, Qwen'in o istekte çalışmadığı anlamına gelir: cevap doğrudan veriden, bir kuraldan veya SQLite önbelleğinden gelir. CPU/embedding hesabı ve elektrik maliyeti sıfır değildir.

![Mimari, kaynak kapsamı ve ölçüm paneli](docs/images/kaynakli-yanit.png)

### Kaynaklı soru-cevap

Resmi takvimden doğrudan yanıt ve şartnameye dayalı açıklama aynı sohbette. Cevabın altından kaynak sayfasına geçilebilir.

![Resmi kaynak bağlantılarıyla TEKNOFEST soru-cevap örneği](docs/images/soru-cevap.png)

## 🚀 Yerelde kurulum

Windows, **Python 3.12** ve CUDA destekli NVIDIA GPU ile geliştirildi. Deneme cihazı: RTX 4060 Laptop **8 GB VRAM**, 16 GB RAM. Model indirmeleri için yeterli disk alanı ve ilk kurulumda internet gerekir. Ücretli LLM API anahtarı gerekmez.

```powershell
git clone https://github.com/mehmettalhakaya/MTK-Asistan.git
cd MTK-Asistan
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 --index-url https://download.pytorch.org/whl/cu128
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/indir.py
.\.venv\Scripts\python.exe web_app.py
```

Arayüz: **http://127.0.0.1:7860/**. Sonraki açılışlarda `TEKNOFESTI_AC.cmd` kullanılabilir. Terminali açık bırak; kapatmak için `Ctrl+C`.

İlk açılışta resmi kaynaklar indirilir ve anlamsal indeks hazırlanır; ilk model yanıtında Qwen yüklenir. Bu işlemler zaman alabilir. GPU belleğinde açık başka bir model varsa kapat. Uygulama açıkken 24 saati aşan kaynaklar yenilenir; her soru için internet taraması yapılmaz.

## 📚 Veri setleri ve eğitim

| Veri | Kullanımı | Erişim |
|---|---|---|
| Resmi TEKNOFEST katalog ve şartnameleri | Çalışan rehberin RAG kaynağı | `python teknofest_kaynaklari.py` veya ilk uygulama açılışı |
| MercanAI Türkçe SFT-QA 3.7M | Ayrı QLoRA eğitim deneyi | [GitHub Release](https://github.com/mehmettalhakaya/MTK-Asistan/releases/tag/veri-v1) / [özgün veri seti](https://huggingface.co/datasets/MercanAI/turkce-sft-qa-3.7m) |

MercanAI veri seti **3.723.264 kayıt, 39 Parquet dosyası, yaklaşık 1 GB** içerir. Kaynak/lisans alanları korunur; bu veri setinin üreticisi ben değilim. [Veri kartı ve atıflar](data/MERCANAI_DATASET_CARD.md), [sürüm ve SHA-256 manifesti](data/mercanai_manifest.json).

Özgün sürümü doğrudan indirmek için:

```powershell
.\.venv\Scripts\python.exe scripts/indir.py --veri
```

Alternatif olarak Release'teki 39 Parquet dosyasını deponun **yanındaki** `MercanAI-Turkce-SFT-QA-3.7M/data/` klasörüne indir. `dataset-card.zip` özgün veri kartı ve dosya hashlerini içerir. İki indirme yönteminden biri yeterli.

Önceki **100 adımlık QLoRA pilotu**, bütün 3,7 milyon kayıtla eğitim değildir. Varsayılan uygulama hazır Qwen kullanır; **TEKNOFEST bilgisi fine-tuning'den değil RAG'den gelir.** Pilot adaptörü zorunlu değildir ve depoda model ağırlığı bulunmaz.

Eğitimi tekrarlamak isteyenler için veri hazırlama ve eğitim betikleri de depodadır. [Pilot eğitim adımları](docs/EGITIM.md). Eğitim çıktıları ve üretilmiş indeksler yerelde oluşturulur.

## 🧪 Kontrol ve örnek sorular

```powershell
.\.venv\Scripts\python.exe -m unittest kisa_yanit_test -v
# Web sunucusu açıkken:
.\.venv\Scripts\python.exe teknofest_test.py
```

- “Roket Yarışması için son başvuru tarihi nedir?”
- “Model Uydu Yarışmasına kimler katılabilir?”
- “Roket Yarışması A1 kategorisinde takım üyelerinin öğrencilik koşulunu ve diğer kategorilerden farkını kısa açıkla.”

Normal sohbet en çok **96**, RAG en çok **128 çıkış tokenı** kullanır; giriş tokenları ayrıca sayılır. RAG'de en fazla iki kaynak ve yaklaşık 330 kaynak tokenı bütçesi vardır. Çok parçalı sorularda bu bütçe yetersiz olabilir. Kaynak gösterilmesi her iddianın doğru olduğu anlamına gelmez; tarih, sayı ve istisnaları resmi belgeyle kontrol et.

## 🛠️ Teknolojiler

Python · PyTorch · Transformers · bitsandbytes · PEFT · FastAPI · ChromaDB · multilingual-e5-small · rank-bm25 · SQLite · BeautifulSoup · pypdf · HTML/CSS/JavaScript.

Web motoru Ollama değil, **Transformers** çalışma zamanıdır. Model ve embedding dosyaları özgün sağlayıcılarından indirilir.

## 👤 Geliştirici

**Mehmet Talha Kaya** · Fırat Üniversitesi, Yazılım Mühendisliği

[![GitHub](https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/mehmettalhakaya)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/mehmettalhakaya/)
[![YouTube](https://img.shields.io/badge/YouTube-FF0000?style=for-the-badge&logo=youtube&logoColor=white)](https://www.youtube.com/@MEHMETTALHAKAYA-SE)

Üçüncü taraf veri ve modellerin lisansları kendi sahiplerine aittir. MercanAI derlemesinin lisansı **CC BY-SA 4.0**; özgün kaynak atıfları veri kartında ve kayıtların `source_*` alanlarında korunur. TEKNOFEST metinleri için ayrıca yeniden dağıtım lisansı varsayılmadığından belge kopyaları depoya eklenmez; resmi kaynaklardan indirilir.
