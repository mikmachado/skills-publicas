"""LUZ: a sala fica escura; a pessoa puxa a cordinha que desce do teto e o balão-luminoso (caixa de luz de acrílico
em forma de balão de mensagem, pendurada por 2 fios) acende piscando como lâmpada fluorescente e ilumina o ambiente.
A conta da cordinha some dentro do punho (rastreado pelo Vision, maos.json) entre `pega` e `solta`.
uso (dentro da pasta da cena):  python3 -I <skill>/scripts/luz.py [--stills q1 q2 ...]"""
import sys, os, json, math, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import *  # noqa
import placa as P

C = config(dict(
    video="base.mp4", q0=45, q1=200,
    linhas=["4 efeitos que", "ninguém pula"], estilo="branco",
    balao=dict(cx=628, topo=262, base=512, rabo=[530, 596, 510], raio=70),
    corda=dict(teto=[300, 0], comprimento=372),       # a conta pendura em teto + comprimento (onde a mão fecha)
    pega=93, solta=110, acende=110,
    maos="maos.json", maos_q0=60,
))
B = C["balao"]
P.configurar(C["linhas"], B["cx"], B["topo"], B["base"], B["rabo"], B.get("raio", 70))
BCX, BTOP, BBOT = P.BCX, P.BTOP, P.BBOT
ANC = np.float32(C["corda"]["teto"])
L_CORDA = C["corda"]["comprimento"]
_x0, _x1 = P.caixa()
FIOS_X = (_x0 + 70, _x1 - 70)
PEGA, SOLTA, ACENDE = C["pega"], C["solta"], C["acende"]

# ---------- punho (Vision): centro da mão mais alta, um pouco abaixo do topo ----------
PUNHO = {}
if os.path.exists(C["maos"]):
    for i, maos in enumerate(json.load(open(C["maos"]))):
        best = None
        for mm in maos:
            pts = [v for v in mm.values() if v[2] > 0.3]
            if len(pts) < 3: continue
            c = np.mean([p[:2] for p in pts], 0); topo = min(p[1] for p in pts)
            if best is None or c[1] < best[0][1]: best = (c, topo)
        if best: PUNHO[C["maos_q0"] + i] = (float(best[0][0]), float(best[1]) + 18)


def punho(q):
    ks = sorted(PUNHO)
    q = min(max(q, ks[0]), ks[-1])
    a = max(k for k in ks if k <= q); b = min(k for k in ks if k >= q)
    if a == b: return np.float32(PUNHO[a])
    u = (q - a) / (b - a)
    return np.float32(PUNHO[a]) * (1 - u) + np.float32(PUNHO[b]) * u


def nivel(t):
    """0 = apagado, 1 = aceso; acende piscando como lâmpada fluorescente."""
    d = t - ACENDE / FPS
    if d < 0: return 0.0
    for fim, v in [(0.05, 1.0), (0.11, 0.12), (0.16, 0.85), (0.24, 0.25), (0.30, 0.7)]:
        if d < fim: return v
    return float(0.7 + 0.3 * min(1, (d - 0.30) / 0.25))


def mola(d, k=5.0, w=14.0):
    return math.exp(-k * d) * math.cos(w * d) if d >= 0 else 0.0


def balanco(t):
    return 1.5 * math.sin(1.3 * t), 1.2 * math.sin(1.7 * t + 0.4)


_PL = P.montar(C["estilo"])
PLACA_OFF, PLACA_ON = _PL["off"], _PL["on"]
MASK_GLOW = cv2.GaussianBlur(_PL["emis"], (0, 0), 40) + 0.6 * cv2.GaussianBlur(_PL["emis"], (0, 0), 9)
SIN_OFF = srgb_to_sinal(PLACA_OFF[..., :3], 1.0)
SIN_ON = srgb_to_sinal(PLACA_ON[..., :3], _PL["ganho"])

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
DIST = np.sqrt((xx - BCX) ** 2 + ((yy - (BTOP + BBOT) / 2) * 0.85) ** 2)
QUEDA = 1 / (1 + (DIST / 520) ** 2)                       # a luz do balão cai com a distância
L_ON = (0.62 + 0.62 * QUEDA)[..., None]
TINTA_ON = 1 + QUEDA[..., None] * _PL["tinta"]
L_OFF = (0.075 * (0.8 + 0.2 * QUEDA))[..., None] * np.float32([0.85, 0.93, 1.12])  # sala escura azulada
GLOW_COR = _PL["cor"]


def cola_sinal(canvas, sin, alfa, dx, dy):
    M = np.float32([[1, 0, dx], [0, 1, dy]])
    hp = sin.shape[0]
    s = cv2.warpAffine(sin, M, (W, hp), flags=cv2.INTER_LINEAR)
    a = cv2.warpAffine(alfa, M, (W, hp), flags=cv2.INTER_LINEAR)[..., None]
    canvas[:hp] = canvas[:hp] * (1 - a) + s * a


def corda(t, q):
    """pontos da cordinha + posição da conta (None quando está dentro da mão)."""
    a = ANC
    if PEGA <= q < SOLTA and PUNHO:
        e = punho(q); conta = None
    else:
        d = t - SOLTA / FPS
        if q < PEGA:
            ang = 0.012 * math.sin(1.9 * t); mola_y = 0
        else:
            ang = 0.10 * math.exp(-1.4 * d) * math.sin(4.2 * d + 0.6)
            mola_y = 125 * mola(d, 5.5, 13.0)
        L = L_CORDA + mola_y
        e = a + np.float32([L * math.sin(ang), L * math.cos(ang)])
        conta = e
    meio = (a + e) / 2
    ts = np.linspace(0, 1, 24)[:, None]
    return (1 - ts) ** 2 * a + 2 * (1 - ts) * ts * meio + ts ** 2 * e, conta


def quadro(sig, q):
    t = q / FPS
    n = nivel(t)
    lin = hlg_lin(sig) * (L_OFF * (1 - n) + L_ON * TINTA_ON * n)
    dx, dy = balanco(t)
    if n > 0:   # brilho do balão espalhando na parede (aditivo, em luz linear)
        g = np.zeros((H, W), np.float32)
        hp = MASK_GLOW.shape[0]
        g[:hp] = cv2.warpAffine(MASK_GLOW, np.float32([[1, 0, dx], [0, 1, dy]]), (W, hp))
        lin = lin + (g * _PL["brilho"] * n)[..., None] * GLOW_COR
    canvas = lin_hlg(lin)
    cor_fio = np.float32([0.05, 0.045, 0.04]) * (1 - n) + np.float32([0.16, 0.11, 0.07]) * n
    for fx in FIOS_X:
        linha(canvas, [(fx + dx * 0.3, 0), (fx + dx, BTOP + dy + 8)], cor_fio, 2.2)
    alfa = PLACA_OFF[..., 3] * (1 - n) + PLACA_ON[..., 3] * n
    sin = (SIN_OFF * (PLACA_OFF[..., 3:4] * (1 - n)) + SIN_ON * (PLACA_ON[..., 3:4] * n)) / np.maximum(alfa[..., None], 1e-4)
    cola_sinal(canvas, sin, alfa, dx, dy)
    pts, conta = corda(t, q)
    linha(canvas, pts, np.float32([0.04, 0.035, 0.03]) * (1 - n) + np.float32([0.10, 0.07, 0.05]) * n, 3.0)
    if conta is not None:   # conta de madeira com brilho vindo do balão
        r = 11
        m = np.zeros((H, W), np.uint8)
        cv2.circle(m, (int(round(conta[0] * 4)), int(round((conta[1] + r) * 4))), r * 4, 255, -1, cv2.LINE_AA, shift=2)
        a = (m.astype(np.float32) / 255)[..., None]
        base = np.float32([0.10, 0.05, 0.02]) * (0.25 + 0.75 * n)
        hl = np.zeros((H, W), np.float32)
        cv2.circle(hl, (int(conta[0] - 3), int(conta[1] + r - 5)), 4, 1.0, -1, cv2.LINE_AA)
        hl = cv2.GaussianBlur(hl, (0, 0), 2)[..., None]
        canvas[:] = canvas * (1 - a) + lin_hlg(base + hl * np.float32([0.5, 0.35, 0.2]) * (0.2 + 0.8 * n)) * a
    return np.clip(canvas, 0, 1)


if __name__ == "__main__":
    st = args_stills()
    if st: rodar(C["video"], st, quadro)
    else: rodar(C["video"], list(range(C["q0"], C["q1"] + 1)), quadro, saida="video_mudo.mov")
