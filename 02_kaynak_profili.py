"""Egitim verisinin kaynak dagilimini yerelde hesaplar; model egitmez."""
from pathlib import Path
from collections import Counter, defaultdict
import json
import pyarrow.parquet as pq

PROJE = Path(__file__).resolve().parent
VERI = PROJE.parent / 'MercanAI-Turkce-SFT-QA-3.7M' / 'data'


def main():
    kaynaklar = defaultdict(lambda: {'count':0, 'sum_score':0.0, 'licenses':Counter()})
    dosyalar = sorted(VERI.glob('train-*.parquet'))
    if not dosyalar:
        raise FileNotFoundError(f'Eğitim dosyası bulunamadı: {VERI}')
    print('Kaynak taraması başladı...', flush=True)
    for n,dosya in enumerate(dosyalar,1):
        # Mesajları okumak gerekmediğinden yalnızca küçük üç sütunu yüklüyoruz.
        for parti in pq.ParquetFile(dosya).iter_batches(batch_size=32768,
                columns=['source_dataset','source_license','quality_score']):
            for kayit in parti.to_pylist():
                bilgi = kaynaklar[kayit['source_dataset']]
                bilgi['count'] += 1
                bilgi['sum_score'] += kayit['quality_score'] or 0
                bilgi['licenses'][kayit['source_license']] += 1
        print(f'{n}/{len(dosyalar)} dosya tamamlandı', flush=True)
    rapor = {k:{'count':v['count'], 'mean_score':v['sum_score']/v['count'],
                 'licenses':dict(v['licenses'])} for k,v in kaynaklar.items()}
    hedef = PROJE/'raporlar'
    hedef.mkdir(exist_ok=True)
    (hedef/'kaynak_profili.json').write_text(json.dumps(rapor,ensure_ascii=False,indent=2),encoding='utf-8')
    for ad,bilgi in sorted(rapor.items(),key=lambda x:-x[1]['count']):
        print(f'{bilgi["count"]:>10,} | {ad}')


if __name__ == '__main__':
    main()
