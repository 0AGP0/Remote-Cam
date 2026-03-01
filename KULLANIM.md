# RemoteCam — Kullanım Kılavuzu

## Başlatma

```bash
python -m app.main
```

Kontrol paneli penceresi açılır. **Status** sekmesinde kamera görüntüsü ve el tanıma sonucu görünür.

---

## Önemli: ACTIVE (Clutch)

Komutlar varsayılan olarak **kapalı**dır. Sadece **ACTIVE** olduğunda el hareketleri komut üretir.

### ACTIVE olmak için:

| Yöntem | Nasıl |
|--------|-------|
| **Sol el yumruk** | İki el kullanırken: sol el yumruk = ACTIVE (bas-konuş). Sol eli açınca PASİF olur. |
| **V işareti 1.5 sn** | Tek el veya sağ elle ✌️ yapıp ~1.5 saniye tutun → ACTIVE / PASİF geçişi. |

### İki el kullanımı
- **Sol el** = clutch (yumruk = ACTIVE)
- **Sağ el** = komut eli (açık avuç, yumruk, swipe, thumbs, V)

---

## El Hareketleri (REMOTE Mod)

ACTIVE iken aşağıdaki hareketler komut gönderir:

| El hareketi | Aksiyon | YouTube / Medya |
|-------------|---------|-----------------|
| **Açık avuç** (5 parmak açık) | Play/Pause | Duraklat / devam |
| **Yumruk** | Mute / Unmute | Ses aç/kapa |
| **Baş parmak yukarı** (hold) | Ses artır | Volume Up |
| **Baş parmak aşağı** (hold) | Ses azalt | Volume Down |
| **Sağa swipe** | 10 sn ileri | J (YouTube: 10 sn geri) veya Right |
| **Sola swipe** | 10 sn geri | L (YouTube: 10 sn ileri) veya Left |
| **V işareti** ✌️ (barış) | Fullscreen | Tam ekran aç/kapa |

**V işareti nedir?** İşaret ve orta parmağı açıp yukarı kaldırın, yüzük ve serçe parmağı kapatın. Barış işareti ✌️ gibi.

**Not:** V işareti ~1.5 saniye tutulursa ACTIVE/PASİF toggle olur (komut değil).

### Tek seferlik / tutarak

- **Açık avuç, yumruk, swipe, V** → Tek seferde tetiklenir (cooldown var).
- **Baş parmak yukarı / aşağı** → Parmak tutulduğu sürece ses artar/azalır.

---

## Profiller

Varsayılan profil **YouTube**’dur. `config.json` içinde değiştirilebilir.

- **YouTube**: J/L (seek), F (fullscreen), media tuşları
- **Netflix**: Ok tuşları (seek), F, media tuşları
- **Generic**: Genel medya oynatıcılar için

---

## İpuçları

1. **Kameranın sizi görmesi** gerekiyor; eli çerçeveye tam alın.
2. **Orta hızda hareket** edin; hızlı veya çok yavaş swipe algılanmayabilir.
3. **Yanlış tetikleme** çok olursa Status sekmesindeki **cooldown** değerlerini artırın (config.json üzerinden).
4. **Başka uygulama kamerayı kullanıyorsa** (Teams, Zoom vb.) RemoteCam başlamadan önce kapatın.

---

## Durdurma

Pencereyi kapatın. Ayarlar `%APPDATA%\RemoteCam\config.json` içinde saklanır.
