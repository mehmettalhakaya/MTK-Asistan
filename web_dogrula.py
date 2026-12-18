"""Gerçek HTTP API üzerinden küçük bir duman testi ve iki model karşılaştırması."""
import json
from pathlib import Path
import urllib.request
import urllib.error

PROJE = Path(__file__).resolve().parent
ADRES = 'http://127.0.0.1:7860'


def oku(yol):
    with urllib.request.urlopen(ADRES+yol, timeout=20) as yanit:
        return json.load(yanit)


def main():
    assert oku('/api/durum')['asama'] == 'hazir', 'Önce web ekranından modeli yükle.'
    sorular = oku('/api/sorular')
    rapor = []
    for kimlik in ['val_53', 'val_55', 'val_12']:
        soru = next(s for s in sorular if s['id'] == kimlik)
        for model in ['hazir', 'egitilmis']:
            veri = {'model': model, 'mesajlar': [{'role': 'user', 'content': soru['soru']}]}
            istek = urllib.request.Request(ADRES+'/api/sohbet', data=json.dumps(veri).encode('utf-8'),
                headers={'Content-Type': 'application/json'})
            olaylar = []
            with urllib.request.urlopen(istek, timeout=240) as yanit:
                for satir in yanit:
                    olay = json.loads(satir)
                    assert olay['tur'] != 'hata', olay
                    olaylar.append(olay)
            sonuc = next(o for o in olaylar if o['tur'] == 'sonuc')
            assert sonuc['toplam_token'] == sonuc['giris_token'] + sonuc['cikis_token']
            assert 0 < sonuc['cikis_token'] <= 256
            assert 0 < sonuc['giris_token'] <= 512
            assert sonuc['sure_saniye'] > 0
            # Akışın tamamı ve son decode aynı cevabı temsil etmeli.
            assert ''.join(o['metin'] for o in olaylar if o['tur'] == 'parca').strip() == sonuc['cevap']
            rapor.append({'soru': soru, 'sonuc': sonuc})
            klasor = PROJE/'raporlar/web_karsilastirma'
            klasor.mkdir(parents=True, exist_ok=True)
            (klasor/'sonuclar.json').write_text(json.dumps(rapor,ensure_ascii=False,indent=2),encoding='utf-8')
            print(kimlik, model, sonuc['cikis_token'], round(sonuc['sure_saniye'],2), flush=True)
    print('API akışı, token toplamları ve iki model karşılaştırması doğrulandı.', flush=True)


if __name__ == '__main__':
    main()
