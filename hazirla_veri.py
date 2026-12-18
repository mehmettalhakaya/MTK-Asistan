"""Yerel MercanAI verisini tarar; ham dosyalari degistirmez, egitim baslatmaz."""
from collections import Counter, defaultdict
import argparse
import hashlib
import json
from pathlib import Path
import random
import re
import time
import unicodedata

import pyarrow.parquet as pq

PROJE = Path(__file__).resolve().parent
HAM_VERI = PROJE.parent / 'MercanAI-Turkce-SFT-QA-3.7M' / 'data'
HAZIR_VERI = PROJE / 'hazir_veri'
RAPORLAR = PROJE / 'raporlar'
MODEL = PROJE / 'modeller' / 'Qwen3-8B-bnb-4bit'
SISTEM = 'Sen Türkçe yanıt veren yardımcı bir çalışma asistanısın. İstenen görevi açık ve öz biçimde yerine getir.'
TOHUM = 42


def normal(metin):
    # Bu normalizasyonu yalnızca karşılaştırmada kullanıyoruz; eğitim metnini küçük harfe çevirmiyoruz.
    metin = re.sub(r'\b(?:Referans|Reference)\s+\d+[.!]?', '', metin, flags=re.IGNORECASE)
    return ' '.join(unicodedata.normalize('NFKC', metin).replace('I', 'ı').replace('İ', 'i').lower().split())


def soru_kimligi(metin):
    return hashlib.sha256(normal(metin).encode('utf-8')).hexdigest()


def gorev_adayi(soru):
    # Bunlar elle doğrulanmış sınıf etiketleri değildir; veri seçimi için kullanılan yaklaşık kurallardır.
    s = normal(soru)
    if re.search(r'\bözetle(?:yin(?:iz)?)?\b|özetini (yaz|çıkar|oluştur)|kısa bir özet', s):
        return 'ozetleme'
    if re.search(r'yeniden yaz|yeniden ifade|daha (akıcı|anlaşılır|resmi)|yazım.*düzelt|dilbilgisi.*düzelt', s):
        return 'yeniden_yazma'
    if re.search(r'\baçıkla(?:yın(?:ız)?)?\b|örneklerle anlat|basitçe anlat', s):
        return 'aciklama'
    return 'soru_cevap'


def temiz_kayit(kayit, nedenler):
    kaynak = kayit.get('source_dataset') or 'bilinmeyen'
    if 'identity' in kaynak.lower():
        nedenler['farkli_asistan_kimligi_kaynagi'] += 1
        return None
    mesajlar = kayit.get('messages')
    if not isinstance(mesajlar, list) or any(not isinstance(m, dict) for m in mesajlar):
        nedenler['bozuk_mesaj_yapisi'] += 1
        return None
    roller = [m.get('role') for m in mesajlar]
    # İlk eğitimde tek turlu, tamamlanmış soru-cevapları seçiyoruz; diğer kayıtlar ham veride korunuyor.
    if roller not in (['user', 'assistant'], ['system', 'user', 'assistant']):
        nedenler['ilk_egitim_kapsami_disinda_mesaj_sirasi'] += 1
        return None
    if any(not isinstance(m.get('content'), str) for m in mesajlar):
        nedenler['metin_olmayan_icerik'] += 1
        return None
    soru, cevap = mesajlar[-2]['content'].strip(), mesajlar[-1]['content'].strip()
    soru = re.sub(r'\s*\b(?:Referans|Reference)\s+\d+[.!]?', '', soru, flags=re.IGNORECASE).strip()
    cevap = re.sub(r'\s*\b(?:Referans|Reference)\s+\d+[.!]?', '', cevap, flags=re.IGNORECASE).strip()
    sistem = mesajlar[0]['content'].strip() if roller[0] == 'system' else SISTEM
    nsoru = normal(soru)
    if any(t in nsoru for t in ('#verilen istem', '#yeniden yazılmış', 'araçları kullanarak cevapla')):
        nedenler['meta_istem_veya_arac_verisi'] += 1
        return None
    if re.search(r"\b(ingilizce|almanca|fransızca|ispanyolca)['’]?(ye|ya)\b", nsoru):
        nedenler['turkce_cikti_kapsami_disinda_ceviri'] += 1
        return None
    if 'aynı anlamı olumsuz' in nsoru:
        nedenler['celiskili_donusturme_talimati'] += 1
        return None
    gorev = gorev_adayi(soru)
    # Özetleme/yeniden yazma örneğinde dönüştürülecek metnin gerçekten sunulmasını arıyoruz.
    # Kural yaklaşık bir kontroldür; görev etiketlerinin doğruluğunu garanti etmez.
    baglam = soru.split(':',1)[1] if ':' in soru else ''
    if len(baglam.strip()) < 35:
        bolunmus = re.split(r'\bözetle(?:yin(?:iz)?)?[.!]\s*', soru, maxsplit=1, flags=re.IGNORECASE)
        baglam = bolunmus[1] if len(bolunmus)>1 else ''
    if gorev == 'yeniden_yazma' and len(baglam.strip()) < 35:
        nedenler['donusturulecek_metin_eksik'] += 1
        return None
    if gorev == 'ozetleme' and len(baglam.strip()) < 60:
        # Kaynak metin yoksa bunu kaynaklı özetleme görevi olarak göstermiyoruz.
        gorev = 'soru_cevap'
    if re.match(r'^(metinde[, ]|madde\s+\d+)', nsoru) and len(baglam.strip()) < 60:
        nedenler['atif_yapilan_belge_eksik'] += 1
        return None
    if len(soru) < 8 or len(cevap) < 3 or not sistem:
        nedenler['bos_veya_asiri_kisa_icerik'] += 1
        return None
    # Karakter sınırı hızlı ön elemedir; son kararı gerçek Qwen tokenizer'ı verecek.
    if len(soru) + len(cevap) + len(sistem) > 3000:
        nedenler['uzun_karakter_on_elemesi'] += 1
        return None
    if any(t in soru + cevap + sistem for t in ('<think>', '</think>', '<|im_start|>', '<|im_end|>')):
        nedenler['dusunme_veya_kontrol_tokeni'] += 1
        return None
    if normal(soru) == normal(cevap):
        nedenler['soru_cevap_esit'] += 1
        return None
    if '\ufffd' in soru + cevap or '\x00' in soru + cevap:
        nedenler['bozuk_karakter'] += 1
        return None
    # Puan tek başına doğruluk sağlamaz. Bu eşik yalnızca zayıf kayıtları ön elemek için kullanılır.
    puan = kayit.get('quality_score')
    if not isinstance(puan, (int, float)) or not (0.55 <= puan <= 1.0):
        nedenler['kalite_puani_on_elemesi'] += 1
        return None
    kimlik = soru_kimligi(soru)
    return {'messages': [{'role': 'system', 'content': sistem}, {'role': 'user', 'content': soru},
                         {'role': 'assistant', 'content': cevap}],
            'source_dataset': kaynak, 'source_license': kayit.get('source_license'),
            'source_row': kayit.get('source_row'), 'quality_score': float(puan),
            'task_candidate': gorev, 'prompt_hash': kimlik}


def ham_partiler(bolum, sutunlar=None):
    for dosya in sorted(HAM_VERI.glob(f'{bolum}-*.parquet')):
        yield dosya, pq.ParquetFile(dosya).iter_batches(batch_size=256, columns=sutunlar)


def aday_havuzu():
    HAZIR_VERI.mkdir(exist_ok=True)
    RAPORLAR.mkdir(exist_ok=True)
    tutulacak = set()
    # Resmî doğrulama/test sorularını eğitimden ayırıyoruz. Test cevaplarına göre seçim/puanlama yapmıyoruz.
    for bolum in ('validation', 'test'):
        for _, partiler in ham_partiler(bolum, ['messages']):
            for parti in partiler:
                for kayit in parti.to_pylist():
                    for mesaj in kayit['messages']:
                        if mesaj.get('role') == 'user' and isinstance(mesaj.get('content'), str):
                            tutulacak.add(soru_kimligi(mesaj['content']))
    print(f'Korunan doğrulama/test soru kimliği: {len(tutulacak):,}', flush=True)
    gorulen = set()
    havuz = defaultdict(list)
    grup_adet = Counter()
    nedenler = Counter()
    kaynaklar = Counter()
    rng = random.Random(TOHUM)
    baslangic = time.monotonic()
    taranan = 0
    # Reservoir örneklemesi, dosyanın başındaki kayıtlarla sınırlı kalmadan bütün eğitimi tarar.
    # Her görev/kaynak grubunu sınırlayarak hem RAM'i hem baskın kaynakların etkisini kontrol ediyoruz.
    GRUP_KAPASITESI = 3000
    for dosya, partiler in ham_partiler('train'):
        for parti in partiler:
            for kayit in parti.to_pylist():
                taranan += 1
                kaynaklar[kayit.get('source_dataset') or 'bilinmeyen'] += 1
                temiz = temiz_kayit(kayit, nedenler)
                if temiz is None:
                    continue
                kimlik = temiz['prompt_hash']
                if kimlik in tutulacak:
                    nedenler['dogrulama_test_ile_ayni_soru'] += 1
                    continue
                if kimlik in gorulen:
                    nedenler['egitim_icinde_ayni_normalize_soru'] += 1
                    continue
                gorulen.add(kimlik)
                grup = (temiz['task_candidate'], temiz['source_dataset'])
                grup_adet[grup] += 1
                sepet = havuz[grup]
                if len(sepet) < GRUP_KAPASITESI:
                    sepet.append(temiz)
                else:
                    konum = rng.randrange(grup_adet[grup])
                    if konum < GRUP_KAPASITESI:
                        sepet[konum] = temiz
        print(f'{dosya.name}: {taranan:,} satır tarandı | {time.monotonic()-baslangic:.0f} sn', flush=True)
    hedef = HAZIR_VERI / 'aday_havuzu.jsonl'
    with hedef.open('w', encoding='utf-8') as f:
        for grup in sorted(havuz):
            for kayit in havuz[grup]:
                f.write(json.dumps(kayit, ensure_ascii=False) + '\n')
    rapor = {'taranan_train': taranan, 'ham_kaynaklar': dict(kaynaklar), 'eleme_nedenleri': dict(nedenler),
             'korunan_soru_sayisi': len(tutulacak), 'uygun_benzersiz_aday': sum(grup_adet.values()),
             'havuz_satirlari': sum(len(s) for s in havuz.values()), 'seed': TOHUM,
             'grup_kapasitesi': GRUP_KAPASITESI,
             'sinirlar': ['Olgusal doğruluk otomatik doğrulanmadı.', 'Görevler kural tabanlı aday etiketleridir.',
                         'Yakın anlamlı sorular ve aynı kaynak makaleden türeyen farklı sorular bütünüyle ayrıştırılmadı.']}
    (RAPORLAR / 'veri_elemesi.json').write_text(json.dumps(rapor, ensure_ascii=False, indent=2), encoding='utf-8')
    print('ADAY HAZIR', json.dumps({k: rapor[k] for k in ['taranan_train', 'uygun_benzersiz_aday', 'havuz_satirlari']}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--asama', choices=['aday'], default='aday')
    parser.parse_args()
    aday_havuzu()
