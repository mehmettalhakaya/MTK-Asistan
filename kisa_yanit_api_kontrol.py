"""Kısa yanıt politikasını gerçek yerel HTTP/GPU akışında ölçer; eğitim başlatmaz."""
import json
from pathlib import Path
import requests

PROJE = Path(__file__).resolve().parent
RAPOR = PROJE/'raporlar/kisa_yanit'


def sor(soru, mod='sohbet', gecmis=None):
    veri = {'mod':mod,'model':'hazir','mesajlar':list(gecmis or [])+[{'role':'user','content':soru}]}
    with requests.post('http://127.0.0.1:7860/api/sohbet',json=veri,stream=True,timeout=240) as r:
        r.raise_for_status()
        parcalar, sonuc = [], None
        for satir in r.iter_lines():
            if not satir: continue
            olay = json.loads(satir)
            if olay['tur']=='hata': raise RuntimeError(olay['mesaj'])
            if olay['tur']=='parca': parcalar.append(olay['metin'])
            if olay['tur']=='sonuc': sonuc = olay
        assert sonuc is not None
        assert sonuc['toplam_token']==sonuc['giris_token']+sonuc['cikis_token']
        if sonuc.get('cikis_butcesi'):
            assert sonuc['cikis_token']<=sonuc['cikis_butcesi']
        return {'soru':soru,'mod':mod,'akis_parcalari':parcalar,'sonuc':sonuc}


def main():
    RAPOR.mkdir(exist_ok=True)
    cevaplar=[]
    for soru,mod in [
        ('Bir çalışma planı hazırlamama yardım et.','sohbet'),
        ('Python için günde 1 saatlik 3 günlük çalışma planını 3 kısa maddede öner.','sohbet'),
        ("Fransa'nın başkenti nedir?",'sohbet'),
        ('Roket Yarışması A1 kategorisinde takım üyelerinin öğrencilik koşulunu ve A1 dışındaki kategorilerden farkını kısa açıkla.','teknofest'),
        ('Roket Yarışması A1 kategorisinde takım üyelerinin öğrencilik koşulunu ve A1 dışındaki kategorilerden farkını kısa açıkla.','teknofest'),
        ('Roket Yarışması son başvuru tarihi nedir?','teknofest'),
    ]:
        kayit=sor(soru,mod);cevaplar.append(kayit)
        (RAPOR/'api_deneyi.json').write_text(json.dumps(cevaplar,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(kayit['sonuc'],ensure_ascii=False),flush=True)
    assert cevaplar[0]['sonuc']['toplam_token']==0
    assert cevaplar[0]['sonuc']['yontem']=='bilgi_iste'
    assert not cevaplar[1]['sonuc']['sinira_ulasti']
    assert all(f'Gün {gun}' in cevaplar[1]['sonuc']['cevap'] for gun in [1,2,3])
    assert cevaplar[2]['sonuc']['yanit_birim_hedefi']==1
    assert 'Paris' in cevaplar[2]['sonuc']['cevap']
    assert cevaplar[4]['sonuc']['yontem']=='onbellek'
    assert cevaplar[4]['sonuc']['toplam_token']==0
    assert cevaplar[5]['sonuc']['toplam_token']==0


if __name__=='__main__': main()
