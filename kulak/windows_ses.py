"""Windows ses katmanı: Core Audio (COM) üzerinden cihazları okur ve komutları uygular."""

import ctypes
import os
import sys
import threading
from contextlib import suppress
from ctypes import wintypes
from functools import lru_cache

import comtypes
from comtypes import GUID, COMError
from PySide6.QtCore import QObject, Signal
from pycaw.api.audioclient import ISimpleAudioVolume
from pycaw.api.audiopolicy import IAudioSessionControl2, IAudioSessionManager2
from pycaw.api.endpointvolume import IAudioEndpointVolume
from pycaw.api.mmdeviceapi import IMMDeviceEnumerator
from pycaw.api.mmdeviceapi.depend.structures import PROPERTYKEY
from pycaw.api.policyconfig import IPolicyConfig
from pycaw.constants import CLSID_CPolicyConfigClient, CLSID_MMDeviceEnumerator

from .denetim import SesHatasi
from .windows_model import HamCihaz, HamOturum, durum_kur, kanal_degerleri

CIKIS, GIRIS = 0, 1  # EDataFlow
_AKTIF = 1
_SURESI_DOLMUS = 2  # AudioSessionState
_AD = ("{a45c254e-df1c-4efd-8020-67d146a850e0}", 14)
_ACIKLAMA = ("{a45c254e-df1c-4efd-8020-67d146a850e0}", 2)
_VERIYOLU = ("{a45c254e-df1c-4efd-8020-67d146a850e0}", 24)
_URUN = ("{026e516e-b814-414b-83cd-856d6fef4822}", 2)
_BICIM = ("{1da5d803-d492-4edd-8c23-e0c0ffee7f0e}", 0)
_KAP = ("{8c7ed206-3f8a-4827-b3ab-ae9e1faefc6c}", 2)

_yerel = threading.local()  # COM nesneleri iş parçacığına özeldir
_nolar, _no_kilidi = {}, threading.Lock()  # oturum kimliği -> her yerde aynı kalan sayı


def _ozellik(depo, anahtar):
    pk = PROPERTYKEY()
    pk.fmtid, pk.pid = GUID(anahtar[0]), anahtar[1]
    try:
        v = depo.GetValue(ctypes.byref(pk))
    except COMError:
        return None
    try:
        if v.vt == 72:  # VT_CLSID: içerik GUID'e işaretçidir, pycaw bunu okumaz
            adres = ctypes.c_void_p.from_address(ctypes.addressof(v.union)).value
            return str(GUID.from_address(adres)) if adres else None
        return v.GetValue() if v.vt in (19, 31) else None  # VT_UI4, VT_LPWSTR
    finally:
        v.clear()


def _surec_yolu(pid):
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = wintypes.HANDLE
    s = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not s:
        return ""
    try:
        yazi, boy = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        tamam = k.QueryFullProcessImageNameW(wintypes.HANDLE(s), 0, yazi, ctypes.byref(boy))
        return yazi.value if tamam else ""
    finally:
        k.CloseHandle(wintypes.HANDLE(s))


@lru_cache(256)
def _program_adi(yol):
    """Dosyanın sürüm bilgisindeki açıklama: chrome.exe yerine Google Chrome."""
    v = ctypes.WinDLL("version")
    boy = v.GetFileVersionInfoSizeW(yol, None)
    veri = ctypes.create_string_buffer(boy or 1)
    if not boy or not v.GetFileVersionInfoW(yol, 0, boy, veri):
        return ""
    p, n = ctypes.c_void_p(), wintypes.UINT()
    if not v.VerQueryValueW(veri, "\\VarFileInfo\\Translation", ctypes.byref(p), ctypes.byref(n)) or n.value < 4:
        return ""
    dil = (wintypes.WORD * 2).from_address(p.value)
    if not v.VerQueryValueW(veri, f"\\StringFileInfo\\{dil[0]:04x}{dil[1]:04x}\\FileDescription",
                            ctypes.byref(p), ctypes.byref(n)) or not n.value:
        return ""
    return ctypes.wstring_at(p.value).strip()


class _Ses:
    def __init__(self):
        with suppress(OSError):  # bu iş parçacığında zaten açılmışsa sorun değil
            comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        self.sayac = comtypes.CoCreateInstance(CLSID_MMDeviceEnumerator, IMMDeviceEnumerator,
                                               comtypes.CLSCTX_INPROC_SERVER)
        self.oturum_sesleri, self.oturum_pidleri = {}, {}

    def _ac(self, aygit, arayuz):
        return aygit.Activate(arayuz._iid_, comtypes.CLSCTX_ALL, None).QueryInterface(arayuz)

    def _varsayilan(self, yon):
        try:
            return self.sayac.GetDefaultAudioEndpoint(yon, 0).GetId()
        except COMError:
            return None

    def _cihaz(self, aygit, yon, varsayilan):
        depo = aygit.OpenPropertyStore(0)
        s = self._ac(aygit, IAudioEndpointVolume)
        if s.GetChannelCount() >= 2:
            sesler = [round(s.GetChannelVolumeLevelScalar(i) * 100) for i in (0, 1)]
        else:
            sesler = [round(s.GetMasterVolumeLevelScalar() * 100)]
        kimlik = aygit.GetId()
        return HamCihaz(kimlik, _ozellik(depo, _AD) or "Ses aygıtı", _ozellik(depo, _ACIKLAMA) or "",
                        _ozellik(depo, _URUN) or "", _ozellik(depo, _BICIM) or 0, _ozellik(depo, _VERIYOLU) or "",
                        _ozellik(depo, _KAP), sesler, bool(s.GetMute()), kimlik == varsayilan, yon == CIKIS)

    def _oturumlar(self, aygit, yon):
        liste = self._ac(aygit, IAudioSessionManager2).GetSessionEnumerator()
        for i in range(liste.GetCount()):
            with suppress(COMError):  # uygulama tam bu sırada kapanmış olabilir
                o = liste.GetSession(i).QueryInterface(IAudioSessionControl2)
                durum, pid = o.GetState(), o.GetProcessId()
                # Çıkışta susan uygulama da listede kalır; mikrofonda yalnızca o an dinleyen gösterilir
                if durum == _SURESI_DOLMUS or (yon == GIRIS and durum != _AKTIF) or pid in (0, os.getpid()):
                    continue
                yol = _surec_yolu(pid)
                if not yol:
                    continue
                s = o.QueryInterface(ISimpleAudioVolume)
                with _no_kilidi:
                    no = _nolar.setdefault(o.GetSessionInstanceIdentifier(), len(_nolar) + 1)
                self.oturum_sesleri[no], self.oturum_pidleri[no] = s, pid
                yield HamOturum(no, yol, _program_adi(yol), round(s.GetMasterVolume() * 100), bool(s.GetMute()),
                                aygit.GetId(), yon == CIKIS, durum == _AKTIF, pid)

    def durum(self):
        self.oturum_sesleri, self.oturum_pidleri = {}, {}
        cihazlar, oturumlar = [], []
        for yon in (CIKIS, GIRIS):
            varsayilan = self._varsayilan(yon)
            liste = self.sayac.EnumAudioEndpoints(yon, _AKTIF)
            for i in range(liste.GetCount()):
                with suppress(COMError):  # cihaz tam bu sırada çıkarılmış olabilir
                    aygit = liste.Item(i)
                    cihazlar.append(self._cihaz(aygit, yon, varsayilan))
                    oturumlar += self._oturumlar(aygit, yon)
        return durum_kur(cihazlar, oturumlar)

    def uygula(self, komut):
        tur, hedef, *degerler = komut
        if tur.startswith("set-default-"):
            p = comtypes.CoCreateInstance(CLSID_CPolicyConfigClient, IPolicyConfig, comtypes.CLSCTX_ALL)
            for rol in (0, 1, 2):  # genel, müzik, görüşme
                p.SetDefaultEndpoint(hedef, rol)
            return
        if tur.startswith("move-"):
            if pid := self.oturum_pidleri.get(int(hedef)):
                _yonlendir(pid, CIKIS if tur == "move-sink-input" else GIRIS, degerler[0])
            return
        if tur.startswith(("set-sink-input-", "set-source-output-")):
            s = self.oturum_sesleri.get(int(hedef))
            if s is None:
                return  # uygulama az önce kapandı
            if tur.endswith("-mute"):
                s.SetMute(int(degerler[0]), None)
            else:
                s.SetMasterVolume(_oran(degerler[0]), None)
            return
        s = self._ac(self.sayac.GetDevice(hedef), IAudioEndpointVolume)
        if tur.endswith("-mute"):
            s.SetMute(int(degerler[0]), None)
        elif (n := s.GetChannelCount()) >= 2:
            for kanal, d in enumerate(kanal_degerleri(n, [_oran(d) for d in degerler])):
                s.SetChannelVolumeLevelScalar(kanal, d, None)
        else:
            s.SetMasterVolumeLevelScalar(_oran(degerler[0]), None)


def _yonlendir(pid, yon, cihaz):
    """Programı bir cihaza bağlar: Ayarlar > Ses > Ses düzeyi karıştırıcısındaki seçimin aynısı.

    Microsoft bu arayüzü belgelemiyor; düzeni açık kaynaklı EarTrumpet'ten alındı.
    """
    kit = ctypes.WinDLL("combase")
    kit.WindowsDeleteString.argtypes = [ctypes.c_void_p]

    def yazi(metin):
        h = ctypes.c_void_p()
        kit.WindowsCreateString(ctypes.c_wchar_p(metin), len(metin), ctypes.byref(h))
        return h
    arayuz = GUID("{ab3d4648-e242-459f-b02f-541c70306324}" if sys.getwindowsversion().build >= 21390
                  else "{2a59116d-6c4f-45e0-a74f-707e3fef9258}")
    sinif, p = yazi("Windows.Media.Internal.AudioPolicyConfig"), ctypes.c_void_p()
    uc = yazi(rf"\\?\SWD#MMDEVAPI#{cihaz}#" + ("{e6327cad-dcec-4949-ae8a-991e976a79d2}" if yon == CIKIS
                                             else "{2eef81be-33fa-4800-9670-1cd474972c3f}"))
    try:
        if sonuc := kit.RoGetActivationFactory(sinif, ctypes.byref(arayuz), ctypes.byref(p)):
            raise OSError(f"Uygulama yönlendirme açılamadı: {sonuc & 0xffffffff:#x}")
        tablo = ctypes.cast(p, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        ata = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.UINT, ctypes.c_int, ctypes.c_int,
                                 ctypes.c_void_p)(tablo[25])
        try:
            for rol in (0, 1):  # genel, müzik
                if sonuc := ata(p, pid, yon, rol, uc):
                    raise OSError(f"Uygulama taşınamadı: {sonuc & 0xffffffff:#x}")
        finally:
            ctypes.WINFUNCTYPE(wintypes.ULONG, ctypes.c_void_p)(tablo[2])(p)  # Release
    finally:
        for h in (sinif, uc):
            kit.WindowsDeleteString(h)


def _oran(yuzde):
    return max(0, min(100, int(yuzde.rstrip("%")))) / 100


def _ses():
    if not hasattr(_yerel, "ses"):
        _yerel.ses = _Ses()
    return _yerel.ses


def durum_al():
    try:
        return _ses().durum()
    except (COMError, OSError) as e:
        _yerel.__dict__.pop("ses", None)  # ses servisi yeniden başladıysa bağlantıyı tazele
        raise SesHatasi("Windows ses sistemi yanıt vermiyor. Windows Audio hizmeti çalışıyor mu?") from e


def uygula(komut):
    try:
        _ses().uygula(komut)
    except (COMError, OSError) as e:
        raise SesHatasi("Ses ayarı uygulanamadı. Cihaz çıkarılmış olabilir.") from e


class Izleyici(QObject):
    """Saniyede bir bakar, yalnızca bir şey değiştiyse haber verir."""

    degisti = Signal()

    def __init__(self, ust=None):
        super().__init__(ust)
        self._dur = threading.Event()
        self._is = threading.Thread(target=self._izle, name="kulak-izleyici", daemon=True)
        self._is.start()

    def _izle(self):
        onceki = None
        while not self._dur.wait(1):
            try:
                simdi = durum_al()
            except SesHatasi as e:
                simdi = str(e)
            if simdi != onceki:
                onceki = simdi
                self.degisti.emit()

    def kapat(self):
        self._dur.set()
        self._is.join(3)


def _yonlendirilen(pidler):  # GEÇİCİ TANI
    kit = ctypes.WinDLL("combase")
    ad, h, p = "Windows.Media.Internal.AudioPolicyConfig", ctypes.c_void_p(), ctypes.c_void_p()
    kit.WindowsCreateString(ctypes.c_wchar_p(ad), len(ad), ctypes.byref(h))
    kit.RoGetActivationFactory(h, ctypes.byref(GUID("{ab3d4648-e242-459f-b02f-541c70306324}")), ctypes.byref(p))
    t = ctypes.cast(p, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    al = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_void_p)(t[26])
    kit.WindowsGetStringRawBuffer.restype = ctypes.c_wchar_p
    sonuc = []
    for pid in set(pidler.values()):
        for rol in (0, 1):
            y = ctypes.c_void_p()
            sonuc.append((pid, rol, al(p, pid, 0, rol, ctypes.byref(y)), kit.WindowsGetStringRawBuffer(y, None)))
    return sys.getwindowsversion().build, sonuc
