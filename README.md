<img src="kulak/gorsel/kulak.svg" width="96" alt="">

# Kulak

Linux için kulaklık ve mikrofon yöneticisi. Kulaklığı ve mikrofonu ayrı ayrı algılar; mikrofonlu kulaklığın iki yarısını birbirine bağlı gösterir. Ses ayarları, ekolayzer, gürültü engelleme, ses değiştirici ve ses paneli tek pencerededir.

![Kulak penceresi](docs/goruntuler/ana-pencere.png)

**[Kullanım rehberi](docs/REHBER.md):** bütün özellikler ve nasıl kullanıldıkları.

## Özellikler

**Kulaklık ve hoparlör**
- Kablolu, USB ve Bluetooth cihazları takınca kendiliğinden gösterir
- Ses, sol/sağ dengesi, susturma, varsayılan cihaz seçimi, sol/sağ testi
- 10 bantlı ekolayzer ve 6 hazır ayar; her cihazın ayarı ayrı saklanır
- Efektler: otomatik ses dengeleme, ses sınırlayıcı, bas güçlendirici, kulaklar arası geçiş (crossfeed)
- Bluetooth kulaklıkların pil seviyesi

**Mikrofon**
- Ses, susturma, canlı seviye göstergesi, kendini dinleme
- Üç seviyeli gürültü engelleme
- Ses değiştirici: Kalın, İnce, Robot, Telsiz
- Efektler: konuşma dengeleme (kompresör), yankı engelleme
- Ses paneli: görüşmeye alkış, korna gibi sesler ya da kendi ses dosyaların

**Uygulamalar ve kolaylıklar**
- Her uygulamanın sesi ve kullandığı cihaz ayrı ayarlanır
- Oyun/sohbet dengesi: tek sürgüyle oyunu kısıp Discord'u öne çıkarma
- Mikrofonunu o an hangi uygulamaların kullandığını gösterir
- Oyun, Toplantı, Müzik profilleri ve kendi profillerin
- Sistem tepsisi, `Meta+Shift+M` ile mikrofonu susturma, oturum açılınca başlama

| Efektler | Ses paneli |
|---|---|
| ![Efektler penceresi](docs/goruntuler/efektler.png) | ![Ses paneli](docs/goruntuler/ses-paneli.png) |

## Kurulum

PipeWire kullanan bir Linux gerekir. CachyOS (Arch tabanlı) ve KDE Plasma 6 üzerinde geliştirildi; başka dağıtımlarda denenmedi.

1. Gerekenleri kur (Arch ve türevleri):

   ```sh
   sudo pacman -S --needed python pyside6 qt6-svg python-gobject pipewire-audio pipewire-pulse libpulse wireplumber gcc rubberband upower
   ```

2. İsteğe bağlı olanlar: gürültü engelleme ve ses paneline dosya ekleme için.

   ```sh
   sudo pacman -S --needed noise-suppression-for-voice ffmpeg
   ```

3. Bu klasörde çalıştır:

   ```sh
   ./kulak-ac
   ```

4. Uygulama menüsüne eklemek için:

   ```sh
   ./kulak-ac --menuye-ekle
   ```

İlk açılışta ses efektleri bilgisayarında derlenir; bu birkaç saniye sürebilir.

## Windows

Windows 10 ve 11 için temel sürüm vardır: cihazlar, uygulama sesleri, oyun/sohbet dengesi, tepsi ve kısayol. Ekolayzer, efektler ve ses paneli şimdilik yalnızca Linux'tadır. İndirme: [Releases](https://github.com/Joseph3460/kulak/releases). Kurulum ve ayrıntılar: [docs/WINDOWS.md](docs/WINDOWS.md).

## Bilmen gerekenler

- Ekolayzer, efektler ve gürültü engelleme yalnızca Kulak açıkken çalışır. Pencereyi kapatınca tepside sürer.
- Mikrofon yalnızca sen bir deneme düğmesine bastığında ya da bir uygulama kullandığında açılır. Kulak ses kaydetmez ve internete veri göndermez.
- Genel kısayol ve ekrandaki bildirimler KDE Plasma'ya özeldir.

## Geliştirme

```sh
python -m unittest
```

Tasarım ve dosya düzeni: [docs/TASARIM.md](docs/TASARIM.md). Ses panelindeki kayıtların kaynakları: [KAYNAKLAR.md](kulak/sesler/KAYNAKLAR.md).
