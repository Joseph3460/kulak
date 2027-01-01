<img src="kulak/gorsel/kulak.svg" width="96" alt="">

# Kulak

Linux ve Windows için kulaklık ve mikrofon yöneticisi. Kulaklığı ve mikrofonu ayrı ayrı algılar; mikrofonlu kulaklığın iki yarısını birbirine bağlı gösterir. Ses ayarları, ekolayzer, gürültü engelleme, ses değiştirici ve ses paneli tek pencerededir.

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
- Susturma ve her ses efekti için kendi seçtiğin klavye kısayolları
- Sistem tepsisi, oturum açılınca başlama

| Efektler | Ses paneli |
|---|---|
| ![Efektler penceresi](docs/goruntuler/efektler.png) | ![Ses paneli](docs/goruntuler/ses-paneli.png) |

## İndirme

[Releases](https://github.com/Joseph3460/kulak/releases) sayfasında, en üstteki sürümün **Assets** bölümünden:

| Dosya | Kime |
|---|---|
| `Kulak-x86_64.AppImage` | Linux, tek dosya |
| `Kulak-Linux.tar.gz` | Linux, aynı dosyanın sıkıştırılmışı; çalıştırma iznini korur |
| `Kulak.exe` | Windows 10 ve 11, tek dosya |
| `Kulak-Windows.zip` | Windows, aynı dosyanın sıkıştırılmışı |

"Source code" dosyalarını GitHub kendisi ekler; onlar program değil, kaynak koddur.

## Linux'ta kurulum

1. `Kulak-x86_64.AppImage` dosyasını kalıcı bir klasöre koy ve çalıştırma izni ver:

   ```sh
   chmod +x Kulak-x86_64.AppImage
   ```

2. Çift tıkla ya da `./Kulak-x86_64.AppImage` ile aç.
3. Uygulama menüsüne eklemek için: `./Kulak-x86_64.AppImage --menuye-ekle`

Gürültü engelleme ve efektler paketin içindedir. Sistemde şunlar olmalı; güncel masaüstü dağıtımlarında çoğu hazır gelir:

- PipeWire ve WirePlumber 0.5 ya da yenisi (Ubuntu 24.04 ve Linux Mint 22'de daha eski sürüm var; orada ekolayzer ve filtreler çalışmaz)
- `pactl`: yoksa Debian, Ubuntu ve Fedora'da `pulseaudio-utils`, Arch'ta `libpulse` paketi
- İsteğe bağlı: ses paneline kendi dosyalarını eklemek için `ffmpeg`

### Kaynak koddan çalıştırma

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

Özellikleri Linux sürümüyle aynıdır. Ekolayzer, efektler, gürültü engelleme, ses değiştirici ve ses paneli için ücretsiz Equalizer APO programı gerekir; Kulak kurulumda yol gösterir. Kurulum ve ayrıntılar: [docs/WINDOWS.md](docs/WINDOWS.md).

## Bilmen gerekenler

- Ekolayzer, efektler ve gürültü engelleme yalnızca Kulak açıkken çalışır. Pencereyi kapatınca tepside sürer.
- Mikrofon yalnızca sen bir deneme düğmesine bastığında ya da bir uygulama kullandığında açılır. Kulak ses kaydetmez ve internete veri göndermez.
- Linux'ta genel kısayol ve ekrandaki bildirimler KDE Plasma'ya özeldir.

## Geliştirme

```sh
python -m unittest
```

Tasarım ve dosya düzeni: [docs/TASARIM.md](docs/TASARIM.md). Ses panelindeki kayıtların kaynakları: [KAYNAKLAR.md](kulak/sesler/KAYNAKLAR.md).

## Lisans

Kulak, [GNU GPL 3.0](LICENSE) lisanslıdır: kullanabilir, değiştirebilir ve aynı lisansla paylaşabilirsin. Paketlerin içindeki kitaplıklar ve lisansları: [UCUNCU-TARAF.md](UCUNCU-TARAF.md).
