"""Kaydedilmiş gerçek ölçümlerden sunum raporu üretir; yeni model çağrısı yapmaz."""
import json
from pathlib import Path

PROJE = Path(__file__).resolve().parent
RAPOR = PROJE/'raporlar/teknofest'


def main():
    ilk = json.loads((RAPOR/'ilk_rag.json').read_text(encoding='utf-8'))
    ilk = next(x for x in ilk['olaylar'] if x['tur']=='sonuc')
    yeni = json.loads((RAPOR/'rag_son_durum.json').read_text(encoding='utf-8'))
    son = next(x['sonuc'] for x in yeni if x['id']=='a1')
    tekrar = next(x['sonuc'] for x in yeni if x['id']=='a1_tekrar')
    ozet = {'ilk_toplam':ilk['toplam_token'],'son_toplam':son['toplam_token'],
        'toplam_azalma_yuzde':100*(1-son['toplam_token']/ilk['toplam_token']),
        'giris_azalma_yuzde':100*(1-son['giris_token']/ilk['giris_token']),
        'yanit_ayni':ilk['cevap']==son['cevap'],'tekrar_llm_token':tekrar['toplam_token'],
        'sinir':'Aynı tek soruda ölçüm; genel tasarruf veya doğruluk oranı değildir.'}
    (RAPOR/'token_ozeti.json').write_text(json.dumps(ozet,ensure_ascii=False,indent=2),encoding='utf-8')
    metin = f'''# TEKNOFEST değerlendirmesi

Resmi katalog: 61/61 yarışma sayfası, 75/75 şartname, 1.730 PDF sayfası, 7.154 parça. Snapshot: 16 Ekim 2026. Bu tüm yılların eksiksiz arşivi değildir; görsellerin ve tüm tabloların eksiksiz çözüldüğü iddia edilmez.

## Aynı soruda token deneyi

| A1 koşulları sorusu | Giriş | Çıkış | Toplam LLM tokenı |
|---|---:|---:|---:|
| İlk kaynak bütçesi | {ilk['giris_token']} | {ilk['cikis_token']} | {ilk['toplam_token']} |
| Daraltılmış bütçe | {son['giris_token']} | {son['cikis_token']} | {son['toplam_token']} |
| Önbellek tekrarı | 0 | 0 | 0 |

Yanıt aynı: {ozet['yanit_ayni']}. Toplam yaklaşık %29, giriş yaklaşık %31 azaldı. Soru ve greedy Qwen aynı kaldı; kaynak bütçesi azaltıldı. Bu tek örnektir; genel tasarruf/hız iddiası değildir. İlk model yüklemesi süreyi etkilediği için bu sürelerden hız kazanımı çıkarmadık.

## Kontroller

20 yönlendirme + 20 gerçek HTTP kontrolü geçti. Bunlar sistem yollarını ve alan tutarlılığını ölçer; genel olgusal doğruluk yüzdesi değildir. Ek olarak seçili yarışmada kapsam dışı sorunun reddi, soruda adı verilen başka yarışmanın önceliği, kaynak yılı kontrolü, sıfır yeni LLM/embedding tokenlı önbellek ve akış kesilince GPU kilidinin bırakılması test edildi.

Tarayıcıda kaynaklı tarih cevabı, kapsam dışı cevap, kullanıcı seçimiyle normal sohbet ve ayrı geçmişler doğrulandı. Normal sohbette başkent sorusu Paris diye cevaplandı (46 LLM tokenı). Mod değişiminde kaynaklar korundu; oturum tokenları yeniden sayılmadı. Python/JavaScript sözdizimi ve ortam paket tutarlılığı geçti.

## Yakalanan arama hatası

İlk amaç karşılaştırması PDF içindekiler sayfası ve RoketSim alt kategorisini seçti. Genel eğitim amacını bu parçalar yeterince desteklemiyordu. Amaç sorularında resmi açıklama filtresi, içindekiler elemesi ve her yarışmaya kaynak ayırma eklendi; tekrar test edildi. Başarısız ilk çıktı `rag_deneyleri.json` içinde saklandı. Bu sunumda gösterilebilecek somut bir hata/düzeltme örneğidir.

## Son RAG yanıtları
'''
    for kayit in yeni:
        if kayit['id']=='a1_tekrar': continue
        r = kayit['sonuc']
        metin += f"\n### {kayit['id']}\n\n{kayit['soru']}\n\n{r['cevap']}\n\n"
        metin += f"LLM: {r['giris_token']} giriş + {r['cikis_token']} çıkış = {r['toplam_token']} token. E5 sorgusu: {r['embedding_token']} token. GPU üretimi: {r['uretim_saniye']:.2f} sn.\n\n"
        for s in r['kaynaklar']:
            sayfa = f" (PDF sayfa {s['sayfa']})" if s['sayfa'] else ''
            metin += '- '+s['baslik']+sayfa+': '+s['url']+'\n'
    metin += '\nBu üç yanıt kaynaklarıyla elle incelendi; bir doğruluk oranı değildir. A1 öğrenci koşulları ve son amaç karşılaştırması kaynaklarla uyumludur. Çok ayrıntılı sorularda küçük bağlam bütçesi yeterli olmayabilir. Kapsam kuralları ve prompt injection önlemleri tam çözüm iddiası taşımaz.\n'
    (RAPOR/'DEGERLENDIRME.md').write_text(metin,encoding='utf-8')
    print(json.dumps(ozet,ensure_ascii=False))


if __name__=='__main__': main()
