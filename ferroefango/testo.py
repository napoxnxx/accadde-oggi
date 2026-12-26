"""Dal testo mostrato a quello letto: numeri in lettere, sigle, nomi stranieri come si dicono."""
import re
from num2words import num2words
ORD = {"ª": "a", "º": "o", "°": "o"}
SIGLE = [(r"\bkm/h\b", "chilometri orari"), (r"\bkm\b", "chilometri"), (r"\bn\.\s*(?=\d)", "numero "), (r"%", " per cento"), (r"&", " e ")]
def _num(n):
    return num2words(n, lang="it").replace("dicotto", "diciotto")
def _ordinale(m):
    p = num2words(int(m.group(1)), lang="it", to="ordinal")
    return p[:-1] + ORD[m.group(2)]
def per_voce(t, pronunce=None):
    for a, b in (pronunce or {}).items():
        t = re.sub(rf"(?<!\w){re.escape(a)}(?!\w)", b, t)
    for a, b in SIGLE:
        t = re.sub(a, b, t)
    t = re.sub(r"(\d+)\s?([ªº°])", _ordinale, t)
    t = re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", t)
    t = re.sub(r"(\d+),(\d+)", lambda m: f"{_num(int(m.group(1)))} virgola {_num(int(m.group(2)))}", t)
    t = re.sub(r"\b1(?= (giugno|luglio|maggio|aprile|marzo|gennaio|febbraio|agosto|settembre|ottobre|novembre|dicembre))", "primo", t)
    t = re.sub(r"\d+", lambda m: _num(int(m.group(0))), t)
    t = re.sub(r"\b(vent|trent|quarant|cinquant|sessant|settant|ottant|novant)[ia] anni\b", r"\1'anni", t)
    return re.sub(r"\s+", " ", re.sub(r"[«»“”\"]", "", t)).strip()
def battute(ep):
    """Tutte le battute in ordine: (indice, testo mostrato, testo letto)."""
    fuori, i = [], 0
    for cap in ep["capitoli"]:
        for sc in cap["scene"]:
            for b in sc["voce"]:
                fuori.append((i, b, per_voce(b, ep.get("pronunce"))))
                i += 1
    return fuori
