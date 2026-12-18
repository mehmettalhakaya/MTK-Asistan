"""Kalıcı Chroma kayıtlarını, kaynak filtrelerini ve gerçek RRF katkılarını doğrular."""
import json
import math
from pathlib import Path
from unittest.mock import patch

from teknofest_arama import HibritArama
from teknofest_chroma import ChromaVektorDeposu
from teknofest_kaynaklari import PROJE


def main():
    a = HibritArama()
    # Bu betik ilk aktarım tamamlandıktan sonra ayrı süreçte çalışır.
    # Hazır Chroma koleksiyonu varken eski .npy dosyası okunmamalıdır.
    with patch('teknofest_arama.np.load', side_effect=AssertionError('Gereksiz .npy okuma')):
        assert a.semantigi_hazirla(),a.semantik_hata
    assert a.chroma.hazir
    assert a.chroma.koleksiyon.count()==len(a.parcalar)
    tekrar = ChromaVektorDeposu(a.parcalar)
    tekrar.hazirla(lambda: (_ for _ in ()).throw(AssertionError('Gereksiz embedding hesabı')))
    rapor = {'motor':'BM25 + ChromaDB (E5) + RRF','koleksiyon':a.chroma.ad,
        'kayit':a.chroma.koleksiyon.count(),'npy_olmadan_acildi':True,'sorular':[]}
    vakalar = [
        ('Roket Yarışması A1 öğrenci koşulları nelerdir?',['roket-yarismasi'],False),
        ('Roket Yarışması ile Model Uydu Yarışmasının amaçlarını karşılaştır.',
            ['roket-yarismasi','model-uydu-yarismasi'],True),
        ('Model Uydu Yarışması neyi amaçlıyor?',['model-uydu-yarismasi'],True),
    ]
    for soru,kimlikler,amac in vakalar:
        rows,token = a.ara(soru,kimlikler,4)
        assert rows and token>0
        assert all(r['yarisma_id'] in kimlikler for r in rows)
        assert not amac or all(r['tur']=='aciklama' for r in rows)
        if len(kimlikler)>1:
            assert set(kimlikler)<=set(r['yarisma_id'] for r in rows[:2])
        for r in rows:
            # Aynı gerçek sonuçta iki sıra katkısını denetliyoruz; ham cosine ve
            # BM25 skorlarını toplamadığımızı bu kontrol açıkça gösterir.
            beklenen = sum(1/(60+r[k]) for k in ['bm25_sira','chroma_sira'] if r[k] is not None)
            assert math.isclose(r['rrf'],beklenen,rel_tol=1e-12)
        assert any(r['bm25_sira'] and r['chroma_sira'] for r in rows)
        ilk = rows[0]
        kayit = a.chroma.koleksiyon.get(ids=[ilk['id']],include=['documents','metadatas'])
        assert kayit['documents'][0]==ilk['metin']
        assert kayit['metadatas'][0]['url']==ilk['url']
        assert kayit['metadatas'][0]['sayfa']==(ilk['sayfa'] or 0)
        rapor['sorular'].append({'soru':soru,'embedding_token':token,
            'sonuclar':[{k:r[k] for k in ['id','yarisma_id','tur','sayfa','rrf','bm25_sira','chroma_sira','chroma_mesafe']} for r in rows]})
    klasor=PROJE/'raporlar/chroma';klasor.mkdir(exist_ok=True)
    (klasor/'kontroller.json').write_text(json.dumps(rapor,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f"Chroma kalıcılığı, {rapor['kayit']} kayıt, 3 filtreli sorgu ve RRF katkıları doğrulandı.")


if __name__=='__main__': main()
