"""Çalıştığı işletim sistemine göre ses ve masaüstü katmanını seçer.

Arayüz iki sistemde de aynı komut listelerini üretir (denetim.py); her katman onları kendi diline çevirir.
"""

import sys

WINDOWS = sys.platform == "win32"

if WINDOWS:
    from . import windows_filtre as _wf
    from .windows_masaustu import Kisayol, acik_mi, ayarla, ekranda_goster
    from .windows_pil import piller
    from .windows_ses import Izleyici, durum_al, uygula

    _baglanti = _wf.Baglanti()
    filtre_hazir_mi, filtre_hazirla, filtre_sorunu = lambda: _baglanti.hazir, _baglanti.hazirla, _baglanti.sorun
    cihaz_secici_ac = _baglanti.apo.cihaz_secici

    def filtre_yoneticileri(_baslat):
        return _wf.WindowsFiltre(_baglanti, True), _wf.WindowsFiltre(_baglanti, False)

    def panel_ac(_ad):
        return _baglanti.panel
else:
    import os
    import tempfile

    from .baslangic import acik_mi, ayarla
    from .denetim import Izleyici, durum_al, uygula
    from .eklenti import hazir_mi as filtre_hazir_mi, hazirla as filtre_hazirla
    from .kisayol import Kisayol, ekranda_goster
    from .pil import piller

    def filtre_sorunu(_cihaz):
        return ""

    def cihaz_secici_ac():
        return False

    def filtre_yoneticileri(baslat):
        from .ekolayzer import Ekolayzer
        from .gurultu import Gurultu
        return Ekolayzer(baslat), Gurultu(baslat)

    def panel_ac(ad):
        from .panel import Panel
        p = Panel(f"{os.environ.get('XDG_RUNTIME_DIR') or tempfile.gettempdir()}/{ad}")
        os.environ["KULAK_PANEL"] = str(p.yol)
        return p

MIKROFON_EN_COK = 100 if WINDOWS else 150
