# RemoteCam — Exe nasıl yapılır?

## Gereksinimler

- Python 3.11+ ve proje bağımlılıkları yüklü: `pip install -r requirements.txt`
- İlk seferde PyInstaller da gerekir (requirements’ta var): `pip install pyinstaller`

## Tek komutla exe

Proje klasöründe (RemoteCam’in içinde):

```bat
build_exe.bat
```

Veya elle:

```bat
python -m PyInstaller --noconfirm RemoteCam.spec
```

## Çıktı

- **dist\RemoteCam.exe** — Tek dosya, çift tıklayarak çalıştırılır.
- Config ve model dosyası ilk çalıştırmada **%APPDATA%\RemoteCam** altında oluşturulur (exe ile aynı davranış).

## Not

- Exe’yi başka bilgisayara kopyalayabilirsin; o PC’de Python kurulu olması gerekmez.
- İlk açılışta MediaPipe el modeli indirilebilir (internet gerekir).
