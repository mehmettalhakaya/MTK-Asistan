---
license: cc-by-sa-4.0
language:
- tr
task_categories:
- text-generation
- question-answering
size_categories:
- 1M<n<10M
tags:
- turkish
- türkçe
- sft
- instruction-tuning
- question-answering
- deduplicated
configs:
- config_name: default
  data_files:
  - split: train
    path: data/train-*.parquet
  - split: validation
    path: data/validation-*.parquet
  - split: test
    path: data/test-*.parquet
---

# 🇹🇷 Turkish SFT/QA — Birleştirilmiş ve Tekrarsız Veri Seti

**3,723,264 örnek.** 24 açık Türkçe SFT/QA veri setinin, satır düzeyinde
tekrar temizliği ve kalite kontrolünden geçirilmiş birleşimi. **Her satır hangi veri
setinden geldiğini taşır.**

> English: A merged, row-level deduplicated and quality-filtered collection of
> 24 open Turkish SFT/QA datasets (3,723,264 examples). Every row carries
> its source dataset, source URL and original license.

---

## 🙏 Teşekkür / Acknowledgements

Bu veri seti tamamen aşağıdaki topluluk üyelerinin açık kaynak emeği üzerine kuruludur.
Hiçbir yeni veri üretilmemiştir — yalnızca derleme, tekilleştirme ve kalite kontrolü
yapılmıştır. **Emeği geçen herkese teşekkür ederiz:**

- **[Quardo/wikipedia-turkish-qa](https://huggingface.co/datasets/Quardo/wikipedia-turkish-qa)** — [@Quardo](https://huggingface.co/Quardo)
- **[Quardo/wikipedia-turkish-qa-v2](https://huggingface.co/datasets/Quardo/wikipedia-turkish-qa-v2)** — [@Quardo](https://huggingface.co/Quardo)
- **[AlicanKiraz0/Turkce-Atlas-Instruct](https://huggingface.co/datasets/AlicanKiraz0/Turkce-Atlas-Instruct)** — [@AlicanKiraz0](https://huggingface.co/AlicanKiraz0)
- **[tascib/turkish-instruction](https://huggingface.co/datasets/tascib/turkish-instruction)** — [@tascib](https://huggingface.co/tascib)
- **[cturan/lamba-turkish-sft](https://huggingface.co/datasets/cturan/lamba-turkish-sft)** — [@cturan](https://huggingface.co/cturan)
- **[bylang/tr_soru_cevap](https://huggingface.co/datasets/bylang/tr_soru_cevap)** — [@bylang](https://huggingface.co/bylang)
- **[ogulcanaydogan/Turkish-LLM-v10-Training](https://huggingface.co/datasets/ogulcanaydogan/Turkish-LLM-v10-Training)** — [@ogulcanaydogan](https://huggingface.co/ogulcanaydogan)
- **[nafie-ai/nafie-sft-v1](https://huggingface.co/datasets/nafie-ai/nafie-sft-v1)** — [@nafie-ai](https://huggingface.co/nafie-ai)
- **[kilicai/turkish-sft-clean-v4-final](https://huggingface.co/datasets/kilicai/turkish-sft-clean-v4-final)** — [@kilicai](https://huggingface.co/kilicai)
- **[kilicai/turkish-sft-from-scratch-150k-extended](https://huggingface.co/datasets/kilicai/turkish-sft-from-scratch-150k-extended)** — [@kilicai](https://huggingface.co/kilicai)
- **[furkancekic/turkish-stockmarket-instructions](https://huggingface.co/datasets/furkancekic/turkish-stockmarket-instructions)** — [@furkancekic](https://huggingface.co/furkancekic)
- **[barathanasln/turkish_llm_finetune_dataset_4_topics](https://huggingface.co/datasets/barathanasln/turkish_llm_finetune_dataset_4_topics)** — [@barathanasln](https://huggingface.co/barathanasln)
- **[BrewInteractive/alpaca-tr](https://huggingface.co/datasets/BrewInteractive/alpaca-tr)** — [@BrewInteractive](https://huggingface.co/BrewInteractive)
- **[berhaan/Turkish-CodeAlpaca-20k](https://huggingface.co/datasets/berhaan/Turkish-CodeAlpaca-20k)** — [@berhaan](https://huggingface.co/berhaan)
- **[yusuf3416/turkish-identity-sft](https://huggingface.co/datasets/yusuf3416/turkish-identity-sft)** — [@yusuf3416](https://huggingface.co/yusuf3416)
- **[OrionCAF/turkish_law_qa_dataset](https://huggingface.co/datasets/OrionCAF/turkish_law_qa_dataset)** — [@OrionCAF](https://huggingface.co/OrionCAF)
- **[selimc/InstructPapers-TR](https://huggingface.co/datasets/selimc/InstructPapers-TR)** — [@selimc](https://huggingface.co/selimc)
- **[Ba2han/Turkish-Random-QA_set](https://huggingface.co/datasets/Ba2han/Turkish-Random-QA_set)** — [@Ba2han](https://huggingface.co/Ba2han)
- **[sixfingerdev/turkish-qa-multi-dialog-dataset](https://huggingface.co/datasets/sixfingerdev/turkish-qa-multi-dialog-dataset)** — [@sixfingerdev](https://huggingface.co/sixfingerdev)
- **[AlicanKiraz0/Turkish-CoT-Instruct-Dataset](https://huggingface.co/datasets/AlicanKiraz0/Turkish-CoT-Instruct-Dataset)** — [@AlicanKiraz0](https://huggingface.co/AlicanKiraz0)
- **[kmkarakaya/nutuk_soru_cevap](https://huggingface.co/datasets/kmkarakaya/nutuk_soru_cevap)** — [@kmkarakaya](https://huggingface.co/kmkarakaya)
- **[AlicanKiraz0/Turkish-Finance-SFT-Dataset](https://huggingface.co/datasets/AlicanKiraz0/Turkish-Finance-SFT-Dataset)** — [@AlicanKiraz0](https://huggingface.co/AlicanKiraz0)
- **[AlicanKiraz0/Turkish-SFT-Dataset-v1.0](https://huggingface.co/datasets/AlicanKiraz0/Turkish-SFT-Dataset-v1.0)** — [@AlicanKiraz0](https://huggingface.co/AlicanKiraz0)
- **[AhiskaAI/AhiskaAI-Instruct-v0.2-Sample-Dataset](https://huggingface.co/datasets/AhiskaAI/AhiskaAI-Instruct-v0.2-Sample-Dataset)** — [@AhiskaAI](https://huggingface.co/AhiskaAI)

Bu setlerden birinin sahibiyseniz ve verinizin burada yer almasını istemiyorsanız,
lütfen bir [discussion](https://huggingface.co/datasets/MercanAI/turkce-sft-qa-3.7m/discussions)
açın — talebiniz üzerine kaldırılır.

---

## 📊 Kaynaklar

| Veri seti | Sahibi | Lisans | Katkı (satır) | Tür |
|---|---|---|---|---|
| [`Quardo/wikipedia-turkish-qa`](https://huggingface.co/datasets/Quardo/wikipedia-turkish-qa) | [@Quardo](https://huggingface.co/Quardo) | `wtfpl` | 1,587,088 | QA |
| [`Quardo/wikipedia-turkish-qa-v2`](https://huggingface.co/datasets/Quardo/wikipedia-turkish-qa-v2) | [@Quardo](https://huggingface.co/Quardo) | `wtfpl` | 354,664 | QA |
| [`AlicanKiraz0/Turkce-Atlas-Instruct`](https://huggingface.co/datasets/AlicanKiraz0/Turkce-Atlas-Instruct) | [@AlicanKiraz0](https://huggingface.co/AlicanKiraz0) | `mit` | 335,982 | SFT / QA |
| [`tascib/turkish-instruction`](https://huggingface.co/datasets/tascib/turkish-instruction) | [@tascib](https://huggingface.co/tascib) | `cc-by-sa-4.0` | 321,687 | SFT / Instruction |
| [`cturan/lamba-turkish-sft`](https://huggingface.co/datasets/cturan/lamba-turkish-sft) | [@cturan](https://huggingface.co/cturan) | `odc-by` | 272,071 | SFT / QA |
| [`bylang/tr_soru_cevap`](https://huggingface.co/datasets/bylang/tr_soru_cevap) | [@bylang](https://huggingface.co/bylang) | `apache-2.0` | 155,593 | QA |
| [`ogulcanaydogan/Turkish-LLM-v10-Training`](https://huggingface.co/datasets/ogulcanaydogan/Turkish-LLM-v10-Training) | [@ogulcanaydogan](https://huggingface.co/ogulcanaydogan) | `apache-2.0` | 120,225 | SFT / Instruction |
| [`nafie-ai/nafie-sft-v1`](https://huggingface.co/datasets/nafie-ai/nafie-sft-v1) | [@nafie-ai](https://huggingface.co/nafie-ai) | `apache-2.0` | 114,940 | SFT / QA |
| [`kilicai/turkish-sft-clean-v4-final`](https://huggingface.co/datasets/kilicai/turkish-sft-clean-v4-final) | [@kilicai](https://huggingface.co/kilicai) | `apache-2.0` | 108,251 | SFT |
| [`kilicai/turkish-sft-from-scratch-150k-extended`](https://huggingface.co/datasets/kilicai/turkish-sft-from-scratch-150k-extended) | [@kilicai](https://huggingface.co/kilicai) | `apache-2.0` | 74,040 | SFT |
| [`furkancekic/turkish-stockmarket-instructions`](https://huggingface.co/datasets/furkancekic/turkish-stockmarket-instructions) | [@furkancekic](https://huggingface.co/furkancekic) | `mit` | 73,419 | QA / Finance SFT |
| [`barathanasln/turkish_llm_finetune_dataset_4_topics`](https://huggingface.co/datasets/barathanasln/turkish_llm_finetune_dataset_4_topics) | [@barathanasln](https://huggingface.co/barathanasln) | `apache-2.0` | 60,145 | QA / Domain SFT |
| [`BrewInteractive/alpaca-tr`](https://huggingface.co/datasets/BrewInteractive/alpaca-tr) | [@BrewInteractive](https://huggingface.co/BrewInteractive) | `apache-2.0` | 44,959 | SFT / Instruction |
| [`berhaan/Turkish-CodeAlpaca-20k`](https://huggingface.co/datasets/berhaan/Turkish-CodeAlpaca-20k) | [@berhaan](https://huggingface.co/berhaan) | `cc-by-4.0` | 19,448 | SFT / Code |
| [`yusuf3416/turkish-identity-sft`](https://huggingface.co/datasets/yusuf3416/turkish-identity-sft) | [@yusuf3416](https://huggingface.co/yusuf3416) | `mit` | 18,272 | SFT |
| [`OrionCAF/turkish_law_qa_dataset`](https://huggingface.co/datasets/OrionCAF/turkish_law_qa_dataset) | [@OrionCAF](https://huggingface.co/OrionCAF) | `apache-2.0` | 18,176 | QA / Legal |
| [`selimc/InstructPapers-TR`](https://huggingface.co/datasets/selimc/InstructPapers-TR) | [@selimc](https://huggingface.co/selimc) | `apache-2.0` | 11,549 | QA / SFT |
| [`Ba2han/Turkish-Random-QA_set`](https://huggingface.co/datasets/Ba2han/Turkish-Random-QA_set) | [@Ba2han](https://huggingface.co/Ba2han) | `mit` | 9,546 | QA |
| [`sixfingerdev/turkish-qa-multi-dialog-dataset`](https://huggingface.co/datasets/sixfingerdev/turkish-qa-multi-dialog-dataset) | [@sixfingerdev](https://huggingface.co/sixfingerdev) | `mit` | 8,050 | QA / Dialogue |
| [`AlicanKiraz0/Turkish-CoT-Instruct-Dataset`](https://huggingface.co/datasets/AlicanKiraz0/Turkish-CoT-Instruct-Dataset) | [@AlicanKiraz0](https://huggingface.co/AlicanKiraz0) | `apache-2.0` | 4,828 | SFT / QA / CoT |
| [`kmkarakaya/nutuk_soru_cevap`](https://huggingface.co/datasets/kmkarakaya/nutuk_soru_cevap) | [@kmkarakaya](https://huggingface.co/kmkarakaya) | `apache-2.0` | 4,270 | QA / Historical |
| [`AlicanKiraz0/Turkish-Finance-SFT-Dataset`](https://huggingface.co/datasets/AlicanKiraz0/Turkish-Finance-SFT-Dataset) | [@AlicanKiraz0](https://huggingface.co/AlicanKiraz0) | `mit` | 2,397 | QA / Domain SFT |
| [`AlicanKiraz0/Turkish-SFT-Dataset-v1.0`](https://huggingface.co/datasets/AlicanKiraz0/Turkish-SFT-Dataset-v1.0) | [@AlicanKiraz0](https://huggingface.co/AlicanKiraz0) | `mit` | 2,173 | SFT / QA |
| [`AhiskaAI/AhiskaAI-Instruct-v0.2-Sample-Dataset`](https://huggingface.co/datasets/AhiskaAI/AhiskaAI-Instruct-v0.2-Sample-Dataset) | [@AhiskaAI](https://huggingface.co/AhiskaAI) | `apache-2.0` | 1,491 | SFT / Instruction |

### Lisans dağılımı

| Lisans | Satır |
|---|---|
| `wtfpl` | 1,941,752 |
| `apache-2.0` | 718,467 |
| `mit` | 449,839 |
| `cc-by-sa-4.0` | 321,687 |
| `odc-by` | 272,071 |
| `cc-by-4.0` | 19,448 |

---

## 🧬 Şema

Her satır:

```json
{
  "messages": [
    {"role": "system", "content": "..."},
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "..."}
  ],
  "source_dataset": "org/repo",
  "source_url": "https://huggingface.co/datasets/org/repo",
  "source_license": "apache-2.0",
  "source_row": 12345,
  "quality_score": 0.83,
  "dedup_hash": "..."
}
```

`source_*` alanları sayesinde her örneğin kökeni geriye izlenebilir; istediğiniz
kaynağı filtreleyerek kendi alt kümenizi oluşturabilirsiniz.

## 📦 Bölümler

| Split | Örnek |
|---|---|
| train | 3,648,997 |
| validation | 37,161 |
| test | 37,106 |

Bölümler `dedup_hash` üzerinden deterministik olarak ayrılmıştır (yeniden üretilebilir).

---

## 🔬 İşlem hattı

TRUBA (TÜBİTAK ULAKBİM) HPC üzerinde çalıştırılmıştır.

| Aşama | Örnek |
|---|---|
| Normalize edilen (25 kaynak, 15 farklı format → tek şema) | 3,928,517 |
| − Exact duplicate | −76,681 |
| − Kalite reddi | −25,918 |
| − Near-duplicate (MinHash/LSH) | −97,548 |
| **Nihai** | **3,723,264** |

**Exact dedup:** Unicode NFKC + trim + whitespace collapse sonrası
`(user + assistant)` üzerinde SHA-256.

**Near-duplicate:** MinHash (128 permütasyon) + LSH (16 bant × 8 satır),
Jaccard eşiği 0.80, 5-kelimelik shingle.

**Kalite kontrolü:** boş/bozuk kayıt, aşırı tekrar, spam, prompt=yanıt eşitliği ve
açıkça yabancı dilli prompt elenir. Dil kontrolü **yalnızca prompt üzerinde** yapılır —
kod ve matematik yanıtları doğal olarak Türkçe görünmediği için yanıt tarafında dil
filtresi uygulanmaz.

### Kalite reddi sebepleri

| Sebep | Adet |
|---|---|
| `prompt_foreign` | 10,149 |
| `response_missing` | 8,653 |
| `prompt_too_short` | 3,436 |
| `response_too_short` | 2,361 |
| `spam` | 819 |
| `response_invalid` | 369 |
| `prompt_equals_response` | 179 |
| `response_repetitive` | 169 |
| `prompt_missing` | 39 |
| `prompt_invalid` | 8 |

### En çok çakışan kaynak çiftleri

Aynı örneğin iki farklı veri setinde bulunduğu durumlar (kaybeden kayıt elenmiştir):

| Elenen | Korunan | Adet |
|---|---|---|
| `ogulcanaydogan/Turkish-LLM-v10-Training` | `tascib/turkish-instruction` | 19,530 |
| `sixfingerdev/turkish-qa-multi-dialog-dataset` | `ogulcanaydogan/Turkish-LLM-v10-Training` | 12,319 |
| `kilicai/turkish-sft-from-scratch-150k-extended` | `kilicai/turkish-sft-from-scratch-150k-extended` | 9,966 |
| `yusuf3416/turkish-identity-sft` | `kilicai/turkish-sft-clean-v4-final` | 6,587 |
| `cturan/lamba-turkish-sft` | `cturan/lamba-turkish-sft` | 6,480 |
| `kilicai/turkish-sft-clean-v4-final` | `tascib/turkish-instruction` | 5,062 |
| `kilicai/turkish-sft-clean-v4-final` | `kilicai/turkish-sft-clean-v4-final` | 4,104 |
| `yusuf3416/turkish-identity-sft` | `tascib/turkish-instruction` | 2,214 |
| `nafie-ai/nafie-sft-v1` | `nafie-ai/nafie-sft-v1` | 2,016 |
| `yusuf3416/turkish-identity-sft` | `yusuf3416/turkish-identity-sft` | 1,804 |

Dikkat çeken bulgular:
- `Aixr/Turkish-QA` içeriğinin tamamı `sixfingerdev/turkish-qa-multi-dialog-dataset`
  içinde bulundu; bağımsız katkısı sıfır.
- `ogulcanaydogan/Turkish-LLM-v10-Training` ile `tascib/turkish-instruction` arasında
  19.500'ü aşkın birebir çakışma tespit edildi.

---

## 🚫 Dahil edilmeyen kaynaklar

Denetlenen havuzdaki bazı veri setleri, **lisans uyumluluğu** gerekçesiyle dışarıda
bırakılmıştır. Bu, veri setlerinin kalitesiyle ilgili bir değerlendirme **değildir**:

| Veri seti | Gerekçe |
|---|---|
| `malhajar/alpaca-gpt4-tr` | Lisans beyani yok (Hub'da da yok) |
| `matrixportalx/aya-turkish-alpaca` | Lisans beyani yok (Hub'da da yok) |
| `Uunan/turkish-math-reasoning` | Lisans beyani yok (Hub'da da yok) |
| `ucsahin/TR-Extractive-QA-82K` | Lisans beyani yok (Hub'da da yok) |
| `hcsolakoglu/turkish-wikipedia-qa-4-million` | CC-BY-NC-SA-4.0: NC sarti CC-BY-SA-4.0 ile birlestirilemez |
| `erenfazlioglu/turkish-instruct-reasoning-dpo-3.4m` | license:other, kart 'released for research' diyor + EBA/sosyal medya kaynakli |
| `bugrabilge/Bilge-Turkish-CoT-50K` | Gemma Terms of Use ek kullanim kisitlari getiriyor |

`CC-BY-SA-4.0` ShareAlike şartı, `CC-BY-NC-SA-4.0` (ticari olmayan) ve ek kullanım
kısıtı getiren lisanslarla aynı eserde birleştirmeye izin vermez.

---

## ⚠️ Sınırlamalar

- İçeriğin büyük bölümü **sentetik olarak üretilmiştir** (LLM çıktısı). Olgusal
  doğruluk garanti edilmez; kritik alanlarda (hukuk, sağlık, finans) doğrulama gerekir.
- Near-duplicate temizliği eşik tabanlıdır; anlamca yakın bazı örnekler kalmış olabilir.
- Kaynak setlerin kendi önyargı ve hataları bu derlemeye taşınmıştır.
- `umutcaned/turkreason` bir **benchmark** setidir; eğitim bölümlerine dahil
  **edilmemiştir** (kontaminasyon riski).

## 📄 Lisans

`CC-BY-SA-4.0`. Kaynak setlerin kendi lisansları her satırda `source_license`
alanında korunmuştur.

## 📌 Atıf

```bibtex
@misc{turkish_sft_qa_merged,
  title  = {Turkish SFT/QA: Birleştirilmiş ve Tekrarsız Veri Seti},
  author = {MercanAI},
  year   = {2026},
  url    = {https://huggingface.co/datasets/MercanAI/turkce-sft-qa-3.7m},
  note   = {25 açık Türkçe veri setinin türevidir; kaynaklar için dataset card'a bakınız}
}
```

Bu veri setini kullanıyorsanız lütfen **kaynak veri setlerine de atıf verin** —
asıl emek onlara aittir.
