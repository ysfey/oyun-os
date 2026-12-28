# Oyun OS

Eski bir laptopu, televizyona bağlanan ve gamepad ile kullanılan oyun konsoluna çeviren Debian tabanlı sistem. "Oyun OS" geçici addır.

**Durum:** Geliştirme aşamasında. İmajlar yalnızca test içindir ve geliştiricinin yerel ağdan SSH ile girebilmesi için onun açık anahtarını içerir. Kendi cihazınıza kurmayın; kendi anahtarınızla (`SSH_PUBKEY` depo değişkeni) veya anahtarsız derleyin.

- Tasarım: `docs/superpowers/specs/`
- Derleme: GitHub Actions, `.github/workflows/imaj.yml`

Oyun ve BIOS dosyaları bu depoda ve imajlarda bulunmaz.
