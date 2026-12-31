"""Masaüstü kayıtları: oturum açılınca başlatma ve uygulama menüsü."""

import os
from pathlib import Path

GORSEL = Path(__file__).with_name("gorsel")


def _yol():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart" / "kulak.desktop"


def acik_mi(yol=None):
    return (yol or _yol()).is_file()


def ayarla(acik, yol=None):
    yol = yol or _yol()
    if not acik:
        yol.unlink(missing_ok=True)
        return
    _yaz(yol, " --gizli", "kulak" if os.environ.get("APPIMAGE") else GORSEL / "kulak.svg")


def _yaz(yol, secenek, simge):
    program = os.environ.get("APPIMAGE") or Path(__file__).resolve().parent.parent / "kulak-ac"
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text("[Desktop Entry]\nType=Application\nName=Kulak\nComment=Kulaklık ve mikrofon yönetimi\n"
                   f'Exec="{program}"{secenek}\nIcon={simge}\nCategories=AudioVideo;Audio;Mixer;Qt;\n'
                   "Keywords=ses;kulaklık;mikrofon;ekolayzer;\n")


def menuye_ekle(veri=None):
    """Kulak'ı ve simgesini kullanıcının uygulama menüsüne ekler."""
    veri = veri or Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    simge = veri / "icons" / "hicolor" / "scalable" / "apps" / "kulak.svg"
    simge.parent.mkdir(parents=True, exist_ok=True)
    simge.write_bytes((GORSEL / "kulak.svg").read_bytes())
    _yaz(veri / "applications" / "kulak.desktop", "", "kulak")
