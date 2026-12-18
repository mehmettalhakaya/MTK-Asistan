"""Kullanici tarafindan baslatilan yerel Qwen3-8B QLoRA egitimi."""
import argparse
from datetime import datetime
import json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baslat', action='store_true', help='Eğitimi bilinçli olarak başlat.')
    parser.add_argument('--kontrol', action='store_true', help='Trainer/optimizer/evaluation kontrolü; ağırlık güncellemez.')
    parser.add_argument('--mod', choices=['deneme', 'tam'], default='deneme')
    args = parser.parse_args()
    if args.baslat and args.kontrol:
        parser.error('--baslat ile --kontrol aynı anda kullanılamaz.')
    if not args.baslat and not args.kontrol:
        parser.print_help()
        print('\nEğitim başlamadı. Örnek: python egit.py --baslat --mod deneme')
        return
    from egitim_ortak import PROJE, AYARLAR, modeli_hazirla, veriyi_yukle, collator_hazirla, yalniz_model_alanlari
    model, tokenizer = modeli_hazirla()
    import torch
    from transformers import Trainer, TrainingArguments, TrainerCallback
    veri = veriyi_yukle()
    # Başlangıç denemesinde tüm veri havuzu yerine aynı tohumla karıştırılmış küçük bölüm kullanılır.
    train = veri['train']
    if args.mod == 'deneme':
        train = train.shuffle(seed=AYARLAR['seed']).select(range(min(4096,len(train))))
    val = veri['validation'].shuffle(seed=AYARLAR['seed']).select(range(min(128,len(veri['validation']))))
    ust_klasor = PROJE/'raporlar'/'trainer_kontrolleri' if args.kontrol else PROJE/'egitim_ciktilari'
    klasor = ust_klasor / (datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+args.mod)
    klasor.mkdir(parents=True,exist_ok=False)

    class YerelGunluk(TrainerCallback):
        def on_log(self, args, state, control, logs=None, **kwargs):
            if logs:
                with (klasor/'metrikler.jsonl').open('a',encoding='utf-8') as f:
                    f.write(json.dumps({'step':state.global_step, **logs},ensure_ascii=False)+'\n')

    # Gradient accumulation, batch=1'in bellek avantajını koruyarak 8 örnekte bir güncelleme yapar.
    egitim_argumanlari = TrainingArguments(
        output_dir=str(klasor), per_device_train_batch_size=AYARLAR['batch_size'],
        per_device_eval_batch_size=1, gradient_accumulation_steps=AYARLAR['gradient_accumulation_steps'],
        learning_rate=AYARLAR['learning_rate'], num_train_epochs=AYARLAR['num_train_epochs'],
        max_steps=AYARLAR['pilot_max_steps'] if args.mod=='deneme' else -1,
        warmup_ratio=0.03, lr_scheduler_type='linear', weight_decay=0.01,
        optim='adamw_8bit', bf16=True, fp16=False, tf32=True,
        logging_steps=5, eval_strategy='steps', eval_steps=100,
        save_strategy='steps', save_steps=100, save_total_limit=2,
        dataloader_num_workers=0, dataloader_pin_memory=False,
        report_to='none', seed=AYARLAR['seed'], data_seed=AYARLAR['seed'],
        gradient_checkpointing=True,
    )
    trainer = Trainer(model=model, args=egitim_argumanlari, train_dataset=train,
        eval_dataset=val, processing_class=tokenizer,
        data_collator=collator_hazirla(tokenizer), callbacks=[YerelGunluk()])
    (klasor/'deney_ayarlari.json').write_text(json.dumps({**AYARLAR,'mod':args.mod,
        'train_samples':len(train),'eval_samples':len(val),'torch':torch.__version__},indent=2),encoding='utf-8')
    if args.kontrol:
        # Gerçek Trainer ve optimizer oluşturulur; optimizer.step veya trainer.train çağrılmaz.
        trainer.create_optimizer()
        optimizer = trainer.optimizer
        durum_baslat = getattr(optimizer, 'init_state', None)
        if callable(durum_baslat):
            for grup_sirasi, grup in enumerate(optimizer.param_groups):
                for param_sirasi, param in enumerate(grup['params']):
                    # bitsandbytes durum tensörlerini önceden ayırıp bellek ek yükünü kontrol ediyoruz.
                    param.grad = torch.zeros_like(param)
                    durum_baslat(grup, param, grup_sirasi, param_sirasi)
                    param.grad = None
        en_uzun = max(range(len(val)), key=lambda i: val[i]['token_count'])
        batch = collator_hazirla(tokenizer)([yalniz_model_alanlari(val[en_uzun])])
        model.eval()
        loss, _, _ = trainer.prediction_step(model, batch, prediction_loss_only=True, ignore_keys=None)
        if loss is None or not torch.isfinite(loss):
            raise RuntimeError('Trainer değerlendirme kaybı sonlu değil.')
        rapor = {'status':'trainer_optimizer_eval_passed', 'optimizer':type(optimizer).__name__,
                 'optimizer_states':len(optimizer.state), 'eval_loss_one_example':float(loss),
                 'optimizer_steps_executed':0, 'free_mib':torch.cuda.mem_get_info()[0]/2**20}
        (PROJE/'raporlar'/'trainer_kontrolu.json').write_text(json.dumps(rapor,indent=2),encoding='utf-8')
        print('TRAINER KONTROLÜ TAMAM; eğitim başlatılmadı.',json.dumps(rapor),flush=True)
        return
    print('EĞİTİM BAŞLIYOR:', klasor, flush=True)
    sonuc = trainer.train()
    # Kaydedilen küçük adaptör, ana Qwen modelinin yerine geçmez; onunla birlikte kullanılır.
    trainer.save_model(str(klasor/'adaptor'))
    tokenizer.save_pretrained(str(klasor/'adaptor'))
    trainer.save_metrics('train', sonuc.metrics)
    trainer.save_metrics('eval', trainer.evaluate())
    trainer.save_state()
    print('EĞİTİM TAMAMLANDI:', klasor, flush=True)


if __name__ == '__main__':
    main()
