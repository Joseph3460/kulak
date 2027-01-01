# Kullanım rehberi

- [Pencerenin düzeni](#pencerenin-düzeni)
- [Kulaklık](#kulaklık)
- [Mikrofon](#mikrofon)
- [Ses paneli](#ses-paneli)
- [Uygulama sesleri](#uygulama-sesleri)
- [Profiller](#profiller)
- [Tepsi simgesi ve kısayol](#tepsi-simgesi-ve-kısayol)
- [Discord ve benzeri uygulamalarla kullanım](#discord-ve-benzeri-uygulamalarla-kullanım)
- [Sorun giderme](#sorun-giderme)

## Pencerenin düzeni

Solda yeşil kenarlı kartlar kulaklık ve hoparlörler, sağda pembe kenarlı kartlar mikrofonlardır. Aralarında kablo çizimi olan iki kart aynı kulaklığın parçalarıdır. Cihaz takınca ya da çıkarınca kartlar kendiliğinden değişir.

Kabarık görünen her şeye basılabilir. Düz ve soluk görünenler o an kullanılamaz.

**Bunu kullan** düğmesi o cihazı varsayılan yapar; yeni açılan uygulamalar onu kullanır. Kullandığın cihazda **Kullanılıyor** yazar ve bütün ayarları görünür. Kullanmadıkların tek satırdır; **Bunu kullan** deyince ayarları açılır. Kapalıyken de ayarları saklanır.

## Kulaklık

| Ne | Nasıl |
|---|---|
| Ses | Üstteki sürgü. Yanındaki hoparlör düğmesi susturur, kırmızıysa ses kapalıdır. |
| Denge | Sesi sola ya da sağa kaydırır. **Ortala** eşitler. |
| Yön testi | **Sol tarafı dene** ve **Sağ tarafı dene** yalnızca o tarafta kısa bir ton çalar. |
| Ekolayzer | Anahtarı aç, listeden hazır ayar seç: Düz, Müzik, Güçlü bas, Oyun, Konuşma, Yumuşak tiz. |
| Elle ayar | **Bantlar** 10 sürgüyü açar. Soldakiler bas, sağdakiler tizdir. |

Ekolayzerde bir bandı yükseltince ses çatlamasın diye genel düzey biraz kısılır.

### Efektler

Karttaki **Efektler** düğmesi açılır pencereyi açar. Düğmedeki sayı, açık efekt sayısıdır.

![Efektler penceresi](goruntuler/efektler.png)

- **Otomatik ses dengeleme:** Kısık sesleri yükseltir, yüksek sesleri kısar.
- **Ses sınırlayıcı:** Ani patlamaları keser. Güç arttıkça izin verilen en yüksek ses düşer.
- **Bas güçlendirici:** Bası ekolayzerden daha dolgun duyurur.
- **Kulaklar arası geçiş:** Sol ve sağı hafifçe karıştırır, uzun dinlemede yormaz.

### Bluetooth kulaklıklar

Bluetooth'ta mikrofon yalnızca arama modunda çalışır ve bu modda müzik kalitesi düşer. Mikrofon kapalıysa kartta **Mikrofonu aç**, arama modundaysan **Müzik kalitesine dön** düğmesi çıkar. Arama modunda ses tek kanallı olabilir; o zaman denge, ekolayzer ve efektler görünmez.

## Mikrofon

| Ne | Nasıl |
|---|---|
| Ses | %150'ye kadar yükselir. Yanındaki düğme susturur. |
| Mikrofonu dene | Canlı seviye çubuğunu açar. Sarı ve kırmızı, sesin fazla yüksek olduğunu gösterir. |
| Kendimi dinle | Sesini kulaklıktan duyarsın. Ötme olmasın diye yalnızca kulaklık bağlıyken açılır. |
| Gürültü engelleme | Hafif, Normal, Güçlü. Konuşmanın başı ya da sonu kesilirse bir seviye düşür. |
| Ses değiştirici | Kendim, Kalın, İnce, Robot, Telsiz. Uygulamalara değişmiş ses gider. |

Kulak her açılışta kendi sesinle başlar. Hazır profil seçmek de kendi sesine döndürür.

**Efektler** penceresinde:

- **Konuşma dengeleme:** Fısıltı ile bağırma arasındaki farkı azaltır.
- **Yankı engelleme:** Hoparlörden çıkan sesin mikrofona girmesini keser. Kulaklıkta gerekmez.

## Ses paneli

![Ses paneli](goruntuler/ses-paneli.png)

1. Mikrofon kartında **Ses paneli**'ne bas.
2. Bir sese bas. Mikrofonunu kullanan uygulamadaki herkes duyar.
3. **Düzey** sesin yüksekliğini ayarlar, **Durdur** çalan sesi keser. **Bana da çal** açıksa sen de duyarsın.

**Kendi seslerin:** **Ses ekle…** ile mp3, wav, ogg, opus, flac, m4a, webm ya da mp4 dosyası seç. İlk 15 saniyesi alınır, asıl dosyana dokunulmaz. **Ses sil** açıkken eklediğin bir sese basınca onu siler.

**Ses bulmak:** **Freesound'da ses bul** düğmesi, serbestçe kullanılabilen (CC0) sesleri tarayıcıda açar. Beğendiğini indir, sonra **Ses ekle…** ile seç. İndirmek için ücretsiz üyelik gerekir.

## Uygulama sesleri

Pencerenin altında, solda ses çalan, sağda mikrofonunu kullanan uygulamalar listelenir. Her birinin sesi ve susturması ayrıdır. Birden çok cihaz varsa yanındaki listeden uygulamanın kullanacağı cihazı seçersin.

**Oyun/sohbet dengesi:** Sürgüyü sağa kaydırınca oyunlar, sola kaydırınca sohbet uygulamaları kısılır. Discord gibi bilinen sohbet uygulamaları kendiliğinden tanınır. Yanlış tanınanı yanındaki 🎮 / 💬 düğmesiyle değiştir. Kulak'ı kapatınca sesler eski düzeyine döner.

## Profiller

Üstteki listeden seçince uygulanır.

| Profil | Kulaklık | Mikrofon |
|---|---|---|
| Oyun | Oyun ekolayzeri | Gürültü engelleme Normal |
| Toplantı | Konuşma ekolayzeri | Gürültü engelleme Güçlü |
| Müzik | Müzik ekolayzeri | Gürültü engelleme kapalı |

Hazır profiller o an kullandığın cihazlara uygulanır; ses düzeyine ve açık efektlere dokunmaz.

**Şu anki ayarları kaydet** kendi profilini oluşturur. Seçili cihazları, ses düzeylerini, ekolayzeri, efektleri, gürültü engellemeyi ve ses değiştiriciyi hatırlar. Kendi profilini seçince **Profili sil** düğmesi çıkar.

## Tepsi simgesi ve kısayol

Pencereyi kapatınca Kulak tepside çalışmayı sürdürür. Simgeye tıklamak pencereyi açıp gizler, orta tuş mikrofonu susturur. Mikrofon kapalıyken simgede kırmızı ✕ görünür.

Sağ tık menüsü: Kulak'ı göster, Mikrofonu sustur, Kulaklığı sustur, Profil, Kısayollar, Oturum açılınca başlat, Kulak'ı kapat.

**`Meta+Shift+M`** her yerden mikrofonu susturur ya da açar (Meta, Windows tuşudur). Windows'ta ilk tuş `Ctrl+Shift+F9`'dur. Kısayol varsayılan mikrofonu ve o an bir uygulamanın dinlediği mikrofonları birlikte susturur.

### Tuş atama

Sağ üstteki **Kısayollar** düğmesi (ya da tepsi menüsündeki **Kısayollar…**) pencereyi açar. Mikrofonu susturma, kulaklığı susturma, her ses efekti ve "Çalan sesi durdur" için ayrı tuş verebilirsin.

![Kısayollar penceresi](goruntuler/kisayollar.png)

1. Satırdaki düğmeye bas, **Tuşlara bas…** yazar.
2. Klavyede yeni tuşlara bas; hemen kaydedilir. Vazgeçmek için Esc.
3. **✕** tuşu kaldırır.

- Yazı yazarken karışmasın diye harf ve rakamlar Ctrl, Alt ya da Windows tuşuyla birlikte atanır. F1-F12 tek başına olur, ama o zaman oyunda ve öteki programlarda o tuş çalışmaz.
- Tuşu başka bir program kullanıyorsa Kulak söyler ve eskisini korur. Kulak'ın kendi içinde kullanılan bir tuş yeni işe geçer.
- Ses efektinin tuşu, ses panelindeki son düzeyi ve "Bana da çal" seçimini kullanır.
- Kısayollar yalnızca Kulak açıkken çalışır; tepside durması yeterlidir. Linux'ta KDE Plasma gerekir.

## Discord ve benzeri uygulamalarla kullanım

Kulak sesi Discord'dan önce işler, bu yüzden ikisi birlikte çalışır. Aynı işi ikisine birden yaptırmamak yeterlidir (Discord'da **Ayarlar > Ses ve Görüntü**):

| Kulak'ta açıksa | Discord'da |
|---|---|
| Gürültü engelleme | Gürültü bastırmayı (Krisp) kapat |
| Ses değiştirici ya da ses paneli | Krisp'i ve yankı engellemeyi kapat; robot sesini ve müziği gürültü sanıp silebilirler |
| Yankı engelleme | Yankı engellemeyi kapat |
| Konuşma dengeleme | Otomatik kazanç kontrolünü kapat |

- **Giriş hassasiyeti:** Gürültü engellemeyi açınca sesin düzeyi değişebilir. Cümle başların kesiliyorsa Discord'daki hassasiyeti yeniden ayarla.
- **Azaltma:** Discord biri konuşunca öteki uygulamaları kısabilir. Oyun/sohbet dengesini kullanıyorsan bunu %0 yap.
- **Susturma:** Kulak'tan susturunca Discord'da açık görünürsün ama sesin gitmez. İkisinden biri kapalıysa duyulmazsın.

## Komut satırı

| Komut | Ne yapar |
|---|---|
| `./kulak-ac` | Açar. Zaten açıksa penceresini öne getirir. |
| `./kulak-ac --gizli` | Pencere göstermeden tepside başlatır. |
| `./kulak-ac --menuye-ekle` | Uygulama menüsüne ekler. |

Ayarlar `~/.config/kulak/ayarlar.json`, eklediğin sesler `~/.local/share/kulak/sesler/` içindedir.

## Sorun giderme

- **Yeni sürümü göremiyorum:** Pencereyi kapatmak yetmez. Tepsi simgesine sağ tıkla, **Kulak'ı kapat** de, sonra yeniden aç.
- **Gürültü engelleme soluk görünüyor:** `noise-suppression-for-voice` paketini kur ve Kulak'ı yeniden aç.
- **Ses değiştirici ve efektler soluk görünüyor:** `gcc` ve `rubberband` kurulu olmalı.
- **Ses paneli karşıya kesik gidiyor:** Uygulamanın kendi gürültü engellemesini kapat (Discord'da Krisp). O, müzik ve efektleri gürültü sanabilir.
- **Kablolu kulaklık ve ayrı mikrofon tek kulaklık gibi görünüyor:** Bilgisayar yalnızca girişleri görür, ikisini ayırt edemez.
