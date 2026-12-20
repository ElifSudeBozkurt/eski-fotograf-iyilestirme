"""
app.py — Eski Fotoğraf Onarım Stüdyosu (web arayüzü)

Çalıştırma:
    python app.py              -> http://127.0.0.1:8000 adresini tarayıcıda açar
    python app.py --port 8080  -> farklı port
    python app.py --tarayici-acma

Ek kütüphane gerektirmez: Python'un yerleşik http.server modülü ile çalışan küçük bir JSON API'dir.
Görüntü işleme restorasyon.py modülünde yapılır; arayüz dosyaları arayuz/ klasöründedir.
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import re
import threading
import time
import uuid
import webbrowser
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np

import restorasyon as rs

PROJE_DIZINI = Path(__file__).resolve().parent
ARAYUZ_DIZINI = PROJE_DIZINI / "arayuz"
IMAGES_DIR = PROJE_DIZINI / "images"
CIKTI_DIZINI = PROJE_DIZINI / "outputs" / "arayuz"

MAKS_KENAR = 1600            # Arayüzde hızlı çalışmak için en uzun kenar sınırı (piksel)
MAKS_ISTEK_BAYT = 60 * 1024 * 1024
MAKS_OTURUM = 12             # Bellekte tutulacak en fazla fotoğraf sayısı

OTURUMLAR: dict[str, dict] = {}
KILIT = threading.Lock()


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------
def data_url_coz(data_url: str) -> bytes:
    """'data:image/png;base64,....' metnini baytlara çevirir."""
    if "," in data_url:
        data_url = data_url.split(",", 1)[1]
    return base64.b64decode(data_url)


def data_url_yap(goruntu: np.ndarray, bicim: str = ".jpg", kalite: int = 92) -> str:
    parametre = [cv2.IMWRITE_JPEG_QUALITY, kalite] if bicim == ".jpg" else [cv2.IMWRITE_PNG_COMPRESSION, 3]
    basarili, tampon = cv2.imencode(bicim, goruntu, parametre)
    if not basarili:
        raise ValueError("Görüntü kodlanamadı")
    mime = "image/jpeg" if bicim == ".jpg" else "image/png"
    return f"data:{mime};base64," + base64.b64encode(tampon.tobytes()).decode("ascii")


def maske_coz(data_url: str | None, hw: tuple[int, int]) -> np.ndarray | None:
    """Arayüzde fırçayla çizilen maskeyi (beyaz = işaretli) görüntü boyutunda 0/255 diziye çevirir."""
    if not data_url:
        return None
    maske = cv2.imdecode(np.frombuffer(data_url_coz(data_url), np.uint8), cv2.IMREAD_UNCHANGED)
    if maske is None:
        return None
    if maske.ndim == 3:
        maske = maske[..., 3] if maske.shape[2] == 4 else cv2.cvtColor(maske, cv2.COLOR_BGR2GRAY)
    if maske.shape[:2] != hw:
        maske = cv2.resize(maske, (hw[1], hw[0]), interpolation=cv2.INTER_NEAREST)
    maske = np.where(maske > 127, 255, 0).astype(np.uint8)
    return maske if maske.any() else None


def guvenli_ad(ad: str) -> str:
    kok = Path(ad or "foto").stem
    kok = re.sub(r"[^\w\-]+", "_", kok, flags=re.UNICODE).strip("_")
    return kok[:60] or "foto"


def oturum_ekle(goruntu: np.ndarray, ad: str) -> dict:
    goruntu = rs.boyut_sinirla(goruntu, MAKS_KENAR)
    kimlik = uuid.uuid4().hex[:12]
    with KILIT:
        if len(OTURUMLAR) >= MAKS_OTURUM:  # en eskiyi at
            OTURUMLAR.pop(min(OTURUMLAR, key=lambda k: OTURUMLAR[k]["zaman"]))
        OTURUMLAR[kimlik] = {"goruntu": goruntu, "ad": guvenli_ad(ad), "maske_onbellek": {}, "son_sonuc": None,
                             "zaman": time.time()}
    h, w = goruntu.shape[:2]
    return {"id": kimlik, "ad": OTURUMLAR[kimlik]["ad"], "genislik": w, "yukseklik": h,
            "onizleme": data_url_yap(goruntu), "renk_sapmasi": rs.renk_sapmasi(goruntu)}


def ornek_listesi() -> list[str]:
    if not IMAGES_DIR.is_dir():
        return []
    dosyalar = [p for p in IMAGES_DIR.rglob("*")
                if p.is_file() and p.suffix.lower() in rs.DESTEKLENEN_UZANTILAR and "mask" not in p.stem.lower()]
    dosyalar.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return [str(p.relative_to(IMAGES_DIR)).replace("\\", "/") for p in dosyalar]


# ---------------------------------------------------------------------------
# API işlemleri
# ---------------------------------------------------------------------------
def api_onar(istek: dict) -> dict:
    oturum = OTURUMLAR.get(istek.get("id", ""))
    if oturum is None:
        raise KeyError("Fotoğraf oturumu bulunamadı. Lütfen fotoğrafı yeniden yükleyin.")
    oturum["zaman"] = time.time()
    goruntu = oturum["goruntu"]
    hw = goruntu.shape[:2]
    ayarlar = rs.Ayarlar.sozlukten(istek.get("ayarlar"))

    # Otomatik maske, yalnızca onu etkileyen ayarlar değişince yeniden hesaplanır (önbellek)
    anahtar = (round(ayarlar.sararma_gucu, 3), round(ayarlar.solma_gucu, 3), round(ayarlar.cizik_esigi, 3),
               ayarlar.benek_tespiti)
    oto = oturum["maske_onbellek"].get(anahtar) if ayarlar.otomatik_maske else None
    if ayarlar.otomatik_maske and oto is None:
        renk = rs.solma_duzelt(rs.sararma_duzelt(goruntu, ayarlar.sararma_gucu), ayarlar.solma_gucu)
        oto = rs.otomatik_hasar_maskesi(renk, ayarlar.cizik_esigi, ayarlar.benek_tespiti)
        oturum["maske_onbellek"] = {anahtar: oto}

    t0 = time.perf_counter()
    sonuc = rs.onar(goruntu, ayarlar, maske_coz(istek.get("ek_maske"), hw), maske_coz(istek.get("sil_maske"), hw), oto)
    toplam = time.perf_counter() - t0
    oturum["son_sonuc"] = sonuc["final"]

    kucuk = lambda g: data_url_yap(rs.boyut_sinirla(g, 520), ".jpg", 85)
    return {
        "final": data_url_yap(sonuc["final"], ".jpg", 94),
        "bindirme": data_url_yap(sonuc["bindirme"], ".jpg", 90),
        "adimlar": [{"ad": ad, "gorsel": kucuk(g)} for ad, g in sonuc["adimlar"]],
        "metrikler": sonuc["metrikler"],
        "sureler": sonuc["sureler"],
        "toplam_sure": round(toplam, 2),
        "kapsam_yuzde": sonuc["kapsam_yuzde"],
        "maske_parametreleri": sonuc["otomatik"].get("parametreler", {}),
    }


def api_indir(istek: dict) -> dict:
    oturum = OTURUMLAR.get(istek.get("id", ""))
    if oturum is None or oturum["son_sonuc"] is None:
        raise KeyError("Önce fotoğrafı onarın.")
    return {"ad": f"{oturum['ad']}_onarilmis.png", "png": data_url_yap(oturum["son_sonuc"], ".png")}


def api_kaydet(istek: dict) -> dict:
    oturum = OTURUMLAR.get(istek.get("id", ""))
    if oturum is None or oturum["son_sonuc"] is None:
        raise KeyError("Önce fotoğrafı onarın.")
    yol = CIKTI_DIZINI / f"{oturum['ad']}_onarilmis.png"
    rs.gorsel_kaydet(yol, oturum["son_sonuc"])
    karsilastirma = CIKTI_DIZINI / f"{oturum['ad']}_once_sonra.png"
    once = oturum["goruntu"]
    ayrac = np.full((once.shape[0], 6, 3), 255, np.uint8)
    rs.gorsel_kaydet(karsilastirma, np.hstack([once, ayrac, oturum["son_sonuc"]]))
    return {"yol": str(yol.relative_to(PROJE_DIZINI)).replace("\\", "/"),
            "karsilastirma": str(karsilastirma.relative_to(PROJE_DIZINI)).replace("\\", "/")}


def api_ornek_yukle(istek: dict) -> dict:
    ad = istek.get("ad", "")
    yol = (IMAGES_DIR / ad).resolve()
    if IMAGES_DIR.resolve() not in yol.parents or not yol.is_file():
        raise KeyError("Örnek fotoğraf bulunamadı.")
    return oturum_ekle(rs.gorsel_yukle(yol), yol.name)


POST_ISLEMLERI = {
    "/api/yukle": lambda i: oturum_ekle(rs.baytlardan_yukle(data_url_coz(i["gorsel"])), i.get("ad", "foto")),
    "/api/ornek_yukle": api_ornek_yukle,
    "/api/onar": api_onar,
    "/api/indir": api_indir,
    "/api/kaydet": api_kaydet,
}


# ---------------------------------------------------------------------------
# HTTP sunucusu
# ---------------------------------------------------------------------------
class Istekci(BaseHTTPRequestHandler):
    server_version = "OnarimStudyosu/1.0"

    def log_message(self, bicim, *args):  # sade konsol çıktısı
        ilk = str(args[0]) if args else ""
        if "/api/" in ilk:
            print(f"  {self.command} {self.path} -> {args[1] if len(args) > 1 else ''}")

    def _json(self, veri: dict, kod: int = 200) -> None:
        govde = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(govde)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(govde)

    def do_GET(self):
        yol = self.path.split("?", 1)[0]
        if yol == "/api/varsayilan":
            return self._json({"ayarlar": asdict(rs.Ayarlar()), "maks_kenar": MAKS_KENAR})
        if yol == "/api/ornekler":
            return self._json({"ornekler": ornek_listesi()})
        dosya = (ARAYUZ_DIZINI / ("index.html" if yol in ("", "/") else yol.lstrip("/"))).resolve()
        if ARAYUZ_DIZINI.resolve() not in (dosya, *dosya.parents) or not dosya.is_file():
            return self._json({"hata": "Bulunamadı"}, 404)
        icerik = dosya.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", (mimetypes.guess_type(dosya.name)[0] or "application/octet-stream")
                         + ("; charset=utf-8" if dosya.suffix in (".html", ".js", ".css") else ""))
        self.send_header("Content-Length", str(len(icerik)))
        self.end_headers()
        self.wfile.write(icerik)

    def do_POST(self):
        islem = POST_ISLEMLERI.get(self.path)
        if islem is None:
            return self._json({"hata": "Bilinmeyen istek"}, 404)
        uzunluk = int(self.headers.get("Content-Length", 0))
        if uzunluk > MAKS_ISTEK_BAYT:
            return self._json({"hata": "Dosya çok büyük (en fazla 60 MB)."}, 413)
        try:
            istek = json.loads(self.rfile.read(uzunluk) or b"{}")
            return self._json(islem(istek))
        except KeyError as hata:
            return self._json({"hata": str(hata).strip("'\"")}, 400)
        except ValueError as hata:
            return self._json({"hata": str(hata)}, 400)
        except Exception as hata:  # beklenmeyen hatalar arayüzde gösterilsin
            return self._json({"hata": f"Beklenmeyen hata: {hata}"}, 500)


def main() -> None:
    ayristirici = argparse.ArgumentParser(description="Eski Fotoğraf Onarım Stüdyosu")
    ayristirici.add_argument("--port", type=int, default=8000)
    ayristirici.add_argument("--tarayici-acma", action="store_true", help="Tarayıcıyı otomatik açma")
    argumanlar = ayristirici.parse_args()

    sunucu = None
    for port in range(argumanlar.port, argumanlar.port + 20):  # port doluysa sonrakini dene
        try:
            sunucu = ThreadingHTTPServer(("127.0.0.1", port), Istekci)
            break
        except OSError:
            continue
    if sunucu is None:
        raise SystemExit("Uygun port bulunamadı.")

    adres = f"http://127.0.0.1:{sunucu.server_port}"
    print("=" * 56)
    print("  Eski Fotoğraf Onarım Stüdyosu çalışıyor")
    print(f"  Adres : {adres}")
    print("  Durdurmak için bu pencerede Ctrl + C")
    print("=" * 56)
    if not argumanlar.tarayici_acma:
        threading.Timer(0.8, lambda: webbrowser.open(adres)).start()
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        print("\nSunucu durduruldu.")
    finally:
        sunucu.server_close()


if __name__ == "__main__":
    main()
