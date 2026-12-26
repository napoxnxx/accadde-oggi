"""Dalla voce registrata al video pubblicabile: foto, montaggio, miniatura, descrizione, Release e feed.
Uso: python -m ferroefango.produci id cartella_voce     (PUBBLICA=1 per metterlo in programma)"""
import datetime as dt, json, os, subprocess, sys, tempfile
from pathlib import Path
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo
from . import fonti, montaggio, piano
RADICE, ROMA = Path(__file__).resolve().parent.parent, ZoneInfo("Europe/Rome")
QUI, USCITA = RADICE / "ferroefango", RADICE / "output"
def orario(t): return f"{int(t) // 60}:{int(t) % 60:02}"
def descrizione(ep, s, crediti):
    cap = "\n".join(f"{orario(t)} {n}" for t, n in s["capitoli"])
    f = "\n".join(f"- {n}: {u}" for n, u in ep["fonti"])
    t = f"{ep['descrizione']}\n\nCAPITOLI\n{cap}\n\nSe ti piacciono le storie vere di uomini e macchine, iscriviti a Ferro e Fango.\n\nFONTI\n{f}\n\nIMMAGINI (Wikimedia Commons)\n"
    for c in crediti:
        if len(t) + len(c) > 4600: t += "- e altre immagini di pubblico dominio\n"; break
        t += f"- {c}\n"
    return (t + "\nMusica e mappe originali.\n\n#storia #" + " #".join(x.replace(" ", "") for x in ep["tag"][:3])).replace("<", "(").replace(">", ")")
def feed(ep, testo, video, foto, peso, uscita):
    file = RADICE / "feed_leonida.xml"
    import re
    vecchi = re.findall(r"<item>.*?</item>", file.read_text(encoding="utf-8"), flags=re.S) if file.exists() else []
    vecchi = [v for v in vecchi if f">ff-{ep['id']}<" not in v][:9]
    ora = dt.datetime.now(dt.timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
    nuovo = (f"<item>\n  <title>{escape(ep['titolo'])}</title>\n  <link>{escape(video)}</link>\n  <description><![CDATA[{testo.replace(']]>', ']] >')}]]></description>\n"
             f"  <enclosure url=\"{escape(foto)}\" length=\"{peso}\" type=\"image/jpeg\"/>\n  <guid isPermaLink=\"false\">ff-{ep['id']}-{dt.datetime.now():%Y%m%d%H%M}</guid>\n  <pubDate>{ora}</pubDate>\n  <category>{uscita.isoformat()}</category>\n</item>")
    file.write_text("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<rss version=\"2.0\">\n<channel>\n<title>Ferro e Fango: nuovi episodi</title>\n<link>https://www.youtube.com/@ferroefango</link>\n<description>Episodi pronti da caricare su YouTube</description>\n"
                    + f"<lastBuildDate>{ora}</lastBuildDate>\n" + "\n".join([nuovo] + [x for x in vecchi if f">ff-{ep['id']}" not in x]) + "\n</channel>\n</rss>\n", encoding="utf-8")
def main(nome, voce):
    ep = json.loads((QUI / "episodi" / f"{nome}.json").read_text(encoding="utf-8"))
    USCITA.mkdir(exist_ok=True)
    schede, crediti = fonti.schede([f["titolo"] for f in ep["foto"].values()]), []
    for k, f in ep["foto"].items():
        sc = schede[f["titolo"].replace("_", " ")]
        assert fonti.usabile(sc, 400), f"licenza non libera: {sc}"
        f["file"] = str(fonti.scarica(sc, RADICE / "lavoro" / "foto" / f"{k}.jpg"))
        crediti.append(fonti.credito(sc))
    sim = [json.loads(p.read_text())["sim"] for p in sorted(Path(voce).glob("*.json"))]
    print("voce: battute", len(sim), "somiglianza media", round(sum(sim) / len(sim), 3), "minima", min(sim), "sotto 0,85:", [i for i, x in enumerate(sim) if x < .85])
    if sum(x < .72 for x in sim) > 3: raise SystemExit("la voce non è venuta bene: ci riprovo al prossimo giro")
    video = USCITA / f"ferro-e-fango-{nome}.mp4"
    foto = USCITA / (video.name + ".jpg")   # Zapier: miniatura = indirizzo del video + .jpg
    s = montaggio.monta(ep, voce, video, RADICE / "lavoro" / "riprese")
    montaggio.copertina(ep, foto)
    montaggio.provino(s, ep, USCITA / f"controllo-{nome}.jpg", 40)
    testo = descrizione(ep, s, crediti)
    (USCITA / f"testo-{nome}.txt").write_text(ep["titolo"] + "\n\n" + testo, encoding="utf-8")
    print(f"durata {orario(s['durata'])}, peso {video.stat().st_size / 1e6:.0f} MB, riprese {len(s['riprese'])}")
    tag, repo = f"ff-{nome}", os.environ.get("GITHUB_REPOSITORY", "")
    if not repo: return
    gh = lambda *a: subprocess.run(["gh", *a], capture_output=True, text=True)
    if gh("release", "view", tag).returncode: gh("release", "create", tag, "--title", ep["titolo"][:120], "--notes", "Episodio di Ferro e Fango.")
    e = gh("release", "upload", tag, *[str(p) for p in (video, foto, USCITA / f"controllo-{nome}.jpg", USCITA / f"testo-{nome}.txt")], "--clobber")
    if e.returncode: raise SystemExit("caricamento non riuscito: " + e.stderr[-300:])
    if os.environ.get("PUBBLICA") != "1": return
    subprocess.run(["git", "pull", "-q", "--rebase", "--autostash", "origin", "main"], cwd=RADICE)
    stato = piano.leggi()
    prima = next((e for e in stato["episodi"] if e["id"] == nome), None)
    if prima and dt.datetime.fromisoformat(prima["uscita"]) > dt.datetime.now(ROMA) + dt.timedelta(hours=1):
        uscita = dt.datetime.fromisoformat(prima["uscita"]); stato["episodi"].remove(prima)   # versione nuova, stessa ora
    else: uscita = piano.prossima_uscita(stato, dt.datetime.now(ROMA))
    base = f"https://github.com/{repo}/releases/download/{tag}/"
    feed(ep, testo, base + video.name, base + foto.name, foto.stat().st_size, uscita)
    stato["episodi"].append({"id": nome, "titolo": ep["titolo"], "uscita": uscita.isoformat(), "durata": orario(s["durata"]), "voce_minima": min(sim)})
    piano.salva(stato)
    print("in programma per", uscita)
if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
