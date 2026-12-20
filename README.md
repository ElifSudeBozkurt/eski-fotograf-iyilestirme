# Eski Fotoğrafları Görüntü İşleme Teknikleriyle İyileştirme ve Onarma Sistemi

Görüntü İşleme dersi kapsamında Python ve Jupyter Notebook kullanılarak geliştirilen bu proje; gürültülü, kontrastı solmuş, yumuşamış ve fiziksel olarak çizilmiş eski fotoğrafları klasik sayısal görüntü işleme teknikleriyle iyileştirmeyi ve onarmayı amaçlar.

![Eski Fotoğraf Onarım Stüdyosu](docs/arayuz_once_sonra.jpg)

*Proje, notebook'taki teknik doğrulamanın yanında tarayıcıda çalışan etkileşimli bir arayüzle birlikte gelir: `python app.py`*

---

## Projenin Amacı

- **Proje Adı:** Eski Fotoğrafları Görüntü İşleme Teknikleriyle İyileştirme ve Onarma Sistemi
- **Amaç ve Kullanım Alanı:** Arşivlerde, aile albümlerinde veya taranmış belgelerde zamanla oluşan film greni, toz/tuz-biber gürültüsü, düşük kontrast, sararma/solma ve çizik gibi bozulmaları; orijinal görüntülere zarar vermeden, modüler ve açıklanabilir klasik görüntü işleme adımlarıyla iyileştirmek.
- **Hedef:** Her aşaması bağımsız olarak incelenebilen, parametreleri kolayca ayarlanabilen ve tek bir birleşik fonksiyonda (`fotograf_iyilestir()`) uçtan uca çalıştırılabilen tekrarlanabilir bir iyileştirme hattı (pipeline) sunmak.
- **Sentetik Test Görseli ile Gerçek İnsan Fotoğrafı Testinin Farkı:**
  - **Sentetik Test Görseli:** Bozulmamış temiz referans kopyası (`referans_goruntu_bgr`) elimizde bulunduğu için gürültü giderme, kontrast, keskinleştirme ve `PSNR`/`SSIM` gibi tam referanslı (full-reference) metriklerin teknik doğrulamasını yapmak amacıyla kullanılır.
  - **Gerçek İnsan Fotoğrafı Testi:** Projenin asıl kullanım alanı olan gerçek eski portre fotoğrafları `images/` klasörüne eklendiğinde dinamik olarak seçilir ve işlenir (mevcut testte `images/` altındaki eski siyah-beyaz portre üzerinde doğrulanmıştır). Gerçek arşiv fotoğraflarında bozulmamış orijinal referans bulunmadığından değerlendirme görsel inceleme ve referanssız metriklerle (ortalama parlaklık, kontrast/standart sapma, Laplacian varyansı) yapılır; `PSNR` ve `SSIM` hesaplanmaz.

---

## Kullanılan Teknolojiler

| Teknoloji / Kütüphane | Kullanım Amacı |
|---|---|
| **Python 3.13** | Temel programlama dili |
| **OpenCV (`opencv-python`)** | Görüntü okuma/yazma, gürültü giderme (NLM, Median, Bilateral), LAB dönüşümü, CLAHE, Laplacian, Inpainting (`TELEA`, `NS`) |
| **NumPy** | Matris ve kayan noktalı piksel işlemleri, maske normalizasyonu, taşma (clipping) kontrolü |
| **Matplotlib** | Yan yana görsel karşılaştırmalar, yakınlaştırılmış detay (ROI) ve parlaklık histogram grafikleri |
| **scikit-image (`skimage`)** | Sentetik referanslı değerlendirmede `PSNR` ve `SSIM` hesaplaması |
| **`pathlib`** | İşletim sisteminden bağımsız göreli dosya ve klasör yolu yönetimi |
| **`http.server` + HTML/CSS/JavaScript** | Ek kütüphane gerektirmeyen web arayüzü (JSON API + tarayıcı arayüzü) |

---

## Proje Klasör Yapısı

```text
eski-fotograf-iyilestirme/
├── eski_fotograf_iyilestirme.ipynb   # Aşama 1–9, ince ayar, gerçek fotoğraf testi, otomatik çizik tespiti ve değerlendirme
├── restorasyon.py                    # Yeniden kullanılabilir görüntü işleme modülü (tüm işlem hattı)
├── app.py                            # Web arayüzü sunucusu (python app.py)
├── arayuz/
│   └── index.html                    # Tarayıcı arayüzü (HTML/CSS/JavaScript)
├── docs/                             # README ekran görüntüleri
├── images/                           # Kullanıcı tarafından eklenecek orijinal eski fotoğraflar (ve isteğe bağlı maskeler)
├── outputs/                          # İşlenmiş ara/final görseller ve karşılaştırma grafikleri
├── requirements.txt                  # Gerekli Python paketleri
├── .gitignore                        # .venv/, __pycache__/, yedekler ve geçici dosyalar için git hariç tutma kuralları
└── README.md                         # Proje dokümantasyonu
```

---

## Kurulum ve Çalıştırma

### 1. Sanal Ortamın Oluşturulması ve Etkinleştirilmesi

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux / macOS (Bash/Zsh):**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Bağımlılıkların Yüklenmesi

```bash
pip install -r requirements.txt
```

### 3. Web Arayüzünü Çalıştırma (Önerilen)

```bash
python app.py
```

Tarayıcı otomatik olarak `http://127.0.0.1:8000` adresinde açılır (port doluysa sıradaki boş port kullanılır). Durdurmak için terminalde `Ctrl + C`. Fotoğrafı sürükleyip bırakın veya `images/` klasöründen örnek seçin; sonuç birkaç saniye içinde sürgülü karşılaştırmada görünür.

Komut satırından tek fotoğraf onarmak için: `python restorasyon.py images/foto.jpg --sararma 1 --solma 0.5`

### 4. VS Code Üzerinde Jupyter Notebook Kullanımı

1. Proje klasörünü VS Code ile açın ve `eski_fotograf_iyilestirme.ipynb` dosyasını seçin.
2. Sağ üst köşedeki **Select Kernel** menüsünden proje içindeki `.venv` Python ortamını seçin.
3. Hücreleri yukarıdan aşağı sırayla çalıştırın (veya **Run All** kullanın).
4. **Gerçek Fotoğraf Ekleme:** Kendi eski fotoğrafınızı `images/` klasörüne koyun. Maske hazırlamanız gerekmez; çizikler ve benekler Bölüm 12'de otomatik tespit edilir (isterseniz `<dosya_adi>_mask.png` adlı kendi maskenizi de ekleyebilirsiniz). Orijinal dosyalar hiçbir aşamada değiştirilmez; çıktılar `outputs/` klasörüne kaydedilir.
5. **Canlı Demo:** Notebook'un sonundaki **12.3 Canlı Demo** hücresinde `DEMO_FOTO_ADI` değişkenine dosya adını yazıp (veya `None` bırakıp en son eklenen fotoğrafı kullanarak) tek hücreyle herhangi bir fotoğrafı onarabilirsiniz. Sonuç `outputs/demo/` klasörüne kaydedilir.

---

## Görüntü İşleme Aşamaları

Notebook içerisindeki işlem hattı aşağıdaki mantıksal aşamalardan oluşur:

1. **Aşama 1 — Başlangıç ve Görsel Yükleme:** Göreli yollar (`pathlib`) kurulur; Türkçe/Unicode yol destekli `guvenli_gorsel_yukle()`, BGR–RGB dönüşümleri ve `gorsel_karsilastir()` tanımlanır. `images/` boşsa teknik doğrulama için sentetik referans ve bozulmuş test görseli üretilir; boyut, kanal ve histogram analizi yapılır.
2. **Aşama 2 — Gürültü Giderme (Denoising):** `cv2.fastNlMeansDenoisingColored`, `cv2.medianBlur` ve `cv2.bilateralFilter` yöntemleri ayrı değişkenlerde uygulanır, tam görsel ve ROI yakınlaştırmayla karşılaştırılır.
3. **Aşama 3 — Kontrast ve Parlaklık İyileştirme:** Görüntü `LAB` renk uzayına dönüştürülerek renk bileşenleri (`A`, `B`) korunur ve yalnızca parlaklık (`L`) kanalına `CLAHE` uygulanır; klasik `Histogram Equalization` ile hem görsel hem `L` histogramı üzerinden kıyaslanır.
4. **Aşama 4 — Görüntü Keskinleştirme:** `Unsharp Mask` ve `Laplacian` tabanlı keskinleştirme uygulanır; aşırı keskinleştirmenin yüksek frekanslı gürültüyü ve kenar halelerini nasıl geri getirdiği gösterilir.
5. **Aşama 5 — Çizik ve Hasar Giderme (Inpainting):** Beyaz (`255`) alanların onarılacağı tek kanallı `uint8` maske ile `cv2.INPAINT_TELEA` ve `cv2.INPAINT_NS` algoritmaları karşılaştırılır. Maske bulunamazsa veya boyutu uyuşmazsa sistem hata vermeden aşamayı güvenli şekilde atlar.
6. **Aşama 6 — Birleşik İyileştirme Pipeline'ı (`fotograf_iyilestir()`):** Tüm adımları doğru sırada (`Yükleme -> Gürültü Giderme -> Varsa Inpainting -> LAB/CLAHE -> Hafif Unsharp Mask`) çalıştıran, her adımı parametrelerle açılıp kapatılabilen ana fonksiyon tanımlanır.
7. **Aşama 7 — Sonuçların Karşılaştırılması:** Orijinal girdi, ara aşama çıktıları ve final görüntü, altlarında `L` kanalı parlaklık histogramlarıyla birlikte tek bir Matplotlib düzeninde sunulur.
8. **Aşama 8 — Sayısal Kalite Değerlendirmesi:** Ortalama parlaklık, kontrast (standart sapma) ve keskinlik (`Laplacian Variance`) tablolaştırılır. `PSNR` ve `SSIM` yalnızca temiz referanslı sentetik testte hesaplanır.
9. **Aşama 9 & İnce Ayar (Bölüm 10–12):** İlk çalıştırmada düz yüzeylerde kalan tekil tuz-biber noktacıklarını gidermek için `Median Blur (3×3)` ön işlemi + yumuşatılmış `NLM (h=4, hColor=4)` + dengeli `CLAHE (clipLimit=2.2)` + `Unsharp Mask (sigma=1.0, miktar=0.60)` hibrit ayarı entegre edilir; ayrıca gerçek insan fotoğrafları için ayrılmış test akışı yer alır.
10. **Bölüm 12 — Otomatik Çizik ve Hasar Tespiti:** Maske gerektirmeden iki dedektörle hasar maskesi çıkarılır: uzun ince çizikler için **White Top-Hat (`3×3`) + yönlü doğrusal açma** (0°–180°, 6° adımlı çizgi biçimli yapısal elemanlar), toz ve benekler için **Otsu ile koyu zemin ayrımı + robust (medyan + 5·MAD) eşik**. Parametreler görüntü boyutuna ve istatistiğine göre kendini ayarlar; maske görüntünün `%5`'ini aşarsa eşikler otomatik yükseltilir. Onarım sırası: `Median -> Inpainting (TELEA) -> NLM -> LAB/CLAHE -> Unsharp Mask`. Bölüm sonunda herhangi bir fotoğrafı tek hücrede onaran **canlı demo** bulunur.
11. **Bölüm 13 — Sararma/Solma Düzeltme, Modüler Yapı ve Web Arayüzü:** Sararmış fotoğraflarda LAB uzayında **Gray-World** varsayımıyla A/B kanallarının kayması giderilir; solmuş fotoğraflarda `L` kanalına **%1–%99 yüzdelik seviye germe** uygulanır (basamaklanmayı önlemek için NLM'den önce). Tüm işlem hattı `restorasyon.py` modülüne taşınmış ve notebook ile **piksel düzeyinde aynı sonucu** verdiği bir tutarlılık testiyle doğrulanmıştır.
12. **Bölüm 14 — Akademik Değerlendirme:** Algoritmaların avantaj/dezavantajları, metriklerin yorumu ve sistemin sınırlılıkları.

---

## Örnek Sonuçlar

Aşağıdaki görseller `outputs/` klasöründeki gerçek çalıştırma çıktılarından alınmıştır:

### 1. Öncesi ve Sonrası (Orijinal Girdi vs Önceki Final vs Optimize Final)

![Önceki ve Optimize Final Karşılaştırması](outputs/10_onceki_vs_optimize_karsilastirma.png)

| Girdi (Bozulmuş Sentetik) | Final İyileştirilmiş Çıktı |
| :---: | :---: |
| ![Orijinal Girdi](outputs/01_girdi_goruntu.png) | ![Final İyileştirilmiş](outputs/09_final_iyilestirilmis.png) |

### 2. Pipeline Aşamaları ve Parlaklık (`L`) Histogramları

![Pipeline Karşılaştırma ve Histogramlar](outputs/07_karsilastirma_ve_histogramlar.png)

### 3. Çizik ve Hasar Onarımı (Inpainting: `TELEA` vs `NS`)

| Hasarlı Girdi | Hasar Maskesi (Beyaz=Onar) | `INPAINT_TELEA` | `INPAINT_NS` |
| :---: | :---: | :---: | :---: |
| ![Inpaint Girdi](outputs/05_inpaint_girdi.png) | ![Inpaint Maske](outputs/05_inpaint_maske.png) | ![Inpaint TELEA](outputs/05_inpaint_telea.png) | ![Inpaint NS](outputs/05_inpaint_ns.png) |

### 4. Sentetik Testte Elde Edilen Sayısal Metrikler

| Model / Aşama | PSNR (dB) | SSIM | Ortalama Parlaklık | Kontrast (Std) | Keskinlik (Lap.Var) |
|---|---:|---:|---:|---:|---:|
| **Orijinal Girdi (Bozulmuş)** | 16.96 | 0.3274 | 135.58 | 25.07 | 2480.28 |
| **Önceki Final (`NLM7 + CLAHE2.5 + USM0.55`)** | 17.78 | 0.6396 | 133.19 | 31.83 | 2082.12 |
| **Optimize Final (`Med3+NLM4 + CLAHE2.2 + USM0.60`)** | **18.27** | **0.8121** | 134.57 | 29.56 | 75.87 |

> **Not:** Önceki finaldeki `2082.12` Laplacian varyansı gerçek keskinlikten değil, düz yüzeylerde kalan tuz-biber noktacıklarının keskinleştirme ile büyümesinden kaynaklanan yapay gürültü artışıydı. Hibrit optimizasyon bu noktacıkları temizleyerek `SSIM` skorunu `0.6396`'dan `0.8121`'e yükseltmiştir.

### 5. Gerçek İnsan Portresi Testi (Referanssız Doğrulama)

`images/` klasöründe bulunan gerçek eski siyah-beyaz insan portresi (`580×800`) dinamik olarak seçilip renklendirme yapılmadan, yüz detaylarını koruyan yumuşatılmış parametrelerle (`Med3+NLM4 + LAB-CLAHE(1.1) + Unsharp(0.30)`) işlenmiştir:

![Gerçek Portre Karşılaştırması](outputs/11_gercek_portre_karsilastirma.png)

![Gerçek Portre Aşamaları](outputs/gercek_fotograflar/A-blurry-and-scratched-black-and-white-old-photo_asamalar.png)

| Durum | Ortalama Parlaklık | Kontrast (Std) | Keskinlik (Lap.Var) |
|---|---:|---:|---:|
| **Orijinal Portre** | 89.59 | 52.59 | 204.78 |
| **İyileştirilmiş Portre** | 94.94 | 61.32 | 150.45 |

- **Gözlem:** Arka plandaki toz/noktacık gürültüsü temizlenmiş, siyah-beyaz/gri ton korunmuş; yüz, göz, saç ve kıyafet dokuları yanmadan doğal kontrast dengesi sağlanmıştır.
- **Inpainting ve Referans Notu:** Bölüm 11'de maske verilmediği için çizik onarımı atlanmıştır; bu eksiklik Bölüm 12'deki otomatik çizik tespiti ile giderilmiştir. Temiz referans bulunmadığı için gerçek portrede `PSNR` ve `SSIM` hesaplanmamıştır.

### 6. Otomatik Çizik Tespiti ile Onarım (Bölüm 12)

Aynı portrede hasar maskesi elle hazırlanmadan otomatik çıkarılmış ve çizikler onarılmıştır. Kırmızı alanlar tespit edilen uzun çizikleri, sarı alanlar toz/benekleri gösterir:

![Otomatik Maske Adımları](outputs/12_otomatik_maske_adimlari.png)

![Maskesiz ve Otomatik Maskeli Onarım Karşılaştırması](outputs/12_maskesiz_vs_otomatik_maske.png)

| Durum | Ortalama Parlaklık | Kontrast (Std) | Keskinlik (Lap.Var) |
|---|---:|---:|---:|
| **Orijinal Portre** | 89.59 | 52.59 | 204.78 |
| **Bölüm 11 (Maskesiz)** | 94.94 | 61.32 | 150.45 |
| **Bölüm 12 (Otomatik Maske)** | 94.61 | 61.10 | 110.73 |

- **Gözlem:** Arka plandaki ve kızın saçından geçen uzun çizikler onarılmış; yüz, göz, diş ve inci kolye gibi küçük parlak detaylar korunmuştur. Maske görüntünün yaklaşık `%4.5`'ini kapsamaktadır.
- **Metrik Notu:** Çizikler yüksek frekanslı yapılar olduğundan onarıldıklarında `Laplacian Variance` değerinin düşmesi beklenen bir sonuçtur; parlaklık ve kontrast Bölüm 11 ile aynı düzeyde kalmıştır.
- **Genelleme Testi:** Aynı fonksiyon farklı çözünürlüklerde (400, 800 ve 1600 piksel genişlik) ve çiziksiz temiz görüntülerde de denenmiştir; temiz görüntülerde maske `%0.3`'ün altında kalarak gereksiz onarım yapılmamıştır.

### 7. Sararma ve Solma Düzeltme (Bölüm 13)

Gerçek portreden kontrollü olarak üretilen sararmış ve solmuş kopyada, renk düzeltmesi olmadan yapılan onarım sarı tonu korur (LAB B sapması `+10.4`). Sararma ve solma düzeltme ile B sapması `≈ 0`'a iner ve ton aralığı açılır:

![Sararma ve Solma Düzeltme](outputs/13_sararma_solma_duzeltme.png)

---

## Web Arayüzü: Eski Fotoğraf Onarım Stüdyosu

![Maske Düzenleme](docs/arayuz_maske_duzenle.jpg)

| Özellik | Açıklama |
|---|---|
| **Sürgülü önce/sonra** | Orijinal ve onarılmış fotoğraf üst üste; sürgü fare veya ← → tuşlarıyla kaydırılır |
| **Canlı parametreler** | Sararma, solma, çizik eşiği, inpainting yöntemi ve yarıçapı, median, NLM, CLAHE, keskinlik |
| **Sararma önerisi** | LAB B sapması 4'ün üzerindeyse sararma düzeltmeyi açmayı önerir |
| **Maske düzenleme fırçası** | Kırmızı: otomatik çizik, sarı: benek, mavi: elle eklenen, gri: elle silinen. Otomatik tespitin kaçırdığı çizikler boyanır, yanlış işaretler silinir |
| **Adımlar ve metrikler** | İşlem hattının her adımının görseli, önce/sonra metrik tablosu, maske parametreleri ve adım süreleri |
| **Dışa aktarma** | PNG indirme veya `outputs/arayuz/` klasörüne önce/sonra görseliyle kaydetme |

**Mimari:** `arayuz/index.html` ⟷ JSON API ⟷ `app.py` ⟶ `restorasyon.py`. Otomatik maske önbelleğe alınır ve yalnızca onu etkileyen ayarlar değişince yeniden hesaplanır. Arayüzde fotoğraflar hız için en uzun kenarı 1600 piksel olacak şekilde küçültülür.

---

## Sistemin Sınırlılıkları

- **Otomatik Çizik Tespitinin Sınırları:** Bölüm 12'deki tespit kural tabanlıdır; çok soluk, kısa veya kavisli çizikleri kaçırabilir, düz ve ince gerçek detayları (ör. ince çubuklar) yer yer çizik sanabilir. Küçük çözünürlüklü fotoğraflarda yanlış onarımı önlemek için daha temkinli davranır. Büyük ve karmaşık kayıp alanlarda (ör. tamamen silinmiş yüz parçaları) klasik inpainting bulanık dolgu üretebilir.
- **Renk Düzeltmenin Sınırları:** Gray-World varsayımı sahnenin ortalamasının nötr gri olduğunu kabul eder; sahne baskın biçimde tek renkliyse yanlış düzeltme yapabilir. Seviye germe gürültüyü de belirginleştirebilir.
- **Referanssız Fotoğraflarda `PSNR` / `SSIM` Hesaplanamaması:** Gerçek eski fotoğraflarda bozulmamış orijinal kopya mevcut olmadığından `PSNR` ve `SSIM` metrikleri hesaplanmaz; bu değerler yalnızca sentetik referanslı doğrulama için geçerlidir.
- **Klasik Yöntemlerin Kapsamı:** Sistem klasik görüntü işleme filtrelerine dayanır; otomatik yüz tanıma veya yapay zekâ tabanlı siyah-beyaz fotoğraf renklendirme iddiası taşımaz.
