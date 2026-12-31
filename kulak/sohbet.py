"""Oyun/sohbet dengesi: tek sürgüyle oyunu kısıp konuşmayı ya da konuşmayı kısıp oyunu öne çıkarır."""

import re

_SOHBET = re.compile(r"discord|vesktop|webcord|teamspeak|mumble|telegram|zoom|teams|skype|slack|signal|element"
                     r"|whatsapp|webrtc", re.I)


class SohbetDengesi:
    def __init__(self, secim=None):
        self.deger = 0  # -100 yalnız oyun, 100 yalnız sohbet
        self.secim = dict(secim or {})  # uygulama adı -> sohbet mi (kullanıcının seçimi)
        self._taban = {}  # denge ortadayken olması gereken ses

    def sohbet_mi(self, u):
        return self.secim.get(u.etiket, bool(_SOHBET.search(f"{u.etiket} {u.simge}")))

    def _carpan(self, u):
        return 1 - max(0, -self.deger if self.sohbet_mi(u) else self.deger) / 100

    def _sesler(self, uygulamalar):
        return [(u, round(self._taban[u.anahtar] * self._carpan(u))) for u in uygulamalar]

    def ayarla(self, deger, uygulamalar):
        """Yeni dengeyi uygular, (uygulama, ses) listesi döndürür."""
        if self.deger == 0:
            self._taban = {}
        for u in uygulamalar:
            self._taban.setdefault(u.anahtar, u.ses)
        self.deger = deger
        return self._sesler(uygulamalar)

    def yeniler(self, uygulamalar):
        """Denge ortada değilken yeni açılan uygulamalar."""
        yeni = [u for u in uygulamalar if u.anahtar not in self._taban] if self.deger else []
        for u in yeni:
            self._taban[u.anahtar] = u.ses
        return self._sesler(yeni)

    def elle(self, u, ses):
        """Kullanıcı uygulamanın kendi sürgüsünü oynattı."""
        if self.deger and self._carpan(u) > 0:
            self._taban[u.anahtar] = min(100, round(ses / self._carpan(u)))

    def sec(self, u, sohbet, uygulamalar):
        self.secim[u.etiket] = sohbet
        return self.ayarla(self.deger, uygulamalar) if self.deger else []
