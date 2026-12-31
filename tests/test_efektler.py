import shutil
import tempfile
import unittest
import wave
from pathlib import Path

from kulak import panel_sesleri
from kulak.ayarlar import Ayarlar
from kulak.cozumleyici import coz
from kulak.ekolayzer import EkAyar, Ekolayzer
from kulak.ekolayzer import ayar_komutu as ek_komutu
from kulak.ekolayzer import filtre_metni as ek_metni
from kulak.gurultu import Gurultu, GurultuAyar, filtre_metni
from kulak.profiller import hazir_profil
from kulak.sohbet import SohbetDengesi
from tests.ornekler import *
from tests.test_ekolayzer import SahteSurec
from tests.test_uygulamalar import HOP


class CikisEfektleri(unittest.TestCase):
    def test_yalniz_efekt_ekolayzersiz_calisir(self):
        a = EkAyar(efektler={"sinirla": [True, 40]})
        m = ek_metni("h", a)
        self.assertIn("kulak_cikis", m)
        self.assertNotIn("bq_peaking", m)
        self.assertIn('"Sinirla" = 0.4', m)
        self.assertIn('"Bas" = 0.0', m)
        self.assertEqual(ek_komutu(5, a)[4], '{ params = [ "cikis:Dengele" 0.0 "cikis:Sinirla" 0.4 "cikis:Bas" 0.0 "cikis:Crossfeed" 0.0 ] }')

    def test_ekolayzer_ve_efekt_zinciri(self):
        m = ek_metni("h", EkAyar(True, efektler={"bas": [True, 50]}))
        for bag in ('{ output = "b9L:Out" input = "cikis:InL" }', '{ output = "b9R:Out" input = "cikis:InR" }'):
            self.assertIn(bag, m)
        self.assertNotIn("kulak_cikis", ek_metni("h", EkAyar(True, efektler={"bas": [False, 50]})))

    def test_efekt_acilinca_surec_baslar_guc_canli_degisir(self):
        b = []
        e = Ekolayzer(lambda c, m: b.append(c) or SahteSurec())
        d = coz(dokum([HOPARLOR]), {})
        e.ayarla("hop", EkAyar(efektler={"bas": [True, 50]}))
        e.denkle(d)
        d.filtreler = {"hop": "4"}
        e.ayarla("hop", EkAyar(efektler={"bas": [True, 80], "crossfeed": [True, 30]}))
        self.assertEqual((len(e.denkle(d)), len(b)), (1, 1))

    def test_hazir_profil_efektleri_korur(self):
        d = coz(dokum([HOPARLOR], [DAHILI_MIK]), {"default_sink_name": "hop", "default_source_name": "mik1"})
        p = hazir_profil("Oyun", d, {"hop": EkAyar(efektler={"sinirla": [True, 40]})},
                         {"mik1": GurultuAyar(efektler={"kompresor": [True, 50]})})
        self.assertEqual(p.ekolayzer["hop"].efektler, {"sinirla": [True, 40]})
        self.assertEqual(p.gurultu["mik1"].efektler, {"kompresor": [True, 50]})


class MikrofonEfektleri(unittest.TestCase):
    def test_yanki_ve_kompresor(self):
        m = filtre_metni("m", GurultuAyar(True, efektler={"yanki": [True, 50], "kompresor": [True, 50]}))
        self.assertIn("libpipewire-module-echo-cancel", m)
        self.assertIn('filter.smart.after = [ "kulak_ge.m" ]', m)
        self.assertIn('"Kompresor" = 0.5', m)
        yalniz = filtre_metni("m", GurultuAyar(efektler={"yanki": [True, 50]}))
        self.assertNotIn("filter-chain", yalniz)

    def test_panel_eklentiyi_ister(self):
        g = Gurultu(lambda *_: SahteSurec())
        self.assertFalse(g.gerekli(GurultuAyar()))
        self.assertTrue(g.gerekli(GurultuAyar(panel=True)))
        self.assertIn("kulak_ses", filtre_metni("m", GurultuAyar(panel=True)))

    def test_panel_acilinca_calisan_filtre_yenilenir(self):
        b = []  # eklenti panel dosyasını yalnızca başlarken açar
        g = Gurultu(lambda *_: b.append(SahteSurec()) or b[-1])
        d = coz(dokum([], [DAHILI_MIK]), {})
        for panel in (False, True):
            g.ayarla("mik1", GurultuAyar(ses="Robot", panel=panel))
            g.denkle(d)
        self.assertEqual([x.calisiyor for x in b], [False, True])

    def test_yanki_dugumu_gizlenir(self):
        f = dict(dugum("kulak_yanki.mik1", "x", ses=(100,), object__id="7"), index=9)
        d = coz(uygulama_dokumu((), [akis(1, "Discord", 9, False)], (), [dict(DAHILI_MIK, index=8), f]), {})
        self.assertEqual(([g.ad for g in d.girisler], d.dinleyenler[0].hedef, d.mikrofon_filtreleri), (["mik1"], "mik1", {}))

    def test_kayit_ve_bozuk_efekt(self):
        with tempfile.TemporaryDirectory() as k:
            yol = Path(k) / "a.json"
            a = {"m": GurultuAyar(True, efektler={"yanki": [True, 50]})}
            Ayarlar(yol).kaydet(gurultu=a, ekolayzer={"h": EkAyar(efektler={"bas": [True, 10]})})
            self.assertEqual(Ayarlar(yol).gurultu(), a)
            yol.write_text(yol.read_text().replace('"bas"', '"yok"'))
            self.assertEqual(Ayarlar(yol).ekolayzer(), {})


class Sohbet(unittest.TestCase):
    def calan(self, *a):
        return coz(uygulama_dokumu(a, (), [HOP]), {}).calanlar

    def setUp(self):
        self.u = self.calan(akis(1, "Oyun", 5, ses=(80, 80)),
                            akis(2, "WEBRTC VoiceEngine", 5, ses=(60, 60), application__process__binary="Discord"))
        self.s = SohbetDengesi()

    def ses(self, degisen):
        return {u.etiket: s for u, s in degisen}

    def test_discord_taninir(self):
        self.assertEqual([(u.etiket, self.s.sohbet_mi(u)) for u in self.u], [("Discord", True), ("Oyun", False)])

    def test_kaydirinca_digeri_kisilir_ortada_geri_gelir(self):
        self.assertEqual(self.ses(self.s.ayarla(50, self.u)), {"Discord": 60, "Oyun": 40})
        self.assertEqual(self.ses(self.s.ayarla(-100, self.u)), {"Discord": 0, "Oyun": 80})
        self.assertEqual(self.ses(self.s.ayarla(0, self.u)), {"Discord": 60, "Oyun": 80})

    def test_elle_degisiklik_ortaya_donunce_korunur(self):
        self.s.ayarla(50, self.u)
        self.s.elle(self.u[1], 30)
        self.assertEqual(self.ses(self.s.ayarla(0, self.u))["Oyun"], 60)

    def test_sonradan_acilan_uygulama_da_kisilir_bir_kez(self):
        self.s.ayarla(50, self.u)
        yeni = self.calan(akis(9, "Muzik", 5, ses=(100, 100)))
        self.assertEqual(self.ses(self.s.yeniler(yeni)), {"Muzik": 50})
        self.assertEqual(self.s.yeniler(yeni), [])

    def test_kullanici_turu_degistirebilir(self):
        self.s.ayarla(50, self.u)
        self.assertEqual(self.ses(self.s.sec(self.u[1], True, self.u))["Oyun"], 80)
        self.assertTrue(self.s.sohbet_mi(self.u[1]))


class PanelSesleri(unittest.TestCase):
    def test_hazir_sesler_duyulur_ve_patlamaz(self):
        self.assertEqual(len(panel_sesleri.HAZIR), 6)
        for ad in panel_sesleri.HAZIR:
            v = panel_sesleri.yukle(ad)
            self.assertTrue(0.3 < max(map(abs, v)) <= 0.9, ad)
            self.assertTrue(0.2 < len(v) / 48000 < 6, ad)
            self.assertLess(abs(v[-1]), 0.05, ad)

    def test_alkis_korna_ve_yanlis_kayittan_gelir(self):
        klasor = Path(panel_sesleri.__file__).with_name("sesler")
        kaynaklar = (klasor / "KAYNAKLAR.md").read_text()
        for ad, dosya in (("Alkış", "alkis"), ("Korna", "korna"), ("Yanlış", "yanlis")):
            with wave.open(str(klasor / f"{dosya}.wav")) as w:
                self.assertEqual((w.getframerate(), w.getnchannels(), w.getsampwidth()), (48000, 1, 2))
                self.assertEqual(len(panel_sesleri.yukle(ad)), w.getnframes())
            self.assertIn(f"{dosya}.wav", kaynaklar)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg yok")
    def test_dosya_ekle_yukle_sil(self):
        with tempfile.TemporaryDirectory() as k:
            k = Path(k)
            with wave.open(str(k / "Kahkaha.wav"), "wb") as w:
                w.setnchannels(2), w.setsampwidth(2), w.setframerate(44100)
                w.writeframes(b"\x00\x10" * 44100)
            ad = panel_sesleri.ekle(k / "Kahkaha.wav", k / "sesler")
            self.assertEqual(ad, "Kahkaha")
            self.assertEqual(panel_sesleri.kullanici_sesleri(k / "sesler"), ["Kahkaha"])
            self.assertAlmostEqual(len(panel_sesleri.yukle(ad, k / "sesler")) / 48000, 0.5, delta=0.02)
            (k / "bozuk.mp3").write_text("ses değil")
            with self.assertRaises(panel_sesleri.SesDosyasiHatasi):
                panel_sesleri.ekle(k / "bozuk.mp3", k / "sesler")
            panel_sesleri.sil(ad, k / "sesler")
            self.assertEqual(panel_sesleri.kullanici_sesleri(k / "sesler"), [])


if __name__ == "__main__":
    unittest.main()
