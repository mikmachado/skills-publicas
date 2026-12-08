"""Efeitos sonoros de cada cena (só SFX, sem o som original), sincronizados com os quadros do cena.json.
   python3 -I audio.py luz|murro|tesoura|sopro|lente      (dentro da pasta da cena, DEPOIS do render)
Gera audio.wav (-16 LUFS) com a mesma duração do video_mudo.mov. Os sons base estão em <skill>/sfx (sintetizados)."""
import sys, os, json, subprocess, wave, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import config, SFX

SR = 48000
EF = sys.argv[1]
rng = np.random.default_rng({"luz": 1, "murro": 1, "tesoura": 2, "sopro": 4, "lente": 6}[EF])


def ler(nome):
    return np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(SFX, nome + ".wav"), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                                        capture_output=True).stdout, np.float32).copy()


def faixa(n_quadros):
    return np.zeros(int((n_quadros / 30 + 0.5) * SR), np.float32)


def por(out, x, i_quadro, g):
    """põe o som x no quadro de SAÍDA i_quadro (0 = primeiro quadro renderizado)."""
    i = int(i_quadro / 30 * SR); n = min(len(x), len(out) - i)
    if n > 0 and i >= 0: out[i:i + n] += x[:n] * g


def estalo(d=0.035):
    n = int(d * SR); return (rng.standard_normal(n) * np.exp(-np.linspace(0, 9, n))).astype(np.float32)


def vidro(d=1.1, n=34):
    m = int(d * SR); tt = np.arange(m) / SR
    r = rng.standard_normal(m) * np.exp(-tt * 8); y = np.diff(np.concatenate([[0], r])) * 0.5
    for k in range(n):
        t0 = rng.uniform(0, 0.7) ** 1.6; f = rng.uniform(2500, 7800); i0 = int(t0 * SR); tk = tt[:m - i0]
        y[i0:] += np.sin(2 * np.pi * f * tk) * np.exp(-tk * rng.uniform(25, 60)) * rng.uniform(0.15, 0.4)
    return (y / np.abs(y).max() * 0.8).astype(np.float32)


def toc():
    tt = np.arange(int(0.25 * SR)) / SR
    return ((np.sin(2 * np.pi * 520 * tt) * 0.6 + np.sin(2 * np.pi * 1310 * tt) * 0.3) * np.exp(-tt * 28)).astype(np.float32)


def snip():   # fechada de tesoura: raspão metálico + clique
    m = int(0.16 * SR); tt = np.arange(m) / SR
    r = rng.standard_normal(m); r = r - np.concatenate([[0], r[:-1]]) * 0.6
    y = r * np.clip(tt / 0.03, 0, 1) * np.exp(-tt * 30) * 0.5
    for f in (3100, 4700, 6900): y += np.sin(2 * np.pi * f * tt) * np.exp(-tt * 40) * 0.12
    k = int(0.05 * SR); y[k:k + 300] += rng.standard_normal(300) * np.exp(-np.arange(300) / 40) * 1.2
    return y.astype(np.float32)


def lp(r, a):
    y = np.zeros_like(r); acc = 0.0
    for i in range(len(r)): acc = a * acc + (1 - a) * r[i]; y[i] = acc
    return y


def sopro(d):
    m = int(d * SR); tt = np.arange(m) / SR
    y = lp(rng.standard_normal(m), 0.9) * np.sin(np.pi * tt / d) ** 1.2 * 3
    f = 300 + 250 * tt / d
    y += np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / d) ** 2 * 0.06
    return y.astype(np.float32)


def ding():
    tt = np.arange(int(0.9 * SR)) / SR; y = np.zeros_like(tt)
    for t0, f in ((0, 1318.5), (0.11, 1760)):
        k = tt >= t0; u = tt[k] - t0
        y[k] += (np.sin(2 * np.pi * f * u) + 0.3 * np.sin(2 * np.pi * 2 * f * u)) * np.exp(-u * 6)
    return (y * 0.5).astype(np.float32)


if EF == "luz":
    C = config(dict(q0=45, q1=200, pega=93, acende=110))
    q0 = C["q0"]; out = faixa(C["q1"] - q0 + 1)
    por(out, ler("clique"), C["pega"] + 15 - q0, 0.9)          # o clique do puxão, logo antes de acender
    a = C["acende"] - q0
    for dt, g in [(0, 0.5), (0.11, 0.25), (0.16, 0.45), (0.24, 0.2), (0.30, 0.4)]: por(out, estalo(), a + dt * 30, g)
    t = np.arange(len(out) - int(a / 30 * SR)) / SR             # zumbido baixo da lâmpada
    hum = (np.sin(2 * np.pi * 120 * t) + 0.35 * np.sin(2 * np.pi * 240 * t) + 0.12 * np.sin(2 * np.pi * 360 * t)).astype(np.float32)
    por(out, hum * np.clip(t / 0.4, 0, 1).astype(np.float32) * 0.035, a, 1.0)
elif EF == "murro":
    C = config(dict(q0=30, q1=195, impacto=73, cabeca_q=87, cabeca=[735, 872]))
    q0 = C["q0"]; out = faixa(C["q1"] - q0 + 1); imp = C["impacto"] - q0
    por(out, ler("whoosh_curto"), imp - 7, 0.55); por(out, ler("hit"), imp, 0.8); por(out, vidro(0.9, 14), imp, 0.6)
    if C.get("cabeca"): por(out, toc(), C["cabeca_q"] - q0, 0.9)
    for q in json.load(open("pousos.json"))["pousos"]: por(out, toc(), q - q0, rng.uniform(0.35, 0.6))
elif EF == "tesoura":
    C = config(dict(q0=95, q1=215, rasga=152, fim_rasgo=156, tiques=[139, 143, 147, 151]))
    q0 = C["q0"]; out = faixa(C["q1"] - q0 + 1); papel = ler("papel")
    for q in C["tiques"]: por(out, snip(), q - q0, 0.8)                    # cada fechada da tesoura
    por(out, papel, C["rasga"] - q0, 0.9); por(out, papel, C["rasga"] + 2 - q0, 0.4)
    por(out, ler("whoosh_curto"), C["fim_rasgo"] + 1 - q0, 0.55)           # a metade cai
    por(out, ler("hit")[: int(0.4 * SR)], C["fim_rasgo"] + 22 - q0, 0.25)
elif EF == "sopro":
    T = json.load(open("tempos.json")); out = faixa(T["n"] + 3)
    ns = T.get("n_sopros", 9)
    for k in range(ns): por(out, sopro(0.2), k / ns * T["sobe"] + 0.5, 0.55)
    por(out, ler("whoosh"), T["sobe"], 0.3)
    por(out, ler("pop"), T["pop"], 1.0); por(out, ler("boom")[: int(0.5 * SR)], T["pop"], 0.35)
    papel = ler("papel")
    for k in range(5): por(out, papel * 0.5, T["pop"] + 2 + k * 9, 0.35 * (1 - k / 6))   # confete caindo
elif EF == "lente":
    C = config(dict(q0=0, q1=178, sumir=150))
    out = faixa(C["q1"] - C["q0"] + 1)
    E = np.array(json.load(open("esfrega.json")))
    n = len(out); env = np.interp(np.arange(n) / SR * 30, np.arange(len(E)), E / (E.max() + 1e-9))
    y = lp(rng.standard_normal(n), 0.8)                                    # pano na lente, pela força da esfregada
    sq = np.sin(2 * np.pi * np.cumsum(1800 + 600 * np.sin(np.arange(n) / SR * 9)) / SR) * 0.15
    out += ((y * 1.6 + sq) * np.convolve(env, np.ones(2400) / 2400, "same") ** 0.8).astype(np.float32) * 0.8
    por(out, ding(), 0, 0.8)                                               # notificação já na tela
    tt = np.arange(int(0.6 * SR)) / SR
    por(out, sum(np.sin(2 * np.pi * f * tt) * np.exp(-tt * 9) * 0.18 for f in (2637, 3136, 3951)).astype(np.float32), C["sumir"] - C["q0"], 0.6)
else:
    sys.exit("efeito: luz | murro | tesoura | sopro | lente")

out /= max(1, np.abs(out).max() / 0.9)
with wave.open("audio_bruto.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out * 32767).astype(np.int16).tobytes())
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "audio_bruto.wav", "-af", "loudnorm=I=-16:TP=-1.5", "-ar", "48000", "audio.wav"], check=True)
print("audio.wav ok")
