"""Hazir qwen3:8b'nin kucuk, elle yazilmis pilot sorulardaki cevaplarini kaydeder."""
import json
from pathlib import Path
import time
import urllib.request

PROJE = Path(__file__).resolve().parent
SORULAR = [
    {'id':'ozet_1','gorev':'ozetleme','soru':'Şu metni tek cümlede özetle: Çınar Kütüphanesi geçen ay 120 kitap ödünç verdi. Bu ay sayı 180 oldu. Yönetim, artışı hafta sonu açılan okuma salonuna bağlıyor.','kontrol':'120’den 180’e artış; neden yönetimin yorumu olarak aktarılmalı; yeni bilgi eklenmemeli.'},
    {'id':'ozet_2','gorev':'ozetleme','soru':'Şu metni en fazla iki cümlede özetle: Bir okulun robotik kulübü salı günleri buluşuyordu. Sınav haftasında salı toplantısı iptal edildi. Kulüp, aynı hafta perşembe günü saat 16.00’da çevrim içi buluşacak. Değişiklik yalnızca sınav haftası için geçerli.','kontrol':'Geçici değişiklik; perşembe 16.00 çevrim içi. Salı toplantısı iptal.'},
    {'id':'yaz_1','gorev':'yeniden_yazma','soru':'Bu mesajı anlamını değiştirmeden resmi bir e-postaya dönüştür: Merhaba hocam, raporu cuma yerine pazartesi versem olur mu? Veri dosyalarından biri açılmadığı için analizim gecikti.','kontrol':'Ek süre talebi, cuma/pazartesi ve dosya sorunu korunmalı; izin verilmiş gibi yazılmamalı.'},
    {'id':'yaz_2','gorev':'yeniden_yazma','soru':'Bu cümleyi daha anlaşılır biçimde yeniden yaz; sayı ve koşulu koru: Başvuruların değerlendirmeye tabi tutulabilmesi hususunda, adayın en az iki referans belgesini sisteme yüklemiş bulunması gerekliliği vardır.','kontrol':'En az iki referans belgesi ve değerlendirme koşulu korunmalı.'},
    {'id':'acik_1','gorev':'aciklama','soru':'TF-IDF yöntemini yeni başlayan birine üç kısa cümleyle açıkla. Cevabında sık geçen her kelimenin mutlaka önemli olmadığını belirt.','kontrol':'Belge içi sıklık ve diğer belgelerde yaygınlık ayrımı; üç kısa cümle.'},
    {'id':'acik_2','gorev':'aciklama','soru':'Bir metin sınıflandırma modeli eğitimde çok başarılı, yeni metinlerde başarısızsa bunun olası nedenini basitçe açıkla ve iki çözüm öner.','kontrol':'Aşırı öğrenme olasılığı açıklanmalı; uygun iki çözüm; tek nedenin bu olduğu iddia edilmemeli.'},
    {'id':'qa_1','gorev':'soru_cevap','soru':'Yalnızca verilen bilgiye göre cevapla: Tasarım atölyesi cumartesi 10.30’da B salonunda başlayacak. Katılımcılar 15 dakika önce gelmeli. Katılımcılar en geç saat kaçta ve hangi salonda bulunmalı?','kontrol':'10.15, B salonu.'},
    {'id':'qa_2','gorev':'soru_cevap','soru':'Yalnızca verilen bilgiye göre cevapla: Üç ekip sırayla sunum yapacak. Mavi ekip Yeşil ekipten önce, Yeşil ekip Kırmızı ekipten önce sunacak. İkinci sunumu hangi ekip yapar?','kontrol':'Yeşil ekip.'},
]


def post(payload):
    req=urllib.request.Request('http://127.0.0.1:11434/api/chat',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=300) as yanit:
        return json.load(yanit)


if __name__=='__main__':
    raporlar=PROJE/'raporlar';raporlar.mkdir(exist_ok=True)
    (PROJE/'degerlendirme_sorulari.jsonl').write_text(''.join(json.dumps(s,ensure_ascii=False)+'\n' for s in SORULAR),encoding='utf-8')
    with (raporlar/'qwen3_hazir_model_referansi.jsonl').open('w',encoding='utf-8') as f:
        for soru in SORULAR:
            baslangic=time.perf_counter()
            sonuc=post({'model':'qwen3:8b','stream':False,'think':False,'keep_alive':'1m',
                'messages':[{'role':'system','content':'Türkçe yanıt ver. Kullanıcının biçim ve uzunluk isteğine uy.'},{'role':'user','content':soru['soru']}],
                'options':{'num_ctx':1024,'num_predict':160,'temperature':0.7,'top_p':0.8,'top_k':20,'seed':42}})
            kayit={**soru,'model':'qwen3:8b','cevap':sonuc['message']['content'],
                'giris_token':sonuc.get('prompt_eval_count'),'cikis_token':sonuc.get('eval_count'),
                'sure_saniye':time.perf_counter()-baslangic,'done_reason':sonuc.get('done_reason'),
                'num_ctx':1024,'num_predict':160,'think':False,
                'not':'Küçük pilot referans; elle kalite puanı henüz verilmedi. İlk çağrı model yükleme süresini içerir.'}
            f.write(json.dumps(kayit,ensure_ascii=False)+'\n');f.flush()
            print('REFERANS',soru['id'],kayit['giris_token'],kayit['cikis_token'],round(kayit['sure_saniye'],2),flush=True)
    post({'model':'qwen3:8b','messages':[],'stream':False,'keep_alive':0})
    print('REFERANS ÖLÇÜMÜ TAMAMLANDI',flush=True)
