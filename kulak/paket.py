"""Tek dosyalık pakete (AppImage) özgü ayarlar."""

import os


def ortami_duzelt():
    """Paket kendi kitaplıklarını bu değişkenlerle bulur; pactl gibi sistem araçları onları görürse bozulur."""
    eski = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
    os.environ.pop("LD_LIBRARY_PATH", None)
    if eski:
        os.environ["LD_LIBRARY_PATH"] = eski
    os.environ.pop("GIO_MODULE_DIR", None)
