"""Scrive un episodio nuovo con Claude (abbonamento Pro), solo con fatti presi dalle fonti, e lo ricontrolla.
Uso: python -m ferroefango.scrivi id"""
import json, re, subprocess, sys
from pathlib import Path
from . import fonti
from .testo import per_voce
QUI = Path(__file__).resolve().parent
REGOLE = """Scrivi l'episodio di un canale YouTube italiano di storia, "Ferro e Fango: storie vere di uomini e macchine". Pubblico: italiani dai 40 anni in su. Voce narrante unica, tono caldo e asciutto, da racconto.
TEMA: {tema}
COME SI RACCONTA
- 800-950 parole in tutto. Frasi brevi (massimo 22 parole), italiano parlato, presente storico. Niente retorica, niente aggettivi vuoti, niente domande a raffica, niente giudizi politici né nostalgie: uomini, scelte, macchine.
- Primi 20 secondi: un fatto sorprendente e concreto, poi la domanda che tiene fino alla fine. Il primo capitolo parte dal momento più teso. Il secondo è l'antefatto: al massimo 200 parole, solo quello senza cui il seguito non si capisce; niente luogo di nascita, genitori, studi, carriera, elenchi di nomi o di reparti. Dal terzo in poi si va sempre avanti verso la risposta. Esattamente a metà del testo succede la cosa più forte, o un ribaltamento: è lì che la gente smette di guardare. Ogni capitolo si chiude su un pericolo, una scoperta o una domanda aperta. Se una battuta, tolta, non cambia la storia, toglila. L'ultima scena richiama la prima, poi una riga per invitare a iscriversi.
- SOLO fatti presenti nelle FONTI. Ogni numero, data, nome e citazione deve starci scritto. Se le fonti si contraddicono, dillo o resta generico. Niente dettagli inventati, nemmeno sul tempo atmosferico o sui pensieri delle persone. Non copiare frasi dalle fonti: parole tue. Niente scene cruente, niente dettagli su suicidi.
FORMATO: solo JSON valido, così:
{{"titolo": "massimo 88 caratteri, curiosità vera, niente maiuscole gridate", "descrizione": "2-3 frasi", "tag": ["5 parole chiave"], "pronunce": {{"NomeStraniero": "come si legge in italiano"}}, "copertina": {{"foto": "F3", "testo": ["massimo 2 righe", "2-4 parole in tutto"], "lato": "sinistra"}},
"capitoli": [{{"titolo": "2-4 parole", "clima": "tensione|mistero|epica|malinconia|speranza", "scene": [SCENE]}}]}}
4 capitoli (al massimo 5), 6-9 scene ciascuno. Ogni scena ha "voce": da 1 a 3 battute, ognuna di 1-3 frasi (60-230 caratteri). Tipi di scena:
- {{"tipo": "foto", "foto": "F12", "etichetta": "facoltativa: chi, cosa o dove", "fuoco": [0.5, 0.4], "voce": [...]}} (fuoco = punto importante, da 0 a 1)
- {{"tipo": "cartello", "grande": "un numero o 1-3 parole", "piccolo": "2-5 parole", "voce": [...]}} (3-5 in tutto)
- {{"tipo": "mappa", "etichetta": "luogo e data", "vista": [lat, lon, larghezza_km], "arrivo": [lat, lon, larghezza_km], "punti": [{{"nome": "Pola", "lat": 44.87, "lon": 13.85, "lato": "destra|sinistra|sopra|sotto", "evento": false, "t": 0.5}}], "linee": [{{"punti": [[lat, lon], [lat, lon]], "curva": 0.1, "t": 1, "durata": 2.5, "testa": true}}], "voce": [...]}} (2-4 in tutto, coordinate giuste; larghezza finale almeno un terzo di quella iniziale)
FOTO: usa solo quelle dell'elenco, il più possibile diverse (almeno 14; se l'elenco ne ha abbastanza adatte, 24 o più), ognuna al massimo 2 volte (3 solo se sono poche), dove c'entra davvero: soggetto ed epoca devono corrispondere a quello che dici. Se una foto è di un altro momento o di un altro mezzo dello stesso tipo, dillo nell'etichetta. La foto di copertina: il soggetto principale, grande e chiaro.
FOTO DISPONIBILI:
{foto}
FONTI:
{fatti}"""
CONTROLLO = """Sei un revisore severo. Confronta le BATTUTE con le FONTI. Per ogni affermazione non sostenuta dalle fonti (numeri, date, nomi, nessi di causa, citazioni) dai la correzione minima; se non si può correggere, battuta vuota. Correggi anche errori di italiano. NUMERI SOSPETTI (non trovati nelle fonti): {numeri}
Rispondi solo con JSON: {{"correzioni": [{{"n": 12, "dopo": "battuta corretta intera, oppure vuoto per toglierla"}}]}}
BATTUTE:
{battute}
FONTI:
{fatti}"""
def claude(testo):
    e = subprocess.run(["claude", "-p", "--output-format", "json", "--tools", ""], input=testo, capture_output=True, text=True, timeout=1500)
    d = json.loads(e.stdout) if e.stdout.strip().startswith("{") else {}
    if e.returncode or d.get("is_error"): raise SystemExit(f"Claude non disponibile: {(str(d.get('result')) or e.stderr)[-300:]}")
    return json.loads(re.search(r"\{.*\}", d["result"], re.S).group(0))
def numeri(t): return {x.replace(".", "") for x in re.findall(r"\d[\d.]*\d|\d", t)}
def scene(ep): return [s for c in ep["capitoli"] for s in c["scene"]]
def main(nome):
    x = next(v for v in json.loads((QUI / "scaletta.json").read_text(encoding="utf-8")) if v["id"] == nome)
    fatti, elenco = "", []
    for lingua, pagina in x["pagine"]:
        t = fonti.pagina(lingua, pagina)
        print("fonte", lingua, pagina, len(t))
        if len(t) > 400:
            fatti += f"\n### {pagina} ({lingua})\n{t[:15000]}"; elenco.append([f"Wikipedia, {pagina}" + (" (en)" if lingua == "en" else ""), fonti.indirizzo(lingua, pagina)])
    fatti = fatti[:34000]
    if len(fatti) < 3500: raise SystemExit("fonti troppo povere")
    tutte_foto = {f["titolo"]: f for f in fonti.dalle_voci(x["pagine"]) + fonti.raccogli(x["ricerche"], 90)}.values()
    foto = [f for f in tutte_foto if min(f["w"], f["h"]) >= 420 and .45 < f["w"] / f["h"] < 2.6][:100]
    if len(foto) < 16: raise SystemExit(f"poche foto libere: {len(foto)}")
    lista = "\n".join(f"F{i}: {f['titolo'][:90]} | {f['descrizione'][:110]} | {f['data'][:14]} | {f['w']}x{f['h']}" for i, f in enumerate(foto))
    ep = claude(REGOLE.format(tema=x["tema"], foto=lista, fatti=fatti))
    ep["id"], ep["fonti"] = nome, elenco
    noti = numeri(fatti)
    tutte = [(s, k) for s in scene(ep) for k in range(len(s["voce"]))]
    sospetti = sorted({n for s, k in tutte for n in numeri(s["voce"][k]) if n not in noti})
    c = claude(CONTROLLO.format(numeri=", ".join(sospetti) or "nessuno", battute="\n".join(f"{i}: {s['voce'][k]}" for i, (s, k) in enumerate(tutte)), fatti=fatti))
    for r in c.get("correzioni", []):
        if isinstance(r.get("n"), int) and 0 <= r["n"] < len(tutte):
            s, k = tutte[r["n"]]; print("corretta", r["n"], "|", s["voce"][k][:70], "->", str(r.get("dopo"))[:70]); s["voce"][k] = str(r.get("dopo") or "").strip()
    for cap in ep["capitoli"]:
        for s in cap["scene"]: s["voce"] = [b for b in s["voce"] if b and not (numeri(b) - noti)]
        cap["scene"] = [s for s in cap["scene"] if s["voce"] and s["tipo"] in ("foto", "cartello", "mappa") and (s["tipo"] != "foto" or re.fullmatch(r"F\d+", s.get("foto", "")) and int(s["foto"][1:]) < len(foto))]
    ep["capitoli"] = [c for c in ep["capitoli"] if c["scene"]]
    usate = {s["foto"] for s in scene(ep) if s["tipo"] == "foto"} | {ep["copertina"]["foto"]}
    ep["foto"] = {}
    for k in usate:
        f = foto[int(k[1:])]; anno = re.search(r"\b(19[6-9]\d|20\d\d)\b", f["data"])
        ep["foto"][k] = {"titolo": f["titolo"], **({"moderna": True} if anno else {})}
    parole = sum(len(b.split()) for s in scene(ep) for b in s["voce"])
    if parole < 620 or len(ep["capitoli"]) < 3 or len(usate) < 10: raise SystemExit(f"episodio troppo corto: {parole} parole, {len(usate)} foto")
    ep["titolo"] = ep["titolo"][:95]; ep["tag"] = [str(t) for t in ep.get("tag", ["storia"])][:8] or ["storia"]
    [per_voce(b, ep.get("pronunce")) for s in scene(ep) for b in s["voce"]]
    (QUI / "episodi" / f"{nome}.json").write_text(json.dumps(ep, ensure_ascii=False, indent=1), encoding="utf-8")
    print("SCRITTO", nome, "|", ep["titolo"], "|", parole, "parole,", len(usate), "foto")
if __name__ == "__main__": main(sys.argv[1])
