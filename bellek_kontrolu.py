"""Iki ileri/geri gecis yapar; optimizer.step cagirmadigi icin agirliklari egitmez."""
import json
import time
from egitim_ortak import PROJE, AYARLAR, modeli_hazirla, veriyi_yukle, collator_hazirla, yalniz_model_alanlari


def main():
    model, tokenizer = modeli_hazirla()
    import torch
    veri = veriyi_yukle()
    # En uzun gerçek örneği kullanarak yalnızca çok kısa bir cümleye sığmayı başarı saymıyoruz.
    uzunluklar = veri['train']['token_count']
    index = max(range(len(uzunluklar)), key=uzunluklar.__getitem__)
    kayit = yalniz_model_alanlari(veri['train'][index])
    batch = {k:v.to('cuda') for k,v in collator_hazirla(tokenizer)([kayit]).items()}
    model.train()
    torch.cuda.reset_peak_memory_stats()
    sureler, kayiplar = [], []
    for deneme in range(2):
        model.zero_grad(set_to_none=True)
        torch.cuda.synchronize()
        baslangic = time.perf_counter()
        sonuc = model(**batch)
        if not torch.isfinite(sonuc.loss):
            raise RuntimeError('Bellek denemesinde sonlu olmayan kayıp oluştu.')
        sonuc.loss.backward()
        torch.cuda.synchronize()
        sureler.append(time.perf_counter()-baslangic)
        kayiplar.append(float(sonuc.loss.detach()))
        print(f'Bellek denemesi {deneme+1}/2: loss={kayiplar[-1]:.4f}, {sureler[-1]:.2f} sn', flush=True)
        del sonuc
    parametre = sum(p.numel() for p in model.parameters() if p.requires_grad)
    if not any(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters() if p.requires_grad):
        raise RuntimeError('Adaptör gradyanı üretilemedi.')
    rapor = {'status': 'forward_backward_passed_no_optimizer_step', 'gpu': torch.cuda.get_device_name(0),
             'torch': torch.__version__, 'sequence_length': len(kayit['input_ids']),
             'trainable_parameters': parametre, 'max_allocated_mib': torch.cuda.max_memory_allocated()/2**20,
             'max_reserved_mib': torch.cuda.max_memory_reserved()/2**20,
             'free_mib_after_backward': torch.cuda.mem_get_info()[0]/2**20,
             'forward_backward_seconds': sureler, 'loss': kayiplar,
             'optimizer_steps_executed': 0, 'weights_saved': False,
             'limits': 'Tam Trainer eğitimi çalıştırılmadı. Optimizer/evaluation/checkpoint ek yükü eğitimde ayrıca oluşur.'}
    (PROJE / 'raporlar' / 'bellek_kontrolu.json').write_text(json.dumps(rapor,ensure_ascii=False,indent=2),encoding='utf-8')
    model.zero_grad(set_to_none=True)
    print('BELLEK KONTROLÜ TAMAM; ağırlık güncellemesi yapılmadı.', flush=True)
    print(json.dumps(rapor,ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
