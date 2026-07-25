# Portföy Takip

Kişisel yatırımlarımı (BIST hisseleri, kripto, döviz, TEFAS fonları, altın/gümüş) tek
bir ekranda görmek için yazdığım masaüstü uygulama. Aracı kurumlar arası dağınık
portföyü elle takip etmekten sıkılınca çıktı ortaya.

Uygulama işlemleri otomatik çekmiyor — "TUPRAS'tan 300 TL'den 10 adet aldım" gibi
işlemleri elle giriyorsunuz, uygulama bunlardan portföyünüzü hesaplayıp güncel piyasa
fiyatlarıyla anlık değerleme gösteriyor.

![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![PySide6](https://img.shields.io/badge/GUI-PySide6-green)
![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey)

## Neler yapıyor

- Elle işlem girişi (alış/satış, adet, birim fiyat, tarih, not)
- Portföy tablosu: adet, ortalama maliyet, güncel fiyat, güncel değer, kâr/zarar
- Güncel fiyat çekme:
  - BIST hisseleri — `yfinance`
  - Kripto — Binance public API
  - Döviz kurları (USD/EUR)
  - TEFAS yatırım fonları
  - Gram altın/gümüş — GenelPara API
- Belirli aralıklarla otomatik yenileme
- Çoklu portföy desteği (örn. ayrı ayrı "Uzun Vadeli" / "Trade" portföyleri)
- Dağılım (donut) grafiği ve zaman içinde portföy değeri grafiği
- Varlık türüne göre filtreleme, sembol/ada göre arama, sütuna tıklayarak sıralama
- Fiyat alarmları (hedef fiyata ulaşınca bildirim)
- CSV dışa aktarma
- Koyu tema

Kapsam dışı: otomatik broker entegrasyonu (API ile alım-satım senkronizasyonu),
çoklu kullanıcı, mobil.

## Ekran görüntüsü

*(eklenecek)*

## Kurulum

Python 3.11+ gerekiyor.

```bash
git clone https://github.com/<kullanici-adi>/<repo-adi>.git
cd <repo-adi>
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Veritabanı (`data/portfolio.db`) ilk çalıştırmada otomatik oluşturulur, repoya dahil
değildir.

### Hazır .exe olarak çalıştırma

Kaynaktan kendi .exe'nizi üretmek isterseniz (PyInstaller ile paketlenmiş, kurulum
gerektirmeyen tek dosya):

```bash
pyinstaller PortfoyTakip.spec --noconfirm
```

Önemli: doğrudan `pyinstaller main.py` ile derlemeyin — uygulama ikonu ve gerekli
kaynak dosyalar sadece `.spec` dosyasında tanımlı, ham komut bunları atlar. Derlenen
dosya `dist\PortfoyTakip.exe` altında oluşur, veritabanını da yanındaki `data\` klasöründe
tutar.

## Teknoloji

| Katman | Seçim |
|---|---|
| Dil | Python 3.11+ |
| GUI | PySide6 (Qt for Python) |
| Veritabanı | SQLite (yerel, tek dosya) |
| Paketleme | PyInstaller |
| Fiyat kaynakları | yfinance, Binance public API, tefas-crawler, GenelPara API |

Neden SQLite: tek kullanıcı için bulut veritabanı gereksiz karmaşıklık katıyor,
internet bağımlılığı yaratmadan dosya olarak yedeklenebiliyor.

## Proje durumu

MVP ve sonraki iki faz (çoklu portföy, grafikler, alarm, CSV export, .exe paketleme)
tamamlandı. Yol haritasının ve tasarım kararlarının detayı için `PROJE_PLANI.md`
dosyasına bakabilirsiniz — geliştirme sürecinde çıkan sorunlar ve alınan kararlar
orada tutuluyor.

Bilinen sınırlamalar:
- Fiyat verileri resmi olmayan/topluluk kaynaklarından geliyor, bazen gecikmeli
  olabiliyor (özellikle TEFAS fonları günlük güncelleniyor).
- Altın/gümüş şu an sadece gram bazlı TL alış fiyatı üzerinden değerleniyor.

## Geliştirme notu

Bu proje büyük ölçüde [Claude Code](https://claude.com/claude-code) ile birlikte
geliştirildi — mimari kararlar ve kod incelemesi tarafımdan yapıldı, kod yazımının
önemli bir kısmında Claude Code'dan yararlandım.

## Lisans

Henüz bir lisans dosyası eklenmedi. Kişisel kullanım amacıyla açık kaynak olarak
paylaşılıyor.
