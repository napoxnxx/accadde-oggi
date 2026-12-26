"""Pezzi grafici di Ferro e Fango: colori, testi, sottotitoli, cartelli, trattamento delle foto.

Tutte le immagini sono RGB uint8; i testi sono toppe (rgb premoltiplicato, alfa) da incollare.
"""

import math
import random
import textwrap
from functools import lru_cache

import cairocffi as cairo
import cv2
import numpy as np

L, A, FPS = 1920, 1080, 30


def H(s):
    return tuple(int(s[i:i + 2], 16) / 255 for i in (0, 2, 4))


VERDE, VERDE2, NERO = H("262E24"), H("56634C"), H("10130F")
CARTA, SABBIA, OCRA, RUGGINE = H("F1E8D0"), H("C9BC98"), H("E3B76A"), H("B5502C")
FANGO, FANGO2 = H("6A4A31"), H("41291A")
ANTON, SEMI, FORTE, MEDIO = "Anton", "Barlow Condensed SemiBold", "Barlow Condensed ExtraBold", "Barlow Condensed Medium"


def tela(w, h):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(w), int(h))
    return s, cairo.Context(s)


def toppa(s):
    """Superficie cairo -> (rgb premoltiplicato, alfa a 3 canali)."""
    s.flush()
    b = np.frombuffer(s.get_data(), np.uint8).reshape(s.get_height(), s.get_stride() // 4, 4)[:, :s.get_width()]
    return b[:, :, 2::-1].copy(), cv2.merge([b[:, :, 3]] * 3)


def immagine(s):
    return toppa(s)[0]


def incolla(quadro, t, x, y, forza=1.0):
    """Incolla la toppa t sul quadro (modificandolo) con trasparenza `forza`."""
    rgb, alfa = t
    x, y = int(round(x)), int(round(y))
    h, w = alfa.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, L), min(y + h, A)
    if x1 <= x0 or y1 <= y0 or forza <= 0.004:
        return
    rgb, alfa = rgb[y0 - y:y1 - y, x0 - x:x1 - x], alfa[y0 - y:y1 - y, x0 - x:x1 - x]
    if forza < 0.996:
        rgb, alfa = cv2.convertScaleAbs(rgb, alpha=forza), cv2.convertScaleAbs(alfa, alpha=forza)
    zona = quadro[y0:y1, x0:x1]
    cv2.add(cv2.multiply(zona, cv2.bitwise_not(alfa), scale=1 / 255), rgb, dst=zona)


def morbido(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


# ---------------------------------------------------------------- testo

def larghezza(c, testo, font, dim, spazio=0.0):
    c.select_font_face(font)
    c.set_font_size(dim)
    return c.text_extents(testo)[4] + spazio * max(0, len(testo) - 1)


def scrivi(c, testo, x, y, font, dim, colore, spazio=0.0, contorno=0, scuro=0.85):
    """Scrive una riga (y = linea di base) e restituisce la larghezza."""
    c.select_font_face(font)
    c.set_font_size(dim)
    pezzi = [testo] if not spazio else list(testo)
    for giro in ((1, 0) if contorno else (0,)):
        px = x
        for p in pezzi:
            c.move_to(px, y)
            if giro:
                c.text_path(p)
                c.set_line_join(cairo.LINE_JOIN_ROUND)
                c.set_line_width(contorno)
                c.set_source_rgba(0.03, 0.04, 0.03, scuro)
                c.stroke()
            else:
                c.set_source_rgb(*colore)
                c.show_text(p)
            px += c.text_extents(p)[4] + spazio
    return px - x


def a_capo(c, testo, font, dim, massimo):
    righe, riga = [], ""
    for parola in testo.split():
        prova = (riga + " " + parola).strip()
        if riga and larghezza(c, prova, font, dim) > massimo:
            righe.append(riga)
            riga = parola
        else:
            riga = prova
    return righe + ([riga] if riga else [])


@lru_cache(maxsize=256)
def sottotitolo(testo):
    """Toppa con una o due righe, centrata in basso. Restituisce (toppa, x, y)."""
    dim = 52
    _, c = tela(8, 8)
    righe = a_capo(c, testo, SEMI, dim, 1240)
    if len(righe) == 2 and larghezza(c, righe[1], SEMI, dim) < 0.45 * larghezza(c, righe[0], SEMI, dim):
        meta = larghezza(c, testo, SEMI, dim) * 0.56   # due righe pareggiate
        righe = a_capo(c, testo, SEMI, dim, max(meta, 420))
    w = max(larghezza(c, r, SEMI, dim) for r in righe) + 60
    h = 64 * len(righe) + 30
    s, c = tela(w, h)
    for k, r in enumerate(righe):
        scrivi(c, r, (w - larghezza(c, r, SEMI, dim)) / 2, 56 + 64 * k, SEMI, dim, CARTA, contorno=9)
    return toppa(s), (L - w) / 2, 1022 - h


@lru_cache(maxsize=64)
def etichetta(testo):
    """Luogo, data o nome: barra ruggine e scritta su fondo scuro."""
    testo = testo.upper()
    _, c = tela(8, 8)
    w = larghezza(c, testo, SEMI, 40, 1.2) + 58
    s, c = tela(w, 62)
    c.rectangle(0, 0, w, 62)
    c.set_source_rgba(0.05, 0.06, 0.05, 0.80)
    c.fill()
    c.rectangle(0, 0, 10, 62)
    c.set_source_rgb(*RUGGINE)
    c.fill()
    scrivi(c, testo, 30, 45, SEMI, 40, CARTA, 1.2)
    return toppa(s)


@lru_cache(maxsize=16)
def titolo_capitolo(numero, testo):
    _, c = tela(8, 8)
    dim = 150
    righe = a_capo(c, testo.upper(), ANTON, dim, 1500)
    w = max(larghezza(c, r, ANTON, dim) for r in righe) + 80
    s, c = tela(w, 110 + 176 * len(righe))
    c.rectangle(6, 14, 74, 10)
    c.set_source_rgb(*RUGGINE)
    c.fill()
    scrivi(c, f"PARTE {numero}", 96, 38, FORTE, 46, OCRA, 5, contorno=6)
    for k, r in enumerate(righe):
        scrivi(c, r, 6, 205 + 172 * k, ANTON, dim, CARTA, contorno=10, scuro=0.55)
    return toppa(s)


# ---------------------------------------------------------------- foto

def _curva(punti):
    x = np.arange(256)
    px = [p[0] for p in punti]
    return np.stack([np.interp(x, px, [p[1][k] for p in punti]) for k in range(3)], 1).round().astype(np.uint8)


_EPOCA = _curva([(0, (13, 15, 12)), (70, (66, 66, 54)), (140, (146, 141, 119)), (205, (214, 205, 178)), (255, (247, 240, 219))])


def _stira(grigio):
    basso, alto = np.percentile(grigio[::4, ::4], (0.8, 99.2))
    if alto - basso < 40:
        return grigio
    return cv2.convertScaleAbs(cv2.subtract(grigio, int(basso)), alpha=255 / (alto - basso))


def tratta(rgb, moderna=False):
    """Stesso aspetto per tutte le foto: d'epoca in bianco e nero caldo, di oggi con colori smorzati."""
    if moderna:
        grigio = cv2.cvtColor(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB)
        misto = cv2.addWeighted(rgb, 0.62, grigio, 0.38, -4)
        return cv2.transform(misto, np.array([[1.03, 0, 0], [0, 1.0, 0], [0, 0, 0.90]], np.float32))
    grigio = _stira(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY))
    return cv2.LUT(cv2.merge([grigio] * 3), _EPOCA.reshape(1, 256, 3))


def ingrandisci(rgb, w, h):
    s = max(w / rgb.shape[1], h / rgb.shape[0])
    im = cv2.resize(rgb, (int(round(w)), int(round(h))), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LANCZOS4)
    if s > 1.15:   # le foto piccole si ammorbidiscono: un filo di nitidezza
        im = cv2.addWeighted(im, 1.45, cv2.GaussianBlur(im, (0, 0), 2.2), -0.45, 0)
    return im


@lru_cache(maxsize=1)
def vignetta():
    y, x = np.mgrid[0:A // 4, 0:L // 4].astype(np.float32)
    d = np.sqrt(((x / (L / 4) - .5) * 1.02) ** 2 + ((y / (A / 4) - .47) * 1.05) ** 2)
    v = np.clip(1.06 - 1.25 * np.clip(d - 0.30, 0, None) ** 1.35, 0.30, 1)
    v *= np.interp(y / (A / 4), [0, .70, .90, 1], [1, 1, .72, .62]).astype(np.float32)   # più scuro sotto i sottotitoli
    v = cv2.resize(np.clip(v, 0, 1), (L, A), interpolation=cv2.INTER_CUBIC)
    return cv2.merge([np.clip(v * 255, 0, 255).astype(np.uint8)] * 3)


def con_vignetta(q):
    return cv2.multiply(q, vignetta(), scale=1 / 255)


# ---------------------------------------------------------------- fondi

@lru_cache(maxsize=4)
def fondo_scuro(seme=3):
    """Verde scuro da carta vecchia, per cartelli e sigla."""
    s, c = tela(L, A)
    g = cairo.RadialGradient(L * .5, A * .42, 60, L * .5, A * .5, L * .68)
    g.add_color_stop_rgb(0, *H("48543F"))
    g.add_color_stop_rgb(1, *H("191E17"))
    c.set_source(g)
    c.paint()
    q = immagine(s)
    r = np.random.default_rng(seme)
    grana = cv2.resize(r.normal(0, 1, (A // 3, L // 3)).astype(np.float32), (L, A), interpolation=cv2.INTER_CUBIC)
    macchie = cv2.resize(r.normal(0, 1, (9, 16)).astype(np.float32), (L, A), interpolation=cv2.INTER_CUBIC)
    rumore = grana * 3.2 + macchie * 4.5
    return np.clip(q + rumore[:, :, None], 0, 255).astype(np.uint8)


def terreno(c, y0, ampiezza, colore, seme, w=L, h=A):
    r = random.Random(seme)
    c.new_path()
    c.move_to(-20, h + 20)
    x, y = -20, y0
    c.line_to(x, y)
    while x < w + 20:
        nx, ny = x + r.uniform(90, 230), y0 + r.uniform(-ampiezza, ampiezza)
        m = (x + nx) / 2
        c.curve_to(m, y, m, ny, nx, ny)
        x, y = nx, ny
    c.line_to(w + 20, h + 20)
    c.close_path()
    c.set_source_rgb(*colore)
    c.fill()


@lru_cache(maxsize=32)
def cartello(grande, piccolo, citazione=False):
    """Toppa a tutto schermo: un numero, una data o una frase."""
    s, c = tela(L, A)
    if citazione:
        dim = 78 if len(grande) < 110 else 66
        righe = a_capo(c, grande, SEMI, dim, 1360)
        alto = 98 if dim == 78 else 84
        y = 500 - alto * (len(righe) - 1) / 2
        scrivi(c, "“", 190, y + 70, ANTON, 260, RUGGINE)
        for k, r in enumerate(righe):
            scrivi(c, r, 330, y + alto * k, SEMI, dim, CARTA)
        if piccolo:
            c.rectangle(332, y + alto * len(righe) - 26, 60, 6)
            c.set_source_rgb(*RUGGINE)
            c.fill()
            scrivi(c, piccolo, 412, y + alto * len(righe) - 8, MEDIO, 46, OCRA, 1)
        return toppa(s)
    dim = 330
    righe = a_capo(c, grande.upper(), ANTON, dim, 1640)
    while len(righe) > 2 or max(larghezza(c, r, ANTON, dim) for r in righe) > 1700:
        dim -= 18
        righe = a_capo(c, grande.upper(), ANTON, dim, 1640)
    alto = dim * 1.17
    y = 540 + dim * .36 - alto * (len(righe) - 1) / 2 - (36 if piccolo else 0)
    for k, r in enumerate(righe):
        scrivi(c, r, (L - larghezza(c, r, ANTON, dim)) / 2, y + alto * k, ANTON, dim, CARTA)
    if piccolo:
        yb = y + alto * (len(righe) - 1) + 92
        w = larghezza(c, piccolo.upper(), SEMI, 60, 4)
        c.rectangle((L - 90) / 2, yb - 58, 90, 8)
        c.set_source_rgb(*RUGGINE)
        c.fill()
        scrivi(c, piccolo.upper(), (L - w) / 2, yb + 34, SEMI, 60, OCRA, 4)
    return toppa(s)
