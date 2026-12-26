"""La voce clonata: legge le battute, si riascolta e rifà quelle venute male.
Uso: python -m ferroefango.voce episodio.json cartella quota quante   (riferimento in VOCE_RIF)"""
import difflib, json, os, re, sys, time
from pathlib import Path
import numpy as np, soundfile as sf, torch, librosa
from num2words import num2words
from faster_whisper import WhisperModel
from .testo import battute
torch.set_num_threads(os.cpu_count() or 2)
_l = torch.load
torch.load = lambda *a, **k: _l(*a, **{**k, "map_location": "cpu"})
from chatterbox.mtl_tts import ChatterboxMultilingualTTS as Motore  # noqa: E402
def liscio(t):
    t = re.sub(r"\d+", lambda m: " " + num2words(int(m.group(0)), lang="it").replace("dicotto", "diciotto") + " ", t.lower().replace(".", ""))
    return re.sub(r"[^a-zàèéìòù]", "", t)
def main(file, cartella, quota, quante):
    ep, cartella = json.loads(Path(file).read_text(encoding="utf-8")), Path(cartella)
    cartella.mkdir(parents=True, exist_ok=True)
    m, w = Motore.from_pretrained(device=torch.device("cpu")), WhisperModel("small", device="cpu", compute_type="int8")
    m.prepare_conditionals(os.environ["VOCE_RIF"], exaggeration=0.55)
    for i, mostrato, letto in battute(ep):
        if i % quante != quota:
            continue
        migliore = None
        for giro in range(4):
            torch.manual_seed(100 * giro + i + 7)
            t0 = time.time()
            x = m.generate(letto, language_id="it", exaggeration=0.55, cfg_weight=0.4, temperature=0.7 if giro < 3 else 0.55).squeeze().numpy()
            y = librosa.resample(x, orig_sr=m.sr, target_sr=16000)
            parole = [p for s in w.transcribe(y, language="it", word_timestamps=True, condition_on_previous_text=False)[0] for p in (s.words or [])]
            sim = difflib.SequenceMatcher(None, liscio(letto), liscio(" ".join(p.word for p in parole)), autojunk=False).ratio()
            fine = parole[-1].end if parole else len(x) / m.sr
            coda = len(x) / m.sr - fine
            voto = sim - (0.05 if coda > 1.2 else 0)
            print(f"{i} giro {giro}: {len(x) / m.sr:.1f}s in {time.time() - t0:.0f}s, somiglianza {sim:.3f}", flush=True)
            if migliore is None or voto > migliore[0]:
                migliore = (voto, sim, x, parole, fine)
            if voto >= 0.93:
                break
        _, sim, x, parole, fine = migliore
        forti = np.flatnonzero(np.abs(x) > 0.012)
        a = max(0, forti[0] - int(.04 * m.sr))
        b = min(len(x), int(min(forti[-1] / m.sr + .12, fine + .35) * m.sr))
        x = x[a:b]
        n = int(.015 * m.sr)
        x[:n] *= np.linspace(0, 1, n); x[-3 * n:] *= np.linspace(1, 0, 3 * n)
        rms = np.sqrt(np.mean(x[np.abs(x) > .01] ** 2))
        sf.write(cartella / f"{i:03}.wav", np.clip(x * (0.10 / rms), -.98, .98), m.sr, subtype="PCM_16")
        (cartella / f"{i:03}.json").write_text(json.dumps({"sim": round(sim, 3), "parole": [[p.word.strip(), round(p.start - a / m.sr, 2), round(p.end - a / m.sr, 2)] for p in parole]}, ensure_ascii=False))
if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
