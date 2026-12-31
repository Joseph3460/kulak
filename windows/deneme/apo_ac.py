"""Yalnızca GitHub'daki deneme makinesi için: Equalizer APO'yu bütün cihazlarda açar.

Kullanıcı bunu Equalizer APO'nun kendi cihaz penceresinden yapar; burada pencereye tıklayacak kimse yok.
Yönetici hesabıyla çalışmalıdır. Aygıt anahtarları korumalı olduğu için yedekten dönme yetkisiyle yazar.
"""

import ctypes
import winreg as w

ONCE, SONRA = "{EACD2258-FCAC-4FF4-B36D-419E924A6D79}", "{EC1CC9CE-FAED-4822-828A-82A81A6F018F}"
FX, KIP = "{d04e05a6-594b-4fb6-a80d-01af5eed7d1d}", "{d3993a3f-99c2-4402-b5ec-a92a0367664b}"
VARSAYILAN_KIP = ["{C18E2F7E-933D-4965-B7D1-1EEF228D2AF3}"]
KOK = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio"


def ac(yol):
    """Anahtarı izin listesine bakmadan açar (REG_OPTION_BACKUP_RESTORE)."""
    k = ctypes.c_void_p()
    hata = ctypes.windll.advapi32.RegCreateKeyExW(ctypes.c_void_p(w.HKEY_LOCAL_MACHINE), yol, 0, None, 4, 0, None,
                                                  ctypes.byref(k), None)
    if hata:
        raise ctypes.WinError(hata)
    return k.value


def altlar(yol):
    with w.OpenKey(w.HKEY_LOCAL_MACHINE, yol) as k:
        return [w.EnumKey(k, i) for i in range(w.QueryInfoKey(k)[0])]


def main():
    for yetki in (17, 18):  # yedekleme ve geri yükleme
        ctypes.windll.ntdll.RtlAdjustPrivilege(yetki, 1, 0, ctypes.byref(ctypes.c_byte()))
    for yon in ("Render", "Capture"):
        for guid in altlar(rf"{KOK}\{yon}"):
            k = ac(rf"{KOK}\{yon}\{guid}\FxProperties")
            if k:
                var = {w.EnumValue(k, i)[0] for i in range(w.QueryInfoKey(k)[1])}
                eski = var & {f"{FX},1", f"{FX},2"} and not var & {f"{FX},{i}" for i in (5, 6, 7, 13, 14, 15)}
                for no, kimlik in ((1 if eski else 5, ONCE), (2 if eski else 7, SONRA)):
                    if kimlik == SONRA and yon == "Capture":
                        continue
                    w.SetValueEx(k, f"{FX},{no}", 0, w.REG_SZ, kimlik)
                    if not eski:
                        w.SetValueEx(k, f"{KIP},{no}", 0, w.REG_MULTI_SZ, VARSAYILAN_KIP)
                w.CloseKey(k)
            with w.CreateKeyEx(w.HKEY_LOCAL_MACHINE, rf"SOFTWARE\EqualizerAPO\Child APOs\{guid}") as k:
                for ad, deger in (("PreMixChild", ""), ("PostMixChild", ""), ("AllowSilentBufferModification", "false"),
                                  ("Version", "2")):
                    w.SetValueEx(k, ad, 0, w.REG_SZ, deger)
            print("açıldı:", yon, guid, "eski düzen" if eski else "", sorted(var))


main()
