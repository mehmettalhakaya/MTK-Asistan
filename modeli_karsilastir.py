"""Hazir model ve egitilmis adaptoru ayni motor/ayarlarla karsilastirir; egitim yapmaz."""
import argparse
from contextlib import nullcontext
import json
import os
from pathlib import Path
import time
import urllib.request

PROJE = Path(__file__).resolve().parent
KOSU = PROJE / 'egitim_ciktilari' / '20261016_102109_deneme'
ANA_MODEL = PROJE / 'modeller' / 'Qwen3-8B-bnb-4bit'
SISTEM = 'Türkçe yanıt ver. Kullanıcının biçim ve uzunluk isteğine uy.'


def yukle(kosu):
    # Bu betik eğitimdeki ana ağırlıkları değiştirmez; kaydedilmiş adaptörü yalnızca okur.
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TOKENIZERS_PARALLELISM'] = 'false'
    os.environ['HF_HOME'] = str(PROJE / '.cache' / 'huggingface')
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from peft import PeftModel
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA GPU bulunamadı.')
    # GPU belleğini paylaşmamak için Ollama'da açık modelleri, silmeden boşaltıyoruz.
    try:
        with urllib.request.urlopen('http://127.0.0.1:11434/api/ps',timeout=3) as f:
            modeller = json.load(f).get('models',[])
        for m in modeller:
            req=urllib.request.Request('http://127.0.0.1:11434/api/generate',
                data=json.dumps({'model':m['name'],'keep_alive':0}).encode(),
                headers={'Content-Type':'application/json'})
            with urllib.request.urlopen(req,timeout=30) as f: f.read()
    except (OSError,ValueError,KeyError):
        pass
    torch.set_num_threads(4)
    print('Ana model ve kaydedilmiş adaptör yükleniyor...',flush=True)
    tokenizer = AutoTokenizer.from_pretrained(ANA_MODEL,local_files_only=True)
    ana_model = AutoModelForCausalLM.from_pretrained(
        ANA_MODEL, dtype=torch.bfloat16, device_map={'':0},
        local_files_only=True, attn_implementation='sdpa')
    # GitHub kurulumunda pilot adaptör bulunmayabilir; hazır model tek başına çalışır.
    model = (PeftModel.from_pretrained(ana_model,str(kosu/'adaptor'),
        is_trainable=False,local_files_only=True) if (kosu/'adaptor/adapter_config.json').exists()
        else ana_model)
    model.eval()
    # Burada optimizer oluşturmuyoruz ve loss.backward çağırmıyoruz.
    assert not any(p.requires_grad for p in model.parameters())
    return model,tokenizer


def cevapla(model,tokenizer,mesajlar,max_new_tokens=256,akis=False):
    import torch
    from transformers import set_seed, TextStreamer
    # Aynı sohbet şablonu, örnekleme ayarları ve tohum iki modelde de kullanılır.
    metin=tokenizer.apply_chat_template(mesajlar,tokenize=False,
        add_generation_prompt=True,enable_thinking=False)
    girdi=tokenizer(metin,return_tensors='pt',add_special_tokens=False).to('cuda')
    if girdi['input_ids'].shape[1] > 512:
        raise ValueError('Bu ilk karşılaştırmada giriş 512 tokenı aşmamalı.')
    set_seed(42)
    torch.cuda.synchronize()
    baslangic=time.perf_counter()
    with torch.inference_mode():
        sonuc=model.generate(**girdi,max_new_tokens=max_new_tokens,
            do_sample=True,temperature=0.7,top_p=0.8,top_k=20,
            use_cache=True,pad_token_id=tokenizer.pad_token_id,
            eos_token_id=tokenizer.eos_token_id,
            streamer=TextStreamer(tokenizer,skip_prompt=True,skip_special_tokens=True) if akis else None)
    torch.cuda.synchronize()
    sure=time.perf_counter()-baslangic
    cikti=sonuc[0,girdi['input_ids'].shape[1]:]
    return {'cevap':tokenizer.decode(cikti,skip_special_tokens=True).strip(),
            'giris_token':int(girdi['input_ids'].shape[1]),'cikis_token':len(cikti),
            'sure_saniye':sure,'cikti_sinirina_ulasti':len(cikti)>=max_new_tokens,
            'max_new_tokens':max_new_tokens}


def dogrulama_kaybi(model,veri):
    import torch
    kayip_toplami=0.0
    token_agirlikli=0.0
    toplam_hedef=0
    for i,kayit in enumerate(veri,1):
        batch={k:torch.tensor([kayit[k]],device='cuda') for k in ['input_ids','attention_mask','labels']}
        with torch.inference_mode():
            sonuc=model(**batch,use_cache=False)
        kayip=float(sonuc.loss)
        # Causal loss bir konum kaydırılır; ilk konum hedef sayımına dahil edilmez.
        hedef=sum(x!=-100 for x in kayit['labels'][1:])
        kayip_toplami+=kayip;token_agirlikli+=kayip*hedef;toplam_hedef+=hedef
        del sonuc,batch
        if i%32==0:print(f'  Doğrulama {i}/{len(veri)}',flush=True)
    return {'ornek_sayisi':len(veri),'ornek_ortalamali_loss':kayip_toplami/len(veri),
            'hedef_token_agirlikli_loss':token_agirlikli/toplam_hedef,
            'hedef_token_sayisi':toplam_hedef}


def karsilastir(model,tokenizer,kosu):
    import torch
    from datasets import load_dataset
    from referans_olc import SORULAR
    rapor_dir=PROJE/'raporlar'/'pilot_karsilastirma'
    rapor_dir.mkdir(exist_ok=True)
    veri=load_dataset('parquet',data_files=str(PROJE/'hazir_veri/validation.parquet'),
        split='train',cache_dir=str(PROJE/'.cache/datasets'))
    veri=veri.shuffle(seed=42).select(range(min(128,len(veri))))
    rapor={'kosu':str(kosu),'motor':'Transformers SDPA + bitsandbytes NF4; tek ana model, PEFT adaptör kapalı/açık',
           'kosullar':{'seed':42,'temperature':0.7,'top_p':0.8,'top_k':20,'thinking':False,
                       'max_new_tokens':256,'tokenizer':'Ana modelin eğitimde kullanılan sohbet şablonu'},
           'sonuclar':{},'sinirlar':['8 soruluk tek tohumlu küçük pilot; genel başarı oranı değildir.',
               'Zamanlar tek ölçümdür; hızlılık iddiası için tekrarlı ölçüm gerekir.',
               'Doğrulama cevapları sentetiktir; düşük loss olgusal doğruluk kanıtı değildir.',
               'Ollama referansının quantization/motoru farklı olduğu için doğrudan hız/kalite puanı olarak birleştirilmedi.']}
    for ad in ['hazir_model','egitilmis_model']:
        print('\nKARŞILAŞTIRMA:',ad,flush=True)
        context=model.disable_adapter() if ad=='hazir_model' else nullcontext()
        with context:
            print('Doğrulama kaybı ölçülüyor...',flush=True)
            kayip=dogrulama_kaybi(model,veri)
            print('LOSS',ad,json.dumps(kayip),flush=True)
            # İlk çağrının derleme/yükleme etkisini ana soru ölçümlerinden ayırıyoruz.
            cevapla(model,tokenizer,[{'role':'user','content':'Merhaba.'}],max_new_tokens=8)
            cevaplar=[]
            with (rapor_dir/f'{ad}.jsonl').open('w',encoding='utf-8') as f:
                for soru in SORULAR:
                    sonuc=cevapla(model,tokenizer,[{'role':'system','content':SISTEM},
                                                 {'role':'user','content':soru['soru']}])
                    satir={**soru,**sonuc}
                    cevaplar.append(satir)
                    f.write(json.dumps(satir,ensure_ascii=False)+'\n');f.flush()
                    print(ad,soru['id'],sonuc['cikis_token'],round(sonuc['sure_saniye'],2),flush=True)
            rapor['sonuclar'][ad]={'dogrulama':kayip,'cevaplar':cevaplar}
        (rapor_dir/'sonuclar.json').write_text(json.dumps(rapor,ensure_ascii=False,indent=2),encoding='utf-8')
    md=['# Hazır model ve pilot adaptör karşılaştırması','',
        'Aynı ana model, tokenizer, motor ve üretim ayarları; adaptör kapalı/açık. Yeni eğitim yapılmadı.','',
        '| Model | Doğrulama örneği | Örnek ortalamalı loss |',
        '|---|---:|---:|']
    for ad in ['hazir_model','egitilmis_model']:
        d=rapor['sonuclar'][ad]['dogrulama'];md.append(f'| {ad} | {d["ornek_sayisi"]} | {d["ornek_ortalamali_loss"]:.6f} |')
    for i,soru in enumerate(SORULAR):
        md.extend(['',f'## {soru["id"]}: {soru["gorev"]}','',soru['soru'],'',
                   '**Kontrol ölçütü:** '+soru['kontrol']])
        for ad in ['hazir_model','egitilmis_model']:
            c=rapor['sonuclar'][ad]['cevaplar'][i]
            md.extend(['',f'### {ad}','',c['cevap'],'',
                       f'Giriş: {c["giris_token"]}; çıkış: {c["cikis_token"]}; süre: {c["sure_saniye"]:.2f} sn; çıktı sınırı: {c["cikti_sinirina_ulasti"]}.'])
    md.extend(['','## Sınırlamalar','']+['- '+s for s in rapor['sinirlar']])
    (rapor_dir/'karsilastirma.md').write_text('\n'.join(md),encoding='utf-8')
    print('KARŞILAŞTIRMA TAMAMLANDI:',rapor_dir,flush=True)


def sohbet(model,tokenizer):
    mesajlar=[{'role':'system','content':SISTEM}]
    print('Eğitilmiş model hazır. Çıkış: /cikis; geçmişi sil: /temizle',flush=True)
    while True:
        soru=input('\nSen: ').strip()
        if soru=='/cikis':break
        if soru=='/temizle':
            mesajlar=mesajlar[:1];print('Geçmiş temizlendi.');continue
        if not soru:continue
        mesajlar.append({'role':'user','content':soru})
        # Bağlam uzarsa önceki tam konuşma çiftlerini çıkarıyoruz; mevcut soruyu ortadan kesmiyoruz.
        while len(mesajlar)>2:
            metin=tokenizer.apply_chat_template(mesajlar,tokenize=False,add_generation_prompt=True,enable_thinking=False)
            if len(tokenizer.encode(metin,add_special_tokens=False))<=512:break
            del mesajlar[1:3]
        try:
            # Streamer, yanıtın tamamını bekletmek yerine oluşan metni terminalde gösterir.
            print('\nAsistan: ',end='',flush=True)
            sonuc=cevapla(model,tokenizer,mesajlar,akis=True)
        except ValueError as hata:
            print(hata);mesajlar.pop();continue
        print(f'[{sonuc["cikis_token"]} çıkış tokenı, {sonuc["sure_saniye"]:.2f} saniye]')
        if sonuc['cikti_sinirina_ulasti']:print('[Yanıt üretim sınırına ulaştı.]')
        mesajlar.append({'role':'assistant','content':sonuc['cevap']})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sohbet',action='store_true',help='Karşılaştırma yerine eğitilmiş modelle terminalde konuş.')
    parser.add_argument('--kosu',type=Path,default=KOSU)
    args=parser.parse_args()
    model,tokenizer=yukle(args.kosu)
    if args.sohbet:sohbet(model,tokenizer)
    else:karsilastir(model,tokenizer,args.kosu)
