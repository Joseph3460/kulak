"""Bluetooth kulaklıkların pil seviyesini Windows'un aygıt bilgisinden okur."""

import ctypes
import uuid
from ctypes import wintypes

from .pil import Pil

_PIL = ("{104ea319-6ee2-4701-bd47-8ddbf425bbe5}", 2)
_KAP = ("{8c7ed206-3f8a-4827-b3ab-ae9e1faefc6c}", 2)
_SAYICI, _TAKILI = 0x1, 0x100


class _Anahtar(ctypes.Structure):
    _fields_ = [("kimlik", ctypes.c_ubyte * 16), ("no", wintypes.ULONG)]


def _ozellik(cfg, dugum, anahtar, boy):
    a = _Anahtar((ctypes.c_ubyte * 16)(*uuid.UUID(anahtar[0]).bytes_le), anahtar[1])
    tur, n, veri = wintypes.ULONG(), wintypes.ULONG(boy), ctypes.create_string_buffer(boy)
    if cfg.CM_Get_DevNode_PropertyW(dugum, ctypes.byref(a), ctypes.byref(tur), veri, ctypes.byref(n), 0) or n.value != boy:
        return None
    return veri.raw


def piller():
    cfg = ctypes.WinDLL("cfgmgr32")
    sonuc = {}
    for tur in ("BTHENUM", "BTHLE", "BTHLEDEVICE", "BTHHFENUM"):
        n = wintypes.ULONG()
        if cfg.CM_Get_Device_ID_List_SizeW(ctypes.byref(n), tur, _SAYICI | _TAKILI) or n.value < 2:
            continue
        yazi = ctypes.create_unicode_buffer(n.value)
        if cfg.CM_Get_Device_ID_ListW(tur, yazi, n, _SAYICI | _TAKILI):
            continue
        for kimlik in filter(None, yazi[:].split("\0")):
            dugum = wintypes.DWORD()
            if cfg.CM_Locate_DevNodeW(ctypes.byref(dugum), kimlik, 0):
                continue
            pil, kap = _ozellik(cfg, dugum, _PIL, 1), _ozellik(cfg, dugum, _KAP, 16)
            if pil and kap and pil[0] <= 100:
                k = "{%s}" % str(uuid.UUID(bytes_le=kap)).upper()
                sonuc[k] = Pil("", "", pil[0], k)
    return list(sonuc.values())
