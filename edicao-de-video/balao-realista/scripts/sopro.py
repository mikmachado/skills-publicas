"""SOPRO: a pessoa "sopra" por uma canetinha/canudo e um balão-card de vinil (card de comentário com "IDEIA") enche
com a BOCA PRESA NA PONTA da canetinha (rastreada quadro a quadro, caneta.json). Enche na frente do rosto em 9
sopros (trecho acelerado), solta quando ela tira a caneta, sobe e assenta ATRÁS dela (máscara da pessoa), com
fitinha; ela estoura com a caneta: flash, pedaços de vinil e 320 confetes que caem e ficam no chão.
uso (dentro da pasta da cena):  python3 -I <skill>/scripts/sopro.py [--stills i1 i2 ...]   (i = quadro de SAÍDA)
Grava tempos.json (sobe, pop, n) para o audio.py."""
import sys, os, math, json, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import *  # noqa
import chatbal

C = config(dict(
    video="base.mp4",
    trechos=[[18, 220, 3], [222, 344, 3], [346, 459, 1]],   # [início, fim, passo]: passo 3 = 3x mais rápido
    inicio=24, solta=210, estouro=358,       # quadros do vídeo: começa a encher / tira a caneta / a caneta estoura
    caneta="caneta.json", caneta_faixa=[23, 211], caneta_offset=[0, 16],
    alto=[570, 640], alvo=[560, 880],        # bico do balão: ponto alto da subida e onde assenta (atrás da cabeça)
    escala=1.05, n_sopros=9,
    texto="IDEIA", subtexto="Escreva algo...",
    chao=[1872, 1914], pernas=[285, 830],
    mao_frente=[348, 368], parede_limpa=[240, 340, 10], mao_ate_y=640,   # a mão que estoura passa na frente
))
chatbal.configurar(C["texto"], C["subtexto"])
SRCQ = [q for a, b, p in C["trechos"] for q in range(a, b + 1, p)]
N = len(SRCQ)
I_SOBE = SRCQ.index(C["solta"])
I_INI = SRCQ.index(C["inicio"])
I_POP = SRCQ.index(C["estouro"])
ALVO_BICO = np.float32(C["alvo"])
ALTO_BICO = np.float32(C["alto"])
ESC_F = C["escala"]
CORPO = np.float32([0, -chatbal.R]) * ESC_F
GANHO = 1.25
G = 1600.0

a0, a1 = C["caneta_faixa"]
_cj = json.load(open(C["caneta"]))
_cp = np.float32([_cj[str(n)][:2] if _cj.get(str(n)) else [np.nan, np.nan] for n in range(a0, a1 + 1)])
for k in range(2):   # preenche buracos do rastreio e suaviza
    v = _cp[:, k]; ok = ~np.isnan(v)
    _cp[:, k] = np.interp(np.arange(len(v)), np.nonzero(ok)[0], v[ok])
_cp = np.stack([np.convolve(np.pad(_cp[:, k], 4, mode="edge"), cv2.getGaussianKernel(9, 1.5)[:, 0], "valid") for k in range(2)], 1)


def caneta(q):
    return _cp[int(np.clip(q + 1, a0, a1)) - a0]


rng = np.random.default_rng(11)


def sai(u):
    u = min(max(u, 0.0), 1.0); return 1 - (1 - u) ** 3


def rot(a): return np.float32([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])


def cola_rot(canvas, rgba_sin, a, ponto_sprite, ponto_tela, ang, esc=1.0):
    """cola o sprite girado `ang` com ponto_sprite caindo em ponto_tela."""
    R = rot(ang) * esc
    t = np.float32(ponto_tela) - R @ np.float32(ponto_sprite)
    M = np.hstack([R, t[:, None]]).astype(np.float32)
    h, w = a.shape
    cant = (R @ np.float32([[0, w, 0, w], [0, 0, h, h]])).T + t
    x0, y0 = np.maximum(np.floor(cant.min(0)).astype(int) - 2, 0)
    x1, y1 = np.minimum(np.ceil(cant.max(0)).astype(int) + 2, [W, H])
    if x1 <= x0 or y1 <= y0: return
    M[:, 2] -= [x0, y0]
    aw = cv2.warpAffine(a, M, (x1 - x0, y1 - y0))
    sw = cv2.warpAffine(rgba_sin, M, (x1 - x0, y1 - y0))
    canvas[y0:y1, x0:x1] = canvas[y0:y1, x0:x1] * (1 - aw[..., None]) + sw * aw[..., None]


_cache = {}


def balao(inf):
    k = round(inf, 2)
    if k not in _cache:
        s, bico = chatbal.sprite(k)
        _cache[k] = (srgb_to_sinal(np.clip(s[..., :3], 0, 1), GANHO) + np.clip(s[..., :3] - 1, 0, None) * 0.25, s[..., 3], bico)
    return _cache[k]


def estado(i):
    """(bico na tela, ângulo, inflar, preso_na_caneta, escala, atrás_dela 0..1)."""
    t = i / FPS
    if i < I_SOBE:
        u = max(0.0, (i - I_INI) / (I_SOBE - I_INI))
        n = C["n_sopros"]; x = u * n; deg = math.floor(x) + sai((x - math.floor(x)) / 0.55)   # degraus: um por sopro
        inf = min(1.0, deg / n)
        p = caneta(SRCQ[i]) + np.float32(C["caneta_offset"])      # a boca do balão engole a ponta da caneta
        return p, 0.04 * math.sin(t * 5), inf, True, ESC_F * (0.30 + 0.70 * inf ** 0.85), 0.0
    s0 = estado(I_SOBE - 1)[0]
    v1 = sai((i - I_SOBE) / 26)
    v2 = sai((i - I_SOBE - 18) / 26)
    p = s0 + (ALTO_BICO - s0) * v1
    p = p + (ALVO_BICO - ALTO_BICO) * v2 + np.float32([8 * math.sin(t * 2.0), 6 * math.sin(t * 2.7)])
    atras = float(np.clip((i - I_SOBE - 12) / 6, 0, 1))
    return p, 0.05 * math.sin(t * 1.6 + 0.5), 1.0, False, ESC_F * (1 + 0.03 * v2), atras


# ---------- confete ----------
CORES = np.float32([[255, 72, 150], [255, 196, 64], [250, 250, 245], [176, 132, 255], [110, 205, 255], [255, 120, 90]]) / 255
NC = 320
PERNAS = tuple(C["pernas"]); CHAO = tuple(C["chao"])
DT = 1 / 240


def simula_confete():
    c0 = ALVO_BICO + CORPO
    ang = rng.uniform(0, 2 * math.pi, NC)
    r = np.sqrt(rng.random(NC))
    p = c0 + np.stack([np.cos(ang) * r * 270, np.sin(ang) * r * 270], 1)
    vel = np.stack([np.cos(ang), np.sin(ang) * 0.9 - 0.35], 1) * rng.uniform(250, 1300, (NC, 1))
    k = rng.uniform(1.9, 2.9, NC)                      # arrasto (papel)
    sway = rng.uniform(15, 45, NC); fw = rng.uniform(5, 11, NC); ph = rng.uniform(0, 6.3, NC)
    alvo_y = rng.uniform(*CHAO, NC)
    T = int(5.0 / DT); passo = int(1 / (FPS * DT))
    est = []
    parado = np.zeros(NC, bool); pouso = np.full(NC, np.nan)
    for i in range(T):
        tt = i * DT
        a = np.stack([np.zeros(NC), np.full(NC, G)], 1) - k[:, None] * vel
        vel = np.where(parado[:, None], 0, vel + a * DT)
        p = p + vel * DT
        xs = p[:, 0] + sway * np.sin(fw * tt + ph) * (1 - np.exp(-2 * tt))
        chega = (~parado) & (p[:, 1] >= alvo_y) & ((xs < PERNAS[0]) | (xs > PERNAS[1])) & (xs > -10) & (xs < W + 10)
        p[chega, 1] = alvo_y[chega]; parado |= chega; pouso[chega] = tt
        if i % passo == 0:
            est.append((np.stack([np.where(parado, p[:, 0] + sway * np.sin(fw * pouso + ph) * (1 - np.exp(-2 * pouso)), xs), p[:, 1]], 1).copy(), parado.copy()))
    return est, pouso


EST_C, POUSO_C = simula_confete()
FORMA = rng.integers(0, 3, NC)          # 0 retângulo, 1 quadrado, 2 bolinha
TAM_C = rng.uniform(9, 17, NC)
GIRO = rng.uniform(-14, 14, NC); FLIP = rng.uniform(4, 12, NC); PH2 = rng.uniform(0, 6.3, NC); ANG_F = rng.uniform(0, 3.14, NC)
COR_I = rng.integers(0, len(CORES), NC)
PEDACOS = []
for _ in range(7):
    a = rng.uniform(0, 2 * math.pi)
    PEDACOS.append(dict(p0=np.float32([math.cos(a), math.sin(a)]) * rng.uniform(40, 120), v=np.float32([math.cos(a), math.sin(a) - 0.4]) * rng.uniform(300, 700),
                        L=rng.uniform(40, 80), Wd=rng.uniform(16, 30), w=rng.uniform(-10, 10), ph=rng.uniform(0, 6)))


def desenha_confete(canvas, d):
    i = int(round(d * FPS))
    if i < 0: return
    pos, parado = EST_C[min(i, len(EST_C) - 1)]
    cor_img = np.zeros((H, W, 3), np.uint8); alfa = np.zeros((H, W), np.uint8)
    for j in np.argsort(parado):            # os do chão primeiro (atrás)
        x, y = pos[j]
        if y > H + 20 or x < -20 or x > W + 20: continue
        s = TAM_C[j]
        if parado[j]:
            fl, ang, sy, luz = 1.0, ANG_F[j], 0.35, 0.8
        else:
            fl = math.cos(FLIP[j] * d + PH2[j]); ang = GIRO[j] * d + PH2[j]; sy = 1.0
            luz = 0.65 + 0.35 * abs(fl) + 0.3 * abs(fl) ** 20
        c = tuple(int(v) for v in np.clip(CORES[COR_I[j]] * luz * 255, 0, 255))
        if FORMA[j] == 2:
            ax = (max(1, int(s * 0.45 * (abs(fl) if not parado[j] else 1))), max(1, int(s * 0.45 * sy)))
            cv2.ellipse(cor_img, (int(x), int(y)), ax, math.degrees(ang), 0, 360, c, -1, cv2.LINE_AA)
            cv2.ellipse(alfa, (int(x), int(y)), ax, math.degrees(ang), 0, 360, 255, -1, cv2.LINE_AA)
        else:
            w_, h_ = (s, s * 0.6) if FORMA[j] == 0 else (s * 0.8, s * 0.8)
            h_ = h_ * max(abs(fl), 0.12) * sy
            ca, sa = math.cos(ang), math.sin(ang)
            pts = np.float32([[-w_ / 2, -h_ / 2], [w_ / 2, -h_ / 2], [w_ / 2, h_ / 2], [-w_ / 2, h_ / 2]])
            pi = np.int32((pts @ np.float32([[ca, sa], [-sa, ca * sy]]) + [x, y]) * 4)
            cv2.fillPoly(cor_img, [pi], c, cv2.LINE_AA, shift=2); cv2.fillPoly(alfa, [pi], 255, cv2.LINE_AA, shift=2)
    ys, xs = np.nonzero(alfa)
    if not len(ys): return
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    a = alfa[y0:y1, x0:x1].astype(np.float32)[..., None] / 255
    canvas[y0:y1, x0:x1] = canvas[y0:y1, x0:x1] * (1 - a) + srgb_to_sinal(cor_img[y0:y1, x0:x1].astype(np.float32) / 255, 1.05) * a


def desenha_pedacos(canvas, c, d):
    for t in PEDACOS:
        p = c + t["p0"] + t["v"] * d * math.exp(-1.5 * d) + np.float32([0, 1200 * d * d * 0.5])
        if p[1] > H + 50: continue
        ang = t["w"] * d + t["ph"]; ca, sa = math.cos(ang), math.sin(ang)
        L, hw = t["L"], t["Wd"] / 2
        pts = np.float32([[-L / 2, -hw * 0.4], [-L / 6, -hw], [L / 2, -hw * 0.6], [L / 3, hw * 0.3], [-L / 4, hw], [-L / 2, hw * 0.2]])
        pts = pts @ np.float32([[ca, sa], [-sa, ca]]) + p
        m = np.zeros((H, W), np.uint8); cv2.fillPoly(m, [np.int32(pts * 4)], 255, cv2.LINE_AA, shift=2)
        x0, y0 = np.maximum(pts.min(0).astype(int) - 2, 0); x1, y1 = np.minimum(pts.max(0).astype(int) + 3, [W, H])
        if x1 <= x0 or y1 <= y0: continue
        a = (m[y0:y1, x0:x1].astype(np.float32) / 255)[..., None]
        canvas[y0:y1, x0:x1] = canvas[y0:y1, x0:x1] * (1 - a) + srgb_to_sinal(np.float32([[[0.86, 0.86, 0.88]]]), 1.0) * a


def fita(canvas, bico, t, d_queda=None):
    pts = []
    for k in range(40):
        s = k / 39
        x = bico[0] + 14 * math.sin(s * 9 + t * 3) * s + 18 * math.sin(t * 1.3 + s * 2) * s
        y = bico[1] + 8 + s * 300
        if d_queda is not None:
            y += 1500 * d_queda * d_queda * 0.5; x += 40 * d_queda * s
        pts.append((x, y))
    linha(canvas, pts, np.float32([0.85, 0.83, 0.86]), 2.6)
    linha(canvas, [(p[0] + 1, p[1]) for p in pts], np.float32([0.55, 0.53, 0.56]), 1.0, alfa=0.6)


_ref = None


def mascara_frente(q):
    global _ref
    a, b = C["mao_frente"]
    if not (a <= q <= b): return None
    if _ref is None: _ref = parede_limpa(range(*C["parede_limpa"]))
    g = cv2.imread(f"quadros/{q + 1:04d}.jpg").astype(np.float32)
    m = (np.abs(g - _ref).max(2) > 24).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    m = cv2.dilate(m, np.ones((3, 3), np.uint8)); m[C["mao_ate_y"]:] = 0
    return cv2.GaussianBlur(m.astype(np.float32), (0, 0), 0.9)


def quadro(f, q):
    i = SRCQ.index(q)
    t = i / FPS
    canvas = f.copy()
    if I_INI <= i < I_POP:
        bico, ang, inf, preso, esc, atras = estado(i)
        sin, a, bp = balao(inf)
        if not preso:
            R = rot(ang) * esc; tt = bico - R @ np.float32(bp) + np.float32([24, 36])     # sombra na parede
            sm = cv2.GaussianBlur(cv2.warpAffine(a, np.hstack([R, tt[:, None]]).astype(np.float32), (W, H)), (0, 0), 20)
            canvas = lin_hlg(hlg_lin(canvas) * (1 - 0.3 * sm[..., None]))
            fita(canvas, bico, t)
            m = mascara(q)          # a fitinha fica atrás dela
            if m is not None:
                canvas = canvas * (1 - m[..., None]) + f * m[..., None]
        cola_rot(canvas, sin, a, np.float32(bp), bico, ang, esc * (1.02 if i >= I_POP - 2 else 1.0))
        if atras > 0:
            m = mascara(q)
            if m is not None:
                m = cv2.GaussianBlur(m, (0, 0), 1.0)[..., None] * atras
                canvas = canvas * (1 - m) + f * m
    elif i >= I_POP:
        d = (i - I_POP) / FPS
        bico, ang, _, _, esc_p, _ = estado(I_POP)
        centro = bico + np.float32([0, -chatbal.R]) * esc_p
        fita(canvas, bico, t, d_queda=d)
        if d < 0.08:            # flash do estouro
            fl = np.zeros((520, 520), np.float32); cv2.circle(fl, (260, 260), 170, 1, -1)
            fl = cv2.GaussianBlur(fl, (0, 0), 50) * (1 - d / 0.08) * 0.55
            y0, x0 = int(centro[1] - 260), int(centro[0] - 260)
            ys, xs = slice(max(0, y0), y0 + 520), slice(max(0, x0), x0 + 520)
            sub = fl[max(0, -y0):, max(0, -x0):][:canvas[ys, xs].shape[0], :canvas[ys, xs].shape[1]]
            canvas[ys, xs] = canvas[ys, xs] * (1 - sub[..., None]) + 0.92 * sub[..., None]
        desenha_pedacos(canvas, centro, d)
        desenha_confete(canvas, d)
    m = mascara_frente(q)
    if m is not None and i < I_POP + 4:
        canvas = canvas * (1 - m[..., None]) + f * m[..., None]
    return canvas


if __name__ == "__main__":
    json.dump(dict(pop=I_POP, sobe=I_SOBE, n=N, n_sopros=C["n_sopros"]), open("tempos.json", "w"))
    st = args_stills()
    if st: rodar(C["video"], sorted(SRCQ[i] for i in st), quadro)
    else: rodar(C["video"], SRCQ, quadro, saida="video_mudo.mov")
