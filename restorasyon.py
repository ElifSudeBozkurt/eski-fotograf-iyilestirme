"""
restorasyon.py
==============
Eski fotoğraf iyileştirme ve onarma sisteminin yeniden kullanılabilir çekirdek modülü.

Notebook'ta (eski_fotograf_iyilestirme.ipynb) adım adım geliştirilen yöntemler burada
tek bir işlem hattında (pipeline) toplanmıştır. Hem web arayüzü (app.py) hem de notebook
bu modülü kullanabilir.

İşlem sırası:
    Sararma düzeltme -> Solma düzeltme (seviye germe) -> Median -> Hasar maskesi (otomatik + elle)
    -> Inpainting -> NLM -> LAB/CLAHE -> Unsharp Mask

Solma düzeltme gürültü gidermeden ÖNCE yapılır: NLM'den sonra yapılan germe, 8 bitlik dar ton
aralığını genişlettiği için basamaklanma (banding) üretir.
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from pathlib import Path

import cv2
import numpy as np

DESTEKLENEN_UZANTILAR = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}


# ---------------------------------------------------------------------------
# Ayarlar
# ---------------------------------------------------------------------------
@dataclass
class Ayarlar:
    """İşlem hattının tüm parametreleri. Varsayılanlar gerçek portre testinde (Bölüm 11-12) seçilen değerlerdir."""

    # Sararma / solma
    sararma_gucu: float = 0.0        # 0: kapalı, 1: renk kayması tamamen giderilir (gray-world, LAB)
    solma_gucu: float = 0.0          # 0: kapalı, 1: tam seviye germe (L kanalı, %1-%99)

    # Hasar tespiti ve onarım
    otomatik_maske: bool = True
    cizik_esigi: float = 4.0         # Doğrusal açma yanıt eşiği (küçük -> daha hassas)
    benek_tespiti: bool = True
    inpaint_yontemi: str = "telea"   # "telea" veya "ns"
    inpaint_yaricap: int = 3

    # Gürültü giderme
    median_ksize: int = 3            # 0 veya 1: kapalı
    nlm_h: float = 4.0               # 0: kapalı

    # Kontrast ve keskinlik
    clahe_clip: float = 1.1          # 0: kapalı
    unsharp_sigma: float = 0.9
    unsharp_miktar: float = 0.30     # 0: kapalı

    @classmethod
    def sozlukten(cls, veri: dict | None) -> "Ayarlar":
        """Arayüzden gelen sözlüğü tip dönüşümü yaparak Ayarlar nesnesine çevirir; bilinmeyen anahtarlar yok sayılır."""
        ayar = cls()
        for anahtar, varsayilan in asdict(ayar).items():
            if veri and anahtar in veri and veri[anahtar] is not None:
                tip = type(varsayilan)
                deger = veri[anahtar]
                if tip is bool:
                    deger = deger if isinstance(deger, bool) else str(deger).lower() in ("1", "true", "evet", "on")
                setattr(ayar, anahtar, tip(deger))
        return ayar


# ---------------------------------------------------------------------------
# Yükleme / kaydetme
# ---------------------------------------------------------------------------
def _bgr_yap(goruntu: np.ndarray) -> np.ndarray:
    if goruntu.ndim == 2:
        return cv2.cvtColor(goruntu, cv2.COLOR_GRAY2BGR)
    if goruntu.shape[2] == 4:
        return cv2.cvtColor(goruntu, cv2.COLOR_BGRA2BGR)
    return goruntu


def baytlardan_yukle(veri: bytes) -> np.ndarray:
    """Bellekteki dosya baytlarını (yükleme, indirme vb.) BGR görüntüye çevirir."""
    goruntu = cv2.imdecode(np.frombuffer(veri, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    if goruntu is None:
        raise ValueError("Görüntü çözülemedi. Desteklenen biçimler: " + ", ".join(sorted(DESTEKLENEN_UZANTILAR)))
    if goruntu.dtype != np.uint8:  # 16 bit TIFF vb.
        goruntu = cv2.normalize(goruntu, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    return _bgr_yap(goruntu)


def gorsel_yukle(yol: Path | str) -> np.ndarray:
    """Türkçe karakterli yolları da destekleyen güvenli yükleme."""
    yol = Path(yol)
    if not yol.is_file():
        raise FileNotFoundError(f"Görsel bulunamadı: {yol}")
    if yol.suffix.lower() not in DESTEKLENEN_UZANTILAR:
        raise ValueError(f"Desteklenmeyen biçim: {yol.suffix}")
    return baytlardan_yukle(yol.read_bytes())


def gorsel_kaydet(yol: Path | str, goruntu: np.ndarray) -> None:
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    basarili, tampon = cv2.imencode(yol.suffix or ".png", goruntu)
    if not basarili:
        raise ValueError(f"Kaydedilemedi: {yol}")
    tampon.tofile(str(yol))


def boyut_sinirla(goruntu: np.ndarray, maks_kenar: int) -> np.ndarray:
    """En uzun kenarı maks_kenar'dan büyükse görüntüyü orantılı küçültür (arayüzde hızlı önizleme için)."""
    h, w = goruntu.shape[:2]
    if max(h, w) <= maks_kenar:
        return goruntu
    oran = maks_kenar / max(h, w)
    return cv2.resize(goruntu, (round(w * oran), round(h * oran)), interpolation=cv2.INTER_AREA)


# ---------------------------------------------------------------------------
# Sararma ve solma düzeltme
# ---------------------------------------------------------------------------
def sararma_duzelt(goruntu_bgr: np.ndarray, guc: float = 1.0) -> np.ndarray:
    """
    Gray-World varsayımıyla LAB uzayında renk kaymasını giderir.
    Nötr (gri) bir sahnede A ve B kanallarının ortalaması 128 olmalıdır. Sararmış bir fotoğrafta
    B kanalı (mavi-sarı ekseni) 128'in üzerine kayar. Ortalama sapma, `guc` oranında çıkarılır.
    """
    if guc <= 0:
        return goruntu_bgr
    lab = cv2.cvtColor(goruntu_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    for kanal in (1, 2):
        sapma = float(lab[..., kanal].mean()) - 128.0
        lab[..., kanal] -= guc * sapma
    return cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)


def solma_duzelt(goruntu_bgr: np.ndarray, guc: float = 1.0, alt_yuzde: float = 1.0, ust_yuzde: float = 99.0) -> np.ndarray:
    """
    Solmuş (dar ton aralığına sıkışmış) fotoğrafta L kanalına yüzdelik tabanlı seviye germe uygular.
    %1 ve %99 yüzdelikleri 0 ve 255'e eşlenir; uç piksellerin (toz, leke) germeyi bozması önlenir.
    """
    if guc <= 0:
        return goruntu_bgr
    lab = cv2.cvtColor(goruntu_bgr, cv2.COLOR_BGR2LAB)
    l_kanal = lab[..., 0].astype(np.float32)
    alt, ust = np.percentile(l_kanal, (alt_yuzde, ust_yuzde))
    if ust - alt < 1:
        return goruntu_bgr
    gerilmis = np.clip((l_kanal - alt) * 255.0 / (ust - alt), 0, 255)
    lab[..., 0] = np.clip((1 - guc) * l_kanal + guc * gerilmis, 0, 255).astype(np.uint8)
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


def renk_sapmasi(goruntu_bgr: np.ndarray) -> dict[str, float]:
    """LAB A/B ortalamalarının 128'den sapması (pozitif B = sarı kayma)."""
    lab = cv2.cvtColor(goruntu_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    return {"a_sapma": float(lab[..., 1].mean() - 128), "b_sapma": float(lab[..., 2].mean() - 128)}


# ---------------------------------------------------------------------------
# Otomatik hasar maskesi (Notebook Bölüm 12)
# ---------------------------------------------------------------------------
def _tek_sayi(deger: float, en_az: int = 3) -> int:
    deger = max(int(round(deger)), en_az)
    return deger if deger % 2 == 1 else deger + 1


def cizgi_cekirdekleri_olustur(uzunluk: int, aci_adimi: float = 6) -> list[np.ndarray]:
    """0°-180° arasında döndürülmüş, 1 piksel kalınlığında çizgi biçimli yapısal elemanlar üretir."""
    cekirdekler = []
    merkez = uzunluk // 2
    for aci in np.arange(0, 180, aci_adimi):
        cekirdek = np.zeros((uzunluk, uzunluk), dtype=np.uint8)
        dx = np.cos(np.deg2rad(aci)) * merkez
        dy = np.sin(np.deg2rad(aci)) * merkez
        cv2.line(cekirdek, (int(round(merkez - dx)), int(round(merkez - dy))),
                 (int(round(merkez + dx)), int(round(merkez + dy))), 1, 1)
        cekirdekler.append(cekirdek)
    return cekirdekler


def otomatik_hasar_maskesi(
    goruntu_bgr: np.ndarray,
    cizik_esigi: float = 4.0,
    benek_tespiti: bool = True,
    benek_esigi: float | None = None,
    maks_kapsam: float = 0.05,
) -> dict[str, object]:
    """
    Uzun ince çizikleri (white top-hat + yönlü doğrusal açma) ve koyu zemindeki toz/benekleri
    (Otsu + medyan/MAD eşik) tespit ederek 0/255 inpainting maskesi üretir.
    Boyut parametreleri görüntü çözünürlüğüne göre ölçeklenir; maske görüntünün `maks_kapsam`
    oranını aşarsa eşikler otomatik yükseltilir.
    """
    gri_orijinal = cv2.cvtColor(goruntu_bgr, cv2.COLOR_BGR2GRAY)
    orijinal_hw = gri_orijinal.shape

    # 800 pikselden küçük görüntüler tespit için büyütülür (ince gerçek detaylar çizik sanılmasın)
    buyutme = max(1.0, 800.0 / max(orijinal_hw))
    gri = (cv2.resize(gri_orijinal, None, fx=buyutme, fy=buyutme, interpolation=cv2.INTER_LINEAR)
           if buyutme > 1.0 else gri_orijinal)
    olcek = max(gri.shape) / 800.0

    k_tophat = _tek_sayi(3 * olcek, 3)
    cizgi_boyu = _tek_sayi(35 * olcek, 17)
    k_arka_plan = _tek_sayi(41 * olcek, 15)
    maks_benek_alani = max(4, int(12 * olcek ** 2))

    # 1) White top-hat
    yapisal = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_tophat, k_tophat))
    tophat = cv2.morphologyEx(gri, cv2.MORPH_TOPHAT, yapisal)

    # 2) Yönlü doğrusal açma
    tophat_yumusak = cv2.GaussianBlur(tophat, (0, 0), 0.8)
    cizgi_yaniti = np.zeros_like(tophat)
    for cekirdek in cizgi_cekirdekleri_olustur(cizgi_boyu):
        cizgi_yaniti = cv2.max(cizgi_yaniti, cv2.morphologyEx(tophat_yumusak, cv2.MORPH_OPEN, cekirdek))

    # 3) Otsu ile koyu zemin ayrımı
    arka_plan = cv2.medianBlur(gri, k_arka_plan)
    otsu_esigi, _ = cv2.threshold(arka_plan, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    koyu_zemin = arka_plan <= otsu_esigi

    # 4) Benek eşiği (medyan + 5*MAD)
    if benek_esigi is None:
        degerler = tophat[koyu_zemin].astype(np.float32) if koyu_zemin.any() else tophat.astype(np.float32)
        medyan = float(np.median(degerler))
        mad = float(np.median(np.abs(degerler - medyan))) * 1.4826 + 1.0
        benek_esigi = max(18.0, medyan + 5.0 * mad)

    def maskeleri_uret(c_esik: float, b_esik: float) -> tuple[np.ndarray, np.ndarray]:
        aday = (cizgi_yaniti >= c_esik).astype(np.uint8) * 255
        sayi, etiket, ist, _ = cv2.connectedComponentsWithStats(aday, connectivity=8)
        uzun = [i for i in range(1, sayi)
                if np.hypot(ist[i, cv2.CC_STAT_WIDTH], ist[i, cv2.CC_STAT_HEIGHT]) >= 1.5 * cizgi_boyu]
        cizik = np.isin(etiket, uzun).astype(np.uint8) * 255

        benek = np.zeros_like(cizik)
        if benek_tespiti:
            aday = ((tophat >= b_esik) & koyu_zemin).astype(np.uint8) * 255
            sayi, etiket, ist, _ = cv2.connectedComponentsWithStats(aday, connectivity=8)
            kucuk = np.where(ist[1:, cv2.CC_STAT_AREA] <= maks_benek_alani)[0] + 1
            benek = np.isin(etiket, kucuk).astype(np.uint8) * 255
        return cizik, benek

    def orijinal_boyuta(m: np.ndarray) -> np.ndarray:
        if buyutme > 1.0:
            m = cv2.resize(m, (orijinal_hw[1], orijinal_hw[0]), interpolation=cv2.INTER_AREA)
            m = np.where(m > 64, 255, 0).astype(np.uint8)
        return m

    def son_maske(cizik: np.ndarray, benek: np.ndarray):
        cizik, benek = orijinal_boyuta(cizik), orijinal_boyuta(benek)
        return cizik, benek, cv2.dilate(cv2.bitwise_or(cizik, benek), np.ones((3, 3), np.uint8))

    c_esik = float(cizik_esigi) / np.sqrt(buyutme)
    b_esik = float(benek_esigi) / np.sqrt(buyutme)
    cizik_maskesi, benek_maskesi, maske = son_maske(*maskeleri_uret(c_esik, b_esik))

    # 5) Güvenlik sınırı
    yukseltme = 0
    while (maske > 0).mean() > maks_kapsam and yukseltme < 8:
        c_esik *= 1.2
        b_esik *= 1.2
        cizik_maskesi, benek_maskesi, maske = son_maske(*maskeleri_uret(c_esik, b_esik))
        yukseltme += 1

    return {
        "cizik_maskesi": cizik_maskesi,
        "benek_maskesi": benek_maskesi,
        "maske": maske,
        "parametreler": {
            "buyutme": round(buyutme, 2), "olcek": round(olcek, 2), "tophat_ksize": k_tophat,
            "cizgi_boyu_L": cizgi_boyu, "otsu_esigi": float(otsu_esigi), "cizik_esigi": round(c_esik, 2),
            "benek_esigi": round(b_esik, 2), "esik_yukseltme": yukseltme,
        },
    }


def maske_bindir(goruntu_bgr: np.ndarray, cizik_maskesi: np.ndarray, benek_maskesi: np.ndarray,
                 elle_eklenen: np.ndarray | None = None, elle_silinen: np.ndarray | None = None) -> np.ndarray:
    """Çizikleri kırmızı, benekleri sarı, elle eklenenleri mavi, elle silinenleri gri gösterir."""
    bindirme = goruntu_bgr.copy()
    bindirme[cizik_maskesi > 0] = (0, 0, 255)
    bindirme[benek_maskesi > 0] = (0, 255, 255)
    if elle_eklenen is not None:
        bindirme[elle_eklenen > 0] = (255, 120, 0)
    if elle_silinen is not None:
        bindirme[elle_silinen > 0] = goruntu_bgr[elle_silinen > 0] // 2 + 64
    return bindirme


# ---------------------------------------------------------------------------
# Metrikler
# ---------------------------------------------------------------------------
def kalite_metrikleri(goruntu_bgr: np.ndarray) -> dict[str, float]:
    """Referanssız temel kalite istatistikleri (Notebook Aşama 8)."""
    gri = cv2.cvtColor(goruntu_bgr, cv2.COLOR_BGR2GRAY)
    return {
        "parlaklik": float(gri.mean()),
        "kontrast_std": float(gri.std()),
        "keskinlik_lap_var": float(cv2.Laplacian(gri, cv2.CV_64F).var()),
        **renk_sapmasi(goruntu_bgr),
    }


# ---------------------------------------------------------------------------
# Birleşik işlem hattı
# ---------------------------------------------------------------------------
def onar(
    goruntu_bgr: np.ndarray,
    ayarlar: Ayarlar | None = None,
    elle_eklenen: np.ndarray | None = None,
    elle_silinen: np.ndarray | None = None,
    otomatik_maske_sonucu: dict | None = None,
) -> dict[str, object]:
    """
    Tüm iyileştirme adımlarını sırayla uygular.

    elle_eklenen / elle_silinen: Görüntüyle aynı boyutta 0/255 maskeler. Kullanıcının fırçayla
    eklediği bölgeler otomatik maskeye eklenir, sildiği bölgeler maskeden çıkarılır.
    otomatik_maske_sonucu: Önceden hesaplanmış otomatik maske (arayüzde önbellek için).
    """
    ayarlar = ayarlar or Ayarlar()
    sureler: dict[str, float] = {}
    adimlar: list[tuple[str, np.ndarray]] = [("Orijinal", goruntu_bgr)]
    h, w = goruntu_bgr.shape[:2]

    def zamanla(ad: str, t0: float) -> None:
        sureler[ad] = round(time.perf_counter() - t0, 3)

    # 1) Sararma, 2) solma ve 3) median
    t0 = time.perf_counter()
    mevcut = sararma_duzelt(goruntu_bgr, ayarlar.sararma_gucu)
    if ayarlar.sararma_gucu > 0:
        adimlar.append(("Sararma Düzeltme", mevcut))
    mevcut = solma_duzelt(mevcut, ayarlar.solma_gucu)
    if ayarlar.solma_gucu > 0:
        adimlar.append(("Solma Düzeltme", mevcut))
    renk_duzeltilmis = mevcut  # otomatik maske, ton aralığı düzeltilmiş görüntü üzerinde aranır
    if ayarlar.median_ksize >= 3:
        mevcut = cv2.medianBlur(mevcut, _tek_sayi(ayarlar.median_ksize))
        adimlar.append((f"Median ({ayarlar.median_ksize}x{ayarlar.median_ksize})", mevcut))
    zamanla("on_islem", t0)

    # 4) Hasar maskesi (otomatik + elle düzeltme)
    t0 = time.perf_counter()
    bos = np.zeros((h, w), np.uint8)
    if ayarlar.otomatik_maske:
        oto = otomatik_maske_sonucu or otomatik_hasar_maskesi(renk_duzeltilmis, ayarlar.cizik_esigi, ayarlar.benek_tespiti)
    else:
        oto = {"cizik_maskesi": bos, "benek_maskesi": bos, "maske": bos, "parametreler": {}}
    maske = oto["maske"].copy()
    if elle_eklenen is not None:
        maske = cv2.bitwise_or(maske, elle_eklenen)
    if elle_silinen is not None:
        maske[elle_silinen > 0] = 0
    zamanla("maske", t0)

    # 5) Inpainting
    t0 = time.perf_counter()
    if np.count_nonzero(maske):
        bayrak = cv2.INPAINT_NS if ayarlar.inpaint_yontemi == "ns" else cv2.INPAINT_TELEA
        mevcut = cv2.inpaint(mevcut, maske, ayarlar.inpaint_yaricap, bayrak)
        adimlar.append((f"Inpainting ({ayarlar.inpaint_yontemi.upper()})", mevcut))
    zamanla("inpainting", t0)

    # 6) NLM
    t0 = time.perf_counter()
    if ayarlar.nlm_h > 0:
        mevcut = cv2.fastNlMeansDenoisingColored(mevcut, None, ayarlar.nlm_h, ayarlar.nlm_h, 7, 21)
        adimlar.append((f"NLM (h={ayarlar.nlm_h:g})", mevcut))
    zamanla("nlm", t0)

    # 7) CLAHE, 8) Unsharp
    t0 = time.perf_counter()
    if ayarlar.clahe_clip > 0:
        lab = cv2.cvtColor(mevcut, cv2.COLOR_BGR2LAB)
        lab[..., 0] = cv2.createCLAHE(clipLimit=ayarlar.clahe_clip, tileGridSize=(8, 8)).apply(lab[..., 0])
        mevcut = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
        adimlar.append((f"CLAHE ({ayarlar.clahe_clip:g})", mevcut))
    if ayarlar.unsharp_miktar > 0:
        f32 = mevcut.astype(np.float32)
        bulanik = cv2.GaussianBlur(f32, (0, 0), ayarlar.unsharp_sigma)
        mevcut = np.clip(f32 + ayarlar.unsharp_miktar * (f32 - bulanik), 0, 255).astype(np.uint8)
        adimlar.append((f"Unsharp ({ayarlar.unsharp_miktar:g})", mevcut))
    zamanla("kontrast_keskinlik", t0)

    return {
        "final": mevcut,
        "maske": maske,
        "otomatik": oto,
        "bindirme": maske_bindir(goruntu_bgr, oto["cizik_maskesi"], oto["benek_maskesi"], elle_eklenen, elle_silinen),
        "adimlar": adimlar,
        "sureler": sureler,
        "kapsam_yuzde": round(100 * float((maske > 0).mean()), 2),
        "metrikler": {"once": kalite_metrikleri(goruntu_bgr), "sonra": kalite_metrikleri(mevcut)},
    }


if __name__ == "__main__":
    import argparse

    ayristirici = argparse.ArgumentParser(description="Eski fotoğrafı komut satırından onarır.")
    ayristirici.add_argument("girdi", help="Girdi fotoğrafı")
    ayristirici.add_argument("-o", "--cikti", help="Çıktı yolu (varsayılan: outputs/<ad>_onarilmis.png)")
    ayristirici.add_argument("--sararma", type=float, default=0.0, help="Sararma düzeltme gücü (0-1)")
    ayristirici.add_argument("--solma", type=float, default=0.0, help="Solma düzeltme gücü (0-1)")
    argumanlar = ayristirici.parse_args()

    girdi = Path(argumanlar.girdi)
    sonuc = onar(gorsel_yukle(girdi), Ayarlar(sararma_gucu=argumanlar.sararma, solma_gucu=argumanlar.solma))
    cikti = Path(argumanlar.cikti) if argumanlar.cikti else Path("outputs") / f"{girdi.stem}_onarilmis.png"
    gorsel_kaydet(cikti, sonuc["final"])
    print(f"Kaydedildi: {cikti}  (maske %{sonuc['kapsam_yuzde']}, süre {sum(sonuc['sureler'].values()):.2f} sn)")
