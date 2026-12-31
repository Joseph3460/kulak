"""Mikrofon için ses değiştirici sesleri. İşlem eklenti.c içinde yapılır."""

KENDI = "Kendi sesim"

# Ad -> (perde: yarım ses, robot, telsiz)
SESLER = {
    "Kalın": (-5, 0, 0),
    "İnce": (7, 0, 0),
    "Robot": (0, 1, 0),
    "Telsiz": (0, 0, 1),
}
