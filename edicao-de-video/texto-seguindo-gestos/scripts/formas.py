#!/usr/bin/env python3
"""Texto seguindo gestos: cada gesto desenha uma FORMA (arco, retângulo, círculo/elipse, linha) e a frase
falada fica presa nela, no lugar. O texto aparece por onde a mão passa, a forma se fecha, fica um pouco
em cena e sai; entra a próxima. Trechos sem gesto viram um BLOCO de texto entrando com a fala.

Rode de dentro da pasta do projeto (depois do preparar.sh):
  python3 -I <skill>/scripts/formas.py --ver 1.5 4 7.2      -> ver.jpg (só esses instantes)
  python3 -I <skill>/scripts/formas.py                      -> video_mudo.mp4
Lê projeto.json (formato em <skill>/exemplos/jardim.json e no SKILL.md).
"""
import json, sys, os, subprocess, math
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from maos_util import carregar

W, H, FPS = 1080, 1920, 30
FONTE = "/System/Library/Fonts/Avenir Next Condensed.ttc"   # índice 8 = Heavy
CFG = json.load(open(sys.argv[sys.argv.index("--projeto") + 1] if "--projeto" in sys.argv else "projeto.json"))
QUADROS = CFG.get("quadros", "quadros")
SOMBRA = CFG.get("sombra", 1.0)          # força da sombra (1 = padrão forte)

# ---------- palavras coloridas ----------
# no projeto, *PALAVRA* = cor 1 e ^PALAVRA^ = cor 2 (CFG["cores"], hex). As letras marcadas viram caracteres
# de uso privado (mesma largura); o texto é desenhado branco e, numa 2ª passada (MODO = nº da cor), só as
# letras daquela cor são desenhadas de novo e pintadas por cima.
PUA = 0xF0000
def _marca(txt):
    out, cor = [], 0
    for ch in txt:
        if ch == "*": cor = 0 if cor == 1 else 1; continue
        if ch == "^": cor = 0 if cor == 2 else 2; continue
        out.append(chr(PUA + (cor - 1) * 0x4000 + ord(ch)) if cor else ch)
    return "".join(out)
def _conv(o, k=""):
    if isinstance(o, str): return o if k.startswith("_") or k in ("quadros", "mascara", "fonte") else _marca(o)
    if isinstance(o, list): return [_conv(x, k) for x in o]
    if isinstance(o, dict): return {kk: _conv(v, kk) for kk, v in o.items()}
    return o
CFG = _conv(CFG)
def base_cor(ch):
    o = ord(ch)
    return (chr((o - PUA) % 0x4000), (o - PUA) // 0x4000 + 1) if o >= PUA else (ch, 0)
def plano(txt): return "".join(base_cor(c)[0] for c in txt)
CORES = CFG.get("cores", ["#FF6A1A", "#FFD21F"])
_todos = json.dumps(CFG, ensure_ascii=False)
USA_COR = [m for m in range(1, len(CORES) + 1) if any(PUA + (m - 1) * 0x4000 <= ord(c) < PUA + m * 0x4000 for c in _todos)]
MODO = 0          # 0 = passada branca; m = só as letras da cor m
def por_modo(fn):
    """sprite pré-desenhado em cada passada (branca e uma por cor)"""
    global MODO
    m0, r = MODO, []
    for m in range(len(CORES) + 1): MODO = m; r.append(fn())
    MODO = m0; return r
def _hex(h): return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float) / 255
COR_VAL = [None] + [_hex(h)[::-1] * 255 for h in CORES]          # BGR 0-255 (SDR); render_hdr troca para HLG
def cores_hlg(ganho):
    M = np.array([[0.6274, 0.3293, 0.0433], [0.0691, 0.9195, 0.0114], [0.0164, 0.0880, 0.8956]])
    out = [None]
    for h in CORES:
        c = _hex(h); lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
        E = np.clip(M @ lin, 0, 1)
        a, b, cc = 0.17883277, 0.28466892, 0.55991073
        sig = np.where(E <= 1 / 12, np.sqrt(3 * E), a * np.log(np.maximum(12 * E - b, 1e-9)) + cc)
        out.append(sig[::-1] * 255 * ganho)
    return out

def back(x):
    x = min(max(x, 0), 1); c = 2.0; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2

# ---------- mãos ----------
PS = carregar("maos2.npy")
N = len(PS[0])
N = min(N, len([f for f in os.listdir(QUADROS) if f.endswith(".jpg")]))

# trechos espelhados: a imagem vira, as mãos também (a da direita passa pra esquerda); o texto não
ESPELHOS = [tuple(e) for e in CFG.get("espelhar", [])]
def espelhado(f): return any(a <= f / FPS < b for a, b in ESPELHOS)
_esp = [f for f in range(N) if espelhado(f)]
if _esp:
    _p0, _p1 = PS[0][_esp].copy(), PS[1][_esp].copy()
    PS[0][_esp] = np.stack([W - _p1[:, 0], _p1[:, 1]], 1)
    PS[1][_esp] = np.stack([W - _p0[:, 0], _p0[:, 1]], 1)

# ---------- geometria das formas ----------
def elipse(cx, cy, rx, ry, a0, a1, n=900):
    """ângulos em graus: 0 = direita, 90 = embaixo, 180 = esquerda, 270 = em cima. a0 -> a1 = sentido da leitura"""
    a = np.radians(np.linspace(a0, a1, n))
    return np.stack([cx + rx * np.cos(a), cy + ry * np.sin(a)], 1)

def retangulo(x0, y0, x1, y1, r):
    """cantos arredondados; começa embaixo à esquerda, sobe, cruza por cima e desce (sentido horário)"""
    pts = []
    def lin(p, q, n=120): pts.extend(np.linspace(p, q, n, endpoint=False))
    def arc(cx, cy, a0, a1): pts.extend(elipse(cx, cy, r, r, a0, a1, 40)[:-1])
    lin((x0, y1 - r), (x0, y0 + r)); arc(x0 + r, y0 + r, 180, 270)
    lin((x0 + r, y0), (x1 - r, y0)); arc(x1 - r, y0 + r, 270, 360)
    lin((x1, y0 + r), (x1, y1 - r)); arc(x1 - r, y1 - r, 0, 90)
    lin((x1 - r, y1), (x0 + r, y1)); arc(x0 + r, y1 - r, 90, 180)
    pts.append(pts[0])
    return np.array(pts)

def arco(cx, base, rx, alt, n=900):
    """arco (U de cabeça pra baixo): base esquerda -> por cima -> base direita"""
    t = np.linspace(0, math.pi, n)
    return np.stack([cx - rx * np.cos(t), base - alt * np.sin(t) ** 0.85], 1)

def caminho(pontos, n=40):
    """curva suave (Catmull-Rom) passando pelos pontos — zigue-zague, onda, qualquer traço"""
    P = np.asarray(pontos, float)
    P = np.vstack([P[0] * 2 - P[1], P, P[-1] * 2 - P[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for t in np.linspace(0, 1, n, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-2])
    return np.array(out)

def faixas_retangulo(x0, y0, x1, y1, r, n):
    """trechos retos de cada lado (esquerda, cima, direita[, baixo]) como fração do perímetro — texto nunca no canto"""
    h, w, q = (y1 - y0) - 2 * r, (x1 - x0) - 2 * r, math.pi * r / 2
    L = 2 * h + 2 * w + 4 * q
    lados, u = [], 0
    for comp in (h, w, h, w):
        lados.append(((u + 8) / L, (u + comp - 8) / L)); u += comp + q
    return lados[:n]

class Forma:
    def __init__(s, c):
        tipo = c["tipo"]; s.c = c
        s.fechada = False
        if tipo == "arco":
            pts = arco(c["cx"], c["base"], c["rx"], c["alt"])
        elif tipo == "retangulo":
            pts = retangulo(c["x0"], c["y0"], c["x1"], c["y1"], c.get("r", 70)); s.fechada = True
        elif tipo in ("elipse", "circulo"):
            rx = c.get("rx", c.get("r")); ry = c.get("ry", c.get("r"))
            a0, a1 = c.get("a0", 180), c.get("a1", 540)
            pts = elipse(c["cx"], c["cy"], rx, ry, a0, a1); s.fechada = abs(a1 - a0) >= 359
        elif tipo == "caminho":
            if c.get("suave", True): pts = caminho(c["pontos"])
            else:   # traços retos entre os pontos
                Pp = np.asarray(c["pontos"], float)
                pts = np.vstack([np.linspace(Pp[i], Pp[i + 1], 120, endpoint=False) for i in range(len(Pp) - 1)] + [Pp[-1:]])
        elif tipo == "linha":
            pts = np.array([[c["x0"], c["y0"]], [c["x1"], c["y1"]]], float)
            pts = np.stack([np.linspace(pts[0, k], pts[1, k], 300) for k in range(2)], 1)
        else:
            raise SystemExit(f"tipo de forma desconhecido: {tipo}")
        s.pts = np.asarray(pts, float)
        s.d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(s.pts, axis=0).T))]); s.L = s.d[-1]
        s.linhas = c["linhas"]; s.maos = c.get("maos", [0, 1])
        s.g0, s.g1, s.fecha, s.sai = c["g0"], c["g1"], c.get("fecha", c["g1"]), c.get("sai", c["g1"] + 0.7)
        s.tam = c.get("tam", 96)
        s.lado = -1 if c.get("letras") == "dentro" else 1   # "dentro" = metade de baixo, texto abaixo do traço
        s.desl = c.get("desl")
        s.faixas = c.get("faixas")
        if s.faixas is None and tipo == "retangulo":
            s.faixas = faixas_retangulo(c["x0"], c["y0"], c["x1"], c["y1"], c.get("r", 70), len(s.linhas))
            s.desl = s.desl or [12] * len(s.linhas)
        if s.faixas is None and tipo == "linha" and len(s.linhas) == 2:
            s.desl = s.desl or [14, -16]                   # 1ª linha em cima do traço, 2ª embaixo
        s.faixa = tuple(c.get("faixa", (0, 1)))
        if c.get("por_traco") and tipo == "caminho":
            # uma linha de texto (palavra) por traço reto entre pontos; "" = traço sem texto
            Pp = np.asarray(c["pontos"], float)
            seg = np.hypot(*np.diff(Pp, axis=0).T); acc = np.r_[0, np.cumsum(seg)]; Lt = acc[-1]
            m = c.get("margem", 45)
            s.faixas = [((acc[i] + m) / Lt, (acc[i + 1] - m) / Lt) for i in range(len(seg))][:len(s.linhas)]
            s.desl = s.desl or [12] * len(s.linhas)
        s.traco = c.get("traco", True)
        s.revela()
        if c.get("esquerda_pra_direita"):                   # nunca aparece à direita antes de aparecer à esquerda
            s.tb = np.minimum.accumulate(s.tb[::-1])[::-1]
        if c.get("varredura"):                              # ignora a mão: varre do começo ao fim no tempo do gesto
            s.tb = np.linspace(s.g0 + 0.1, s.fecha, s.B)
        if c.get("chaves"):                                 # [[t, fração do caminho]…] medidos do dedo: aparece junto com ele
            ch = sorted(c["chaves"], key=lambda k: k[1])
            s.tb = np.interp(np.linspace(0, 1, s.B), [k[1] for k in ch], [k[0] for k in ch])

    def revela(s):
        """quando cada pedaço do caminho aparece: onde a mão passa (projeção da ponta da mão no caminho);
        buracos curtos entre trechos aparecem juntos; o que faltar se completa a partir das pontas ao FECHAR"""
        B = 600; s.B = B
        tb = np.full(B, np.inf)
        bxy = np.stack([np.interp(np.linspace(0, s.L, B), s.d, s.pts[:, k]) for k in range(2)], 1)
        for k in s.maos:
            prev = None
            for f in range(int(s.g0 * FPS), min(N, int(s.g1 * FPS))):
                if not np.isfinite(PS[k][f, 0]): prev = None; continue
                dist = np.hypot(*(bxy - PS[k][f]).T)
                b = int(np.argmin(dist)); t = f / FPS
                if dist[b] > s.c.get("alcance", 175): prev = None; continue
                if prev is not None and abs(b - prev) < B * 0.2:
                    seg = range(min(b, prev), max(b, prev) + 1)
                elif prev is not None and s.fechada and B - abs(b - prev) < B * 0.2:
                    seg = list(range(max(b, prev), B)) + list(range(0, min(b, prev) + 1))
                else:
                    seg = range(max(0, b - 3), min(B, b + 4))
                for j in seg: tb[j] = min(tb[j], t)
                prev = b
        fin = np.isfinite(tb); j = 0
        while j < B:
            if not fin[j]:
                k = j
                while k < B and not fin[k]: k += 1
                if j > 0 and k < B and k - j < 90: tb[j:k] = max(tb[j - 1], tb[k])
                j = k
            else: j += 1
        falta = ~np.isfinite(tb)
        if falta.all():
            tb[:] = s.fecha + np.linspace(0, 0.5, B)
        elif falta.any():
            dd = np.full(B, 1e9)
            for j in np.nonzero(~falta)[0]:
                dj = np.abs(np.arange(B) - j)
                if s.fechada: dj = np.minimum(dj, B - dj)
                dd = np.minimum(dd, dj)
            tb[falta] = s.fecha + 0.45 * dd[falta] / dd[falta].max()
        s.tb = tb

    def t_rev(s, u):
        return s.tb[min(s.B - 1, max(0, int(u / s.L * (s.B - 1))))]

_cache = {}
def glifo(ch, tam, fonte=None):
    b, c = base_cor(ch)
    mostra = MODO == 0 or c == MODO
    k = (b, tam, mostra, fonte)
    if k not in _cache:
        f = ImageFont.truetype(FONTE, tam, index=8) if fonte is None else ImageFont.truetype(fonte[0], tam, index=fonte[1])
        im = Image.new("L", (int(f.getlength(b)) + 14, int(tam * 1.3)))
        if mostra: ImageDraw.Draw(im).text((7, tam * 0.08), b, font=f, fill=255)
        _cache[k] = (np.array(im), f.getlength(b))
    return _cache[k]

def larg(txt, tam): return sum(glifo(c, tam)[1] for c in txt)

class Titulo:
    """CFG["titulos"]: título que se REVELA entre as mãos que abrem (começa com as mãos fechadas/juntas).
    linhas = [[texto, tam, y_base]…]; cx = centro; abre = [[t, meia_largura_px]…] medidas da distância das mãos
    ao centro (a letra aparece quando a abertura passa por ela); tras/sai como nas formas."""
    def __init__(s, c):
        s.c = c; s.linhas = c["linhas"]; s.cx = c.get("cx", W / 2)
        ab = np.array(c["abre"], float); s.ta, s.hw = ab[:, 0], np.maximum.accumulate(ab[:, 1])
        s.g0, s.g1 = float(s.ta[0]), float(s.ta[-1]); s.fecha = s.g1; s.sai = c.get("sai", 99); s.maos = []
        ys = [l[2] for l in s.linhas]; xs = [larg(l[0], l[1]) for l in s.linhas]
        s.pts = np.array([[s.cx - max(xs) / 2, min(ys) - max(l[1] for l in s.linhas)], [s.cx + max(xs) / 2, max(ys)]], float)
    def t_rev(s, dx):
        return float(np.interp(dx, s.hw, s.ta)) if dx <= s.hw[-1] else s.ta[-1]
    def desenha(s, t, alfa, alfa_s):
        if t < s.g0 or t > s.sai + 0.45: return
        op = 1.0 if t < s.sai else max(0.0, 1 - (t - s.sai) / 0.4)
        for txt, tam, yb in s.linhas:
            x = s.cx - larg(txt, tam) / 2
            for ch in txt:
                g, adv = glifo(ch, tam); meio = x + adv / 2; x += adv
                if ch == " ": continue
                tr = s.t_rev(abs(meio - s.cx))
                if t < tr: continue
                u = (t - tr) / 0.3
                sc = back(u) if u < 1 else 1.0
                stamp(alfa, alfa_s, ch, tam, meio, yb, 0, sc, op * min(1, u * 3 + 0.2))

FORMAS = [Forma(c) for c in CFG.get("formas", [])] + [Titulo(c) for c in CFG.get("titulos", [])]

# ---------- texto DIGITADO (gesto de digitar) ----------
# CFG["digitar"]: [{linhas, tam, y0, fonte: [arquivo, índice], entrelinha, cps (letras/s), cursor, sai,
#   teclas: [[t, nº de letras já digitadas]…] opcional}] -> sem "teclas", cada palavra começa quando é falada
FONTE_MAQ = ["/System/Library/Fonts/Supplemental/AmericanTypewriter.ttc", 2]
def _tempos_digitar(D):
    cps = D.get("cps", 16); ts = []; t = D.get("t0", 0); depois = D.get("t0", 0)
    for li, txt in enumerate(D["linhas"]):
        for wi, w in enumerate(txt.split(" ")):
            ws = palavra_t(plano(w).upper().strip(",.?!:;"), depois) if not D.get("teclas") else None
            if ws is not None and ws > depois - 0.05: t = max(t, ws); depois = ws
            for ch in w: ts.append(t); t += 1 / cps
            if wi < len(txt.split(" ")) - 1: ts.append(t); t += 1 / cps     # espaço
    if D.get("teclas"):
        k = np.array(D["teclas"], float); ts = list(np.interp(np.arange(1, len(ts) + 1), k[:, 1], k[:, 0]))
    return ts
DIGITAR = CFG.get("digitar", [])
for D in DIGITAR:
    D["_ts"] = None
def digitar_quadro(D, t, alfa, alfa_s):
    if D["_ts"] is None: D["_ts"] = _tempos_digitar(D)
    ts = D["_ts"]
    if t < ts[0] - 0.4 or t > D.get("sai", 99) + 0.45: return
    op = 1.0 if t < D.get("sai", 99) else max(0.0, 1 - (t - D["sai"]) / 0.4)
    fonte = tuple(D.get("fonte", FONTE_MAQ)); tam = D.get("tam", 90)
    larg_f = lambda txt: sum(glifo(c, tam, fonte)[1] for c in txt)
    x_esq = D.get("x0", (W - max(larg_f(l) for l in D["linhas"])) / 2)
    y = D.get("y0", 260); i = 0; cur = None
    for txt in D["linhas"]:
        x = x_esq if not D.get("centro") else (W - larg_f(txt)) / 2
        for j, ch in enumerate(txt):
            g, adv = glifo(ch, tam, fonte)
            if t >= ts[i]:
                u = (t - ts[i]) / 0.09
                sc = 1 + 0.25 * (1 - min(u, 1))
                if ch != " ": stamp(alfa, alfa_s, ch, tam, x + adv / 2, y + tam, 0, sc, op, fonte=fonte)
                cur = (x + adv, y)
            i += 1; x += adv
        y += tam * D.get("entrelinha", 1.25)
    if D.get("cursor", True) and not MODO and t >= ts[0] - 0.4:
        if cur is None: cur = (x_esq, D.get("y0", 260))
        digitando = any(0 <= t - tt < 0.25 for tt in ts)
        if digitando or (t % 0.9) < 0.5:
            x0c, y0c = int(cur[0] + 6), int(cur[1] + tam * 0.25)
            bar = np.zeros((H, W), np.float32)
            cv2.rectangle(bar, (x0c, y0c), (x0c + max(4, tam // 14), int(cur[1] + tam * 1.12)), op, -1)
            np.maximum(alfa, bar, out=alfa); np.maximum(alfa_s, bar, out=alfa_s)

# ---------- blocos (trechos sem gesto): palavras entram no tempo da fala ----------
words = []
if os.path.exists("transcricao.json"):
    for s in json.load(open("transcricao.json")):
        for w in s["w"]:
            words.append((w["s"], w["w"].upper().strip(",.?!:;")))
TROCAS = {k.upper(): v.upper() for k, v in CFG.get("trocas", {}).items()}
words = [(t, TROCAS.get(w, w)) for t, w in words]

def palavra_t(txt, depois):
    for ws, w in words:
        if ws >= depois - 0.05 and w == txt: return ws
    return depois

# ---------- desenho ----------
def stamp(alfa, alfa_s, ch, tam, x, y, ang, sc, op, ancora=0.80, fonte=None):
    if MODO and base_cor(ch)[1] != MODO: return
    g, adv = glifo(ch, tam, fonte)
    gh, gw = g.shape
    M = cv2.getRotationMatrix2D((gw / 2, gh * ancora), -ang, sc)
    M[0, 2] += x - gw / 2; M[1, 2] += y - gh * ancora
    a = cv2.warpAffine(g, M, (W, H), flags=cv2.INTER_LINEAR).astype(np.float32) / 255 * op
    np.maximum(alfa, a, out=alfa)
    np.maximum(alfa_s, a * op, out=alfa_s)     # sombra some mais rápido que a letra (sem fantasma escuro)

_desl = {}
def caminho_desloc(F, dd):
    """cópia do caminho afastada dd px (texto na curva sem abrir espaço entre as letras)"""
    k = (id(F), dd)
    if k not in _desl:
        tg = np.gradient(F.pts, axis=0); tg /= np.maximum(1e-6, np.hypot(*tg.T))[:, None]
        Q = F.pts + np.stack([tg[:, 1], -tg[:, 0]], 1) * dd
        _desl[k] = (Q, np.concatenate([[0], np.cumsum(np.hypot(*np.diff(Q, axis=0).T))]))
    return _desl[k]

def forma_quadro(F, t, alfa, alfa_s):
    if t < F.g0 - 0.1 or t > F.sai + 0.45: return
    op = 1.0 if t < F.sai else max(0.0, 1 - (t - F.sai) / 0.4)
    sobe = 0 if t < F.sai else (t - F.sai) * 60
    if F.traco and not MODO:
        linha = np.zeros((H, W), np.float32)
        u = np.linspace(0, F.L, F.B); vis = F.tb <= t
        pts = np.stack([np.interp(u, F.d, F.pts[:, 0]), np.interp(u, F.d, F.pts[:, 1]) - sobe], 1)
        for j in range(F.B - 1):
            if vis[j] and vis[j + 1]:
                cv2.line(linha, tuple(np.int32(pts[j] * 4)), tuple(np.int32(pts[j + 1] * 4)), 1.0, 5, cv2.LINE_AA, shift=2)
        linha *= op * 0.95
        np.maximum(alfa, linha, out=alfa); np.maximum(alfa_s, linha * op, out=alfa_s)
    if F.c.get("em_pe"):
        letras_em_pe(F, t, alfa, alfa_s, op, sobe); return
    for r, txt in enumerate(F.linhas):
        a0, a1 = F.faixa if F.faixas is None else F.faixas[r]
        if F.desl is not None: dd = F.desl[r]
        elif F.lado > 0: dd = 12 + r * F.tam * 1.05
        else: dd = -(14 + r * F.tam * 0.95)
        Q, dq = caminho_desloc(F, dd)
        disp = (a1 - a0) * dq[-1] * 0.96
        if not txt.strip(): continue
        if F.c.get("repetir"):
            linha_repetida(F, t, txt, a0, a1, Q, dq, dd, alfa, alfa_s, op, sobe); continue
        tam = F.tam; w = larg(txt, tam)
        if w > disp: tam = int(tam * disp / w); w = larg(txt, tam)
        esp = min(F.c.get("espaco_max", 1.45 if not F.c.get("por_traco") else 1.0), disp / w)
        u = a0 * dq[-1] + (disp / 0.96 - w * esp) / 2
        for ch in txt:
            g, adv = glifo(ch, tam)
            meio = u + adv * esp / 2; u += adv * esp
            if ch == " ": continue
            tr = F.t_rev(meio / dq[-1] * F.L)
            if t < tr: continue
            x = np.interp(meio, dq, Q[:, 0]); y = np.interp(meio, dq, Q[:, 1]) - sobe
            m1, m2 = max(0, meio - 18), min(dq[-1], meio + 18)
            ang = math.degrees(math.atan2(np.interp(m2, dq, Q[:, 1]) - np.interp(m1, dq, Q[:, 1]),
                                          np.interp(m2, dq, Q[:, 0]) - np.interp(m1, dq, Q[:, 0])))
            sc = back((t - tr) / 0.25) if t - tr < 0.25 else 1.0
            anc = F.c.get("ancora", 0.80 if dd >= 0 else 0.12)   # "ancora": 0.5 = letra centrada no traço (ondas)
            stamp(alfa, alfa_s, ch, tam, x, y, ang, sc, op, ancora=anc)

def linha_repetida(F, t, txt, a0, a1, Q, dq, dd, alfa, alfa_s, op, sobe):
    """"repetir": a frase se repete até encher o trecho e desliza no sentido do traço ("rolar" px/s);
    as letras somem suave nas pontas do trecho (nada de letra no canto)"""
    tam = F.tam; un = txt.strip() + F.c.get("separador", "  •  ")
    per = larg(un, tam); ini, fim = a0 * dq[-1], a1 * dq[-1]
    u = ini - per + (t * F.c.get("rolar", 70)) % per
    fade = F.c.get("fade_ponta", 45)
    anc = F.c.get("ancora", 0.80 if dd >= 0 else 0.12)
    for ch in un * (int((fim - ini) / per) + 3):
        g, adv = glifo(ch, tam); meio = u + adv / 2; u += adv
        if meio > fim: break
        if ch == " " or meio < ini: continue
        tr = F.t_rev(meio / dq[-1] * F.L)
        if t < tr: continue
        e = min(1.0, (meio - ini) / fade, (fim - meio) / fade)
        if e <= 0: continue
        x = np.interp(meio, dq, Q[:, 0]); y = np.interp(meio, dq, Q[:, 1]) - sobe
        m1, m2 = max(0, meio - 18), min(dq[-1], meio + 18)
        ang = math.degrees(math.atan2(np.interp(m2, dq, Q[:, 1]) - np.interp(m1, dq, Q[:, 1]),
                                      np.interp(m2, dq, Q[:, 0]) - np.interp(m1, dq, Q[:, 0])))
        sc = back((t - tr) / 0.25) if t - tr < 0.25 else 1.0
        stamp(alfa, alfa_s, ch, tam, x, y, ang, sc, op * e, ancora=anc)

def letras_em_pe(F, t, alfa, alfa_s, op, sobe):
    """letras em pé quicando sobre o traço (zigue-zague apertado): espaçadas na horizontal, a base de cada
    letra encosta no traço naquele x; 2ª linha em diante vai abaixo do traço (desl)"""
    ordem = np.argsort(F.pts[:, 0])
    xs, ys = F.pts[ordem, 0], F.pts[ordem, 1]
    us = F.d[ordem]
    x0, x1 = F.pts[:, 0].min() + 20, F.pts[:, 0].max() - 20
    for r, txt in enumerate(F.linhas):
        tam = F.tam; w = larg(txt, tam)
        if w > (x1 - x0): tam = int(tam * (x1 - x0) / w); w = larg(txt, tam)
        esp = min(1.3, (x1 - x0) / w)
        x = x0 + ((x1 - x0) - w * esp) / 2
        dd = 14 if r == 0 else -(14 + (r - 1) * tam * 1.05)
        if F.desl is not None: dd = F.desl[r]
        for ch in txt:
            g, adv = glifo(ch, tam)
            meio = x + adv * esp / 2; x += adv * esp
            if ch == " ": continue
            y = np.interp(meio, xs, ys)
            tr = F.t_rev(np.interp(meio, xs, us))
            if t < tr: continue
            sc = back((t - tr) / 0.25) if t - tr < 0.25 else 1.0
            if dd >= 0: stamp(alfa, alfa_s, ch, tam, meio, y - dd - sobe, 0, sc, op, ancora=0.80)
            else: stamp(alfa, alfa_s, ch, tam, meio, y - dd - sobe, 0, sc, op, ancora=0.12)

def bloco_quadro(B, t, alfa, alfa_s):
    if t < B["t0"] or t > B["sai"] + 0.45: return
    op = 1.0 if t < B["sai"] else max(0.0, 1 - (t - B["sai"]) / 0.4)
    y = B.get("y0", 250); depois = B["t0"]
    for txt, tam in B["linhas"]:
        x = (W - larg(txt, tam)) / 2
        for w in txt.split(" "):
            ws = palavra_t(plano(w), depois); depois = ws
            for ch in w:
                g, adv = glifo(ch, tam)
                if t >= ws:
                    sc = back((t - ws) / 0.25) if t - ws < 0.25 else 1.0
                    stamp(alfa, alfa_s, ch, tam, x + adv / 2, y + tam, 0, sc, op)
                x += adv
            x += glifo(" ", tam)[1]
        y += tam * 1.08

# ---------- "para trás" e "muitos" ----------
# forma com "tras": t  -> no gesto de jogar pra trás, a forma recua (encolhe e sobe um pouco) e passa
#                          para TRÁS da pessoa (máscara da pessoa em CFG["mascara"]) e fica lá
# CFG["muitos"]         -> no gesto de "muitos", tudo vai pra trás e a tela enche de linhas de texto
MUITOS = CFG.get("muitos")
TRAS_DUR, TRAS_ESC = CFG.get("tras_dur", 0.55), CFG.get("tras_escala", 0.8)
for F in FORMAS:
    F.tras = F.c.get("tras")
    if MUITOS and F.tras is None and F.sai > MUITOS["t"] and F.g0 < MUITOS["t"]: F.tras = MUITOS["t"]
    x0, y0 = F.pts.min(0); x1, y1 = F.pts.max(0); F.centro = ((x0 + x1) / 2, (y0 + y1) / 2)
    if F.tras is not None: F.sai = max(F.sai, 99)

def suave(x): x = min(max(x, 0), 1); return x * x * (3 - 2 * x)

def empurra(a, s_, F, u):
    """recuo para trás: pequeno impulso (cresce) e depois encolhe e sobe"""
    e = suave((u - 0.18) / 0.82)
    sc = (1 + 0.07 * math.sin(math.pi * min(u / 0.3, 1))) * (1 - (1 - TRAS_ESC) * e)
    cx, cy = F.centro; dy = -45 * e
    M = np.float32([[sc, 0, cx - sc * cx], [0, sc, cy - sc * cy + dy]])
    return (cv2.warpAffine(a, M, (W, H), flags=cv2.INTER_LINEAR),
            cv2.warpAffine(s_, M, (W, H), flags=cv2.INTER_LINEAR))

def tira_linha(txt, tam):
    """uma linha de texto pré-desenhada (alfa) para o 'muitos'"""
    wd = int(larg(txt, tam)) + 40; hh = int(tam * 1.3)
    st = np.zeros((hh, wd), np.float32); x = 20
    for ch in txt:
        g, adv = glifo(ch, tam); gh, gw = g.shape
        l = int(x + adv / 2 - gw / 2); x += adv
        a, b = max(0, l), min(wd, l + gw)
        if b > a: np.maximum(st[:gh, a:b], g[:, a - l:b - l].astype(np.float32) / 255, out=st[:gh, a:b])
    return st

def linhas_muitos(M):
    L_ = []
    rng = np.random.default_rng(M.get("seed", 7))
    frases = M["frases"]; y = M.get("y0", 60); i = 0
    cx_m, cy_m = M.get("origem", [540, 1050])
    while y < M.get("y1", 1560):
        tam = int(rng.uniform(*M.get("tam", [52, 100])))
        txt = "   ".join(frases[(i + k) % len(frases)] for k in range(8))
        st = tira_linha(txt, tam)
        off = rng.uniform(0, st.shape[1] * 0.4)
        vel = M.get("vel", 40) * (1 if i % 2 else -1) * rng.uniform(0.7, 1.3)
        atraso = M.get("dur", 1.4) * min(1, abs(y + tam * 0.6 - cy_m) / 1000)
        st = por_modo(lambda txt=txt, tam=tam: tira_linha(txt, tam))
        L_.append(dict(st=st, y=int(y), off=off, vel=vel, t=M["t"] + 0.1 + atraso))
        y += tam * M.get("entrelinha", 1.12); i += 1
    return L_

LINHAS_M = linhas_muitos(MUITOS) if MUITOS else []
# "muitos_extra": outras telas cheias (mesmo formato do "muitos", com "t" e "sai") que NÃO apagam o resto:
# ficam atrás da pessoa por baixo de uma frase/bloco que esteja na tela (ex.: "apenas com os meus gestos")
MUITOS_X = [(M, linhas_muitos(M)) for M in CFG.get("muitos_extra", [])]

def muitos_quadro(t, alfa, alfa_s, M=None, LIN=None):
    M = M or MUITOS; LIN = LINHAS_M if LIN is None else LIN
    op_m = M.get("opacidade", 0.9)
    for L in LIN:
        if t < L["t"]: continue
        st = L["st"][MODO]; u = (t - L["t"]) / 0.3
        sc = back(u) if u < 1 else 1.0
        if sc <= 0.02: continue
        hh, wd = st.shape
        x0 = -int(L["off"] + L["vel"] * (t - L["t"])) % max(1, wd // 3) - wd // 3
        if sc != 1.0:
            M = np.float32([[sc, 0, (1 - sc) * W / 2 + x0 * sc], [0, sc, L["y"] + (1 - sc) * hh / 2]])
            a = cv2.warpAffine(st, M, (W, H)) * op_m
            np.maximum(alfa, a, out=alfa); np.maximum(alfa_s, a, out=alfa_s); continue
        a0, a1 = max(0, -x0), min(wd, W - x0)
        y0, y1 = L["y"], min(H, L["y"] + hh)
        if a1 <= a0 or y1 <= y0: continue
        seg = st[:y1 - y0, a0:a1] * op_m
        np.maximum(alfa[y0:y1, x0 + a0:x0 + a1], seg, out=alfa[y0:y1, x0 + a0:x0 + a1])
        np.maximum(alfa_s[y0:y1, x0 + a0:x0 + a1], seg, out=alfa_s[y0:y1, x0 + a0:x0 + a1])

# ---------- túnel de texto ----------
# CFG["tuneis"]: anéis de texto em volta da pessoa, vindo da profundidade em direção à câmera (perspectiva),
# girando; ficam ATRÁS da pessoa (ela fica "dentro" do túnel). Os anéis vão nascendo durante o gesto de
# círculos (g0..g1). Com "tras", o túnel recua como as formas. Campos: cx cy (centro), aspecto (ry/rx),
# r0 (raio na profundidade 1), zmin zmax, aneis, vel (voltas de profundidade/s), giro (graus/s), frases, tam
class Tunel:
    def __init__(s, c):
        s.c = c; s.g0, s.g1 = c["g0"], c["g1"]; s.sai = c.get("sai", 99); s.tras = c.get("tras")
        if MUITOS and s.tras is None and s.g0 < MUITOS["t"]: s.tras = MUITOS["t"]
        s.centro = (c["cx"], c["cy"]); s.maos = c.get("maos", [0, 1])
        s.R0 = c.get("r0", 600); s.tam = c.get("tam", 92)
        s.sprites = [por_modo(lambda fr=fr: s.anel(fr)) for fr in c["frases"]]
    def anel(s, frase):
        R, tam = s.R0, s.tam; M_ = int(R + tam * 1.6); D = 2 * M_
        sp = np.zeros((D, D), np.float32)
        circ = 2 * math.pi * R; un = frase.strip() + "  •  "
        rep = max(1, int(circ / larg(un, tam))); txt = un * rep
        esp = circ / larg(txt, tam); u = 0.0
        for ch in txt:
            g, adv = glifo(ch, tam); meio = u + adv * esp / 2; u += adv * esp
            if ch == " ": continue
            phi = math.pi + meio / R                     # começa à esquerda, sentido horário
            x, y = M_ + R * math.cos(phi), M_ + R * math.sin(phi)
            ang = math.degrees(math.atan2(math.cos(phi), -math.sin(phi)))
            gh, gw = g.shape
            M = cv2.getRotationMatrix2D((gw / 2, gh * 0.8), -ang, 1.0)
            M[0, 2] += x - gw / 2; M[1, 2] += y - gh * 0.8
            np.maximum(sp, cv2.warpAffine(g, M, (D, D)).astype(np.float32) / 255, out=sp)
        return sp
    def desenha(s, t, alfa, alfa_s, alfa_f=None, alfa_sf=None):
        c = s.c
        if t < s.g0 or t > s.sai + 0.45: return
        op_g = 1.0 if t < s.sai else max(0.0, 1 - (t - s.sai) / 0.4)
        if s.tras is not None and t > s.tras:                     # depois de ir pra trás fica mais leve
            op_g *= 1 - (1 - c.get("opacidade_tras", 0.6)) * suave((t - s.tras) / 0.6)
        if c.get("espiral"):
            op_g *= suave((t - s.g0) / c.get("entrada", 0.5))
            frente = alfa_f is not None and (s.tras is None or t < s.tras)
            return s.espiral(t, op_g, alfa, alfa_s, alfa_f if frente else alfa, alfa_sf if frente else alfa_s)
        n = c.get("aneis", 9); zmin, zmax = c.get("zmin", 0.5), c.get("zmax", 7.0)
        vel = c.get("vel", 0.13); asp = c.get("aspecto", 1.15)
        cx, cy = s.centro
        for k in range(n):
            nasce = s.g0 + (s.g1 - s.g0) * 0.85 * k / max(1, n - 1)    # anéis aparecem durante o gesto
            if t < nasce: continue
            p = (k / n + (t - s.g0) * vel) % 1.0
            z = zmax * (zmin / zmax) ** p; sc = 1.0 / z
            op = op_g * suave((t - nasce) / 0.4) * suave(p / 0.18) * suave((1 - p) / 0.12)
            op *= c.get("opacidade", 0.95)
            if op <= 0.01 or sc * s.R0 < 40: continue
            sp = s.sprites[k % len(s.sprites)][MODO]; D = sp.shape[0]
            th = math.radians(c.get("giro", 22) * (1 if k % 2 else -1) * (t - s.g0) + k * 37)
            cs, sn = math.cos(th) * sc, math.sin(th) * sc
            # x' = cx + sc*(R(th) * (p - D/2)), com y esticado (aspecto)
            M = np.float32([[cs, -sn, 0], [sn * asp, cs * asp, 0]])
            M[0, 2] = cx - (M[0, 0] * D / 2 + M[0, 1] * D / 2)
            M[1, 2] = cy - (M[1, 0] * D / 2 + M[1, 1] * D / 2)
            a = cv2.warpAffine(sp, M, (W, H), flags=cv2.INTER_LINEAR) * op
            np.maximum(alfa, a, out=alfa); np.maximum(alfa_s, a, out=alfa_s)

def giro_dedo(d, cx, cy):
    """ângulo (rad, horário na tela, só cresce) que o dedo já deu EM VOLTA DO EIXO DO TÚNEL (cx, cy), em cada quadro.
    d["pontos"] = [[t, x, y], …] ponta do dedo marcada À MÃO quadro a quadro (o rastreio do Vision perde o dedo em
    círculos grandes e rápidos — foi o que deixou o túnel fora de sincronia). Sem "pontos", usa a mão d["mao"] do maos2.npy."""
    tt = np.arange(N) / FPS
    if "pontos" in d:
        P = np.array(d["pontos"], float); tk, xk, yk = P[:, 0], P[:, 1], P[:, 2]
    else:
        p = PS[d.get("mao", 1)]; ok = np.isfinite(p[:, 0]) & (p[:, 1] < d.get("y_descanso", 1450))
        tk, xk, yk = tt[ok], p[ok, 0], p[ok, 1]
    ak = np.unwrap(np.arctan2(yk - cy, xk - cx))
    ang = np.interp(tt, tk, ak)
    t0, t1 = d["t0"], d.get("t1", tk[-1])
    ang0 = float(np.interp(t0, tk, ak))
    A = np.where(tt >= t0, np.maximum(ang - ang0, 0), 0); A[tt > t1] = 0
    return np.maximum.accumulate(A), ang0

def _espiral(s, t, op_g, ab, sb, af, sf):
    """túnel em ESPIRAL 3D (igual ao do Park Güell): frases numa hélice de várias entradas em volta do eixo
    do túnel, saindo minúsculas do fundo (ponto de fuga em cx,cy) e vindo até a câmera em perspectiva.
    Letra mais longe que a pessoa (dist_pessoa, mm) vai atrás dela; mais perto, na frente."""
    c = s.c; Fz = c.get("foco", 1500.0); CX0, CY0 = W / 2, H / 2
    ax, ay = (c["cx"] - CX0) / Fz, (c["cy"] - CY0) / Fz
    PASSO, ZF, ZS = c.get("passo", 6500.0), c.get("z_fundo", 22000.0), c.get("z_sai", 380.0)
    Dp = c.get("dist_pessoa", 1300.0); tam = 200
    if c.get("frente_ate_tras") and af is not ab: Dp = 1e12      # antes do gesto pra trás: tudo NA FRENTE dela
    s_cab = c.get("vel_mm", 6500.0) * (t - s.g0) + c.get("pre_mm", 0.0)
    D = c.get("desenhar")
    # o túnel se DESENHA com o dedo e anda COM o dedo:
    #  1ª volta: a espiral fica parada e a ponta do texto vai exatamente até o ângulo do dedo;
    #  depois: o túnel inteiro gira junto com o dedo (dedo parado = túnel parado) e o resto vai aparecendo.
    if D:
        if not hasattr(s, "_giro"): s._giro = giro_dedo(D, c["cx"], c["cy"])
        if t < D["t0"]: return
        fi = min(int(round(t * FPS)), N - 1)
        Ad, ang0 = s._giro[0][fi], s._giro[1]
        A1 = D.get("volta1", 2 * math.pi); A2 = max(Ad - A1, 0)
        s_cab0 = c.get("pre_mm", 0.0); s_cab = s_cab0 + D.get("sentido", -1) * A2 * PASSO / (2 * math.pi) * D.get("passo_por_volta", 1.0)   # "sentido": 1 = o túnel gira pro outro lado (use se girar contra o dedo)
    for li, (frase, R, Hl, fase) in enumerate(c["linhas_3d"]):
        fase = math.radians(fase); k = Hl / tam
        unid = frase + "   "
        larg_ = [glifo(ch, tam)[1] * k + 0.075 * Hl for ch in unid]
        circ = math.hypot(2 * math.pi * R, PASSO)
        omega, dz = 2 * math.pi / circ, PASSO / circ
        sv = s_cab / dz
        hor = c.get("horario", False)       # True: gira no sentido HORÁRIO na tela (como o dedo); a frase entra
        sg = 1 if hor else -1               # de trás pra frente, para continuar lendo certo (sem espelhar)
        seq = list(zip(unid, larg_))[::-1] if hor else list(zip(unid, larg_))
        if D:
            sh, sh0 = s_cab / dz, s_cab0 / dz
            s_nom = (ZF - D.get("z_dedo", 4000.0)) / dz
            s_d = s_nom + ((sg * (ang0 - (fase + sg * omega * s_nom)) + math.pi) % (2 * math.pi) - math.pi) / omega   # letra que nasce onde o dedo começa
            if D.get("so_linha1") and li != D.get("linha1", 0): continue
            per = sum(larg_) + c.get("intervalo", 2.6) * Hl * 3
            off = (s_d - sh0) % per; sh += off; sh0 += off; sv = sh   # a frase COMEÇA ("O TEXTO…") onde o dedo começa
            u_d = sh0 - s_d; borda = D.get("borda", 0.3)
            frente_ = min(Ad, A1); atras_ = A2 * D.get("mais", 1.0)     # depois da 1ª volta: chegam voltas novas do lado da câmera
            if li != D.get("linha1", li): frente_ = atras_ = A2 * D.get("mais", 1.0)   # 1ª volta só com uma frase (lê melhor)
        while sv > 0:
            pos = sv
            for ch, wl in seq:
                s0 = pos - wl; pos = s0
                if ch == " " or s0 <= 0: continue
                if MODO and base_cor(ch)[1] != MODO: continue
                z0 = ZF - s0 * dz
                if z0 < ZS or z0 > ZF: continue
                if Hl * Fz / z0 < 7: continue
                g, adv = glifo(ch, tam); gh, gw = g.shape
                def P3(sv_, er):
                    th = fase + sg * omega * sv_; zz = ZF - sv_ * dz; rr = R + er
                    return (ax * zz + rr * math.cos(th), ay * zz + rr * math.sin(th), zz)
                if hor: sL = s0 + wl - (wl - gw * k) / 2 - gw * k; sR = sL + gw * k
                else:   sL = s0 + wl; sR = sL - gw * k
                base = -0.30 * tam * k; topo = base + gh * k
                q = [P3(sL, topo), P3(sR, topo), P3(sR, base), P3(sL, base)]
                if min(p[2] for p in q) < 150: continue
                tela = np.float32([[CX0 + Fz * p[0] / p[2], CY0 + Fz * p[1] / p[2]] for p in q])
                if tela[:, 0].max() < -50 or tela[:, 0].min() > W + 50 or tela[:, 1].max() < -50 or tela[:, 1].min() > H + 50: continue
                if np.ptp(tela[:, 0]) > 2600 or np.ptp(tela[:, 1]) > 2600: continue
                a = suave(s0 / 2500.0) * (1 - suave((1100 - z0) / 700)) * op_g
                if "buraco" in c and z0 <= Dp:                # na frente: nada em cima do rosto (buraco em volta da cabeça)
                    bx, by, br = c["buraco"]
                    d_ = math.hypot(tela[:, 0].mean() - bx, (tela[:, 1].mean() - by) * 0.85)
                    a *= suave((d_ - br) / 110)
                if D:                                     # e = quanto esta letra está à frente da 1ª, no sentido do dedo (rad)
                    e = -sg * omega * ((sh - (s0 + wl / 2)) - u_d)
                    a *= suave((frente_ - e) / borda) if e >= 0 else suave((atras_ + e) / borda)
                if a <= 0.01: continue
                x0, y0 = np.floor(tela.min(0)).astype(int); x1, y1 = np.ceil(tela.max(0)).astype(int)
                cx0, cy0, cx1, cy1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
                if cx1 <= cx0 or cy1 <= cy0: continue
                M = cv2.getPerspectiveTransform(np.float32([[0, 0], [gw, 0], [gw, gh], [0, gh]]), tela - np.float32([cx0, cy0]))
                w_ = cv2.warpPerspective(g, M, (cx1 - cx0, cy1 - cy0), flags=cv2.INTER_LINEAR).astype(np.float32) / 255 * a
                A, S_ = (ab, sb) if z0 > Dp else (af, sf)
                np.maximum(A[cy0:cy1, cx0:cx1], w_, out=A[cy0:cy1, cx0:cx1])
                np.maximum(S_[cy0:cy1, cx0:cx1], w_, out=S_[cy0:cy1, cx0:cx1])
            sv = pos - c.get("intervalo", 2.6) * Hl * 3
Tunel.espiral = _espiral

TUNEIS = [Tunel(c) for c in CFG.get("tuneis", [])]

def desenha_forma(F, t, alfa, alfa_s):
    if isinstance(F, Titulo): F.desenha(t, alfa, alfa_s)
    else: forma_quadro(F, t, alfa, alfa_s)

def _elementos(t, novos, alfa, alfa_s, alfa_b, alfa_sb):
    MT = MUITOS["t"] if MUITOS else 1e9
    for T in TUNEIS:                                           # túnel: sempre atrás da pessoa
        if (T.g0 >= MT) != novos: continue
        a = np.zeros((H, W), np.float32); s_ = np.zeros((H, W), np.float32)
        T.desenha(t, a, s_, alfa, alfa_s)
        if T.tras is not None and t >= T.tras: a, s_ = empurra(a, s_, T, min(1, (t - T.tras) / TRAS_DUR))
        np.maximum(alfa_b, a, out=alfa_b); np.maximum(alfa_sb, s_, out=alfa_sb)
    for F in FORMAS:
        if (F.g0 >= MT) != novos: continue
        if F.tras is None:
            desenha_forma(F, t, alfa, alfa_s); continue
        a = np.zeros((H, W), np.float32); s_ = np.zeros((H, W), np.float32)
        desenha_forma(F, t, a, s_)
        if t < F.tras:
            np.maximum(alfa, a, out=alfa); np.maximum(alfa_s, s_, out=alfa_s); continue
        u = (t - F.tras) / TRAS_DUR
        a, s_ = empurra(a, s_, F, min(u, 1))
        if u < 0.3: np.maximum(alfa, a, out=alfa); np.maximum(alfa_s, s_, out=alfa_s)
        else:       np.maximum(alfa_b, a, out=alfa_b); np.maximum(alfa_sb, s_, out=alfa_sb)
    for B in CFG.get("blocos", []):
        if (B["t0"] >= MT) == novos: bloco_quadro(B, t, alfa, alfa_s)
    for D in DIGITAR:
        if (D.get("t0", 0) >= MT) == novos: digitar_quadro(D, t, alfa, alfa_s)

def quadro(f):
    t = f / FPS
    alfa = np.zeros((H, W), np.float32); alfa_s = np.zeros((H, W), np.float32)
    alfa_b = np.zeros((H, W), np.float32); alfa_sb = np.zeros((H, W), np.float32)   # atrás da pessoa
    _elementos(t, False, alfa, alfa_s, alfa_b, alfa_sb)
    if MUITOS and t >= MUITOS["t"]:
        # quando a tela enche, as formas antigas somem (senão embolam com as linhas novas)
        k_ = 1 - suave((t - MUITOS["t"]) / MUITOS.get("some_antigas", 0.8))
        for X in (alfa, alfa_s, alfa_b, alfa_sb): X *= k_
        sai_m = MUITOS.get("sai", 1e9)
        if t < sai_m + 0.6:
            am = np.zeros((H, W), np.float32); sm = np.zeros((H, W), np.float32)
            muitos_quadro(t, am, sm)
            km = 1 - suave((t - sai_m) / 0.6)          # "sai": a tela cheia some antes do próximo gesto
            np.maximum(alfa_b, am * km, out=alfa_b); np.maximum(alfa_sb, sm * km, out=alfa_sb)
    for M2, LIN2 in MUITOS_X:
        if M2["t"] <= t < M2.get("sai", 1e9) + 0.6:
            am = np.zeros((H, W), np.float32); sm = np.zeros((H, W), np.float32)
            muitos_quadro(t, am, sm, M2, LIN2)
            km = (1 - suave((t - M2.get("sai", 1e9)) / 0.6)) * M2.get("opacidade_total", 1.0)
            np.maximum(alfa_b, am * km, out=alfa_b); np.maximum(alfa_sb, sm * km, out=alfa_sb)
    _elementos(t, True, alfa, alfa_s, alfa_b, alfa_sb)
    brilho = np.zeros((H, W), np.float32)                      # luz na ponta das mãos durante o gesto
    if CFG.get("luz_na_mao", True):
        for F in FORMAS:
            if F.g0 <= t <= F.g1:
                for k in F.maos:
                    if np.isfinite(PS[k][f, 0]):
                        cv2.circle(brilho, (int(PS[k][f, 0]), int(PS[k][f, 1])), 10, 1.0, -1, cv2.LINE_AA)
        brilho = cv2.GaussianBlur(brilho, (0, 0), 7) * 0.9
    return alfa, alfa_s, brilho, alfa_b, alfa_sb

MASCARA = CFG.get("mascara", "mascara")
def mascara(f):
    m = cv2.imread(f"{MASCARA}/{f+1:04d}.png", cv2.IMREAD_GRAYSCALE)
    if m is None: return None
    if m.shape != (H, W): m = cv2.resize(m, (W, H))
    lo, faixa = CFG.get("mascara_corte", [0.25, 0.5])      # corte mais baixo = fios de cabelo contam como pessoa
    m = np.clip((m.astype(np.float32) / 255 - lo) / faixa, 0, 1)
    if CFG.get("mascara_dilata"):
        k = int(CFG["mascara_dilata"]) * 2 + 1
        m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    if espelhado(f): m = cv2.flip(m, 1)
    return cv2.GaussianBlur(m, (0, 0), 1.2)

BRANCO = 255.0
def sombrear(im, alfa, alfa_s, B):
    # sombra forte: halo largo + sombra projetada + contorno escuro justo (lê em fundo colorido)
    halo = cv2.GaussianBlur(alfa_s, (0, 0), 14) * 1.6
    proj = np.roll(cv2.GaussianBlur(alfa_s, (0, 0), 5), (7, 4), (0, 1)) * 0.85
    borda = cv2.GaussianBlur(cv2.dilate(alfa_s, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))), (0, 0), 1.2) * 0.7
    sombra = np.clip(np.maximum(np.maximum(halo, proj), borda) * SOMBRA, 0, 0.82)
    im = im * (1 - sombra[..., None])
    return im * (1 - alfa[..., None]) + B * alfa[..., None]

def compor(f, img, crua=False):
    global MODO
    if espelhado(f): img = cv2.flip(img, 1)
    alfa, alfa_s, brilho, alfa_b, alfa_sb = quadro(f)
    cores = []                                         # passadas de cor: só as letras marcadas, pintadas por cima
    for m in USA_COR:
        MODO = m
        try: a_, _, _, ab_, _ = quadro(f)
        finally: MODO = 0
        if a_.any() or ab_.any(): cores.append((COR_VAL[m], a_, ab_))
    im = img.astype(np.float32); B = BRANCO
    if "chao_y" in CFG:                                # nada de texto de trás passando por cima da mesa/chão
        yy = np.arange(H, dtype=np.float32)[:, None]
        corte = np.clip((CFG["chao_y"] - yy) / 25, 0, 1)
        if alfa_b.any(): alfa_b = alfa_b * corte; alfa_sb = alfa_sb * corte
        cores = [(c, a_, ab_ * corte) for c, a_, ab_ in cores]
    if alfa_b.any():                                   # texto atrás: a pessoa volta por cima
        m = mascara(f)
        atras = sombrear(im, alfa_b, alfa_sb, B)
        for c, _, ab_ in cores: atras = atras * (1 - ab_[..., None]) + c * ab_[..., None]
        im = atras if m is None else im * m[..., None] + atras * (1 - m[..., None])
    im = im * (1 - brilho[..., None]) + B * brilho[..., None]
    im = sombrear(im, alfa, alfa_s, B)
    for c, a_, _ in cores: im = im * (1 - a_[..., None]) + c * a_[..., None]
    if crua: return im
    return np.clip(im, 0, 255).astype(np.uint8)

def render_hdr(trc):
    """compõe direto nos valores HLG/PQ do base.mp4 (10 bits, BT.2020), sem passar por SDR.
    Branco do texto = 100% do sinal (HLG): 85% ficava acinzentado."""
    global BRANCO, COR_VAL
    BRANCO = CFG.get("branco_hdr", 1.0) * 255
    COR_VAL = cores_hlg(CFG.get("branco_hdr", 1.0))
    f0, f1, saida = 0, N, "video_mudo.mp4"
    if "--faixa" in sys.argv:                       # render em partes paralelas: --faixa de ate saida.mp4
        i = sys.argv.index("--faixa"); f0, f1, saida = int(sys.argv[i + 1]), min(N, int(sys.argv[i + 2])), sys.argv[i + 3]
    rd = subprocess.Popen(["ffmpeg", "-v", "error", "-i", "base.mp4", "-vf", f"select=between(n\\,{f0}\\,{f1 - 1}),scale=in_range=tv:in_color_matrix=bt2020",
                           "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "bgr48le", "-"], stdout=subprocess.PIPE)
    wr = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr48le", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-vf", "scale=out_range=tv:out_color_matrix=bt2020",
                           "-c:v", "libx265", "-preset", "slow", "-crf", "12", "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1",
                           "-x265-params", f"colorprim=bt2020:transfer={trc}:colormatrix=bt2020nc:range=limited:log-level=error",
                           "-color_primaries", "bt2020", "-color_trc", trc, "-colorspace", "bt2020nc",
                           saida], stdin=subprocess.PIPE)
    tam = W * H * 6
    for f in range(f0, f1):
        buf = rd.stdout.read(tam)
        if len(buf) < tam: break
        img = np.frombuffer(buf, np.uint16).reshape(H, W, 3).astype(np.float32) / 257.0
        wr.stdin.write(np.clip(compor(f, img, crua=True) * 257.0, 0, 65535).astype(np.uint16).tobytes())
        if f % 100 == 0: print(f, "/", N, "(HDR)", flush=True)
    wr.stdin.close(); wr.wait(); rd.kill()

def ler(f): return cv2.imread(f"{QUADROS}/{f+1:04d}.jpg")

if __name__ == "__main__":
    if "--ver" in sys.argv:
        ts = [float(x) for x in sys.argv[sys.argv.index("--ver") + 1:] if not x.startswith("--")]
        ims = [cv2.resize(compor(min(N - 1, int(t * FPS)), ler(min(N - 1, int(t * FPS)))), (432, 768)) for t in ts]
        for im, t in zip(ims, ts):
            cv2.putText(im, f"{t:.1f}s", (12, 40), 0, 1.1, (0, 0, 0), 5); cv2.putText(im, f"{t:.1f}s", (12, 40), 0, 1.1, (255, 255, 255), 2)
        cv2.imwrite("ver.jpg", np.hstack(ims)); print("ver.jpg"); sys.exit()
    if os.path.exists("hdr.txt") and QUADROS == "quadros":
        render_hdr(open("hdr.txt").read().strip()); print("video_mudo.mp4 (HDR)"); sys.exit()
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "14", "-preset", "medium",
                          "-pix_fmt", "yuv420p", "video_mudo.mp4"], stdin=subprocess.PIPE)
    for f in range(N):
        p.stdin.write(compor(f, ler(f)).tobytes())
        if f % 100 == 0: print(f, "/", N, flush=True)
    p.stdin.close(); p.wait()
    print("video_mudo.mp4")
