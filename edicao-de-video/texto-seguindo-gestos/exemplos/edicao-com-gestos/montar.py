"""Junta vídeo 1 (0,5-21,3 s) + CTA (5,5-12,3 s, só a 2ª vez), voz original + efeitos sonoros, HDR.
python3 montar.py nome"""
import subprocess, sys, wave, os, numpy as np
SR = 48000; SFX = os.environ.get("SFX_DIR", "sfx") + "/"   # pasta com whoosh, pop, swoosh_grave, riser, clique, whoosh_curto e stamp (.wav)
NOME = sys.argv[1] if len(sys.argv) > 1 else "edicao-com-gestos"
A0, A1, C0, C1 = 0.5, 21.3, 5.5, 12.3
OFF_C = (A1 - A0) - C0                    # tempo final = orig_cta + OFF_C
fA = lambda t: t - A0; fC = lambda t: t + OFF_C
DUR = (A1 - A0) + (C1 - C0)

def ler(p, ss=None, dur=None):
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", str(ss)] if ss is not None else []) + ["-i", p] + (["-t", str(dur)] if dur else []) + ["-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, np.float32).copy()
def tom(x, k): return np.interp(np.arange(0, len(x) - 1, k), np.arange(len(x)), x).astype(np.float32)

# voz
va = ler("a/base.mp4", A0, A1 - A0); vc = ler("cta/base.mp4", C0, C1 - C0)
for v in (va, vc):
    n = int(0.03 * SR); v[:n] *= np.linspace(0, 1, n); v[-n:] *= np.linspace(1, 0, n)
voz = np.concatenate([va, vc])
sfx = np.zeros(int((DUR + 1) * SR), np.float32)
def poe(x, t, g=1.0):
    i = int(t * SR); n = min(len(x), len(sfx) - i)
    if i >= 0 and n > 0: sfx[i:i + n] += x[:n] * g
whoosh, pop, swoosh, riser, clique, wc, stampx = (ler(SFX + f) for f in ("whoosh.wav", "pop.wav", "swoosh_grave.wav", "riser.wav", "clique.wav", "whoosh_curto.wav", "stamp.wav"))
rng = np.random.default_rng(4)
poe(wc, fA(1.6), 0.5); poe(tom(pop, 0.9), fA(1.95), 0.35)                 # título revelado
poe(whoosh, fA(3.88), 0.45)                                                # título pra trás
poe(tom(pop, 1.1), fA(5.25), 0.2); poe(swoosh, fA(6.55), 0.4)              # legenda + tela cheia
for k in range(16): poe(tom(pop, rng.uniform(0.9, 1.7)), fA(6.65 + 0.9 * (k / 15) ** 1.2), rng.uniform(0.1, 0.2))
poe(riser, fA(9.8), 0.25)                                                  # túnel
poe(whoosh, fA(12.68), 0.45)                                               # túnel pra trás
for t in (14.55, 14.97, 15.37, 15.65, 16.03, 16.32, 16.6, 16.97):          # pontas do zigue-zague
    poe(tom(pop, rng.uniform(1.3, 1.6)), fA(t), 0.16)
for t in (17.41, 18.13, 19.99): poe(tom(pop, 1.2), fA(t), 0.14)             # fechamento
poe(swoosh, fA(19.2), 0.35)
for k in range(12): poe(tom(pop, rng.uniform(0.9, 1.7)), fA(19.3 + 0.8 * (k / 11) ** 1.2), rng.uniform(0.1, 0.18))   # 2ª tela cheia
poe(wc, A1 - A0 - 0.12, 0.35)                                              # corte para a CTA
poe(swoosh, fC(6.5), 0.35); poe(tom(pop, 1.0), fC(7.62), 0.3)              # arco + SUCESSO
sys.argv = ["x"]; os.chdir("cta"); sys.path.insert(0, os.path.expanduser("~/.claude/skills/texto-seguindo-gestos/scripts"))
import formas as F
ts = F._tempos_digitar(F.DIGITAR[0]); os.chdir("..")
for t in ts: poe(tom(clique, rng.uniform(1.6, 2.3)), fC(t), rng.uniform(0.12, 0.2))   # teclas
poe(tom(stampx, 1.3), fC(ts[-1] + 0.1), 0.25)                              # "ding" do fim da linha
voz = voz / max(1e-6, np.abs(voz).max()) * 0.9
mix = np.zeros_like(sfx); mix[:len(voz)] += voz; mix += sfx
mix /= max(1.0, np.abs(mix).max() / 0.95)
with wave.open("_mix.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix[:int(DUR * SR)] * 32767).astype(np.int16).tobytes())
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "_mix.wav", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", str(SR), "_mix_norm.wav"], check=True)

XP = "colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc:range=limited:log-level=error"
TAGS = ["-pix_fmt", "yuv420p10le", "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc", "-tag:v", "hvc1"]
FC = f"[0:v]trim={A0}:{A1},setpts=PTS-STARTPTS[v0];[1:v]trim={C0}:{C1},setpts=PTS-STARTPTS[v1];[v0][v1]concat=n=2:v=1:a=0[v]"
for saida, kb in ((f"{NOME}.mp4", "16000k"), (f"{NOME}-celular.mp4", "7600k")):
    log = f"/tmp/_x265_{kb}"
    base = ["ffmpeg", "-v", "error", "-y", "-i", "a/video_mudo.mp4", "-i", "cta/video_mudo.mp4", "-i", "_mix_norm.wav", "-filter_complex", FC, "-map", "[v]"]
    subprocess.run(base + ["-c:v", "libx265", "-preset", "slow", "-b:v", kb, "-x265-params", f"pass=1:stats={log}:{XP}"] + TAGS + ["-an", "-f", "mp4", "/dev/null"], check=True)
    subprocess.run(base + ["-map", "2:a", "-c:v", "libx265", "-preset", "slow", "-b:v", kb, "-x265-params", f"pass=2:stats={log}:{XP}"] + TAGS + ["-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", saida], check=True)
    print(saida, os.path.getsize(saida) // 1e6, "MB")
