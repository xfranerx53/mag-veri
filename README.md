# mag-veri — Mag Pazar'ın işletme verisi (bütün dünya + telefonlu Türkiye)

**Tamamen ücretsiz ve anahtarsız** işletme verisi. GitHub ayda iki kez (1'i ve 15'i) kaynakları indirir, işletmeleri ve
yer adlarını ayıklar, karelere bölüp **https://xfranerx53.github.io/mag-veri/** adresinde yayınlar. Mag Pazar tarama
yaparken yalnız çevredeki kareleri indirir.

| Kaynak | Ne verir | Lisans |
|---|---|---|
| OpenStreetMap (Geofabrik) | Bütün dünya: işletme, adres, yer adı | ODbL — © OpenStreetMap katkıda bulunanlar |
| Overture Maps "places" (Meta, Microsoft, Foursquare, AllThePlaces) | **Türkiye esnafı: 805 bin işletme, 549 bin telefon (289 bini cep), 220 bin e-posta** | CDLA-Permissive-2.0 — © Overture Maps Foundation |

## Dosyalar
| Dosya | Görevi |
|---|---|
| `bolgeler.json` | Derlenecek OpenStreetMap bölgeleri (11 bölge = bütün dünya) |
| `sektorler.json` | Sektörlerin OpenStreetMap etiket kuralları (programdaki listeyle aynı) |
| `build.py` | `liste`: bu çalıştırmada derlenecekler • `bolge <kod>`: bir bölgeyi indirip ayıklar • `birlestir`: hepsini birleştirip `site/` üretir |
| `overture.py` | Türkiye ek katmanı (`ov-tr`): Overture'dan DuckDB ile okur, bizim sektörlere çevirir, telefonu düzeltir, mükerrerleri siler |
| `.github/workflows/veri.yml` | Otomatik görev |

## Nasıl çalışır
1. **liste** — derlenecek parçaları seçer. Kod değişince yalnız `ov-tr` ve hiç derlenmemiş bölgeler, ayda iki kez hepsi.
2. **bolge** — her parça ayrı makinede derlenir ve **`parcalar`** adlı sürümün (Releases) ekine konur (`parca-<kod>.tar`).
3. **yayinla** — bütün parçaları birleştirir. Bir bölge o gün indirilemezse **son sağlam parçası** kullanılır, yayın durmaz.
   Aynı işletme iki kaynakta da varsa tek kayıt olur; eksik telefonu, e-postası, web adresi tamamlanır.
4. **uyari** — yalnız yayın yapılamadıysa ya da bir parça 45 günden eskiyse GitHub issue'su açar.

`parcalar` sürümünü elle silmeyin; silinirse bir sonraki çalıştırma bütün dünyayı baştan derler (~4 saat).

## Çıktı (`data/`)
- `dunya.json` — özet: toplam işletme, tarih, bölgeler
- `w/i/<blok>.json` — 4,8°'lik blok dizini: hangi karede kaç işletme var
- `w/t/<boy>/<kare>.json.gz` — işletmeler
  `[ad, sektör, enlem, boylam, telefon, web, adres, ilçe/il, kimlik, e-posta, sosyal, güven]`
  - `kimlik`: `n…/w…/r…` OpenStreetMap, `v…` Overture
  - `sosyal`: `i:<kullanıcı>` Instagram, `f:<sayfa>` Facebook; `güven`: 0-100 (yalnız Türkiye ek verisi)
- `w/y/<kare>.json.gz` — 0,8°'lik karelerde il/ilçe/mahalle/köy adları
- `w/s/<harf>.json.gz` — yer adı arama dizini

## Elle çalıştırma
Actions → "Veri guncelle" → Run workflow. `bolge` kutusuna `ov-tr` yazılırsa yalnız Türkiye ek verisi yenilenir (dakikalar);
boş bırakılırsa hepsi (saatler).

## Sınırlar (sıfır maliyet kuralı)
- GitHub Actions public depoda ücretsiz; tek iş en fazla 6 saat.
- GitHub Pages site başına 1 GB; `yayinla` işi toplam boyutu kayda yazar.
- Geofabrik'e saygı: dünya ~80 GB indirme olduğu için ayda 2 kez çalışır.
