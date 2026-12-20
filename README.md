# Decoiz çok dilli tanıtım sitesi

Statik site. Derleyici yalnızca Python 3 standart kütüphanesini kullanır; Node veya paket kurulumu gerekmez.

## Klasörler

- `content/` – metinler. `tr.json` kaynak dildir; `en`, `fr`, `ar`, `de`, `ru` aynı anahtar yapısında çevrilmiştir. `common.json` dillerden bağımsız veriyi (ihracat ülkeleri, öne çıkan modeller, belge numaraları ve tarihleri) tutar. `product_i18n.json` Almanca ve Rusça ürün verisidir.
- `data/products.json` – 121 ürünün canlı siteden çekilmiş verisi (TR, EN, FR, AR). `scripts/scrape_products.py` bu dosyayı yeniden üretir.
- `data/raw/` – Natural Earth ülke sınırları (küre) ve sitemap.
- `data/cut_bbox.json` – her şeffaf ürün görselinin görünür kutusu; direkler bu sayede gerçek boy oranıyla kırpılıp çizilir.
- `DESIGN.md` – tasarım yönü ("Işık paftası"): renkler, yazı tipleri, bileşenler, hareket.
- `scripts/fetch_media.py` – canlı sitedeki saydam ürün render'larını, sahne fotoğraflarını ve belediye logolarını `assets/img/` altına indirir; `data/media.json` yazar.
- `scripts/build.py` – tüm sayfaları `dist/` altına üretir (996 sayfa: 6 dil × 166).
- `scripts/check_parity.py` – dillerin birebir aynı yapıda olduğunu doğrular.
- `assets/site.css`, `assets/site.js` – görünüm ve etkileşim.

## Kullanım

```powershell
python scripts\build.py
python scripts\check_parity.py
python -m http.server 8000 --directory dist
```

Ardından tarayıcıda `http://localhost:8000/` adresini açın.

## GitHub'da demo olarak yayınlama

Depoda yalnızca kaynak dosyalar durur (`dist/` gönderilmez). `.github/workflows/pages.yml` her `main` gönderiminde siteyi GitHub'da derler, dil denetimini çalıştırır ve GitHub Pages'e yayınlar. Adres `https://<kullanıcı>.github.io/<depo>/` olur.

1. GitHub'da yeni ve boş bir depo açın (README, .gitignore ve lisans eklemeden). Ücretsiz planda GitHub Pages yalnızca **Public** depolarda çalışır.
2. Bu klasörde:

   ```powershell
   git remote add origin https://github.com/<kullanıcı>/<depo>.git
   git push -u origin main
   ```

3. Depoda **Settings → Pages → Build and deployment → Source: GitHub Actions** seçin.
4. **Actions** sekmesinde "Demo sitesi (GitHub Pages)" iş akışını açıp **Run workflow** deyin. Yaklaşık iki dakika sonra site yukarıdaki adreste açılır. Sonraki her `git push` siteyi kendiliğinden günceller.

Demo derlemesinin farkları (`DECOIZ_DEMO=1`):

- Arama motorlarına kapalıdır: her sayfada `noindex` vardır ve `robots.txt` her şeyi engeller. Gerçek Decoiz sitesiyle arama sonuçlarında yarışmaz.
- Her sayfanın en altında, sitenin Decoiz için hazırlanmış bir tasarım önerisi olduğunu ve şirketin resmî sitesi olmadığını söyleyen tek satırlık bir not vardır (altı dilde).
- Bağlantıların hepsi `DECOIZ_BASE_PATH` (ör. `/decoiz-demo`) ile başlar; GitHub bu değeri depo adından kendisi verir.

| Ortam değişkeni | Ne işe yarar | Varsayılan |
|---|---|---|
| `DECOIZ_SITE_URL` | canonical, hreflang ve sitemap adresi | `https://www.decoiz.com.tr` |
| `DECOIZ_BASE_PATH` | sitenin alan adı altındaki klasörü | boş (kök) |
| `DECOIZ_DEMO` | `1` ise demo derlemesi | kapalı |

Gerçek yayında bu üçünden yalnızca `DECOIZ_SITE_URL` gerekir; demo notu ve `noindex` kendiliğinden kalkar.

## Bilerek yapılmayanlar / açık işler

- **Ana sayfanın imza bölümleri:** tam ekran sahne slider'ı (her geçişte sokak lambaları yanar); dört ailenin birer direğini insan ölçeğiyle gerçek boyunda gösteren görünüş çizimi; ışık noktalarından küre (kaydırdıkça Ankara'dan 18 ülkeye rota ve sevk kartı); kaydırdıkça çizimden kesime, kaynağa, galvanize, boyaya ve gece ışığına geçen üretim hattı; perçinli metal künye plakasında belgeler; imleci izleyen sahne önizlemeli bilgi merkezi listesi. Küre verisi derlemede `dist/assets/globe.json` olarak üretilir.
- **Dil kapsamı:** Kürede bütün ülkeler tıklanabilir. Tam çevirisi olan diller TR, EN, AR, FR, DE, RU'dur. Diğer ülkelerin dili İngilizce açılır ve harita bunu bildirir.
- **Görseller:** Ürün render'ları, sahne fotoğrafları ve belediye logoları Decoiz'in kendi sitesinden alındı. Canlı sitedeki CC lisanslı bulvar/meydan/park fotoğrafları kullanılmadı. 4 üründe saydam render yok, onlarda düz ürün fotoğrafı gösteriliyor.
- **Yazı tipleri:** Barlow Condensed, Archivo ve JetBrains Mono Google Fonts'tan yükleniyor (internet gerekir). Yayında sunucuya gömülebilir.
- **Belgeler:** Belge numaraları ve geçerlilik tarihleri canlı siteden alındı. Yayından önce doğrulanmalı. TEDAŞ dışındaki belgelerin PDF'leri canlı siteden alındı (`assets/docs/`).
- **Ürün teknik verisi:** EN, FR, AR canlı siteden; DE ve RU çevirisi derleyici tarafından yapıldı, profesyonel gözden geçirme önerilir.
- **Formlar:** Gönderim bağlı değil; tanıtım sürümünde yalnızca bilgi mesajı gösterir.
- **Blog:** 14 makale sitedeki TR, EN, FR ve AR metinlerinden alındı (`scripts/fetch_blog.py`). Almanca ve Rusça için makale yok; bu sayfalarda Türkçe metin not kutusuyla gösteriliyor. Makale görselleri lisansı bilinmediği için alınmadı.
- **İhracat ülkeleri:** Yalnızca sitede ihracat yapıldığı yazan 18 ülke için sayfa var (`/<dil>/export/<ülke>/`). Haritadaki diğer ülkeler için sayfa yok. Bu karar verildi (20.12.2026): ülke sayfaları yalnızca bu 18 ülkeyle sınırlı kalacak. Yeni bir ihracat ülkesi eklenirse `content/common.json` içindeki `export_codes` ve `countries` listelerine eklenip site yeniden üretilir.
- **SEO:** Her sayfada canonical, altı dil için hreflang, Open Graph ve JSON-LD (kurumsal, ürün, makale) var. `sitemap.xml` ve `robots.txt` derlemeyle üretilir.
- **Alan adı:** Canonical ve sitemap adresleri `DECOIZ_SITE_URL` ortam değişkeninden okunur; varsayılan `https://www.decoiz.com.tr`. Yayın adresi farklıysa ayarlayın.
- **Eksik:** Alan adı ve gerçek yayın ayarı yapılmadı; formlar yalnızca demo. GitHub Pages demosu için yukarıdaki bölüme bakın.
- **Bilerek dahil edilmeyen:** Banka hesap bilgileri iletişim sayfasına alınmadı.
