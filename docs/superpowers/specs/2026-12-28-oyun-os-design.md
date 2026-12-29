# LOS (Loser OS): tasarım

Durum: onaylandı (28 Aralık 2026). Aynı gün ev ağından SSH ve güncellemeye hazır disk düzeni eklendi. 29 Aralık'ta sistemin adı LOS oldu ve hedef değişti: LOS, laptopun iç diskine kurulacak. Sıra [faz planında](../plans/2026-12-29-los-fazlar.md).

## Amaç

Eski Lenovo 80TV laptopu, televizyona bağlı duran ve gamepad ile kullanılan küçük bir oyun konsoluna çevirmek. Cihaz açılınca masaüstü değil, doğrudan oyun menüsü gelir.

## Hedef donanım

- Intel i5-7200U (2 çekirdek, 4 iş parçacığı), Intel HD 620, UEFI
- 4 GB RAM. İleride 12 GB olabilir, tasarım buna bağlı değildir.
- KIOXIA USB bellek, 28,9 GB
- HDMI ile televizyon

## Kararlar

Kullanıcının kararları:

- Taban Debian veya Arch olacak.
- Cihaz televizyona bağlanacak.
- Menü önce ES-DE olacak, sonra kendi menümüzle değişecek.
- İlk sürüme yalnızca ev ağından ve anahtarla SSH ile girilebilecek.
- LOS iç diske kurulacak, Windows silinecek. USB deneme ve kurulum aracıdır.
- Kullanım klavye istemeyecek, gamepad kablosuz bağlanacak.
- Görünüm SteamOS'un oyun modunu esas alacak.
- Disk düzeni, ileride oyunları ve kayıtları silmeden güncellemeye uygun olacak.

Önerilen ve onayla kesinleşecek kararlar:

- Taban Debian kararlı sürümdür. Arch'ın sürekli güncellenmesi bir konsol için risklidir.
- USB'den açılan sistem iç diske yazmaz. Tek istisna, kullanıcının başlattığı ve ayrıca onayladığı kurulum sihirbazıdır.
- Görüntü Intel HD 620 ile verilir. GeForce 920M kullanılmaz.
- Oyun dosyaları ve BIOS dosyaları imaja konmaz. Kullanıcı kendi dosyalarını ekler.

## Aşama 1: çalışan konsol

1. Açılışta kendi logomuz görünür, parola sorulmadan ES-DE açılır.
2. HDMI takılıysa görüntü ve ses televizyona gider. Menü 1080p çalışır.
3. Kapak kapalıyken cihaz uyumaz.
4. İki gamepad desteklenir: USB ve Bluetooth. İlk eşleştirme klavye gerektirebilir.
5. RetroArch ile NES, SNES, Mega Drive, GBA ve PS1 oyunları çalışır.
6. Emülatörlerde `Select + Start` oyunu kapatıp menüye döner.
7. Menüden kapatma ve yeniden başlatma yapılır.
8. Oyunlar ve kayıtlar USB'de kalıcıdır. Oyun bölümü Windows'ta da açılır, böylece dosyalar başka bilgisayardan kopyalanabilir.
9. Wi-Fi ayarlanabilir, ama oynamak için internet gerekmez.
10. Geliştirme bilgisayarından SSH ile girilebilir. Ayrıntı "Uzaktan erişim" bölümündedir.

### Uzaktan erişim

- Yalnızca `oyuncu` hesabı ve bu konsol için üretilen anahtar kabul edilir. Parolayla giriş ve root girişi kapalıdır.
- Güvenlik duvarı, SSH'e yalnızca cihazın bağlı olduğu yerel ağdan ve özel IPv4 adreslerinden izin verir. İnternetten ve IPv6'dan gelen bağlantılar reddedilir.
- Cihaz başka bir Wi-Fi'ye bağlanırsa o ağdakiler de SSH kapısını görür, ama anahtar olmadan giremez. "Ev ağı" ağ adıyla ayırt edilmez.
- `oyuncu` parolasız `sudo` kullanabildiği için anahtar, konsolda tam yetki verir. Özel anahtar depoya ve imaja konmaz. İmajda yalnızca açık anahtar bulunur.
- Konsolun kimlik anahtarı ilk açılışta üretilir ve kalıcı bölümde saklanır.

### Disk düzeni

USB'ye ISO değil, GPT disk imajı yazılır:

| Bölüm | Boyut | İçerik |
|---|---|---|
| `LOS-EFI` | 256 MiB, FAT32 | GRUB ve hangi sistemin açılacağı bilgisi |
| `LOS-A` | 2,5 GiB, ext4 | Birinci sistem |
| `LOS-B` | 2,5 GiB, ext4 | İkinci sistem, ilk sürümde boş |
| `persistence` | 6 GiB, ext4 | Kayıtlar ve ayarlar |
| `OYUNLAR` | Kalan alan (yaklaşık 17,6 GiB), exFAT | Oyunlar |

İmajda ilk iki bölüm bulunur. Kalanlar ilk açılışta oluşur. İkinci sistem için ayrılan yer, oyun alanını yaklaşık 4 GiB azaltır. Bölüm boyutlarını sonradan değiştirmek risklidir, bu yüzden yer şimdiden ayrılır.

Güncelleme, kullanılmayan sistem bölümüne yazılıp açılış seçimi değiştirilerek yapılabilir. Güncelleme sisteminin kendisi, yani GitHub'da derleme, menüde "Güncelle" ve açılmayan sürümden otomatik geri dönüş, konsol çalıştıktan sonra ayrıca tasarlanır. Aşama 1'de yalnızca ikinci bölümden açılabildiği ve kayıtların korunduğu sınanır.

## Aşama 2: genişletme

N64, Dreamcast ve PSP emülatörleri, hafif Linux oyunları ve Steam denenir. Steam'in kalıp kalmayacağına RAM ve performans ölçülerek karar verilir.

## Aşama 3: kendi menümüz

Godot ile ayrı bir proje olarak tasarlanır. ES-DE yedek menü olarak kalır. Bu aşamanın kendi tasarım belgesi olur.

## Kapsam dışı

- Kendi çekirdeğimizi veya sürücülerimizi yazmak
- Yeni AAA oyunlar ve anti-cheat isteyen online oyunlar
- Masaüstü ortamı ve web tarayıcısı
- Aşama 1'de güncelleme sistemi ve otomatik geri dönüş
- Windows ile yan yana kurulum

## Başarısızlık sayılacaklar

- Normal kullanımda klavye gerekmesi
- Kurulum onaylanmadan Windows'un veya iç diskteki dosyaların zarar görmesi
- Ani kapanmada oyun kayıtlarının sık sık bozulması
- SSH'e parolayla, internetten veya anahtarsız girilebilmesi

## Yaklaşımlar

| Yaklaşım | Sonuç |
|---|---|
| Yalnızca ES-DE ve kendi temamız | Hızlı, ama menünün işleyişi bizim olmaz |
| Doğrudan Godot menüsü | Tamamen bizim, ama konsolun çalışması çok gecikir |
| **Önce ES-DE, sonra Godot** | **Seçildi.** Sistem erken denenir. Tema emeğinin bir kısmı boşa gidebilir. |

## Derleme

- VirtualBox içindeki bir Debian sanal makinesi, `live-build` ile sistemi, `build/make-image.sh` ile USB'ye yazılabilen `oyun-os.img` dosyasını üretir.
- Bütün ayarlar bu depoda durur. İmaj bu dosyalardan yeniden üretilebilir.
- İlk açılış betiği, yalnızca sistemin açıldığı USB'nin boş alanında ikinci sistem, kayıt ve oyun bölümlerini oluşturur. USB'yi kesin olarak tanıyamazsa hiçbir diske yazmaz.

## Test

1. Sanal makine: UEFI açılışı, otomatik giriş, menü, kapatma, yeniden açılınca kayıtların durması.
2. Sanal makinede ikinci bir boş disk: ilk açılış betiğinin ona dokunmadığı doğrulanır.
3. Sanal makinede ikinci sistem bölümünden açılış: menü gelir, kayıtlar ve oyunlar durur.
4. SSH: doğru anahtarla girilir; parola, yanlış anahtar, root ve yerel ağ dışındaki adresler reddedilir.
5. Lenovo: HDMI görüntü ve ses, Wi-Fi üzerinden SSH, Bluetooth, iki gamepad, kapak, sıcaklık, oyun hızı ve boş RAM.

USB'ye yazmadan önce ayrıca onay alınır, çünkü yazma işlemi USB'deki her şeyi siler. Güncelleme sistemi gelene kadar tam imajı yeniden yazmak da USB'yi siler. Bu durumda önce oyunlar ve kayıtlar yedeklenir.

## Uygulayana bırakılanlar

Debian sürümü, pencere sistemi, ses altyapısı, emülatör çekirdekleri, bölüm boyutları ve sıkıştırılmış RAM ayarları.
