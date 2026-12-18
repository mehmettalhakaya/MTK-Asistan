r"""Kısa yanıt politikası için küçük, GPU gerektirmeyen davranış kontrolleri.

Bu testler modelin bilgisini ölçmez. Tamamlanmış cümlelerin gösterilmesini,
yarım bir cevabın token sınırında kullanıcıya taşınmamasını ve kurallı
netleştirmenin ayrıntısı olan soruları yanlışlıkla engellememesini denetler.
Çalıştırma: .\.venv\Scripts\python.exe -m unittest kisa_yanit_test -v
"""
import unittest

from kisa_yanit import KisaYanitAkisi, PLAN_NETLESTIRME, normal_netlestirme, normal_birim_hedefi


class NetlestirmeTestleri(unittest.TestCase):
    def test_baslangic_olgusu_tek_birim_ama_bilesik_soru_uc_birim(self):
        self.assertEqual(normal_birim_hedefi("Fransa'nın başkenti nedir?"),1)
        self.assertEqual(normal_birim_hedefi("Fransa'nın başkenti nedir ve neyle ünlüdür?"),3)

    def test_plan_ve_aciklama_uc_birim_kalir(self):
        self.assertEqual(normal_birim_hedefi('Python için üç günlük plan öner.'),3)
        self.assertEqual(normal_birim_hedefi('Atatürk kimdir, kısaca anlat.'),3)

    def test_ekrandaki_belirsiz_plan_model_cagirmadan_netlestirilir(self):
        self.assertEqual(
            normal_netlestirme('Bir çalışma planı hazırlamama yardım et.'),
            PLAN_NETLESTIRME,
        )

    def test_konu_ve_zaman_belirtilmis_plan_kurala_takilmaz(self):
        self.assertIsNone(normal_netlestirme('Python için günde 1 saatlik 3 günlük çalışma planı hazırla.'))

    def test_gecmisteki_ayrintilar_yok_sayilmaz(self):
        gecmis = [{'role': 'user', 'content': 'Python öğreniyorum, günde bir saatim var.'}]
        self.assertIsNone(normal_netlestirme('Bir çalışma planı hazırlamama yardım et.', gecmis))

    def test_ilgisiz_kisa_soru_plan_kuraliyla_yanitlanmaz(self):
        self.assertIsNone(normal_netlestirme('Fransa’nın başkenti nedir?'))


class YanitAkisiTestleri(unittest.TestCase):
    def akis(self, adet=3):
        yayimlar = []
        return KisaYanitAkisi(yayimlar.append, adet=adet), yayimlar

    def test_parcali_akista_yarim_sozcuk_yayimlanmaz(self):
        akis, yayimlar = self.akis()
        akis.ekle('Birinci cüm')
        self.assertEqual(yayimlar, [])
        akis.ekle('le. İkinci cü')
        self.assertEqual(''.join(yayimlar).strip(), 'Birinci cümle.')
        akis.ekle('mle. Üçüncü cümle. Dördüncü cümle.')
        self.assertTrue(akis.kisa_tamamlandi)
        sonuc = akis.bitir('Birinci cümle. İkinci cümle. Üçüncü cümle. Dördüncü cümle.')
        self.assertEqual(sonuc, 'Birinci cümle. İkinci cümle. Üçüncü cümle.')
        self.assertNotIn('Dördüncü', ''.join(yayimlar))

    def test_ondalik_sayi_cumle_siniri_sayilmaz(self):
        akis, yayimlar = self.akis()
        akis.ekle('Değer 3.14 olarak ölçüldü. Sonraki işlem')
        self.assertEqual(akis.birim, 1)
        self.assertEqual(''.join(yayimlar).strip(), 'Değer 3.14 olarak ölçüldü.')

    def test_parcali_ondalikta_nokta_tek_basina_yayimlanmaz(self):
        akis, yayimlar = self.akis()
        akis.ekle('Değer 3.')
        self.assertEqual(yayimlar, [])
        akis.ekle('14 olarak ölçüldü. Sonraki işlem')
        self.assertEqual(akis.birim, 1)
        self.assertEqual(''.join(yayimlar).strip(), 'Değer 3.14 olarak ölçüldü.')

    def test_numarali_liste_isareti_birim_sayilmaz(self):
        akis, yayimlar = self.akis()
        metin = '1. Python temellerini çalış\n2. Küçük bir örnek yaz\n3. Örneği test et\n4. Fazla madde\n'
        akis.ekle(metin)
        sonuc = akis.bitir(metin)
        self.assertEqual(akis.birim, 3)
        self.assertIn('3. Örneği test et', sonuc)
        self.assertNotIn('4. Fazla', sonuc)
        self.assertNotEqual(yayimlar[0].strip(), '1.')

    def test_baslik_bilgi_maddesi_kontenjanini_tuketmez(self):
        akis, _ = self.akis()
        metin = '**Plan:**\n- Konuyu seç\n- Uygulama yaz\n- Sonucu kontrol et\n'
        akis.ekle(metin)
        sonuc = akis.bitir(metin)
        self.assertEqual(akis.birim, 3)
        self.assertIn('Sonucu kontrol et', sonuc)
        self.assertTrue(akis.kisa_tamamlandi)

    def test_kisaltma_noktasi_cumle_sayilmaz(self):
        akis, _ = self.akis()
        akis.ekle('Dr. Ayşe deney sonuçlarını açıkladı. Sonraki cümle')
        self.assertEqual(akis.birim, 1)
        self.assertEqual(akis.yayinlanan.strip(), 'Dr. Ayşe deney sonuçlarını açıkladı.')

    def test_dogal_eos_noktasiz_yaniti_kabul_eder(self):
        akis, _ = self.akis()
        akis.ekle('Paris')
        self.assertEqual(akis.bitir('Paris', kesildi=False), 'Paris')

    def test_butcede_kesilen_yarim_son_cumle_gosterilmez(self):
        akis, _ = self.akis()
        ham = 'Önce konuyu seç. Ardından örneği uygu'
        akis.ekle(ham)
        sonuc = akis.bitir(ham, kesildi=True)
        self.assertEqual(sonuc, 'Önce konuyu seç.')
        self.assertNotIn('uygu', sonuc)

    def test_butcede_hic_tam_cumle_yoksa_yarim_metin_gosterilmez(self):
        akis, yayimlar = self.akis()
        ham = 'Konuyu ve çalışma süreni belirtirsen sana uygu'
        akis.ekle(ham)
        sonuc = akis.bitir(ham, kesildi=True)
        self.assertEqual(yayimlar, [])
        self.assertNotEqual(sonuc, ham)
        self.assertTrue(sonuc.strip())
        self.assertNotIn('uygu', sonuc)

    def test_uc_birimden_sonra_yeni_parcalar_gosterilmez(self):
        akis, yayimlar = self.akis()
        akis.ekle('Bir. İki. Üç. ')
        once = list(yayimlar)
        akis.ekle('Dört. Beş.')
        self.assertEqual(yayimlar, once)


if __name__ == '__main__':
    unittest.main()
