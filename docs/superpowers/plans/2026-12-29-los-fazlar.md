# LOS faz planı

Tarih: 29 Aralık 2026. Tasarım: [tasarım belgesi](../specs/2026-12-28-oyun-os-design.md). Bir faz, bitiş ölçütü karşılanmadan bitmiş sayılmaz.

Hedef: LOS, Lenovo 80TV'nin iç diskine kurulur. USB, hem kurmadan deneme hem de kurulum aracıdır. Gamepad: Monster Pusat Clutch, 2.4 GHz USB alıcısıyla.

## Faz 1: Kolay kullanım

- [x] Klavyesiz gamepad, Wi-Fi ve kapatma ekranları, Türkçe ve sade menü
- [ ] Ses ayarı, ilk açılışta "hazırlanıyor" yazısı
- [x] zram etkin: `/dev/zram0`, RAM'in yarısı
- [ ] Saat eşitleme (Windows'un saatini bozmadan), rtkit
- [ ] Oyundan çıkınca ilerlemenin saklanması. L3 + R3 RetroArch menüsünü açar, takılan bir oyun oradan baştan başlatılır.
- [ ] Pusat Clutch alıcısı sanal makinede: gamepad kapalıyken alıcı `1A34:F517`, açıkken `045E:028E` olarak görünür
- [ ] Açılış süresini ölçüp kısaltmak

Bitiş: bütün testler ve `tests/smoke.sh` geçer, her ekran gerçek gamepad ile gezilir.

## Faz 2: SteamOS görünümü

- [x] Ana ekran taslağını göstermek ve kullanıcının beğenisini almak. Beğenilmeden kodlanmaz.
- [x] ES-DE teması mı, kendi menümüz mü: yan menü ve sağdan açılan hızlı ayarlar temayla yapılamıyorsa kullanıcıya sorulur. Karar: kendi menümüz (`oyun-ekran menu`); ES-DE yalnızca menü art arda çökerse açılır.
- [x] Seçilen yolla kodlamak, gamepad ve ayar ekranlarını aynı görünüme getirmek

Valve'ın logosu, simgesi, sesi ve yazı tipi kullanılmaz. Bitiş: kullanıcı görünümü televizyonda onaylar.

## Faz 3: USB'den deneme

- [ ] KIOXIA USB'ye yazmak için ayrıca onay almak
- [ ] [Deneme listesi](../../lenovo-test.md) ve `tests/olcum.sh`: açılış süresi, boş RAM, FPS, sıcaklık

Bu fazda iç diske yazılmaz. Bitiş: listede kuruluma engel sorun kalmaz.

## Faz 4: "Laptopa kur"

- [x] Yalnızca USB'den açılınca görünen, gamepad ile ilerleyen sihirbaz (Ayarlar > Laptopa kur, `oyun-kur`)
- [x] İç diskin tamamı LOS'a ayrılır: `LOS-EFI`, `LOS-A`, `LOS-B`, `LOS-KAYIT`, `OYUNLAR`. İkili kurulum yoktur. Kayıt bölümünün adı USB'dekinden farklıdır, yoksa ikisi takılıyken live-boot ikisini de bağlar.
- [x] `UYGULAMALAR` bölümünün yeri de baştan ayrılır (Faz 7, 24 GiB, ext4). Sonradan eklemek oyun bölümünü bozar. 64 GiB'tan küçük diskte bu bölüm açılmaz.
- [x] Sanal makinede birden fazla diskle deneme, yarıda kesilen kurulumu deneme

Güvenlik kuralları:

- Hiçbir disk kendiliğinden seçilmez. Diskin adı, boyutu ve üzerindeki Windows gösterilir.
- Sistemin açıldığı USB hedef listesinde yer almaz.
- Silmeden önce geri alınamaz uyarısı ve kazara basılamayacak ayrı bir onay gelir.
- Şarj aleti takılı değilse kurulum başlamaz.
- Sihirbaz dışında hiçbir şey iç diske yazmaz. Bunun testleri kalır.

Bitiş: sanal makinede kurulan sistem USB'siz açılır, öbür diskler bayt bayt aynı kalır.

## Faz 5: Lenovo'ya kurulum

- [ ] Kullanıcı dosyalarını yedeklediğini söyler, sonra silme için ayrıca onay verir
- [ ] Kurulum, USB'siz açılış, ölçümlerin tekrarı

## Faz 6: "Güncelle"

- [x] Yeni sürümlü USB ile boş sistem bölümüne yazma, açılmazsa kendiliğinden yeniden başlayıp eskisine dönüş, kayıtların ve oyunların korunması. Menü 20 saniye açık kalınca yeni sürüm onaylanır.
- [ ] USB'siz, internetten güncelleme

## Faz 7: Ekler

- [x] Wi-Fi'dan oyun atma (Oyun ekle > Telefondan veya bilgisayardan)

Kalanlar: kapak resimleri, N64, Dreamcast ve PSP, hafif PC oyunları.

"Uygulamalar" bölümü: gamepad ile uygulama indirme, açma, kaldırma. İlk sürümde yalnızca Kodi ve Moonlight. Mimari: [uygulamalar-mimari](../specs/2026-12-29-uygulamalar-mimari.md).
