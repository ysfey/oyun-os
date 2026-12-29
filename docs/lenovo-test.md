# Lenovo 80TV deneme listesi

Sanal makinede denenemeyen parçalar. Sonucu her satırın yanına yazın.

**Açılış**
- [ ] HDMI kablosu ve gamepad takılı. USB takılı, laptop kapalı.
- [ ] Laptopu açarken F12'ye basın, listeden USB'yi seçin. Liste gelmezse BIOS'ta (F2) "Boot Mode" UEFI olmalı.
- [ ] İlk açılışta konsol USB'yi hazırlar ve kendini yeniden başlatır. Bu sırada fişi çekmeyin. Gerekirse F12 ile yine USB'yi seçin.
- [ ] Menü televizyonda geliyor.

**Televizyon**
- [ ] Görüntü 1080p ve ses televizyondan geliyor.
- [ ] HDMI'yi çıkarınca görüntü laptopa, takınca televizyona geçiyor.
- [ ] Ayarlar > Görüntü: televizyon görünüyor. "Televizyon ve laptop birlikte" ve "720p" çalışıyor.
- [ ] Kapağı kapatınca oyun durmuyor.

**Bağlantılar**
- [ ] Ayarlar > "Wi-Fi'ye bağlan" ile ev ağına yalnızca gamepad kullanarak bağlanıyor. Yeniden açınca kendisi bağlanıyor.
- [ ] Telefondan oyun gönderiliyor.
- [ ] Wi-Fi üzerinden SSH ile girilebiliyor.
- [ ] Alıcı takılı ve gamepad açıkken eşleştirme ekranı hiç gelmeden menü açılıyor.
- [ ] Hiç gamepad yokken açılışta "Gamepad'ini bağla" ekranı geliyor ve kablosuz gamepad kendiliğinden eşleşiyor.
- [ ] Yeniden açınca aynı gamepad açma düğmesiyle bağlanıyor.
- [ ] İki gamepad aynı oyunda çalışıyor.

**Oyun**
- [ ] NES, SNES, Mega Drive, GBA ve PS1 oyunu açılıyor. PS1 için BIOS dosyası gerekebilir.
- [ ] Select + Start oyundan menüye dönüyor.
- [ ] 30 dakika oyunda yavaşlama yok. Sıcaklık (`cat /sys/class/thermal/thermal_zone*/temp`, binde bir derece): ____

**Dizi ve film** (hesaplara kendiniz girin)
- [ ] Menü > Dizi ve film açılıyor. İlk açılışta bir kez kendiliğinden yeniden başlayabilir.
- [ ] Gamepad ile platform seçiliyor, siteye giriliyor, video oynuyor. Görüntü ve ses düzgün. Netflix: ____ Disney+: ____ Prime Video: ____ HBO Max: ____
- [ ] TMDB anahtarı kaydediliyor ve yeniden açınca duruyor.
- [ ] 30 dakika videoda takılma yok. Boş RAM: ____
- [ ] Select + Start'ı 1 saniye basılı tutunca LOS menüsüne dönüyor.

**Ölçümler** (`ssh oyuncu@ADRES 'bash -s' < tests/olcum.sh`, bir kez menüde, bir kez oyunda)
- [ ] Açılış süresi: ____
- [ ] Menüde boş RAM: ____ ve zram etkin
- [ ] Oyunda sıcaklık: ____
- [ ] PS1 oyununda FPS (L3 + R3 > Settings > On-Screen Display > Display Framerate): ____

**Dayanıklılık**
- [ ] Oyunda kaydedip çıktıktan sonra güç düğmesine uzun basarak kapatın. Açılışta kayıt yerinde.
- [ ] USB'yi çıkarınca Windows eskisi gibi açılıyor.
