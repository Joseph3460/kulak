"""Açılır penceredeki efektlerin adları, açıklamaları ve başlangıç güçleri."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Efekt:
    baslik: str
    aciklama: str
    guc: int | None  # başlangıç gücü (%); None ise yalnızca açılıp kapanır


KULAKLIK = {
    "dengele": Efekt("Otomatik ses dengeleme", "Kısık sesleri yükseltir, yüksek sesleri kısar.", 60),
    "sinirla": Efekt("Ses sınırlayıcı", "Ani patlamaları keserek kulağını korur. Güç arttıkça tavan düşer.", 40),
    "bas": Efekt("Bas güçlendirici", "Bası ekolayzerden daha dolgun duyurur.", 40),
    "crossfeed": Efekt("Kulaklar arası geçiş", "Sol ve sağı hafifçe karıştırır, uzun dinlemede yormaz.", 50),
}
MIKROFON = {
    "kompresor": Efekt("Konuşma dengeleme", "Fısıltı ile bağırma arasındaki farkı azaltır (kompresör).", 50),
    "yanki": Efekt("Yankı engelleme", "Hoparlörden çıkan sesin mikrofona girmesini keser. Kulaklıkta gerekmez.", None),
}


def guc(efektler, ad):
    """Efektin gücü, 0 ile 1 arası. Kapalıysa 0."""
    acik, g = efektler.get(ad, (False, 0))
    return g / 100 if acik else 0.0


def acik_sayisi(efektler):
    return sum(1 for acik, _ in efektler.values() if acik)


def dogrula(efektler, tanimlar):
    if not isinstance(efektler, dict):
        raise ValueError("geçersiz efektler")
    for ad, (acik, g) in efektler.items():
        if ad not in tanimlar or not isinstance(acik, bool) or not isinstance(g, int) or not 1 <= g <= 100:
            raise ValueError(f"geçersiz efekt: {ad}")
