"""Monta o vídeo completo com transições entre as cenas (whip pan para os lados/cima/baixo ou zoom com flash),
whoosh sintetizado em cada transição e crossfade do áudio. Lê montagem.json da pasta atual:
  {"cenas": ["luz/luz.mov", "murro/murro.mov", ...], "transicoes": ["esq", "zoom", "cima", "dir"], "sobreposicao": 8}
transições: esq | dir | cima | baixo (whip pan) | zoom (zoom-blur + flash) | corte (seco)
uso: python3 -I montar.py nome-da-saida [--stills]   -> nome.mov (HDR) + nome-celular.mp4 (+ f/t*_*.png com --stills)"""
import sys, os, json, subprocess, math, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import W, H, FPS, leitor, escritor, still

_M = json.load(open("montagem.json"))
CENAS = _M["cenas"]
TRANS = _M.get("transicoes", ["esq", "zoom", "cima", "dir"][:len(CENAS) - 1])   # cena i -> i+1
L = _M.get("sobreposicao", 8)                   # quadros de sobreposição
SR = 48000


def nquadros(p):
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True).stdout)
    return int(round(d * FPS))


def suave(p): return p * p * (3 - 2 * p)


def borra(img, k, eixo):
    k = int(k)
    if k < 3: return img
    return cv2.blur(img, (k, 1) if eixo == 0 else (1, k))


def whip(a, b, p, dirc):
    eixo = 0 if dirc in ("esq", "dir") else 1          # "cima" / "dir_y" (= baixo) no eixo vertical
    tam = W if eixo == 0 else H
    sgn = -1 if dirc in ("esq", "cima") else 1
    e = suave(p); v = 6 * p * (1 - p)                    # derivada do smoothstep (0..1.5)
    off = int(round(e * tam))
    out = np.empty_like(a)
    if eixo == 0:
        if sgn < 0: out[:, :W - off] = a[:, off:]; out[:, W - off:] = b[:, :off]
        else: out[:, off:] = a[:, :W - off]; out[:, :off] = b[:, W - off:]
    else:
        if sgn < 0: out[:H - off] = a[off:]; out[H - off:] = b[:off]
        else: out[off:] = a[:H - off]; out[:off] = b[H - off:]
    return borra(out, v * tam / L * 0.9, eixo)


def escala(img, s):
    M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, s)
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def zoom_blur(img, s, forca):
    n = 6; acc = np.zeros_like(img)
    for j in range(n): acc += escala(img, s * (1 + forca * j / n))
    return acc / n


def zoom(a, b, p):
    e = suave(p)
    if p < 0.5:
        u = p / 0.5
        out = zoom_blur(a, 1 + 0.9 * u ** 2, 0.12 * u)
    else:
        u = (p - 0.5) / 0.5
        out = zoom_blur(b, 1 + 0.6 * (1 - u) ** 2, 0.10 * (1 - u))
    flash = 0.18 * math.exp(-((p - 0.5) / 0.12) ** 2)
    return out * (1 - flash) + 0.85 * flash


def transicao(a, b, p, tipo):
    if tipo == "corte": return a if p < 0.5 else b
    return zoom(a, b, p) if tipo == "zoom" else whip(a, b, p, {"baixo": "dir_y"}.get(tipo, tipo))


def ler_audio(p):
    return np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True).stdout, np.float32).copy()


def whoosh(dur=0.45, seed=0):
    r = np.random.default_rng(seed); n = int(dur * SR); t = np.arange(n) / SR
    x = r.standard_normal(n).astype(np.float32)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2
    # passa-banda móvel: duas passa-baixas de um polo com corte varrendo
    fc = 400 + 2600 * np.sin(np.pi * t / dur) ** 2
    a1 = np.exp(-2 * np.pi * fc / SR); y = np.zeros(n, np.float32); z = 0.0; w = 0.0; lo = np.zeros(n, np.float32)
    for i in range(n):
        z = a1[i] * z + (1 - a1[i]) * x[i]; y[i] = z
        w = 0.995 * w + 0.005 * x[i]; lo[i] = w
    return ((y - lo) * env * 1.6).astype(np.float32)


if __name__ == "__main__":
    saida = sys.argv[1].removesuffix(".mov")
    os.makedirs("f", exist_ok=True)
    ns = [nquadros(c) for c in CENAS]
    inicio = [0]
    for k in range(len(ns) - 1): inicio.append(inicio[-1] + ns[k] - L)
    total = inicio[-1] + ns[-1]
    # ---- áudio ----
    aud = np.zeros(int(total / FPS * SR) + SR, np.float32)
    for k, c in enumerate(CENAS):
        x = ler_audio(c); n = len(x); fl = int(L / FPS * SR)
        g = np.ones(n, np.float32)
        if k > 0: g[:fl] = np.linspace(0, 1, fl)
        if k < len(CENAS) - 1: g[-fl:] = np.minimum(g[-fl:], np.linspace(1, 0, fl))
        i0 = int(inicio[k] / FPS * SR); aud[i0:i0 + n] += x * g
    for k in range(len(CENAS) - 1):
        if TRANS[k] == "corte": continue
        wsh = whoosh(seed=k); meio = (inicio[k + 1] + L / 2) / FPS
        i0 = int((meio - 0.22) * SR); aud[i0:i0 + len(wsh)] += wsh * 0.5
    aud = aud[:int(total / FPS * SR)]
    aud.tofile("aud.f32")
    # ---- vídeo ----
    stills = "--stills" in sys.argv
    wr = None if stills else escritor("video_mudo.mov")
    rds = [None] * len(CENAS)
    def ler(k):
        if rds[k] is None: rds[k] = leitor(CENAS[k])
        return np.frombuffer(rds[k].stdout.read(W * H * 6), np.uint16).reshape(H, W, 3).astype(np.float32) / 65535
    cont = [0] * len(CENAS)
    for g in range(total):
        k = max(j for j in range(len(CENAS)) if inicio[j] <= g)
        loc = g - inicio[k]
        if k < len(CENAS) - 1 and g >= inicio[k + 1]:
            pass
        # quadro dentro de uma sobreposição?
        sob = None
        for j in range(len(CENAS) - 1):
            if inicio[j + 1] <= g < inicio[j + 1] + L: sob = j
        if sob is not None:
            a = ler(sob); b = ler(sob + 1)
            p = (g - inicio[sob + 1] + 0.5) / L
            out = transicao(a, b, p, TRANS[sob])
        else:
            out = ler(k)
        if wr: wr.stdin.write((np.clip(out, 0, 1) * 65535).astype(np.uint16).tobytes())
        elif sob is not None and (g - inicio[sob + 1]) in (2, 4, 6):
            still(out, f"f/t{sob}_{g - inicio[sob + 1]}.png")
        if g % 60 == 0: print(g, "/", total, flush=True)
    for r in rds:
        if r: r.kill()
    if wr: wr.stdin.close(); wr.wait()
    if not stills:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "video_mudo.mov", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "aud.f32",
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "alimiter=limit=0.95", "-c:a", "aac", "-b:a", "192k", "-shortest", saida + ".mov"], check=True)
        X = "colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc:log-level=error"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", saida + ".mov", "-c:v", "libx265", "-crf", "22", "-preset", "medium", "-tag:v", "hvc1",
                        "-pix_fmt", "yuv420p10le", "-x265-params", X, "-color_primaries", "bt2020", "-color_trc", "arib-std-b67",
                        "-colorspace", "bt2020nc", "-c:a", "copy", "-movflags", "+faststart", saida + "-celular.mp4"], check=True)
        for p in ("video_mudo.mov", "aud.f32"): os.remove(p)
        print("pronto:", saida + ".mov", "e", saida + "-celular.mp4", f"({total / FPS:.1f} s)")
