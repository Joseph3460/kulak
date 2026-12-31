# Windows sürümü

Temel sürümdür. Windows 10 ve 11 içindir, ek program istemez.

## Neler var

| Özellik | Windows'ta |
|---|---|
| Kulaklığı ve mikrofonu ayrı algılama, mikrofonlu kulaklığı eşleme | Var |
| Ses, denge, susturma, varsayılan cihaz | Var; mikrofon sesi en çok %100 |
| Yön testi, mikrofon denemesi, kendini dinleme | Var |
| Uygulama sesleri, oyun/sohbet dengesi | Var |
| Kendi profillerin | Var; cihazı ve sesleri hatırlar |
| Tepsi simgesi, oturum açılınca başlatma | Var |
| Mikrofonu susturma kısayolu | `Ctrl+Shift+F9` (şimdilik değiştirilemez) |
| Uygulamayı başka cihaza verme | Yok; Windows Ayarlar > Sistem > Ses > Ses düzeyi karıştırıcısı |
| Ekolayzer, efektler, gürültü engelleme, ses değiştirici, ses paneli | Henüz yok |
| Pil seviyesi | Henüz yok |

Olmayan özellikler pencerede görünmez.

## Kullanım

1. [Releases](https://github.com/Joseph3460/kulak/releases) sayfasından `Kulak.exe` dosyasını indir, kalıcı bir klasöre koy ve çift tıkla. Kurulum yoktur. Yanında başka dosya gerekmez; `Kulak-Windows.zip` aynı dosyanın sıkıştırılmışıdır.
2. Windows "Bilgisayarınız korundu" derse bunun nedeni dosyanın imzasız olmasıdır. **Ek bilgi > Yine de çalıştır** ile açılır.
3. Mikrofon denemesi açılmazsa: Ayarlar > Gizlilik ve güvenlik > Mikrofon > **Masaüstü uygulamalarının mikrofonunuza erişmesine izin verin**.

"Oturum açılınca başlat" seçiliyken `Kulak.exe` dosyasını taşırsan seçeneği kapatıp yeniden aç.

Ayarlar `%APPDATA%\Kulak\ayarlar.json` içindedir.

## Derleme

`main` ya da `windows` dalına gönderilen her değişiklikte GitHub Actions derler ve sanal ses kartlı bir Windows'ta dener. Sonuç, Actions sayfasındaki çalışmanın altında `Kulak-Windows` adıyla bulunur.

Windows'ta elle derlemek için (Python 3.13):

```powershell
pip install -r windows/gereksinimler.txt pyinstaller
python windows/ikon.py kulak.ico
pyinstaller --onefile --windowed --name Kulak --icon kulak.ico --paths . --add-data "kulak/gorsel;kulak/gorsel" windows/baslat.py
```

Derlemeden çalıştırmak için: `python windows/baslat.py`
