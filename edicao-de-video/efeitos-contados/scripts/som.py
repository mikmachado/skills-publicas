"""Voz (1.2x, tratada, com o silêncio do congelado) + efeitos sonoros presos aos mesmos tempos do vídeo.
  python3 -I som.py PASTA   -> PASTA/cache/audio.wav"""
import sys, os, subprocess, wave
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sons
import sete as R

SR = sons.SR; C = R.AQUI
tp = R.eventos(); DUR = tp["fim"]
voz = np.zeros(int(DUR * SR) + SR, np.float32)          # cada trecho no seu lugar, com fade curto nas emendas
for i in range(9):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f"{C}/wav/{i:02d}.wav", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    y = np.frombuffer(raw, np.float32).copy()
    r = R.rampa(i); n = int((R.n_quadros(i) / R.FPS if not r else min(r[0], R.n_src(i) / R.FPS)) * SR); y = y[:n]   # a parte acelerada é muda
    f = int(0.012 * SR); y[:f] *= np.linspace(0, 1, f); y[-f:] *= np.linspace(1, 0, f)
    a = int(tp[i] * SR); voz[a:a + len(y)] += y
with wave.open(f"{C}/voz_crua.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(voz[:int(DUR * SR)], -1, 1) * 32767).astype(np.int16).tobytes())
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{C}/voz_crua.wav", "-af",
    "highpass=f=85,afftdn=nr=10:nf=-45,equalizer=f=220:t=q:w=1:g=-2,equalizer=f=4200:t=q:w=1.2:g=2.5,"
    "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=3,loudnorm=I=-15:TP=-1.5:LRA=7",
    "-ar", str(SR), f"{C}/voz.wav"], check=True)

S = sons.Som(DUR)
e = lambda i, nome, fim=False: tp[i] + R.mk(i, nome, fim)
f = tp["f"]
S.flash(f, 0.55); S.baque(f, 0.35)                                             # congela
for j, (_, _, _, t0) in enumerate(R.etq()): S.pop(f + t0 + 0.1, 520 + j * 110, 0.42); S.tique(f + t0, 1500, 0.2)
w0 = e(1, "divisor_de") - 0.05; w1 = e(1, "divisor_ate", True) + 0.12           # antes/depois
S.whoosh((w0 + w1) / 2 + 0.2, 1.0, 0.5); S.ding(w1 - 0.05, 1175, 0.3)
S.whoosh(e(2, "titulo_sai") + 0.2, 0.4, 0.3)                                    # título sobe
S.pop(e(2, "pula"), 420, 0.45); S.whoosh(e(2, "troca") + 0.18, 0.35, 0.45)
S.pop(e(2, "assiste"), 600, 0.35); S.tique(e(2, "ate"), 1700, 0.25)
S.baque(e(2, "sete"), 0.55); S.pop(e(2, "efeitos"), 700, 0.4)
S.ding(e(2, "efeitos", True) - 0.1, 1318, 0.32)
S.pop(e(3, "um"), 620, 0.45); S.tique(e(3, "um"), 1900, 0.3)                    # já viu 2
S.pop(e(3, "dois") + 0.06, 760, 0.45); S.tique(e(3, "dois") + 0.06, 2100, 0.3)
S.baque(e(3, "frase"), 0.4); S.ding(e(3, "frase"), 1568, 0.3)
S.tique(e(4, "conta"), 2000, 0.32); S.pop(e(4, "conta"), 800, 0.3)              # 3 zoom digital
S.tique(e(4, "zoom1") - 0.03, 3200, 0.3); S.whoosh(e(4, "zoom1") - 0.03, 0.2, 0.35)
S.tique(e(4, "zoom2") + 0.1, 3200, 0.3); S.whoosh(e(4, "zoom2"), 0.28, 0.6); S.baque(e(4, "zoom2") - 0.02, 0.6)
S.tique(e(5, "conta"), 2000, 0.32); S.pop(e(5, "conta"), 840, 0.3)              # 4 texto atrás
S.whoosh(e(5, "faixa") + 0.45, 1.1, 0.5); S.whoosh(e(5, "faixa") + 1.2, 0.9, 0.35)
S.tique(e(6, "conta"), 2000, 0.32); S.pop(e(6, "conta"), 880, 0.3)              # 5 órbita
t0 = e(6, "orbita") - 0.08; S.whoosh(t0 + 0.35, 0.7, 0.45)
for j in range(8): S.pop(t0 + j * 0.06 + 0.05, 500 + j * 60, 0.22)
S.whoosh(t0 + 1.7, 1.2, 0.22)
S.tique(e(7, "conta"), 2000, 0.32); S.pop(e(7, "conta"), 920, 0.3)              # 6 etiqueta
t0 = e(7, "etiqueta") - 0.05; S.pop(t0, 660, 0.42); S.tique(t0 + 0.1, 2400, 0.3); S.tique(t0 + 0.22, 2400, 0.25)
r = R.rampa(7); tr = tp[8]                                                      # objeto se mexendo + travessia 6 -> 7
if r and tp[7] + r[0] + 0.5 < tr: S.tique(tp[7] + r[0] + 0.05, 2400, 0.22); S.whoosh(tp[7] + r[0] + 0.2, 0.4, 0.3); S.tique(tp[7] + r[0] + 0.4, 2400, 0.22)
S.sobe(tr - 0.02, 0.5, 0.32); S.whoosh(tr, 0.5, 0.75); S.baque(tr + 0.02, 0.55)
S.ding(e(8, "conta"), 1760, 0.4); S.pop(e(8, "conta"), 960, 0.3)                # 7 balão
tb = e(8, "balao") - 0.05; S.pop(tb, 480, 0.55); S.digita(tb + 0.35, tb + 0.8, 0.3); S.ding(tb + 0.98, 1318, 0.42)
S.whoosh(DUR - 0.5 + 0.3, 0.5, 0.45)                                            # volta ao cru
S.salva(f"{C}/sfx.wav")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{C}/voz.wav", "-i", f"{C}/sfx.wav", "-filter_complex",
    "[1:a]volume=0.8[s];[0:a][s]amix=inputs=2:normalize=0,alimiter=limit=0.95", "-ar", "48000", f"{C}/audio.wav"], check=True)
print("áudio", round(DUR, 2), "s")
