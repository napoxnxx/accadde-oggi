"""Un'ora dopo l'uscita guarda se il video è davvero sul canale. Se manca apre un avviso (arriva per mail)."""
import datetime as dt, html, json, os, subprocess, urllib.request
from . import piano

CANALE = "UCE96_mB4hgibQ2I9W7AfHJw"


def mancanti(episodi, pagina, adesso):
    testo = " ".join(html.unescape(pagina).split())
    return [e for e in episodi if dt.timedelta(hours=1) < adesso - dt.datetime.fromisoformat(e["uscita"]) < dt.timedelta(hours=30)
            and " ".join(e["titolo"].split()) not in testo]


def main():
    adesso, episodi, repo = dt.datetime.now(piano.ROMA), piano.leggi()["episodi"], os.environ.get("GITHUB_REPOSITORY", "")
    if not mancanti(episodi, "", adesso): return print("controllo uscite: niente da guardare adesso")
    with urllib.request.urlopen(f"https://www.youtube.com/feeds/videos.xml?channel_id={CANALE}", timeout=30) as r: pagina = r.read().decode("utf-8")
    persi = mancanti(episodi, pagina, adesso)
    print("controllo uscite: mancano", [e["id"] for e in persi])
    if not persi or not repo: return
    aperti = subprocess.run(["gh", "api", f"repos/{repo}/issues?state=all&per_page=60", "--jq", ".[].title"], capture_output=True, text=True).stdout
    for e in persi:
        titolo = f"Ferro e Fango: il video {e['id']} non risulta uscito ({e['uscita'][:10]})"
        if titolo not in aperti:
            subprocess.run(["gh", "issue", "create", "-R", repo, "--title", titolo, "--body",
                            "Di solito è Zapier che ha messo in attesa il caricamento. Apri Zapier, Zap history, la riga «On hold» con questo titolo, e premi Replay."])


if __name__ == "__main__":
    main()
