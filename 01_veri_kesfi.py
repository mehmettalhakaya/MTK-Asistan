from pathlib import Path
from collections import Counter

import pyarrow.parquet as pq


# Veri klasörünün yolunu tek yerde tanımlıyoruz.
# Böylece ileride klasör değişirse bütün kodu düzenlememiz gerekmiyor.
VERI_KLASORU = Path(__file__).resolve().parent.parent / 'MercanAI-Turkce-SFT-QA-3.7M/data'


# Yanlış dosya yoluyla devam edip anlaşılmaz hatalar almamak için
# klasörün varlığını en başta kontrol ediyoruz.
if not VERI_KLASORU.is_dir():
    raise FileNotFoundError(
        f"Veri klasörü bulunamadı: {VERI_KLASORU}"
    )


# glob, belirtilen uzantıdaki dosyaları bulur.
# sorted, dosyaları her çalıştırmada aynı sırayla incelememizi sağlar.
dosyalar = sorted(VERI_KLASORU.glob("*.parquet"))

if not dosyalar:
    raise FileNotFoundError("Klasörde Parquet dosyası bulunamadı.")


print(f"Bulunan Parquet dosyası: {len(dosyalar)}")


# Counter, her bölümün toplam kayıt sayısını tutacak.
# Başlangıçta bütün veriyi RAM'e yüklemiyoruz.
bolum_sayilari = Counter()
toplam_bayt = 0

for dosya in dosyalar:
    # Örnek dosya adı: train-00000.parquet
    # İlk parçayı alarak train / validation / test ayrımını yapıyoruz.
    bolum = dosya.name.split("-")[0]

    parquet = pq.ParquetFile(dosya)

    # Metadata, dosyanın yapısını açıklayan bilgidir.
    # Satır sayısını öğrenmek için bütün mesajları okumak gerekmiyor.
    bolum_sayilari[bolum] += parquet.metadata.num_rows

    # Dosyanın diskte kapladığı alanı bayt cinsinden topluyoruz.
    toplam_bayt += dosya.stat().st_size


print("\nBÖLÜMLER")

for bolum in ("train", "validation", "test"):
    print(f"{bolum:12}: {bolum_sayilari[bolum]:,} kayıt")

print(f"\nToplam kayıt: {sum(bolum_sayilari.values()):,}")
print(f"Dosya büyüklüğü: {toplam_bayt / 1_000_000:.2f} MB")


# Örnek incelemek için eğitim bölümünü seçiyoruz.
# Test bölümündeki cevapları eğitim kararlarımız için kullanmayacağız.
egitim_dosyalari = [
    dosya
    for dosya in dosyalar
    if dosya.name.startswith("train-")
]

if not egitim_dosyalari:
    raise FileNotFoundError("Eğitim dosyaları bulunamadı.")

ilk_dosya = pq.ParquetFile(egitim_dosyalari[0])

print("\nSÜTUNLAR")
print(ilk_dosya.schema_arrow)


# iter_batches, dosyayı küçük parçalar halinde okumamızı sağlar.
# Burada yalnızca ilk üç kaydı alıyoruz.
# Milyonlarca konuşmayı Python listesine çevirmediğimiz için RAM korunuyor.
ilk_parti = next(ilk_dosya.iter_batches(batch_size=3))
ornekler = ilk_parti.to_pylist()


for sira, kayit in enumerate(ornekler, start=1):
    print("\n" + "=" * 60)
    print(f"ÖRNEK {sira}")
    print("Kaynak:", kayit["source_dataset"])
    print("Lisans:", kayit["source_license"])

    # Bu puan yayımlayıcının kalite değerlendirmesidir.
    # Cevabın doğru olma olasılığı olarak yorumlamıyoruz.
    print("Kalite puanı:", kayit["quality_score"])

    # Bir kayıt birden fazla mesaj içerebilir.
    # Bu nedenle user ve assistant mesajlarını döngüyle inceliyoruz.
    for mesaj in kayit["messages"]:
        print(f"\nRol: {mesaj['role']}")
        print("İçerik:")

        # Ekranı okunabilir tutmak için yalnızca ilk 800 karakteri gösteriyoruz.
        # Bu işlem dosyadaki veriyi değiştirmiyor.
        print(mesaj["content"][:800])
