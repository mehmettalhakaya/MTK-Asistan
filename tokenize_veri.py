"""Qwen sohbet sablonuyla, cevap maskeli yerel egitim dosyalarini hazirlar."""
from collections import Counter, defaultdict, deque
import json
import os
from pathlib import Path
import random

os.environ.setdefault('RAYON_NUM_THREADS', '4')
import pyarrow as pa
import pyarrow.parquet as pq
from tokenizers import Tokenizer
from jinja2.sandbox import ImmutableSandboxedEnvironment
from hazirla_veri import PROJE, HAM_VERI, HAZIR_VERI, RAPORLAR, MODEL, temiz_kayit, soru_kimligi

MAKS_TOKEN = 512
HEDEF_TRAIN = 50_000
HEDEF_VAL = 1500
rng = random.Random(42)
ikinci_elemesi = Counter()
tokenizer = Tokenizer.from_file(str(MODEL / 'tokenizer.json'))
sablon = ImmutableSandboxedEnvironment(trim_blocks=True, lstrip_blocks=True).from_string(
    (MODEL / 'chat_template.jinja').read_text(encoding='utf-8'))


def donustur(kayitlar, sayac):
    metinler = []
    for kayit in kayitlar:
        mesajlar = kayit['messages']
        # İstemde boş thinking bloğu kullanarak kısa, doğrudan yanıt biçimini öğretiyoruz.
        istem = sablon.render(messages=mesajlar[:-1], tools=None,
                              add_generation_prompt=True, enable_thinking=False)
        tam = sablon.render(messages=mesajlar, tools=None,
                            add_generation_prompt=False, enable_thinking=False)
        if not tam.startswith(istem):
            raise RuntimeError('Sohbet şablonu ile cevap sınırı uyuşmuyor.')
        metinler.extend([istem, tam])
    kodlar = tokenizer.encode_batch(metinler, add_special_tokens=False)
    for i, kayit in enumerate(kayitlar):
        istem_ids = kodlar[2*i].ids
        tam_ids = kodlar[2*i+1].ids
        if len(tam_ids) > MAKS_TOKEN:
            sayac['512_tokendan_uzun'] += 1
            continue
        if tam_ids[:len(istem_ids)] != istem_ids:
            sayac['token_sinirinda_birlesme'] += 1
            continue
        if len(tam_ids) - len(istem_ids) < 3:
            sayac['asistan_tokeni_cok_az'] += 1
            continue
        # -100, loss hesabında bu konumların hedef olmadığını belirtir.
        # Model soruyu yine okur; yalnızca doğru cevap tokenlarından öğrenme sinyali alır.
        yield {**kayit, 'input_ids': tam_ids, 'attention_mask': [1]*len(tam_ids),
               'labels': [-100]*len(istem_ids) + tam_ids[len(istem_ids):],
               'token_count': len(tam_ids), 'response_token_count': len(tam_ids)-len(istem_ids)}


def sec(gruplar, hedef):
    # Görev kotaları yeterli örnek yoksa boş bırakılmayıp diğer uygun görevlere aktarılır.
    kuyruk = {}
    for grup, kayitlar in gruplar.items():
        rng.shuffle(kayitlar)
        kuyruk[grup] = deque(kayitlar)
    secilen, kaynak_adedi, gorev_adedi = [], Counter(), Counter()
    kota = {'soru_cevap': int(hedef*.4), 'aciklama': int(hedef*.2),
            'ozetleme': int(hedef*.2), 'yeniden_yazma': int(hedef*.2)}
    for kota_acik in (True, False):
        while len(secilen) < hedef:
            once = len(secilen)
            for grup in sorted(kuyruk):
                gorev, kaynak = grup
                if not kuyruk[grup] or kaynak_adedi[kaynak] >= int(hedef*.15):
                    continue
                if kota_acik and gorev_adedi[gorev] >= kota[gorev]:
                    continue
                secilen.append(kuyruk[grup].popleft())
                kaynak_adedi[kaynak] += 1
                gorev_adedi[gorev] += 1
                if len(secilen) == hedef:
                    break
            if len(secilen) == once:
                break
    rng.shuffle(secilen)
    return secilen


def oku_train():
    korunan = set()
    for bolum in ('validation','test'):
        for yol in HAM_VERI.glob(f'{bolum}-*.parquet'):
            for parti in pq.ParquetFile(yol).iter_batches(batch_size=512,columns=['messages']):
                for satir in parti.to_pylist():
                    for mesaj in satir['messages']:
                        if mesaj.get('role')=='user':
                            korunan.add(soru_kimligi(mesaj['content']))
    gorulen = set()
    # İnceleme sırasında bulunan yanlış eşleşmelerin soru hash'lerini açık bir dışlama listesinde tutuyoruz.
    dislama = PROJE/'elle_dislanan_sorular.json'
    elle = set(json.loads(dislama.read_text(encoding='utf-8'))) if dislama.exists() else set()
    with (HAZIR_VERI / 'aday_havuzu.jsonl').open(encoding='utf-8') as f:
        for satir in f:
            kayit = temiz_kayit(json.loads(satir),ikinci_elemesi)
            if kayit is None:
                continue
            h = kayit['prompt_hash']
            if h in korunan or h in gorulen or h in elle:
                ikinci_elemesi['normalize_soru_tekrari_veya_elle_dislanan'] += 1
                continue
            gorulen.add(h)
            yield kayit


def oku_val(sayac):
    gorulen = set()
    for dosya in sorted(HAM_VERI.glob('validation-*.parquet')):
        for parti in pq.ParquetFile(dosya).iter_batches(batch_size=256):
            for satir in parti.to_pylist():
                temiz = temiz_kayit(satir, sayac)
                if temiz is not None and temiz['prompt_hash'] not in gorulen:
                    gorulen.add(temiz['prompt_hash'])
                    yield temiz


def hazirla(adi, kayitlar, hedef):
    sayac = Counter()
    gruplar = defaultdict(list)
    parti = []
    n = 0
    for kayit in kayitlar:
        parti.append(kayit)
        if len(parti) < 256:
            continue
        for sonuc in donustur(parti, sayac):
            gruplar[(sonuc['task_candidate'], sonuc['source_dataset'])].append(sonuc)
        n += len(parti)
        parti = []
        if n % 5120 == 0:
            print(f'{adi}: {n:,} aday tokenize edildi', flush=True)
    if parti:
        for sonuc in donustur(parti, sayac):
            gruplar[(sonuc['task_candidate'], sonuc['source_dataset'])].append(sonuc)
    secilen = sec(gruplar, hedef)
    if not secilen:
        raise RuntimeError(f'{adi} için örnek kalmadı.')
    yol = HAZIR_VERI / f'{adi}.parquet'
    pq.write_table(pa.Table.from_pylist(secilen), yol, compression='zstd')
    rapor = {'kayit': len(secilen), 'hedef': hedef, 'gorev_adaylari': dict(Counter(x['task_candidate'] for x in secilen)),
             'kaynaklar': dict(Counter(x['source_dataset'] for x in secilen)),
             'toplam_token': sum(x['token_count'] for x in secilen),
             'asistan_hedef_tokeni': sum(x['response_token_count'] for x in secilen),
             'min_token': min(x['token_count'] for x in secilen),
             'max_token': max(x['token_count'] for x in secilen), 'token_elemesi': dict(sayac)}
    # Kontrol örnekleri eğitimin doğruluğunu kanıtlamaz; elle inceleme ve sunumda açıklama için saklanır.
    with (RAPORLAR / f'{adi}_inceleme.jsonl').open('w', encoding='utf-8') as f:
        for x in secilen[:40]:
            f.write(json.dumps({k:v for k,v in x.items() if k not in ['input_ids','labels','attention_mask']}, ensure_ascii=False)+'\n')
    print(adi.upper(), json.dumps(rapor, ensure_ascii=False), flush=True)
    return rapor, {x['prompt_hash'] for x in secilen}


if __name__ == '__main__':
    train_rapor, train_kimlik = hazirla('train', oku_train(), HEDEF_TRAIN)
    val_rapor, val_kimlik = hazirla('validation', oku_val(Counter()), HEDEF_VAL)
    if train_kimlik & val_kimlik:
        raise RuntimeError('Train / validation arasında aynı normalize soru var.')
    rapor = {'max_seq_length': MAKS_TOKEN, 'train': train_rapor, 'validation': val_rapor,
             'ikinci_elemesi': dict(ikinci_elemesi),
             'prompt_hash_overlap': 0, 'labels': 'İstem=-100, asistan cevabı ve bitiş tokenları=hedef',
             'sinir': 'Otomatik filtre ve kural tabanlı görev adayları; tüm cevaplar olgusal olarak doğrulanmadı.'}
    (RAPORLAR / 'hazir_veri_raporu.json').write_text(json.dumps(rapor,ensure_ascii=False,indent=2),encoding='utf-8')
    print('TOKEN HAZIRLIĞI TAMAMLANDI', flush=True)
