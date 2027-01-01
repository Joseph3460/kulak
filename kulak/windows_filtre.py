"""Windows'ta ekolayzer, efektler ve mikrofon filtreleri.

Sesi, Equalizer APO'nun yüklediği kendi eklentimiz işler (windows/vst/kulak_vst.c). Ayarlar eklentinin yanındaki
alan.bin dosyasına yazılır, eklenti onları canlı okur; böylece sürgü oynarken ses kesilmez. Dosyanın düzeni
windows/vst/alan.h ile aynı olmalıdır.
"""

import copy
import hashlib
import mmap
import os
import re
import shutil
import struct
import sys
import threading
import time
from pathlib import Path

from . import efektler
from .ekolayzer import on_kazanc
from .gurultu import SEVIYELER
from .panel import Panel
from .ses_degistirici import SESLER

KUR, AC, YENIDEN = "kur", "ac", "yeniden"
YEDEK = "config-kulak-oncesi.txt"
KAYNAK = Path(__file__).with_name("kulak_vst.dll")

EQ, ON, BANT, DENGELE, SINIRLA, BAS, CROSSFEED = 0, 1, 2, 12, 13, 14, 15
PERDE, ROBOT, TELSIZ, KOMPRESOR, RNN, VAD, YANKI, PANEL, GIRIS = range(16, 25)

_IMZA, _SURUM, _YUVA_SAYISI = 0x4B4C554B, 1, 64
_BASLIK = struct.Struct("<4I")  # imza, sürüm, kalp atışı, boş
_YUVA = struct.Struct("<32f")
_PANEL_YERI = _BASLIK.size + _YUVA_SAYISI * _YUVA.size
_ILK_AYAR = re.compile(rb"\s*(#.*|Preamp: -6 dB|Include: example\.txt|GraphicEQ:( \d+ 0;?)+)?\s*")
_KAYIT = re.compile(r'Device: (\{[0-9a-f-]{36}\})\nStage: pre-mix\nVSTPlugin: Library "([^"]+)" Yuva (\d+)')
# Son aşamayı çalıştırmayan ses kartları için ilk aşamaya da konur; ikisi varsa eklenti yalnızca sonda işler
_BOLUM = ("Stage: pre-mix post-mix capture\nDevice: {g}\nStage: pre-mix\n"
          'VSTPlugin: Library "{yol}" Yuva {n} Asama 1\nStage: post-mix capture\nVSTPlugin: Library "{yol}" Yuva {n}\n')


def _simdi():
    """Eklentinin de okuduğu saat: bilgisayar açıldığından beri geçen ms."""
    if sys.platform == "win32":
        import ctypes
        sayac = ctypes.windll.kernel32.GetTickCount64
        sayac.restype = ctypes.c_ulonglong
        ms = sayac()
    else:
        ms = int(time.monotonic() * 1000)
    return ms % 2 ** 32 or 1


def _guid(cihaz):
    return cihaz.rsplit(".", 1)[-1].lower()


class Apo:
    """Bilgisayardaki Equalizer APO kurulumu."""

    _ANAHTAR = r"SOFTWARE\EqualizerAPO"
    _KIMLIKLER = ("{eacd2258-fcac-4ff4-b36d-419e924a6d79}", "{ec1cc9ce-faed-4822-828a-82a81a6f018f}")

    @staticmethod
    def _ac(yol):
        import winreg
        return winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, yol, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY)

    def _deger(self, ad):
        import winreg
        try:
            with self._ac(self._ANAHTAR) as k:
                yol = Path(winreg.QueryValueEx(k, ad)[0])
        except OSError:
            return None
        return yol if yol.is_dir() else None

    @property
    def ayar_klasoru(self):
        return self._deger("ConfigPath")

    def durum(self, cihaz):
        """Cihazda açıksa boş; değilse AC, bilgisayar açıldıktan sonra açıldıysa YENIDEN."""
        import ctypes
        import winreg
        guid, yon = _guid(cihaz), "Render" if cihaz.startswith("{0.0.0.") else "Capture"
        try:
            with self._ac(rf"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\{yon}\{guid}\FxProperties") as k:
                degerler = [winreg.EnumValue(k, i)[1] for i in range(winreg.QueryInfoKey(k)[1])]
        except OSError:
            return AC
        if not any(isinstance(d, str) and d.lower() in self._KIMLIKLER for d in degerler):
            return AC
        try:
            with self._ac(rf"{self._ANAHTAR}\Child APOs\{guid}") as k:
                acildi = winreg.QueryInfoKey(k)[2] / 1e7 - 11644473600
        except OSError:
            return ""
        sayac = ctypes.windll.kernel32.GetTickCount64
        sayac.restype = ctypes.c_ulonglong
        return YENIDEN if acildi > time.time() - sayac() / 1000 else ""

    def cihaz_secici(self):
        """Equalizer APO'nun cihaz penceresini açar. Yönetici izni ister."""
        import ctypes
        klasor = self._deger("InstallPath")
        for ad in ("DeviceSelector.exe", "Configurator.exe"):  # ikincisi eski sürümlerde
            if klasor and (klasor / ad).is_file():
                return ctypes.windll.shell32.ShellExecuteW(None, "runas", str(klasor / ad), None, str(klasor), 1) > 32
        return False


def veri_koku():
    """Ses hizmetinin de okuyabildiği, her Windows hesabı için ayrı klasör."""
    hesap = hashlib.sha256(os.environ.get("USERNAME", "").encode()).hexdigest()[:8]
    return Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "Kulak" / hesap


class Baglanti:
    def __init__(self, apo=None, kok=None, kaynak=KAYNAK):
        self.apo, self._kok, self._kaynak = apo or Apo(), kok, kaynak
        self.eklenti = self.panel = self._m = None
        self._yuvalar, self._yazilan = {}, None  # guid -> yuva numarası
        self.hata = False
        self._dur, self._is = threading.Event(), None

    @property
    def hazir(self):
        return self._m is not None

    def hazirla(self):
        """Eklentiyi yerine koyar, paylaşılan dosyayı açar."""
        veri = self._kaynak.read_bytes()
        kok = Path(self._kok or veri_koku())
        klasor = kok / hashlib.sha256(veri).hexdigest()[:12]
        klasor.mkdir(parents=True, exist_ok=True)
        for eski in kok.iterdir():  # ses hizmetinin hâlâ kullandığı silinemez, sonraki açılışta silinir
            if eski != klasor and eski.is_dir() and (eski / "alan.bin").exists():
                shutil.rmtree(eski, ignore_errors=True)
        self.eklenti = klasor / f"kulak_vst{self._kaynak.suffix}"
        if not self.eklenti.is_file() or self.eklenti.read_bytes() != veri:  # başka hesap değiştirmiş olabilir
            self.eklenti.write_bytes(veri)
        boy = _PANEL_YERI + Panel.BOY
        yol = klasor / "alan.bin"
        with open(yol, "r+b" if yol.exists() else "w+b") as f:
            if os.fstat(f.fileno()).st_size != boy:
                f.truncate(boy)
            m = mmap.mmap(f.fileno(), boy)
        m[_BASLIK.size:_PANEL_YERI] = bytes(_PANEL_YERI - _BASLIK.size)
        _BASLIK.pack_into(m, 0, _IMZA, _SURUM, _simdi(), 0)
        self.panel = Panel(alan=m, bas=_PANEL_YERI)
        self._m = m
        self._dur.clear()
        self._is = threading.Thread(target=self._at, name="kulak-kalp", daemon=True)
        self._is.start()

    def kalp(self):
        return _BASLIK.unpack_from(self._m)[2]

    def _at(self):
        """Kulak'ın açık olduğunu bildirir. Durunca eklenti sesi olduğu gibi geçirir."""
        while not self._dur.wait(1):
            struct.pack_into("<I", self._m, 8, _simdi())

    def sorun(self, cihaz):
        return KUR if self.apo.ayar_klasoru is None else self.apo.durum(cihaz)

    def yuva(self, cihaz):
        return self._yuvalar[_guid(cihaz)]

    def oku(self, cihaz):
        return _YUVA.unpack_from(self._m, _BASLIK.size + self.yuva(cihaz) * _YUVA.size)

    def alan_yuvalari(self):
        return struct.unpack_from(f"<{_YUVA_SAYISI * 32}f", self._m, _BASLIK.size)

    def yaz(self, cihaz, degerler):
        y = [0.0] * 32
        for i, d in degerler.items():
            y[i] = float(d)
        _YUVA.pack_into(self._m, _BASLIK.size + self.yuva(cihaz) * _YUVA.size, *y)

    def yer_ac(self, cihazlar):
        """Yeni cihazlara yuva verir."""
        klasor = self.apo.ayar_klasoru
        if self._yazilan is None and klasor:  # önceki oturumun yuvaları sürsün, ses gereksiz yere yenilenmesin
            try:
                eski = (klasor / "kulak.txt").read_text("utf-8")
            except (OSError, UnicodeDecodeError):
                eski = ""
            kayit = {g: int(n) for g, yol, n in _KAYIT.findall(eski)
                     if yol == str(self.eklenti) and int(n) < _YUVA_SAYISI}
            if len(set(kayit.values())) == len(kayit):
                self._yuvalar = kayit | self._yuvalar
                self._yazilan = eski
        for c in sorted(cihazlar):
            if _guid(c) not in self._yuvalar:
                bos = set(range(_YUVA_SAYISI)) - set(self._yuvalar.values())
                if not bos:  # yıllar içinde takılmış cihazlar yer bırakmamış
                    acik = {_guid(x) for x in cihazlar}
                    del self._yuvalar[next(g for g in self._yuvalar if g not in acik)]
                    bos = set(range(_YUVA_SAYISI)) - set(self._yuvalar.values())
                self._yuvalar[_guid(c)] = min(bos)

    def kaydet(self):
        """Equalizer APO'ya hangi cihazda hangi yuvanın kullanılacağını yazar."""
        klasor = self.apo.ayar_klasoru
        if klasor is None:
            return
        metin = "# Bu dosyayı Kulak yazar, elle değiştirme.\n" + "".join(
            _BOLUM.format(g=g, yol=self.eklenti, n=n) for g, n in sorted(self._yuvalar.items()))
        try:
            if metin != self._yazilan or not (klasor / "kulak.txt").is_file():
                _degistir(klasor / "kulak.txt", metin.encode())
                self._yazilan = metin
            self._ekle(klasor)
            self.hata = False
        except OSError:
            self.hata = True

    @staticmethod
    def _ekle(klasor):
        yol = klasor / "config.txt"
        veri = yol.read_bytes() if yol.exists() else b""
        bom = b"\xef\xbb\xbf" if veri.startswith(b"\xef\xbb\xbf") else b""
        govde = veri[len(bom):]
        if re.search(rb"(?mi)^\s*Include:\s*kulak\.txt\s*$", govde):
            return
        if veri:
            (klasor / YEDEK).write_bytes(veri)
        satirlar = govde.splitlines(keepends=True)
        if all(_ILK_AYAR.fullmatch(s) for s in satirlar):  # kurulumun örnek ayarı sesi 6 dB kısar
            govde = b"".join(s if not s.strip() or s.lstrip().startswith(b"#") else b"# " + s for s in satirlar)
        _degistir(yol, bom + b"Include: kulak.txt\r\n" + govde)

    def kapat(self):
        self._dur.set()
        if self._is:
            self._is.join(3)
            self._is = None
        if self._m:
            self._m[_BASLIK.size:_PANEL_YERI] = bytes(_PANEL_YERI - _BASLIK.size)
            struct.pack_into("<I", self._m, 8, 0)
            self.panel.dur()
            self._m.close()
            self._m = self.panel = None


def _degistir(yol, veri):
    """Dosyayı tek seferde değiştirir; Equalizer APO tam o sırada okuyorsa birkaç kez dener."""
    gecici = yol.with_name(yol.name + ".kulak-yeni")
    gecici.write_bytes(veri)
    for kalan in range(9, -1, -1):
        try:
            os.replace(gecici, yol)
            return
        except PermissionError:
            if not kalan:
                gecici.unlink(missing_ok=True)
                raise
            time.sleep(.02)


def _cikis_degerleri(a):
    g = lambda ad: efektler.guc(a.efektler, ad)
    return {EQ: a.acik, ON: on_kazanc(a.kazanclar), **{BANT + i: k for i, k in enumerate(a.kazanclar)},
            DENGELE: g("dengele"), SINIRLA: g("sinirla"), BAS: g("bas"), CROSSFEED: g("crossfeed")}


def _giris_degerleri(a):
    perde, robot, telsiz = SESLER.get(a.ses, (0, 0, 0))
    return {PERDE: perde, ROBOT: robot, TELSIZ: telsiz, KOMPRESOR: efektler.guc(a.efektler, "kompresor"),
            RNN: a.acik, VAD: SEVIYELER[a.seviye], YANKI: efektler.guc(a.efektler, "yanki"), PANEL: a.panel, GIRIS: 1}


class WindowsFiltre:
    """FiltreYonetici ile aynı arayüz; süreç başlatmak yerine paylaşılan dosyaya yazar."""

    def __init__(self, baglanti, cikis):
        self._b, self._cikis = baglanti, cikis
        self.ayarlar, self._yazilan = {}, {}

    def ayarla(self, cihaz, ayar):
        self.ayarlar[cihaz] = copy.deepcopy(ayar)

    def basarisiz(self):
        return self._b.hata

    def denkle(self, durum):
        if not self._b.hazir:
            return []
        cihazlar = ({c.ad for c in durum.cikislar if c.kanal_sayisi == 2} if self._cikis
                    else {g.ad for g in durum.girisler})
        self._b.yer_ac(cihazlar)
        for c in cihazlar:
            if c in self.ayarlar:
                d = (_cikis_degerleri if self._cikis else _giris_degerleri)(self.ayarlar[c])
            else:
                d = {} if self._cikis else {GIRIS: 1}
            if self._yazilan.get(c) != (self._b.yuva(c), d):
                self._b.yaz(c, d)
                self._yazilan[c] = (self._b.yuva(c), d)
        if cihazlar:
            self._b.kaydet()
        return []

    def kapat(self):
        self._b.kapat()
