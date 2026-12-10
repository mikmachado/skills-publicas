"""Efeitos contados: 7 efeitos de edição contados na tela, um por frase, presos às palavras da fala.

  python3 -I sete.py PASTA prep            corta os trechos (1.2x), recorta a pessoa e transcreve
  python3 -I sete.py PASTA palavras        mostra as palavras de cada trecho com o tempo
  python3 -I sete.py PASTA ver 0:1.2 f:1.0 3:1.5 ...   prévias em PASTA/ver (trecho:segundo; f = congelado)
  python3 -I sete.py PASTA render          vídeo mudo em PASTA/cache/video.mov

PASTA tem um projeto.json (veja exemplos/). Tudo é composto direto no sinal do vídeo (HDR do iPhone continua HDR).
"""
import sys, os, json, math, subprocess, glob
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
SK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SK)
import cor
from cor import srgb_to_sinal

W, H, FPS = 1080, 1920, 30
PASTA = os.path.abspath(os.environ.get("SETE_PASTA") or sys.argv[1])
AQUI = os.path.join(PASTA, "cache")
PADRAO = {
    "takes": ".", "vel": 1.2, "acento": [226, 30, 44],
    "etiquetas": ["SEM TÍTULO", "SEM NADA", "SEM LEGENDA"],
    "titulo": "EDITADO",
    "textos": {"l1": "o vídeo que você", "pula": "PULA", "l2": "e o que você", "assiste": "ASSISTE", "ate": "ATÉ O FINAL",
               "efeitos": "EFEITOS", "ja_viu": "VOCÊ JÁ VIU 2", "antes": "ANTES", "depois": "DEPOIS", "contador": "EFEITOS"},
    "palavra_zoom": "CERTA", "texto_atras": "ATRÁS DE VOCÊ", "posts": "posts",
    "objeto": {"nome": "SUA CANECA", "cor": "verde"},
    "cta": {"chamada": "COMENTA", "palavra": "EFEITOS", "linha": "e pegue o guia dessa edição"},
    "cenario": "",
    "nomes": ["CONGELAR + ETIQUETAS", "ANTES / DEPOIS", "ZOOM DIGITAL", "TEXTO ATRÁS", "POSTS EM ÓRBITA", "ETIQUETA QUE SEGUE", "BALÃO DE COMENTÁRIO"],
    "marcas": {
        "1": {"divisor_de": "@passar", "divisor_ate": "@né"},
        "2": {"titulo_sai": "@diferença", "l1": "@vídeo", "pula": "@pula", "troca": "@e", "l2": "@você#2", "assiste": "@assiste",
              "ate": "@até", "sao": "@são", "sete": "@sete", "efeitos": "@efeitos"},
        "3": {"um": "@já", "dois": "@viu", "frase": "@dois"},
        "4": {"conta": "@três", "zoom1": "@zoom", "zoom2": "@certa"},
        "5": {"conta": "@quatro", "faixa": "@texto"},
        "6": {"conta": "@cinco", "orbita": "@posts"},
        "7": {"conta": "@seis", "etiqueta": "@etiqueta"},
        "8": {"conta": "@sete", "balao": "@comentar"},
    },
}
def _junta(a, b):
    o = dict(a)
    for k, v in b.items(): o[k] = _junta(a[k], v) if isinstance(v, dict) and isinstance(a.get(k), dict) else v
    return o
CFG = _junta(PADRAO, json.load(open(os.path.join(PASTA, "projeto.json"))))
assert len(CFG["trechos"]) == 9, "projeto.json precisa de 9 trechos (veja o roteiro no SKILL.md)"
VEL = float(CFG["vel"]); CORTE = [(t["arquivo"], float(t["de"]), float(t["ate"])) for t in CFG["trechos"]]
VERMELHO = tuple(int(v) for v in CFG["acento"])
TINTA = (18, 18, 20)
_meta = os.path.join(AQUI, "meta.json")
cor.HDR = json.load(open(_meta))["hdr"] if os.path.exists(_meta) else True
MATRIZ = "bt2020" if cor.HDR else "bt709"
ETIQ_COR = ["-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc"] if cor.HDR else ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
def caminho(p): return p if os.path.isabs(p) else os.path.join(PASTA, p)
def take(i): return os.path.join(caminho(CFG["takes"]), CORTE[i][0])
def raiz(nome): return os.path.splitext(os.path.basename(nome))[0]

# ---------------------------------------------------------------- tempo
def palavras(i):
    tk, a, b = CORTE[i]; out = []
    for s in json.load(open(os.path.join(AQUI, "trans", raiz(tk) + ".json"))):
        for w in s["w"]:
            if w["s"] >= a - 0.05 and w["e"] <= b + 0.05:
                out.append(((w["s"] - a) / VEL, (w["e"] - a) / VEL, w["w"].strip().lower().strip(".,!?…")))
    return out
def em(i, p, n=1, fim=False):
    c = 0
    for t0, t1, w in palavras(i):
        if w == p.lower():
            c += 1
            if c == n: return t1 if fim else t0
    raise SystemExit(f"A palavra '{p}' (#{n}) não está no trecho {i}. Palavras do trecho: {[w for _, _, w in palavras(i)]}. Ajuste \"marcas\" no projeto.json.")
def mk(i, nome, fim=False):
    """tempo (s do trecho, já em 1.2x) de uma marca: "@palavra", "@palavra#2" ou um número de segundos"""
    v = CFG["marcas"][str(i)][nome]
    if isinstance(v, (int, float)): return float(v)
    p, _, n = v.lstrip("@").partition("#"); return em(i, p, int(n or 1), fim)

def n_src(i):
    tk, a, b = CORTE[i]
    n = int(round((b - a) / VEL * FPS)) - 1
    return min(n, len(os.listdir(os.path.join(AQUI, "quadros", f"{i:02d}"))))
def rampa(i):
    """(de, até, velocidade) do trecho: a parte sem fala toca mais rápido. No trecho 7 é automático (depois da última palavra)."""
    r = CFG["trechos"][i].get("rampa")
    if r: return tuple(r)
    if i == 7 and palavras(7): return (palavras(7)[-1][1] + 0.3, 99.0, 1.6)
    return None
_mapa = {}
def mapa(i):
    """quadro de saída -> quadro do trecho"""
    if i not in _mapa:
        n = n_src(i)
        if rampa(i):
            a, b, v = rampa(i); a = min(a, n / FPS); ks = list(range(int(a * FPS))); x = a * FPS
            while x < min(b * FPS, n - 1): ks.append(int(round(x))); x += v
            _mapa[i] = ks
        else: _mapa[i] = list(range(n))
    return _mapa[i]
def n_quadros(i): return len(mapa(i))
CONG = 1.75                              # congelado depois do trecho 0 (s)
N_CONG = int(CONG * FPS)

def clamp(x, a=0.0, b=1.0): return min(max(x, a), b)
def suave(x): x = clamp(x); return x * x * (3 - 2 * x)
def sai(x): x = clamp(x); return 1 - (1 - x) ** 3
def entra(x): x = clamp(x); return x ** 3
def mola(x, c=1.7):
    x = clamp(x); return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2
def pop(t, t0, d=0.3): return mola((t - t0) / d) if t >= t0 else 0.0

# ---------------------------------------------------------------- E/S
def ler_hdr(i):
    p = os.path.join(AQUI, "seg", f"{i:02d}.mov")
    rd = subprocess.Popen(["ffmpeg", "-v", "error", "-i", p, "-vf", f"scale=1080:1920:in_range=tv:in_color_matrix={MATRIZ}",
                           "-f", "rawvideo", "-pix_fmt", "rgb48le", "-"], stdout=subprocess.PIPE)
    while True:
        raw = rd.stdout.read(W * H * 6)
        if len(raw) < W * H * 6: break
        yield np.frombuffer(raw, np.uint16).reshape(H, W, 3).astype(np.float32) / 65535
    rd.wait()
def ler_quadro(i, k):
    p = os.path.join(AQUI, "seg", f"{i:02d}.mov")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{k / FPS:.4f}", "-i", p, "-frames:v", "1", "-vf",
                          f"scale=1080:1920:in_range=tv:in_color_matrix={MATRIZ}", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint16).reshape(H, W, 3).astype(np.float32) / 65535
def escritor(path):
    return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "-", "-vf", f"scale=out_range=tv:out_color_matrix={MATRIZ}",
        "-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le"] + ETIQ_COR + [path], stdin=subprocess.PIPE)
def salvar_sdr(fr, path):
    """prévia SDR aproximada (HLG -> linear -> 709), só para conferir"""
    if not cor.HDR:
        Image.fromarray((np.clip(fr, 0, 1) * 255).astype(np.uint8)).resize((540, 960), Image.LANCZOS).save(path, quality=88); return
    a_, b_, c_ = 0.17883277, 0.28466892, 0.55991073
    e = np.clip(fr, 0, 1)
    lin = np.where(e <= 0.5, e * e / 3, (np.exp((e - c_) / a_) + b_) / 12)
    M = np.linalg.inv(np.float32([[0.6274, 0.3293, 0.0433], [0.0691, 0.9195, 0.0114], [0.0164, 0.0880, 0.8956]]))
    lin = np.clip(lin @ M.T, 0, None) * 3.6
    lin = lin / (1 + lin * 0.42)
    out = np.clip(lin, 0, 1) ** (1 / 2.2)
    Image.fromarray((out * 255).astype(np.uint8)).resize((540, 960), Image.LANCZOS).save(path, quality=88)
def mascara(i, k, blur=1.2):
    p = os.path.join(AQUI, "mask", f"{i:02d}", f"{k + 1:05d}.png")
    if not os.path.exists(p): return np.zeros((H, W), np.float32)
    m = cv2.imread(p, 0)
    if m.shape != (H, W): m = cv2.resize(m, (W, H))
    m = m.astype(np.float32) / 255
    return cv2.GaussianBlur(m, (0, 0), blur) if blur else m

# ---------------------------------------------------------------- onde a pessoa está (por trecho)
_geo = {}
def geo(i):
    """topo da cabeça (yt), centro (cx) e escala (e = largura da cabeça / 245 px) tirados do recorte; "geo" no trecho corrige"""
    if i not in _geo:
        fs = sorted(glob.glob(os.path.join(AQUI, "mask", f"{i:02d}", "*.png"))); g = {"yt": 590.0, "cx": 540.0, "e": 1.0}
        if fs:
            m = cv2.resize(cv2.imread(fs[len(fs) // 3], 0), (W, H)) > 128
            ys = np.where(m.sum(1) > 40)[0]
            if len(ys):
                yt = int(ys[0]); xs = np.where(m[yt:yt + 120].any(0))[0]
                g = {"yt": float(yt), "cx": float(xs.mean()), "e": float(np.clip((xs.max() - xs.min()) / 245, 0.6, 1.6))}
        g.update(CFG["trechos"][i].get("geo", {}))
        g["rosto"] = (g["cx"], g["yt"] + 170 * g["e"]); g["ty"] = min(g["yt"] + 745 * g["e"], 1500.0)
        _geo[i] = g
    return _geo[i]

# ---------------------------------------------------------------- desenho
_fc = {}
def fonte(path, tam, idx=0):
    k = (path, int(tam), idx)
    if k not in _fc: _fc[k] = ImageFont.truetype(path, int(tam), index=idx)
    return _fc[k]
AVC = "/System/Library/Fonts/Avenir Next Condensed.ttc"   # 5 Heavy, 2 DemiBold
AVN = "/System/Library/Fonts/Avenir Next.ttc"             # 8 Heavy, 0 Bold, 5 Medium
IMPACT = "/System/Library/Fonts/Supplemental/Impact.ttf"
def impact(t): return fonte(IMPACT, t)
def heavyc(t): return fonte(AVC, t, 5)
def demic(t): return fonte(AVC, t, 2)
def heavy(t): return fonte(AVN, t, 8)
def bold(t): return fonte(AVN, t, 0)
def medium(t): return fonte(AVN, t, 5)

def rgba(im): return np.asarray(im.convert("RGBA"), np.float32) / 255
def sombra(im, raio=14, desloc=(0, 10), opac=0.4):
    pad = raio * 2 + max(abs(desloc[0]), abs(desloc[1])); w, h = im.size
    out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    a = im.split()[3].point(lambda v: int(v * opac))
    sh = Image.new("RGBA", im.size, (10, 8, 8, 255)); sh.putalpha(a)
    lay = Image.new("RGBA", out.size, (0, 0, 0, 0)); lay.paste(sh, (pad + desloc[0], pad + desloc[1]), sh)
    out = Image.alpha_composite(out, lay.filter(ImageFilter.GaussianBlur(raio))); out.paste(im, (pad, pad), im)
    return out
_tc = {}
def texto(txt, f, cor=(255, 255, 255), contorno=0, cor_contorno=TINTA, sombra_=True, esp=0):
    k = (txt, f.path, f.size, cor, contorno, cor_contorno, sombra_, esp)
    if k in _tc: return _tc[k]
    d = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    if esp:
        ws = [d.textlength(ch, font=f) for ch in txt]; tw = int(sum(ws) + esp * (len(txt) - 1))
    else: tw = int(d.textlength(txt, font=f))
    asc, desc = f.getmetrics(); pad = contorno + 6
    im = Image.new("RGBA", (tw + 2 * pad, asc + desc + 2 * pad), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if esp:
        x = pad
        for ch, w_ in zip(txt, ws):
            d.text((x, pad), ch, font=f, fill=cor + (255,), stroke_width=contorno, stroke_fill=cor_contorno + (255,)); x += w_ + esp
    else:
        d.text((pad, pad), txt, font=f, fill=cor + (255,), stroke_width=contorno, stroke_fill=cor_contorno + (255,))
    if sombra_: im = sombra(im, 10, (0, 6), 0.45)
    _tc[k] = rgba(im); return _tc[k]
def pilula(txt, tam=44, fundo=(255, 255, 255), tinta=TINTA, f=None, padx=0.62, pady=0.34, ponto=None):
    k = ("pil", txt, tam, fundo, tinta, ponto)
    if k in _tc: return _tc[k]
    f = f or heavy(tam); d = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    tw = int(d.textlength(txt, font=f)); asc, desc = f.getmetrics()
    px, py = int(tam * padx), int(tam * pady); extra = int(tam * 0.75) if ponto else 0
    w, h = tw + 2 * px + extra, asc + desc + 2 * py
    im = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), radius=h, fill=fundo + (255,))
    im = im.resize((w, h), Image.LANCZOS); d = ImageDraw.Draw(im)
    if ponto: d.ellipse((px - 4, h / 2 - tam * 0.22, px - 4 + tam * 0.44, h / 2 + tam * 0.22), fill=ponto + (255,))
    d.text((px + extra, py), txt, font=f, fill=tinta + (255,))
    _tc[k] = rgba(sombra(im, 12, (0, 8), 0.35)); return _tc[k]

def colar(out, A, cx, cy, escala=1.0, giro=0.0, alfa=1.0, atras=None, sx=1.0, pronto=False, ganho=1.0):
    """A: RGBA float (sRGB, ou sinal HLG se pronto=True). Centro (cx, cy). sx = aperto horizontal. atras = máscara da pessoa."""
    if alfa <= 0.003 or escala <= 0.01 or sx <= 0.01: return
    h, w = A.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), giro, escala)
    if sx != 1.0:
        S = np.array([[sx, 0, (1 - sx) * w / 2], [0, 1, 0], [0, 0, 1]], np.float64)
        M = (np.vstack([M, [0, 0, 1]]) @ S)[:2]
    M[0, 2] += cx - w / 2; M[1, 2] += cy - h / 2
    cs = np.array([[0, 0, 1], [w, 0, 1], [w, h, 1], [0, h, 1]], np.float32) @ M.T
    X0, Y0 = np.floor(cs.min(0)).astype(int) - 2; X1, Y1 = np.ceil(cs.max(0)).astype(int) + 2
    X0, Y0, X1, Y1 = max(X0, 0), max(Y0, 0), min(X1, W), min(Y1, H)
    if X1 <= X0 or Y1 <= Y0: return
    M2 = M.copy(); M2[0, 2] -= X0; M2[1, 2] -= Y0
    R = cv2.warpAffine(A, M2, (X1 - X0, Y1 - Y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    a = R[..., 3:4] * alfa
    if atras is not None: a = a * (1 - atras[Y0:Y1, X0:X1, None])
    cor = R[..., :3] if pronto else srgb_to_sinal(R[..., :3], ganho)
    out[Y0:Y1, X0:X1] = out[Y0:Y1, X0:X1] * (1 - a) + cor * a

def linha(out, p0, p1, cor=(255, 255, 255), esp=4, alfa=1.0, ponto=10):
    """linha-guia fina com bolinha na ponta p0"""
    if alfa <= 0.01: return
    x0, y0 = int(min(p0[0], p1[0])) - 30, int(min(p0[1], p1[1])) - 30
    x1, y1 = int(max(p0[0], p1[0])) + 30, int(max(p0[1], p1[1])) + 30
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    if x1 <= x0 or y1 <= y0: return
    im = Image.new("RGBA", ((x1 - x0) * 2, (y1 - y0) * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    q0 = ((p0[0] - x0) * 2, (p0[1] - y0) * 2); q1 = ((p1[0] - x0) * 2, (p1[1] - y0) * 2)
    d.line([q0, q1], fill=(20, 20, 20, 110), width=(esp + 4) * 2)
    d.line([q0, q1], fill=cor + (255,), width=esp * 2)
    if ponto:
        d.ellipse((q0[0] - ponto * 2 - 6, q0[1] - ponto * 2 - 6, q0[0] + ponto * 2 + 6, q0[1] + ponto * 2 + 6), fill=(20, 20, 20, 110))
        d.ellipse((q0[0] - ponto * 2, q0[1] - ponto * 2, q0[0] + ponto * 2, q0[1] + ponto * 2), fill=cor + (255,))
    A = rgba(im.resize((x1 - x0, y1 - y0), Image.LANCZOS)); a = A[..., 3:4] * alfa
    out[y0:y1, x0:x1] = out[y0:y1, x0:x1] * (1 - a) + srgb_to_sinal(A[..., :3]) * a

# ---------------------------------------------------------------- cor
LUMA = np.float32([0.2627, 0.6780, 0.0593])
_vin = None
def tratar(fr, f=1.0):
    """o 'depois': mais contraste e cor, leve vinheta"""
    global _vin
    if _vin is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H * 0.45) / (H * 0.75)) ** 2)
        _vin = (1 - 0.16 * np.clip(r - 0.35, 0, 1) ** 1.5)[..., None]
    y = (fr @ LUMA)[..., None]
    o = y + (fr - y) * (1 + 0.22 * f)
    o = (o - 0.46) * (1 + 0.10 * f) + 0.46
    o = np.clip(o * (1 - (1 - _vin) * f), 0, 1)
    if CEN and M_AT["m"] is not None: o = cenario_luz(o, M_AT["m"]) if CEN == "luz" else cenario_placa(o, M_AT["m"], CEN)
    return o

# ---------------------------------------------------------------- cenário (parede pintada)
CEN = CFG["cenario"] or ""           # "" = parede real | "luz" = relumina a parede | caminho de uma imagem 9:16 da parede nova
M_AT = {"m": None}                    # máscara do quadro atual (posta pelo laço principal)
def _cs(rgb): return srgb_to_sinal(np.float32(rgb).reshape(1, 1, 3) / 255)[0, 0]
# ---------------------------------------------------------------- cenário por LUZ (não troca a parede: relumina)
_luz = {}
def cenario_luz(fr, m):
    """A parede real continua lá (textura, sombras, objetos na mão). Só muda a luz: a parede ganha um tom sálvia
    mais fechado e dois pontos de luz quente atrás dela. O que é 'parede' sai da cor (creme claro), não só do recorte,
    então caneca, dedos e cabelo não somem."""
    if not _luz:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        g = np.zeros((H, W), np.float32)
        for cx, cy, rx, ry in ((150, 800, 330, 520), (930, 800, 330, 520)):
            g = np.maximum(g, np.exp(-(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)))
        nuc = np.zeros((H, W), np.float32)                                  # miolo mais forte de cada ponto
        for cx, cy in ((150, 800), (930, 800)):
            nuc = np.maximum(nuc, np.exp(-(((xx - cx) / 120) ** 2 + ((yy - cy) / 190) ** 2)))
        creme = _cs((238, 230, 212))
        _luz["g"] = g[..., None]; _luz["n"] = nuc[..., None]
        _luz["escuro"] = _cs((104, 132, 112)) / creme                       # sálvia fechado (fora da luz)
        _luz["claro"] = _cs((255, 232, 190)) / creme                        # luz quente
    s = 8
    f8 = cv2.resize(fr, (W // s, H // s), interpolation=cv2.INTER_AREA); m8 = cv2.resize(m, (W // s, H // s), interpolation=cv2.INTER_AREA)
    w8 = cv2.erode(np.clip(1 - m8 * 1.6, 0, 1), np.ones((5, 5), np.uint8))
    den = np.maximum(cv2.GaussianBlur(w8, (0, 0), 9), 1e-3)
    ref = cv2.resize(cv2.GaussianBlur(f8 * w8[..., None], (0, 0), 9) / den[..., None], (W, H), interpolation=cv2.INTER_CUBIC)  # cor da parede ali
    lr = np.maximum(ref @ LUMA, 1e-3); l = fr @ LUMA
    cro = np.abs(fr / np.maximum(l, 1e-3)[..., None] - ref / lr[..., None]).max(-1)       # diferença de cor (sem brilho)
    k = np.clip((l / lr - 0.62) / 0.18, 0, 1) * np.clip((0.085 - cro) / 0.04, 0, 1)        # 1 = parede
    dentro = cv2.erode(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41)))         # miolo da pessoa: nunca é parede
    k = k * (1 - dentro)
    fora = 1 - cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (61, 61)))      # longe dela: sempre parede/fundo
    w = np.maximum(k, fora * np.clip((l / lr - 0.45) / 0.2, 0, 1))
    w = cv2.GaussianBlur(w, (0, 0), 1.4)[..., None]
    tinta = _luz["escuro"] * (1 - _luz["g"]) + _luz["claro"] * _luz["g"]
    lit = fr * tinta * (1 + 0.10 * _luz["n"])
    return np.clip(fr * (1 - w) + lit * w, 0, 1)

# ---------------------------------------------------------------- cenário por PLACA (imagem da parede nova, ex.: gerada no Gemini)
_pl = {}
def cenario_placa(fr, m, nome):
    """troca a parede pela imagem do projeto ("cenario"); 'parede' decidida pela cor (como no cenario_luz) e a sombra real dela é mantida"""
    if nome not in _pl:
        im = cv2.imread(caminho(nome))
        if im is None: raise SystemExit(f"Não achei a imagem do cenário: {caminho(nome)}")
        im = im[..., ::-1].astype(np.float32) / 255; h_, w_ = im.shape[:2]
        if w_ / h_ > W / H: nw = int(h_ * W / H); im = im[:, (w_ - nw) // 2:(w_ - nw) // 2 + nw]
        else: nh = int(w_ * H / W); im = im[(h_ - nh) // 2:(h_ - nh) // 2 + nh]
        _pl[nome] = srgb_to_sinal(cv2.resize(im, (W, H)))
    s = 8
    f8 = cv2.resize(fr, (W // s, H // s), interpolation=cv2.INTER_AREA); m8 = cv2.resize(m, (W // s, H // s), interpolation=cv2.INTER_AREA)
    w8 = cv2.erode(np.clip(1 - m8 * 1.6, 0, 1), np.ones((5, 5), np.uint8))
    den = np.maximum(cv2.GaussianBlur(w8, (0, 0), 9), 1e-3)
    ref = cv2.resize(cv2.GaussianBlur(f8 * w8[..., None], (0, 0), 9) / den[..., None], (W, H), interpolation=cv2.INTER_CUBIC)
    lr = np.maximum(ref @ LUMA, 1e-3); l = fr @ LUMA
    cro = np.abs(fr / np.maximum(l, 1e-3)[..., None] - ref / lr[..., None]).max(-1)
    k = np.clip((l / lr - 0.62) / 0.18, 0, 1) * np.clip((0.085 - cro) / 0.04, 0, 1)
    dentro = cv2.erode(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41)))
    k = k * (1 - dentro)
    fora = 1 - cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (61, 61)))
    w = np.maximum(k, fora)
    # objetos na mão (caneca etc.): tudo que é escuro ou colorido fora do recorte, em bloco grande, fica na frente inteiro
    h2 = cv2.resize(((l / lr < 0.62) | (cro > 0.11)).astype(np.uint8) * (m < 0.5).astype(np.uint8), (W // 2, H // 2), interpolation=cv2.INTER_NEAREST)
    h2 = cv2.morphologyEx(h2, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    h2 = cv2.morphologyEx(h2, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31)))
    nn, lab, st, _ = cv2.connectedComponentsWithStats(h2)
    obj = np.zeros_like(h2)
    for j in range(1, nn):
        if st[j, cv2.CC_STAT_AREA] > 450 and st[j, cv2.CC_STAT_WIDTH] > 18 and st[j, cv2.CC_STAT_HEIGHT] > 18 and st[j, cv2.CC_STAT_LEFT] > 12:
            obj[lab == j] = 1
    obj = cv2.resize(cv2.dilate(obj, np.ones((3, 3), np.uint8)).astype(np.float32), (W, H))
    w = cv2.GaussianBlur(w * (1 - obj), (0, 0), 1.4)[..., None]
    sombra_real = np.clip(cv2.GaussianBlur(l / lr, (0, 0), 3), 0.72, 1.0)[..., None]     # a sombra dela na parede real passa p/ a nova
    return np.clip(fr * (1 - w) + _pl[nome] * sombra_real * w, 0, 1)

# ---------------------------------------------------------------- contador
NOMES = [""] + list(CFG["nomes"])
CONT_Y = 292
def _contador_img(n):
    k = ("cont", n)
    if k in _tc: return _tc[k]
    w, h = 470, 118
    im = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), radius=h, fill=(16, 16, 18, 255))
    im = im.resize((w, h), Image.LANCZOS); d = ImageDraw.Draw(im)
    d.text((40, 20), CFG["textos"]["contador"], font=heavy(30), fill=(170, 170, 176, 255))
    for j in range(7):  # bolinhas
        x = 42 + j * 23; c = VERMELHO + (255,) if j < n else (70, 70, 76, 255)
        d.ellipse((x, 70, x + 15, 85), fill=c)
    f = heavyc(92); s = str(n); tw = d.textlength(s, font=f)
    d.text((300 - tw, 2), s, font=f, fill=(255, 255, 255, 255))
    d.text((306, 26), "/7", font=heavyc(64), fill=(150, 150, 156, 255))
    _tc[k] = rgba(sombra(im, 16, (0, 10), 0.4)); return _tc[k]
def contador(fr, n, dt, alfa=1.0, nome=True, y=CONT_Y, escala=1.0):
    """dt = s desde que o número mudou (dá o pulinho)"""
    if alfa <= 0.01: return
    e = escala * (1 + 0.16 * math.exp(-dt * 9) * math.cos(dt * 22)) if dt >= 0 else escala
    colar(fr, _contador_img(n), W / 2, y, e, 0, alfa)
    if nome and n > 0 and NOMES[n]:
        p = pop(dt, 0.08, 0.32)
        colar(fr, pilula(NOMES[n], 34, VERMELHO, (255, 255, 255)), W / 2, y + 104, 0.6 + 0.4 * p, 0, alfa * clamp(dt / 0.12))

EV = []   # eventos de som (tempo global)
def ev(T, tipo, **kw): EV.append({"t": round(T, 3), "tipo": tipo, **kw})

# ================================================================= CENAS
# ---- 0: "Pare, olhe bem esse vídeo." (cru) + congelado com etiquetas
_etq = None
def etq():
    """texto, âncora (x, y), centro da pílula, tempo no congelado; posições saem de onde a pessoa está"""
    global _etq
    if _etq is None:
        g = geo(0); e, cx, yt = g["e"], g["cx"], g["yt"]; lim = lambda x: float(np.clip(x, 210, W - 210))
        pos = [((cx + 70 * e, yt - 135 * e), (lim(cx - 170 * e), max(yt - 240 * e, 250)), 0.22),
               ((max(cx - 255 * e, 120), yt + 400 * e), (lim(cx - 265 * e), yt + 250 * e), 0.56),
               ((cx + 75 * e, yt + 740 * e), (lim(cx - 140 * e), min(yt + 865 * e, 1560)), 0.90)]
        _etq = [(t, a, c, t0) for t, (a, c, t0) in zip(CFG["etiquetas"], pos)]
    return _etq
def cena0(fr, k, t, m): return fr
def congelado(fr0, m0, tc):
    fr = fr0.copy()
    z = 1 + 0.035 * sai(tc / CONG)                                        # empurrãozinho
    M = cv2.getRotationMatrix2D((W / 2, 900), 0, z)
    fr = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    m = cv2.warpAffine(m0, M, (W, H))
    esc = 0.22 * suave(tc / 0.25)                                         # fundo escurece um pouco
    y = (fr @ LUMA)[..., None]
    fundo = (y + (fr - y) * (1 - 0.7 * suave(tc / 0.25))) * (1 - esc)     # e perde cor
    fr = fundo * (1 - m[..., None]) + fr * m[..., None]
    # contorno branco em volta dela
    d = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19)))
    anel = np.clip(cv2.GaussianBlur(d, (0, 0), 1.5) - m, 0, 1)[..., None] * suave((tc - 0.05) / 0.2)
    fr = fr * (1 - anel) + 0.86 * anel
    for txt, anc, ctr, t0 in etq():
        p = sai((tc - t0) / 0.22)
        if p <= 0: continue
        ax, ay = M @ np.array([anc[0], anc[1], 1.0])
        px, py = ax + (ctr[0] - ax) * p, ay + (ctr[1] - ay) * p
        linha(fr, (ax, ay), (px, py), alfa=clamp((tc - t0) / 0.08))
        colar(fr, pilula(txt, 50), ctr[0], ctr[1], pop(tc, t0 + 0.1, 0.3), -3 if ctr[0] < 540 else 3)
    fl = math.exp(-tc * 16)                                               # flash do congelar
    return np.clip(fr + fl * 0.5, 0, 1)

# ---- 1: "Você ia passar direto, né?" + divisor antes/depois
TITULO = CFG["titulo"]
_tit = None
def titulo_img():
    global _tit
    if _tit is None:
        f = impact(420); d = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
        bb = d.textbbox((0, 0), TITULO, font=f); tw, th = bb[2] - bb[0], bb[3] - bb[1]
        im = Image.new("RGBA", (tw + 40, th + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.text((20 - bb[0], 20 - bb[1]), TITULO, font=f, fill=VERMELHO + (255,))
        im = im.resize((1010, int(im.size[1] * 1010 / im.size[0] * 1.0)), Image.LANCZOS)
        _tit = rgba(sombra(im, 18, (0, 14), 0.3))
    return _tit
def com_titulo(fr, m, p=1.0, dy=0.0, alfa=1.0):
    """título gigante atrás dela; p = entrada (0..1)"""
    colar(fr, titulo_img(), W / 2, geo(1)["yt"] + 115 * geo(1)["e"] + dy + (1 - sai(p)) * 90, 0.9 + 0.1 * sai(p), 0, alfa * clamp(p * 3), atras=m)
T1_W0, T1_W1 = None, None
def cena1(fr, k, t, m):
    w0 = mk(1, "divisor_de") - 0.05; w1 = mk(1, "divisor_ate", fim=True) + 0.12
    p = suave((t - w0) / (w1 - w0)); x = int(-40 + (W + 80) * p)           # divisor anda da esquerda p/ a direita
    if p <= 0: return fr
    dep = tratar(fr); com_titulo(dep, m, clamp((t - w0) / 0.5))
    if x >= W: return dep
    out = fr.copy(); out[:, :max(x, 0)] = dep[:, :max(x, 0)]
    if 0 < x < W:
        a, b = max(x - 4, 0), min(x + 4, W); out[:, a:b] = 0.92
        g = np.clip(1 - np.abs(np.arange(W) - x) / 46, 0, 1)[None, :, None] * 0.16; out = np.clip(out + g, 0, 1)
        im = Image.new("RGBA", (120, 120), (0, 0, 0, 0)); d = ImageDraw.Draw(im)     # puxador
        d.ellipse((6, 6, 114, 114), fill=(255, 255, 255, 255))
        d.polygon([(46, 60), (58, 44), (58, 76)], fill=TINTA + (255,)); d.polygon([(74, 60), (62, 44), (62, 76)], fill=TINTA + (255,))
        colar(out, rgba(sombra(im, 10, (0, 6), 0.4)), x, 1180, 1.0)
        af = clamp((t - w0) / 0.15) * clamp((w1 - t) / 0.15)
        if x > 250: colar(out, pilula(CFG["textos"]["depois"], 40, VERMELHO, (255, 255, 255)), x - 130, 300, 1, 0, af * clamp((x - 250) / 80))
        if x < W - 250: colar(out, pilula(CFG["textos"]["antes"], 40), x + 122, 300, 1, 0, af * clamp((W - 250 - x) / 80))
    return out

# ---- 2: "A diferença entre o vídeo que você pula e que você assiste até o final são sete efeitos."
def bloco(fr, itens, t, y, gap=14):
    """itens: [(img RGBA, t0)] numa linha centrada; cada um entra com pulinho"""
    ws = [im.shape[1] - 40 for im, _ in itens]; tot = sum(ws) + gap * (len(itens) - 1); x = W / 2 - tot / 2
    for (im, t0), w_ in zip(itens, ws):
        p = pop(t, t0, 0.24)
        if p > 0: colar(fr, im, x + w_ / 2, y + (1 - min(p, 1)) * 26, 0.7 + 0.3 * p, 0, clamp((t - t0) / 0.08))
        x += w_ + gap
def cena2(fr, k, t, m):
    fr = tratar(fr); TY = geo(2)["ty"]; X = CFG["textos"]
    sai_t = mk(2, "titulo_sai")
    com_titulo(fr, m, 1.0, dy=-entra((t - sai_t) / 0.35) * 900)            # o título sobe e some
    B = lambda s, tam=74, cor=(255, 255, 255): texto(s, heavy(tam), cor, 5)
    # batida 1: o vídeo que você PULA  (some para cima, como rolar o feed)
    t_p = mk(2, "pula"); t_e = mk(2, "troca") - 0.02
    if t < t_e + 0.3:
        dy = -entra((t - t_e) / 0.28) * 1500
        bloco(fr, [(B(X["l1"], 60), mk(2, "l1"))], t, TY - 92 + dy)
        p = pop(t, t_p, 0.26)
        if p > 0:
            colar(fr, texto(X["pula"], heavyc(250), (255, 255, 255), 6), W / 2, TY + 62 + dy, 0.6 + 0.4 * p, -4, clamp((t - t_p) / 0.08))
    # batida 2: você ASSISTE ATÉ O FINAL + barrinha enchendo
    t_a = mk(2, "assiste"); t_s = mk(2, "sao") - 0.04
    if t >= mk(2, "l2") - 0.02 and t < t_s + 0.25:
        a = 1 - clamp((t - t_s) / 0.2)
        if a > 0:
            fr2 = fr.copy()
            bloco(fr2, [(B(X["l2"], 60), mk(2, "l2"))], t, TY - 100)
            bloco(fr2, [(B(X["assiste"], 104), t_a)], t, TY - 10)
            bloco(fr2, [(B(X["ate"], 80, (255, 214, 64)), mk(2, "ate"))], t, TY + 100)
            pb = clamp((t - t_a) / (t_s - t_a))                             # barra de progresso
            if t >= t_a:
                im = Image.new("RGBA", (560, 26), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
                d.rounded_rectangle((0, 0, 559, 25), radius=13, fill=(255, 255, 255, 90))
                d.rounded_rectangle((0, 0, max(26, int(559 * pb)), 25), radius=13, fill=(255, 214, 64, 255))
                colar(fr2, rgba(im), W / 2, TY + 180, 1, 0, clamp((t - t_a) / 0.15))
            fr = fr * (1 - a) + fr2 * a
    # batida 3: 7 EFEITOS
    t7 = mk(2, "sete"); tef = mk(2, "efeitos")
    if t >= mk(2, "sao"):
        p7 = pop(t, t7, 0.3)
        if p7 > 0:
            im = Image.new("RGBA", (230, 270), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
            d.rounded_rectangle((0, 0, 229, 269), radius=44, fill=VERMELHO + (255,))
            f = heavyc(270); bb = d.textbbox((0, 0), "7", font=f)
            d.text((115 - (bb[0] + bb[2]) / 2, 135 - (bb[1] + bb[3]) / 2), "7", font=f, fill=(255, 255, 255, 255))
            colar(fr, rgba(sombra(im, 16, (0, 12), 0.45)), 330, TY + 70, 0.5 + 0.5 * p7, -6, clamp((t - t7) / 0.08))
        pe = pop(t, tef, 0.28)
        if pe > 0: colar(fr, texto(X["efeitos"], heavyc(190), (255, 255, 255), 6), 650, TY + 76, 0.6 + 0.4 * pe, 0, clamp((t - tef) / 0.08))
    tc = mk(2, "efeitos", fim=True) - 0.1                                   # contador nasce
    if t >= tc: contador(fr, 0, -1, clamp((t - tc) / 0.15), nome=False, escala=pop(t, tc, 0.32))
    return fr

# ---- 3: "E você já viu dois." + mini-replay
_mini = None
def minis():
    """miniaturas reais dos 2 primeiros efeitos (do próprio vídeo), já em sinal HLG"""
    global _mini
    if _mini is None:
        kf = n_src(0) - 1
        a = congelado(ler_quadro(0, kf), mascara(0, kf), 1.5)
        k1 = int((mk(1, "divisor_de") + mk(1, "divisor_ate", fim=True)) / 2 * FPS)
        ant = M_AT["m"]; M_AT["m"] = mascara(1, k1)
        b = cena1(ler_quadro(1, k1), k1, k1 / FPS, M_AT["m"]); M_AT["m"] = ant
        ths = [cv2.resize(x, (252, 448), interpolation=cv2.INTER_AREA) for x in (a, b)]; _mini = []
        for j, th in enumerate(ths):
            w, h, bd = 252, 448, 9
            im = Image.new("RGBA", ((w + 2 * bd) * 2, (h + 2 * bd) * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
            d.rounded_rectangle((0, 0, im.size[0] - 1, im.size[1] - 1), radius=56, fill=(255, 255, 255, 255))
            im = im.resize((w + 2 * bd, h + 2 * bd), Image.LANCZOS)
            mr = Image.new("L", (w * 2, h * 2), 0); ImageDraw.Draw(mr).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), radius=40, fill=255)
            mr = np.asarray(mr.resize((w, h), Image.LANCZOS), np.float32)[..., None] / 255
            A = rgba(sombra(im, 16, (0, 12), 0.45)); pad = (A.shape[0] - (h + 2 * bd)) // 2
            A[..., :3] = srgb_to_sinal(A[..., :3])
            y0, x0 = pad + bd, pad + bd
            A[y0:y0 + h, x0:x0 + w, :3] = A[y0:y0 + h, x0:x0 + w, :3] * (1 - mr) + th * mr
            # selo com o número
            s = Image.new("RGBA", (84, 84), (0, 0, 0, 0)); d = ImageDraw.Draw(s)
            d.ellipse((2, 2, 82, 82), fill=VERMELHO + (255,), outline=(255, 255, 255, 255), width=5)
            f = heavyc(64); bb = d.textbbox((0, 0), str(j + 1), font=f)
            d.text((42 - (bb[0] + bb[2]) / 2, 42 - (bb[1] + bb[3]) / 2), str(j + 1), font=f, fill=(255, 255, 255, 255))
            _mini.append((A, rgba(sombra(s, 8, (0, 5), 0.4))))
    return _mini
def cena3(fr, k, t, m):
    fr = tratar(fr)
    TY = geo(3)["ty"]; t1 = mk(3, "um"); t2 = mk(3, "dois") + 0.06; fim = n_quadros(3) / FPS
    n = 0 if t < t1 else (1 if t < t2 else 2)
    contador(fr, n, t - (t1 if n == 1 else t2 if n == 2 else -1) if n else -1, nome=False)
    af = clamp((fim - t) / 0.2)
    for j, (tj, cx, giro) in enumerate(((t1, 178, -5), (t2, 902, 5))):
        p = pop(t, tj, 0.34)
        if p <= 0: continue
        A, selo = minis()[j]
        bal = math.sin((t - tj) * 5) * 1.2
        cy = geo(3)["yt"] + 50 * geo(3)["e"] + (1 - min(p, 1)) * 60
        colar(fr, A, cx, cy, 0.45 + 0.55 * p, giro + bal, af * clamp((t - tj) / 0.08), pronto=True)
        colar(fr, selo, cx + (-118 if j == 0 else 118), cy - 222, pop(t, tj + 0.12, 0.3), 0, af)
    td = mk(3, "frase")
    p = pop(t, td, 0.3)
    if p > 0: colar(fr, texto(CFG["textos"]["ja_viu"], heavyc(120), (255, 255, 255), 6), W / 2, TY, 0.6 + 0.4 * p, -2, af * clamp((t - td) / 0.08))
    return fr

# ---- 4: "Três. O zoom na palavra certa."
def cam_ui(fr, t, z, zlab, alfa, travado):
    """tela de câmera: cantos, REC, timecode, mira no rosto e pílula do zoom"""
    if alfa <= 0.01: return fr
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); B = (255, 255, 255, 255)
    mx, y0, y1, L = 54, 150, 1770, 74
    for (qx, qy, sx_, sy_) in ((mx, y0, 1, 1), (W - mx, y0, -1, 1), (mx, y1, 1, -1), (W - mx, y1, -1, -1)):
        d.line([(qx, qy), (qx + sx_ * L, qy)], fill=B, width=5); d.line([(qx, qy), (qx, qy + sy_ * L)], fill=B, width=5)
    if int(t * 2.5) % 2 == 0: d.ellipse((92, 278, 120, 306), fill=VERMELHO + (255,))
    d.text((132, 270), "REC", font=heavy(36), fill=B)
    tc = f"00:00:{12 + int(t):02d}:{int(t * 30) % 30:02d}"; f = medium(32)
    d.text((W - 86 - d.textlength(tc, font=f), 273), tc, font=f, fill=B)
    (cx, cy), e_ = geo(4)["rosto"], geo(4)["e"]; hw, hh = 150 * z * e_, 185 * z * e_; l2 = 38; cor = (255, 214, 10, 255) if travado else B
    for (qx, qy, sx_, sy_) in ((cx - hw, cy - hh, 1, 1), (cx + hw, cy - hh, -1, 1), (cx - hw, cy + hh, 1, -1), (cx + hw, cy + hh, -1, -1)):
        d.line([(qx, qy), (qx + sx_ * l2, qy)], fill=cor, width=5); d.line([(qx, qy), (qx, qy + sy_ * l2)], fill=cor, width=5)
    py = 1650; f = heavy(44); s_ = f"{zlab:.1f}x"; tw = d.textlength(s_, font=f)
    d.rounded_rectangle((W / 2 - tw / 2 - 34, py - 38, W / 2 + tw / 2 + 34, py + 38), radius=38, fill=(12, 12, 14, 215))
    d.text((W / 2 - tw / 2, py - 29), s_, font=f, fill=(255, 214, 10, 255) if travado else B)
    for j in range(21):
        x = W / 2 - 150 + j * 15; h_ = 20 if j % 5 == 0 else 11
        d.line([(x, py + 62), (x, py + 62 + h_)], fill=(255, 255, 255, 190), width=3)
    xm = W / 2 - 150 + (zlab - 1.0) * 300
    d.polygon([(xm - 9, py + 50), (xm + 9, py + 50), (xm, py + 61)], fill=(255, 214, 10, 255))
    sm = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sm.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(5)).point(lambda v: min(255, int(v * 1.6))))
    im = Image.alpha_composite(sm, im)
    A = rgba(im); al = A[..., 3:4] * alfa
    return fr * (1 - al) + srgb_to_sinal(A[..., :3]) * al

def cena4(fr, k, t, m):
    fr = tratar(fr)
    t3 = mk(4, "conta"); tz1 = mk(4, "zoom1") - 0.03; tz = mk(4, "zoom2") - 0.04; fim = n_quadros(4) / FPS
    volta = 1 - entra((t - (fim - 0.16)) / 0.16)
    z = 1 + (0.11 * sai((t - tz1) / 0.1) + 0.17 * sai((t - tz) / 0.12)) * volta + 0.03 * clamp((t - tz) / 0.8) * (t > tz)
    if z > 1.001:
        M = cv2.getRotationMatrix2D(geo(4)["rosto"], 0, z)
        fr = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        nb = max(clamp(1 - (t - tz) / 0.12) if t >= tz else 0, clamp(1 - (t - tz1) / 0.1) * 0.6 if tz1 <= t < tz else 0)
        if nb > 0.05: fr = cv2.blur(fr, (1, 1 + int(nb * 26)))
    zlab = 1 + (0.5 * sai((t - tz1) / 0.1) + 0.5 * sai((t - tz) / 0.12)) * volta
    fr = cam_ui(fr, t, z, zlab, suave((t - t3 - 0.1) / 0.15) * clamp((fim - 0.04 - t) / 0.12), tz + 0.1 <= t < fim - 0.16)
    contador(fr, 3 if t >= t3 else 2, t - t3 if t >= t3 else 5)
    p = pop(t, tz + 0.05, 0.26)
    if p > 0: colar(fr, texto(CFG["palavra_zoom"], heavyc(210 if len(CFG["palavra_zoom"]) <= 6 else int(1260 / len(CFG["palavra_zoom"]))), (255, 255, 255), 6), W / 2, geo(4)["ty"] + 85, 0.6 + 0.4 * p, -3, clamp((fim - 0.1 - t) / 0.1))
    return fr

# ---- 5: "Quatro. O texto passando atrás de você."
_faixa = None
def cena5(fr, k, t, m):
    global _faixa
    fr = tratar(fr)
    if _faixa is None:
        f = impact(360); s = (CFG["texto_atras"] + "  •  ") * 3
        d = ImageDraw.Draw(Image.new("RGBA", (4, 4))); bb = d.textbbox((0, 0), s, font=f)
        im = Image.new("RGBA", (bb[2] - bb[0] + 40, bb[3] - bb[1] + 40), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((20 - bb[0], 20 - bb[1]), s, font=f, fill=VERMELHO + (255,))
        A = rgba(sombra(im, 16, (0, 12), 0.28)); A[..., :3] = srgb_to_sinal(A[..., :3]); _faixa = A
    t0 = mk(5, "faixa") - 0.05; fim = n_quadros(5) / FPS
    if t >= t0:
        A = _faixa; fh, fw = A.shape[:2]
        x = W + 40 - (t - t0) * 1500                                       # corre da direita p/ a esquerda
        y0 = int(np.clip(geo(5)["rosto"][1] - fh // 2, 0, H - fh))
        xa, xb = int(max(x, 0)), int(min(x + fw, W))
        if xb > xa:
            R = A[:, xa - int(x):xb - int(x)]
            a = R[..., 3:4] * (1 - m[y0:y0 + fh, xa:xb, None]) * clamp((fim - t) / 0.15)
            fr[y0:y0 + fh, xa:xb] = fr[y0:y0 + fh, xa:xb] * (1 - a) + R[..., :3] * a
    t4 = mk(5, "conta")
    contador(fr, 4 if t >= t4 else 3, t - t4 if t >= t4 else 5)
    return fr

# ---- 6: "Cinco. Seus posts girando em sua volta."
_cards = None
def cards():
    global _cards
    if _cards is None:
        _cards = []
        p = CFG["posts"]
        arqs = [caminho(a) for a in p] if isinstance(p, list) else sorted(a for a in glob.glob(os.path.join(caminho(p), "*")) if a.lower().endswith((".jpg", ".jpeg", ".png", ".webp")))
        if len(arqs) < 3: raise SystemExit(f"Coloque pelo menos 3 imagens (capas dos seus posts) em {p}")
        arqs = (arqs * 8)[:max(8, min(len(arqs), 10))] if len(arqs) < 8 else arqs[:10]
        for arq in arqs:
            im = Image.open(arq).convert("RGB")
            w, h = im.size; alvo = 3 / 4
            if w / h > alvo: nw = int(h * alvo); im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
            else: nh = int(w / alvo); im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
            im = im.resize((300, 400), Image.LANCZOS)
            c = Image.new("RGBA", (316, 416), (255, 255, 255, 255)); c.paste(im, (8, 8))
            mk = Image.new("L", (632, 832), 0); ImageDraw.Draw(mk).rounded_rectangle((0, 0, 631, 831), radius=52, fill=255)
            c.putalpha(mk.resize((316, 416), Image.LANCZOS))
            A = rgba(sombra(c, 16, (0, 12), 0.4)); A[..., :3] = srgb_to_sinal(A[..., :3]); _cards.append(A)
    return _cards
def cena6(fr, k, t, m):
    fr = tratar(fr)
    t0 = mk(6, "orbita") - 0.08; fim = n_quadros(6) / FPS
    t5 = mk(6, "conta"); cy6 = geo(6)["yt"] + 530 * geo(6)["e"]
    if t >= t0:
        cs = cards(); N = len(cs); lista = []
        for j, A in enumerate(cs):
            ent = sai((t - t0 - j * 0.06) / 0.5)
            if ent <= 0: continue
            th = j * 2 * math.pi / N + (t - t0) * 2 * math.pi / 3.4 + 0.5
            z = math.cos(th)
            x = W / 2 + 470 * math.sin(th) * ent
            y = cy6 + 150 * z * ent - (1 - ent) * 60
            e = (0.60 + 0.36 * (z + 1) / 2) * (0.4 + 0.6 * ent)
            lista.append((z, A, x, y, e, max(0.16, abs(z)), ent))
        af = clamp((fim - t) / 0.18)
        for z, A, x, y, e, sx, ent in sorted(lista, key=lambda q: q[0]):
            esc = 1.0 if z > 0 else 0.72 + 0.28 * (z + 1)                  # os de trás ficam mais escuros
            B = A if esc == 1.0 else np.concatenate([A[..., :3] * esc, A[..., 3:]], -1)
            colar(fr, B, x, y, e, math.sin(th_giro(x)) * 3, af * clamp(ent * 2), atras=m if z <= 0 else None, sx=sx, pronto=True)
    contador(fr, 5 if t >= t5 else 4, t - t5 if t >= t5 else 5)
    return fr
def th_giro(x): return (x - W / 2) / 455 * 1.2

# ---- 7: "Seis. Uma etiqueta que segue a sua mão."
CORES = {  # faixas de matiz do OpenCV (0-179)
    "verde": [(38, 98)], "azul": [(98, 128)], "vermelho": [(0, 8), (170, 179)], "laranja": [(8, 20)], "amarelo": [(20, 36)],
    "rosa": [(145, 170)], "roxo": [(128, 148)],
}
_trk = None
def _faixas():
    o = CFG["objeto"]
    if "hsv" in o: lo, hi = o["hsv"]; return [(tuple(lo), tuple(hi))]
    if o["cor"] not in CORES: raise SystemExit(f"Cor de objeto desconhecida: {o['cor']}. Use uma de {list(CORES)} ou \"hsv\": [[h,s,v],[h,s,v]].")
    return [((a, 70, 25), (b, 255, 255)) for a, b in CORES[o["cor"]]]
def rastro():
    """objeto colorido na mão: caixa por quadro (cor nos quadros de prévia), suavizada"""
    global _trk
    if _trk is None:
        cache = os.path.join(AQUI, "objeto.json"); chave = json.dumps(CFG["objeto"], sort_keys=True)
        if not os.path.exists(cache) or json.load(open(cache)).get("chave") != chave:
            n = len(os.listdir(os.path.join(AQUI, "quadros", "07"))); bx = []; cores = []
            for k in range(n):
                im = cv2.resize(cv2.imread(os.path.join(AQUI, "quadros", "07", f"{k + 1:05d}.jpg")), (540, 960))
                hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV); g = np.zeros((960, 540), np.uint8)
                for lo, hi in _faixas(): g |= cv2.inRange(hsv, lo, hi)
                g = cv2.morphologyEx(g, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
                g = cv2.morphologyEx(g, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
                nn, lab, st, _ = cv2.connectedComponentsWithStats(g)
                if nn > 1:
                    j = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
                    if st[j, cv2.CC_STAT_AREA] > 500:
                        x, y, w_, h_ = st[j, :4] * 2; bx.append([float(x), float(y), float(x + w_), float(y + h_)])
                        cores.append(np.median(im[lab == j], 0)[::-1].tolist()); continue
                bx.append(None)
            if sum(b is not None for b in bx) < 5:
                raise SystemExit("Não achei o objeto colorido no trecho 7. Confira \"objeto\": {\"cor\": ...} no projeto.json (a cor tem que ser diferente da roupa e do fundo).")
            json.dump({"chave": chave, "caixas": bx, "cor": np.median(np.array(cores), 0).tolist()}, open(cache, "w"))
        dd = json.load(open(cache)); _trk_cor[0] = dd["cor"]
        bx = dd["caixas"]; n = len(bx)
        ok = [i for i, b in enumerate(bx) if b]
        arr = np.array([bx[i] for i in ok], np.float32)
        full = np.stack([np.interp(np.arange(n), ok, arr[:, c]) for c in range(4)], 1)
        kern = np.float32([1, 2, 3, 2, 1]); kern /= kern.sum()
        full = np.stack([np.convolve(np.pad(full[:, c], 2, mode="edge"), kern, "valid") for c in range(4)], 1)
        _trk = (full, [b is not None for b in bx])
    return _trk
_trk_cor = [None]
_et = {"p": None}
def cena7(fr, k, t, m):
    fr = tratar(fr)
    t6 = mk(7, "conta"); t0 = mk(7, "etiqueta") - 0.05; fim = n_quadros(7) / FPS
    full, _ = rastro(); x0, y0, x1, y1 = full[min(k, len(full) - 1)]
    if t >= t0:
        af = clamp((t - t0) / 0.12)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; bw, bh = x1 - x0, y1 - y0
        # cantos de rastreio em volta da caneca
        pad = 16; L = max(22, min(bw, bh) * 0.22)
        X0, Y0, X1, Y1 = int(max(x0 - pad, 0)), int(max(y0 - pad, 0)), int(min(x1 + pad, W)), int(min(y1 + pad, H))
        if X1 - X0 > 20 and Y1 - Y0 > 20:
            im = Image.new("RGBA", (X1 - X0, Y1 - Y0), (0, 0, 0, 0)); d = ImageDraw.Draw(im); w_, h_ = im.size
            for (qx, qy, sx_, sy_) in ((3, 3, 1, 1), (w_ - 4, 3, -1, 1), (3, h_ - 4, 1, -1), (w_ - 4, h_ - 4, -1, -1)):
                d.line([(qx, qy), (qx + sx_ * L, qy)], fill=(255, 255, 255, 255), width=6)
                d.line([(qx, qy), (qx, qy + sy_ * L)], fill=(255, 255, 255, 255), width=6)
            A = rgba(im); a = A[..., 3:4] * af
            fr[Y0:Y1, X0:X1] = fr[Y0:Y1, X0:X1] * (1 - a) + srgb_to_sinal(A[..., :3]) * a
        # etiqueta: fica do lado com mais espaço e chega com um atraso de mola
        lado = 1 if cx > W / 2 else -1
        ax_ = cx + lado * (bw / 2 + 215)
        if 200 <= ax_ <= W - 200: alvo = np.array([ax_, np.clip(y0 + bh * 0.2, 480, 1480)], np.float32)
        else: alvo = np.array([np.clip(cx + lado * 60, 215, W - 215), np.clip(y1 + 95, 480, 1500)], np.float32)
        if _et["p"] is None or k == 0: _et["p"] = alvo.copy()
        _et["p"] += (alvo - _et["p"]) * 0.30
        px, py = _et["p"]
        if py > y1: anc = (cx, y1 + 8); fimx, fimy = px, py - 40
        else: anc = (x1 + 8 if px > cx else x0 - 8, y0 + bh * 0.3); fimx, fimy = (px - 165 if px > cx else px + 165), py
        linha(fr, anc, (fimx, fimy), alfa=af, ponto=9)
        colar(fr, pilula(CFG["objeto"]["nome"], 46, (255, 255, 255), TINTA, ponto=VERMELHO), px, py, pop(t, t0, 0.3), 0, af)
    contador(fr, 6 if t >= t6 else 5, t - t6 if t >= t6 else 5)
    return fr

# ---- 8: "E sete é o que faz você comentar." + balão de comentário + volta ao cru (loop)
_bal = None
def balao(n_letras, cursor, linha3):
    k = ("bal", n_letras, cursor, linha3)
    if k in _tc: return _tc[k]
    d = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    if k in _tc: return _tc[k]
    w, h, cauda = 820, 372, 56
    im = Image.new("RGBA", (w * 2, (h + cauda) * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), radius=120, fill=(255, 255, 255, 255))
    d.polygon([(w - 70, h * 2 - 6), (w + 70, h * 2 - 6), (w, (h + cauda) * 2 - 4)], fill=(255, 255, 255, 255))
    im = im.resize((w, h + cauda), Image.LANCZOS); d = ImageDraw.Draw(im)
    f1 = heavy(52); s1 = CFG["cta"]["chamada"]; d.text((w / 2 - d.textlength(s1, font=f1) / 2, 28), s1, font=f1, fill=TINTA + (255,))
    s2 = CFG["cta"]["palavra"]; tam = 196
    while d.textlength(s2, font=heavyc(tam)) > w - 90 and tam > 80: tam -= 6
    f2 = heavyc(tam); tw = d.textlength(s2, font=f2); x = w / 2 - tw / 2
    parte = s2[:n_letras]; d.text((x, 62 + (196 - tam) * 0.55), parte, font=f2, fill=VERMELHO + (255,))
    if cursor: xx = x + d.textlength(parte, font=f2) + 8; d.rectangle((xx, 104, xx + 9, 262), fill=TINTA + (255,))
    if linha3 > 0:
        s3 = CFG["cta"]["linha"]; t3 = 41
        while d.textlength(s3, font=bold(t3)) > w - 80 and t3 > 24: t3 -= 2
        f3 = bold(t3)
        d.text((w / 2 - d.textlength(s3, font=f3) / 2, 288), s3, font=f3, fill=(70, 70, 76, int(255 * linha3)))
    _tc[k] = rgba(sombra(im, 22, (0, 16), 0.45)); return _tc[k]
def cena8(fr, k, t, m):
    cru = fr; fr = tratar(fr)
    t7 = mk(8, "conta"); tb = mk(8, "balao") - 0.05; fim = n_quadros(8) / FPS
    ac = 1 - clamp((t - tb) / 0.18)
    if t < tb + 0.2: contador(fr, 7 if t >= t7 else 6, t - t7 if t >= t7 else 5, ac, y=CONT_Y - (1 - ac) * 120)
    if t >= tb:
        dt = t - tb; nl = int(clamp((dt - 0.35) / 0.42) * len(CFG["cta"]["palavra"]))
        cur = dt < 1.0 or int(dt * 2.4) % 2 == 0
        p = pop(t, tb, 0.36); flut = math.sin(dt * 2.2) * 6
        colar(fr, balao(nl, cur and dt > 0.3, round(clamp((dt - 0.95) / 0.2), 1)), W / 2, max(330.0, geo(8)["yt"] - 230 * geo(8)["e"]) + flut + (1 - min(p, 1)) * 70,
              0.5 + 0.5 * p, -1.5 + math.sin(dt * 1.6) * 0.8, clamp(dt / 0.08))
    tv = fim - 0.5                                                         # volta ao cru: divisor da direita p/ a esquerda
    if t >= tv:
        p = suave((t - tv) / 0.42); x = int(W + 40 - (W + 80) * p)
        if x < W:
            xs = max(x, 0); fr[:, xs:] = cru[:, xs:]
            if 0 < x < W: fr[:, max(x - 4, 0):min(x + 4, W)] = 0.92
    return fr

NSA, NEN = 8, 6   # quadros da travessia: saindo pela caneca / chegando no 7
VERDE_CANECA = None
def zoomb(fr, c, z, b, n=16):
    """zoom em volta de c com borrão radial"""
    acc = np.zeros_like(fr)
    for j in range(n):
        M = cv2.getRotationMatrix2D(c, 0, z * (1 + b * j / (n - 1)))
        acc += cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return acc / n
def atravessa(fr, i, k, ko):
    global VERDE_CANECA
    if VERDE_CANECA is None:
        rastro(); c = np.float32(_trk_cor[0]); y = float(c.mean()); c = np.clip(y + (c - y) * 1.5, 0, 255) * 0.5   # cor do objeto, mais viva e escura
        VERDE_CANECA = _cs(tuple(c))
    if i == 7:
        p = clamp((ko - (n_quadros(7) - 1 - NSA)) / NSA)
        if p <= 0: return fr
        full, _ = rastro(); x0, y0, x1, y1 = full[min(k, len(full) - 1)]
        c = (float(np.clip((x0 + x1) / 2, 200, W - 200)), float(y0 + (y1 - y0) * 0.72))   # corpo da caneca, abaixo do logo
        o = zoomb(fr, c, 1 + 9 * p ** 3, 0.5 * p); g = clamp((p - 0.45) / 0.5) ** 1.5 * 0.97
        return o * (1 - g) + VERDE_CANECA * g
    if i == 8:
        p = clamp(1 - ko / NEN)
        if p <= 0: return fr
        o = zoomb(fr, (float(geo(8)["cx"]), float(geo(8)["yt"] + 150)), 1 + 1.5 * p ** 2, 0.35 * p); g = p ** 2.2 * 0.97
        return o * (1 - g) + VERDE_CANECA * g
    return fr

CENAS = [cena0, cena1, cena2, cena3, cena4, cena5, cena6, cena7, cena8]

# ================================================================= rodar
def eventos():
    T = 0.0; d = {}
    for i in range(9):
        d[i] = T; T += n_quadros(i) / FPS
        if i == 0: d["f"] = T; T += N_CONG / FPS
    d["fim"] = T
    return d

def prep():
    """corta os 9 trechos em 1.2x (1080x1920, 30 fps), tira os quadros de prévia, recorta a pessoa e transcreve"""
    for d in ("seg", "wav", "quadros", "mask", "trans"): os.makedirs(os.path.join(AQUI, d), exist_ok=True)
    trc = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=color_transfer", "-of", "csv=p=0", take(0)],
                         capture_output=True, text=True).stdout.strip()
    hdr = "arib-std-b67" in trc or "smpte2084" in trc; json.dump({"hdr": hdr}, open(_meta, "w")); print("HDR" if hdr else "SDR", flush=True)
    etq = ["-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc"] if hdr else ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    sdr = "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p" if hdr else "format=yuv420p"
    for arq in sorted({take(i) for i in range(9)}):
        saida = os.path.join(AQUI, "trans", raiz(arq) + ".json")
        if not os.path.exists(saida):
            subprocess.run([sys.executable, "-I", os.path.join(SK, "transcrever.py"), arq, "-o", saida, "--lingua", CFG.get("lingua", "pt")], check=True)
    for i, (tk, a, b) in enumerate(CORTE):
        src = take(i); seg = os.path.join(AQUI, "seg", f"{i:02d}.mov"); qd = os.path.join(AQUI, "quadros", f"{i:02d}"); mkd = os.path.join(AQUI, "mask", f"{i:02d}")
        for d in (qd, mkd):
            for f in glob.glob(os.path.join(d, "*")): os.remove(f)
            os.makedirs(d, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a), "-t", str(b - a), "-i", src, "-map", "0:v:0", "-an",
            "-vf", f"setpts=PTS/{VEL},fps=30,scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920", "-c:v", "prores_ks", "-profile:v", "3",
            "-pix_fmt", "yuv422p10le"] + etq + [seg], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a), "-t", str(b - a), "-i", src, "-map", "0:a:0",
            "-af", f"atempo={VEL}", "-ar", "48000", "-ac", "1", os.path.join(AQUI, "wav", f"{i:02d}.wav")], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", seg, "-vf", sdr, "-q:v", "2", os.path.join(qd, "%05d.jpg")], check=True)
        subprocess.run(["swift", os.path.join(SK, "seg.swift"), qd, mkd], check=True, capture_output=True)
        print("trecho", i, len(os.listdir(qd)), "quadros", flush=True)
    for f in ("objeto.json",):
        if os.path.exists(os.path.join(AQUI, f)): os.remove(os.path.join(AQUI, f))

def lista_palavras():
    for i in range(9):
        print(f"trecho {i} ({n_quadros(i) / FPS:.2f} s): " + "  ".join(f"{w}[{t0:.2f}]" for t0, _, w in palavras(i)))

if __name__ == "__main__":
    modo = sys.argv[2] if len(sys.argv) > 2 else "render"
    if modo == "prep": prep(); sys.exit()
    if modo == "palavras": lista_palavras(); sys.exit()
    os.makedirs(os.path.join(PASTA, "ver"), exist_ok=True)
    if modo == "ver":
        for spec in sys.argv[3:]:
            a, t = spec.split(":"); t = float(t)
            if a == "f":
                kf = n_src(0) - 1; fr = congelado(ler_quadro(0, kf), mascara(0, kf), t)
            else:
                i = int(a); ko = min(n_quadros(i) - 1, int(round(t * FPS))); k = mapa(i)[ko]
                if i == 7:
                    _et["p"] = None
                    for kk in range(max(0, k - 12), k): CENAS[i](np.zeros((H, W, 3), np.float32), kk, ko / FPS, mascara(i, kk))
                M_AT["m"] = mascara(i, k); fr = CENAS[i](ler_quadro(i, k), k, ko / FPS, M_AT["m"])
                fr = atravessa(fr, i, k, ko)
            salvar_sdr(fr, os.path.join(PASTA, "ver", f"{a}_{t:05.2f}.jpg")); print("ver", spec)
        sys.exit()
    wr = escritor(os.path.join(AQUI, "video.mov")); tot = 0
    for i in range(9):
        mp = mapa(i); n = len(mp); ult = None; ko = 0
        for k, fr in enumerate(ler_hdr(i)):
            if ko >= n: break
            if k != mp[ko]: continue
            m = mascara(i, k); M_AT["m"] = m
            o = CENAS[i](fr, k, ko / FPS, m)
            o = atravessa(o, i, k, ko)
            ko += 1
            wr.stdin.write((np.clip(o, 0, 1) * 65535).astype(np.uint16).tobytes()); tot += 1
            ult = (fr, m)
        if i == 0:
            for q in range(N_CONG):
                o = congelado(ult[0], ult[1], q / FPS)
                wr.stdin.write((np.clip(o, 0, 1) * 65535).astype(np.uint16).tobytes()); tot += 1
        print("cena", i, tot, flush=True)
    wr.stdin.close(); wr.wait()
    json.dump({str(k): v for k, v in eventos().items()}, open(os.path.join(AQUI, "tempos.json"), "w"))
    print("ok", tot / FPS, "s")
