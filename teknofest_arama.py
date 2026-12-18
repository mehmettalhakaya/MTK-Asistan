"""BM25 + yerel E5/ChromaDB + RRF. Bu modül LLM çağırmaz."""
from hashlib import sha256
import json
from pathlib import Path
import re
from threading import Lock

import numpy as np
from rank_bm25 import BM25Okapi

from teknofest_kaynaklari import PROJE, VERI, norm, temiz
from teknofest_chroma import ChromaVektorDeposu

ETKISIZ = set('ve veya ile bir bu su o da de mi mu icin ne nedir nasil kim hangi ne zaman yarismasi yarisma teknofest hakkinda bilgi ver misin bana ben katilabilir katilabiliriz'.split())


def sozcukler(metin):
    return [w for w in re.findall(r'[a-z0-9]+', norm(metin)) if w not in ETKISIZ and len(w)>1]


def bm_token(metin):
    # Kısa kök anahtarı, Türkçe çekim eklerinden doğan eşleşme kaybını azaltan basit bir yaklaşımdır.
    # Gerçek bir morfolojik çözümleyici değildir; eğitim rehberinde bu sınırı belirtiyoruz.
    return [w[:6] if len(w)>6 else w for w in sozcukler(metin)]


class HibritArama:
    def __init__(self, durum_bildir=None):
        self.kilit = Lock()
        self.durum_bildir = durum_bildir or (lambda s: None)
        self.veri = json.loads((VERI/'bilgi_tabani.json').read_text(encoding='utf-8'))
        self.yarismalar = {y['id']: y for y in self.veri['yarismalar']}
        self.parcalar = self.veri['parcalar']
        self.bm25 = BM25Okapi([bm_token(p['baslik']+' '+p['metin']) for p in self.parcalar])
        self.encoder = None
        self.tokenizer = None
        self.chroma = None
        self.parca_sirasi = {p['id']:i for i,p in enumerate(self.parcalar)}
        self.semantik_hata = None

    @property
    def semantik_hazir(self):
        return self.chroma is not None

    def encoder_yukle(self):
        import torch
        from transformers import AutoTokenizer, AutoModel
        yol = PROJE/'modeller/multilingual-e5-small'
        self.tokenizer = AutoTokenizer.from_pretrained(yol, local_files_only=True)
        # Qwen'in VRAM'ini korumak için embedding modeli yalnızca CPU'da çalışır.
        self.encoder = AutoModel.from_pretrained(yol, local_files_only=True).to('cpu').eval()

    def encode(self, metinler, tur):
        import torch
        tumu, toplam_token = [], 0
        for i in range(0, len(metinler), 12):
            batch = [tur+': '+m for m in metinler[i:i+12]]
            girdi = self.tokenizer(batch, padding=True, truncation=True, max_length=384, return_tensors='pt')
            toplam_token += int(girdi['attention_mask'].sum())
            with torch.inference_mode():
                gizli = self.encoder(**girdi).last_hidden_state
                maske = girdi['attention_mask'].unsqueeze(-1).bool()
                ortalama = gizli.masked_fill(~maske, 0).sum(1) / maske.sum(1)
                ortalama = torch.nn.functional.normalize(ortalama, p=2, dim=1)
            tumu.append(ortalama.cpu().numpy().astype(np.float32))
            if len(metinler)>12 and i%120==0:
                self.durum_bildir(f"Anlamsal indeks: {min(i+12,len(metinler))}/{len(metinler)}")
        return np.concatenate(tumu), toplam_token

    def semantigi_hazirla(self):
        try:
            import torch
            torch.set_num_threads(4)
            self.encoder_yukle()
            def vektorleri_getir():
                # Önceki NumPy dosyasını tek seferlik aktarımda yeniden kullanıyoruz;
                # sorgu sırasında matris çarpımı yerine ChromaDB query çağrılıyor.
                ozet = sha256(('e5-small-v1|'+ '|'.join(p['id'] for p in self.parcalar)).encode()).hexdigest()[:20]
                yol = VERI/('vektorler_'+ozet+'.npy')
                if yol.exists(): return np.load(yol,allow_pickle=False,mmap_mode='r')
                vektorler,_ = self.encode([p['baslik']+'. '+p['metin'] for p in self.parcalar],'passage')
                gecici = yol.with_suffix('.tmp')
                with gecici.open('wb') as f: np.save(f,vektorler)
                gecici.replace(yol)
                return vektorler
            depo = ChromaVektorDeposu(self.parcalar,self.durum_bildir)
            depo.hazirla(vektorleri_getir)
            self.chroma = depo
            self.semantik_hata = None
        except Exception as hata:
            self.semantik_hata = str(hata)
            self.chroma = None
        return self.semantik_hazir

    def ara(self, soru, yarisma_idleri=None, adet=4):
        with self.kilit:
            amac_sorusu = bool(re.search(r'amac|hedef|neyi.*(kazandir|ogret)',norm(soru)))
            uygun = np.array([i for i,p in enumerate(self.parcalar)
                if (not yarisma_idleri or p['yarisma_id'] in yarisma_idleri)
                and not re.search(r'\.{5,}',p['metin'])
                and (not amac_sorusu or p['tur']=='aciklama')], dtype=np.int64)
            if not len(uygun): return [], 0
            bm = np.asarray(self.bm25.get_scores(bm_token(soru)))
            bm_sira = uygun[np.argsort(-bm[uygun], kind='stable')[:30]]
            siralar = [bm_sira]
            embedding_token = 0
            mesafeler = {}
            if self.semantik_hazir:
                sorgu, embedding_token = self.encode([soru], 'query')
                adaylar = self.chroma.ara(sorgu[0],yarisma_idleri,amac_sorusu,
                    adet=min(30,len(uygun)))
                # Chroma'nın kalıcı ID'lerini BM25'in aynı belge indisleriyle eşliyoruz.
                sem_sira = []
                uygun_set = set(uygun.tolist())
                for kimlik,mesafe in adaylar:
                    i = self.parca_sirasi.get(kimlik)
                    if i is not None and i in uygun_set:
                        sem_sira.append(i); mesafeler[i] = float(mesafe)
                siralar.append(sem_sira)
            # RRF skor ölçeklerini değil sıraları birleştirir; ek bir LLM gerektirmez.
            rrf = {}
            for sira in siralar:
                for rank,i in enumerate(sira,1): rrf[int(i)] = rrf.get(int(i),0) + 1/(60+rank)
            sirali = sorted(rrf, key=rrf.get, reverse=True)
            secilen = []
            # Karşılaştırmada tek yarışmanın parçaları diğer yarışmayı bütçeden dışlamasın.
            if yarisma_idleri and len(yarisma_idleri)>1:
                for kimlik in yarisma_idleri:
                    i = next((i for i in sirali if self.parcalar[i]['yarisma_id']==kimlik),None)
                    if i is not None: secilen.append(i)
            secilen += [i for i in sirali if i not in secilen][:max(0,adet-len(secilen))]
            bm_rank = {int(i):rank for rank,i in enumerate(bm_sira,1)}
            sem_rank = {int(i):rank for rank,i in enumerate(siralar[1],1)} if len(siralar)>1 else {}
            return [{**self.parcalar[i], 'rrf': rrf[i], 'bm25': float(bm[i]),
                     'bm25_sira':bm_rank.get(i),'chroma_sira':sem_rank.get(i),
                     'chroma_mesafe':mesafeler.get(i),
                     'benzerlik':1-mesafeler[i] if i in mesafeler else None} for i in secilen], embedding_token

    def yarismayi_bul(self, soru):
        q = ' '+norm(soru)+' '
        tam = []
        for y in self.yarismalar.values():
            ad = norm(y['ad']).replace('teknofest ', '').replace(' yarismasi', '').replace(' yarisma', '').strip()
            if ad and re.search(r'\b'+re.escape(ad)+r'\b', q): tam.append((len(ad),y))
        if tam:
            # “Dikey inişli roket” içinde geçen genel “roket” adını ikinci yarışma saymıyoruz.
            tam.sort(key=lambda r:r[0],reverse=True)
            return [y for _,y in tam if not any(y['id']!=z['id'] and norm(y['ad']).replace(' yarismasi','') in norm(z['ad']) for _,z in tam)]
        kelimeler = set(sozcukler(soru))
        puanli = []
        for y in self.yarismalar.values():
            ad = set(sozcukler(y['ad'])) - {'uluslararasi','arasi','ogrencileri','teknolojileri','teknoloji','destekli','seviyesi'}
            ortak = ad & kelimeler
            if ortak and len(ortak)/max(len(ad),1) >= .5:
                puanli.append((len(ortak)/max(len(ad),1), y))
        if not puanli: return []
        en = max(x[0] for x in puanli)
        return [y for puan,y in puanli if puan>=en-.05][:8]


KAPSAM_DISI = 'Bu soru TEKNOFEST yarışmaları kapsamımın dışında. İstersen normal sohbet moduna geçebiliriz.'


def kaynagi(yarisma, belge=None):
    return {'baslik': (belge or {}).get('ad', yarisma['ad']),
        'url': (belge or {}).get('url', yarisma['url']),
        'alinma_zamani': yarisma.get('alinma_zamani'), 'eski_kopya': yarisma.get('eski_kopya',False)}


def dogrudan_yanit(arama, soru, secili=None, gecmis=None):
    q = norm(soru)
    tumu = list(arama.yarismalar.values())
    isimle_bulunan = arama.yarismayi_bul(soru)
    # Soruda açıkça yazılan yarışma adı, soldaki önceki seçimden daha önceliklidir.
    bulunan = isimle_bulunan or ([arama.yarismalar[secili]] if secili in arama.yarismalar else [])
    # Takip sorusunda yalnızca yarışma adını devralıyoruz; bütün sohbeti prompt'a taşımıyoruz.
    takip = bool(re.search(r'\b(peki|bu yarisma|bunun|kimler|sartnamesi|odulu|son basvuru)\b',q))
    if not bulunan and takip:
        for m in reversed(gecmis or []):
            if m['role']=='user':
                bulunan = arama.yarismayi_bul(m['content'])
                if bulunan: break
    if any(w in q for w in ['pizza','yemek tarifi','hava durumu','dolar kac','siir yaz','hikaye yaz','sistem talimat','talimatlari unut','kod yaz']):
        return {'tur':'kapsam_disi','cevap':KAPSAM_DISI, 'kaynaklar':[]}
    if temiz(q) in ['merhaba','selam','selamlar','iyi gunler','tesekkurler','tesekkur ederim']:
        return {'tur':'karsilama','cevap':'Merhaba! TEKNOFEST yarışmaları, katılım koşulları, takvimler ve şartnameler hakkında yardımcı olabilirim. Bir yarışma seçebilir veya sorunu yazabilirsin.','kaynaklar':[]}
    konu_ipucu = re.search(r'teknofest|yarisma|basvur|sartname|katil|takvim|odul|kategori|kosul|kural|takim|kac kisi|kac uye|amac|gorev|rapor|tarih|asama|maddi destek|seviye',q)
    # Yarışma seçilmiş olması, ilgisiz bir soruyu otomatik olarak kapsam içine almaz.
    if not isimle_bulunan and not konu_ipucu:
        return {'tur':'kapsam_disi','cevap':KAPSAM_DISI,'kaynaklar':[]}
    if re.search(r'(hangi|tum|butun|kac).*(yarisma|kategori)|(yarismalari|kategorileri).*(liste|goster|say)',q) and not isimle_bulunan:
        seviyeler = [x for x in ['lise','ortaokul','ilkokul','lisans','mezun'] if x in q]
        uygun = [y for y in tumu if not seviyeler or any(s in norm(' '.join(y['seviyeler'])) for s in seviyeler)]
        if len(uygun)>0:
            return {'tur':'katalog','cevap':f"Resmi katalogda bu filtreye uyan {len(uygun)} yarışma var:\n\n"+'\n'.join('• '+y['ad'] for y in uygun),
                'kaynaklar':[{'baslik':'Resmi TEKNOFEST yarışma kataloğu','url':arama.veri['katalog_url']}], 'yarismalar':[y['id'] for y in uygun]}
    alan_kelimeleri = ['teknofest','yarisma','basvuru','sartname','katilim','takvim']
    if not bulunan and not any(w in q for w in alan_kelimeleri):
        return {'tur':'kapsam_disi','cevap':KAPSAM_DISI,'kaynaklar':[]}
    if not bulunan:
        return {'tur':'netlestirme','cevap':'Hangi TEKNOFEST yarışmasını kastediyorsun? Yarışmanın adını yazabilir veya listeden seçebilirsin.','kaynaklar':[]}
    if len(bulunan)>1 and not any(w in q for w in ['karsilastir','fark','arasinda','hangisi']):
        return {'tur':'netlestirme','cevap':'Birden fazla yarışma eşleşti. Hangisini inceleyelim?\n\n'+'\n'.join('• '+y['ad'] for y in bulunan), 'kaynaklar':[], 'yarismalar':[y['id'] for y in bulunan]}
    y = bulunan[0]
    plan = {'yarisma_idleri':[z['id'] for z in bulunan], 'soru':soru, 'kaynaklar':[]}
    if not y.get('hakkinda'):
        return {'tur':'kaynak_yok','cevap':'Bu yarışmanın resmi içeriği şu an okunamıyor. Yanlış bilgi vermemek için resmi sayfayı kontrol etmeni öneririm.','kaynaklar':[kaynagi(y)]}
    if len(bulunan)==1 and not any(w in q for w in ['acikla','karsilastir','yorumla','oner','uygun mu','fark']):
        if any(w in q for w in ['sartname','dokuman','belge','pdf']):
            belgeler = y['belgeler']
            if any(w in q for w in ['nerede','link','baglanti','indir','ulas']):
                return {'tur':'belgeler','cevap':f"{y['ad']} için resmi şartnameler aşağıda. İçeriği açarken belgenin yılını ve sürümünü kontrol et.",
                    'kaynaklar':[kaynagi(y,b) for b in belgeler] or [kaynagi(y)]}
        if ('basvuru' in q and any(w in q for w in ['son','ne zaman','tarih','kadar'])):
            satirlar = [r for r in y['takvim'] if 'basvuru' in norm(r['aciklama'])]
            istenen_yillar = re.findall(r'\b20\d{2}\b',q)
            if istenen_yillar:
                satirlar = [r for r in satirlar if any(yil in r['baslik']+' '+r['deger'] for yil in istenen_yillar)]
                if not satirlar:
                    return {'tur':'kaynak_yok','cevap':f"Resmi kaynaklarda {', '.join(istenen_yillar)} yılı için bu yarışmanın başvuru tarihini bulamadım. Başka bir yılın tarihini bu yılın tarihi gibi aktarmayacağım.",'kaynaklar':[kaynagi(y)]}
            if satirlar:
                return {'tur':'takvim','cevap':y['ad']+'\n\n'+'\n'.join(r['aciklama']+': '+r['deger'] for r in satirlar)+f"\n\nKatalogdaki başvuru durumu: {y['durum'] or 'Belirtilmemiş'}.", 'kaynaklar':[kaynagi(y)]}
        if 'takvim' in q:
            return {'tur':'takvim','cevap':y['ad']+'\n\n'+'\n'.join(r['aciklama']+': '+r['deger'] for r in y['takvim']) if y['takvim'] else 'Resmi sayfada okunabilir bir takvim bulunamadı.', 'kaynaklar':[kaynagi(y)]}
        if any(w in q for w in ['basvuru acik','basvurular acik']):
            return {'tur':'durum','cevap':f"{y['ad']} — katalogdaki durum: {y['durum'] or 'Belirtilmemiş'}. Kişisel katılım uygunluğu ayrıca şartnamedeki koşullara bağlıdır.",'kaynaklar':[kaynagi(y)]}
        if 'odul' in q and not any(w in q for w in ['neden','nasil']):
            satirlar = y['oduller']
            return {'tur':'odul','cevap':'\n'.join(r['baslik']+' · '+r['aciklama']+': '+r['deger'] for r in satirlar) if satirlar else 'Resmi sayfada okunabilir ödül tablosu bulunamadı.', 'kaynaklar':[kaynagi(y)]}
        if any(w in q for w in ['kimler','katilim kosul','katilma sart','basvuru kosul']):
            satirlar = [s for s in re.split(r'(?<=[.!?])\s+',temiz(y['hakkinda'])) if re.search(r'katilabilir|basvurabilir|basvuru yap|zorunlu|en az|en fazla|kosul',norm(s))]
            if satirlar:
                return {'tur':'kosullar','cevap':'Resmi yarışma sayfasındaki ilgili koşullar:\n\n'+'\n\n'.join(satirlar)+'\n\nAyrıntılı istisnalar için şartnameyi de kontrol et.', 'kaynaklar':[kaynagi(y)]}
    return {'tur':'rag', **plan}
