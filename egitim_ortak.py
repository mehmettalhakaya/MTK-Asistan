"""Egitim ve bellek denemesinin ayni ayarlari kullanmasini saglar."""
import json
import os
from pathlib import Path
import urllib.request

PROJE = Path(__file__).resolve().parent
AYARLAR = json.loads((PROJE / 'egitim_ayarlari.json').read_text(encoding='utf-8'))


def ortam_ayarla():
    # Bunlar yalnızca çalışan Python sürecini etkiler; Windows'un genel ayarlarını değiştirmez.
    # Yerel dosyaları kullanıyor, deney sonuçlarını harici izleme servislerine göndermiyoruz.
    for ad, deger in {
        'HF_HOME': str(PROJE / '.cache' / 'huggingface'),
        'HF_HUB_OFFLINE': '1', 'HF_DATASETS_OFFLINE': '1',
        'TOKENIZERS_PARALLELISM': 'false', 'UNSLOTH_DISABLE_STATISTICS': '1',
        'UNSLOTH_COMPILE_DISABLE': '1',
        'TORCHINDUCTOR_CACHE_DIR': str(PROJE / '.cache' / 'torchinductor'),
        'TRITON_CACHE_DIR': str(PROJE / '.cache' / 'triton'),
    }.items():
        os.environ[ad] = deger


def modeli_hazirla():
    ortam_ayarla()
    # Ollama'nın yüklü modelini silmiyoruz; yalnızca GPU belleğinden çıkarıyoruz.
    try:
        with urllib.request.urlopen('http://127.0.0.1:11434/api/ps', timeout=3) as yanit:
            yuklu = json.load(yanit).get('models', [])
        for item in yuklu:
            istek = urllib.request.Request('http://127.0.0.1:11434/api/generate',
                data=json.dumps({'model':item['name'],'keep_alive':0}).encode(),
                headers={'Content-Type':'application/json'})
            with urllib.request.urlopen(istek, timeout=30) as yanit:
                yanit.read()
            print('Ollama modeli VRAM’den boşaltıldı:', item['name'], flush=True)
    except (OSError, ValueError, KeyError):
        # Ollama kapalıysa eğitim için onu açmaya gerek yoktur.
        pass
    # Unsloth'un düzeltmelerini önce uygulaması için transformers/peft'ten önce import ediyoruz.
    from unsloth import FastLanguageModel
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA GPU bulunamadı; bu 8B eğitimi CPU üzerinde başlatılmayacak.')
    torch.set_num_threads(4)
    model_yolu = PROJE / AYARLAR['model_dizini']
    print('Model GPU belleğine yükleniyor...', flush=True)
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=str(model_yolu), max_seq_length=AYARLAR['max_seq_length'],
        dtype=torch.bfloat16, load_in_4bit=True,
        device_map={'': 0}, local_files_only=True,
    )
    # Ana ağırlıklar dondurulur. Yalnızca bu küçük adaptörler eğitilir.
    model = FastLanguageModel.get_peft_model(
        model, r=AYARLAR['lora_r'], lora_alpha=AYARLAR['lora_alpha'],
        target_modules=AYARLAR['lora_hedefleri'], lora_dropout=0,
        bias='none', use_gradient_checkpointing='unsloth',
        random_state=AYARLAR['seed'],
    )
    model.config.use_cache = False
    model.print_trainable_parameters()
    return model, tokenizer


def veriyi_yukle():
    # Veriler önceden tokenize edildi. Eğitim her başlatıldığında bütün havuzu tekrar işlemiyoruz.
    from datasets import load_dataset
    veri = load_dataset('parquet', data_files={
        'train': str(PROJE / 'hazir_veri' / 'train.parquet'),
        'validation': str(PROJE / 'hazir_veri' / 'validation.parquet'),
    }, cache_dir=str(PROJE / '.cache' / 'datasets'))
    return veri


def collator_hazirla(tokenizer):
    from transformers import DataCollatorForSeq2Seq
    # Farklı uzunluktaki örnekleri batch içinde doldurur; padding hedeflerini -100 yaparak kayıptan çıkarır.
    return DataCollatorForSeq2Seq(tokenizer=tokenizer, padding=True,
                                  label_pad_token_id=-100, pad_to_multiple_of=8)


def yalniz_model_alanlari(kayit):
    return {ad: kayit[ad] for ad in ('input_ids', 'attention_mask', 'labels')}
