# LOS: "Uygulamalar" mimarisi

Durum: taslak, 29 Aralık 2026. Dayandığı sürüm: `72b50e5` ("feat: call the system LOS"). Belgede `ROOT/`, `live/config/includes.chroot/` klasörünü gösterir; depo planı da bu kısaltmayı kullanır.

**İşaretler:** **(DOĞRULANMADI)**, bilginin depoda ya da cihazda sınanmadığını gösterir. Bunların bir kısmı web aramasının özetlerinde görüldü, ancak bu ikincil bir kaynaktır. Mimariyi etkileyen her DOĞRULANMADI madde, Görev 1'deki ölçümle kesinleşir.

---

## İlk sürümün kapsamı (kullanıcı kararı, 29 Aralık 2026)

- Yalnızca Kodi ve Moonlight. VLC, Spotify ve siteler (YouTube, Netflix, Disney+, Prime) sonraya kaldı.
- Bu yüzden Görev 9, Görev 11 ve 12'deki fare kipi, Görev 13'teki hızlı menü ve ekran klavyesi ilk sürümde yok. Tarayıcı kararı da gerekmiyor.
- Öneri, denenmedi: iki uygulama da gamepad'i doğrudan desteklediği için sanal gamepad köprüsü yerine yalnızca dinleyen bir izleyici yetebilir. Select + Start 1 saniye basılı kalınca uygulamayı kapatır. Moonlight'ın kendi çıkış kombinasyonu ve donmuş uygulama ayrıca sınanmalı.
- mDNS kuralı (Görev 17) Moonlight için kalır.

Metinle çelişen yerde bu bölüm geçerlidir.

---

## Denetim notları (29 Aralık 2026)

Belgeyi Antigravity üzerinden Claude Opus 5.5 (High) yazdı. Aşağıdakiler sonradan ayrıca denetlendi. Metinle çelişen yerde bu bölüm geçerlidir.

**Doğrulananlar**
- Beş Flathub kimliği var. `flathub.flatpakrepo` adresi açılıyor.
- Debian 13'te `flatpak` 1.16.6, `gir1.2-flatpak-1.0`, `python3-evdev`, `python3-pygame`, `xdotool`, `wmctrl` ve `systemd-timesyncd` var. `moonlight-qt` için paket sayfası bulunamadı.
- Bölüm düzeni, `persistence.conf`, `smoke.sh`, yüzde 80 sınırı ve `test-vm.ps1` hakkında yazılanlar depoyla uyuşuyor.

**Düzeltmeler**
1. **Çalışma ortamları ortak değil.** Bölüm 4.5, VLC ile Moonlight'ın aynı KDE ortamını kullandığını varsayıyor. Flathub'daki bugünkü durum:

   | Uygulama | İndirme / kurulu (ortam hariç) | Çalışma ortamı |
   |---|---|---|
   | Kodi | 300 / 584 MB | `org.freedesktop.Platform` 26.08 |
   | VLC | 58 / 150 MB | `org.kde.Platform` 5.15-25.08 |
   | Spotify | 161 / 175 MB (ek inen dosya hariç olabilir) | `org.freedesktop.Platform` 25.08 |
   | Moonlight | 8 / 19 MB | `org.kde.Platform` 6.11 |
   | Firefox | 133 / 352 MB | `org.freedesktop.Platform` 25.08 |

   Hepsi kurulursa dört ayrı ortam iner. Yer hesabı ve `tahmini_mb` değerleri Görev 1'de yeniden ölçülmeli. 24 GiB'ın yetmesi beklenir, küçük disklerdeki 6 GiB hepsine yetmeyebilir.
2. **Karar 1 kapandı.** Yazılmakta olan ayar ekranı (`oyun-ekran`) Python ve pygame kullanıyor, ekran klavyesi de var. Uygulamalar ekranı ve klavyesi onunla ortak yazılmalı, ikinci bir klavye yazılmamalı. Ortak kod için `/usr/local/lib/oyun-os` zaten var.
3. **`systemd-timesyncd` ekleniyor.** Henüz yayımlanmamış değişikliklerde paket listesinde var, Görev 3 bunu yeniden eklememeli.
4. **Bölüm 7.3'teki "ES-DE tuş almaz" sonucu kesin değil.** Fiziksel gamepad yakalanır, ama köprünün açtığı sanal gamepad'i ES-DE de görebilir. Görev 12'ye bunun testi eklenmeli.
5. **`vazgec ID` komutu** Görev 8'de geçiyor, Bölüm 3.4'teki komut tablosunda yok. Tabloya eklenmeli.
6. **Resmîlik:** Flathub'da Kodi, Moonlight ve Firefox doğrulanmış yayıncı. VLC, Spotify ve Google Chrome doğrulanmamış.

Bunların dışındaki **DOĞRULANMADI** işaretleri geçerliliğini koruyor.

---

## 0. Başlangıç noktası: depodaki durum ve bu belgeyi etkileyen farklar

| Konu | Depodaki gerçek durum | Bu belgeye etkisi |
|---|---|---|
| Bölüm adları | Kod `LOS-EFI`, `LOS-A`, `LOS-B`, `persistence`, `OYUNLAR` kullanır (`ROOT/usr/local/sbin/oyun-disk`, `tests/image.bats`). Tasarım belgesindeyse hâlâ `OYUNOS-*` yazıyor. | Kodda geçen adlar esas alındı. |
| Kök dosya sistemi | live-boot: squashfs (salt okunur) ve üstünde RAM'deki tmpfs katmanı. Yalnızca `ROOT/usr/local/share/oyun-os/persistence.conf` içindeki 4 yol (`/home`, NM bağlantıları, bluetooth, `oyun-ssh`) `persistence` bölümüne yazılır. | `/var/lib/flatpak` gibi bir yere yazılan her şey RAM'e gider ve kaybolur. Uygulamalara ayrı bir kalıcı yer gerekir. |
| Bölüm oluşturma | `oyun-disk` yalnızca `/run/live/medium` kaynağının bulunduğu diske yazar. `wanted=("LOS-B 3 2560" "persistence 4 6144" "OYUNLAR 5 3584")` dizisi sabit numaralar kullanır. | Yeni `UYGULAMALAR` bölümü bu betiğe eklenir (Görev 2). |
| Oyun bölümü | `OYUNLAR` exFAT'tır, `/media/oyunlar` altına `uid=1000` ile bağlanır. | exFAT, Flatpak'ın deposu için uygun değil (sahiplik ve xattr yok). Uygulamalar buraya kurulamaz. |
| ES-DE ayarları | `es_systems.xml` ve `es_settings.xml` dosyaları `ROOT/etc/skel/` altında. skel yalnızca ev klasörü ilk oluşurken kopyalanır. | Kalıcı ev klasörü olan bir cihaza "Uygulamalar" girdisi güncelleme ile ulaşmaz. Görev 15 bunu düzeltir. |
| Tarayıcı | Tasarım ve plan "Masaüstü ortamı ve web tarayıcısı kurulmaz" der. `tests/smoke.sh` içindeki `no_desktop`, dpkg'de `firefox-esr` ve `chromium` arar. | Tam ekran siteler bu kararı değiştirir. Tarayıcı imaja girmez, Flatpak olarak sonradan iner. Tasarım belgesi güncellenmeli (Görev 19). |
| İç disk | Tasarım "İç diske kurulum: kapsam dışı" der. Kullanıcının yeni kararı: diskin tamamı LOS'un olacak. İç diske kuran araç depoda yok. | Bu belge iç diske kurulumu hazır kabul eder. Yalnızca `oyun-disk`'in açacağı bölümleri tanımlar. |
| Paketler | `ROOT/../package-lists/konsol.list.chroot` içinde `ca-certificates` ve saat eşitleme yok. `--apt-recommends false` açık. | HTTPS ile indirme için `ca-certificates` eklenir. Saat yanlışsa TLS bozulur, bu yüzden `systemd-timesyncd` önerilir (Görev 3). |
| Oturum | `ROOT/etc/profile.d/oyun-start.sh`, tty1'de `startx /usr/local/bin/oyun-session` çalıştırır. `oyun-session` Openbox'ı ve ES-DE'yi açar, ES-DE çökerse yeniden başlatır. `oyun-display.service`, `/run/user/1000` kullandığına göre oyuncunun systemd kullanıcı yöneticisi çalışıyor. | Uygulama işleri systemd **kullanıcı** birimleri olarak çalışır. |
| Yetki | Tasarıma göre `oyuncu` parolasız `sudo` kullanabiliyor. `oyun-ayar`, `sudo nmtui` çağırıyor. | Yeni kodda `sudo` yok. Parolasız sudo'nun kaldırılması açık karardır (Karar 10). |
| Test makinesi | `build/test-vm.ps1`: 28,9 GB disk, `--cpus 1`, 4096 MB RAM. | Disk 120 GB'a çıkar (Görev 2). |

---

## 1. Hedef, kapsam, kapsam dışı

### Hedef

Kullanıcı konsol menüsünde "Uygulamalar"ı açar ve kısa listeden bir uygulama seçer. "İndir"e basar, ilerlemeyi görür. Bitince uygulamayı menüden açar, isterse kaldırır. Bunların hepsi yalnızca gamepad ile yapılır.

Ölçülebilir başarı ölçütleri:

1. Listeden indirmeye en fazla 3 tuşla geçilir: aç, seç, İndir.
2. İlerleme ekranda en geç 1 saniye gecikmeyle güncellenir. Ekrandan çıkılırsa indirme sürer.
3. Her uygulamadan en fazla 10 saniyede menüye dönülür. Uygulama donmuşsa da.
4. Sistem A/B güncellemesinden ve yeniden başlatmadan sonra uygulamalar ve site girişleri yerinde durur.
5. Oyun ile uygulama aynı anda açık kalmaz.
6. Normal kullanımda klavye ve fare gerekmez. Site girişleri ekran klavyesiyle yazılır.
7. Uygulama alanı dolsa da kayıtlar, oyunlar ve sistem etkilenmez.

### Kapsam

- Flatpak uygulamaları: Kodi, VLC, Spotify, Moonlight.
- Tam ekran siteler: YouTube, Netflix, Disney+, Prime Video.
- İndirme, ilerleme, iptal, açma, kapatma, kaldırma, otomatik güncelleme ve yarım kalan işten kurtarma.
- Uygulama içinde gamepad: doğal kip, fare kipi, hızlı menü, ekran klavyesi, menüye dönüş.
- ES-DE ile bağlantı. Aynı arayüzü ileride kendi menümüz de kullanır.

### Kapsam dışı

- Android uygulamaları.
- Flathub'da serbest arama. Yalnızca katalogdaki uygulamalar kurulur.
- Kodi eklentilerini yönetmek (Kodi'nin kendi işidir).
- Oyun oynarken arkada müzik veya uygulama açık tutmak.
- 4K ve HDR. Televizyon 1080p, donanım da ancak bunu taşır.
- TV kumandası (HDMI-CEC). Laptop HDMI çıkışlarında CEC genellikle yoktur **(DOĞRULANMADI, bu model için)**.
- Ekran yansıtma (Chromecast/DIAL), sesli komut, birden çok kullanıcı profili, ebeveyn denetimi.
- Depoya üçüncü taraf logo veya simge koymak. İlk sürümde arayüzde yalnızca yazılı kutular olur.
- Wayland veya gamescope'a geçiş. Bu yalnızca bir risk olarak not edildi (Bölüm 3.6).

---

## 2. Seçenekler ve gerekçeli karar

### 2.1 Uygulamalar nereden ve nasıl gelir

| Seçenek | Artı | Eksi | Sonuç |
|---|---|---|---|
| **Flathub + Flatpak** | İmzalı tek kaynak; dört uygulama ve tarayıcı orada **(DOĞRULANMADI: `tv.kodi.Kodi`, `org.videolan.VLC`, `com.spotify.Client`, `com.moonlight_stream.Moonlight`, `org.mozilla.firefox`)**. Sistemden bağımsız güncellenir. Sandbox içinde çalışır. Root olmadan kurulabilir. | Çalışma ortamları (runtime) birkaç GB yer tutar. İlk açılış yavaştır. | **Seçildi** |
| Debian paketlerini imaja gömmek | İndirme yok, A/B ile birlikte güncellenir | 2,5 GiB'lık yuvaya sığmayabilir. "İndir/kaldır" akışı olmaz. Tarayıcı güvenlik güncellemeleri LOS sürümlerini bekler. Widevine Debian'da yok. Moonlight'ın Debian'da olup olmadığı **(DOĞRULANMADI)**. | Reddedildi |
| Çalışırken `apt install` | Tanıdık | Kök dosya sistemi RAM'dedir, kurulan her şey yeniden başlatınca silinir. Kökü kalıcı yapmak A/B güncellemesini bozar. | Reddedildi |
| AppImage | Tek dosya | Merkezi imza yok, her uygulama ayrı ayrı doğrulanır. Spotify ve Kodi için resmî AppImage yok **(DOĞRULANMADI)**. | Reddedildi |
| Snap | Spotify'ın resmî snap'i var | `snapd` daemon'u ek RAM ister. live-boot ile uyumu belirsiz. | Reddedildi |

**Daha iyi bir yol var mı?** Uygulamalar için yok, Flatpak en uygun yol. Siteler için ise daha sade bir yol seçildi: her site ayrı bir Flatpak değildir. Tek tarayıcı (Firefox Flatpak) iner, her site o tarayıcının ayrı bir profilidir. İlk site tarayıcıyı indirir, sonrakiler anında kurulur.

### 2.2 Flatpak kurulum türü

| Seçenek | Sonuç |
|---|---|
| Sistem kurulumu (`/var/lib/flatpak`) | Bu yol RAM'dedir. Kurmak için root veya polkit ile `flatpak-system-helper` gerekir. Reddedildi. |
| Varsayılan kullanıcı kurulumu (`~/.local/share/flatpak`) | `persistence` bölümüne yazar. Kayıtlarla aynı 6 GiB'ı paylaşır, uygulama dolunca kayıtlar da yazılamaz. Reddedildi. |
| **Kullanıcı kipi, ayrı bölüm** | `FLATPAK_USER_DIR=/var/lib/oyun-uygulama/flatpak`. Belgeye göre bu değişken kullanıcı kurulumunun yerini belirler **(flatpak(1); Debian 13 sürümünde DOĞRULANMADI)**. Root yok, polkit yok. Yer sınırı bölüm boyutudur. **Seçildi.** |

### 2.3 Arka uç: libflatpak mı, komut satırı mı

`flatpak install` çıktısını ayrıştırmak kırılgandır. Terminal dışında ilerleme biçimi **(DOĞRULANMADI)**. Bu yüzden libflatpak, Python GObject bağlamasıyla kullanılır: `Flatpak.Transaction`, `new-operation` sinyali, `TransactionProgress.get_progress()` ve `get_bytes_transferred()` **(DOĞRULANMADI, API adları web özetinden)**. İlerlemesi gerekmeyen işler `flatpak` komutuyla yapılır: `override`, `repair`, `uninstall --unused`. Bütün Flatpak çağrıları tek dosyada, bir arayüzün arkasında durur. Testler sahte bir uygulamayla çalışır.

**Dil olarak Python 3:** JSON durumu, sinyalli ilerleme, evdev/uinput ve gamepad ekranı Bash ile güvenilir yazılamaz. Depodaki Bash betikleri (`oyun-disk`, `oyun-display`) değişmez.

### 2.4 Menüyle bağlantı

| Seçenek | Sonuç |
|---|---|
| ES-DE listesini her kurulumdan sonra yeniden üretip ES-DE'yi yeniden başlatmak | Ekran kararır, oturum kapanır (`oyun-session` ES-DE 0 ile çıkınca biter). Reddedildi. |
| **ES-DE'de sabit "Uygulamalar" sistemi ve ayrı ekran** | Sekiz uygulama da her zaman listede durur. Kuruluysa açılır, değilse "Uygulamalar ekranı" o uygulamada açılır. Ayrıca "Uygulamaları yönet" girdisi vardır. ES-DE'nin yenilenmesi gerekmez. **Seçildi.** |
| Kendi menümüz (Aşama 3, SteamOS benzeri) | Aynı komut satırı ve JSON arayüzünü kullanır. Ekranlar menünün içine taşınır, arka uç değişmez. |

### 2.5 Uygulama içinde gamepad

| Seçenek | Sonuç |
|---|---|
| Uygulamalara bırakmak | Kodi ve Moonlight gamepad'i anlar. VLC, Spotify ve siteler anlamaz. Menüye dönüş tuşu da olmaz. Reddedildi. |
| antimicrox (Debian paketi) | Tuş eşleme yapar, ama menüye dönüş, hızlı menü ve kip değişimi için yine bizim kodumuz gerekir. Qt arayüzü RAM ister **(DOĞRULANMADI)**. Reddedildi. |
| input-remapper | Root daemon'u gerekir **(DOĞRULANMADI)**. Reddedildi. |
| **Kendi küçük köprümüz (python3-evdev + uinput)** | Fiziksel gamepad'i yalnızca uygulama açıkken yakalar. Sanal Xbox 360 pad'i, fareyi ve klavyeyi kendisi üretir. oyuncu olarak çalışır. **Seçildi.** |

### 2.6 Tarayıcı

| Seçenek | Artı | Eksi |
|---|---|---|
| **Firefox (`org.mozilla.firefox`)** | Mozilla'nın kendi Flatpak'ı **(DOĞRULANMADI)**. `--kiosk` ve `--profile` desteği var. Widevine'i ilk DRM'li oynatmada kendisi indirir **(DOĞRULANMADI)**. `user.js` ile ayar dosyadan verilir. | Netflix, Disney+ ve Prime'da çözünürlük sınırı var (Bölüm 8) |
| Chromium (`org.chromium.Chromium`) | Hafif | Flathub sürümünde Widevine yok **(DOĞRULANMADI)** |
| Google Chrome (`com.google.Chrome`) | Widevine içinde | Flathub paketi Google'ın değil, topluluğun **(DOĞRULANMADI)**. Ayarları dosyadan vermek zor. |

**Seçildi: Firefox.** Gerçek laptopta Netflix veya Prime Chrome'da belirgin şekilde daha iyi çalışırsa yeniden değerlendirilir (Karar 11).

### 2.7 Ekran aracı (Uygulamalar ekranı, hızlı menü, ekran klavyesi)

Klavyesiz ayar ekranı şu an başka biri tarafından yazılıyor ve aracı bilinmiyor. Kural şu: **Uygulamalar ekranı, ayar ekranıyla aynı araçla yazılır** ve ekran klavyesi ile tema ortak kullanılır. Bu belge ekranı aracından bağımsız bir sözleşmeyle tanımlar.

Araç bilinmezse varsayılan **Python 3 + pygame** olur. Gerekçeleri: SDL gamepad desteği, düşük RAM, Debian'da `python3-pygame` paketinin bulunması **(DOĞRULANMADI)** ve ekran mantığının pygame'den ayrı test edilebilmesi (Karar 1).

---

## 3. Bileşenler

### 3.1 Genel görünüm

```mermaid
flowchart LR
    ESDE["ES-DE veya kendi menümüz"] -->|"oyun-uygulama menu / ac"| CLI["oyun-uygulama (CLI)"]
    ESDE -->|"Uygulamaları yönet"| EKRAN["oyun-uygulamalar (ekran)"]
    EKRAN -->|"kütüphane çağrısı"| CLI
    CLI -->|"sira.json + systemctl --user start"| IS["oyun-uygulama-is.service"]
    IS -->|"libflatpak"| FP["/var/lib/oyun-uygulama/flatpak"]
    IS -->|"is.json, ilerleme.json"| CLI
    CLI -->|"ac: flatpak run"| APP["Uygulama (bwrap)"]
    CLI -->|"systemctl --user start"| KOPRU["oyun-gamepad"]
    KOPRU -->|"olay.sock"| CLI
    CLI -->|"stdin/stdout"| HIZLI["oyun-uygulamalar --hizli"]
    KOPRU -->|"/dev/uinput"| APP
    DISK["oyun-disk (root, açılış)"] -->|"bağlar"| FP
```

### 3.2 Bileşen tablosu

| # | Bileşen | Sorumluluk | Depodaki yol | Girdi → Çıktı | Kullanıcı |
|---|---|---|---|---|---|
| B1 | Katalog | Seçilmiş uygulamaların tek kaynağı | `ROOT/usr/local/share/oyun-os/katalog.json` | yok → JSON | Dosya; root sahibi, squashfs içinde, salt okunur |
| B2 | Flathub tanımı | Kaynak adresi ve imza anahtarı | Derlemede indirilir: `ROOT/usr/local/share/oyun-os/flathub.flatpakrepo`. Özeti `build/checksums.sha256` içinde. | yok | Dosya |
| B3 | `oyun-uygulama` | Komutlar: `liste`, `durum`, `yer`, `kur`, `kaldir`, `guncelle`, `iptal`, `ac`, `menu`, `onar`, `_is` | `ROOT/usr/local/bin/oyun-uygulama`, `ROOT/usr/local/lib/oyun-uygulama/oyunuyg/` | argüman → stdout'ta JSON ve çıkış kodu (3.4) | oyuncu |
| B4 | İş çalıştırıcı | Kuyruktaki işleri sırayla yapar | `ROOT/etc/systemd/user/oyun-uygulama-is.service` (`oyun-uygulama _is`) | `durum/sira.json` → `durum/is.json`, `ilerleme.json`, Flatpak kurulumu | oyuncu; Nice 19, IO idle |
| B5 | Flatpak bağdaştırıcısı | libflatpak ve `flatpak` komutu. `gi` yalnızca burada içe aktarılır. | `oyunuyg/depo_flatpak.py` (arayüz: `oyunuyg/depo.py`, sahte: `depo_sahte.py`) | Python çağrısı → sonuç veya `DepoHatasi(kod)` | oyuncu |
| B6 | Kurtarıcı | Yarım işi bulur; kaynağı ve izinleri yeniden uygular | `ROOT/etc/systemd/user/oyun-uygulama-onar.service` (`oyun-uygulama onar`) | `is.json` → `is.json` (durumu `yarim` olur) | oyuncu |
| B7 | Güncelleme zamanlayıcısı | Günde bir kez güncellemeyi kuyruğa ekler | `ROOT/etc/systemd/user/oyun-uygulama-guncelle.{timer,service}` | yok → kuyruğa iş | oyuncu |
| B8 | Başlatıcı (oturum) | Uygulamayı açar, tam ekran yapar, olayları dinler, kapatır | `oyunuyg/oturum.py`, `oyunuyg/pencere.py`, `oyunuyg/pencere_x11.py` | `ac ID` → çıkış kodu; `olay.sock` dinler | oyuncu; X oturumunda ES-DE'nin alt süreci |
| B9 | Gamepad köprüsü | Fiziksel pad'i yakalar; sanal pad, fare ve klavye üretir | `ROOT/usr/local/bin/oyun-gamepad`, `oyunuyg/gamepad_mantik.py`, `oyunuyg/gamepad_aygit.py`, `ROOT/etc/systemd/user/oyun-gamepad.service` | `/dev/input/event*` → `/dev/uinput`; `kontrol.sock` dinler, `olay.sock`'a yazar | oyuncu (udev `uaccess`) |
| B10 | Uygulamalar ekranı | Liste, ayrıntı, ilerleme, onay ve hata ekranları | `ROOT/usr/local/bin/oyun-uygulamalar`, `oyunuyg/ekran/`, `oyunuyg/ekran_mantik.py` | gamepad (SDL) → B3 kütüphane çağrıları | oyuncu |
| B11 | Hızlı menü ve ekran klavyesi | `oyun-uygulamalar --hizli ID` | aynı | stdin'den yön komutları → stdout'a seçim | oyuncu |
| B12 | Bekleme ekranı | `oyun-uygulamalar --bekle "METİN"` | aynı | SIGTERM gelene kadar tam ekran yazı | oyuncu |
| B13 | ES-DE girdileri | "Uygulamalar" sistemi | `ROOT/usr/local/share/oyun-os/uygulamalar/*.uyg`, `ROOT/usr/local/share/oyun-os/es-de/es_systems.xml` (Görev 15'te taşınır) | yok | Dosya |
| B14 | `oyun-disk` (değişir) | `UYGULAMALAR` bölümünü açar ve bağlar, uygulama verisini bağlar | `ROOT/usr/local/sbin/oyun-disk`, `ROOT/etc/systemd/system/oyun-disk.service` | `plan`, `apply`, `mount` | root (mevcut) |
| B15 | uinput izni | `/dev/uinput` erişimini etkin oturuma verir | `ROOT/etc/udev/rules.d/71-oyun-uinput.rules`, `ROOT/etc/modules-load.d/uinput.conf` | yok | udev |
| B16 | Güvenlik duvarı (değişir) | Moonlight'ın yerel ağda bulması için mDNS'e izin | `ROOT/etc/nftables.conf` | yok | root (mevcut) |
| B17 | Bellek sınırı | Uygulamalar şişerse yalnızca onlar kapanır | `ROOT/etc/systemd/user/app.slice.d/50-oyun.conf` (yeri Görev 1'de kesinleşir) | yok | systemd |
| B18 | Firefox ayar şablonu | Site profillerinin `user.js` dosyası | `ROOT/usr/local/share/oyun-os/firefox-user.js` | yok | Dosya |
| B19 | Flatpak uygulamaları | Kodi, VLC, Spotify, Moonlight, Firefox | `/var/lib/oyun-uygulama/flatpak` (cihazda) | yok | oyuncu, bubblewrap sandbox içinde |

Python paketinin düzeni (`ROOT/usr/local/lib/oyun-uygulama/oyunuyg/`):

```
sabitler.py      yollar, süreler, hata kodları (tek kaynak)
katalog.py       okuma ve doğrulama
alan.py          bölüm bağlı mı, boş yer
depo.py          Depo arayüzü        depo_sahte.py   testler için
depo_flatpak.py  libflatpak (gi yalnızca burada)
isler.py         kuyruk, kilit, çalıştırıcı, yeniden deneme
onar.py          kurtarma
site.py          Firefox profilleri
oturum.py        ac / kapat     pencere.py + pencere_x11.py   pencere arayüzü
gamepad_mantik.py   saf mantık (evdev yok)
gamepad_aygit.py    evdev/uinput (evdev yalnızca burada)
ekran_mantik.py     ekran durum makinesi (pygame yok)
ekran/              çizim (pygame yalnızca burada)
cli.py
```

`/usr/local/bin` içindeki üç giriş betiği `sys.path`'e `/usr/local/lib/oyun-uygulama` ekler. `build/build-live.sh`, `#!` ile başlayan dosyalara 755, diğerlerine 644 verir. Modüller 644 olur, bu doğrudur.

### 3.3 Dosyalar ve soketler

| Yol | Sahibi | İçerik | Yazan |
|---|---|---|---|
| `/var/lib/oyun-uygulama/` | root 0755 | `UYGULAMALAR` bölümünün kökü | `oyun-disk mount` |
| `…/flatpak/` | oyuncu 0755 | `FLATPAK_USER_DIR` (repo, app, runtime, overrides) | B5 |
| `…/veri/` | oyuncu 0700 | `/home/oyuncu/.var/app` olarak bağlanır (bind mount) | `oyun-disk mount` |
| `…/durum/is.json` | oyuncu | Son iş. Yalnızca durum değişince yazılır; tmp dosyası, fsync, rename. | B4, B6 |
| `…/durum/sira.json` | oyuncu | Bekleyen işler | B3 |
| `…/durum/kilit` | oyuncu | `fcntl.flock` | B3, B4 |
| `…/durum/guncelleme.json` | oyuncu | Son denetim, bekleyen güncellemeler, art arda hata sayısı | B4 |
| `…/durum/gunluk/*.log` | oyuncu | İş başına günlük; son 20 tutulur | B4 |
| `…/tmp/` | oyuncu 0700 | İşlerin `TMPDIR`'i. `/tmp` RAM'de olduğu için kullanılmaz. | B4 |
| `$XDG_RUNTIME_DIR/oyun-uygulama/ilerleme.json` | oyuncu | Saniyede en çok 2 güncelleme. RAM'de durur, SSD'yi aşındırmaz. | B4 |
| `…/oturum.json` | oyuncu | Açık uygulama: `id`, `flatpak`, `kip`, `tuslar`, `pencere_sinifi`, `pid` | B8 |
| `…/olay.sock` | oyuncu | Datagram. Köprüden başlatıcıya: `rehber`, `kapat`, `yukari`, `asagi`, `sol`, `sag`, `tamam`, `geri`, `pad-yok`, `pad-var` | B9 → B8 |
| `…/kontrol.sock` | oyuncu | Datagram. Başlatıcıdan köprüye: `mod dogal`, `mod fare`, `mod menu` | B8 → B9 |

### 3.4 Komut satırı sözleşmesi (ES-DE ve kendi menümüz için kalıcı arayüz)

| Komut | Davranış | Çıktı |
|---|---|---|
| `oyun-uygulama liste --json` | Katalog ile gerçek durumu birleştirir | Aşağıdaki örnek |
| `oyun-uygulama durum --json` | `is.json` ile `ilerleme.json`'u birleştirir | Aşağıdaki örnek |
| `oyun-uygulama yer --json` | `{"bagli":true,"bos_bayt":…,"toplam_bayt":…,"uygulamalar":{"kodi":…}}` | |
| `oyun-uygulama kur ID` | Denetler, kuyruğa ekler, işi başlatır, hemen döner | `{"is_id":…}` |
| `oyun-uygulama kaldir ID` | Aynı | |
| `oyun-uygulama guncelle [--otomatik]` | Bütün kurulu uygulamalar için | |
| `oyun-uygulama iptal [IS_ID]` | Kuyruktaysa siler, çalışıyorsa iptal eder | |
| `oyun-uygulama ac ID` | Uygulama kapanana kadar **bekler** | Çıkış kodu |
| `oyun-uygulama menu DOSYA.uyg` | ES-DE girdisi: kuruluysa `ac`, değilse ekranı o uygulamada açar | 0 |
| `oyun-uygulama onar` | Kurtarma (Bölüm 6.6) | |

Çıkış kodları: `0` tamam, `2` kullanım hatası veya katalogda yok, `3` meşgul, `4` kurulu değil, `5` YER_YOK, `6` AG_YOK, `7` ALAN_YOK, `8` DESTEKLENMIYOR, `10` ACILMADI, `11` KAPANDI.

```json
{"alan": {"bagli": true, "bos_bayt": 19541023744, "toplam_bayt": 25769803776},
 "uygulamalar": [
  {"id": "kodi", "ad": "Kodi", "tur": "flatpak", "durum": "kurulu", "guncelleme": false, "boyut_bayt": 412000000},
  {"id": "netflix", "ad": "Netflix", "tur": "site", "durum": "yok", "tahmini_mb": 1500}
 ],
 "is": null}
```

`durum` şunlardan biri olur: `yok`, `sirada`, `kuruluyor`, `kurulu`, `kaldiriliyor`, `yarim`, `desteklenmiyor`.

```json
{"is_id": "20261229-111723-kur-netflix", "id": "netflix", "islem": "kur",
 "durum": "indiriliyor", "yuzde": 42, "inen_bayt": 398458880, "toplam_bayt": 943718400,
 "kalan_sn": 180, "hata": null, "sira": ["kodi"]}
```

İşin `durum`'u şunlardan biri olur: `sirada`, `hazirlaniyor`, `indiriliyor`, `baglanti-bekleniyor`, `kuruluyor`, `bitti`, `hata`, `iptal`, `yarim`.

### 3.5 systemd birimleri (taslak)

```ini
# ROOT/etc/systemd/user/oyun-uygulama-is.service
[Unit]
Description=Uygulama indirme ve kaldirma
ConditionPathIsMountPoint=/var/lib/oyun-uygulama
[Service]
Type=exec
ExecStart=/usr/local/bin/oyun-uygulama _is
Environment=FLATPAK_USER_DIR=/var/lib/oyun-uygulama/flatpak TMPDIR=/var/lib/oyun-uygulama/tmp
Nice=19
IOSchedulingClass=idle
CPUWeight=idle
MemoryMax=400M
KillMode=mixed
TimeoutStopSec=30
```

```ini
# ROOT/etc/systemd/user/oyun-gamepad.service
[Unit]
Description=Uygulamalarda gamepad
[Service]
Type=notify
ExecCondition=/usr/bin/test -s %t/oyun-uygulama/oturum.json
ExecStart=/usr/local/bin/oyun-gamepad
WatchdogSec=5
Restart=on-failure
RestartSec=1
```

Kullanıcı birimlerinde `MemoryMax` ve `CPUWeight=idle` için bellek ve cpu denetleyicilerinin kullanıcı yöneticisine devredilmiş olması gerekir **(DOĞRULANMADI)**. `oyun-uygulama-onar.service` (`WantedBy=default.target`) ve `oyun-uygulama-guncelle.timer`, `live/config/hooks/normal/0510-services.hook.chroot` içinde `systemctl --global enable` ile etkinleştirilir.

### 3.6 Menüden ve pencere sisteminden bağımsızlık

- ES-DE'ye özgü parçalar yalnızca `.uyg` dosyaları ve `es_systems.xml` girdisidir. Kendi menümüz bunları kullanmaz. `liste`, `durum`, `kur`, `kaldir` ve `ac` çağırır.
- Xorg'a özgü parçalar yalnızca `pencere_x11.py` içindedir: `xdotool` ile pencere bekleme ve yazı gönderme, `wmctrl` ile tam ekran ve nazik kapatma. Arayüzü şudur: `pencere_bekle(sinif, sure) -> kimlikler`, `tam_ekran(kimlik)`, `one_getir(kimlik)`, `kapat_iste(sinif)`, `yazi_gonder(metin)`.
- Yeni arayüz SteamOS gibi gamescope'a (Wayland) geçerse yalnızca bu dosyanın bir karşılığı yazılır. Hızlı menünün o ortamda nasıl üste çıkacağı ayrıca tasarlanır.

---

## 4. Depolama

### 4.1 Disk düzeni (iç disk, 120 GB ≈ 111,8 GiB)

| No | GPT adı | Dosya sistemi | Boyut | İçerik | Değişiklik |
|---|---|---|---|---|---|
| 1 | `LOS-EFI` | FAT32 | 256 MiB | GRUB, `grubenv` (`yuva=A/B`) | yok |
| 2 | `LOS-A` | ext4 | 2,5 GiB | Sistem A | yok |
| 3 | `LOS-B` | ext4 | 2,5 GiB | Sistem B | yok |
| 4 | `persistence` | ext4 (etiket `kayitlar`) | 6 GiB | `/home` (kayıtlar, ES-DE), Wi-Fi, Bluetooth, SSH kimliği | yok |
| 5 | **`UYGULAMALAR`** | **ext4 (etiket `uygulamalar`)** | **24 GiB** (disk 64 GiB'tan küçükse 6 GiB) | **Flatpak kurulumu, uygulama verisi, iş durumu** | **yeni** |
| 6 | `OYUNLAR` | exFAT | kalan, yaklaşık 76 GiB | ROM, BIOS, isteğe bağlı `Medya` | 5 → 6 |

Küçük disk kuralı, geliştiricinin 28,9 GB'lık USB'siyle denemeyi sürdürebilmesi içindir. İç diske kurulum, yuva boyutlarını büyütmek için tek fırsattır. Uygulamalar buna ihtiyaç duymaz, karar kullanıcınındır (Karar 2).

### 4.2 Uygulamalar tam olarak nereye kurulur

```
/var/lib/oyun-uygulama            ← UYGULAMALAR (ext4, nosuid,nodev,noatime; noexec değil, uygulamalar buradan çalışır)
├── flatpak/                      ← FLATPAK_USER_DIR: repo/, app/, runtime/, overrides/
├── veri/                         ← /home/oyuncu/.var/app olarak bağlanır
│   ├── tv.kodi.Kodi/ …
│   └── org.mozilla.firefox/los-profiller/{youtube,netflix,disneyplus,primevideo}/
├── durum/
└── tmp/
```

Bu yolları `oyun-disk mount` açılışta, root olarak bağlar. Mevcut `mount_games` gibi yalnızca canlı ortam diskindeki bölüme dokunur, önce `fsck.ext4 -p` çalıştırır. Bölüm yoksa ya da bağlanamazsa veri bağlanmaz. Bu durumda `oyun-uygulama` hiçbir yere yazmaz ve `ALAN_YOK` döner. Bu, en önemli değişmezdir: aksi hâlde Flatpak RAM'deki tmpfs katmanına yazar.

### 4.3 live-boot kalıcılığıyla ilişki

- `persistence.conf` **değişmez**. Uygulamalar ne kök katmanına (RAM) ne `persistence` bölümüne yazar.
- `/home` hâlâ `persistence` üzerinden birleşik katmandır. Bunun içindeki `/home/oyuncu/.var/app` ise `UYGULAMALAR` üzerindeki `veri/` klasörüne bağlanır. Böylece Firefox profilleri, Kodi küçük resimleri ve Spotify önbelleği kayıt bölümünü doldurmaz.
- live-boot, `persistence-storage=filesystem` ile yalnızca `persistence` adlı bölümü arar. `UYGULAMALAR` ile çakışmaz.
- Bağlama sırası: `oyun-disk.service` zaten `After=live-config.service` ve `Before=getty@tty1.service` olarak çalışır. Ev klasörü hazırdır, oturum henüz açılmamıştır.

### 4.4 A/B güncellemesiyle ilişki

- Güncelleme yalnızca kullanılmayan yuvaya ve `grubenv`'e yazar. 4, 5 ve 6 numaralı bölümlere dokunmaz. Bu, ileride yazılacak güncelleme aracı için bir **zorunluluktur**.
- İki yuva da aynı `UYGULAMALAR` bölümünü bağlar. Uygulamalar sistemle birlikte geri alınmaz, onlar Flathub'a göre güncellenir.
- Yeni sistemin ilk açılışında `oyun-uygulama onar`, Flathub tanımını ve katalogdaki izinleri yeniden uygular. Anahtar ya da izin değişikliği böylece cihaza ulaşır.
- Yeni katalogdan çıkarılan bir uygulama silinmez. Listede "Desteklenmiyor" olarak görünür, yalnızca kaldırılabilir.
- Eski yuvaya dönüldüğünde eski `flatpak` sürümü, yenisinin yazdığı depoyu okuyabilmelidir. Flatpak 1.x biçimi kararlıdır **(DOĞRULANMADI)**. Görev 7'deki A/B testi bunu sınar.

### 4.5 Yer hesabı

Değerler tahmindir, hepsi **DOĞRULANMADI**. Görev 1 ölçer.

| Parça | Kurulu boyut |
|---|---|
| `org.freedesktop.Platform` (bir dal) + GL + VAAPI.Intel + ffmpeg uzantıları | 1,0–1,5 GB |
| `org.kde.Platform` (bir dal; VLC ve Moonlight kullanır) | 1,0–1,5 GB |
| Kodi | 0,2–0,4 GB |
| VLC | 0,1–0,2 GB |
| Spotify (Spotify sunucusundan inen extra-data dahil) | 0,3–0,5 GB |
| Moonlight | 0,1–0,2 GB |
| Firefox | 0,3–0,4 GB |
| 4 site profili (her biri en çok 256 MB önbellek + Widevine) | en çok 1,4 GB |
| Kodi verisi + Spotify önbelleği (1 GB ile sınırlı) | 0,5–2 GB |
| Uygulamalar farklı runtime dalları isterse | +1–3 GB |
| Güncelleme payı (eskisi silinmeden önce yenisi iner) | en büyük runtime kadar, yaklaşık 1,5 GB |
| Ayrılmış yedek alan | 1 GiB |
| **En kötü durum toplamı** | **yaklaşık 10–13 GB → 24 GiB yaklaşık 2 kat pay bırakır** |

`flatpak config --set languages "tr;en"` gereksiz dil uzantılarının inmesini önler **(DOĞRULANMADI, kullanıcı kurulumunda bu ayarın yeri)**.

### 4.6 Disk dolunca

1. **Kurulmadan önce:** Katalogdaki `tahmini_mb` ile 1 GiB yedek alanın toplamı boş yerden fazlaysa iş kuyruğa alınmaz, `YER_YOK` döner.
2. **İş hazırlanınca:** Bütün işlemlerin kurulu boyutları toplanır **(DOĞRULANMADI, libflatpak'ta `get_installed_size`)**. Yer yetmezse indirme hiç başlamaz.
3. **İndirirken ENOSPC olursa:** İş durur, `flatpak repair` ve `uninstall --unused` çalışır. Ekranda `YER_YOK` ve en büyük kurulu uygulamalar görünür.
4. **Güncelleme:** Boş yer, indirme boyutunun iki katı ile 1 GiB toplamından azsa atlanır.
5. **Uygulama kendi önbelleğini doldurursa:** Yalnızca o uygulama yazamaz. Kayıtlar (`persistence`), oyunlar (`OYUNLAR`) ve sistem ayrı bölümlerde olduğu için etkilenmez.
6. Boş yer 2 GiB'ın altına inince Uygulamalar ekranında "Yer azaldı" yazar.

---

## 5. Katalog

### 5.1 Örnek dosya (`ROOT/usr/local/share/oyun-os/katalog.json`)

Boyutlar, pencere sınıfları ve kısayollar Görev 1'de ölçülüp düzeltilir. Bütün Flathub kimlikleri ve uygulamaların kısayolları **DOĞRULANMADI**.

```json
{
  "bicim": 1,
  "kaynak": {"ad": "flathub", "tanim": "/usr/local/share/oyun-os/flathub.flatpakrepo",
             "dal": "stable", "mimari": "x86_64", "diller": ["tr", "en"]},
  "tarayici": {
    "flatpak": "org.mozilla.firefox", "pencere_sinifi": "firefox", "tahmini_mb": 1500,
    "izinler": ["--nofilesystem=host", "--nofilesystem=home", "--nodevice=all", "--device=dri",
                "--no-talk-name=org.freedesktop.Flatpak"]
  },
  "uygulamalar": [
    {"id": "kodi", "ad": "Kodi", "aciklama": "Film, dizi ve müzik", "tur": "flatpak",
     "flatpak": "tv.kodi.Kodi", "pencere_sinifi": "Kodi", "tam_ekran_zorla": false,
     "gamepad": "dogal", "tuslar": {}, "baslat_arg": [], "tahmini_mb": 1400,
     "izinler": ["--nofilesystem=host", "--nofilesystem=home", "--filesystem=/media/oyunlar/Medya:ro",
                 "--no-talk-name=org.freedesktop.Flatpak"]},
    {"id": "vlc", "ad": "VLC", "aciklama": "Video oynatıcı", "tur": "flatpak",
     "flatpak": "org.videolan.VLC", "pencere_sinifi": "vlc", "tam_ekran_zorla": true,
     "gamepad": "fare", "tuslar": {"x": "space", "b": "Escape", "start": "f", "lb": "alt+Left", "rb": "alt+Right"},
     "baslat_arg": [], "tahmini_mb": 1300,
     "izinler": ["--nofilesystem=host", "--nofilesystem=home", "--filesystem=/media/oyunlar/Medya:ro",
                 "--nodevice=all", "--device=dri", "--no-talk-name=org.freedesktop.Flatpak"]},
    {"id": "spotify", "ad": "Spotify", "aciklama": "Müzik", "tur": "flatpak",
     "flatpak": "com.spotify.Client", "pencere_sinifi": "Spotify", "tam_ekran_zorla": true,
     "gamepad": "fare", "tuslar": {"x": "space", "lb": "ctrl+Left", "rb": "ctrl+Right"},
     "baslat_arg": ["--force-device-scale-factor=1.5"], "tahmini_mb": 1200,
     "izinler": ["--nofilesystem=host", "--nofilesystem=home", "--nodevice=all", "--device=dri",
                 "--no-talk-name=org.freedesktop.Flatpak"]},
    {"id": "moonlight", "ad": "Moonlight", "aciklama": "Bilgisayardaki oyunlar", "tur": "flatpak",
     "flatpak": "com.moonlight_stream.Moonlight", "pencere_sinifi": "Moonlight", "tam_ekran_zorla": true,
     "gamepad": "dogal", "tuslar": {}, "baslat_arg": [], "tahmini_mb": 1400,
     "izinler": ["--nofilesystem=host", "--nofilesystem=home", "--no-talk-name=org.freedesktop.Flatpak"]},
    {"id": "youtube", "ad": "YouTube", "aciklama": "Video sitesi", "tur": "site",
     "adres": "https://www.youtube.com/", "yakinlastirma": 1.5, "gamepad": "fare",
     "tuslar": {"b": "alt+Left", "x": "k", "start": "f", "lb": "j", "rb": "l"}, "tahmini_mb": 300},
    {"id": "netflix", "ad": "Netflix", "aciklama": "Üyelik gerekir", "tur": "site",
     "adres": "https://www.netflix.com/browse", "yakinlastirma": 1.5, "gamepad": "fare",
     "tuslar": {"b": "alt+Left", "x": "space", "start": "f", "lb": "Left", "rb": "Right"}, "tahmini_mb": 300},
    {"id": "disneyplus", "ad": "Disney+", "aciklama": "Üyelik gerekir", "tur": "site",
     "adres": "https://www.disneyplus.com/", "yakinlastirma": 1.5, "gamepad": "fare",
     "tuslar": {"b": "alt+Left", "x": "space", "start": "f", "lb": "Left", "rb": "Right"}, "tahmini_mb": 300},
    {"id": "primevideo", "ad": "Prime Video", "aciklama": "Üyelik gerekir", "tur": "site",
     "adres": "https://www.primevideo.com/", "yakinlastirma": 1.5, "gamepad": "fare",
     "tuslar": {"b": "alt+Left", "x": "space", "start": "f", "lb": "Left", "rb": "Right"}, "tahmini_mb": 300}
  ]
}
```

ES-DE girdileri `ROOT/usr/local/share/oyun-os/uygulamalar/` altındadır: `Kodi.uyg`, `VLC.uyg`, `Spotify.uyg`, `Moonlight.uyg`, `YouTube.uyg`, `Netflix.uyg`, `Disney+.uyg`, `Prime Video.uyg`. Her birinin içinde yalnızca `id` yazar. `Uygulamaları yönet.uyg` dosyasının içinde `@yonet` yazar.

### 5.2 Doğrulama kuralları (CI'da `tests/katalog.bats`, cihazda `katalog.py`)

- `bicim` değeri 1'dir. Bilinmeyen bir biçim gelirse `oyun-uygulama` hiçbir işlem yapmaz.
- `id` kuralı `^[a-z0-9]{2,20}$`, benzersizdir. `ad` en çok 20 karakterdir. `tur` ya `flatpak` ya `site`dir.
- `flatpak` alanı ters alan adı biçimindedir ve benzersizdir. `site` kayıtlarında `adres` yalnızca `https://` ile başlar.
- `gamepad` ya `dogal` ya `fare`dir. `tuslar` anahtarları `a b x y lb rb start dpad_*` kümesinden, değerleri izinli tuş listesinden olur.
- **`izinler` yalnızca daraltır.** Her öğe `--no` ile başlar ya da tam olarak `--device=dri` veya `--filesystem=/media/oyunlar/Medya:ro` olur. Bu yüzden `--filesystem=host` veya `--device=all` eklemek test hatasıdır.
- Her `.uyg` dosyası bir katalog kaydına karşılık gelir, her kaydın da bir `.uyg` dosyası vardır.
- Katalog klasörlerinde resim dosyası (`*.png`, `*.svg`, `*.jpg`) bulunmaz.

### 5.3 Kaynak doğrulama

1. **Katalog**, squashfs içindedir ve çalışırken değiştirilemez. Güveni imaj derlemesinden gelir (CI ve sabitlenmiş özetler).
2. **Flathub tanımı**, `build/build-live.sh` içinde `https://dl.flathub.org/repo/flathub.flatpakrepo` adresinden indirilir **(DOĞRULANMADI, adres)**. SHA256'sı `build/checksums.sha256` dosyasına sabitlenir. Değişirse derleme durur. Bu, depo planındaki "İndirilen her dosyanın özeti sabitlenir" kuralıdır.
3. Dosyadaki GPG anahtarıyla Flatpak, özet ve commit imzalarını doğrular. Depoda hiçbir yerde `--no-gpg-verify` geçmez, bunu bir test arar.
4. Spotify'ın extra-data dosyası, imzalı manifestteki SHA256 ile denetlenir **(DOĞRULANMADI)**.
5. Kaynak, katalogdan üretilen bir süzgeçle eklenir **(DOĞRULANMADI, sözdizimi)**:
   ```
   deny *
   allow runtime/*
   allow app/tv.kodi.Kodi/*/stable
   allow app/org.videolan.VLC/*/stable
   …
   ```
   Asıl denetim bu süzgeç değil, `oyun-uygulama`'nın katalogda olmayan kimliği reddetmesidir (birim testi).

### 5.4 Sürüm politikası

| Ne | Politika |
|---|---|
| `flatpak`, Python kütüphaneleri, katalog | LOS sürümüyle (A/B) değişir |
| Uygulamalar ve runtime'lar | Flathub `stable` dalının en yenisi takip edilir. Tarayıcının güvenlik güncellemeleri beklememelidir. |
| Otomatik güncelleme | Günde bir kez, düşük öncelikle (Bölüm 6.4) |
| Acil sabitleme | Kayda isteğe bağlı `"sabit_commit": "…"` alanı eklenebilir. Güncelleyici o commit'i kurar ve uygulamayı güncellemez. Yalnızca bozuk bir sürüm yayımlandığında, bir LOS güncellemesiyle eklenir. |
| Kullanılmayan runtime | Her kaldırma ve güncellemeden sonra `flatpak uninstall --unused` çalışır |

---

## 6. Akışlar

### 6.1 İndir

1. Kullanıcı ES-DE'de **Uygulamalar → Netflix**'i seçer. ES-DE `oyun-uygulama menu …/Netflix.uyg` çağırır. Netflix kurulu değilse `oyun-uygulamalar --uygulama netflix` açılır.
2. Ayrıntı ekranında "**Netflix** · İnternet sitesi · Yaklaşık 1,5 GB" yazar, odak **İndir** düğmesindedir. Kullanıcı A'ya basar.
3. Ekran `kur("netflix")` çağırır. Bu çağrı şunları sırayla denetler: katalogda var mı, `/var/lib/oyun-uygulama` bağlı mı (değilse ALAN_YOK), bağlantı var mı (`nmcli -t -f CONNECTIVITY general` → `full`, değilse AG_YOK), yer yeterli mi (değilse YER_YOK).
4. Kilit alınır, `sira.json`'a `{is_id, islem:"kur", id}` eklenir. Aynı iş zaten varsa onun `is_id`'si döner. Sonra `systemctl --user start --no-block oyun-uygulama-is.service` çalışır.
5. Çalıştırıcı işi alır ve `is.json`'u `hazirlaniyor` yapar. Flathub tanımını ve süzgeci eşitler (her iş başında, idempotent).
   - Site için tarayıcı kurulu değilse işlem `org.mozilla.firefox` kurulumudur. Tarayıcı kuruluysa 8. adıma atlanır.
6. Transaction hazır olunca toplam indirme ve kurulum boyutu hesaplanır, yer yeniden denetlenir. Yetmezse iş iptal edilir.
7. İndirme sırasında `ilerleme.json` saniyede en çok 2 kez güncellenir. Toplam yüzde, inen baytların hazırlıkta hesaplanan toplam indirmeye oranıdır. Toplam henüz bilinmiyorsa ekranda "Hazırlanıyor…" yazar.
8. Kurulum biter. İzinler uygulanır (`flatpak override --user ID …`). Ardından izinler denetlenir: `flatpak info --show-permissions` çıktısında `filesystem=host` veya `org.freedesktop.Flatpak` kalmışsa uygulama kaldırılır ve hata verilir **(DOĞRULANMADI, komut seçeneği)**. Site için profil klasörü ve `user.js` oluşturulur (Bölüm 8).
9. `is.json` `bitti` olur. Ekranda "**Hazır**" yazar ve odak **Aç** düğmesine geçer.
10. Kullanıcı B ile çıkarsa iş arkada sürer. ES-DE'de aynı girdi seçilirse ilerleme ekranı yeniden açılır.

**İptal:** İlerleme ekranında X basılırsa "İptal edilsin mi?" sorulur. `iptal` komutu çalıştırıcıya SIGUSR1 gönderir, bu da `Gio.Cancellable`'ı tetikler. Ardından `uninstall --unused` çalışır ve durum `iptal` olur. Kuyruktaki sonraki iş başlar.

### 6.2 Aç (`oyun-uygulama ac ID`)

1. Uygulama kurulu mu, bölüm bağlı mı, bu uygulama için bir iş sürüyor mu diye bakılır. İş sürüyorsa `menu` komutu ilerleme ekranını açar.
2. Eski bir `oturum.json` varsa ve `pid` canlı değilse onun uygulaması ve köprüsü kapatılır.
3. `oturum.json` yazılır. `oyun-uygulamalar --bekle "Netflix açılıyor…"` açılır. İlk açılışta altına "İlk açılış biraz uzun sürebilir" eklenir.
4. `systemctl --user start oyun-gamepad.service` çalışır. Köprü pad'i yakalar ve kataloğa göre `dogal` ya da `fare` kipine geçer.
5. Uygulama başlatılır:
   - Flatpak uygulaması: `flatpak run --user --branch=stable --arch=x86_64 ID ARG…`
   - Site: `flatpak run … org.mozilla.firefox --kiosk --no-remote --profile PROFİL ADRES`
6. `pencere_bekle(pencere_sinifi, 60 s)` çağrılır (ilk açılışta 120 s). Pencere gelince bekleme ekranı kapanır, `tam_ekran_zorla` ise tam ekran yapılır ve pencere öne getirilir.
7. Pencere süresinde gelmezse ACILMADI gösterilir ve Kapat akışı çalışır. Uygulama süreci erken biterse KAPANDI gösterilir.
8. Başlatıcı bekler: uygulama sürecinin bitmesini ve `olay.sock`'tan gelecek olayları.

### 6.3 Kapat

Tetikleyiciler:

- Hızlı menüde **Menüye dön** seçilir.
- Select + Start 1 saniye basılı tutulur.
- Uygulama kendisi kapanır.
- Başlatıcıya SIGTERM, SIGINT veya SIGHUP gelir.

Adımlar:

1. "Kapatılıyor…" bekleme ekranı açılır.
2. `kapat_iste(sinif)` pencerelere `WM_DELETE_WINDOW` gönderir. `flatpak ps` uygulamayı göstermeyene kadar en çok 5 saniye beklenir.
3. Kapanmadıysa "Uygulama yanıt vermiyor, kapatılıyor…" yazar, `flatpak kill ID` çalışır ve 3 saniye beklenir.
4. Yine kapanmadıysa `flatpak ps` ile bulunan PID'lere SIGKILL gönderilir **(DOĞRULANMADI, `flatpak ps` sütun adları)**.
5. `systemctl --user stop oyun-gamepad.service` çalışır. Yakalama biter, pad ES-DE'ye geri döner.
6. `oturum.json` silinir, bekleme ekranı kapanır, çıkış kodu döner. ES-DE kaldığı yerden devam eder.

Toplam süre en çok yaklaşık 10 saniyedir. Pencere kapatılsa da süreç arkada kalabilir (örneğin Spotify'ın sistem tepsisine küçülmesi, **DOĞRULANMADI**). Bu yüzden 2.–4. adımlar her durumda `flatpak ps` ile doğrulanır.

### 6.4 Güncelle

1. `oyun-uygulama-guncelle.timer`: açılıştan 15 dakika sonra ve günde bir kez çalışır, 30 dakikaya kadar rastgele gecikir.
2. `guncelle --otomatik` şu durumlarda hiçbir şey yapmaz: bağlantı yok, bir iş sürüyor, kurulu uygulama yok, yer yetersiz.
3. Çalıştırıcı, güncellenebilir refleri bulup bir transaction'a ekler. `sabit_commit` olan uygulamalar atlanır.
4. Açık bir uygulama eski sürümle çalışmaya devam eder, yeni sürüm bir sonraki açılışta kullanılır.
5. Son olarak `uninstall --unused` çalışır ve `guncelleme.json` yazılır.
6. Hata olursa sessizce ertesi gün denenir. Üç gün art arda başarısız olursa Uygulamalar ekranında "Güncellenemedi" yazar.
7. Elle güncelleme: Uygulamalar listesinde Y tuşu ("Güncelle") aynı işi kuyruğa ekler.

### 6.5 Kaldır

1. Ayrıntı ekranında **Kaldır** seçilir. "Netflix kaldırılsın mı? Girişin de silinir." diye sorulur. Odak **Vazgeç** düğmesindedir.
2. Bu uygulama açıksa çıkış kodu 3 döner. Uygulamalar ekranı açıkken uygulama açık olamayacağı için bu durum yalnızca bir korumadır.
3. Flatpak uygulaması: `uninstall --delete-data` (`veri/ID` silinir), izin dosyası silinir, ardından `uninstall --unused` çalışır.
4. Site: profil klasörü silinir. Başka site kalmadıysa Firefox da 3. adımdaki gibi kaldırılır.
5. Ekranda "Kaldırıldı" yazar ve liste güncellenir.

### 6.6 Hata durumları

| Durum | Ne olur |
|---|---|
| **İnternet kesilir (indirirken)** | İş `baglanti-bekleniyor` durumuna geçer. 10, 30 ve 60 saniye sonra yeniden dener; her denemeden önce bağlantıyı denetler. Önceden inen nesneler depoda kalır, yeniden indirilmez (ostree yalnızca eksikleri çeker; parça parça indirilen delta dosyaları baştan inebilir **(DOĞRULANMADI)**). Üç deneme biterse BAGLANTI_KOPTU gösterilir, **Devam et** aynı işi kuyruğa ekler. |
| **İnternet kesilir (uygulama açıkken)** | Uygulamanın ya da sitenin kendi hata ekranı görünür. LOS'un ayrıca yaptığı bir şey yoktur. |
| **Elektrik kesilir (indirme, kurma, kaldırma veya güncelleme sırasında)** | ostree ref'i ve dağıtımı en son ve atomik olarak değiştirir. Yarım kalan nesneler `repo/tmp` içinde kalır. Açılışta `oyun-disk mount` önce `fsck.ext4 -p` çalıştırır. Oturum açılınca `oyun-uygulama-onar.service` şunları yapar: `is.json` çalışır durumdaysa ve çalıştırıcı etkin değilse durumu `yarim` yapar; `flatpak repair --user` çalıştırır (Nice 19); `tmp/` klasörünü boşaltır; kuyrukta yalnızca yarım kalan işi bırakır; kaynağı ve izinleri yeniden uygular. |
| **Yarım indirme** | Listede "**Yarım kaldı**" yazar. **Devam et** aynı işi yeniden kuyruğa ekler. **Vazgeç**, iş kurulum ise yarım ref'i kaldırır ve `uninstall --unused` çalıştırır. Profil klasörü olan ama tarayıcısı olmayan bir site de `yarim` sayılır. |
| **Elektrik kesilir (uygulama açıkken)** | ext4 günlüğü ve Firefox'un SQLite WAL dosyaları dosya sistemini korur. En kötü durumda uygulama kaldırılıp yeniden kurulur. Kayıtlar başka bölümde olduğu için etkilenmez. |
| **Uygulama donar** | Rehber tuşu hızlı menüyü açar. Hızlı menü ayrı bir süreçtir ve köprü pad'i hâlâ yakalı tuttuğu için açılır. **Menüye dön**, Bölüm 6.3'teki kapatmayı yapar. Hızlı menü de açılmazsa Select + Start 1 saniye basılı tutulur. |
| **Köprü donar** | systemd'nin izleme süresi (5 s) dolar, köprüyü yeniden başlatır. Süreç ölünce çekirdek yakalamayı kendisi bırakır, pad serbest kalır. |
| **Başlatıcı çöker** | ES-DE geri gelir, ama uygulama ve köprü kalabilir. Bir sonraki `ac` çağrısı eski oturumu temizler. Kalan risk Görev 18'deki smoke testiyle izlenir. |
| **ES-DE çöker (uygulama açıkken)** | `oyun-session` ES-DE'yi yeniden başlatır. Başlatıcı ayrı bir süreç olarak çalışmaya devam eder ve kapatma akışını yine yürütür. |

---

## 7. Gamepad

### 7.1 Uygulamalara göre kip

| Uygulama | Kip | Nasıl kullanılır |
|---|---|---|
| Kodi | `dogal` | Kodi'nin kendi gamepad desteği. Flatpak'ta `peripheral.joystick` var mı **(DOĞRULANMADI)**. Kodi kendi menüsünden kapatılınca menüye dönülür. |
| Moonlight | `dogal` | Sanal pad bilgisayara iletilir, Rehber tuşu iletilmez. |
| VLC, Spotify, siteler | `fare` | Aşağıdaki fare kipi ve katalogdaki `tuslar` |

### 7.2 Fare kipi

| Tuş | Görev |
|---|---|
| Sol çubuk | İmleç. Ölü bölge %15, karesel hız eğrisi, saniyede en çok 1500 piksel |
| RT basılı | İmleç üçte bir hızda (ince ayar) |
| Sağ çubuk | Kaydırma |
| A | Sol tık |
| Y | Sağ tık |
| D-pad | Ok tuşları |
| B, X, LB, RB, Start | Katalogdaki `tuslar` (örneğin sitelerde B = Alt+Sol, yani geri) |

Tuşlar uinput sanal klavyesiyle gönderilir. X, sistemde tanımlı `tr` düzenini uygular. Yalnızca özel tuşlar ve Latin harfler gönderilir.

### 7.3 Doğal kip

Köprü bütün joystick'leri `EVIOCGRAB` ile yakalar. Her fiziksel pad için aynı ad, kimlik (`045e:028e`) ve yeteneklere sahip bir sanal pad açar. Rehber tuşu dışındaki her olayı aktarır. Sanal pad'i uygulamaların doğru eşlemesi **(DOĞRULANMADI)**, Görev 12'de sınanır.

Yakalamanın bir yan yararı da var: uygulama açıkken arkada bekleyen ES-DE tuş almaz.

### 7.4 Hızlı menü ve ekran klavyesi

- **Rehber (Xbox) tuşuna kısa basmak** hızlı menüyü açar. Köprü `menu` kipine geçer: uygulamaya hiçbir şey göndermez, yön ve A/B olaylarını başlatıcıya iletir. Başlatıcı bunları hızlı menünün stdin'ine yazar.
- Hızlı menü, Openbox'ta tam ekran ve odaklı açılır. Bileşik pencere yöneticisi olmadığı için saydam değildir. Arkada video ve ses sürer.
- Seçenekler: **Devam et**, **Menüye dön**, **Fare: Açık/Kapalı**, **Klavye**. Alt satırda "A Seç · B Kapat" yazar.
- **Klavye**, ekranda bir yazı alanı ve harf ızgarası açar: Türkçe harfler, `@`, `.com`, **Sil**, **Boşluk**, **Büyük**, **123**, **Gönder**, **Vazgeç**. **Gönder**'e basılınca hızlı menü kapanır, uygulama penceresi öne gelir ve `yazi_gonder(metin)` (`xdotool type`) yazıyı o anda odakta olan alana yazar. Yazı hiçbir günlüğe yazılmaz.
- Ayar ekranının ekran klavyesi ayrı bir program olarak çalışabiliyorsa onun kullanılması tercih edilir (Karar 1).

### 7.5 Menüye dönüş ve Select + Start ile çakışmama

| Nerede | Select + Start | Rehber |
|---|---|---|
| Oyun (RetroArch) | Hemen oyunu kapatır. Mevcut ayar: `retroarch.cfg` içinde `input_quit_gamepad_combo = "4"`. | RetroArch menüsü; otomatik yapılandırmada `input_menu_toggle_btn` olabilir **(DOĞRULANMADI)** |
| Uygulama | **1 saniye basılı tutulursa** uygulamayı kapatır | Hızlı menü |
| ES-DE ve Uygulamalar ekranı | Etkisiz | Etkisiz |

**Çakışmamanın teknik gerekçesi:** `oyun-gamepad` yalnızca `ac` tarafından ve `oturum.json` varken başlar (`ExecCondition`). Uygulama kapanınca durdurulur. Oyunlar ES-DE'den RetroArch ile açılır ve bu sırada köprü çalışmaz. Uygulama açıkken de ES-DE beklediği için oyun açılamaz. Kullanıcı için kural tektir: "**Select + Start: menüye dön.**"

Moonlight'ın kendi çıkış kombinasyonu Start + Select + LB + RB'dir **(DOĞRULANMADI)**. Bu tuşlar 1 saniyeden uzun basılı tutulursa uygulama tümüyle kapanır.

**Risk:** 2,4 GHz alıcılı pad'in Rehber tuşunun Linux'ta `BTN_MODE` olarak görünüp görünmediği **(DOĞRULANMADI)**. Görünmüyorsa hızlı menü için yedek bir kombinasyon gerekir (Karar 7).

---

## 8. Tam ekran siteler

### 8.1 Tarayıcı ve açılış

- Firefox Flatpak kullanılır. Her site için ayrı profil: `/home/oyuncu/.var/app/org.mozilla.firefox/los-profiller/<id>`. Profil fiziksel olarak `UYGULAMALAR` bölümündedir.
- Ayrı profil şunları sağlar: siteye özel yakınlaştırma, kaldırınca yalnızca o sitenin girişinin silinmesi ve ileride gerekirse siteye özel tarayıcı kimliği.
- Açılış komutu: `--kiosk --no-remote --profile PROFİL ADRES`. Profil yolunun sandbox içinden aynı yolla görünmesi **(DOĞRULANMADI)**.
- `user.js` şablonu (`ROOT/usr/local/share/oyun-os/firefox-user.js`) her açılışta uygulanır. Bütün tercih adları **(DOĞRULANMADI)**:

  ```
  browser.shell.checkDefaultBrowser=false        browser.sessionstore.resume_from_crash=false
  datareporting.policy.dataSubmissionEnabled=false   toolkit.telemetry.reportingpolicy.firstRun=false
  media.eme.enabled=true                         media.gmp-widevinecdm.enabled=true
  media.gmp-widevinecdm.visible=true             media.autoplay.default=0
  media.av1.enabled=false                        media.ffmpeg.vaapi.enabled=true
  browser.cache.disk.capacity=262144             full-screen-api.warning.timeout=0
  signon.rememberSignons=false                   permissions.default.desktop-notification=2
  layout.css.devPixelsPerPx="<katalogdaki yakinlastirma>"
  ```

### 8.2 Widevine, DRM ve çözünürlük

- Firefox, Widevine'i ilk DRM'li oynatmada kendisi indirir **(DOĞRULANMADI)**. Bileşen profil klasörüne (`gmp-widevinecdm/`) iner ve kalıcıdır. İlk oynatma internet ister ve birkaç saniye gecikebilir.
- Linux tarayıcılarında Widevine yalnızca yazılım düzeyindedir (L3). Beklenen en yüksek çözünürlükler:

| Site | DRM | Beklenen en yüksek |
|---|---|---|
| YouTube | Yok (ücretli filmler dışında) | 1080p (televizyonun sınırı). VP9 donanımla çözülür. |
| Netflix | Widevine L3 | 720p. Bazı kaynaklar güncel Firefox ve Chrome ile 1080p diyor **(DOĞRULANMADI, kaynaklar çelişiyor)** |
| Disney+ | Widevine L3 | 720p, sıkça 480p **(DOĞRULANMADI)** |
| Prime Video | Widevine L3 | SD (yaklaşık 480p), en iyi ihtimalle 720p **(DOĞRULANMADI)** |

- Bu sınırlar sitelerin politikasıdır, LOS'ta düzeltilemez. Tarayıcı kimliğini değiştirmek yardım etmez **(DOĞRULANMADI)** ve yapılmaz.
- Siteler gelecekte Linux'u tümüyle engelleyebilir. Bu bir risktir.

### 8.3 Çerezler ve oturumlar

- Girişler, profildeki kalıcı çerezlerle saklanır. Yeniden başlatmada ve A/B güncellemesinde silinmez. Uygulama kaldırılınca (uyarıyla) ve `UYGULAMALAR` bölümü biçimlendirilince silinir.
- `privacy.clearOnShutdown` değiştirilmez, oturum geri yükleme kapalıdır.
- Disk şifrelenmediği için cihaza fiziksel olarak erişen biri çerezleri okuyabilir. Ev cihazı için kabul edilmiştir.
- Netflix gibi siteler her profili ayrı bir cihaz olarak sayabilir. Kaldırıp yeniden kurmak yeni bir cihaz demektir.

### 8.4 YouTube

Varsayılan: masaüstü sitesi, fare kipi, 1,5 kat yakınlaştırma, `k`/`j`/`l`/`f` kısayolları **(DOĞRULANMADI)**.

Alternatif: `youtube.com/tv` gamepad'e çok daha uygundur, ama TV tarayıcı kimliği ister. Bu kullanım koşulları açısından risklidir **(DOĞRULANMADI)** (Karar 6).

---

## 9. Güvenlik

| Kural | Nasıl sağlanır |
|---|---|
| Gereksiz root yok | Yeni root parçaları yalnızca şunlardır: `oyun-disk mount` (zaten root'tur), bir udev kuralı ve tek satırlık bir nftables kuralı. Kurma, kaldırma, güncelleme, açma, köprü ve ekran oyuncu olarak çalışır. Yeni kodda `sudo` ve `pkexec` geçmez, bunu bir test arar. |
| Kurulum yetkisi | Kullanıcı kipindeki Flatpak root ve polkit istemez. `flatpak-system-helper` kullanılmaz. |
| Yalnızca katalog | Komut satırı katalogda olmayan kimliği reddeder, kaynak süzgeci de engeller. Arayüzde serbest arama yoktur. |
| İmza | Flathub GPG anahtarı imaj içinde gelir ve özeti sabitlenmiştir. `--no-gpg-verify` yasaktır. |
| Sandbox | Her uygulama bubblewrap ile ayrı ad alanlarında çalışır. Katalogdaki `izinler` yalnızca daraltır: ev ve kök dosya sistemine erişim kaldırılır, `org.freedesktop.Flatpak` ile konuşma yasaklanır (bu yasak `flatpak-spawn --host` ile sandbox'tan kaçışı kapatır). Fare kipindeki uygulamalar yalnızca GPU aygıtını görür **(DOĞRULANMADI, `--nodevice=all --device=dri` sırası)**. Kurulumdan sonra izinler denetlenir. |
| Aygıt izni | Joystick'ler systemd'nin `uaccess` kuralıyla etkin oturuma açılır **(DOĞRULANMADI, Debian 13)**. `/dev/uinput` için `KERNEL=="uinput", SUBSYSTEM=="misc", TAG+="uaccess", OPTIONS+="static_node=uinput"` (dosya 71 numaralıdır; uaccess 73'te uygulanır). Ek bir grup üyeliği gerekmez. |
| Ağ | Gelen bağlantılar şimdiki gibi kapalıdır. Yalnızca yerel ağdan mDNS kabul edilir: `ip saddr @local_networks udp dport 5353 accept`. Uygulamalar dışarıya bağlanabilir. |
| Bilinen sınırlar | 1) X11'de her istemci başka bir pencerenin tuşlarını okuyabilir ve tuş gönderebilir. Bu, Wayland'e geçmeden kapanmaz. 2) Parolasız sudo: sandbox'tan kaçan biri root olur (Karar 10). 3) Kodi eklentileri güvenilmeyen kod çalıştırabilir. 4) Spotify paketi topluluk tarafından yapılır **(DOĞRULANMADI)**. |
| Gizlilik | Ekran klavyesiyle yazılan metin günlüğe ve dosyaya yazılmaz (test). İş günlüklerinde yalnızca kimlik, süre ve hata kodu bulunur. |
| Depo | Üçüncü taraf logo yoktur, uygulama adları düz yazıdır. Özel anahtar denetimi `tests/ssh.bats` içinde zaten var. |

---

## 10. Performans ve bellek

### 10.1 Bellek bütçesi (4 GB)

Tahminlerin hepsi **DOĞRULANMADI**, Görev 18 ölçer.

| Kalem | Tahmin |
|---|---|
| Çekirdek, systemd, NetworkManager, PipeWire, sshd, tmpfs kök katmanı, Xorg, Openbox | 0,5–0,7 GB |
| ES-DE (arkada bekler) | 0,25–0,4 GB |
| **Menü durumu (mevcut ölçüt)** | **< 1,5 GiB**: `tests/smoke.sh` içindeki `memory_ok` |
| Başlatıcı ve köprü | yaklaşık 50 MB |
| Kodi / VLC / Spotify / Moonlight | 0,25–0,4 / 0,1–0,2 / 0,3–0,5 / 0,15–0,3 GB |
| Firefox + yayın sitesi | 0,7–1,2 GB |
| İndirme işi (arkada) | en çok 400 MB (`MemoryMax`) |
| **Hedef (uygulama açıkken)** | **toplam ≤ 3,2 GiB, zram kullanımı < 500 MB** |

Kurallar:

- **Oyun ile uygulama aynı anda açık olmaz.** ES-DE açtığı programı bekler, Kapat akışı süreçleri `flatpak ps` ile doğrular, köprü yalnızca uygulama oturumunda çalışır.
- Arkadaki indirme bir uygulama sayılmaz. Oyun sırasında düşük öncelikle sürer (Karar 3).
- `app.slice` için sınır yüzde olarak verilir: `MemoryHigh=55%`, `MemoryMax=65%`. Böylece RAM 12 GB'a çıkınca sınır kendiliğinden büyür. Bellek yetmezse yalnızca uygulama kapanır, ES-DE ve X ayakta kalır, ekranda BELLEK yazar. Flatpak'ın kapsam birimlerini `app.slice` altına koyup koymadığı **(DOĞRULANMADI)**, Görev 1'de ölçülür.
- Firefox varsayılanlarıyla bütçe aşılırsa `dom.ipc.processCount` düşürülür. Bu ancak ölçümden sonra yapılır.
- zram'ın açık olup olmadığı `swapon --show` ile doğrulanır. `systemd-zram-generator`'ın varsayılan boyutu **(DOĞRULANMADI)**.

### 10.2 Donanımla video çözme (HD 620, Kaby Lake)

| Kodek | Donanım desteği (web kaynağına göre; cihazda DOĞRULANMADI) | Kullanan |
|---|---|---|
| H.264 | Var | Netflix, Disney+, Prime, Moonlight, yerel videolar |
| HEVC 8/10 bit | Var | Moonlight (önerilir), yerel videolar |
| VP9 8/10 bit | Var | YouTube |
| AV1 | **Yok** | YouTube gönderebilir. Firefox'ta `media.av1.enabled=false` ile kapatılır. |

- Flatpak uygulamaları, sistemdeki `intel-media-va-driver` paketini değil, runtime'ın kendi VA-API uzantısını kullanır **(DOĞRULANMADI: `org.freedesktop.Platform.VAAPI.Intel`)**.
- Firefox'ta X11 üzerinde VA-API, EGL ve ffmpeg uzantısı ister **(DOĞRULANMADI)**. Doğrulama gerçek laptopta, oynatma sırasında `intel_gpu_top` ile yapılır (yalnızca test için).
- DRM'li içerikte Widevine çözmeyi yazılımla yapabilir **(DOĞRULANMADI)**. 720p H.264'ü iki çekirdeğin taşıması beklenir, işlemci yükü ölçülür.
- Moonlight için öneri: 1080p60, HEVC, Wi-Fi'de yaklaşık 20 Mbit/s.
- İndirme ve kurma CPU'yu yorar (özet hesabı, sıkıştırma çözme). Nice 19, IO idle ve `CPUWeight=idle` menünün akıcı kalmasını sağlar.
- Kapak kapalıyken 30 dakika YouTube ve Netflix sırasında sıcaklık ölçülür.

---

## 11. Hata mesajları

| Kod | Ne zaman | Ekranda | Düğmeler | Sistem ne yapar |
|---|---|---|---|---|
| AG_YOK | Başlamadan önce internet yok | İnternet yok. Wi-Fi'yi kontrol et. | Tekrar dene · Geri | İş kuyruğa alınmaz |
| BAGLANTI_BEKLENIYOR | Yeniden deneme arası | Bağlantı bekleniyor… | İptal | 10/30/60 sn bekler |
| BAGLANTI_KOPTU | 3 deneme bitti | Bağlantı koptu. İnen kısım saklandı. | Devam et · Geri | Nesneler depoda kalır |
| SUNUCU | Bağlantı var, Flathub yanıt vermiyor | Uygulama sunucusuna ulaşılamıyor. Sonra tekrar dene. | Tekrar dene · Geri | |
| SAAT | TLS tarih hatası | Cihazın saati yanlış. | Tekrar dene | Saat eşitlemesi beklenir |
| DOGRULAMA | İmza veya özet tutmuyor | İndirilen dosya doğrulanamadı. | Tekrar dene · Geri | Kurmaz, `repair` çalıştırır |
| YER_YOK | Yer yetmez | Yer yetmiyor. 1,2 GB gerekli, 0,8 GB boş. | Uygulama kaldır · Geri | En büyük uygulamaları listeler |
| ALAN_YOK | `UYGULAMALAR` bağlı değil | Uygulama alanı bulunamadı. Cihazı yeniden başlat. | Geri | Hiçbir yere yazmaz |
| SIRADA | Başka bir iş sürüyor | Sırada. Önce Kodi iniyor. | Geri | |
| YARIM | Elektrik kesintisinden sonra | İndirme yarım kaldı. | Devam et · Vazgeç | |
| KALDIRILAMADI | Kaldırma başarısız | Kaldırılamadı. Yeniden başlatıp tekrar dene. | Geri | Günlüğe yazar |
| DESTEKLENMIYOR | Uygulama katalogda yok | Bu uygulama artık desteklenmiyor. | Kaldır · Geri | Açılmaz |
| ACILMADI | Pencere 60/120 sn'de gelmedi | Uygulama açılamadı. Tekrar dene. | Tamam | Kapat akışını çalıştırır |
| YANIT_YOK | Kapatırken yanıt yok | Uygulama yanıt vermiyor, kapatılıyor… | yok | `flatpak kill`, sonra SIGKILL |
| KAPANDI | Uygulama beklenmedik şekilde kapandı | Uygulama kapandı. | Tamam (3 sn sonra menü) | |
| BELLEK | Bellek yetmediği için kapatıldı | Bellek yetmedi, uygulama kapatıldı. | Tamam | |
| GAMEPAD_YOK | Köprü pad bulamadı | Gamepad bulunamadı. Gamepad'i aç. | yok (bekleme ekranında) | 2 sn'de bir arar |
| GENEL | Başka bir hata | Bir sorun oldu. Tekrar dene. (Kod: …) | Tekrar dene · Geri | `durum/gunluk/` |

Bilgi yazıları: "Hazırlanıyor…", "İndiriliyor… 380 MB / 900 MB", "Kalan yaklaşık 3 dk", "Arka planda iniyor", "Hazır", "Kaldırıldı", "İlk açılış biraz uzun sürebilir", "İlk videoda bileşen iner, biraz bekle", "Yer azaldı".

Ekran yazıları Türkçe karakterlerle, DejaVu yazı tipiyle çizilir.

---

## 12. Test planı

### 12.1 Birim testleri (CI, `.github/workflows/testler.yml`, internetsiz)

- **bats** (mevcut düzende): `tests/disk.bats` ve `tests/apply.bats` (yeni bölüm), `tests/katalog.bats`, `tests/uygulama.bats` (udev kuralı, birim dosyaları, nft ile mDNS), `tests/systems.bats` (Uygulamalar sistemi), `tests/session.bats` (sistem listesine bağlantı).
- **pytest** (`tests/uygulama/test_*.py`): katalog, liste, iş kuyruğu, kurtarma, site profilleri, oturum (sahte uygulama ve sahte pencere yöneticisiyle), gamepad mantığı, ekran mantığı. Testler `DepoSahte` ve saatin, bağlantının, boş yerin sahteleriyle çalışır. `gi`, `evdev` ve `pygame` içe aktarılmaz.
- **Durağan denetimler:** depoda `sudo`, `pkexec` ve `no-gpg-verify` aranır; katalog klasörlerinde resim aranır; `python3 -m py_compile` çalışır; mevcut `shellcheck` sürer.

### 12.2 Sanal makine (`build/test-vm.ps1`, 120 GB disk, NAT ile internet)

| Senaryo | Nasıl |
|---|---|
| İlk açılışta altı bölüm | `findmnt /var/lib/oyun-uygulama`, `findmnt /home/oyuncu/.var/app` |
| Gerçek kurulum | `tests/vm/uygulama-kur.sh` SSH ile çalışır (smoke.sh gibi): VLC kurulur, ilerleme hiç geri gitmez, uygulama açılır, kaldırılır, `veri/` boş kalır |
| İnternet kesilmesi | İndirirken `VBoxManage controlvm OyunOS-Test setlinkstate1 off`, 20 sn sonra `on`: iş kaldığı yerden sürer |
| Elektrik kesilmesi | Kurarken `VBoxManage controlvm OyunOS-Test poweroff`: açılışta "Yarım kaldı" görünür, Devam et ile biter |
| Disk dolu | `fallocate` ile `UYGULAMALAR` doldurulur: YER_YOK görünür, `persistence` ve `OYUNLAR` yazılabilir kalır |
| A/B | Plandaki Görev 4 adım 7 gibi: A yuvası B'ye kopyalanır, `yuva=B` yapılır. Uygulamalar ve Firefox profili durur, açılır. Sonra A'ya dönülür, aynı denetim yapılır. |
| Gamepad | `tests/vm/sanal-gamepad.py` uinput ile sahte bir `045e:028e` üretir. Doğal kipte tuşlar sanal pad'den gelir, Rehber gelmez. Fare kipinde `xdotool getmouselocation` değişir. Select + Start 1 sn uygulamayı kapatır. |
| Donma | `kill -STOP` ile dondurulan uygulama, Menüye dön ile en çok 10 sn'de kapanır |
| Köprü çökmesi | `kill -9 oyun-gamepad`: pad serbest kalır, ES-DE tuş alır |
| Menüde artık süreç yok | smoke testi: menüdeyken `flatpak ps` boş, `oyun-gamepad` etkin değil |
| Tuşsuz baştan sona | Sanal gamepad ile listeden VLC kurulur, açılır, kapatılır, kaldırılır |

### 12.3 Yalnızca gerçek laptopta (`docs/lenovo-test.md`'ye yeni bölüm)

- 2,4 GHz alıcılı pad'in Rehber tuşu ve 1 sn'lik Select + Start; ikinci pad ve Bluetooth pad.
- Televizyonda 1080p'de yazıların okunması (yakınlaştırma 1,5 uygun mu).
- VA-API: YouTube 1080p60 (VP9), Kodi'de HEVC 10 bit dosya, Moonlight HEVC. `intel_gpu_top` ile bakılır, düşen kare sayılır.
- Netflix, Disney+ ve Prime: Widevine'in inmesi, gerçek çözünürlük (Netflix'te Ctrl+Shift+Alt+D, **DOĞRULANMADI**). Hesap gerekir.
- Uygulamaların sesinin HDMI'dan gelmesi.
- Uygulama açıkken bellek (`free -m`, zram) ve 30 dakikada sıcaklık.
- Moonlight'ın bilgisayarı ev ağında kendiliğinden bulması (mDNS).
- Spotify Connect: telefondan konsolu seçmek.
- Ekran klavyesiyle Netflix'e giriş.

---

## 13. Uygulama görevleri

Ortak kurallar:

- Önce testi yaz, başarısız olduğunu gör, sonra kodu yaz, testin geçtiğini gör.
- Bash'te `set -euo pipefail` ve shellcheck uyarısız; Python'da yalnızca stdlib, `gi`, `evdev` ve `pygame`.
- Ekran yazıları Türkçe ve kısa.
- `ROOT` = `live/config/includes.chroot`.
- Her görev ayrı commit'tir.

Sıra: 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10 → 11 → 12 → 13 → 14 → 15 → 16 → 17 → 18 → 19 → 20.

---

### Görev 1: Ölçüm ve doğrulama (ürün kodu yok)

**Amaç:** Mimariyi etkileyen DOĞRULANMADI maddeleri ölçmek.

**Dosyalar:** Oluştur `docs/uygulamalar-olcum.md`.

**Yapılacak:** Test makinesinde (`build/test-vm.ps1 -Fresh`), geçici olarak `apt install flatpak gir1.2-flatpak-1.0 python3-gi` kurulur. 24 GiB'lık bir ext4 dosyası `/var/lib/oyun-uygulama` altına bağlanır. `FLATPAK_USER_DIR=/var/lib/oyun-uygulama/flatpak` ile:

1. Debian 13'teki paket adları ve sürümleri: `flatpak`, `gir1.2-flatpak-1.0`, `python3-evdev`, `python3-pygame`, `xdotool`, `wmctrl`.
2. Flathub tanımının adresi ve SHA256'sı.
3. Beş Flatpak kimliği; indirme ve kurulu boyutlar; hangi runtime dallarını istedikleri.
4. Her birinin `WM_CLASS` değeri (`xprop`) ve tam ekran davranışı.
5. `flatpak run` ile görüntü, ses ve gamepad çalışıyor mu; portal gerekiyor mu.
6. Python GI ile ilerleme sinyalleri ve boyut alanları (küçük bir betikle).
7. Süzgeç sözdizimi.
8. `--nodevice=all --device=dri` ile Firefox açılıyor mu ve video çözüyor mu.
9. `--kiosk --profile` ile profil yolu.
10. Flatpak'ın kapsam biriminin adı ve hangi slice'ta olduğu.
11. `flatpak ps` sütunları; `flatpak info --show-permissions`.
12. ES-DE'nin `<theme>` değeri olarak uygun ad.
13. Kullanıcı birimlerinde `MemoryMax` ve `CPUWeight=idle` çalışıyor mu.

**Arayüz:** yok.
**Önce yazılacak test:** yok.
**Kabul:** Her madde "değer + komut + çıktı" biçiminde yanıtlanmıştır. Bu belgeden sapma varsa mimari belge ve katalog güncellenmiştir.

---

### Görev 2: UYGULAMALAR bölümü

**Dosyalar:** Değiştir `ROOT/usr/local/sbin/oyun-disk`, `tests/disk.bats`, `tests/apply.bats`, `tests/smoke.sh`, `build/test-vm.ps1`.

**Arayüz:**
- `wanted` dizisi: `"LOS-B 3 2560" "persistence 4 6144" "UYGULAMALAR 5 <boyut>" "OYUNLAR 6 3584"`. Boyut 24576 MiB'dır; disk 64 GiB'tan küçükse 6144 MiB.
- Bilinmeyen bölüm kalıbı: `LOS-EFI|LOS-A|(yeni-)?(LOS-B|persistence|UYGULAMALAR|OYUNLAR)`.
- `format`: `UYGULAMALAR` için `mkfs.ext4 -q -F -m 0 -L uygulamalar`.
- `oyun-disk mount`, mevcut oyun bağlamasından **önce** şunları yapar: canlı ortam diskindeki `UYGULAMALAR` bölümüne `fsck.ext4 -p`; `mount -t ext4 -o nosuid,nodev,noatime` ile `/var/lib/oyun-uygulama` altına bağlama; `flatpak` `veri` `durum` `tmp` klasörlerini `1000:1000` sahipliğiyle oluşturma (özyinelemesiz); `mkdir -p /home/oyuncu/.var/app`; `mount --bind /var/lib/oyun-uygulama/veri /home/oyuncu/.var/app`. Bölüm yoksa bunlar atlanır, oyun bağlaması yine yapılır. Sonuç 0'dır.
- `build/test-vm.ps1`: `$usbSize = 120034123776`.

**Önce yazılacak testler:**
- `disk.bats`, 120 GiB'lık disk: `plans the app partition before the game partition` (beklenen: `disk /dev/sdb`, `create 3 LOS-B`, `create 4 persistence`, `create 5 UYGULAMALAR`, `create 6 OYUNLAR`); `uses a 6 GiB app partition on a disk below 64 GiB`; `formats an interrupted yeni-UYGULAMALAR`; `skips when partition 5 is an old OYUNLAR`. Mevcut `stick` yardımcısı 120 GiB yapılır.
- Yeni `mount` testleri, sahte `mount`, `fsck.ext4` ve `findmnt` ile: `mounts the app partition with nosuid,nodev,noatime`, `binds app data into the home folder`, `without the app partition only the games are mounted`.
- `apply.bats`: bölüm adları `LOS-EFI LOS-A LOS-B persistence UYGULAMALAR OYUNLAR`; `p5` ext4, etiketi `uygulamalar`.
- `smoke.sh`: `five_partitions` altı bölümü bekler; yeni denetim `app partition is mounted`.

**Kabul:** bats geçer. Sanal makinede `findmnt` iki bağlamayı da gösterir; `/home/oyuncu/.var/app/deneme` yeniden başlatmadan sonra durur; `-ExtraDisk` ile ikinci diskin SHA256'sı değişmez.

---

### Görev 3: Paketler ve imaj

**Dosyalar:**
- Değiştir: `live/config/package-lists/konsol.list.chroot` (+`flatpak`, `ca-certificates`, `systemd-timesyncd`, `python3`, `python3-gi`, `gir1.2-flatpak-1.0`, `python3-evdev`, `python3-pygame`, `xdotool`, `wmctrl`; adlar Görev 1'deki ölçüme göre), `build/build-live.sh`, `build/checksums.sha256`, `live/config/hooks/normal/0510-services.hook.chroot` (`mkdir -p /var/lib/oyun-uygulama`), `tests/image.bats`.
- Oluştur: `ROOT/etc/modules-load.d/uinput.conf` (`uinput`), `ROOT/etc/udev/rules.d/71-oyun-uinput.rules`, `ROOT/etc/profile.d/oyun-uygulama.sh` (SSH ile girildiğinde `FLATPAK_USER_DIR`), `tests/uygulama.bats`.

**Arayüz:** İmajda `/usr/local/share/oyun-os/flathub.flatpakrepo` bulunur. `build-live.sh` bu dosyayı ES-DE ile aynı yöntemle indirir: `curl -fL`, ardından `sha256sum --check --ignore-missing`.

**Önce yazılacak testler:**
- `image.bats`: `flatpak and the app tools are in the image` (dosyalar: `/usr/bin/flatpak`, `Flatpak-1.0.typelib`, `/usr/bin/xdotool`, `/usr/bin/wmctrl`, evdev ve pygame modül klasörleri, `/etc/ssl/certs/ca-certificates.crt`); `the Flathub definition matches the pinned checksum`; `the app mount point exists`. Mevcut yüzde 80 doluluk testi sürer.
- `uygulama.bats`: `uinput is given to the active session`.

**Kabul:** `imaj` CI'ı geçer. Yuva A yüzde 80'in altında kalır.

---

### Görev 4: Katalog ve menü girdileri

**Dosyalar:** Oluştur `ROOT/usr/local/share/oyun-os/katalog.json` (Bölüm 5.1, Görev 1 değerleriyle), `ROOT/usr/local/share/oyun-os/uygulamalar/*.uyg` (9 dosya), `tests/katalog.bats`.

**Arayüz:** Bölüm 5.1 ve 5.2.

**Önce yazılacak testler** (`jq` ile): `the catalog has format 1`; `ids are unique and short`; `site addresses use https`; `permissions only narrow the sandbox`; `every entry has a menu file and every menu file an entry`; `the manage entry exists`; `no image files in the app folders`.

**Kabul:** Testler geçer. `systems.bats` henüz değişmez.

---

### Görev 5: Python iskeleti, katalog okuyucu, `liste`

**Dosyalar:**
- Oluştur: `ROOT/usr/local/bin/oyun-uygulama`, `ROOT/usr/local/lib/oyun-uygulama/oyunuyg/{__init__,sabitler,katalog,alan,depo,depo_sahte,cli}.py`, `tests/uygulama/test_katalog.py`, `tests/uygulama/test_liste.py`.
- Değiştir: `.github/workflows/testler.yml` (+`python3 python3-pytest`, `python3 -m pytest tests/uygulama`), `build/build-live.sh` (aynı pytest satırı).

**Arayüz:**
- Ortam değişkenleri: `OYUN_UYGULAMA_KOK` (varsayılan `/var/lib/oyun-uygulama`), `OYUN_UYGULAMA_KATALOG`, `OYUN_UYGULAMA_DEPO=sahte|flatpak`.
- `Depo` arayüzü: `kaynak_hazirla(tanim, suzgec)`, `kurulu(flatpak_id) -> bool`, `boyut(flatpak_id) -> int`, `kur(flatpak_id, ilerleme, iptal)`, `kaldir(flatpak_id, veri_sil)`, `kullanilmayanlari_kaldir()`, `guncellenebilir() -> list`, `guncelle(idler, ilerleme, iptal)`, `izin_uygula(flatpak_id, izinler)`, `izinler(flatpak_id) -> str`, `onar()`. Hata: `DepoHatasi(kod, ileti)`.
- `liste --json` (Bölüm 3.4); `yer --json`; çıkış kodları.

**Önce yazılacak testler:** `boş kurulumda sekiz uygulama "yok"`; `site, tarayıcı ve profil varsa "kurulu"`; `profil var tarayıcı yoksa "yarim"`; `katalogda olmayan kurulu uygulama "desteklenmiyor"`; `bölüm bağlı değilse her komut 7 ile çıkar ve hiçbir dosya oluşturmaz`; `bilinmeyen biçimli katalog reddedilir`.

**Kabul:** pytest CI'da geçer.

---

### Görev 6: İş kuyruğu ve çalıştırıcı

**Dosyalar:** Oluştur `oyunuyg/isler.py`, `ROOT/etc/systemd/user/oyun-uygulama-is.service` (Bölüm 3.5), `tests/uygulama/test_isler.py`. Değiştir `cli.py` (`kur`, `kaldir`, `guncelle`, `iptal`, `durum`, `_is`), `tests/uygulama.bats` (`systemd-analyze verify` varsa).

**Arayüz:**
- Bölüm 3.3'teki dosyalar. Yazma her zaman şu sırayla yapılır: tmp dosyası, fsync, rename.
- `fcntl.flock` ile kilit; tek çalıştırıcı.
- Yeniden deneme 10, 30, 60 sn.
- Hata sınıflandırma sırası: bağlantı yoksa AG_YOK/BAGLANTI_KOPTU; boş yer eşiğin altındaysa YER_YOK; iletide imza geçiyorsa DOGRULAMA; değilse GENEL.
- İptal: SIGUSR1.
- Site kurulumu: tarayıcı kurulu değilse önce o kurulur. Site kaldırma: son siteyse tarayıcı da kaldırılır.

**Önce yazılacak testler** (`DepoSahte` ile): `başarılı kurulumda durum sırası hazirlaniyor→indiriliyor→kuruluyor→bitti`; `aynı kurulum iki kez istenince tek iş`; `bağlantı hatasında 3 deneme sonra BAGLANTI_KOPTU`; `ön denetimde yer yoksa depo çağrılmaz`; `ENOSPC YER_YOK olur ve kullanılmayanlar temizlenir`; `iptal sonrası sıradaki iş başlar`; `site için tarayıcı bir kez kurulur`; `başka site varken tarayıcı kalır`; `son site kaldırılınca tarayıcı kaldırılır`; `ilerleme saniyede en çok 2 kez yazılır`; `kurulumdan sonra izinler uygulanır; host izni kalırsa uygulama kaldırılır`.

**Kabul:** Testler geçer. Birim dosyası doğrulanır.

---

### Görev 7: Gerçek Flatpak bağdaştırıcısı

**Dosyalar:** Oluştur `oyunuyg/depo_flatpak.py`, `tests/uygulama/test_depo_flatpak_yardimcilar.py`, `tests/vm/uygulama-kur.sh`.

**Arayüz:**
- `Depo`'yu libflatpak ile uygular: `Flatpak.Installation.new_for_path(FLATPAK_USER_DIR, True)`.
- İlerleme: transaction ve `new-operation` sinyali. Hazırlık aşamasında yer denetimi.
- İptal: `Gio.Cancellable`.
- `override`, `uninstall --delete-data`, `uninstall --unused`, `repair` ve `info` için `flatpak --user` komutu.
- Süzgeç katalogdan üretilir. Diller `tr;en`.

**Önce yazılacak testler:** Saf yardımcılar: `ref metni`, `süzgeç metni katalogdan üretilir`, `hata iletisi sınıflandırması`, `toplam yüzde hesabı`. Sanal makine betiği: VLC kurulur, yüzde hiç geri gitmez; `flatpak --user list`; uygulama açılır ve kapanır; kaldırılınca `veri/org.videolan.VLC` silinmiş olur; bağlantı kesme senaryosu; A/B senaryosu.

**Kabul:** Sanal makine betiği geçer. İşin bellek tepe değeri 400 MB'ın altındadır.

---

### Görev 8: Yarım iş kurtarma

**Dosyalar:** Oluştur `oyunuyg/onar.py`, `ROOT/etc/systemd/user/oyun-uygulama-onar.service`, `tests/uygulama/test_onar.py`. Değiştir `0510-services.hook.chroot` (`systemctl --global enable oyun-uygulama-onar.service`).

**Arayüz:** `oyun-uygulama onar`, Bölüm 6.6'daki adımlar. Ekran **Devam et** için `kur`, **Vazgeç** için `vazgec ID` çağırır.

**Önce yazılacak testler:** `çalışır durumda kalmış iş yarim olur ve repair bir kez çağrılır`; `kuyrukta yalnız yarım iş kalır`; `tmp boşaltılır`; `vazgeç yarım ref'i kaldırır`; `kurulu bütün katalog uygulamalarına izinler yeniden uygulanır`; `bitmiş işte hiçbir şey yapılmaz`.

**Kabul:** Sanal makinede kurulum sırasında `poweroff` yapılır. Açılışta liste "Yarım kaldı" gösterir, Devam et ile kurulum biter.

---

### Görev 9: Site profilleri

**Dosyalar:** Oluştur `oyunuyg/site.py`, `ROOT/usr/local/share/oyun-os/firefox-user.js`, `tests/uygulama/test_site.py`.

**Arayüz:** `profil_olustur(kayit)` klasörü ve `user.js`'i yazar. `komut(kayit) -> argv` (Bölüm 8.1).

**Önce yazılacak testler:** `user.js zorunlu tercihleri içerir`; `yakınlaştırma katalogdan gelir`; `argv kiosk, profil ve katalogdaki adresi içerir`; `profil veri klasörü altındadır`; `adres katalog dışından verilemez`.

**Kabul:** Sanal makinede YouTube tam ekran ve çerçevesiz açılır. Yeniden başlatmadan sonra profil durur.

---

### Görev 10: Başlatıcı (`ac`, `menu`) ve kapatma

**Dosyalar:** Oluştur `oyunuyg/oturum.py`, `oyunuyg/pencere.py`, `oyunuyg/pencere_x11.py`, `tests/uygulama/test_oturum.py`. Değiştir `cli.py`.

**Arayüz:** Bölüm 6.2 ve 6.3; `oturum.json`, `olay.sock`, `kontrol.sock`; çıkış kodları 0, 4, 10, 11. Bekleme süreleri `sabitler.py` içindedir ve testler bunları kısaltabilir.

**Önce yazılacak testler** (sahte uygulama betikleri ve sahte `Pencere` ile): `uygulama kendisi kapanınca köprü durur, oturum dosyası silinir`; `kapat olayı nazik kapatır`; `TERM'i yok sayan uygulama flatpak kill ile, o da olmazsa SIGKILL ile kapanır`; `pencere gelmezse 10 ile çıkar ve uygulama kapanır`; `ölü pid'li eski oturum temizlenir`; `başlatıcıya SIGTERM gelince temizlik yapılır`; `menu @yonet ekranı açar`; `menu kurulu olmayan için ekranı o uygulamada açar`; `yazılan metin günlüğe geçmez`.

**Kabul:** Testler geçer. Sanal makinede VLC menüden açılır ve kapatılır.

---

### Görev 11: Gamepad köprüsünün mantığı

**Dosyalar:** Oluştur `oyunuyg/gamepad_mantik.py`, `tests/uygulama/test_gamepad_mantik.py`.

**Arayüz:** `Kopru(kip, tuslar)`, `olay(tur, kod, deger, zaman) -> [Eylem]`, `tik(zaman) -> [Eylem]`, `kip_degistir(kip) -> [Eylem]`. Eylemler: `SanalPad`, `Fare(dx, dy)`, `Teker`, `Tus(ad, basili)`, `Bildir(metin)`.

**Önce yazılacak testler:** `doğal kipte Rehber hiç aktarılmaz`; `Rehber kısa basış rehber bildirir`; `Select+Start 1,0 sn tutulunca bir kez kapat`; `0,9 sn'de bırakılırsa hiçbir şey`; `fare kipinde ölü bölge içinde hareket yok`; `RT imleci yavaşlatır`; `katalog tuşları doğru tuşa dönüşür`; `menu kipinde uygulamaya hiçbir şey gitmez, yönler bildirilir`; `kip değişince basılı kalan tuşlar bırakılır`.

**Kabul:** Testler geçer.

---

### Görev 12: Köprünün aygıt katmanı ve servisi

**Dosyalar:** Oluştur `ROOT/usr/local/bin/oyun-gamepad`, `oyunuyg/gamepad_aygit.py`, `ROOT/etc/systemd/user/oyun-gamepad.service`, `tests/vm/sanal-gamepad.py`. Değiştir `tests/uygulama.bats`.

**Arayüz:**
- Joystick'ler yakalanır: `BTN_SOUTH` ve `ABS_X` olan aygıtlar, 2 sn'de bir aranır.
- Her biri için aynı kimlikli sanal pad açılır. Ayrıca sanal fare ve sanal klavye açılır.
- Soketler: `kontrol.sock` ve `olay.sock`. İzleme sinyali `NOTIFY_SOCKET` üzerinden `WATCHDOG=1`.
- Çıkışta yakalama bırakılır.

**Önce yazılacak testler:** `birimde ExecCondition ve WatchdogSec var` (bats). Sanal makinede `sanal-gamepad.py` ile: `oturum yokken servis başlamaz`; `doğal kipte tuşlar sanal pad'den gelir, Rehber gelmez`; `fare kipinde imleç hareket eder`; `kill -9 sonrası pad serbest kalır`.

**Kabul:** Sanal makine senaryoları geçer. Kodi'nin sanal pad'i Xbox 360 olarak tanıması gerçek laptopta (Görev 20) doğrulanır.

---

### Görev 13: Hızlı menü, ekran klavyesi, bekleme ekranı

**Dosyalar:** Oluştur `ROOT/usr/local/bin/oyun-uygulamalar`, `oyunuyg/ekran_mantik.py`, `oyunuyg/ekran/{ortak,hizli,klavye,bekle}.py`, `tests/uygulama/test_hizli_mantik.py`, `tests/uygulama/test_klavye_mantik.py`.

**Arayüz:**
- `--hizli ID`: stdin'den satır satır `yukari`, `asagi`, `sol`, `sag`, `tamam`, `geri` okur. stdout'a `devam`, `menu`, `fare`, `yaz <base64>` ya da `vazgec` yazar.
- `--bekle METİN`: SIGTERM gelene kadar tam ekran yazı gösterir.

**Önce yazılacak testler:** `ilk odak Devam et`; `geri devam döndürür`; `klavyede ğ, @ ve Büyük çalışır`; `Gönder metni base64 ile verir`; `Vazgeç metni atar`.

**Kabul:** Sanal makinede ekran görüntüsü alınır, Türkçe karakterler doğru çizilir.

---

### Görev 14: Uygulamalar ekranı

**Dosyalar:** Oluştur `oyunuyg/ekran/magaza.py`, `tests/uygulama/test_magaza_mantik.py`. Değiştir `ekran_mantik.py`, `oyun-uygulamalar` (`--uygulama ID`, parametresiz liste).

**Arayüz:**
- Ekranlar: liste (durum etiketleri, boş yer, Y = Güncelle), ayrıntı (İndir veya Aç/Kaldır), ilerleme (B = Arka planda devam, X = İptal), onay (odak Vazgeç), hata (Bölüm 11).
- Durum 500 ms'de bir kütüphaneden okunur.
- **Aç** seçilince ekran kapanır, `ac` çağrılır, bittiğinde ekran geri gelir.

**Önce yazılacak testler:** `yüklü olmayan uygulamada odak İndir`; `iş sürerken ilerleme ekranı`; `B ile çıkış işi iptal etmez`; `kaldırma onayında varsayılan Vazgeç`; `her hata kodunun yazısı ve düğmeleri tablodaki gibi`; `boş yer 2 GiB altında uyarı`.

**Kabul:** Sanal makinede sanal gamepad ile, klavye kullanmadan VLC indirilir, ilerleme görülür, açılır, kaldırılır.

---

### Görev 15: ES-DE bağlantısı

**Dosyalar:**
- Taşı: `ROOT/etc/skel/ES-DE/custom_systems/es_systems.xml` → `ROOT/usr/local/share/oyun-os/es-de/es_systems.xml`, ve `uygulamalar` sistemini ekle.
- Değiştir: `ROOT/usr/local/bin/oyun-session` (her açılışta `ln -sfn /usr/local/share/oyun-os/es-de/es_systems.xml "$HOME/ES-DE/custom_systems/es_systems.xml"`), `tests/systems.bats`, `tests/image.bats` (yol), `tests/session.bats`.

**Arayüz:**

```xml
<system>
    <name>uygulamalar</name>
    <fullname>Uygulamalar</fullname>
    <path>/usr/local/share/oyun-os/uygulamalar</path>
    <extension>.uyg</extension>
    <command>/usr/local/bin/oyun-uygulama menu %ROM%</command>
    <platform>ignore</platform>
    <theme>tools</theme>  <!-- Görev 1'de kesinleşir -->
</system>
```

**Önce yazılacak testler:** `systems.bats`'ta beklenen adlar `ayarlar gba megadrive nes psx snes uygulamalar`; `uygulamalar girdisi oyun-uygulama menu çağırır`; `session.bats`'ta `links the system list on every start` (normal bir dosyanın yerine bağlantı konur).

**Kabul:** Sanal makinede menüde "Uygulamalar" görünür. Kurulu olmayan Kodi seçilince ekran Kodi'de açılır.

---

### Görev 16: Otomatik güncelleme

**Dosyalar:** Oluştur `ROOT/etc/systemd/user/oyun-uygulama-guncelle.{service,timer}`. Değiştir `0510-services.hook.chroot` (`--global enable`), `isler.py`, `tests/uygulama/test_isler.py`.

**Arayüz:** Bölüm 6.4.

**Önce yazılacak testler:** `bağlantı yoksa, iş sürüyorsa ya da yer azsa atlanır`; `sabit_commit olan atlanır`; `sonra kullanılmayanlar temizlenir`; `3 gün art arda hata olursa liste "Güncellenemedi" gösterir`.

**Kabul:** Testler geçer. Sanal makinede `systemctl --user list-timers` zamanlayıcıyı gösterir.

---

### Görev 17: Güvenlik duvarında mDNS

**Dosyalar:** Değiştir `ROOT/etc/nftables.conf`, `tests/uygulama.bats`.

**Arayüz:** `ip saddr @local_networks udp dport 5353 accept`.

**Önce yazılacak testler:** `nft -c -f` geçer; 5353 için tek satır vardır ve `@local_networks` ile sınırlıdır; 22 numaralı kapı testi (`tests/ssh.bats`) değişmeden geçer.

**Kabul:** Gerçek ağda Moonlight bilgisayarı kendiliğinden bulur (Görev 20).

---

### Görev 18: Bellek sınırları ve smoke testi

**Dosyalar:** Oluştur `ROOT/etc/systemd/user/app.slice.d/50-oyun.conf` (yeri Görev 1'e göre), `tests/vm/bellek.sh`. Değiştir `tests/smoke.sh`.

**Arayüz:** `MemoryHigh=55%`, `MemoryMax=65%`.

**Önce yazılacak testler:** smoke.sh'a eklenecekler: `app partition is mounted`, `app data is on the app partition`, `no app or gamepad bridge runs in the menu`. `no_desktop` dpkg denetimi olarak kalır ve adı "no browser in the base system" olur.

**Kabul:** Sanal makinede sandbox içinde bellek şişiren bir test programı yalnızca kendisi kapanır, ES-DE ayakta kalır. Bütçe tablosundaki değerler ölçülüp `docs/uygulamalar-olcum.md`'ye işlenir.

---

### Görev 19: Belgeler

**Dosyalar:** Değiştir `docs/superpowers/specs/2026-12-28-oyun-os-design.md`, `docs/lenovo-test.md`, `README.md`.

**Yapılacak:**
- Tasarım belgesinde kapsam güncellenir: tarayıcı yalnızca Flatpak içinde, iç diske kurulum, `UYGULAMALAR` bölümü, bölüm adları `LOS-*`.
- Lenovo listesine Bölüm 12.3 eklenir.
- README'ye Uygulamalar, depolama ve yedek bölümleri eklenir: `UYGULAMALAR` yedeklenmez, uygulamalar yeniden iner.

**Kabul:** Belgeler kodla çelişmez.

---

### Görev 20: Gerçek laptop denemesi

**Yapılacak:** `docs/lenovo-test.md` içindeki Uygulamalar bölümü uygulanır, sonuçlar dosyaya yazılır. Rehber tuşu yoksa Karar 7'ye göre yedek kombinasyon eklenir. Çözünürlük ve RAM sonuçları Karar 11 ve Karar 14 için kullanıcıya sunulur.

**Kabul:** Bölüm 1'deki 7 ölçüt laptopta sağlanır.

---

## 14. Kullanıcıya sorulacak açık kararlar

| # | Soru | Öneri |
|---|---|---|
| 1 | Klavyesiz ayar ekranı hangi araçla yazılıyor? Uygulamalar ekranı ve ekran klavyesi onunla ortak olsun mu? | Evet, ortak olsun. Araç bilinmiyorsa Python + pygame. |
| 2 | Disk düzeni: `UYGULAMALAR` 24 GiB olsun mu? İç diske kurarken sistem yuvaları 2,5 GiB kalsın mı? `OYUNLAR` iç diskte de exFAT kalsın mı? | 24 GiB. Yuvalar ve exFAT, iç disk kurulum tasarımında karara bağlansın. |
| 3 | Oyun oynarken arkada indirme sürsün mü? | Evet, en düşük öncelikle |
| 4 | Uygulama güncellemeleri otomatik olsun mu? | Evet, günde bir kez |
| 5 | "Kaldır" girişleri ve uygulama verisini de silsin mi? | Evet, uyarıyla |
| 6 | YouTube: masaüstü sitesi mi, TV arayüzü mü (tarayıcı kimliği değiştirilerek; kullanım koşulları riski)? | Masaüstü sitesi |
| 7 | Gamepad'inizin ortasında Xbox (Rehber) tuşu var mı? Linux'ta çalışmazsa hızlı menü için yedek kombinasyon ne olsun? | Laptop testinden sonra karar verilsin |
| 8 | Spotify uygulama olarak mı kalsın, web oynatıcı mı olsun (daha az yer, aynı tarayıcı)? | Uygulama. Telefondan Spotify Connect kullanılır. |
| 9 | Kodi ve VLC için `OYUNLAR` içinde salt okunur bir `Medya` klasörü açılsın mı? | Evet (`oyun-klasor` ve `tests/systems.bats` buna göre değişir) |
| 10 | `oyuncu`'nun parolasız sudo yetkisi kaldırılsın mı? | Evet, ayrı bir görev olarak. `oyun-ayar`'daki `sudo nmtui` de değişmeli. |
| 11 | Firefox mu? Netflix veya Prime Chrome'da daha iyi çalışırsa Chrome'a geçilsin mi? | Firefox. Laptop ölçümünden sonra bakılsın. |
| 12 | Site başına ayrı profil uygun mu (ayrı girişler, ayrı silme)? | Evet |
| 13 | Uygulama simgeleri: ilk sürümde yalnızca yazılı kutular. Sonra cihazın Flathub'dan indirdiği simgeler gösterilsin mi? (Depoya yine konmaz.) | Şimdilik yalnızca yazı |
| 14 | Netflix, Disney+ ve Prime'ın Linux'ta 720p/480p ile sınırlı olması kabul edilebilir mi? LOS bunu düzeltemez. | Kabul. Yüksek çözünürlük için televizyonun kendi uygulaması kullanılır. |
