"""Yalnızca resmi TEKNOFEST kataloğundan keşfedilen yarışma ve şartnameleri okur."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import time
from urllib.parse import urljoin, urlparse, unquote
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

PROJE = Path(__file__).resolve().parent
VERI = PROJE/'teknofest_veri'
KATALOG = 'https://www.teknofest.org/tr/yarismalar/'
IZINLI = {'www.teknofest.org', 'teknofest.org', 'cdn.teknofest.org'}
AGENT = 'YerelTeknofestAsistani/1.0 (educational local retrieval)'


def simdi():
    return datetime.now(timezone.utc).isoformat()


def temiz(metin):
    return re.sub(r'\s+', ' ', metin.replace('\x00', ' ')).strip()


def norm(metin):
    # Türkçe I/İ dönüşümünü ASCII eşleştirmeden önce yapıyoruz.
    return metin.translate(str.maketrans('İIıŞşĞğÜüÖöÇç', 'iiiSsGgUuOoCc')).lower()


def atomik_json(yol, veri):
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix('.tmp')
    gecici.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding='utf-8')
    gecici.replace(yol)


def getir(url, onceki=None, pdf=False):
    # Dışarıdan verilen URL'lere istek göndermiyoruz; resmi alan adlarıyla sınırlıyız.
    if urlparse(url).scheme != 'https' or urlparse(url).hostname not in IZINLI:
        raise ValueError('İzin verilmeyen kaynak: '+url)
    headers = {'User-Agent': AGENT}
    if onceki:
        if onceki.get('etag'): headers['If-None-Match'] = onceki['etag']
        if onceki.get('last_modified'): headers['If-Modified-Since'] = onceki['last_modified']
    with requests.get(url, headers=headers, timeout=(10, 45), stream=True,
                      allow_redirects=False) as yanit:
        if yanit.status_code == 304:
            return None, onceki
        yanit.raise_for_status()
        if yanit.is_redirect:
            raise ValueError('Kaynak yönlendirmesi ayrıca doğrulanmalı: '+url)
        parcalar, boyut = [], 0
        sinir = 32*1024**2 if pdf else 8*1024**2
        for parca in yanit.iter_content(128*1024):
            boyut += len(parca)
            if boyut > sinir:
                raise ValueError('Kaynak indirme boyut sınırını aşıyor.')
            parcalar.append(parca)
        return b''.join(parcalar), {'etag': yanit.headers.get('ETag'),
            'last_modified': yanit.headers.get('Last-Modified')}


def katalog_oku(html):
    s = BeautifulSoup(html, 'html.parser')
    kategoriler = {a.get('href', '')[1:]: temiz(a.get_text(' ', strip=True))
                  for a in s.select('a[href^="#tabsCategory"]')}
    yarismalar = {}
    # Menü bağlantıları yerine yarışma kartlarını okuyoruz; kategori sekmeleri tekrar içerir.
    for ad in s.select('span.competition'):
        a = ad.find_parent('a', href=True)
        if not a: continue
        url = urljoin(KATALOG, a['href'].strip())
        if urlparse(url).hostname not in IZINLI: continue
        kimlik = urlparse(url).path.rstrip('/').split('/')[-1]
        if kimlik not in yarismalar:
            buton = a.find('button')
            yarismalar[kimlik] = {'id': kimlik, 'ad': temiz(ad.get_text()), 'url': url,
                'durum': temiz(buton.get_text(' ', strip=True)) if buton else '', 'seviyeler': []}
        sekme = ad.find_parent(class_='tab-pane')
        kategori = kategoriler.get(sekme.get('id')) if sekme else None
        if kategori and kategori not in ['Tüm Kategoriler', 'Yeni', 'Uluslararası Katılım']:
            if kategori not in yarismalar[kimlik]['seviyeler']:
                yarismalar[kimlik]['seviyeler'].append(kategori)
    if len(yarismalar) < 15:
        raise ValueError('Katalog yapısı değişmiş olabilir; eksik katalogla mevcut veri değiştirilmedi.')
    return list(yarismalar.values())


def sayfa_coz(html, yarisma):
    s = BeautifulSoup(html, 'html.parser')
    hakkinda = s.select_one('#tabsNavigation1')
    if not hakkinda:
        raise ValueError('Yarışma açıklaması bulunamadı: '+yarisma['ad'])
    # Kalın yazılmış kelimeler metni bölmesin: “önlisans/lisans ... eğitimi alan” tek cümle kalmalı.
    yarisma['hakkinda'] = temiz(hakkinda.get_text(' ',strip=True)).removeprefix('Yarışma Hakkında').strip()
    yarisma['takvim'], yarisma['oduller'], yarisma['belgeler'] = [], [], []
    for tablo in s.select('table'):
        baslik_node = tablo.find_previous(['h2', 'h3', 'h4'])
        baslik = temiz(baslik_node.get_text(' ', strip=True)) if baslik_node else ''
        alan = 'takvim' if 'takvim' in norm(baslik) else 'oduller' if 'odul' in norm(baslik) else None
        if not alan: continue  # Eski finalist isimleri soru-cevap korpusuna alınmaz.
        for tr in tablo.select('tr'):
            hucre = [temiz(td.get_text(' ', strip=True)) for td in tr.select('td')]
            if len(hucre) >= 2:
                yarisma[alan].append({'baslik': baslik, 'aciklama': hucre[0], 'deger': ' | '.join(hucre[1:])})
    for a in s.select('a[href]'):
        url = urljoin(yarisma['url'], a['href'].strip())
        if urlparse(url).hostname not in IZINLI or '.pdf' not in urlparse(url).path.lower(): continue
        kutu = a.find_parent(class_='card')
        h = kutu.find(['h4','h3']) if kutu else None
        ad = temiz(h.get_text(' ', strip=True)) if h else temiz(a.get_text(' ', strip=True))
        if 'sartname' not in norm(ad+' '+unquote(url)):
            continue
        if url not in [b['url'] for b in yarisma['belgeler']]:
            yarisma['belgeler'].append({'ad': ad, 'url': url})
    return yarisma


def parcalara_bol(metin, uzunluk=650, ortusme=90):
    # Uzun belgeleri bütün olarak prompt'a göndermek yerine örtüşen küçük parçalar arıyoruz.
    metin = temiz(metin)
    while metin:
        if len(metin) <= uzunluk:
            yield metin
            break
        son = metin.rfind(' ', uzunluk//2, uzunluk)
        son = son if son > 0 else uzunluk
        yield metin[:son]
        bas = max(1, son-ortusme)
        bosluk = metin.find(' ', bas, son)
        metin = metin[(bosluk+1 if bosluk >= 0 else son):]


def parca_ekle(parcalar, yarisma, metin, tur, url=None, sayfa=None):
    for parca in parcalara_bol(metin):
        if len(parca) < 25: continue
        kimlik = sha256(f"{yarisma['id']}|{tur}|{url}|{sayfa}|{parca}".encode()).hexdigest()[:20]
        parcalar.append({'id': kimlik, 'yarisma_id': yarisma['id'], 'baslik': yarisma['ad'],
            'tur': tur, 'metin': parca, 'url': url or yarisma['url'], 'sayfa': sayfa})


def guncelle(ilerleme=None):
    VERI.mkdir(exist_ok=True)
    onbellek = VERI/'http'; onbellek.mkdir(exist_ok=True)
    def bildir(metin):
        if ilerleme: ilerleme(metin)
        print(metin, flush=True)
    # robots.txt kurallarını kontrol ederek resmi yarışma sayfalarını okuyoruz.
    robots, _ = getir('https://www.teknofest.org/robots.txt')
    rp = RobotFileParser(); rp.parse(robots.decode('utf-8').splitlines())
    if not rp.can_fetch(AGENT, KATALOG): raise ValueError('Resmi site katalog taramasına izin vermiyor.')
    html, _ = getir(KATALOG)
    yarismalar = katalog_oku(html)
    eski_yol = VERI/'bilgi_tabani.json'
    eski = json.loads(eski_yol.read_text(encoding='utf-8')) if eski_yol.exists() else {}
    eski_yarismalar = {y['id']: y for y in eski.get('yarismalar', [])}
    hatalar, parcalar, sonuc = [], [], []
    bildir(f'{len(yarismalar)} yarışma keşfedildi. Resmi sayfalar okunuyor…')

    def sayfayi_getir(yarisma):
        if not rp.can_fetch(AGENT, yarisma['url']): raise ValueError('robots.txt sayfaya izin vermiyor.')
        veri, _ = getir(yarisma['url'])
        return sayfa_coz(veri, dict(yarisma))

    # Üç eşzamanlı bağlantı, resmi sunucuya ölçülü yük bindirir.
    with ThreadPoolExecutor(max_workers=3) as havuz:
        isler = {havuz.submit(sayfayi_getir, y): y for y in yarismalar}
        for gorev in as_completed(isler):
            y = isler[gorev]
            try:
                y = gorev.result(); y['alinma_zamani'] = simdi(); y['eski_kopya'] = False
            except Exception as hata:
                hatalar.append({'url': y['url'], 'hata': str(hata)})
                if y['id'] in eski_yarismalar:
                    y = dict(eski_yarismalar[y['id']]); y['eski_kopya'] = True
                else:
                    y.update(hakkinda='', takvim=[], oduller=[], belgeler=[], eski_kopya=True)
            sonuc.append(y)
            bildir(f"Sayfalar: {len(sonuc)}/{len(yarismalar)}")
    for y in sonuc:
        parca_ekle(parcalar, y, y['hakkinda'], 'aciklama')
        for alan in ['takvim', 'oduller']:
            for r in y[alan]: parca_ekle(parcalar, y, f"{r['baslik']}: {r['aciklama']} — {r['deger']}", alan)

    pdf_isleri = [(y, b) for y in sonuc for b in y['belgeler']]
    pdf_okunan, toplam_sayfa = 0, 0
    def pdf_oku(yarisma, belge):
        kimlik = sha256(belge['url'].encode()).hexdigest()
        yol, meta_yol = onbellek/(kimlik+'.pdf'), onbellek/(kimlik+'.json')
        meta = json.loads(meta_yol.read_text()) if meta_yol.exists() else None
        veri, yeni_meta = getir(belge['url'], onceki=meta, pdf=True)
        if veri is None:
            if not yol.exists(): veri, yeni_meta = getir(belge['url'], pdf=True)
            else: veri = yol.read_bytes()
        if not veri.startswith(b'%PDF'): raise ValueError('PDF yerine farklı içerik döndü.')
        # Aynı URL altında içerik değişebilir; HTTP doğrulaması ve içerik özeti kullanılır.
        gecici = yol.with_suffix('.part'); gecici.write_bytes(veri); gecici.replace(yol)
        atomik_json(meta_yol, yeni_meta)
        okuyucu = PdfReader(io.BytesIO(veri))
        sayfalar = [(i+1, temiz(s.extract_text() or '')) for i, s in enumerate(okuyucu.pages)]
        if sum(len(m) for _, m in sayfalar) < 100:
            raise ValueError('PDF metni okunamadı; tarama görüntüsü/OCR gerekebilir.')
        return sayfalar

    with ThreadPoolExecutor(max_workers=3) as havuz:
        isler = {havuz.submit(pdf_oku, y, b): (y,b) for y,b in pdf_isleri}
        for i, gorev in enumerate(as_completed(isler), 1):
            y, b = isler[gorev]
            try:
                sayfalar = gorev.result()
                for sayfa, metin in sayfalar:
                    parca_ekle(parcalar, y, metin, 'sartname', b['url'], sayfa)
                b['okundu'] = True; b['sayfa_sayisi'] = len(sayfalar)
                pdf_okunan += 1; toplam_sayfa += len(sayfalar)
            except Exception as hata:
                b['okundu'] = False; b['hata'] = str(hata)
                hatalar.append({'url': b['url'], 'hata': str(hata)})
            bildir(f'Şartnameler: {i}/{len(pdf_isleri)}')
    if not parcalar: raise ValueError('Okunabilir kaynak bulunamadı. Önceki bilgi tabanı korundu.')
    sonuc.sort(key=lambda y: norm(y['ad']))
    parca_haritasi = {p['id']: p for p in parcalar}
    # Paralel HTTP isteklerinin bitiş sırası değişse de değişmeyen embedding indeksi yeniden kullanılsın.
    eski_sira = [p['id'] for p in eski.get('parcalar',[]) if p['id'] in parca_haritasi]
    sirali_idler = eski_sira + sorted(set(parca_haritasi)-set(eski_sira))
    parcalar = [parca_haritasi[k] for k in sirali_idler]
    # Kontrol saati değişti diye yanıt önbelleğini bozma; sürümü içerik belirler.
    icerik = [{k:v for k,v in y.items() if k not in ['alinma_zamani','eski_kopya']} for y in sonuc]
    surum = sha256(json.dumps([icerik, parcalar], ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]
    yillar = Counter(yil for y in sonuc for r in y['takvim'] for yil in re.findall(r'20\d{2}',r['baslik']))
    veri = {'surum': surum, 'guncellendi': simdi(), 'katalog_url': KATALOG,
        'katalog_yili': int(yillar.most_common(1)[0][0]) if yillar else None, 'yarismalar': sonuc, 'parcalar': parcalar,
        'kapsama': {'katalog': len(yarismalar), 'okunan_sayfa': sum(bool(y['hakkinda']) for y in sonuc),
            'pdf_bulunan': len(pdf_isleri), 'pdf_okunan': pdf_okunan,
            'pdf_sayfa': toplam_sayfa, 'parca': len(parcalar), 'hatalar': hatalar}}
    atomik_json(eski_yol, veri)
    bildir(f'Tamamlandı: {len(sonuc)} yarışma, {pdf_okunan} şartname, {len(parcalar)} parça.')
    return veri


if __name__ == '__main__':
    guncelle()
