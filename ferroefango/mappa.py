"""Mappe animate, disegnate da zero con i dati liberi di Natural Earth (pubblico dominio)."""

import math
from functools import lru_cache
from pathlib import Path

import cairocffi as cairo
import cv2
import numpy as np

from .disegno import (A, CARTA, FORTE, FPS, H, L, OCRA, RUGGINE, SEMI, con_vignetta, incolla, immagine, larghezza,
                      morbido, scrivi, tela, toppa)

DATI = Path(__file__).resolve().parent / "dati" / "mondo.npz"
R = 6371.0
rgb255 = lambda c: tuple(int(round(v * 255)) for v in c)


def _merc(lat, lon):
    lat = np.clip(np.asarray(lat, np.float64), -84, 84)
    return R * np.radians(np.asarray(lon, np.float64)), -R * np.log(np.tan(np.pi / 4 + np.radians(lat) / 2))


@lru_cache(maxsize=1)
def _mondo():
    d, tutto = np.load(DATI), {}
    for nome in ("terra", "fiumi", "laghi"):
        punti = d[nome + "_p"].astype(np.float64) / 2000
        x, y = _merc(punti[:, 1], punti[:, 0])
        tagli = np.cumsum(d[nome + "_n"])[:-1]
        pezzi = np.split(np.stack([x, y], 1), tagli)
        tutto[nome] = [(p, p.min(0), p.max(0)) for p in pezzi]
    return tutto


def _percorsi(c, nome, x0, y0, x1, y1, s, chiudi):
    """Aggiunge al tracciato le linee che cadono nel riquadro, saltando i punti troppo fitti."""
    for p, basso, alto in _mondo()[nome]:
        if alto[0] < x0 or basso[0] > x1 or alto[1] < y0 or basso[1] > y1:
            continue
        if max(alto - basso) * s < 1.5:
            continue
        q = (p - (x0, y0)) * s
        passo = np.abs(np.diff(q, axis=0)).sum(1)
        tieni = np.ones(len(q), bool)
        accumulo = 0.0
        for i in range(1, len(q) - 1):
            accumulo += passo[i - 1]
            if accumulo < 0.9:
                tieni[i] = False
            else:
                accumulo = 0.0
        q = np.clip(q[tieni], -20000, 20000)
        c.move_to(*q[0])
        for a in q[1:]:
            c.line_to(*a)
        if chiudi:
            c.close_path()


class Mappa:
    """vista = [lat, lon, larghezza in km]; arrivo = vista finale della camera."""

    def __init__(self, dati, durata):
        self.d, self.n = dati, max(1, int(round(durata * FPS)))
        self.v0 = dati["vista"]
        self.v1 = dati.get("arrivo") or [self.v0[0], self.v0[1], self.v0[2] * 0.86]
        k = [1 / math.cos(math.radians(v[0])) for v in (self.v0, self.v1)]
        (ax, ay), (bx, by) = [tuple(map(float, _merc(v[0], v[1]))) for v in (self.v0, self.v1)]
        self.a, self.b = (ax, ay, self.v0[2] * k[0]), (bx, by, self.v1[2] * k[1])
        self._base()
        self.punti = []
        for i, p in enumerate(dati.get("punti", [])):
            x, y = map(float, _merc(p["lat"], p["lon"]))
            self.punti.append((x, y, p, p.get("t", 0.35 + 0.45 * i), self._targa(p)))
        self.linee = []
        for r in dati.get("linee", []):
            x, y = _merc([q[0] for q in r["punti"]], [q[1] for q in r["punti"]])
            self.linee.append((np.stack([x, y], 1), r))

    def _camera(self, k):
        t = k / max(1, self.n - 1)
        t = 0.55 * morbido(t) + 0.45 * t
        larg = math.exp(math.log(self.a[2]) * (1 - t) + math.log(self.b[2]) * t)
        if abs(self.a[2] - self.b[2]) > 1e-6:   # il centro segue lo zoom
            t = (larg - self.a[2]) / (self.b[2] - self.a[2])
        return self.a[0] + (self.b[0] - self.a[0]) * t, self.a[1] + (self.b[1] - self.a[1]) * t, larg

    def _base(self):
        viste = [self._camera(0), self._camera(self.n - 1)]
        stretta = min(v[2] for v in viste)
        self.s = min(1.0 * L / stretta, 5200 / (max(v[2] for v in viste) * 1.06))
        mx = 0.02 * max(v[2] for v in viste)
        self.x0 = min(v[0] - v[2] / 2 for v in viste) - mx
        self.y0 = min(v[1] - v[2] * A / L / 2 for v in viste) - mx
        x1 = max(v[0] + v[2] / 2 for v in viste) + mx
        y1 = max(v[1] + v[2] * A / L / 2 for v in viste) + mx
        w, h = int((x1 - self.x0) * self.s) + 2, int((y1 - self.y0) * self.s) + 2
        su, c = tela(w, h)
        c.set_source_rgb(*H("24343A"))
        c.paint()
        area = (self.x0, self.y0, x1, y1, self.s)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        _percorsi(c, "terra", *area, True)
        for spess, tono in ((34, .10), (20, .13), (9, .20)):   # acqua più chiara sotto costa, da vecchia carta
            c.set_source_rgba(0.62, 0.70, 0.68, tono)
            c.set_line_width(spess)
            c.stroke_preserve()
        c.set_source_rgb(*H("BFB18B"))
        c.fill_preserve()
        c.set_source_rgb(*H("3A3527"))
        c.set_line_width(2.4)
        c.stroke()
        c.new_path()
        _percorsi(c, "fiumi", *area, False)
        c.set_source_rgb(*H("5F7F86"))
        c.set_line_width(3.2 if stretta < 260 else 2.0 if stretta < 900 else 1.2)
        c.stroke()
        c.new_path()
        _percorsi(c, "laghi", *area, True)
        c.set_source_rgb(*H("4B6A72"))
        c.fill()
        q = immagine(su)
        g = np.random.default_rng(5).normal(0, 1, (h // 3 + 1, w // 3 + 1)).astype(np.float32)
        g = cv2.resize(g, (w, h), interpolation=cv2.INTER_LINEAR) * 3.0
        g += cv2.resize(np.random.default_rng(6).normal(0, 1, (9, 14)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC) * 5
        g = g.astype(np.int16)
        self.img = np.clip(q.astype(np.int16) + g[:, :, None], 0, 255).astype(np.uint8)

    def _targa(self, p):
        grande = p.get("grande")
        dim = 56 if grande else 44
        _, c = tela(8, 8)
        font = FORTE if grande else SEMI
        w = larghezza(c, p["nome"], font, dim) + 26
        s, c = tela(w, dim + 24)
        scrivi(c, p["nome"], 13, dim + 2, font, dim, CARTA if not p.get("evento") else OCRA, contorno=10, scuro=0.9)
        return toppa(s)

    def quadro(self, k):
        cx, cy, larg = self._camera(k)
        z = larg * self.s / L   # pixel della base per pixel dello schermo
        ox, oy = (cx - larg / 2 - self.x0) * self.s, (cy - larg * A / L / 2 - self.y0) * self.s
        M = np.array([[z, 0, ox], [0, z, oy]], np.float64)
        q = cv2.warpAffine(self.img, M, (L, A), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
        q = con_vignetta(q)
        su = lambda x, y: ((x - cx) * L / larg + L / 2, (y - cy) * L / larg + A / 2)
        t = k / FPS
        for punti, r in self.linee:
            self._linea(q, np.array([su(*p) for p in punti]), r, t)
        for x, y, p, quando, targa in self.punti:
            f = morbido((t - quando) / 0.35)
            if f <= 0:
                continue
            px, py = su(x, y)
            raggio = (15 if p.get("grande") or p.get("evento") else 10) * (0.6 + 0.4 * f)
            c16 = (int(px * 16), int(py * 16))
            if p.get("evento"):   # onda che si allarga intorno al punto
                onda = (t - quando) % 1.8 / 1.8
                cv2.circle(q, c16, int((16 + 46 * onda) * 16), rgb255(RUGGINE), max(1, int(5 * (1 - onda))), cv2.LINE_AA, 4)
            cv2.circle(q, c16, int((raggio + 5) * 16), (18, 20, 16), -1, cv2.LINE_AA, 4)
            cv2.circle(q, c16, int(raggio * 16), rgb255(RUGGINE if p.get("evento") else CARTA), -1, cv2.LINE_AA, 4)
            h, w = targa[1].shape[:2]
            lato = p.get("lato", "destra")
            tx, ty = {"destra": (px + 24, py - h * .54), "sinistra": (px - w - 24, py - h * .54),
                      "sopra": (px - w / 2, py - h - 16), "sotto": (px - w / 2, py + 14)}[lato]
            fx, fy = tx - math.floor(tx), ty - math.floor(ty)
            m = np.array([[1, 0, fx], [0, 1, fy]], np.float64)   # posizione al decimo di pixel: niente tremolio
            mossa = tuple(cv2.warpAffine(v, m, (w + 1, h + 1), flags=cv2.INTER_LINEAR) for v in targa)
            incolla(q, mossa, math.floor(tx), math.floor(ty), f)
        return q

    def _linea(self, q, p, r, t):
        """Linea che si disegna da sola: rotta tratteggiata, oppure fronte pieno."""
        inizio, durata = r.get("t", 0.6), r.get("durata", 2.2)
        f = morbido((t - inizio) / durata)
        if f <= 0:
            return
        if r.get("curva"):   # rotta aerea o navale: arco morbido tra i punti
            pezzi = []
            for a, b in zip(p[:-1], p[1:]):
                n = np.array([-(b - a)[1], (b - a)[0]]) * float(r["curva"])
                u = np.linspace(0, 1, 40)[:, None]
                pezzi.append((1 - u) ** 2 * a + 2 * (1 - u) * u * ((a + b) / 2 + n) + u ** 2 * b)
            p = np.concatenate(pezzi)
        passi = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        tot = passi[-1] * f
        colore = rgb255(H(r.get("colore", "B5502C")))
        punto = lambda d: np.array([np.interp(d, passi, p[:, 0]), np.interp(d, passi, p[:, 1])])
        spess = int(r.get("spessore", 8))
        if r.get("piena"):
            d = np.concatenate([passi[passi < tot], [tot]])
            linea = np.array([punto(x) for x in d])
            for col, sp in (((18, 20, 16), spess + 6), (colore, spess)):
                cv2.polylines(q, [(linea * 16).astype(np.int32)], False, col, sp, cv2.LINE_AA, 4)
        else:
            tr, vuoto, d = 26, 18, 0.0
            while d < tot:
                a, b = punto(d), punto(min(d + tr, tot))
                for col, sp in (((18, 20, 16), spess + 5), (colore, spess)):
                    cv2.line(q, tuple((a * 16).astype(int)), tuple((b * 16).astype(int)), col, sp, cv2.LINE_AA, 4)
                d += tr + vuoto
        if r.get("testa"):
            c = punto(tot)
            cv2.circle(q, tuple((c * 16).astype(int)), 13 * 16, (18, 20, 16), -1, cv2.LINE_AA, 4)
            cv2.circle(q, tuple((c * 16).astype(int)), 9 * 16, rgb255(OCRA), -1, cv2.LINE_AA, 4)
