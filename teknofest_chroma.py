"""E5 vektörleri için yerel ve kalıcı ChromaDB deposu; LLM veya bulut servisi çağırmaz."""
from hashlib import sha256
import json
from pathlib import Path
import re

import numpy as np

from teknofest_kaynaklari import VERI

E5_REVISION = '614241f622f53c4eeff9890bdc4f31cfecc418b3'


class ChromaVektorDeposu:
    def __init__(self, parcalar, durum_bildir=None, yol=None):
        import chromadb
        from chromadb.config import Settings

        self.parcalar = parcalar
        self.bildir = durum_bildir or (lambda metin: None)
        self.yol = Path(yol) if yol else VERI/'chromadb'
        # Yerel disk kullanıyoruz: hesap/API anahtarı gerekmiyor. Varsayılan embedding
        # fonksiyonunu kapatıyoruz; Chroma bizim E5 yerine başka model indirmemeli.
        self.istemci = chromadb.PersistentClient(
            path=str(self.yol.resolve()), settings=Settings(anonymized_telemetry=False))
        icerik = [(p['id'],p['baslik'],p['tur'],p['url'],p['sayfa']) for p in parcalar]
        self.ozet = sha256(json.dumps(
            ['e5-mean-normalize-384',E5_REVISION,icerik],ensure_ascii=False).encode()).hexdigest()[:20]
        self.ad = 'teknofest_e5_'+self.ozet
        # Her kaynak sürümünü ayrı koleksiyonla hazırlıyoruz. Yenisi tamamlanmadan
        # açık isteklerin kullandığı önceki koleksiyonu değiştirmiyoruz veya silmiyoruz.
        self.koleksiyon = self.istemci.get_or_create_collection(
            name=self.ad, embedding_function=None,
            configuration={'hnsw':{'space':'cosine','ef_search':128,'num_threads':4}},
            metadata={'icerik_ozeti':self.ozet,'embedding_model':'intfloat/multilingual-e5-small',
                      'embedding_revision':E5_REVISION,'hazir':False})

    @property
    def hazir(self):
        meta = self.koleksiyon.metadata or {}
        return (meta.get('hazir') is True and meta.get('icerik_ozeti')==self.ozet
                and self.koleksiyon.count()==len(self.parcalar))

    def hazirla(self, vektorleri_getir):
        if self.hazir:
            self.bildir(f'ChromaDB hazır: {self.koleksiyon.count()} kayıt.')
            return
        # Hazır koleksiyonda bu callback çağrılmaz; .npy dosyası ilk aktarım için
        # kullanılabilir ama sonraki açılışlarda arama için gerekli değildir.
        vektorler = vektorleri_getir()
        if vektorler.shape != (len(self.parcalar),384) or not np.isfinite(vektorler).all():
            raise ValueError('E5 vektörlerinin boyutu veya değerleri geçersiz.')
        for bas in range(0,len(self.parcalar),256):
            batch = self.parcalar[bas:bas+256]
            metadatalar = []
            for p in batch:
                metadatalar.append({'yarisma_id':p['yarisma_id'],'baslik':p['baslik'],
                    'tur':p['tur'],'url':p['url'],'sayfa':p['sayfa'] or 0,
                    'aranabilir':not bool(re.search(r'\.{5,}',p['metin']))})
            # upsert yarım kalan bir aktarımın güvenle tekrarlanmasını sağlar.
            self.koleksiyon.upsert(ids=[p['id'] for p in batch],
                documents=[p['metin'] for p in batch],metadatas=metadatalar,
                embeddings=np.asarray(vektorler[bas:bas+len(batch)],dtype=np.float32).tolist())
            self.bildir(f'ChromaDB aktarımı: {min(bas+256,len(self.parcalar))}/{len(self.parcalar)}')
        if self.koleksiyon.count()!=len(self.parcalar):
            raise ValueError('ChromaDB kayıt sayısı kaynak parçalarıyla uyuşmuyor.')
        self.koleksiyon.modify(metadata={**(self.koleksiyon.metadata or {}),'hazir':True})

    def ara(self, sorgu_vektoru, yarisma_idleri=None, amac_sorusu=False, adet=30):
        filtreler = [{'aranabilir':True}]
        if yarisma_idleri:
            filtreler.append({'yarisma_id':{'$in':list(yarisma_idleri)}})
        if amac_sorusu:
            filtreler.append({'tur':'aciklama'})
        where = {'$and':filtreler} if len(filtreler)>1 else filtreler[0]
        # query_embeddings kullanıyoruz; sorgu vektörünü yerel E5 üretmiştir.
        # ChromaDB HNSW ile cosine uzaklığına göre anlamsal adayları döndürür.
        sonuc = self.koleksiyon.query(
            query_embeddings=np.asarray(sorgu_vektoru,dtype=np.float32).reshape(1,-1).tolist(),
            n_results=adet,where=where,include=['distances'])
        return list(zip(sonuc['ids'][0],sonuc['distances'][0]))
