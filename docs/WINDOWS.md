# Windows sürümü

Windows 10 ve 11 (64 bit) içindir. Özellikleri Linux sürümüyle aynıdır.

## Kurulum

1. [Releases](https://github.com/Joseph3460/kulak/releases) sayfasından `Kulak.exe` dosyasını indir, kalıcı bir klasöre koy ve çift tıkla. Kurulum yoktur, yanında başka dosya gerekmez. `Kulak-Windows.zip` aynı dosyanın sıkıştırılmışıdır.
2. Windows "Bilgisayarınız korundu" derse bunun nedeni dosyanın imzasız olmasıdır. **Ek bilgi > Yine de çalıştır** ile açılır.

Ses, denge, susturma, uygulama sesleri, oyun/sohbet dengesi ve kısayol bu hâliyle çalışır.

### Ekolayzer ve ses efektleri için: Equalizer APO

Windows, bir programın sese efekt katmasına kendiliğinden izin vermez. Ekolayzer, efektler, gürültü engelleme, ses değiştirici ve ses paneli için ücretsiz ve açık kaynaklı [Equalizer APO](https://sourceforge.net/projects/equalizerapo/) gerekir. Bir kez kurulur, sonrasını Kulak yönetir.

1. Kulak'ta kartın üstündeki **Nasıl kurarım?** düğmesine bas, siteden inen dosyayı çalıştır.
2. Açılan cihaz listesinde kulaklığını **Playback devices**, mikrofonunu **Capture devices** bölümünden işaretle.
3. Bilgisayarı yeniden başlat ve Kulak'ı aç.

Sonradan yeni bir kulaklık alırsan kartında **Nasıl açarım?** düğmesi çıkar.

## Linux'tan farkları

| Konu | Windows'ta |
|---|---|
| Mikrofonu susturma kısayolu | İlk tuş `Ctrl+Shift+F9`; **Kısayollar** düğmesinden değişir |
| Mikrofon sesi | En çok %100 |
| Pil seviyesi | Bluetooth kulaklık bilgisini Windows'a bildiriyorsa görünür |
| Uygulamayı başka cihaza verme | Bazı uygulamalar yeni cihaza ancak yeniden açılınca geçer |
| Ekolayzer ve filtreler | Equalizer APO gerekir |

## Sorun giderme

- **Filtreler açık ama ses değişmiyor:** Bilgisayarı yeniden başlat. Sürerse Başlat menüsünden **Equalizer APO Device Selector**'ı aç, cihazı seç, **Troubleshooting options** bölümünden başka bir kurulum biçimi dene.
- **Mikrofon denemesi açılmıyor:** Ayarlar > Gizlilik ve güvenlik > Mikrofon > **Masaüstü uygulamalarının mikrofonunuza erişmesine izin verin**.
- **Bazı programlarda etki yok:** Ses kartını doğrudan kullanan (ASIO ya da WASAPI özel kipi) programlar Equalizer APO'dan geçmez.
- **"Oturum açılınca başlat" çalışmıyor:** `Kulak.exe` taşındıysa seçeneği kapatıp yeniden aç.

## Kulak'ın değiştirdiği dosyalar

- Ayarların: `%APPDATA%\Kulak`. Ses paneline eklediğin sesler: `%LOCALAPPDATA%\Kulak`. Ses eklentisi: `C:\ProgramData\Kulak`.
- Equalizer APO'nun `config` klasörüne `kulak.txt` ekler ve `config.txt` dosyasının başına onu çağıran bir satır koyar. Kendi ayarların yerinde kalır. Equalizer APO'nun kurulumla gelen örnek ayarı sesi 6 dB kıstığı için kapatılır. Dosyanın önceki hâli `config-kulak-oncesi.txt` adıyla durur.
- Kaldırmak için `config.txt` içindeki `Include: kulak.txt` satırını, `Kulak.exe` dosyasını ve yukarıdaki klasörleri sil.

## Derleme

`main` dalına gönderilen her değişiklikte GitHub Actions derler ve sanal ses kartlı bir Windows'ta dener. Filtreler, gerçek Equalizer APO kurularak ses ölçümüyle denenir. Sonuç, Actions sayfasındaki çalışmanın altında `Kulak-Windows` adıyla bulunur.

Windows'ta elle derlemek için (Python 3.13, MinGW ve Git Bash):

```powershell
pip install -r windows/gereksinimler.txt pyinstaller
python windows/ikon.py kulak.ico
bash windows/vst/derle.sh kulak/kulak_vst.dll
pyinstaller --onefile --windowed --name Kulak --icon kulak.ico --paths . --add-data "kulak/gorsel;kulak/gorsel" --add-data "kulak/sesler;kulak/sesler" --add-data "kulak/kulak_vst.dll;kulak" windows/baslat.py
```

Derlemeden çalıştırmak için: `python windows/baslat.py`
