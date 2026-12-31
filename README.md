# Kulak

Kulaklık ve mikrofonu tek pencereden yönetir. Mikrofonlu kulaklığın iki yarısını ayrı ayrı gösterir.

- **Çalıştır:** `./kulak-ac`
- **Uygulama menüsüne ekle:** `./kulak-ac --menuye-ekle`
- **Pencere açmadan başlat:** `./kulak-ac --gizli`
- **Mikrofonu sustur:** `Meta+Shift+M` (KDE Sistem Ayarları > Kısayollar > Kulak bölümünden değişir)
- **Test et:** `python -m unittest`
- **Gerekenler:** PipeWire (`pactl`, `parec`, `paplay`, `pw-loopback`) ve PySide6
- **Kısayol ve pil için:** KDE Plasma, UPower ve python-gobject
- **Ses değiştirici ve efektler için:** gcc ve rubberband
- **Ses paneline dosya eklemek için:** ffmpeg
- **İsteğe bağlı:** `noise-suppression-for-voice` (gürültü engelleme için)

Tasarım: [docs/TASARIM.md](docs/TASARIM.md)
