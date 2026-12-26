"""Wikipedia (i fatti) e Wikimedia Commons (le foto d'epoca) per gli episodi di Ferro e Fango.

Si usano solo foto di pubblico dominio o con licenza libera (CC0, CC BY, CC BY-SA): autore e
licenza finiscono sempre nella descrizione del video.
"""

import html
import json
import re
import time
from io import BytesIO
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps

Image.MAX_IMAGE_PIXELS = 400_000_000
RADICE = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "FerroEFangoBot/1.0 (https://www.youtube.com/@ferroefango; video di storia; python-requests)"}
LIBERE = re.compile(r"^\s*(public domain|pd\b|pd-|cc0|cc[ -]by([ -]sa)?\b|no restrictions|attribution\b)", re.I)
VIETATE = re.compile(r"\bnc\b|\bnd\b|fair use|gfdl", re.I)


def _chiedi(url, parametri=None, tentativi=6):
    ultimo = None
    for k in range(tentativi):
        try:
            r = requests.get(url, params=parametri, headers=UA, timeout=90)
            if r.status_code == 200:
                return r
            ultimo = f"HTTP {r.status_code}"
            if r.status_code not in (429, 500, 502, 503, 504):
                break
            attesa = r.headers.get("retry-after", "")
            time.sleep(min(90, float(attesa) if attesa.isdigit() else 4 * 2 ** k))
        except requests.RequestException as errore:
            ultimo = repr(errore)
            time.sleep(4 * 2 ** k)
    raise RuntimeError(f"{url[:90]}: {ultimo}")


def _testo(valore):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", valore or ""))).strip()


# ---------------------------------------------------------------- Wikipedia

def pagina(lingua, titolo):
    """Il testo di una voce, senza note e bibliografia. Stringa vuota se non esiste."""
    j = _chiedi(f"https://{lingua}.wikipedia.org/w/api.php",
                {"action": "query", "format": "json", "prop": "extracts", "explaintext": 1, "redirects": 1,
                 "titles": titolo}).json()
    testo = next(iter(j["query"]["pages"].values())).get("extract", "")
    fine = re.search(r"\n==+\s*(Note|Bibliografia|Voci correlate|Altri progetti|Collegamenti esterni|Notes|References|"
                     r"See also|External links|Bibliography|Further reading|Sources|Citations)\s*==+", testo)
    return testo[:fine.start()].strip() if fine else testo.strip()


def indirizzo(lingua, titolo):
    return f"https://{lingua}.wikipedia.org/wiki/" + requests.utils.quote(titolo.replace(" ", "_"))


# ---------------------------------------------------------------- Commons

def _scheda(p):
    i = (p.get("imageinfo") or [{}])[0]
    m = i.get("extmetadata") or {}
    v = lambda k: _testo((m.get(k) or {}).get("value", ""))
    return {"titolo": p["title"].removeprefix("File:"), "w": i.get("width", 0), "h": i.get("height", 0),
            "tipo": i.get("mime", ""), "licenza": v("LicenseShortName"), "autore": v("Artist")[:90],
            "data": v("DateTimeOriginal")[:40], "descrizione": v("ImageDescription")[:260],
            "url": i.get("url", ""), "anteprima": i.get("thumburl", ""), "pagina": i.get("descriptionurl", "")}


def _query(parametri, larghezza, giri=12):
    """Una domanda a Commons. Quando è occupato risponde 200 con dentro "error": si aspetta e si riprova."""
    richiesta = {"action": "query", "format": "json", "prop": "imageinfo", "iiprop": "extmetadata|size|url|mime",
                 "iiextmetadatafilter": "LicenseShortName|Artist|DateTimeOriginal|ImageDescription",
                 "iiurlwidth": larghezza, **parametri}
    pagine, seguito = {}, {}
    for giro in range(giri):
        j = _chiedi("https://commons.wikimedia.org/w/api.php", {**richiesta, **seguito}).json()
        if "error" in j:
            print("commons occupato:", j["error"].get("code"), flush=True)
            time.sleep(min(60, 6 * 2 ** min(giro, 4)))
            continue
        for k, p in ((j.get("query") or {}).get("pages") or {}).items():
            pagine.setdefault(k, {}).update(p)
        seguito = j.get("continue") or {}
        # si prosegue solo per completare le schede delle foto già trovate
        if not seguito or all(p.get("imageinfo") for p in pagine.values()):
            break
    return [_scheda(p) for p in sorted(pagine.values(), key=lambda p: p.get("index", 0)) if p.get("imageinfo")]


def usabile(f, minimo=700):
    return (f["tipo"] in ("image/jpeg", "image/png", "image/tiff", "image/webp") and max(f["w"], f["h"]) >= minimo
            and LIBERE.search(f["licenza"]) and not VIETATE.search(f["licenza"]))


def cerca(parole, quante=30):
    return [f for f in _query({"generator": "search", "gsrnamespace": 6, "gsrlimit": quante,
                               "gsrsearch": f"{parole} filetype:bitmap"}, 640, 6) if usabile(f)]


def categoria(nome, quante=60):
    return [f for f in _query({"generator": "categorymembers", "gcmtitle": f"Category:{nome}", "gcmtype": "file",
                               "gcmlimit": quante}, 640) if usabile(f)]


def dalle_voci(voci, massimo=70):
    """Le foto usate nelle voci di Wikipedia e quelle della categoria di Commons collegata (con le sottocategorie)."""
    titoli, categorie, foto = [], [], []
    for lingua, voce in voci:
        try:
            j = _chiedi(f"https://{lingua}.wikipedia.org/w/api.php",
                        {"action": "query", "format": "json", "prop": "images|pageprops", "ppprop": "wikibase_item",
                         "imlimit": "max", "redirects": 1, "titles": voce}).json()
            p = next(iter(j["query"]["pages"].values()))
            titoli += [i["title"].split(":", 1)[1] for i in p.get("images", [])]
            q = (p.get("pageprops") or {}).get("wikibase_item")
            if q:
                e = _chiedi("https://www.wikidata.org/w/api.php",
                            {"action": "wbgetclaims", "format": "json", "entity": q, "property": "P373"}).json()
                categorie += [c["mainsnak"]["datavalue"]["value"] for c in (e.get("claims") or {}).get("P373", [])]
        except Exception as errore:  # noqa: BLE001
            print("voce saltata:", voce, repr(errore)[:120])
    titoli = [t for t in dict.fromkeys(titoli) if t.lower().rsplit(".", 1)[-1] in ("jpg", "jpeg", "png", "tif", "tiff", "webp")]
    if titoli:
        foto += [f for f in schede(titoli, 640).values() if usabile(f)]
    for nome in dict.fromkeys(categorie):
        try:
            foto += categoria(nome)
            j = _chiedi("https://commons.wikimedia.org/w/api.php",
                        {"action": "query", "format": "json", "list": "categorymembers", "cmtitle": f"Category:{nome}",
                         "cmtype": "subcat", "cmlimit": 6}).json()
            for sotto in (j.get("query") or {}).get("categorymembers", []):
                foto += categoria(sotto["title"].split(":", 1)[1], 15)
        except Exception as errore:  # noqa: BLE001
            print("categoria saltata:", nome, repr(errore)[:120])
    foto = list({f["titolo"]: f for f in foto}.values())
    print(f"dalle voci: {len(foto)} foto ({len(titoli)} nelle voci, categorie {list(dict.fromkeys(categorie))})", flush=True)
    return foto[:massimo]


def schede(titoli, larghezza=2560):
    tutte = {}
    for k in range(0, len(titoli), 40):
        for f in _query({"titles": "|".join("File:" + t for t in titoli[k:k + 40])}, larghezza):
            tutte[f["titolo"].replace("_", " ")] = f
    return tutte


def scarica(scheda, percorso, lato=2560):
    """Salva la foto in JPEG sRGB, con il lato lungo al massimo di `lato` pixel."""
    percorso = Path(percorso)
    if percorso.exists():
        return percorso
    grande = max(scheda["w"], scheda["h"]) > 3200 or scheda["tipo"] in ("image/tiff", "image/webp")
    indirizzi = [scheda["anteprima"], scheda["url"]] if grande and scheda["anteprima"] else [scheda["url"], scheda["anteprima"]]
    errore = None
    for u in [x for x in indirizzi if x]:
        try:
            im = Image.open(BytesIO(_chiedi(u).content))
            im = ImageOps.exif_transpose(im)
            if im.mode in ("RGBA", "LA", "P"):
                im = im.convert("RGBA")
                fondo = Image.new("RGBA", im.size, (255, 255, 255, 255))
                im = Image.alpha_composite(fondo, im)
            if im.mode.startswith("I"):
                im = im.point(lambda x: x / 256).convert("L")
            im = im.convert("RGB")
            im.thumbnail((lato, lato), Image.LANCZOS)
            percorso.parent.mkdir(parents=True, exist_ok=True)
            im.save(percorso, quality=94, subsampling=0)
            time.sleep(0.4)
            return percorso
        except Exception as e:  # noqa: BLE001
            errore = e
    raise RuntimeError(f"foto non scaricata: {scheda['titolo']} ({errore!r})")


def credito(f):
    autore = re.sub(r"(?i)^(unknown|autore sconosciuto|sconosciuto).*", "autore sconosciuto", f["autore"]) or "autore sconosciuto"
    return f"{f['titolo'].rsplit('.', 1)[0][:90]} — {autore[:70]}, {f['licenza']}"


# ---------------------------------------------------------------- provini

def provini(foto, cartella, nome="provini", per_foglio=30):
    """Fogli di provini numerati, per scegliere le foto a occhio."""
    cartella = Path(cartella)
    cartella.mkdir(parents=True, exist_ok=True)
    carattere = ImageFont.truetype(str(RADICE / "caratteri" / "BarlowCondensed-SemiBold.ttf"), 19)
    fogli, L, A = [], 300, 250
    for inizio in range(0, len(foto), per_foglio):
        gruppo = foto[inizio:inizio + per_foglio]
        righe = (len(gruppo) + 5) // 6
        foglio = Image.new("RGB", (6 * L, righe * A), (18, 20, 16))
        d = ImageDraw.Draw(foglio)
        for k, f in enumerate(gruppo):
            x, y = (k % 6) * L, (k // 6) * A
            try:
                im = Image.open(BytesIO(_chiedi(f["anteprima"] or f["url"]).content)).convert("RGB")
                im.thumbnail((L - 6, A - 46), Image.LANCZOS)
                foglio.paste(im, (x + (L - im.width) // 2, y + 2))
                time.sleep(0.25)
            except Exception as errore:  # noqa: BLE001
                d.text((x + 8, y + 40), f"errore {errore!r}"[:40], font=carattere, fill=(255, 90, 60))
            d.text((x + 5, y + A - 43), f"{inizio + k}  {f['w']}x{f['h']}  {f['licenza'][:18]}", font=carattere, fill=(255, 205, 90))
            d.text((x + 5, y + A - 23), f["titolo"][:44], font=carattere, fill=(235, 230, 215))
        percorso = cartella / f"{nome}-{inizio // per_foglio + 1}.jpg"
        foglio.save(percorso, quality=86)
        fogli.append(percorso)
    return fogli


def raccogli(ricerche, massimo=150):
    """Tutte le foto trovate con le ricerche ("categoria:Nome" legge una categoria), senza doppioni."""
    foto, visti = [], set()
    for r in ricerche:
        try:
            trovate = categoria(r.split(":", 1)[1]) if r.startswith("categoria:") else cerca(r)
        except RuntimeError as errore:
            print("  ricerca saltata:", r, errore)
            continue
        nuove = [f for f in trovate if f["titolo"] not in visti]
        for f in nuove:
            visti.add(f["titolo"])
            f["ricerca"] = r
        print(f"  {r}: {len(trovate)} foto, {len(nuove)} nuove")
        foto += nuove
        time.sleep(0.5)
    return foto[:massimo]


if __name__ == "__main__":   # python -m ferroefango.fonti nome "ricerca 1; ricerca 2; categoria:X"
    import sys
    nome, ricerche = sys.argv[1], [r.strip() for r in sys.argv[2].split(";") if r.strip()]
    elenco = raccogli(ricerche)
    uscita = RADICE / "output"
    provini(elenco, uscita, f"provini-{nome}")
    (uscita / f"foto-{nome}.json").write_text(json.dumps(elenco, ensure_ascii=False, indent=0), encoding="utf-8")
    print(len(elenco), "foto")
