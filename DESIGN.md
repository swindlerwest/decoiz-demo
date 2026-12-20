# Decoiz — tasarım yönü: "Işık paftası"

## Fikir

Decoiz iki şey üretir: kentin gece görüntüsü ve mühendislik ürünü bir direk. Site bu ikisi arasında gidip gelir.

- **Gece sahnesi (duygu):** Decoiz'in kendi sahne görselleri; yanan direkler, sıcak ışık, koyu zemin. Ana sayfa girişi, sahne bantları, ihracat manifestosu.
- **Pafta (mühendislik):** krem kağıt, ince ızgara, köşe işaretleri, ölçü çizgisi, mono etiketler. Ürünler, belgeler, kurumsal sayfalar.

Canlı sitedeki "Pafta 01 / 06" ve "akşam oluyor" fikirleri buradan büyütüldü.

## Renk

| Rol | Değer |
| --- | --- |
| Mürekkep (gece zemini) | `#0e0d0b` |
| Antrasit | `#1b1a17` |
| Krem kağıt | `#f2ede3` |
| Kağıt çizgisi | `#d9d0bd` |
| Lamba ışığı | `#ffd98e` |
| Altın | `#e0ad5c` |
| Marka kırmızısı | `#c20e1a` — yalnızca logo, ince vurgu çizgisi, etkin durum |

## Yazı

- **Barlow Condensed 700/800, büyük harf:** başlıklar, büyük rakamlar.
- **Archivo 400/500:** metin.
- **JetBrains Mono:** ürün kodu, ölçü, koordinat, bölüm numarası, etiket.

Arapçada başlıklar Tahoma ile, büyük harf dönüşümü olmadan.

## Bileşenler

- **Bölüm başlığı:** mono numara (`01 —`), ince çizgi, dev başlık, sağda kısa giriş.
- **Ürün paftası:** saydam ürün render'ı, dikey ölçü çizgisi (boy), mono kod, köşe işaretleri. Üzerine gelince ışık yanar.
- **Antet:** ürün sayfasındaki teknik tablo; mühendislik çizimindeki başlık bloğu gibi.
- **Belge paftası:** sertifika kartı; standart kodu büyük, belge bilgisi mono.
- **Sahne bandı:** tam genişlikte gece sahnesi ve tek cümle.
- **İhracat manifestosu:** kaydırdıkça 18 ülke sırayla açılır.

## Hareket

- **Giriş:** gece sahnesi karanlıktan aydınlanır, lambalar yanar; logo ve "Lambalar yanıyor".
- **Akşam:** aşağı kaydırdıkça sahne kararır.
- **Ürün paftası:** üzerine gelince direğin arkasında altın hale belirir.
- `prefers-reduced-motion` açıksa hepsi durur.

## Kaçınılanlar

Mor/mavi degrade, her şeyi yuvarlak kartlara koymak, emoji, genel ikon setleri, aynı boyutta tekrar eden kutular, içi boş pazarlama cümleleri.
