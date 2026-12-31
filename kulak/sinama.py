"""Test sesi üretimi ve mikrofon seviyesi hesabı."""

import array
import io
import math
import wave

ORNEKLEME = 48000


def seviye(veri: bytes) -> float:
    """16 bitlik ses parçasının tepe seviyesini -60..0 dB aralığından 0..1'e çevirir."""
    ornekler = array.array("h", veri[: len(veri) // 2 * 2])
    tepe = max(map(abs, ornekler), default=0)
    if not tepe:
        return 0.0
    return min(1.0, max(0.0, 1 + 20 * math.log10(tepe / 32768) / 60))


def test_sesi(sag: bool, sure=0.7) -> bytes:
    """Yalnızca bir kanalda çalan, yumuşak başlayıp biten kısa bir ton (WAV)."""
    n = int(ORNEKLEME * sure)
    gecis = ORNEKLEME // 20
    veri = array.array("h", bytes(n * 4))
    for i in range(n):
        zarf = min(1, i / gecis, (n - i) / gecis)
        veri[2 * i + sag] = int(5000 * zarf * math.sin(2 * math.pi * 440 * i / ORNEKLEME))
    cikti = io.BytesIO()
    with wave.open(cikti, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(ORNEKLEME)
        w.writeframes(veri.tobytes())
    return cikti.getvalue()
