# Kişisel Portföy Takip Uygulaması — Proje Planı

## 1. Amaç

Kullanıcının farklı platformlarda (aracı kurum, kripto borsası, TEFAS fonları vb.) tuttuğu
yatırımları tek bir masaüstü uygulamada, tek portföy görünümünde takip etmesini sağlamak.
Uygulama işlemleri **otomatik çekmez** — kullanıcı "TUPRAS 300 TL'den 10 adet aldım" gibi
işlemleri elle girer, uygulama bu işlemlerden portföyü hesaplar ve varlıkların **güncel
piyasa fiyatlarını** dış kaynaklardan çekip anlık değerlemeyi gösterir.

Kapsam dışı (şimdilik): Play Store / App Store yayını, çoklu kullanıcı, otomatik broker
entegrasyonu (API ile alım-satım senkronizasyonu). Sadece kişisel kullanım, GitHub'da
açık kaynak olarak paylaşılacak.

## 2. Teknoloji Seçimi

| Katman | Seçim | Gerekçe |
|---|---|---|
| Dil | Python 3.11+ | Kullanıcı tercihi; finans/veri kütüphaneleri zengin |
| GUI | **PySide6** (Qt for Python) | Native masaüstü görünümü, tablo/grafik widget'ları güçlü, otomatik yenileme (QTimer) için uygun. Alternatif: CustomTkinter (daha basit ama daha az yetenekli) |
| Veritabanı | **SQLite** (yerel, tek dosya) | Tek kullanıcı için bulut veritabanı gereksiz karmaşıklık katar. Dosya olarak yedeklenebilir, GitHub'a yayınlamaya uygun (kullanıcı verisi .gitignore ile hariç tutulur) |
| Paketleme | PyInstaller | Tek .exe olarak dağıtmak için (ileri aşama) |
| HTTP/veri çekme | `requests`, `yfinance`, `python-binance` | Aşağıda kaynak bazlı detay var |

Bulut veritabanı yerine SQLite öneriyorum çünkü: tek kullanıcı, internet bağımlılığı
yaratmıyor, kurulum gerektirmiyor. İleride "birden fazla cihazdan erişim" ihtiyacı
doğarsa Postgres + basit bir sync mekanizmasına geçilebilir.

## 3. Veri Kaynakları (varlık türüne göre)

Gerçek "tick-by-tick" anlık veri çoğu ücretsiz kaynakta mümkün değil; hedef **belirli
aralıklarla (örn. 15-60 saniye) otomatik yenilenen** near-real-time bir görünüm.

| Varlık | Kaynak (öneri) | Notlar / Riskler |
|---|---|---|
| BIST hisse senedi | `yfinance` (`.IS` uzantılı ticker, örn. `TUPRS.IS`) | Ücretsiz, resmi değil; bazen 15 dk gecikmeli olabilir. Alternatif: Investing.com scraping |
| Yatırım fonu (TEFAS) | `tefas-crawler` gibi topluluk kütüphaneleri veya TEFAS sitesinden scraping | TEFAS'ın resmi public API'si yok; veriler genelde **günlük** güncellenir (fonlar zaten gün içi fiyatlanmıyor), bu yüzden "anlık" beklentisi hisse/kripto kadar olmayacak |
| Kripto | Binance public API (`python-binance` veya doğrudan REST) | Gerçek anlamda anlık (websocket ile canlı akış mümkün), API key gerekmez (public endpoint'ler için) |
| USD/EUR kuru | `exchangerate.host`, TCMB kur servisi veya `yfinance` (`USDTRY=X`) | Ücretsiz seçenekler mevcut |
| Altın / Gümüş (alış-satış) | Bulunması en zor kısım — çoğu ücretsiz API sadece spot ons fiyatı verir, TL bazlı gram alış/satış (kapalıçarşı tipi) genelde ücretli servis veya scraping gerektirir | Bu maddeyi ayrı araştırmamız gerekiyor; ilk sürümde ons/USD bazlı gösterip TL'ye kur üzerinden çevirerek yaklaşık değer sunabiliriz |

### 3a. "İşlem Ekle" ekranında Sembol alanına ne yazılır?

Varlık Türü seçimine göre `Sembol` alanının beklediği format değişir (bkz.
`add_transaction_dialog.py` içindeki `SYMBOL_HINTS` — alanın placeholder'ında
da gösterilir):

| Varlık Türü | Sembol formatı | Örnek |
|---|---|---|
| Hisse Senedi (BIST) | yfinance ticker, sonunda `.IS` | `TUPRS.IS`, `THYAO.IS` |
| Kripto Para | Binance işlem çifti (genelde `...USDT`) | `BTCUSDT`, `ETHUSDT` |
| Döviz | yfinance FX ticker, sonunda `=X` | `USDTRY=X`, `EURTRY=X` |
| Yatırım Fonu (TEFAS) | TEFAS'ın 3 haneli fon kodu (harf/rakam karışık olabilir) | `TTE`, `AFA`, `TP2` |
| Altın (Gram) | Sabit, elle girilmez (alan salt-okunur, otomatik dolar) | `GA` |
| Gümüş (Gram) | Sabit, elle girilmez (alan salt-okunur, otomatik dolar) | `GAG` |

TEFAS fon kodu, fonun MKK/TEFAS tarafından atanmış kısa kodudur (fonu aldığınız
aracı kurumun uygulamasında veya tefas.gov.tr'de fon adının yanında görünür).
`fetch_fund_price` (`price_providers.py`) bu kodu doğrudan `tefas` kütüphanesine
`name=` parametresi olarak geçiyor; kod yanlışsa veya o gün için veri yoksa fiyat
`None` döner ve tabloda "—" gösterilir. Örnek: **TP2** fonu test edildi ve
`tefas` kütüphanesinden doğru şekilde fiyat çekiliyor.

> Not: Yukarıdaki kaynakların çoğu resmi olmayan/topluluk kaynaklı olduğu için zaman
> zaman kırılabilir. Mimaride "veri kaynağı sağlayıcısı" ayrı bir katman olarak
> tasarlanacak ki bir kaynak bozulduğunda sadece o modül değiştirilsin.

## 4. Veri Modeli (ilk taslak)

```
Asset (varlık tanımı)
  id, tür (hisse/fon/kripto/döviz/altın/gümüş), sembol, ad

Transaction (işlem — kullanıcının elle girdiği)
  id, asset_id, işlem_tipi (alış/satış), adet, birim_fiyat, tarih, not

Portfolio (hesaplanan durum — Transaction'lardan türetilir)
  asset_id, toplam_adet, ortalama_maliyet

PriceCache (dış kaynaktan çekilen güncel fiyatlar)
  asset_id/sembol, fiyat, alış, satış, çekilme_zamanı
```

Portföy tablosu her seferinde Transaction'lardan yeniden hesaplanabilir (basit ve
tutarlı); PriceCache ise dış API'lerden periyodik çekilip güncel değerleme için kullanılır.

## 5. Özellik Listesi ve Fazlar

### Faz 1 — MVP
- [x] SQLite şeması + temel CRUD (varlık, işlem ekle/sil)
- [x] Elle işlem girişi ekranı (örn. "TUPRAS, alış, 10 adet, 300 TL, tarih")
- [x] Portföy tablosu: varlık, adet, ortalama maliyet, güncel fiyat, güncel değer, kâr/zarar
- [x] Basit fiyat çekme: kripto (Binance) + BIST hisse (yfinance) + USD/EUR kuru
- [x] Otomatik yenileme (örn. her 30 saniyede bir)

### Faz 2
- [x] TEFAS fon fiyatları entegrasyonu (`tefas-crawler` ile, günlük veri)
- [x] Altın/gümüş fiyatları — GenelPara API (`api.genelpara.com/json/?list=altin`, key gerekmez,
      `GA`=gram altın, `GAG`=gram gümüş, TL alış/satış; portföy değerlemesinde alış fiyatı kullanılıyor)
- [x] Portföy özet grafiği (PySide6 QtCharts: dağılım pasta grafiği + günlük snapshot'lardan
      zaman içindeki değer çizgi grafiği; `portfolio_snapshots` tablosunda tutulur)
- [x] Basit filtreleme (varlık türüne göre), sıralama (tabloda sütun başlığına tıklayarak,
      sayısal sütunlar doğru sıralanır) ve arama (sembol/ad'a göre canlı metin araması)
- [x] Görsel yeniden tasarım — internetteki finansal dashboard'lara benzetildi:
      - Koyu tema (`portfolio_app/ui/theme.py`), üstte KPI kartları (Toplam Değer,
        Toplam Kâr/Zarar, Getiri %, Varlık Sayısı — `stat_card.py`)
      - Tabloda sayısal sütunlar sağa hizalı; Kâr/Zarar ve Kâr/Zarar % hücreleri
        satır bazında yeşil/kırmızı renkleniyor (önceden sadece KPI kartlarında vardı)
      - KPI kârı/zararı kartlarında ▲/▼ ok işareti
      - Dağılım grafiği donut (delikli pasta) stiline çevrildi
      - Zaman içindeki değer grafiği artık gradyanla dolgulu alan grafiği; dönem
        başlangıcına göre yükselişte yeşil, düşüşte kırmızı renkleniyor
      - Windows başlık çubuğu koyu temaya uyduruldu (DWM immersive dark mode,
        `main_window.py` içinde `_apply_dark_title_bar`)
      - **Not:** Bu çalışma sırasında `QAreaSeries` ile ilgili native bir çökme
        (access violation) bulundu ve düzeltildi — PySide6/Qt Charts, `QAreaSeries`'e
        verilen alt `QLineSeries`'i C++ tarafında sahiplenmiyor; Python referansı
        tutulmazsa GC nesneyi erken temizleyip sarkan işaretçiden çöküyordu.
        Çözüm: seri nesnesi `self._history_line` olarak instance'ta tutuluyor
        (`charts_panel.py`). İleride benzer chart/seri kodu yazılırken bu tuzağa
        dikkat edilmeli.
      - İkinci tur: tablodaki "Tür" sütunu artık pasta grafikle aynı sabit kategorik
        paletten renk alıyor (`ASSET_TYPE_COLORS`, `main_window.py`) — böylece
        Hisse/Kripto/Döviz/Fon/Altın/Gümüş her yerde aynı renkle tanınıyor.
      - Araç çubuğu butonları mantıksal gruplara ayrıldı (Portföy / işlem+yenile+
        dışa aktar / alarm / filtre-arama), aralarına ince dikey ayırıcılar
        (`_make_separator`) ve bazı butonlara (Yeni Portföy, Şimdi Yenile, CSV
        Dışa Aktar, Alarmlar) Qt standart ikonları eklendi; "İşlem Ekle" ve
        "Alarm Ekle" birincil eylem oldukları için "+" önekiyle vurgulandı.
      - Üçüncü tur: tablo boşken (hiç işlem eklenmemişken) artık boş bir tablo
        yerine ortalanmış bir "boş durum" ekranı gösteriliyor — uygulama ikonu,
        "Henüz işlem eklenmedi" başlığı, kısa açıklama ve doğrudan işlem ekleme
        diyaloğunu açan bir "+ İşlem Ekle" butonu (`_build_empty_state`,
        `QStackedWidget` ile tablo/boş-durum arasında geçiş yapılıyor).
      - Uygulamaya özel ikon eklendi: tema renkleriyle (ACCENT→GOOD gradyan)
        çizilmiş, yükselen çubuklu basit bir "portföy büyümesi" glifi
        (`portfolio_app/assets/icon.png` + `icon.ico`, Qt QPainter ile
        oluşturuldu — Pillow gibi ek bağımlılık gerekmedi). Yol çözümlemesi
        `portfolio_app/resources.py`'de (`sys.frozen` / `sys._MEIPASS` farkını
        gözetiyor, `db.py`'deki BASE_DIR mantığına benzer ama veritabanının
        aksine salt okunur bir kaynak olduğu için _MEIPASS'te kalması sorun
        değil). Pencere/görev çubuğu ikonu `main.py` (`app.setWindowIcon`) ve
        `main_window.py` (`self.setWindowIcon`) içinde ayarlanıyor.
        `PortfoyTakip.spec` de hem `.exe` dosya ikonu (`icon=[...]`) hem de
        çalışma zamanı kaynağı (`datas=[...]`) için güncellendi — **bundan
        sonra .exe'yi ham `pyinstaller ... main.py` komutuyla değil, mutlaka
        `pyinstaller PortfoyTakip.spec` ile yeniden derlemek gerekiyor**,
        aksi halde ikon ve datas ayarları sıfırlanır (bkz. Bölüm 6).
      - Bu iki eklenti gerçek `dist\PortfoyTakip.exe` yeniden derlenip
        (kilitli eski .exe süreci kapatılarak) çalıştırılarak da doğrulandı;
        hem dev modunda hem paketlenmiş .exe'de sorunsuz çalışıyor.
      - Dördüncü tur — silme seçenekleri:
        - **Portföy silme:** araç çubuğunda "Portföyü Sil" butonu (`db.delete_portfolio`
          — içindeki tüm varlık/işlem/alarm/snapshot kayıtlarını da siler). Son kalan
          portföy silinemez (uyarı gösterilir); portföy zaten en az bir tane olmak
          zorunda (`_ensure_default_portfolio`). Silinince otomatik olarak listedeki
          başka bir portföye geçiliyor.
        - **Varlık silme:** ana tablodaki bir satıra sağ tıklayınca çıkan menüden
          "Varlığı Sil" (`db.delete_asset` — o varlığın tüm işlemlerini/alarmlarını
          birlikte siler). Aynı menüde işlem geçmişi diyaloğunu açan kısayol da var.
        - **İşlem silme** aslında zaten mevcuttu (bir satıra çift tıkla → İşlem
          Geçmişi diyaloğu → satır seç → "Seçili İşlemi Sil"); keşfedilebilirliği
          artırmak için artık sağ tık menüsünden de aynı diyaloğa ulaşılabiliyor.
        - Üç akış da (varlık silme, portföy silme başarılı, portföy silme son-portföy
          engeli) `QMessageBox.question/warning` mock'lanarak headless PySide6
          testleriyle doğrulandı — gerçek fare tıklaması gerekmedi.
        - **Önemli:** bu özellikler eklendiğinde `.exe` yeniden derlenmemişti,
          bu yüzden kullanıcı `dist\PortfoyTakip.exe`'yi kullanıyorsa yeni
          butonları göremiyordu. Ders: kod değişikliğinden sonra .exe kullanan
          kullanıcıya haber verilecekse **mutlaka yeniden derleyip** haber ver.
      - Beşinci tur — kullanıcı geri bildirimiyle bulunan 3 ayrı sorun:
        1. **Kripto fiyatı TL yerine USDT gösteriliyordu:** Binance paritelerinin
           çoğu (`XRPUSDT`, `BTCUSDT`, ...) USDT bazlı fiyat döndürür, ama uygulama
           her yerde (KPI kartları, tablo, CSV) TL varsayıyor. `fetch_crypto_price`
           (`price_providers.py`) artık sembol `USDT` ile bitiyorsa fiyatı güncel
           USD/TRY kuruyla (`fetch_currency_price("USDTRY=X")`, 20 sn'lik basit
           önbellekle) çarpıp TL'ye çeviriyor. **Kritik takip notu:** bu düzeltme
           sadece *güncel* fiyatı etkiliyor — kullanıcının gerçek `dist\data\portfolio.db`
           dosyasındaki mevcut kripto işlemlerinin `Birim Fiyat` alanı incelendiğinde
           (BTCUSDT ort. maliyet 93047.95, ETHUSDT 2858.46, XRPUSDT 2.07) bunların
           ham USDT fiyatı gibi göründüğü tespit edildi (TL olsaydı çok daha yüksek
           olurdu). Yani geçmiş işlemler muhtemelen TL değil USDT fiyatıyla girilmiş;
           düzeltme sonrası bu işlemler için kâr/zarar yanlış (şişirilmiş) görünecektir
           — kullanıcının yeni eklenen "Düzenle" özelliğiyle bu işlemlerin birim
           fiyatını TL karşılığına güncellemesi gerekiyor. Otomatik düzeltilmedi
           (hangi tarihte hangi kurun geçerli olduğunu bilmeden veriye dokunmak riskli).
        2. **"Zaman İçinde Portföy Değeri" grafiği boş görünüyordu:** kök neden,
           Qt Charts'ın eksen aralığını seri verisinden otomatik çıkarması — tek
           snapshot varsa (uygulama yeni kullanılmaya başlandıysa) veya tüm değerler
           eşitse min==max olup aralık sıfır genişliğe düşüyor ve hiçbir şey
           çizilmiyordu. Çözüm: 2'den az snapshot varsa artık kafa karıştıran boş
           grafik yerine açıklayıcı bir "en az 2 günlük veri gerekiyor" mesajı
           gösteriliyor (`ChartsPanel.history_stack`, `MIN_HISTORY_POINTS`); 2+
           snapshot varsa Y ekseni artık her zaman elle hesaplanan payla
           (`axis_y.setRange(...)`) çiziliyor, otomatik aralığa güvenilmiyor.
        3. **Silme yetmez, düzenleme de gerekiyordu:**
           - İşlem düzenleme: `db.update_transaction` + yeni
             `ui/edit_transaction_dialog.py` (`EditTransactionDialog` — varlık/tür
             değiştirilemez, sadece tip/adet/fiyat/tarih/not). İşlem Geçmişi
             diyaloğunda "Düzenle" butonu ve satıra çift tıklama ile açılıyor.
           - Portföy adını değiştirme: `db.rename_portfolio` + araç çubuğunda
             "Adını Değiştir" butonu (`on_rename_portfolio`).
        4. Gerçek `dist\data\portfolio.db` salt-okunur incelenirken (yazma
           yapılmadı) kullanıcının "TP2" fonunu önce yanlışlıkla `stock` türüyle,
           `ETHUSDT`/`XRPUSDT`'yi de `stock` türüyle denediği, sonra doğru türle
           (`fund`/`crypto`) tekrar eklediği görüldü — aynı sembol artık iki farklı
           tür altında iki ayrı (biri fiyatsız/hatalı) varlık olarak duruyor. Yeni
           "Varlığı Sil" özelliğiyle bu yanlış-türdeki kayıtlar temizlenebilir.
        5. Tüm bu düzeltmeler `dist\PortfoyTakip.exe` yeniden derlenip test edildi.
      - Altıncı tur — TL/USD görüntüleme geçişi (kullanıcı isteği: "BTCUSDT
        girersem portföyde dolar olarak gözüksün, karışıklığı önlemek için
        TL/USD arası geçiş yapan bir buton olsun"):
        - Beşinci turda eklenen USDT→TL zorunlu çevrimi **geri alındı**:
          `fetch_crypto_price` artık Binance'ten geleni olduğu gibi (USDT
          paritesi için USD, TRY paritesi için TL) döner, çevrim yapmaz.
          Yeni `price_providers.asset_native_currency(symbol, asset_type)`
          bir varlığın fiyatının hangi para biriminde olduğunu ('TRY'/'USD')
          döner (crypto + `USDT/BUSD/FDUSD/USDC/USD` sonekli semboller → USD,
          `TRY` sonekli → TRY, diğer tüm türler → TRY). `get_usd_try_rate()`
          (eski `_get_usdtry_rate`) artık public ve UI katmanında kullanılıyor.
        - `main_window.py`'de araç çubuğuna bir **₺ TL / $ USD geçiş butonu**
          eklendi (`currency_toggle_button`, `on_toggle_currency`). Tıklanınca
          `self.display_currency` "TRY"/"USD" arasında değişir ve tablo+KPI
          kartları son çekilen fiyatlarla (`self.last_prices`,
          `self.last_usdtry_rate`) yeniden çizilir — ağa tekrar istek atmaz.
          `_convert_currency(amount, native, target, usdtry_rate)` her hücreyi
          (Ort. Maliyet, Güncel Fiyat, Güncel Değer, Kâr/Zarar) varlığın doğal
          biriminden seçili görüntüleme birimine çevirir; sütun başlıkları da
          seçili birimin sembolünü parantezle gösterecek şekilde güncellenir
          (`CURRENCY_COLUMNS`). Kâr/Zarar **%** sütunu kasıtlı olarak
          çevrilmiyor — oran olduğu için hangi para biriminde gösterilirse
          gösterilsin aynı kalır.
        - **Önemli:** pasta grafiği (dağılım) ve günlük snapshot (zaman içinde
          değer grafiği) TL/USD geçişinden bağımsız olarak **her zaman TL**
          bazlı hesaplanıyor (`MainWindow._prices_in_try`) — aksi halde USD
          bazlı kripto ile TL bazlı hisse/fon karışık toplanıp oranlar/toplam
          yanlış çıkardı. CSV dışa aktarma artık statik `COLUMNS` yerine
          tablonun o anki (para birimine göre değişen) başlık metnini yazıyor.
        - **Bilinen davranış değişikliği:** Fiyat alarmları (`price_alerts`),
          hedef fiyatı artık varlığın doğal para biriminde karşılaştırıyor
          (ör. BTCUSDT için USD). Beşinci turdan önce (zorunlu TL çevrimi
          varken) girilmiş USDT parite alarmları varsa hedef fiyat o zaman TL
          cinsinden girilmiş olabilir ve artık yanlış eşiği kontrol eder —
          otomatik göç edilmedi, gerekirse kullanıcı alarmı silip yeniden
          eklemeli.
        - Bu değişiklik ayrıca beşinci turda not edilen "eski kripto
          işlemlerinin ortalama maliyeti muhtemelen ham USDT fiyatıyla
          girilmiş" tutarsızlığını da çözüyor: artık hem güncel fiyat hem de
          kullanıcının girdiği birim fiyat aynı doğal para biriminde (USD)
          karşılaştırıldığı için kâr/zarar hesap tutarlılığı sağlanıyor.
        - Offscreen (`QT_QPA_PLATFORM=offscreen`) bir akıllı test ile TL↔USD
          geçişinin hem tablo hücrelerinde hem KPI kartlarında doğru
          hesaplandığı (ör. 95000 USD × 41.5 kur = 3.942.500 TL) doğrulandı;
          gerçek `.exe` henüz bu turla yeniden derlenmedi (bkz. Bölüm 6 —
          kod değişikliğinden sonra .exe kullanan kullanıcıya haber
          verilecekse yeniden derlenmeli).

### Faz 3 (ileride)
- [x] Çoklu portföy desteği (`portfolios` tablosu; eski tek-portföy veritabanları
      `assets`/`portfolio_snapshots` içine `portfolio_id` eklenerek ve mevcut veri
      "Varsayılan" portföye taşınarak otomatik göç ediyor — veri kaybı yok)
- [x] Excel/CSV dışa aktarma (aktif filtreye uyan görünür satırlar CSV olarak dışa aktarılıyor)
- [x] PyInstaller ile .exe paketleme — `pyinstaller --name PortfoyTakip --onefile --windowed --noconfirm main.py`
      (`PortfoyTakip.spec` kök dizinde; çıktı `dist\PortfoyTakip.exe`, build/dist .gitignore'da).
      Paketlenmiş halde veritabanı .exe'nin yanındaki `data\portfolio.db`'de tutulur (geçici
      PyInstaller klasöründe değil — aksi halde veri her kapanışta silinirdi, bu yüzden
      `db.py`'de `sys.frozen` kontrolü eklendi). Build gerçek .exe ile test edildi, çalışıyor.
- [ ] GitHub Releases üzerinden dağıtım — bunun için git init + remote + push/release
      gerekiyor, onay gerektiren bir adım; kullanıcı isteyince yapılacak.
- [x] Bildirim/alarm — `price_alerts` tablosu; hedef fiyata ulaşınca sistem tepsisi (varsa)
      veya durum satırında (bloke etmeyen) bildirim; Alarmlar ekranından yönetilebilir

## 6. Nasıl Çalıştırılır

**Geliştirme modunda (kaynak koddan):**
```
.\.venv\Scripts\python.exe main.py
```
Açılacak dosya `main.py` (proje kök dizininde) — bu, veritabanını hazırlar ve PySide6
penceresini başlatır. Bağımlılıklar zaten `.venv` içinde kurulu; sıfırdan kurmak
gerekirse: `.\.venv\Scripts\pip.exe install -r requirements.txt`.

**Paketlenmiş .exe ile (kurulum gerektirmez):**
```
dist\PortfoyTakip.exe
```
Bu, `main.py`'den PyInstaller ile üretilmiş tek dosyalık sürüm. Veritabanı
(`data\portfolio.db`) .exe ile aynı klasörde oluşur/saklanır. `dist\` klasörü
`.gitignore`'da olduğu için yeniden üretmek gerekirse **mutlaka `.spec` dosyası
üzerinden** derlenmeli (uygulama ikonu ve `portfolio_app/assets` içindeki kaynak
dosyalar sadece `.spec` içinde tanımlı — ham `pyinstaller ... main.py` komutu
bunları atlayıp varsayılan ikonla derler):
```
.\.venv\Scripts\pyinstaller.exe PortfoyTakip.spec --noconfirm
```

## 7. Açık Sorular / Kararlaştırılması Gerekenler

1. ~~Altın/gümüş TL alış-satış fiyatı için hangi kaynağı kullanacağız?~~ Çözüldü:
   GenelPara API (ücretsiz, key'siz, gram bazlı TL alış/satış veriyor).
2. BIST verisi için yfinance'in güncelliği/gecikmesi kabul edilebilir mi, yoksa alternatif
   bir kaynak mı denemeliyiz?
3. Yenileme sıklığı ne olmalı — her varlık türü için farklı bir aralık mantıklı olabilir
   (kripto: birkaç saniye, hisse: 30-60 sn, fon: günde bir).

## 8. Durum ve Sonraki Adım

Faz 1, Faz 2 ve Faz 3'ün tüm kod gerektiren maddeleri tamamlandı ve test edildi.
Geriye kalan tek madde **GitHub'da yayınlama** (repo oluşturma, `git init`, commit,
push, .exe'yi Release olarak ekleme) — bu, kullanıcı onayı gerektiren bir adım
olduğu için bekletiliyor; kullanıcı hazır olduğunda yapılacak.
