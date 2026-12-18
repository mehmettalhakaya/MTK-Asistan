"""TEKNOFEST rehberi: kaynak güncelleme → hibrit arama → gerektiğinde kısa Qwen yanıtı."""
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import json
import os
from queue import Queue, Empty
from threading import Thread, Lock, Event
import time
from typing import Literal

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from teknofest_kaynaklari import PROJE, VERI, guncelle, norm, temiz
from teknofest_arama import HibritArama, dogrudan_yanit, KAPSAM_DISI, kaynagi
from teknofest_motor import QwenMotor, anahtar, onbellek_oku, onbellek_yaz
from kisa_yanit import normal_netlestirme

durum = {'asama':'hazirlaniyor','mesaj':'Kaynaklar hazırlanıyor…','hata':None,'guncelleniyor':False}
arama = None
motor = QwenMotor()
gpu_kilit, guncelleme_kilit = Lock(), Lock()
kapan = Event()


def ilerleme(mesaj): durum['mesaj'] = mesaj


def kaynaklari_hazirla(zorla=False):
    global arama
    if not guncelleme_kilit.acquire(blocking=False): return
    durum['guncelleniyor'] = True
    try:
        yol = VERI/'bilgi_tabani.json'
        if zorla or not yol.exists(): guncelle(ilerleme)
        yeni = HibritArama(ilerleme)
        # Hazır eski indeks, yenisi hazırlanırken istekleri karşılamayı sürdürür.
        if arama is None: arama = yeni
        durum['mesaj'] = 'Anlamsal arama hazırlanıyor…'
        yeni.semantigi_hazirla()
        arama = yeni
        durum.update(asama='hazir',hata=yeni.semantik_hata,
            mesaj='Kaynaklar ve ChromaDB hazır' if yeni.semantik_hazir else 'Anahtar kelime araması hazır; ChromaDB anlamsal araması yüklenemedi.')
    except Exception as hata:
        durum.update(asama='hazir' if arama else 'hata',hata=str(hata),
            mesaj='Önceki kaynaklarla devam ediliyor.' if arama else 'Kaynaklar hazırlanamadı.')
    finally:
        durum['guncelleniyor'] = False
        guncelleme_kilit.release()


def otomatik_guncelle():
    kaynaklari_hazirla()
    # Uygulama açıkken 24 saati aşmış kaynaklar otomatik yenilenir; her soru için site taranmaz.
    while not kapan.wait(300):
        if arama:
            son = datetime.fromisoformat(arama.veri['guncellendi'])
            if (datetime.now(timezone.utc)-son).total_seconds()>86400:
                kaynaklari_hazirla(zorla=True)


@asynccontextmanager
async def yasam(app):
    Thread(target=otomatik_guncelle,daemon=True).start()
    yield
    kapan.set()


app = FastAPI(title='MTK · TEKNOFEST Rehberi',lifespan=yasam,docs_url=None,redoc_url=None)
app.mount('/static',StaticFiles(directory=PROJE/'web'),name='static')


class Mesaj(BaseModel):
    role: Literal['user','assistant']
    content: str = Field(min_length=1,max_length=12000)


class Istek(BaseModel):
    mesajlar: list[Mesaj] = Field(min_length=1,max_length=80)
    mod: Literal['teknofest','sohbet'] = 'teknofest'
    model: Literal['hazir','egitilmis'] = 'hazir'
    yarisma: str | None = Field(default=None,max_length=160)


@app.get('/')
def ana_sayfa(): return FileResponse(PROJE/'web/index.html')


@app.get('/api/durum')
def durum_oku():
    return {**durum,'uygulama':'teknofest-rehberi','mesgul':gpu_kilit.locked(),'model_hazir':motor.model is not None,
        'kapsama':arama.veri['kapsama'] if arama else None,
        'guncellendi':arama.veri['guncellendi'] if arama else None,
        'surum':arama.veri['surum'] if arama else None,
        'hibrit':bool(arama and arama.semantik_hazir),
        'vektor_veritabani':'ChromaDB' if arama and arama.semantik_hazir else None,
        'chroma_kayit':arama.chroma.koleksiyon.count() if arama and arama.semantik_hazir else 0,
        'chroma_koleksiyon':arama.chroma.ad if arama and arama.semantik_hazir else None}


@app.get('/api/yarismalar')
def yarismalar():
    return [{'id':y['id'],'ad':y['ad'],'seviyeler':y['seviyeler'],'durum':y['durum'],
        'url':y['url']} for y in arama.veri['yarismalar']] if arama else []


@app.post('/api/guncelle')
def elle_guncelle():
    if guncelleme_kilit.locked(): raise HTTPException(409,'Kaynaklar zaten güncelleniyor.')
    Thread(target=kaynaklari_hazirla,kwargs={'zorla':True},daemon=True).start()
    return {'mesaj':'Resmi kaynaklar yenileniyor. Hazır kaynaklarla konuşmaya devam edebilirsin.'}


def sifir_sonuc(plan, baslangic, mod, model):
    return {'tur':'sonuc', **plan,'giris_token':0,'cikis_token':0,'toplam_token':0,
        'sure_saniye':time.perf_counter()-baslangic,'uretim_saniye':0,
        'embedding_token':0,'sinira_ulasti':False,'mod':mod,'model':model,
        'normal_sohbet_oner':plan['tur']=='kapsam_disi'}


def yanitla(istek,kuyruk,durdur):
    baslangic = time.perf_counter()
    try:
        mesajlar = [m.model_dump() for m in istek.mesajlar]
        for i,m in enumerate(mesajlar):
            if m['role'] != ('user' if i%2==0 else 'assistant'):
                raise ValueError('Sohbet mesajlarının sırası geçersiz.')
        if mesajlar[-1]['role']!='user': raise ValueError('Son mesaj soru olmalı.')
        soru = mesajlar[-1]['content']
        gecmis = mesajlar[:-1]
        yerel_arama = arama  # Güncelleme sırasında tek bir indeks sürümüyle yanıtı tamamla.
        plan, parcalar, embedding_token, cache_key = None, None, 0, None
        if istek.mod=='sohbet':
            # Konu/zamanı belirsiz genel plan için modeli açıp hayali bir günlük
            # program üretmek yerine kullanıcıdan gerekli bilgiyi istiyoruz.
            netlestirme = normal_netlestirme(soru,gecmis)
            if netlestirme:
                yanit = sifir_sonuc({'tur':'bilgi_iste','cevap':netlestirme,'kaynaklar':[]},
                    baslangic,istek.mod,istek.model)
                yanit.update(tur='sonuc',yontem='bilgi_iste')
                kuyruk.put(yanit); return
        if istek.mod=='teknofest':
            if yerel_arama is None: raise ValueError('Resmi kaynaklar henüz hazır değil. Durum satırını bekle.')
            plan = dogrudan_yanit(yerel_arama,soru,istek.yarisma,gecmis)
            if plan['tur']!='rag':
                yanit = sifir_sonuc(plan,baslangic,istek.mod,istek.model)
                # İç planın “tur” alanını akış olayıyla karıştırmamak için ayrı adlandırıyoruz.
                yanit['yontem'] = plan['tur']; yanit['tur'] = 'sonuc'
                kuyruk.put(yanit); return
            kimlikler = plan['yarisma_idleri']
            konu = ' / '.join(yerel_arama.yarismalar[k]['ad'] for k in kimlikler)
            soru = konu+'. '+soru
            cache_key = anahtar(yerel_arama.veri['surum'],soru,istek.model,kimlikler)
            kayit = onbellek_oku(cache_key)
            if kayit:
                kuyruk.put({**kayit,'tur':'sonuc','yontem':'onbellek',
                    'onceki_llm_token':kayit['toplam_token'],'giris_token':0,'cikis_token':0,
                    'toplam_token':0,'embedding_token':0,'uretim_saniye':0,
                    'ilk_token_saniye':None,'token_saniye':0,
                    'sure_saniye':time.perf_counter()-baslangic})
                return
            kuyruk.put({'tur':'bilgi','mesaj':'Resmi kaynaklarda aranıyor…'})
            parcalar,embedding_token = yerel_arama.ara(soru,kimlikler,adet=4)
            if not parcalar: raise ValueError('Bu soruyu destekleyen okunabilir kaynak bulunamadı.')
        kuyruk.put({'tur':'bilgi','mesaj':'Yanıt hazırlanıyor. İlk model açılışı biraz sürebilir…'})
        motor.hazirla()
        if durdur.is_set(): return
        # RAG'de geçmişin tamamı kullanılmaz; yalnızca çözülmüş yarışma konusu gönderilir.
        yanit = motor.cevapla(soru,istek.model,parcalar,
            gecmis if istek.mod=='sohbet' else [],kuyruk,durdur)
        kullanilan = yanit.pop('kullanilan')
        kaynaklar = []
        for no,p in enumerate(kullanilan,1):
                kaynaklar.append({'no':no,'baslik':p['baslik']+(' · Şartname' if p['tur']=='sartname' else ''),
                    'url':p['url'],'sayfa':p['sayfa'],
                    'alinma_zamani':yerel_arama.yarismalar[p['yarisma_id']].get('alinma_zamani')})
        yanit.update(tur='sonuc',yontem='rag' if parcalar is not None else 'sohbet',
            kaynaklar=kaynaklar,embedding_token=embedding_token,
            sure_saniye=time.perf_counter()-baslangic,mod=istek.mod,model=istek.model,
            normal_sohbet_oner=False,hibrit=bool(yerel_arama and yerel_arama.semantik_hazir),
            arama_motoru='BM25 + ChromaDB (E5) + RRF' if parcalar is not None and yerel_arama.semantik_hazir else None)
        if cache_key and not yanit['sinira_ulasti'] and not yanit['durduruldu']:
            onbellek_yaz(cache_key,yanit)
        kuyruk.put(yanit)
    except Exception as hata:
        kuyruk.put({'tur':'hata','mesaj':str(hata)})
    finally:
        gpu_kilit.release(); kuyruk.put(None)


@app.post('/api/sohbet')
async def sohbet(istek:Istek,request:Request):
    if not gpu_kilit.acquire(blocking=False): raise HTTPException(409,'Önceki yanıtın tamamlanmasını bekle.')
    kuyruk,durdur = Queue(),Event()
    Thread(target=yanitla,args=(istek,kuyruk,durdur),daemon=True).start()
    async def akis():
        try:
            while True:
                if await request.is_disconnected(): break
                try: olay = await asyncio.to_thread(kuyruk.get,True,.4)
                except Empty: continue
                if olay is None: break
                yield json.dumps(olay,ensure_ascii=False)+'\n'
        finally: durdur.set()
    return StreamingResponse(akis(),media_type='application/x-ndjson',headers={'Cache-Control':'no-store'})


if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=int(os.environ.get('TEKNOFEST_PORT','7860')),workers=1,access_log=False)
