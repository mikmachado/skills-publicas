# Trilha + efeitos sonoros sintetizados, presos aos eventos da montagem (cache/eventos.json).
# 120 bpm = 15 quadros por batida. Final igual a referencia: musica para seca, so baques, cliques e whoosh.
# Uso: python3 -I som.py PASTA   (le PASTA/cache/eventos.json, grava PASTA/cache/som.wav)
import numpy as np, json, sys, wave, os
from scipy.signal import butter, sosfilt
SR = 48000
os.chdir(sys.argv[1]); ev = json.load(open('cache/eventos.json')); out = 'cache/som.wav'
FPS = ev['fps']; N = int(ev['total'] / FPS * SR) + SR
S1, S2, S3, S4, S5, S6, S7, S8 = ev['S']; FIM = ev['fim']
rng = np.random.default_rng(3)
mus = np.zeros((N, 2)); sfx = np.zeros((N, 2))
def ts(fr): return int(fr / FPS * SR)
def bp(x, lo, hi, o=2): return sosfilt(butter(o, [lo, hi], 'band', fs=SR, output='sos'), x)
def lp(x, c, o=2): return sosfilt(butter(o, c, 'low', fs=SR, output='sos'), x)
def hp(x, c, o=2): return sosfilt(butter(o, c, 'high', fs=SR, output='sos'), x)
def add(buf, x, t, g=1.0, pan=0.0):
    i = int(t * SR) if isinstance(t, float) else t
    if i < 0: x = x[-i:]; i = 0
    n = min(len(x), N - i)
    if n <= 0: return
    buf[i:i + n, 0] += x[:n] * g * np.sqrt(0.5 - pan / 2) * 1.414
    buf[i:i + n, 1] += x[:n] * g * np.sqrt(0.5 + pan / 2) * 1.414
def T(d): return np.arange(int(d * SR)) / SR
def noise(d): return rng.normal(0, 1, int(d * SR))
def midi(m): return 440 * 2 ** ((m - 69) / 12)

# ---------------- instrumentos
def kick(g=1.0):
    t = T(0.45); f = 48 + 110 * np.exp(-t * 32)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7.5)
    return (x + 0.25 * lp(noise(0.45), 3000) * np.exp(-t * 120)) * g
def clap():
    t = T(0.25); env = np.exp(-t * 28)
    for d in (0.0, 0.011, 0.022): env = env + (t >= d) * np.exp(-(t - d) * 300) * 0.8 * (t >= d)
    return bp(noise(0.25), 900, 3200) * env * 0.5
def hat(d=0.045):
    t = T(d); return hp(noise(d), 7000, 4) * np.exp(-t * 90) * 0.35
def ks(freq, d=0.6, brilho=0.5):   # karplus-strong (pluck)
    n = int(d * SR); p = int(SR / freq); buf = rng.uniform(-1, 1, p); buf = lp(buf, 2000 + 6000 * brilho)
    y = np.zeros(n)
    for i in range(n):
        y[i] = buf[i % p]; buf[i % p] = 0.5 * (buf[i % p] + buf[(i + 1) % p]) * 0.996
    return y * np.exp(-T(d) * 2.5)
def bass(freq, d=0.35):
    t = T(d); ph = (freq * t) % 1; saw = 2 * ph - 1
    k = np.exp(-t * 18); x = (lp(saw, 1100) * k + lp(saw, 260) * (1 - k)) * np.minimum(1, t * 200) * np.exp(-t * 4)
    return x * 0.9
def pad(freqs, d):
    t = T(d); x = sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) + 0.3 * np.sin(4 * np.pi * f * t) for f in freqs)
    return lp(x, 1200) * np.minimum(1, t / 0.6) * np.minimum(1, (d - t) / 0.4) / len(freqs) * 0.25

# ---------------- efeitos
def tic(g=1.0):   # papel trocando (clique seco)
    d = 0.02; t = T(d); return bp(noise(d), 2200, 6500) * np.exp(-t * 260) * g
def pop():        # pedaco de papel batendo no papel
    d = 0.18; t = T(d)
    body = np.sin(2 * np.pi * np.cumsum(180 + 260 * np.exp(-t * 60)) / SR) * np.exp(-t * 30)
    return body * 0.7 + bp(noise(d), 1500, 6000) * np.exp(-t * 80) * 0.5
def baque(f0=55, sobe=40, d=0.7, g=1.0):   # baque grave com "tum" subindo no rabo (ref. final)
    t = T(d); f = f0 + sobe * (1 - np.exp(-t * 6)) + 70 * np.exp(-t * 40)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 5.5)
    return np.tanh(x * 1.6) * g + lp(noise(d), 2500) * np.exp(-t * 90) * 0.3 * g
def whoosh(d, sobe=True):
    t = T(d); u = t / d; n = noise(d)
    lo, mi, hi = lp(n, 500), bp(n, 600, 2500), bp(n, 2500, 8000)
    a = (1 - u) if sobe else u
    x = lo * a + mi * (1 - abs(2 * u - 1)) + hi * (1 - a) * 0.6
    env = (u ** 2.2) if sobe else (1 - u) ** 2
    return x * env * 0.6
def fita_som():   # fita adesiva puxada (crepitar)
    d = 0.22; t = T(d); crack = (rng.random(len(t)) < 0.02) * rng.uniform(0.3, 1, len(t))
    crack = np.convolve(crack, np.exp(-np.arange(80) / 12), 'same')
    x = bp(noise(d) * 0.4 + crack, 1200, 7000) * np.minimum(1, t * 60) * np.exp(-t * 9)
    return x * 0.5
def zip_(d=0.12):  # tarja laranja abrindo
    t = T(d); f = 900 + 3500 * t / d
    return bp(noise(d), 1500, 7000) * (0.5 + 0.5 * np.sin(2 * np.pi * np.cumsum(f / 30) / SR)) * np.exp(-t * 14) * 0.5
def glitch():
    d = 0.16; t = T(d); sq = np.sign(np.sin(2 * np.pi * 140 * t)) * 0.5 + np.sign(np.sin(2 * np.pi * 1730 * t)) * 0.15
    gate = (np.floor(t * 60) % 2 == 0).astype(float)
    x = np.round((sq + rng.normal(0, 0.3, len(t))) * 6) / 6 * gate
    return lp(x, 6000) * np.exp(-t * 6) * 0.45
def assobio(d):   # "!" caindo
    t = T(d); f = 2400 * np.exp(-t / d * 1.4)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(1, t * 40) * 0.12

# ---------------- trilha (A menor)
BEAT = 15
def bt(b): return ts(S2 + b * BEAT)   # batida 0 = corte casado
# abertura: pad e caixinha esparsa
add(mus, pad([midi(57), midi(60), midi(64)], S2 / FPS + 0.3), 0, 0.9)
for k, (fr, m) in enumerate([(0, 76), (8, 79), (15, 76), (23, 72), (30, 74), (38, 76)]):
    add(mus, ks(midi(m), 0.8, 0.7), ts(fr), 0.22, pan=0.3 if k % 2 else -0.3)
mel = [69, None, 72, 76, None, 74, 72, None]   # oitavas de batida, por compasso (4 batidas)
mel2 = [76, None, 74, 72, None, 69, 67, None]
bas = [(0, 45), (1.5, 45), (2, 48), (3, 43)]
n_beats = int((FIM - S2) / BEAT)
for b in range(n_beats):
    fr = S2 + b * BEAT; dentro = lambda a, z: a <= fr < z
    pausa = dentro(S5, S6)                       # abrindo: sem bateria, so subida
    saindo = fr >= S7
    if not pausa:
        add(mus, kick(1.0 if b % 2 == 0 else 0.0) if b % 2 == 0 else np.zeros(1), bt(b), 0.9)
        if b % 2 == 1: add(mus, clap(), bt(b), 0.55 if not saindo else 0.35)
        for h in range(2):
            add(mus, hat(0.03 if h else 0.05), bt(b) + h * ts(BEAT / 2), 0.5 if h else 0.35, pan=0.25)
    if b % 4 == 0 and not pausa:
        for off, m in bas: add(mus, bass(midi(m)), bt(b) + ts(off * BEAT), 0.55)
    if not pausa and fr >= S3:
        frase = mel if (b // 4) % 2 == 0 else mel2
        for h in range(2):
            m = frase[(b % 4) * 2 + h]
            if m: add(mus, ks(midi(m), 0.5, 0.55), bt(b) + h * ts(BEAT / 2), 0.16, pan=-0.35 if h else 0.35)
# subida durante a abertura do quadro
add(mus, whoosh((S6 - S5) / FPS, True) * 0.8, ts(S5), 0.8)
add(mus, pad([midi(57), midi(60), midi(64), midi(67)], (S6 - S5) / FPS), ts(S5), 1.2)
# saida: filtra a musica e corta seco no cartao final com tape stop
i0, i1 = ts(S7), ts(FIM)
for c in range(2):
    seg = mus[i0:i1, c].copy(); f = lp(seg, 900, 2); m = np.linspace(0, 1, len(seg)) ** 0.7
    mus[i0:i1, c] = seg * (1 - m) + f * m
ts_len = int(0.35 * SR); src = mus[i1:i1 + ts_len].copy()
sp = np.linspace(1, 0.05, ts_len); pos = np.cumsum(sp); pos = pos[pos < ts_len - 1]
for c in range(2): mus[i1:i1 + len(pos), c] = np.interp(pos, np.arange(ts_len), src[:, c]) * np.linspace(1, 0, len(pos))
mus[i1 + len(pos):] = 0

# ---------------- efeitos presos aos eventos
for fr in ev['pops']: add(sfx, pop(), ts(fr), 0.8, pan=rng.uniform(-0.3, 0.3))
add(sfx, baque(50, 25, 0.9, 1.0), ts(S2), 0.9)                      # corte casado
add(sfx, bp(noise(0.3), 800, 5000) * np.exp(-T(0.3) * 14), ts(S2), 0.25)
for fr, d in ev['movs']:
    if d > 20: continue
    w = whoosh(d / FPS + 0.08); add(sfx, w, ts(fr) - len(w), 0.55, pan=rng.uniform(-0.5, 0.5))
    add(sfx, tic(1.4), ts(fr), 0.6)
for fr, n in ev['trocas']:
    if fr in (S2,): continue
    add(sfx, tic(), ts(fr) + int(rng.integers(0, 300)), min(0.35, 0.12 + 0.06 * n), pan=rng.uniform(-0.6, 0.6))
for fr in ev['fitas']: add(sfx, fita_som(), ts(fr), 0.35, pan=rng.uniform(-0.5, 0.5))
for fr in ev['tags']: add(sfx, zip_(), ts(fr), 0.8, pan=0.1)
add(sfx, glitch(), ts(S4), 0.9)
add(sfx, glitch()[::-1], ts(S5) - 200, 0.5)
for fr, n in ev['somem']: add(sfx, tic(1.2), ts(fr), 0.45, pan=rng.uniform(-0.5, 0.5))
# cartao final (g = quadros desde FIM)
G = lambda g: ts(FIM + g)
a = assobio(7 / FPS); add(sfx, a, G(0), 0.9)
add(sfx, baque(52, 38, 0.8, 1.0), G(7), 0.6)            # "!" bate no chao
add(sfx, baque(70, 30, 0.5, 0.7), G(10), 0.45)           # fundo escurece
add(sfx, whoosh(8 / FPS, True), G(10), 0.35)            # gira e vira "i"
add(sfx, baque(62, 35, 0.6, 0.8), G(15), 0.45)           # fundo clareia
def quique(t): t = np.clip(t, 0, 1); return 1 - (1 - t) ** 3 * np.cos(t * 7.5)
tt = np.linspace(0, 1, 2000); pri = tt[np.argmax(quique(tt) >= 1)] * 11
ng = ev['nletras']
for i in range(1, ng):
    g = 18 + 9 + (ng - 1 - i) * 0.9 + pri
    add(sfx, tic(2.0) + np.pad(bp(noise(0.012), 4000, 9000) * 0.5, (0, 960 - 576)), G(0) + int(g / FPS * SR) + int(i * 0.012 * SR), 0.28, pan=(i / ng - 0.5) * 0.8)
add(sfx, ks(midi(81), 0.4, 0.9), G(18), 0.3)             # "i" pousa
add(sfx, baque(48, 42, 1.0, 1.1), G(31), 0.65)           # vira escuro com letras laranja
add(sfx, pad([midi(57), midi(64), midi(69), midi(72)], 2.2), G(31), 0.9)
add(sfx, whoosh(0.9, False) * 0.7, G(52), 0.5)          # whoosh final, como na ref

mix = mus * 0.55 + sfx * 0.9
mix = np.tanh(mix * 1.2) / 1.2
n_out = int(ev['total'] / FPS * SR); mix = mix[:n_out]
fade = int(0.25 * SR); mix[-fade:] *= np.linspace(1, 0, fade)[:, None]
mix /= max(1e-6, np.abs(mix).max()) / 0.89
w = wave.open(out, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((mix * 32767).astype('<i2').tobytes()); w.close(); print('ok', out, n_out / SR)
