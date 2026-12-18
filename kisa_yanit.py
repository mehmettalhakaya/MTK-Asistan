"""LLM gerektirmeyen netleştirme ve kullanıcıya yarım metin göstermeyen kısa yanıt akışı."""
import re
from teknofest_kaynaklari import norm

PLAN_NETLESTIRME = 'Hangi konu için, günde kaç saat ve kaç günlük bir çalışma planı istiyorsun?'


def normal_birim_hedefi(soru):
    # Bu yalnız bir uzunluk kararıdır; cevabın doğru olup olmadığını belirlemez.
    # Tek olgu sorusuna üç genel kültür maddesi ekletmemek için erken dururuz.
    s = norm(soru)
    coklu = re.search(r'\b(?:ve|ayrica|acikla|anlat|liste|karsilastir|neden|nasil)\b',s)
    tek_olgu = re.search(r'\b(?:baskenti|kimdir)\b',s)
    return 1 if tek_olgu and not coklu and s.count('?')<=1 else 3


def normal_netlestirme(soru, gecmis=None):
    # Yalnızca konusu ve zamanı verilmeyen genel çalışma planını yakalıyoruz.
    # Bir önceki mesajda ayrıntı verilmişse onu yanlışlıkla yok saymamak için LLM'ye bırakırız.
    if gecmis:
        return None
    kelimeler = set(re.findall(r'[a-z0-9]+',norm(soru)))
    genel = set('bir bana benim icin calisma ders plani plan gunluk haftalik hazirla hazirlamama hazirlar hazirlayabilir hazirlayabiliriz hazirlamak yardim yardimci et eder olur musun misin yap yapalim yapar yapabilir olustur olusturur olusturabilir cikar cikarir cikarabilir istiyorum lutfen ihtiyacim var'.split())
    if ('calisma' in kelimeler or 'ders' in kelimeler) and ('plani' in kelimeler or 'plan' in kelimeler) and kelimeler<=genel:
        return PLAN_NETLESTIRME
    return None


def ilk_tam_sinir(metin, son=False):
    """Tam bir cümle ya da tamamlanmış liste satırının son konumunu bulur."""
    # Akış parçası '10.' ile bitebilir; sonraki parça '30' olabilir. Bu yüzden
    # sonda duran noktayı ancak üretim bittiğinde tam cümle kabul ederiz.
    devam = r'(?=\s|$)' if son else r'(?=\s)'
    desen = r'[.!?](?:["”’\')\]]|\*\*)*(?:\s*\[\d+\])*' + devam + r'|\n'
    for m in re.finditer(desen,metin):
        parca = metin[:m.end()]
        if m.group()=='\n':
            satir = parca.strip()
            son_satir = satir.splitlines()[-1].strip() if satir else ''
            if not satir or son_satir.rstrip('*').endswith(':'):
                continue
            # Başlıklar/boş Markdown işaretleri ayrı bir bilgi maddesi sayılmaz.
            if re.match(r'^\s*(?:[-•*]|\d+[.)])\s+\S',son_satir) and len(son_satir)>6:
                return m.end()
            continue
        onceki_sozcuk = re.search(r'([\wÇĞİÖŞÜçğıöşü]+)\.$',parca.strip())
        if onceki_sozcuk and norm(onceki_sozcuk.group(1)) in {'dr','prof','sn','vb','vs','orn','dk','no'}:
            continue
        # '1.' bir liste numarasıdır; tamamlanmış bir bilgi değildir.
        if not parca.strip() or not re.search(r'[a-zA-ZÇĞİÖŞÜçğıöşü]',parca):
            continue
        return m.end()
    return None


class KisaYanitAkisi:
    def __init__(self, gonder, adet=3):
        self.gonder = gonder
        self.adet = adet
        self.bekleyen = ''
        self.yayinlanan = ''
        self.birim = 0
        self.kisa_tamamlandi = False

    def ekle(self, metin, son=False):
        if self.kisa_tamamlandi:
            return
        self.bekleyen += metin
        while self.birim<self.adet:
            sinir = ilk_tam_sinir(self.bekleyen, son=son)
            if sinir is None:
                break
            tam = self.bekleyen[:sinir]
            self.bekleyen = self.bekleyen[sinir:]
            if tam.strip():
                self.yayinlanan += tam
                self.gonder(tam)
                self.birim += 1
        self.kisa_tamamlandi = self.birim>=self.adet

    def bitir(self, ham_yanit, kesildi=False):
        self.ekle('', son=True)
        if not kesildi and not self.kisa_tamamlandi:
            # EOS ile biten “Paris” gibi kısa bir cevap noktalama içermeyebilir.
            self.yayinlanan = ham_yanit.strip()
        elif not self.yayinlanan.strip():
            self.yayinlanan = 'İsteğini kısa ve tamamlanmış bir yanıtla karşılayamadım. Soruyu biraz daraltır mısın?'
        # Bütçede kesilen son kelime/cümle yayımlanmaz. Token hesabında üretilmiş
        # ama gösterilmemiş bu tokenlar yine sayılır; tüketimi gizlemiyoruz.
        return self.yayinlanan.strip()
