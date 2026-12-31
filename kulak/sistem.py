"""Çalıştığı işletim sistemine göre ses ve masaüstü katmanını seçer.

Arayüz iki sistemde de aynı komut listelerini üretir (denetim.py); her katman onları kendi diline çevirir.
"""

import sys

WINDOWS = sys.platform == "win32"

if WINDOWS:
    from .windows_masaustu import Kisayol, acik_mi, ayarla, ekranda_goster
    from .windows_ses import Izleyici, durum_al, uygula
else:
    from .baslangic import acik_mi, ayarla
    from .denetim import Izleyici, durum_al, uygula
    from .kisayol import Kisayol, ekranda_goster

FILTRE = not WINDOWS  # ekolayzer, efektler, gürültü engelleme, ses değiştirici ve ses paneli
UYGULAMA_TASIMA = not WINDOWS  # uygulamayı başka cihaza verme
MIKROFON_EN_COK = 100 if WINDOWS else 150
