"""Quando esce il prossimo episodio, e se è ora di prepararlo. Solo libreria standard: gira in un secondo."""
import datetime as dt, json, os, sys
from pathlib import Path
from zoneinfo import ZoneInfo
QUI, ROMA = Path(__file__).resolve().parent, ZoneInfo("Europe/Rome")
STATO = QUI.parent / "stato_ferroefango.json"
OGNI_GIORNI, ORA, ANTICIPO_ORE, MAX_TENTATIVI = 2, 18, 40, 3   # un episodio ogni 2 giorni alle 18, preparato fino a 40 ore prima
def leggi():
    s = json.loads(STATO.read_text(encoding="utf-8")) if STATO.exists() else {}
    for k, v in (("episodi", []), ("tentativi", {})): s.setdefault(k, v)
    return s
def salva(s): STATO.write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
def prossima_uscita(s, adesso):
    ultima = max((dt.datetime.fromisoformat(e["uscita"]) for e in s["episodi"]), default=None)
    giorno = (ultima.astimezone(ROMA).date() + dt.timedelta(days=OGNI_GIORNI)) if ultima else adesso.date()
    while True:
        u = dt.datetime.combine(giorno, dt.time(ORA), tzinfo=ROMA)
        if u > adesso + dt.timedelta(hours=2): return u
        giorno += dt.timedelta(days=1)
def scelto(s):
    fatti = {e["id"] for e in s["episodi"]}
    for x in json.loads((QUI / "scaletta.json").read_text(encoding="utf-8")):
        if x["id"] not in fatti and s["tentativi"].get(x["id"], 0) < MAX_TENTATIVI: return x["id"]
    return ""
def main():
    s, adesso = leggi(), dt.datetime.now(ROMA)
    nome = os.environ.get("EPISODIO") or ""
    attivo = (QUI / "ACCESO").exists()
    fare = bool(nome) or (attivo and prossima_uscita(s, adesso) - adesso < dt.timedelta(hours=ANTICIPO_ORE))
    nome = nome or (scelto(s) if fare else "")
    scrivere = bool(nome) and not (QUI / "episodi" / f"{nome}.json").exists()
    print(f"fare={int(bool(fare and nome))}\nnome={nome}\nscrivere={int(scrivere)}")
if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "tentativo":
        s = leggi(); s["tentativi"][sys.argv[2]] = s["tentativi"].get(sys.argv[2], 0) + 1; salva(s)
    else: main()
