"""Kısayolların işletim sisteminden bağımsız kısmı: eylemler, tuş çözme ve atama kuralları."""

import sys

from PySide6.QtCore import QKeyCombination, QObject, Qt, Signal
from PySide6.QtGui import QKeySequence

MIKROFON, CIKIS, DUR, SES = "mikrofonu-sustur", "kulakligi-sustur", "sesi-durdur", "ses:"
ADLAR = {MIKROFON: "Mikrofonu sustur", CIKIS: "Kulaklığı sustur", DUR: "Çalan sesi durdur"}

_K, _M = Qt.Key, Qt.KeyboardModifier
_DEGISTIRICI = {_K.Key_Control, _K.Key_Shift, _K.Key_Alt, _K.Key_Meta, _K.Key_AltGr, _K.Key_Super_L, _K.Key_Super_R,
                _K.Key_CapsLock, _K.Key_NumLock, _K.Key_unknown}
# Yazı yazarken kullanılmayan, tek başına atanabilen tuşlar
_TEK = {_K.Key_Pause, _K.Key_ScrollLock, _K.Key_MediaPlay, _K.Key_MediaStop, _K.Key_MediaNext, _K.Key_MediaPrevious,
        _K.Key_MediaTogglePlayPause}
_GEZINME = {_K.Key_Left: 0x25, _K.Key_Up: 0x26, _K.Key_Right: 0x27, _K.Key_Down: 0x28, _K.Key_PageUp: 0x21,
            _K.Key_PageDown: 0x22, _K.Key_End: 0x23, _K.Key_Home: 0x24, _K.Key_Insert: 0x2D, _K.Key_Delete: 0x2E,
            _K.Key_Space: 0x20, _K.Key_Tab: 0x09, _K.Key_Return: 0x0D, _K.Key_Backspace: 0x08, _K.Key_Escape: 0x1B}
_WINDOWS = {**_GEZINME, _K.Key_Pause: 0x13, _K.Key_ScrollLock: 0x91, _K.Key_MediaNext: 0xB0, _K.Key_MediaPrevious: 0xB1,
            _K.Key_MediaStop: 0xB2, _K.Key_MediaTogglePlayPause: 0xB3, _K.Key_MediaPlay: 0xB3}
_NUM = {_K.Key_Asterisk: 0x6A, _K.Key_Plus: 0x6B, _K.Key_Minus: 0x6D, _K.Key_Slash: 0x6F, _K.Key_Enter: 0x0D}


def ses_eylemi(ad):
    return SES + ad


def eylem_adi(eylem):
    return ADLAR.get(eylem) or f"“{eylem.removeprefix(SES)}” sesi"


def _f_tusu(tus):
    return _K.Key_F1 <= tus <= _K.Key_F24


def coz(tus, degistirici, metin="", vk=0, windows=False):
    """Basılan tuşun adı ve, atanamıyorsa nedeni. İkisi de boşsa kombinasyon henüz tamamlanmamıştır."""
    if tus in _DEGISTIRICI:
        return None, ""
    asil = degistirici & (_M.ControlModifier | _M.AltModifier | _M.MetaModifier)
    if not asil and not _f_tusu(tus) and tus not in _TEK:
        return None, "Yazı yazarken karışmasın diye Ctrl, Alt ya da Windows tuşu ile birlikte bas. F1-F12 tek başına olur."
    if windows and asil & _M.ControlModifier and asil & _M.AltModifier and metin.isprintable() and metin.strip():
        return None, f"Bu tuşlar “{metin}” yazmak için kullanılıyor. Başka bir kombinasyon dene."
    d = asil | (degistirici & (_M.ShiftModifier | _M.KeypadModifier))
    if tus == _K.Key_Backtab:
        tus = _K.Key_Tab
    if windows and 0x30 <= vk <= 0x39:
        tus = _K(vk)  # Shift+1 “!” üretir ama Windows fiziksel tuşu bekler
    elif not windows and d & _M.ShiftModifier and 0x20 < tus < 0x1000000 and not chr(tus).isalpha():
        d &= ~_M.ShiftModifier  # KDE, Shift'le üretilen karakteri bekler
    if tus in _GEZINME:
        d &= ~_M.KeypadModifier
    return QKeySequence(QKeyCombination(d, tus)).toString(QKeySequence.SequenceFormat.PortableText), ""


def _bilesen(ad):
    d = QKeySequence(ad, QKeySequence.SequenceFormat.PortableText)
    return d[0] if d.count() == 1 and d[0].key() != _K.Key_unknown else None


def yazi(tus):
    """Kullanıcıya gösterilen ad; Windows'ta Meta tuşunun adı Win'dir."""
    return tus.replace("Meta+", "Win+") if sys.platform == "win32" else tus


def duzelt(ad):
    """Aynı tuşun tek yazılışı: Ctrl+Meta+A ile Meta+Ctrl+A aynıdır."""
    return QKeySequence(ad, QKeySequence.SequenceFormat.PortableText).toString(QKeySequence.SequenceFormat.PortableText)


def qt_kodu(ad):
    b = _bilesen(ad)
    return b.toCombined() if b else 0


def windows_kodu(ad):
    """RegisterHotKey'in istediği (değiştiriciler, sanal tuş). Karşılığı yoksa None."""
    b = _bilesen(ad)
    if not b:
        return None
    d, tus = b.keyboardModifiers(), b.key()
    bayrak = sum(n for m, n in ((_M.AltModifier, 1), (_M.ControlModifier, 2), (_M.ShiftModifier, 4),
                                (_M.MetaModifier, 8)) if d & m)
    if _f_tusu(tus):
        vk = 0x70 + tus - _K.Key_F1
    elif d & _M.KeypadModifier:
        vk = 0x60 + tus - _K.Key_0 if _K.Key_0 <= tus <= _K.Key_9 else _NUM.get(tus)
    elif tus in _WINDOWS:
        vk = _WINDOWS[tus]
    elif _K.Key_0 <= tus <= _K.Key_9 or _K.Key_A <= tus <= _K.Key_Z:
        vk = int(tus)
    else:
        import ctypes
        kod = ctypes.WinDLL("user32").VkKeyScanW(ctypes.c_wchar(chr(tus).lower())) & 0xFFFF if tus < 0x10000 else 0xFFFF
        vk = None if kod == 0xFFFF else kod & 0xFF
    return (bayrak, vk) if vk else None


class Kisayollar(QObject):
    """Atamaları tutar. Alt sınıflar tuşu işletim sistemine bağlar."""

    basildi = Signal(str)  # eylem
    degisti = Signal()
    varsayilan = ""  # mikrofonu susturma tuşu
    nerede = ""  # genel kısayol kurulamadıysa kullanıcıya açıklama

    def __init__(self, bilesen="kulak", ust=None):
        super().__init__(ust)
        self.bilesen = bilesen
        self.tuslar = {}  # eylem -> tuş; kullanıcının kaldırdığı boş kalır
        self.calisiyor = self._durdu = False

    # alt sınıfların yazdıkları
    def _baslat(self):
        raise NotImplementedError

    def _bagla(self, eylem, tus) -> bool:
        raise NotImplementedError

    def _birak(self, eylem):
        raise NotImplementedError

    def _kaldir(self, eylem):
        """Tuşu alınan eylemi bütünüyle siler; `_birak` yalnızca çalışmasını durdurur."""
        self._birak(eylem)

    def _sahibi(self, tus) -> str:
        """Tuşu kullanan öteki programın adı, bilinmiyorsa boş."""
        return ""

    def kaydol(self, atamalar):
        self.calisiyor = self._baslat()
        kayit = {e: duzelt(t) for e, t in atamalar.items() if isinstance(e, str) and isinstance(t, str) and (not t or _bilesen(t))}
        for eylem, tus in ({MIKROFON: self.varsayilan} | kayit).items():
            # Bağlanamayan tuş da kayıtlı kalır: öteki program kapanınca sonraki açılışta çalışır
            self.tuslar[eylem] = tus
            if self.calisiyor and tus:
                self._bagla(eylem, tus)
        return self.calisiyor

    def ata(self, eylem, tus):
        """(oldu mu, kullanıcıya söylenecek söz) döndürür."""
        tus = duzelt(tus)
        eski = self.tuslar.get(eylem, "")
        onceki = next((e for e, t in self.tuslar.items() if tus and t == tus and e != eylem), None)
        for e in (eylem, onceki):
            if e and self.tuslar.get(e):
                self._kaldir(e)
        if tus and not self._bagla(eylem, tus):
            sahip = self._sahibi(tus)
            for e, t in ((eylem, eski), (onceki, tus)):
                if e and t and not self._durdu:
                    self._bagla(e, t)
            return False, (f"{yazi(tus)} tuşunu {sahip} kullanıyor." if sahip else f"{yazi(tus)} tuşunu başka bir program kullanıyor.") \
                + " Başka bir tuş dene."
        if tus and self._durdu:
            self._birak(eylem)  # yalnızca boş olduğu sınandı, duraklama bitince bağlanır
        self.tuslar[eylem] = tus
        if not tus and eylem.startswith(SES):
            del self.tuslar[eylem]
        if onceki:
            self.tuslar[onceki] = ""
        self.degisti.emit()
        return True, f"{yazi(tus)} artık bunun tuşu. {eylem_adi(onceki)} tuşsuz kaldı." if onceki else ""

    def duraklat(self, dur):
        """Yeni tuş beklenirken eski kısayollar çalışmasın."""
        if dur == self._durdu:
            return
        self._durdu = dur
        for e, t in self.tuslar.items():
            if t:
                self._birak(e) if dur else self._bagla(e, t)

    def birak(self):
        for e, t in self.tuslar.items():
            if t:
                self._birak(e)
