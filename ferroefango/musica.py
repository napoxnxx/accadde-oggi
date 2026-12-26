"""Colonna sonora originale: spartito generato (archi, pianoforte, corni, timpani) e suonato da FluidSynth."""
import random, subprocess, tempfile
from pathlib import Path
import numpy as np, soundfile as sf
import mido
SF2, SR = "/usr/share/sounds/sf2/FluidR3_GM.sf2", 48000
MINORE = [0, 2, 3, 5, 7, 8, 10]
CLIMI = {  # battiti, giri di accordi (gradi), strumenti attivi
 "tensione": (76, [[0, 0, 5, 4], [0, 3, 0, 4], [0, 5, 3, 4]], "ostinato bassi timpani"),
 "mistero": (60, [[0, 5, 0, 4], [0, 3, 5, 0]], "archi piano_raro bassi"),
 "epica": (84, [[0, 5, 2, 6], [0, 2, 5, 4]], "ostinato archi corni timpani bassi"),
 "malinconia": (62, [[0, 5, 2, 6], [0, 3, 5, 4]], "archi piano violoncello bassi"),
 "speranza": (68, [[2, 6, 5, 2], [5, 2, 6, 0]], "archi piano corni bassi")}
def brano(clima, secondi, seme):
    bpm, giri, parti = CLIMI.get(clima, CLIMI["mistero"])
    r, ton = random.Random(seme), 38 + random.Random(seme).choice([0, 2, 3, 5])
    ev = []
    def nota(can, n, t, d, v): ev.append((t, 1, can, n, v)); ev.append((t + d, 0, can, n, 0))
    grado = lambda g, o=0: ton + MINORE[g % 7] + 12 * (g // 7 + o)
    giro, t, b = r.choice(giri), 0.0, 0
    while t * 60 / bpm < secondi + 4:
        g = giro[b % len(giro)]
        acc = [grado(g, 1), grado(g + 2, 1), grado(g + 4, 1)]
        if "archi" in parti:
            for n in acc + [grado(g, 2)]: nota(0, n + (12 if n < 50 else 0), t, 4.15, 46 + r.randint(-4, 6))
        if "bassi" in parti: nota(1, grado(g, 0), t, 4.05, 58)
        if "ostinato" in parti:
            dis = r.choice([[0, 4, 2, 4, 0, 4, 2, 4], [0, 0, 4, 0, 2, 0, 4, 2]])
            for k, q in enumerate(dis): nota(2, grado(g + q, 1), t + k * .5, .32, 50 + (12 if k % 4 == 0 else 0) + r.randint(-3, 3))
        if "piano" in parti.split():
            for k in range(8):
                if r.random() < .72: nota(3, grado(g + [0, 2, 4, 7, 4, 2, 4, 9][k], 2), t + k * .5, 1.6, 40 + r.randint(0, 12))
        if "piano_raro" in parti and r.random() < .8: nota(3, grado(g + r.choice([4, 7, 9]), 3), t + r.choice([0, 1, 1.5, 2.5]), 3, 42)
        if "violoncello" in parti and b % 2 == 0: nota(4, grado(g + r.choice([2, 4, 7]), 1), t, 3, 54); nota(4, grado(g + r.choice([1, 3, 4]), 1), t + 3, 2.8, 48)
        if "corni" in parti and b % 4 >= 2: nota(5, acc[2], t, 3.9, 46); nota(5, acc[0], t, 3.9, 44)
        if "timpani" in parti and b % 4 == 0: nota(6, grado(0, 0), t, 2, 62); nota(6, grado(0, 0), t + 3.5, .5, 44)
        t, b = t + 4, b + 1
        if b % 8 == 0: giro = r.choice(giri)
    mid, tr = mido.MidiFile(ticks_per_beat=480), mido.MidiTrack()
    mid.tracks.append(tr)
    tr.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm)))
    for can, prog, vol, pan in ((0, 48, 92, 58), (1, 43, 96, 64), (2, 45 if clima == "epica" else 44, 70, 80), (3, 0, 84, 72), (4, 42, 92, 48), (5, 60, 76, 40), (6, 47, 84, 64)):
        tr += [mido.Message("program_change", channel=can, program=prog), mido.Message("control_change", channel=can, control=7, value=vol),
               mido.Message("control_change", channel=can, control=10, value=pan), mido.Message("control_change", channel=can, control=91, value=88)]
    prima = 0
    for tt, on, can, n, v in sorted(ev, key=lambda e: (e[0], e[1])):
        q = int(round(tt * 480))
        tr.append(mido.Message("note_on" if on else "note_off", channel=can, note=max(20, min(100, n)), velocity=v, time=q - prima)); prima = q
    with tempfile.TemporaryDirectory() as d:
        mid.save(f"{d}/a.mid")
        subprocess.run(["fluidsynth", "-ni", "-q", "-g", "0.7", "-r", str(SR), "-o", "synth.reverb.room-size=0.85", "-o", "synth.reverb.level=0.8", "-F", f"{d}/a.wav", SF2, f"{d}/a.mid"], check=True, capture_output=True)
        x = sf.read(f"{d}/a.wav", dtype="float32")[0][:int((secondi + 3) * SR)]
    return x * (0.05 / (np.sqrt(np.mean(x ** 2)) + 1e-9))
def rintocco():
    t = np.arange(int(1.9 * SR)) / SR
    f = 34 + 40 * np.exp(-t * 7)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.6) + .10 * np.random.default_rng(1).normal(0, 1, len(t)) * np.exp(-t * 16)
    return np.stack([x, x], 1).astype(np.float32) * .30
