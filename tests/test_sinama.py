import array
import io
import unittest
import wave

from kulak.sinama import seviye, test_sesi


class Sinama(unittest.TestCase):
    def test_seviye(self):
        self.assertEqual(seviye(b""), 0.0)
        self.assertEqual(seviye(b"\0" * 64), 0.0)
        self.assertEqual(seviye(array.array("h", [0, -32768]).tobytes()), 1.0)
        self.assertAlmostEqual(seviye(array.array("h", [1036]).tobytes()), 0.5, places=2)  # -30 dB

    def test_yarim_ornek_hata_vermez(self):
        self.assertEqual(seviye(b"\0\0\0"), 0.0)

    def test_test_sesi_yalniz_istenen_kanalda(self):
        for sag in (False, True):
            with wave.open(io.BytesIO(test_sesi(sag))) as w:
                veri = array.array("h", w.readframes(w.getnframes()))
            kanal = [max(map(abs, veri[i::2])) for i in (0, 1)]
            self.assertEqual(kanal[not sag], 0)
            self.assertTrue(1000 < kanal[sag] < 10000)


if __name__ == "__main__":
    unittest.main()
