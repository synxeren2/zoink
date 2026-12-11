# QA Kontrol Listesi (Manuel Test)

Otomatik kontrol için: `python tests/check_site.py` (proje kökünden çalıştırın).

## Bağlantı ve Sonuç Kartı

- [ ] Geçerli YouTube linki (`watch`) ile indirme çalışıyor
- [ ] `youtu.be` kısaltılmış linki ile indirme çalışıyor
- [ ] Shorts linki ile indirme çalışıyor
- [ ] Geçersiz linkte anlaşılır hata mesajı gösteriliyor
- [ ] Yapıştır butonu panodaki linki kutuya dolduruyor
- [ ] Sonuç kartında videonun küçük resmi (thumbnail) görünüyor
- [ ] Sonuç kartında video başlığı ve kanal adı doğru görünüyor

## Format ve İndirme

- [ ] Format seçimi (video/ses) yapılabiliyor
- [ ] Seçilen kalite/format, indirme bağlantısına yansıyor
- [ ] İndir butonu dosyayı başlatıyor; yükleniyor göstergesi çalışıyor

## Ayarlar ve Geçmiş

- [ ] Ayarlar modalı açılıyor/kapanıyor (kalite, ses formatı, dosya adı)
- [ ] Ayarlar kaydediliyor ve sonraki indirmelerde kullanılıyor
- [ ] İndirme sonrası geçmişe öğe ekleniyor
- [ ] Geçmiş temizleme tüm öğeleri siliyor

## Görünüm

- [ ] Mobil görünüm düzgün (DevTools cihaz simülasyonu: 375px vb.)
- [ ] Karanlık temada metin/buton kontrastı okunaklı

## Backend

- [ ] Backend çalışıyorsa `/api/health` yanıt veriyor
