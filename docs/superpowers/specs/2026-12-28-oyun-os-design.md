# Oyun OS: tasarım

Durum: onay bekliyor. "Oyun OS" geçici addır.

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

Önerilen ve onayla kesinleşecek kararlar:

- Taban Debian kararlı sürümdür. Arch'ın sürekli güncellenmesi bir konsol için risklidir.
- Sistem USB'den çalışır. Laptoptaki Windows'a ve iç diske yazılmaz.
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

## Aşama 2: genişletme

N64, Dreamcast ve PSP emülatörleri, hafif Linux oyunları ve Steam denenir. Steam'in kalıp kalmayacağına RAM ve performans ölçülerek karar verilir.

## Aşama 3: kendi menümüz

Godot ile ayrı bir proje olarak tasarlanır. ES-DE yedek menü olarak kalır. Bu aşamanın kendi tasarım belgesi olur.

## Kapsam dışı

- Kendi çekirdeğimizi veya sürücülerimizi yazmak
- Yeni AAA oyunlar ve anti-cheat isteyen online oyunlar
- Masaüstü ortamı ve web tarayıcısı
- İç diske kurulum

## Başarısızlık sayılacaklar

- Normal kullanımda klavye gerekmesi
- Windows'un veya iç diskteki dosyaların zarar görmesi
- Ani kapanmada oyun kayıtlarının sık sık bozulması

## Yaklaşımlar

| Yaklaşım | Sonuç |
|---|---|
| Yalnızca ES-DE ve kendi temamız | Hızlı, ama menünün işleyişi bizim olmaz |
| Doğrudan Godot menüsü | Tamamen bizim, ama konsolun çalışması çok gecikir |
| **Önce ES-DE, sonra Godot** | **Seçildi.** Sistem erken denenir. Tema emeğinin bir kısmı boşa gidebilir. |

## Derleme

- VirtualBox içindeki bir Debian sanal makinesi, `live-build` ile USB'ye yazılabilen ISO üretir.
- Bütün ayarlar bu depoda durur. ISO bu dosyalardan yeniden üretilebilir.
- İlk açılış betiği, yalnızca sistemin açıldığı USB'nin boş alanında kayıt ve oyun bölümlerini oluşturur. USB'yi kesin olarak tanıyamazsa hiçbir diske yazmaz.

## Test

1. Sanal makine: UEFI açılışı, otomatik giriş, menü, kapatma, yeniden açılınca kayıtların durması.
2. Sanal makinede ikinci bir boş disk: ilk açılış betiğinin ona dokunmadığı doğrulanır.
3. Lenovo: HDMI görüntü ve ses, Wi-Fi, Bluetooth, iki gamepad, kapak, sıcaklık, oyun hızı ve boş RAM.

USB'ye yazmadan önce ayrıca onay alınır, çünkü yazma işlemi USB'deki her şeyi siler. Sonraki sürümleri yazmak da USB'yi siler, bu yüzden önce oyunlar ve kayıtlar yedeklenir.

## Uygulayana bırakılanlar

Debian sürümü, pencere sistemi, ses altyapısı, emülatör çekirdekleri, bölüm boyutları ve sıkıştırılmış RAM ayarları.
