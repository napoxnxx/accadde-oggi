"""Il montaggio: dalle battute registrate al video finito (immagini, mappe, cartelli, sottotitoli, musica)."""
import json, os, re, subprocess
from bisect import bisect_right
from multiprocessing import get_context
from pathlib import Path
import cv2, numpy as np, soundfile as sf
from . import disegno as g, musica
from .mappa import Mappa
from .testo import battute
FPS, L, A, SR = g.FPS, g.L, g.A, 48000
PAUSA, PAUSA_SCENA, APERTURA, CODA = .24, .34, 1.7, 6.0

class Foto:
    """Una foto con la camera che si muove piano. modo: intera (in cornice) | piena | dettaglio."""
    def __init__(s, rgb, n, modo, fuoco, verso):
        h, w = rgb.shape[:2]
        s.n, s.modo = n, modo
        fx, fy = fuoco
        if modo == "intera":
            f = cv2.resize(rgb, (L // 4, max(A // 4, int(h * L / w / 4))) if w / h < L / A else (int(w * A / h / 4) + 1, A // 4), interpolation=cv2.INTER_AREA)
            y, x = (f.shape[0] - A // 4) // 2, (f.shape[1] - L // 4) // 2
            f = cv2.GaussianBlur(f[y:y + A // 4, x:x + L // 4], (0, 0), 11)
            s.fondo = cv2.convertScaleAbs(cv2.resize(f, (L, A), interpolation=cv2.INTER_CUBIC), alpha=.40)
            k = min(1560 / w, 816 / h, 3.0)
            fw, fh = w * k, h * k
            ombra = np.zeros((A // 4, L // 4), np.uint8)
            cx, cy = L / 2, 458
            cv2.rectangle(ombra, (int((cx - fw / 2) / 4) + 2, int((cy - fh / 2) / 4) + 4), (int((cx + fw / 2) / 4) + 4, int((cy + fh / 2) / 4) + 8), 200, -1)
            ombra = cv2.resize(cv2.GaussianBlur(ombra, (0, 0), 9), (L, A))
            s.fondo = g.con_vignetta(cv2.multiply(s.fondo, cv2.merge([cv2.bitwise_not(ombra)] * 3), scale=1 / 255))
            im = g.ingrandisci(rgb, fw * 1.06, fh * 1.06)
            s.im = cv2.copyMakeBorder(im, 11, 11, 11, 11, cv2.BORDER_CONSTANT, value=tuple(int(v * 255) for v in g.CARTA))
            s.c, s.z = (cx, cy), ((.91, 1.0) if verso > 0 else (1.0, .91))
        else:
            cw = min(w, h * L / A)
            z = {"piena": (1.0, 1.13), "medio": (1.26, 1.44)}.get(modo, (1.66, 1.95))
            if modo != "piena" and cw / z[1] < 430: z = tuple(max(1.0, q * max(.62, cw / z[1] / 430)) for q in z)
            if verso < 0: z = z[::-1]
            def riq(zz, sp):
                a, b = cw / zz, cw / zz * A / L
                return min(max(fx * w + sp * a * .035 - a / 2, 0), w - a), min(max(fy * h - b / 2, 0), h - b), a
            s.a, s.b = riq(z[0], -verso), riq(z[1], verso)
            x0, y0 = int(min(s.a[0], s.b[0])), int(min(s.a[1], s.b[1]))
            x1 = int(np.ceil(max(s.a[0] + s.a[2], s.b[0] + s.b[2]))); y1 = int(np.ceil(max(s.a[1] + s.a[2] * A / L, s.b[1] + s.b[2] * A / L)))
            ritaglio = rgb[y0:max(y1, y0 + 2), x0:max(x1, x0 + 2)]
            s.k = L / min(s.a[2], s.b[2])
            s.im, s.o = g.ingrandisci(ritaglio, ritaglio.shape[1] * s.k, ritaglio.shape[0] * s.k), (x0, y0)
    def quadro(s, k):
        t = k / max(1, s.n - 1)
        t = .45 * g.morbido(t) + .55 * t
        if s.modo == "intera":
            z = s.z[0] + (s.z[1] - s.z[0]) * t
            h, w = s.im.shape[:2]
            q = s.fondo.copy()
            M = np.array([[1 / z, 0, w / 2 - s.c[0] / z], [0, 1 / z, h / 2 - s.c[1] / z]])
            cv2.warpAffine(s.im, M, (L, A), dst=q, flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_TRANSPARENT)
            return q
        x, y, a = [p + (q - p) * t for p, q in zip(s.a, s.b)]
        z = a * s.k / L
        M = np.array([[z, 0, (x - s.o[0]) * s.k], [0, z, (y - s.o[1]) * s.k]])
        return g.con_vignetta(cv2.warpAffine(s.im, M, (L, A), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE))

class Cartello:
    def __init__(s, sc, n): s.t, s.n = g.cartello(sc["grande"], sc.get("piccolo", ""), bool(sc.get("citazione"))), n
    def quadro(s, k):
        q = g.fondo_scuro().copy()
        z = 1 + .035 * k / max(1, s.n)
        M = np.array([[z, 0, L / 2 * (1 - z)], [0, z, A / 2 * (1 - z)]])
        g.incolla(q, tuple(cv2.warpAffine(v, M, (L, A), flags=cv2.INTER_LINEAR) for v in s.t), 0, 0, g.morbido(k / 9))
        return q

class Sigla:
    def __init__(s, n):
        import cairocffi as cairo
        from .grafica.marchio import elmetto
        su, c = g.tela(L, A)
        elmetto(c, 520, 500, 520, -11)
        for y0, am, col, seme in ((760, 14, g.FANGO2, 5), (815, 16, g.FANGO, 9), (930, 16, g.FANGO2, 12)): g.terreno(c, y0, am, col, seme)
        g.scrivi(c, "FERRO E FANGO", 860, 520, g.ANTON, 170, g.CARTA, contorno=10, scuro=.4)
        g.scrivi(c, "UNA STORIA VERA ALLA VOLTA", 864, 610, g.SEMI, 62, g.OCRA, 4)
        s.t = g.toppa(su)
    def quadro(s, k):
        q = g.fondo_scuro().copy()
        g.incolla(q, s.t, 0, 0, g.morbido(k / 14))
        return q

def pezzi_sottotitolo(testo, massimo=74):
    fuori, riga = [], ""
    for p in re.split(r"(?<=[.!?:;,])\s+", testo):
        for parola in p.split():
            if len(riga) + len(parola) + 1 > massimo: fuori.append(riga); riga = ""
            riga = (riga + " " + parola).strip()
        if riga and (riga[-1] in ".!?:" or len(riga) > massimo * .62): fuori.append(riga); riga = ""
    if riga:
        if fuori and len(riga) < 14: fuori[-1] += " " + riga
        else: fuori.append(riga)
    return fuori

def _spezza(riprese, sotto):
    """Ritmo: una foto resta al massimo 5-6 secondi (meno nei primi 40), poi si stacca sull'inizio di una frase
    passando dall'intero al particolare. Cartelli e mappe lunghi lasciano il posto alla foto più vicina."""
    inizi, fuori = [a / FPS for a, _, _ in sotto], []
    foto = [(j, r) for j, r in enumerate(riprese) if r["sc"]["tipo"] == "foto"]
    for j, r in enumerate(riprese):
        tipo, durata = r["sc"]["tipo"], r["fine"] - r["da"]
        pezzi = [r]
        if tipo in ("cartello", "mappa") and foto:
            tieni = 5.2 if tipo == "cartello" else 9.0
            if durata > tieni + 2.6:
                vicina = min(foto, key=lambda x: (abs(x[0] - j), x[0] > j))[1]
                taglio = min([x for x in inizi if r["da"] + tieni - 1.4 <= x <= r["fine"] - 2.4] or [r["da"] + tieni], key=lambda x: abs(x - r["da"] - tieni))
                pezzi = [{**r, "fine": taglio}, {**vicina, "da": taglio, "fine": r["fine"], "nuova": False, "nb": 1, "cap": 0, "modo": "dettaglio" if vicina["modo"] != "dettaglio" else "medio"}]
        for q in pezzi:
            d = q["fine"] - q["da"]
            massimo, ideale = (4.3, 3.5) if q["da"] < 40 else (5.7, 4.6)
            if q["sc"]["tipo"] != "foto" or d <= massimo:
                fuori.append(q); continue
            n = max(2, int(np.ceil(d / ideale - .25)))
            tagli = [q["da"]]
            for i in range(1, n):
                voluto = q["da"] + d * i / n
                buoni = [x for x in inizi if abs(x - voluto) < 1.3 and x - tagli[-1] > 1.9 and q["fine"] - x > 1.7]
                x = min(buoni, key=lambda v: abs(v - voluto)) if buoni else voluto
                if x - tagli[-1] > 1.6: tagli.append(x)
            giro = ["dettaglio", q["modo"], "medio"] if q["modo"] != "dettaglio" else ["auto", "medio", "dettaglio"]
            for i, (a, b) in enumerate(zip(tagli, tagli[1:] + [q["fine"]])):
                fuori.append({**q, "da": a, "fine": b, **({} if i == 0 else {"nuova": False, "nb": 1, "cap": 0, "modo": giro[(i - 1) % 3], "verso": q["verso"] * (-1) ** i})})
    # mai due inquadrature uguali della stessa foto una dopo l'altra
    for a, b, c in zip(fuori, fuori[1:], fuori[2:] + [None]):
        if a["sc"].get("foto") and a["sc"].get("foto") == b["sc"].get("foto") and a["modo"] == b["modo"]:
            dopo = c["modo"] if c and c["sc"].get("foto") == b["sc"]["foto"] else ""
            b["modo"] = next(m for m in ("medio", "dettaglio", "auto") if m not in (a["modo"], dopo))
    return fuori

def scaletta(ep, cartella_voce):
    """Tempi di tutto: riprese, sottotitoli, voce, capitoli."""
    voce, t, i = Path(cartella_voce), .5, 0
    riprese, sotto, audio, capitoli, climi, usi = [], [], [], [], [], {}
    for nc, cap in enumerate(ep["capitoli"]):
        inizio_cap = t if nc else 0.0
        capitoli.append((inizio_cap, cap["titolo"]))
        climi.append((inizio_cap, cap.get("clima", "mistero")))
        if nc: t += APERTURA
        for ns, sc in enumerate(cap["scene"]):
            vive = [(n, v) for n, v in enumerate(sc["voce"], i) if not v.startswith("~")]   # "~" davanti = battuta tagliata
            i += len(sc["voce"])
            for nb, (iv, testo) in enumerate(vive):
                info = json.loads((voce / f"{iv:03}.json").read_text())
                d = sf.info(str(voce / f"{iv:03}.wav")).duration
                da = (inizio_cap if ns == 0 else riprese[-1]["fine"]) if nb == 0 and (ns or nc) else (0.0 if not riprese else riprese[-1]["fine"])
                fine = t + d + (PAUSA if nb < len(vive) - 1 else PAUSA_SCENA)
                r = {"sc": sc, "da": da, "fine": fine, "nuova": nb == 0, "nb": nb, "cap": nc if nc and ns == 0 and nb == 0 else 0}
                if sc["tipo"] == "foto":
                    usi[sc["foto"]] = usi.get(sc["foto"], 0) + 1
                    r["modo"] = (sc.get("modi") or [])[nb] if nb < len(sc.get("modi") or []) else ("dettaglio" if (nb + usi[sc["foto"]]) % 2 == 0 else "auto")
                    r["verso"] = 1 if len(riprese) % 2 == 0 else -1
                if sc["tipo"] != "foto" and nb: riprese[-1]["fine"] = fine      # mappe e cartelli restano in scena
                else: riprese.append(r)
                audio.append((t, iv))
                parti, p = pezzi_sottotitolo(testo), info["parole"]
                lett, fatte = sum(map(len, parti)), 0
                peso = [len(re.sub(r"\W", "", x[0])) + .5 for x in p] or [1]
                acc = np.cumsum([0] + peso) / sum(peso)
                tempi = []
                for q in parti:
                    k = min(len(p) - 1, int(np.searchsorted(acc, fatte / lett + 1e-6, "right") - 1)) if p else 0
                    tempi.append(max(0, p[k][1]) if p and fatte else 0.0); fatte += len(q)
                for q, a, b in zip(parti, tempi, tempi[1:] + [d + .18]): sotto.append((int((t + a) * FPS), int((t + b) * FPS), q))
                t = fine
    riprese.append({"sc": {"tipo": "sigla"}, "da": t, "fine": t + CODA, "nuova": True, "nb": 0, "cap": 0})
    riprese = _spezza(riprese, sotto)
    for r in riprese: r["f0"], r["n"] = int(round(r["da"] * FPS)), int(round(r["fine"] * FPS)) - int(round(r["da"] * FPS))
    return {"riprese": riprese, "sotto": sotto, "audio": audio, "capitoli": capitoli, "climi": climi, "durata": t + CODA}

G = {}
def _fonte(j):
    r = G["s"]["riprese"][j]
    sc = r["sc"]
    if sc["tipo"] == "foto":
        f = G["ep"]["foto"][sc["foto"]]
        im = g.tratta(cv2.cvtColor(cv2.imread(f["file"]), cv2.COLOR_BGR2RGB), bool(f.get("moderna")))
        if f.get("taglio"):
            h, w = im.shape[:2]; a, b, c, d = f["taglio"]; im = im[int(b * h):int(d * h), int(a * w):int(c * w)].copy()
        modo = r["modo"]
        if modo == "auto": modo = "piena" if im.shape[1] / im.shape[0] > 1.3 and im.shape[1] >= 1300 else "intera"
        fuoco = sc.get("fuoco", [.5, .42])
        if modo == "medio": fuoco = [fuoco[0] + (.24 if fuoco[0] < .5 else -.24), .5 * fuoco[1] + .25]
        return Foto(im, r["n"], modo, fuoco, r["verso"])
    if sc["tipo"] == "mappa": return Mappa(sc, r["n"] / FPS)
    if sc["tipo"] == "sigla": return Sigla(r["n"])
    return Cartello(sc, r["n"])

def _componi(q, r, k):
    s = r["f0"] + k
    if r["cap"]:
        n = int((APERTURA + .25) * FPS)
        f = min(g.morbido((k - 5) / 9), g.morbido((n - k) / 9))
        if f > 0:
            q = cv2.convertScaleAbs(q, alpha=1 - .45 * f)
            g.incolla(q, g.titolo_capitolo(r["cap"], G["ep"]["capitoli"][r["cap"]]["titolo"]), 150 - 26 * (1 - f), 360, f)
    if r["sc"].get("etichetta") and r["nb"] == 0:
        a = int((APERTURA + .5) * FPS) if r["cap"] else 8
        f = min(g.morbido((k - a) / 10), g.morbido((min(a + 150, r["n"] - 4) - k) / 10))
        if f > 0: g.incolla(q, g.etichetta(r["sc"]["etichetta"]), 70 - 40 * (1 - f), 66, f)
    j = bisect_right(G["ini"], s) - 1
    if j >= 0 and s < G["s"]["sotto"][j][1]:
        t, x, y = g.sottotitolo(G["s"]["sotto"][j][2])
        g.incolla(q, t, x, y)
    return q

def _gira(j):
    r = G["s"]["riprese"][j]
    file = G["dir"] / f"s{j:03}.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{L}x{A}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                          "-maxrate", "3400k", "-bufsize", "6800k", "-g", "60", "-threads", "1", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(file)], stdin=subprocess.PIPE)
    f, prima = _fonte(j), None
    if j and (r["cap"] or r["sc"]["tipo"] == "sigla"):
        pr = G["s"]["riprese"][j - 1]
        prima = _fonte(j - 1).quadro(pr["n"] - 1)
    for k in range(r["n"]):
        q = f.quadro(k)
        if prima is not None and k < 11: q = cv2.addWeighted(q, g.morbido((k + 1) / 12), prima, 1 - g.morbido((k + 1) / 12), 0)
        p.stdin.write(_componi(q, r, k).tobytes())
    p.stdin.close()
    if p.wait(): raise RuntimeError(f"ripresa {j} non riuscita")
    return j

def provino(s, ep, file, quanti=15):
    """Un foglio con pochi fotogrammi presi in tutto il video, per controllare a occhio."""
    G.update(s=s, ep=ep, ini=[x[0] for x in s["sotto"]])
    rr, qq = s["riprese"], []
    for j in np.linspace(0, len(rr) - 1, quanti).astype(int):
        r = rr[j]; k = min(r["n"] - 1, 55)
        qq.append(cv2.resize(_componi(_fonte(j).quadro(k), r, k), (512, 288), interpolation=cv2.INTER_AREA))
    while len(qq) % 5: qq.append(np.zeros_like(qq[0]))
    cv2.imwrite(str(file), cv2.cvtColor(cv2.vconcat([cv2.hconcat(qq[k:k + 5]) for k in range(0, len(qq), 5)]), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 80])

def suono(s, cartella_voce, file, seme):
    n = int(s["durata"] * SR) + SR
    voce, liv = np.zeros(n, np.float32), np.ones(n, np.float32)
    for t, i in s["audio"]:
        w = f"{cartella_voce}/{i:03}.wav"
        x = np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", "-i", w, "-af", "highpass=f=75,acompressor=threshold=-21dB:ratio=2.4:attack=8:release=130:makeup=2", "-ar", str(SR), "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32)
        a = int(t * SR); voce[a:a + len(x)] += x[:n - a]; liv[max(0, a - SR // 3):a + len(x) + SR // 4] = .36
    k = SR // 2
    liv = np.convolve(liv[::100], np.ones(k // 100) / (k // 100), "same").repeat(100)[:n]
    liv = np.pad(liv, (0, n - len(liv)), mode="edge")
    mus = np.zeros((n, 2), np.float32)
    tempi = s["climi"] + [(s["durata"], "")]
    for j, ((a, clima), (b, _)) in enumerate(zip(tempi, tempi[1:])):
        x = musica.brano(clima, b - a + 2, seme * 31 + j)
        x = x[:int((b - a + 1.6) * SR)].copy(); f = int(1.6 * SR)
        x[:f] *= np.linspace(0, 1, f)[:, None]; x[-f:] *= np.linspace(1, 0, f)[:, None]
        p = int(max(0, a - .2) * SR); m = min(len(x), n - p); mus[p:p + m] += x[:m]
        if j:
            c = musica.rintocco(); p = int((a + .15) * SR); m = min(len(c), n - p); mus[p:p + m] += c[:m] / np.maximum(liv[p:p + m, None], .3)
    fine = int(2.5 * SR); e = int(s["durata"] * SR); mus[e - fine:e] *= np.linspace(1, 0, fine)[:, None]; mus[e:] = 0
    mix = mus * liv[:, None] * .95 + voce[:, None] * 1.25
    grezzo = f"{file}.wav"; sf.write(grezzo, mix[:e], SR, subtype="FLOAT")
    m = subprocess.run(["ffmpeg", "-hide_banner", "-i", grezzo, "-af", "loudnorm=I=-15:TP=-1.5:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    lufs = float(re.search(r'"input_i"\s*:\s*"([-\d.]+)"', m).group(1))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", grezzo, "-af", f"volume={-15 - lufs:.2f}dB,alimiter=limit=0.82:attack=4:release=60:level=disabled", "-c:a", "aac", "-b:a", "224k", str(file)], check=True)
    os.remove(grezzo)

def monta(ep, cartella_voce, uscita, lavoro):
    s, lavoro = scaletta(ep, cartella_voce), Path(lavoro)
    lavoro.mkdir(parents=True, exist_ok=True)
    G.update(s=s, ep=ep, dir=lavoro, ini=[x[0] for x in s["sotto"]])
    suono(s, cartella_voce, lavoro / "audio.m4a", sum(map(ord, ep["id"])))
    ordine = sorted(range(len(s["riprese"])), key=lambda j: -s["riprese"][j]["n"])
    cv2.setNumThreads(1)
    with get_context("fork").Pool(os.cpu_count()) as p:
        for _ in p.imap_unordered(_gira, ordine): pass
    (lavoro / "l.txt").write_text("".join(f"file 's{j:03}.mp4'\n" for j in range(len(s["riprese"]))))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lavoro / "l.txt"), "-i", str(lavoro / "audio.m4a"), "-map", "0:v", "-map", "1:a", "-c", "copy", "-movflags", "+faststart", str(uscita)], check=True)
    return s

def copertina(ep, file):
    """Miniatura: la foto forte, grande, e poche parole enormi."""
    c = ep["copertina"]; f = ep["foto"][c["foto"]]
    im = cv2.cvtColor(cv2.imread(f["file"]), cv2.COLOR_BGR2RGB); h, w = im.shape[:2]
    a, b, d = c.get("taglio", [0, 0, 1]); rw = d * w; rh = rw * 9 / 16
    y = min(b * h, max(0, h - rh)); im = im[int(y):int(min(h, y + rh)), int(a * w):int(min(w, a * w + rw))]
    q = g.ingrandisci(g.tratta(im, bool(f.get("moderna"))), L, A)
    q = cv2.convertScaleAbs(q, alpha=1.10, beta=-6)
    lato = c.get("lato", "sinistra"); x = np.linspace(0, 1, L, dtype=np.float32); x = x if lato == "sinistra" else 1 - x
    om = np.clip(.16 + 1.55 * x, 0, 1); q = np.clip(q * om[None, :, None], 0, 255).astype(np.uint8)
    su, k = g.tela(L, A); righe = c["testo"]; dim = 290
    while max(g.larghezza(k, r.upper(), g.ANTON, dim) for r in righe) > 930 or dim * 1.14 * len(righe) > 960: dim -= 8
    alto = dim * 1.16; y = (A - alto * len(righe)) / 2 + dim * .95
    for i, r in enumerate(righe):
        r = r.upper(); lw = g.larghezza(k, r, g.ANTON, dim); px = 70 if lato == "sinistra" else L - 70 - lw
        if i == c.get("evidenza", len(righe) - 1):
            k.rectangle(px - 26, y + alto * i - dim * .93, lw + 52, dim * 1.08); k.set_source_rgb(*g.RUGGINE); k.fill()
        g.scrivi(k, r, px, y + alto * i, g.ANTON, dim, g.CARTA, contorno=0 if i == c.get("evidenza", len(righe) - 1) else 20, scuro=.95)
    g.incolla(q, g.toppa(su), 0, 0)
    cv2.imwrite(str(file), cv2.cvtColor(cv2.resize(q, (1280, 720), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
