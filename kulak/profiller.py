"""Profiller: cihaz, ses, ekolayzer ve gürültü engelleme ayarlarını birlikte değiştirir."""

import copy
from dataclasses import dataclass, field, replace

from .denetim import ses_komutu, varsayilan_komutu
from .ekolayzer import HAZIR, EkAyar
from .gurultu import GurultuAyar

# Ad -> (ekolayzer ayarı, gürültü engelleme). O an kullanılan kulaklık ve mikrofona uygulanır.
HAZIR_PROFILLER = {
    "Oyun": ("Oyun", GurultuAyar(True, "Normal")),
    "Toplantı": ("Konuşma", GurultuAyar(True, "Güçlü")),
    "Müzik": ("Müzik", GurultuAyar(False, "Normal")),
}


@dataclass
class Profil:
    cikis: str | None = None
    giris: str | None = None
    sesler: dict = field(default_factory=dict)  # cihaz adı -> [ses, denge]
    ekolayzer: dict = field(default_factory=dict)
    gurultu: dict = field(default_factory=dict)


def _kullanilan(cihazlar):
    return next((c for c in cihazlar if c.varsayilan), None)


def yakala(durum, ekolayzer, gurultu):
    """Şu anki ayarların tamamını profile çevirir."""
    c, g = _kullanilan(durum.cikislar), _kullanilan(durum.girisler)
    return Profil(c and c.ad, g and g.ad,
                  {x.ad: [x.ses, x.denge or 0] for x in durum.cikislar + durum.girisler},
                  # Kapalı olanlar da yazılır ki profile dönünce sonradan açılanlar kapansın
                  copy.deepcopy({**{x.ad: EkAyar() for x in durum.cikislar if x.kanal_sayisi == 2}, **ekolayzer}),
                  copy.deepcopy({**{x.ad: GurultuAyar() for x in durum.girisler}, **gurultu}))


def hazir_profil(ad, durum, ekolayzer=None, gurultuler=None):
    """Açılır pencerede seçilen efektler korunur."""
    eq, gurultu = HAZIR_PROFILLER[ad]
    c, g = _kullanilan(durum.cikislar), _kullanilan(durum.girisler)
    p = Profil()
    if c and c.kanal_sayisi == 2:
        onceki = (ekolayzer or {}).get(c.ad, EkAyar())
        p.ekolayzer[c.ad] = EkAyar(True, eq, list(HAZIR[eq]), copy.deepcopy(onceki.efektler))
    if g:
        onceki = (gurultuler or {}).get(g.ad, GurultuAyar())
        p.gurultu[g.ad] = replace(gurultu, efektler=copy.deepcopy(onceki.efektler), panel=onceki.panel)
    return p


def komutlar(profil: Profil, durum):
    """Profilin ses sistemine gidecek komutları. Takılı olmayan cihazlar atlanır."""
    sonuc = []
    for c in durum.cikislar + durum.girisler:
        if c.ad in profil.sesler:
            sonuc.append(ses_komutu(c, *profil.sesler[c.ad]))
        if c.ad == (profil.cikis if c.cikis else profil.giris):
            sonuc.append(varsayilan_komutu(c))
    return sonuc
