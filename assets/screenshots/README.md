# Ekran görüntüleri (assets/screenshots)

Landing sitesindeki telefon ve Windows görselleri şu an **CSS mockup**'larıyla
kurulmuştur (PNG ekran görüntüsü değildir). Mockup'lar gerçek iskelet ekranlarına
sadık replikalardır:

- Telefon: `android/.../ui/ZoinkApp.kt` — üstte maskot + `zoink.`, link alanı,
  Yapıştır + Analiz Et, Video/Ses/Altyazı/Kapak çipleri (Altyazı/Kapak pasif),
  Ana/Kuyruk/Geçmiş `NavigationBar`; boş kuyruk/geçmiş durumlarında maskot +
  "Henüz bir şey yok" metinleri kodla birebir aynıdır.
- Windows: `desktop/ui/index.html` — maskot, pasif bağlantı alanı,
  "Araçları kontrol et" butonu ve "Kurulu araçlar" satırları
  (pinler: yt-dlp `2026.12.12`, ffmpeg `N-129927-g09108af8f4`).

Neden CSS mockup: gerçek cihaz görüntüsü için `adb devices` kontrol edildi
(13 Aralık 2026) ve cihaz listesi boş döndü; bağlı telefon olmadan
`screencap` alınamadı. CSS mockup'lar bu yüzden tercih edildi (keskin ölçeklenir,
ekstra dosya ağırlığı getirmez).

Telefon bağlandığında gerçek görüntü alınmak istenirse:

```powershell
& "C:\Users\Pc\Desktop\scrcpy-win64-v5.0.1\adb.exe" devices
& "C:\Users\Pc\Desktop\scrcpy-win64-v5.0.1\adb.exe" exec-out screencap -p > assets/screenshots/android-ham.png
```

Görüntüyü <250 KB olacak şekilde küçültüp telefon mockup'ında kullanmadan önce
görsel olarak doğrulayın; o zamana kadar CSS mockup'lar aynen kalır.
