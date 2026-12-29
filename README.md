# LOS (Loser OS)

Eski bir laptopu, televizyona bağlanan ve gamepad ile kullanılan oyun konsoluna çeviren Debian tabanlı sistem.

**Durum:** Geliştirme aşamasında. İmajlar yalnızca test içindir ve geliştiricinin yerel ağdan SSH ile girebilmesi için onun açık anahtarını içerir. Kendi cihazınıza kurmayın; kendi anahtarınızla (`SSH_PUBKEY` depo değişkeni) veya anahtarsız derleyin.

- Tasarım: `docs/superpowers/specs/`
- Derleme: GitHub Actions, `.github/workflows/imaj.yml`

- Donanım denemesi: `docs/lenovo-test.md`

## Derleme

`asama-1` dalına gönderilen değişiklikler GitHub Actions'ta derlenir ve denetlenir. Biten imajı indirip doğrulamak için `bash build/get-image.sh ÇALIŞMA_NO`, VirtualBox'ta açmak için `build/test-vm.ps1 -Fresh` kullanın.

## Kurulum ve güncelleme

USB'den açılan LOS'ta **Ayarlar > Laptopa kur**. Kurulum seçilen iç diskteki **her şeyi siler**. Diskte LOS kuruluysa aynı ekran, oyunları ve kayıtları silmeden günceller. Yeni sürüm açılmazsa LOS kendiliğinden yeniden başlar ve eski sürüm gelir.

## Oyun kopyalama

En kolayı: konsolda **Oyun ekle > Telefondan veya bilgisayardan**. Televizyondaki QR kodu telefona okutun, dosyaları seçin. Sayfa yalnızca bu ekran açıkken, yalnızca yerel ağdan ve ekrandaki kodla çalışır.

USB'yi başka bir bilgisayara takın. `OYUNLAR` bölümü Windows'ta da açılır. Oyunları `ROMs` içinde konsolun klasörüne, BIOS dosyalarını `BIOS` klasörüne koyun. Windows diğer bölümler için "biçimlendir" derse kabul etmeyin.

## Kapak resimleri

Konsolda **Ayarlar > Kapak resimleri** ekranından yalnızca siz başlattığınızda indirilir. İndirme sırasında oyun dosyalarının adları `thumbnails.libretro.com` adresine gönderilir; var olan kapakların üstüne yazılmaz.

Kapakları elle de ekleyebilirsiniz: `OYUNLAR` bölümünde `KAPAKLAR/<konsol>/` içine oyun dosyasıyla aynı adda `.png`, `.jpg`, `.jpeg` veya `.webp` dosyası kopyalayın.

## SSH ile bağlanma

Yalnızca yerel ağdan ve imaja konan anahtarla girilir, parola kabul edilmez: `ssh -i ANAHTAR oyuncu@KONSOL_ADRESİ`. Çalışan bir konsolu denetlemek için:

    ssh -i ANAHTAR oyuncu@KONSOL_ADRESİ 'bash -s' < tests/smoke.sh

## Kayıtları yedekleme

Konsolda **Ayarlar > Kayıt yedeği > Şimdi yedekle**. Oyun kayıtları (`/home/oyuncu/kayitlar`) ve oyun geçmişi (`oyunlar.json`), Windows'ta da açılan `OYUNLAR` bölümündeki `YEDEKLER` klasörüne zip dosyası olarak kopyalanır. En yeni 5 yedek saklanır; Wi-Fi parolası veya SSH anahtarı yedeğe girmez. Aynı ekrandaki **Yedekten geri yükle** seçeneği, mevcut kayıtların güvenlik yedeğini alıp seçilen yedeği geri yükler.

## İmajı yeniden yazmadan önce

İmajı USB'ye yazmak **bütün kayıtları ve oyunları siler**. Önce konsolda **Ayarlar > Kayıt yedeği** ekranından kayıtları yedekleyin, ardından `OYUNLAR` bölümünü (oyunlar ve `YEDEKLER` klasörüyle birlikte) başka bir yere kopyalayın. Aynı imajdan yazılmış iki USB'yi aynı anda takmayın.

Oyun ve BIOS dosyaları bu depoda ve imajlarda bulunmaz.
