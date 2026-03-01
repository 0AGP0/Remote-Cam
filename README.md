# RemoteCam — Webcam ile Media Remote

Webcam ve el hareketleriyle medya kontrolü (oynat/durdur, ses, sessiz, ileri/geri, tam ekran).

## Özellikler

- **REMOTE mod:** Baş+parmak jestleri (işaret=oynat, orta=sessiz, yüzük/serçe=ses), swipe ile ileri/geri, V ile tam ekran
- **Clutch:** Sol el yumruk ~0,5 sn veya V işareti ~1,5 sn ile ACTIVE aç/kapa
- **Kontrol paneli:** Koyu tema, kamera önizleme, FPS, kısayol bilgisi
- **Sistem tepsisinde simge:** Görev çubuğu gizli simgelerde; tıklayınca kamera aç/kapa
- **Kısayollar:** `Ctrl+Alt+C` kamera aç/kapa, `Ctrl+Alt+K` ACTIVE aç/kapa

## Gereksinimler

- Windows 10/11
- Python 3.11+
- Webcam

## Kurulum

```bash
pip install -r requirements.txt
```

İlk çalıştırmada el modeli (~10 MB) indirilir veya `models/hand_landmarker.task` dosyasını projede kullanabilirsiniz.

## Çalıştırma

```bash
python -m app.main
```

UI olmadan (konsol):

```bash
python -m app.main --headless
```

## Proje yapısı

```
RemoteCam/
  app/
    main.py          # Giriş noktası
    core/            # Kamera, el takibi, jestler, aksiyonlar
    ui/              # PySide6 penceresi, sistem tepsisinde simge
  models/            # hand_landmarker.task (isteğe bağlı, ilk çalıştırmada indirilir)
  config.json        # Ayarlar (APPDATA/RemoteCam veya uygulama klasöründe oluşur)
```

## Lisans

Proje lisansına bakınız.
