# Kulak: tasarım ve plan

**Amaç:** Kulaklık ve mikrofon yönetimini tek, sade bir pencerede birleştirmek.
Kulaklık ve mikrofonu ayrı algılar; mikrofonlu kulaklığı birbirine bağlı iki kart olarak gösterir.

## Yaklaşım
Seçilen: Python + PySide6; ses işini PipeWire yapar, uygulama onu `pactl` ile yönetir.
Elenenler: C++/Qt (geliştirmesi yavaş), Electron (ağır, sese dolaylı erişim).

## Yapılanlar
1. Algılama: kablolu, USB, Bluetooth; takıp çıkarınca kendiliğinden güncelleme.
2. Kontrol: ses, denge, susturma, varsayılan cihaz, sol/sağ testi, canlı mikrofon seviyesi, kendini dinleme.

3. Uygulama sesleri: ses, susturma, cihaz seçimi; mikrofonu kullanan uygulamaların listesi.

4a. Ekolayzer: cihaz başına 10 bant, 6 hazır ayar; PipeWire akıllı filtresi olarak çalışır, Kulak kapanınca devreden çıkar.
4b. Gürültü engelleme: mikrofon başına RNNoise, üç seviye (Hafif, Normal, Güçlü).
4c. Profiller: Oyun, Toplantı, Müzik ve kullanıcının kaydettikleri. Hazır profiller ses düzeyine dokunmaz.
5. Tepsi simgesi (pencere kapanınca arka planda sürer; mikrofonu ve kulaklığı susturma), Meta+Shift+M ile mikrofon susturma, pil seviyesi,
   isteğe bağlı oturum açılışında başlatma.
6. Ses değiştirici: Kalın, İnce, Robot, Telsiz. Kendi C eklentimiz (`eklenti.c`, Rubber Band kullanır) ilk
   açılışta derlenir. Kulak her açılışta kullanıcının kendi sesiyle başlar.
7. Görünüm: `tema.py`; basılabilen her şey tuş gibi görünür, basılamayan düzdür; koyu ve açık tema.
8. Efektler (kartlardaki "Efektler" penceresi). Kulaklık: ses dengeleme, sınırlayıcı, bas, crossfeed. Mikrofon:
   kompresör, yankı engelleme (PipeWire echo-cancel, varsayılan çıkışı dinler).
9. Ses paneli: 6 hazır ses (3 CC0 kayıt, 3 üretilmiş) ve kullanıcının dosyaları; paylaşılan bellek dosyasından mikrofona karışır.
10. Oyun/sohbet dengesi: uygulamalar adına göre ayrılır, 🎮/💬 düğmesiyle değişir. Çıkışta sesler geri alınır.

Kapsam dışı: markaya özel ayarlar (RGB ışık vb.).

## Dosyalar
- `cozumleyici.py`: pactl JSON'unu cihaz modeline çevirir (saf fonksiyonlar)
- `denetim.py`: pactl komutları ve değişiklik izleme
- `sinama.py`: sol/sağ test sesi ve mikrofon seviyesi hesabı
- `filtre.py`: filtre süreçlerinin ortak yönetimi
- `ekolayzer.py`, `gurultu.py`: iki filtrenin ayarları ve yapılandırması
- `profiller.py`: ayarları birlikte yakalama ve uygulama
- `ayarlar.py`: ~/.config/kulak/ayarlar.json
- `eklenti.c`, `eklenti.py`: kendi LADSPA eklentilerimiz ve derlenmesi
- `efektler.py`, `ses_degistirici.py`: efekt ve ses tanımları
- `panel.py`, `panel_sesleri.py`, `sohbet.py`: ses paneli ve oyun/sohbet dengesi
- `acilir.py`, `parcalar.py`: açılır pencereler ve ortak arayüz parçaları
- `tepsi.py`, `kisayol.py`, `pil.py`, `baslangic.py`: masaüstüyle bağlantılar (KDE kısayol servisi, UPower, autostart)
- `arayuz.py`: pencere, cihaz kartları ve uygulama listeleri

## Kurallar
- Mikrofon yalnızca kullanıcı test ya da dinleme düğmesine basınca açılır; ses kaydedilmez.
- "Kendimi dinle" yalnızca kulaklık bağlıyken çalışır (hoparlörde ötme olur).
- Kulaklık sesi en fazla %100, mikrofon %150.
- Kablolu girişte sistem yalnızca jakı görür: ayrı takılan kulaklık ve mikrofon da çift görünür.

## Dikkat edilecek durumlar (testleri var)
- Bluetooth kulaklık müzik modundayken mikrofon düğümü olmayabilir → etkinleştirme önerilir.
- Kulaklık takılı değilken sistemde kalan mikrofon kaydı gösterilmez.
- `pactl`in kendi istemci olayları yenilemeyi sonsuz döngüye sokmamalı.
- Tek kanallı cihazda denge yoktur.
- Kullanıcının KDE'de verdiği özel cihaz adı korunur.

## Kısayollar

- `tuslar.py` tuş çözme ve atama kurallarını tutar, işletim sistemini bilmez. `kisayol.py` tuşları KDE'ye, `windows_masaustu.py` Windows'a bağlar.
- KDE aynı tuşu iki programa vermeyi engellemez; bu yüzden atamadan önce sahibi sorulur. KDE ayarlarından değiştirilen tuş Kulak'a da yansır.
- Ses efektlerinden birinin tuşu varsa mikrofon filtresi önceden açılır, ilk basışta ses kaçmaz.

## Windows sürümü

- `sistem.py` işletim sistemine göre katmanı seçer. Arayüz iki sistemde de aynı komut listelerini üretir (`set-sink-volume` gibi); `windows_ses.py` onları Core Audio çağrılarına çevirir.
- `windows_model.py` cihaz türü ve eşleme kararlarını verir. Windows'a bağlı değildir, testleri her sistemde çalışır.
- Aynı fiziksel aygıtın çıkışı ve mikrofonu, Windows'un kap kimliğiyle (ContainerId) eşlenir.
- Filtreler Equalizer APO'nun içinde, kendi VST2 eklentimizle çalışır (`windows/vst/kulak_vst.c`). Efekt kodu Linux'takiyle aynıdır (`eklenti.c` içine gömülür); gürültü engelleme rnnoise, yankı engelleme SpeexDSP iledir.
- `windows_filtre.py` her cihaza bir yuva verir ve ayarları paylaşılan `alan.bin` dosyasına yazar. Eklenti canlı okur, böylece ayar değişince ses kesilmez. Düzen `alan.h` ile aynı olmalıdır.
- Kulak saniyede bir o anki saati yazar. 5 saniye yazmazsa eklenti sesi olduğu gibi geçirir; Kulak çökünce robot sesi kalmaz.
- `windows/deneme/` yalnızca GitHub'daki deneme makinesi içindir. `tests/test_apo.py` orada gerçek Equalizer APO ile ölçer.
- Test sesi, mikrofon denemesi ve dinleme `qt_ses.py` içindedir (Qt Multimedia).

## AppImage

- `linux/appimage.sh` Ubuntu 22.04'te üretir; eski glibc sayesinde daha yeni dağıtımlarda da çalışır. Rubber Band eklentinin içine gömülür, rnnoise ve libatomic yanına konur.
- PipeWire süreçleri paketin dışında çalıştığı için eklentiler ilk açılışta `~/.local/share/kulak/` içine kopyalanır.
- `paket.py`, `pactl` gibi sistem araçlarının paketin kitaplıklarını görmesini engeller.
- `linux/dene.sh` paketi Arch, Fedora, Debian ve Ubuntu'da gerçek PipeWire ile dener.
