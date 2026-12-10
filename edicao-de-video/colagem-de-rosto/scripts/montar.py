# Colagem de rosto em retangulos (ref. principal) + cartao final de letras em arco. Saida HLG 10 bits.
# Uso (sempre a partir da pasta do projeto, que tem projeto.json e cache/):
#   python3 -I montar.py PASTA quadros 0,45,100 previa.jpg   -> grade de quadros para conferir
#   python3 -I montar.py PASTA eventos cache/eventos.json     -> eventos para o som.py
#   python3 -I montar.py PASTA saida/video_sem_som.mp4        -> render completo
import numpy as np, cv2, json, subprocess, sys, functools, os
from PIL import Image, ImageDraw, ImageFont
os.chdir(sys.argv[1]); sys.argv = sys.argv[1:]
W, H, FPS = 1080, 1920, 30
rng = np.random.default_rng(7)
PROJ = json.load(open('projeto.json')); PAP = PROJ['papeis']
if isinstance(PROJ.get('titulo'), str): PROJ['titulo'] = [PROJ['titulo']]
meta = json.load(open('cache/clips/meta.json'))
HDR = meta.pop('_hdr', True)
HIc = {c: np.load(f'cache/clips/{c}_hi.npy', mmap_mode='r') for c in meta}
WDc = {c: np.load(f'cache/clips/{c}_wd.npy', mmap_mode='r') for c in meta}
HI2C = np.float32([[0.5, 0, 318], [0, 0.5, 180], [0, 0, 1]])
SUP = '/System/Library/Fonts/Supplemental/'

# ---------- busto rasgado + papel
xs = np.arange(W)
borda = 930 + 14 * np.sin(xs / 90.0 + 1.3) + cv2.GaussianBlur(rng.normal(0, 22, (1, W)).astype(np.float32), (0, 0), 22)[0] * 4 + cv2.GaussianBlur(rng.normal(0, 3, (1, W)).astype(np.float32), (0, 0), 2)[0] * 2
BUST = np.clip((borda[None, :] - np.arange(H)[:, None]) / 2.0, 0, 1).astype(np.float32)
def papel():
    g = rng.normal(0, 1, (H, W)).astype(np.float32)
    p = 0.665 + cv2.GaussianBlur(g, (0, 0), 140) * 3.2 + cv2.GaussianBlur(g, (0, 0), 14) * 0.10 + cv2.GaussianBlur(g, (0, 0), 1.2) * 0.012
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    v = ((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.75)) ** 2
    return (p - 0.10 * v).astype(np.float32)
PAPEL = papel()
fe = np.ones((1196, 888), np.float32); r = 30
ramp = np.linspace(0, 1, r, dtype=np.float32)
fe[:r] *= ramp[:, None]; fe[-r:] *= ramp[::-1, None]; fe[:, :r] *= ramp[None]; fe[:, -r:] *= ramp[None, ::-1]
FEATH = fe

@functools.lru_cache(maxsize=96)
def matte(c, k):
    return cv2.imread(f'cache/seg_out/{c}_{k:03d}.png', 0).astype(np.float32) / 255 * BUST
def tone(L):
    return np.clip((L - 0.05) / 0.80, 0, 1) ** 1.1 * 0.86
def cam(z, C, O):
    return np.float32([[z, 0, O[0] - z * C[0]], [0, z, O[1] - z * C[1]], [0, 0, 1]])
def warp(img, M3, size=(W, H), interp=cv2.INTER_LINEAR, border=cv2.BORDER_CONSTANT):
    return cv2.warpAffine(img, M3[:2], size, flags=interp, borderMode=border)
def pp(k, n):  # vai e volta dentro do trecho
    k = k % (2 * n - 2); return k if k < n else 2 * n - 2 - k

# ---------- retangulos do rosto (espaco alinhado 1080x1920, olhos em y=440)
SLOTS = {
 'testa': (400, 290, 690, 400), 'bochE': (350, 470, 490, 600), 'bochD': (590, 470, 730, 610),
 'rosto': (385, 335, 700, 690), 'olhos': (370, 385, 710, 490), 'olhoE': (385, 395, 545, 480),
 'olhoD': (535, 390, 700, 485), 'nariz': (480, 440, 610, 560), 'boca': (425, 545, 660, 650), 'queixo': (440, 630, 650, 720),
}
ORDEM = ['rosto', 'testa', 'bochE', 'bochD', 'queixo', 'olhos', 'olhoE', 'olhoD', 'nariz', 'boca']
FITAS = [(395, 505, 470, 519), (610, 372, 700, 386), (455, 655, 560, 668), (520, 300, 600, 312)]
NOMES = list(meta)

# ---------- linha do tempo
S1, S2, S3, S4, S5, S6, S7, S8, FIM = 0, 45, 105, 165, 168, 210, 330, 345, 375
TOTAL = FIM + 100
def fase(f):
    for nome, a in (('fim', FIM), ('limpo', S8), ('sai', S7), ('aberto', S6), ('abre', S5), ('neg', S4), ('boca', S3), ('olhos', S2), ('inicio', S1)):
        if f >= a: return nome
def base_de(f):
    if f < S2: return None
    if f < S3: return (PAP['close1'], 5 + f - S2)
    if f < S4: return (PAP['close2'], 4 + f - S3)
    if f < S5: return (PAP['negativo'], 20 + f - S4)
    if f < S6: return (PAP['abrindo'], 2 + f - S5)
    if f < S7:
        seq = PAP['aberto']; i = (f - S6) // 30
        return (seq[i % len(seq)], 4 + (f - S6) % 30)
    return (PAP['saida'], 12 + f - S7)
def eo(t): t = np.clip(t, 0, 1); return 1 - (1 - t) ** 4
# camera passeando pelo rosto: (quadro de chegada, zoom, ponto no centro da tela)
# cada movimento dura MOV quadros e chega numa batida (120 bpm = 15 quadros); entre eles, deriva lenta
# (quadro de chegada, duracao do movimento, zoom, ponto no centro da tela)
KEYS = [
    (S2, 0, 2.30, 540, 527),    # corte casado: olhos no mesmo lugar da abertura
    (60, 7, 2.40, 470, 395),    # sobe: testa e olho esquerdo
    (75, 7, 2.30, 615, 635),    # desce: boca e queixo, puxado pra direita
    (90, 7, 2.20, 655, 470),    # lado: olho direito e bochecha
    (105, 7, 2.45, 520, 590),   # nariz e boca
    (120, 7, 2.35, 430, 450),   # lado esquerdo
    (135, 7, 2.25, 560, 395),   # topo
    (150, 7, 2.50, 545, 615),   # boca de perto (segura no negativo)
    (S6, S6 - S5, 1.50, 540, 600),  # abre devagar: cabeca com papel em volta
    (240, 9, 1.68, 500, 520),   # deriva pra cima/esquerda
    (270, 9, 1.76, 585, 655),   # pra baixo/direita
    (300, 9, 1.62, 515, 560),
    (330, 9, 1.50, 540, 600),
]
def _pose(i, f):   # pose do trecho i com deriva lenta ate o proximo movimento
    fk, _, z, px, py = KEYS[i]
    fim = KEYS[i + 1][0] - KEYS[i + 1][1] if i + 1 < len(KEYS) else FIM
    u = np.clip((f - fk) / max(1, fim - fk), 0, 1); sg = 1 if i % 2 else -1
    return z * (1 + 0.035 * u), px + 10 * u * sg, py + 7 * u
def camera(f):
    if f < S2: return cam(1.75, (540, 520), (540, 900))
    O = (540, 960)
    i = max(j for j, k in enumerate(KEYS) if f >= k[0] - k[1])
    fk, d = KEYS[i][0], KEYS[i][1]
    if f < fk:   # em movimento: rapido com freio na chegada (o lento usa suavizacao simetrica)
        a = _pose(i - 1, fk - d); b = _pose(i, fk); t = (f - (fk - d)) / d
        e = t * t * (3 - 2 * t) if d > 20 else 1 - (1 - t) ** 4
        z, px, py = [a[j] + (b[j] - a[j]) * e for j in range(3)]
    else:
        z, px, py = _pose(i, f)
    return cam(z, (px, py), O)

def agenda():
    ag = {s: [None] * FIM for s in SLOTS}
    for s in SLOTS:
        f = S2
        while f < S7 + 12:
            rapido = f < S6
            dur = int(rng.integers(3, 7)) if rapido else int(rng.integers(6, 13))
            p_on = (0.35 if s == 'rosto' else 0.8) if rapido else (0.15 if s == 'rosto' else 0.45)
            if rng.random() < p_on:
                bc = base_de(f)[0]
                c = rng.choice([n for n in NOMES if n != bc])
                r0 = np.array(SLOTS[s], np.float32) + rng.normal(0, 9, 4)
                ev = dict(c=c, k0=int(rng.integers(0, meta[c])), r=r0, s=float(rng.uniform(1.0, 1.28)),
                          off=rng.normal(0, 6, 2), g=float(rng.uniform(0.9, 1.1)), f0=f)
                for j in range(f, min(FIM, f + dur)): ag[s][j] = ev
            f += dur
    # saida: os recortes somem um a um
    for i, s in enumerate(ORDEM[::-1]):
        for j in range(int(S7 + i * 1.2), FIM): ag[s][j] = None
    # abertura: so olhos e boca soltos no papel
    eo_ = dict(c=PAP['abertura_olhos'], k0=0, r=np.float32([372, 388, 708, 488]), s=1.0, off=np.zeros(2), g=1.0, f0=0, solto=True)
    eb_ = dict(c=PAP['abertura_boca'], k0=0, r=np.float32([430, 548, 655, 648]), s=1.0, off=np.zeros(2), g=1.0, f0=0, solto=True)
    eo1 = dict(eo_, r=np.float32([372, 388, 548, 488]))
    for j in range(3, 17): ag['olhos'][j] = eo1
    for j in range(17, S2): ag['olhos'][j] = eo_
    for j in range(10, S2): ag['boca'][j] = eb_
    fit = [[(j >= S2 and j < S7 and rng.random() < 0.5) for j in range(FIM)] for _ in FITAS]
    for q in fit:                                  # segura cada estado por alguns quadros
        for j in range(1, FIM):
            if j % 7: q[j] = q[j - 1] and j < S7
    return ag, fit
AG, FIT = agenda()

# ---------- textos
def fonte(nome, tam, idx=0): return ImageFont.truetype(SUP + nome, tam, index=idx)
@functools.lru_cache(maxsize=None)
def texto(txt, nome, tam, idx=0):
    f = fonte(nome, tam, idx); l, t, r_, b = f.getbbox(txt)
    im = Image.new('L', (r_ - l + 8, b - t + 8), 0); ImageDraw.Draw(im).text((4 - l, 4 - t), txt, 255, font=f)
    return np.asarray(im, np.float32) / 255
def por(Y, T, a, x, y, val, tint=None):
    h, w = a.shape; x, y = int(x), int(y)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0: return
    aa = a[y0 - y:y1 - y, x0 - x:x1 - x]
    Y[y0:y1, x0:x1] = Y[y0:y1, x0:x1] * (1 - aa) + val * aa
    if tint is not None: T[y0:y1, x0:x1] = T[y0:y1, x0:x1] * (1 - aa) + tint * aa
LAR_Y, LAR_CB, LAR_CR = 0.52, -0.205, 0.215   # laranja (sinal HLG)
OR = None
def fita(Y, T, txt, x, y, f, f0, f1):
    if not (f0 <= f < f1): return
    a = texto(txt, 'Futura.ttc', 40, 0); h, w = a.shape; pad = 16
    p = eo((f - f0) / 6.0); wv = int((w + 2 * pad) * p)
    bar = np.ones((h + 2 * pad - 8, wv), np.float32)
    por(Y, OR, bar, x, y, LAR_Y, 1.0); T[max(0,y):y + bar.shape[0], max(0,x):x + bar.shape[1]] = 0
    por(Y, OR, a[:, :max(0, wv - pad)], x + pad, y + pad - 4, 0.08, 0.0)
_POS = [(540, 1270, S2 + 4, S3), (60, 520, S3 + 3, S4), (40, 1080, S6 + 4, S6 + 40),
        (600, 700, S6 + 32, S6 + 64), (40, 1200, S6 + 58, S6 + 100), (540, 620, S6 + 92, S7)]
def _cabe(txt, x):   # empurra a tarja para dentro da tela
    w = fonte('Futura.ttc', 40).getlength(txt) + 32
    return int(max(30, min(x, W - 30 - w)))
TAGS = [(t, _cabe(t, p[0]), p[1], p[2], p[3]) for t, p in zip(PROJ['tarjas'], _POS) if t]
def titulo(Y, T, f):
    for f0, txt, y in zip((8, 13, 18), PROJ['titulo'][:3], (1195, 1258, 1321)):
        if f0 <= f < S2:
            t = (f - f0) / 8.0; a = texto(txt, 'Baskerville.ttc', 50, 3)
            if t < 1: a = cv2.GaussianBlur(a, (0, 0), 0.1 + 9 * (1 - t)) * t
            por(Y, T, a, 110 - 30 * (1 - eo(t)), y, 0.12)
    if PROJ.get('topo') and S6 + 4 <= f < FIM:
        t = (f - S6 - 4) / 8.0; a = texto(PROJ['topo'], 'Baskerville.ttc', 46, 3)
        if t < 1: a = cv2.GaussianBlur(a, (0, 0), 0.1 + 9 * (1 - t)) * t
        por(Y, T, a, (W - a.shape[1]) // 2, 150 + 20 * (1 - eo(t)), 0.12)

# ---------- quadro da colagem
def pessoa(Y, T, c, k, A, z):
    k = pp(k, meta[c])
    y = tone(warp(WDc[c][k], A).astype(np.float32) / 65535)
    if z > 1.2:
        Mh = A @ HI2C
        yh = tone(warp(HIc[c][k], Mh, interp=cv2.INTER_CUBIC).astype(np.float32) / 65535); fh = warp(FEATH, Mh)
        y = y * (1 - fh) + yh * fh
    a = warp(matte(c, k), A)
    Y[:] = Y * (1 - a) + y * a; T[:] = np.maximum(T, a)
def recorte(Y, T, ev, f, A):
    c = ev['c']; k = pp(ev['k0'] + f - ev['f0'], meta[c]); r = ev['r']; z = A[0, 0]
    x0, y0 = A[0, 0] * r[0] + A[0, 2], A[1, 1] * r[1] + A[1, 2]; x1, y1 = A[0, 0] * r[2] + A[0, 2], A[1, 1] * r[3] + A[1, 2]
    if ev.get('solto'):  # entrada com estalo
        t = (f - (3 if c == PAP['abertura_olhos'] else 10)) / 6.0; s = 1 + 0.18 * (1 - eo(t)) * np.cos(t * 5) if t < 1.5 else 1
        cx, cy, hw, hh = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 * s * min(1, 0.4 + t), (y1 - y0) / 2 * s * min(1, 0.4 + t)
        x0, x1, y0, y1 = cx - hw, cx + hw, cy - hh, cy + hh
    X0, Y0, X1, Y1 = int(max(0, round(x0))), int(max(0, round(y0))), int(min(W, round(x1))), int(min(H, round(y1)))
    if X1 - X0 < 2 or Y1 - Y0 < 2: return
    s = ev['s']; ctr = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
    Tm = np.float32([[s, 0, ctr[0] * (1 - s) + ev['off'][0]], [0, s, ctr[1] * (1 - s) + ev['off'][1]], [0, 0, 1]])
    Ap = A @ Tm; Ap = Ap.copy(); Ap[0, 2] -= X0; Ap[1, 2] -= Y0; size = (X1 - X0, Y1 - Y0)
    yp = tone(warp(HIc[c][k], Ap @ HI2C, size, cv2.INTER_CUBIC, cv2.BORDER_REPLICATE).astype(np.float32) / 65535 * ev['g'])
    ap = np.ones(size[::-1], np.float32) if ev.get('solto') else warp(matte(c, k), Ap, size)
    # sombra fina de papel
    sy0, sy1 = min(H, Y0 + 5), min(H, Y1 + 5)
    if sy1 > sy0 and not ev.get('solto'): Y[sy0:sy1, X0:X1] *= 1 - 0.10 * ap[:sy1 - sy0]
    Y[Y0:Y1, X0:X1] = Y[Y0:Y1, X0:X1] * (1 - ap) + yp * ap
    T[Y0:Y1, X0:X1] = np.maximum(T[Y0:Y1, X0:X1], ap)
def colagem(f):
    global OR
    Y = PAPEL.copy(); T = np.zeros((H, W), np.float32); OR = np.zeros((H, W), np.float32); A = camera(f); z = A[0, 0]; fa = fase(f)
    b = base_de(f)
    if b: pessoa(Y, T, b[0], b[1], A, z)
    for s in ORDEM:
        ev = AG[s][f]
        if ev is not None: recorte(Y, T, ev, f, A)
    for q, r in zip(FIT, FITAS):
        if q[f]:
            x0, y0, x1, y1 = [int(round(v)) for v in (z * r[0] + A[0, 2], z * r[1] + A[1, 2], z * r[2] + A[0, 2], z * r[3] + A[1, 2])]
            x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
            if x1 > x0 and y1 > y0: Y[y0:y1, x0:x1] = LAR_Y; T[y0:y1, x0:x1] = 0; OR[y0:y1, x0:x1] = 1
    if f - 0.5 >= S2:   # borrao de movimento nos saltos de camera
        A0, A1 = camera(f - 0.5), camera(f + 0.5)
        p = np.float32([540, 960, 1]); d = (A1 @ np.linalg.inv(A0) @ p)[:2] - p[:2]
        L = float(np.hypot(*d)) * 0.45
        if L > 2.5:
            n = int(min(35, L)) | 1; k = np.zeros((n, n), np.float32); c = n // 2
            ang = np.arctan2(d[1], d[0])
            cv2.line(k, (int(round(c - np.cos(ang) * c)), int(round(c - np.sin(ang) * c))),
                     (int(round(c + np.cos(ang) * c)), int(round(c + np.sin(ang) * c))), 1.0, 1)
            k /= k.sum(); Y = cv2.filter2D(Y, -1, k); T = cv2.filter2D(T, -1, k); OR = cv2.filter2D(OR, -1, k)
    titulo(Y, T, f)
    for txt, x, y, f0, f1 in TAGS: fita(Y, T, txt, x, y, f, f0, f1)
    Y += rng.normal(0, 0.011, (H, W)).astype(np.float32)
    w = np.clip(Y * 2.5, 0, 1) * np.clip((1 - Y) * 4, 0, 1)
    Cb = T * 0.014 * w + (1 - T) * 0.003; Cr = -T * 0.040 * w + (1 - T) * 0.006
    Cb = Cb * (1 - OR) + LAR_CB * OR; Cr = Cr * (1 - OR) + LAR_CR * OR
    if fa == 'neg':
        Y = np.clip(0.80 - 0.85 * Y, 0, 1); Cb = Cb * 0 + 0.02; Cr = Cr * 0 + 0.012
    return Y, Cb, Cr

# ---------- cartao final: "!" cai, gira e vai pro fim da frase, letras abrem em arco e caem na linha
FRASE = PROJ['final'].strip()
if not FRASE.endswith('!'): FRASE += '!'
def prep_final():
    tam = 124
    while fonte('Futura.ttc', tam, 2).getlength(FRASE) > 900: tam -= 2
    fo = fonte('Futura.ttc', tam, 2); x = (W - fo.getlength(FRASE)) / 2; gl = []
    for i, ch in enumerate(FRASE):
        adv = fo.getlength(FRASE[:i + 1]) - fo.getlength(FRASE[:i])
        if ch != ' ':
            im = Image.new('L', (260, 260), 0); ImageDraw.Draw(im).text((130, 170), ch, 255, font=fo, anchor='ms')
            gl.append((np.asarray(im, np.float32) / 255, x + adv / 2))
        x += adv
    im = Image.new('L', (260, 260), 0); ImageDraw.Draw(im).text((130, 170), '!', 255, font=fo, anchor='ms')
    return gl, np.asarray(im, np.float32) / 255, tam
GL, EXCL, TAM = prep_final()
BASEY = 960
def glifo(A, sp, px, py, ang, s, ancora=(130, 170)):
    c, sn = np.cos(ang) * s, np.sin(ang) * s; ax, ay = ancora
    M = np.float32([[c, -sn, px - (c * ax - sn * ay)], [sn, c, py - (sn * ax + c * ay)]])
    A[:] = np.maximum(A, cv2.warpAffine(sp, M, (W, H), flags=cv2.INTER_LINEAR))
def quique(t):
    t = np.clip(t, 0, 1); return 1 - (1 - t) ** 3 * np.cos(t * 7.5)
def final(g):
    A = np.zeros((H, W), np.float32); x0 = GL[0][1]; xn = GL[-1][1]; n = len(GL); meio = TAM * 0.36
    if g < 10:      # queda
        t = g / 7.0; y = -200 + (BASEY + 200) * min(1, t) ** 2
        if g >= 7: y = BASEY - 26 * np.sin((g - 7) / 3 * np.pi)
        glifo(A, EXCL, 540, y, 0, 1)
        if g < 7: A = cv2.blur(A, (1, int(6 + 90 * t)))
        vermelho_fundo = False
    elif g < 18:    # da uma volta inteira e desliza para o fim da frase (vira o ponto de exclamacao)
        e = eo((g - 10) / 8.0); px = 540 + (xn - 540) * e
        glifo(A, EXCL, px, BASEY - meio, 2 * np.pi * e, 1, ancora=(130, 170 - meio))
        vermelho_fundo = g < 15
    else:           # letras saem do "!" em arco para a esquerda e quicam na linha
        t = g - 18; ab = eo(t / 12.0); R = (xn - x0) / 2
        for i, (sp, xf) in enumerate(GL):
            if i == n - 1:
                glifo(A, sp, xf, BASEY, 0, 1); continue
            u = 0.12 + 0.88 * (xn - xf) / (xn - x0); phi = np.pi - np.pi * u * ab
            ax, ay = xn - R - R * np.cos(phi), BASEY - R * 0.62 * np.sin(phi)
            e = quique((t - (9 + i * 0.9)) / 11.0)
            s = (0.25 + 0.75 * ab * (0.35 + 0.65 * u)) * (1 - min(1, e)) + min(1, e)
            rot = -(np.pi / 2 - phi) * (1 - np.clip(e, 0, 1))
            glifo(A, sp, ax + (xf - ax) * e, ay + (BASEY - ay) * e, rot, max(0.05, s))
        vermelho_fundo = t >= 13
    # paleta da colagem: papel cinza texturizado x grafite esverdeado (mesmo tom da pele)
    escuro = vermelho_fundo
    GRAF = PAPEL * 0.16 + 0.03
    BG = GRAF if escuro else PAPEL
    FG = LAR_Y if escuro else 0.10
    Y = BG * (1 - A) + FG * A + rng.normal(0, 0.011, (H, W)).astype(np.float32)
    if escuro:
        Cb = 0.010 * (1 - A) + LAR_CB * A; Cr = -0.022 * (1 - A) + LAR_CR * A
    else:
        Cb = 0.003 * (1 - A) + 0.010 * A; Cr = 0.006 * (1 - A) - 0.022 * A
    return Y, np.asarray(Cb, np.float32) + 0 * Y, np.asarray(Cr, np.float32) + 0 * Y

def quadro(f):
    return colagem(f) if f < FIM else final(f - FIM)
def previa(Y, Cb, Cr):
    R = Y + 1.4746 * Cr; B = Y + 1.8814 * Cb; G = (Y - 0.2627 * R - 0.0593 * B) / 0.678
    return (np.clip(np.dstack([B, G, R]), 0, 1) * 255).astype(np.uint8)

if len(sys.argv) > 2 and sys.argv[1] == 'eventos':
    ev = dict(fps=FPS, total=TOTAL, fim=FIM, S=[S1, S2, S3, S4, S5, S6, S7, S8],
              pops=[3, 10, 17], titulo=[8, 13, S6 + 4], nletras=len(GL),
              movs=[[k[0], k[1]] for k in KEYS[1:]],
              tags=[t[3] for t in TAGS],
              trocas=[], somem=[], fitas=[])
    for f in range(S2, FIM):
        n = sum(1 for s in SLOTS if AG[s][f] is not None and AG[s][f] is not AG[s][f - 1])
        m = sum(1 for s in SLOTS if AG[s][f] is None and AG[s][f - 1] is not None)
        if n: ev['trocas'].append([f, n])
        if m and f >= S7: ev['somem'].append([f, m])
        if any(q[f] and not q[f - 1] for q in FIT): ev['fitas'].append(f)
    json.dump(ev, open(sys.argv[2], 'w')); print(json.dumps({k: (v if not isinstance(v, list) or len(v) < 20 else len(v)) for k, v in ev.items()}))
elif len(sys.argv) > 2 and sys.argv[1] == 'quadros':
    fs = [int(v) for v in sys.argv[2].split(',')]
    # a agenda usa o mesmo gerador do grao: os quadros de previa nao batem pixel a pixel com o grao final, so o grao
    ims = [cv2.resize(previa(*quadro(f)), (360, 640), interpolation=cv2.INTER_AREA) for f in fs]
    for im, f in zip(ims, fs): cv2.putText(im, str(f), (8, 30), 0, 0.9, (0, 220, 255), 2)
    cols = 7; rows = [np.hstack(ims[i:i + cols] + [np.zeros_like(ims[0])] * (cols - len(ims[i:i + cols]))) for i in range(0, len(ims), cols)]
    cv2.imwrite(sys.argv[3], np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])
else:
    out = sys.argv[1]
    cor = (['-x265-params', 'colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc:range=limited:log-level=error',
            '-color_primaries', 'bt2020', '-color_trc', 'arib-std-b67', '-colorspace', 'bt2020nc'] if HDR else
           ['-x265-params', 'colorprim=bt709:transfer=bt709:colormatrix=bt709:range=limited:log-level=error',
            '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709'])
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'yuv444p10le', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
        '-c:v', 'libx265', '-pix_fmt', 'yuv420p10le', '-crf', '15', '-preset', 'medium'] + cor + ['-tag:v', 'hvc1', out], stdin=subprocess.PIPE)
    for f in range(TOTAL):
        Y, Cb, Cr = quadro(f)
        pl = [np.clip(64 + 876 * Y, 64, 940), np.clip(512 + 896 * Cb, 64, 960), np.clip(512 + 896 * Cr, 64, 960)]
        p.stdin.write(np.stack(pl).astype('<u2').tobytes())
        if f % 30 == 0: print('quadro', f, '/', TOTAL, flush=True)
    p.stdin.close(); p.wait(); print('ok', out)
