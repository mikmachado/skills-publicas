"""TESOURA: balão de mensagem branco ("Eu não | sei fazer", 10:42 ✓✓) pendurado em 2 fios que seguram só a metade
DIREITA. A tesoura real entra por baixo, o corte sobe junto com a ponta (achada por diferença com a parede limpa),
rasga até o topo e a metade ESQUERDA ("Eu não") cai para o lado e sai da tela; fica a frase positiva "sei fazer"
quicando nos fios. Mão/tesoura/braço passam na frente do balão.
uso (dentro da pasta da cena):  python3 -I <skill>/scripts/tesoura.py [--stills q1 q2 ...]"""
import sys, os, math, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import *  # noqa

C = config(dict(
    video="base.mp4", q0=95, q1=215,
    caixa=[245, 1015, 170, 470], raio=58, rabo=[[540, 615], [595, 560]],
    corte_x=640,                        # x do corte (entre as duas palavras)
    entra=137, rasga=152, fim_rasgo=156,  # ponta chega na base / ponta no alto (rasga até o topo) / partiu
    esquerda="Eu não", direita="sei fazer", hora="10:42", tam_texto=76,
    parede_limpa=[1, 40, 4],            # quadros (1-based: início, fim, passo) SEM mão na frente do balão
    busca_ponta=[400, 900, 700],        # a ponta é procurada em x0..x1 e acima de y
    mao_ate_y=620,                      # a mão/tesoura na frente só vale acima disso
))
BX0, BX1, BY0, BY1 = C["caixa"]
RAIO = C["raio"]
RABO = tuple(tuple(p) for p in C["rabo"])
CUTX = C["corte_x"]
ENTRA, RASGA, FIM_RASGO = C["entra"], C["rasga"], C["fim_rasgo"]
FIOS = (CUTX + 62, BX1 - 72)            # os dois fios seguram só a metade direita
SS, PAD = 2, 30
OX, OY = BX0 - PAD, BY0 - PAD
SW, SH = BX1 - BX0 + 2 * PAD, RABO[1][1] - BY0 + 2 * PAD

_ref = None


def ref():
    global _ref
    if _ref is None:
        a, b, p = C["parede_limpa"]
        _ref = parede_limpa(range(a, b, p))
    return _ref


PONTA = {}


def ponta(q):
    if q in PONTA: return PONTA[q]
    x0, x1, ym = C["busca_ponta"]
    f = cv2.imread(f"quadros/{q + 1:04d}.jpg").astype(np.float32)
    d = np.abs(f - ref()).max(2)[:ym, x0:x1] > 28
    d = cv2.morphologyEx(d.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    ys, xs = np.nonzero(d)
    PONTA[q] = (xs[ys.argmin()] + x0, ys.min()) if len(ys) else None
    return PONTA[q]


def forma(d, fill, oy=0):
    k = SS
    d.rounded_rectangle(((BX0 - OX) * k, (BY0 - OY + oy) * k, (BX1 - OX) * k, (BY1 - OY + oy) * k), RAIO * k, fill=fill)
    (a, b), (tx, ty) = RABO
    d.polygon([((a - OX) * k, (BY1 - 2 - OY + oy) * k), ((b - OX) * k, (BY1 - 2 - OY + oy) * k), ((tx - OX) * k, (ty - OY + oy) * k)], fill=fill)


def balao():
    im = Image.new("RGBA", (SW * SS, SH * SS), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    forma(d, (198, 197, 193, 255), oy=12)
    forma(d, (250, 250, 248, 255))
    g = Image.new("L", im.size, 0)
    ImageDraw.Draw(g).rectangle((0, (BY1 - OY - 120) * SS, SW * SS, SH * SS), fill=255)
    g = g.filter(ImageFilter.GaussianBlur(60 * SS))
    m = Image.new("L", im.size, 0); forma(ImageDraw.Draw(m), 255)
    sh = Image.new("RGBA", im.size, (225, 224, 220, 0)); sh.putalpha(Image.fromarray((np.asarray(g) * (np.asarray(m) / 255) * 0.5).astype(np.uint8)))
    im = Image.alpha_composite(im, sh); d = ImageDraw.Draw(im)
    d.rounded_rectangle(((BX0 - OX + 3) * SS, (BY0 - OY + 2) * SS, (BX1 - OX - 3) * SS, (BY1 - OY - 2) * SS), (RAIO - 3) * SS,
                        outline=(255, 255, 255, 200), width=2 * SS)
    f = fonte(C["tam_texto"] * SS, 5)
    cy = (BY0 + BY1) / 2 - 18
    wl = d.textlength(C["esquerda"], font=f) / SS
    d.text(((CUTX - 20 - wl - OX) * SS, (cy - OY) * SS), C["esquerda"], font=f, fill=(26, 26, 30, 255), anchor="lm")
    d.text(((CUTX + 20 - OX) * SS, (cy - OY) * SS), C["direita"], font=f, fill=(26, 26, 30, 255), anchor="lm")
    if C["hora"]:   # hora + vistos, como mensagem
        d.text(((BX1 - 150 - OX) * SS, (BY1 - 40 - OY) * SS), C["hora"], font=fonte(30 * SS, 2), fill=(140, 140, 146, 255), anchor="lm")
        vx, vy = BX1 - 66, BY1 - 40
        for o in (0, 14):
            d.line([((vx + o - 10 - OX) * SS, (vy - OY) * SS), ((vx + o - 3 - OX) * SS, (vy + 8 - OY) * SS), ((vx + o + 12 - OX) * SS, (vy - 10 - OY) * SS)],
                   fill=(70, 150, 235, 255), width=3 * SS, joint="curve")
    im = im.resize((SW, SH), Image.LANCZOS)
    return np.asarray(im).astype(np.float32) / 255


BAL = balao()
BAL_A = BAL[..., 3]

# linha do corte: sobe com pequenos degraus de cada fechada da tesoura
rng = np.random.default_rng(3)
xc = np.full(SH, CUTX - OX, np.float32)
acc = 0.0
for y in range(SH - 1, -1, -1):
    if y % 23 == 0: acc = np.clip(acc + rng.normal(0, 2.2), -6, 6)
    xc[y] = CUTX - OX + acc + 1.2 * math.sin(y * 0.21)
xx = np.arange(SW)[None, :].astype(np.float32)
LADO_L = np.clip(xc[:, None] - xx + 0.5, 0, 1)
LADO_R = 1 - LADO_L


def metade(lado):
    a = BAL_A * lado
    borda = np.clip(lado - cv2.erode(lado, np.ones((5, 5), np.uint8)), 0, 1) * (np.abs(xx - xc[:, None]) < 4)
    return srgb_to_sinal(BAL[..., :3] * (1 - 0.35 * borda[..., None]), 1.05), a     # filete escuro no corte


SIN_L, A_L = metade(LADO_L)
SIN_R, A_R = metade(LADO_R)
SIN_W = srgb_to_sinal(BAL[..., :3], 1.05)
PIV_R = np.float32([FIOS[1], BY0 + 8])
HINGE = np.float32([CUTX, BY0 + 6])


def frente(q):
    """altura (tela) até onde o corte já subiu."""
    if q < ENTRA: return None
    if q <= RASGA:
        p = ponta(q)
        return min(p[1] if p else BY1, BY1 + 90)
    u = min(1.0, (q - RASGA) / (FIM_RASGO - RASGA))
    y_r = ponta(RASGA)[1]
    return y_r + (BY0 - 20 - y_r) * (u * u)


def queda_esq(q):
    """metade esquerda: gira na dobradiça do topo do corte e cai para a esquerda, saindo da tela."""
    d = (q - FIM_RASGO + 1) / FPS
    if d <= 0: return 0.0, np.float32([0, 0])
    al, t1 = -24.0, 0.11
    if d < t1: return 0.5 * al * d * d, np.float32([0, 0])
    w = al * t1; th1 = 0.5 * al * t1 * t1
    e = d - t1
    return th1 + w * e * 0.8, np.float32([-820 * e - 300 * e * e, -60 * e + 0.5 * 2600 * e * e])


def desenha2(canvas, sin, a, hinge, th, off, luz=1.0):
    c, s = math.cos(th), math.sin(th)
    R = np.float32([[c, -s], [s, c]])
    t = hinge + off - R @ (hinge - np.float32([OX, OY]))
    M = np.hstack([R, t[:, None]]).astype(np.float32)
    aw = cv2.warpAffine(a, M, (W, H)); sw = cv2.warpAffine(sin, M, (W, H)) * luz
    canvas[:] = canvas * (1 - aw[..., None]) + sw * aw[..., None]
    return aw


def sombra_parede(canvas, alfa, off=(20, 30), forca=0.42):
    sm = cv2.GaussianBlur(alfa, (0, 0), 16)
    sm = np.roll(np.roll(sm, off[1], 0), off[0], 1)
    canvas[:] = lin_hlg(hlg_lin(canvas) * (1 - forca * sm[..., None]))


def mascara_frente(q):
    """tesoura + mão + braço na frente do balão: diferença com a parede limpa."""
    if q < ENTRA - 8 or q > FIM_RASGO + 8: return None
    g = cv2.imread(f"quadros/{q + 1:04d}.jpg")
    m = (np.abs(g.astype(np.float32) - ref()).max(2) > 22).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    m = cv2.dilate(m, np.ones((3, 3), np.uint8))
    m[C["mao_ate_y"]:] = 0
    return cv2.GaussianBlur(m.astype(np.float32), (0, 0), 0.9)


def quadro(f, q):
    t = q / FPS
    canvas = f.copy()
    dx, dy = 2 * math.sin(1.3 * t), 1.5 * math.sin(1.7 * t)
    fr = frente(q)
    dq = (q - FIM_RASGO + 1) / FPS
    thL, offL = queda_esq(q)
    if dq > 0: dy += -9 * math.exp(-5 * dq) * math.sin(13 * dq)          # alivia o peso e quica nos fios
    if fr is not None and q <= FIM_RASGO:                                   # cada fechada da tesoura empurra
        dx += 1.6 * math.sin(q * 2.7); dy += -1.2 * abs(math.sin(q * 1.9))
    soltou = q >= FIM_RASGO
    tmp = np.zeros((H, W), np.float32)
    for a, piv, th, o in ((A_L, HINGE, thL, offL), (A_R, PIV_R, 0.0, np.float32([0, 0]))):
        c, s = math.cos(th), math.sin(th); R = np.float32([[c, -s], [s, c]])
        tt = piv + o + np.float32([dx, dy]) - R @ (piv - np.float32([OX, OY]))
        tmp = np.maximum(tmp, cv2.warpAffine(a, np.hstack([R, tt[:, None]]).astype(np.float32), (W, H)))
    sombra_parede(canvas, tmp)
    cor = np.float32([0.035, 0.032, 0.03])
    for fx in FIOS:
        linha(canvas, [(fx + dx * 0.3, 0.0), (fx + dx, BY0 + 8 + dy)], cor, 2.2)
    if fr is not None and not soltou:      # fenda aberta abaixo da frente do corte
        abre = np.zeros((SH, 1), np.float32)
        yl = int(fr - OY)
        if yl < SH: abre[max(0, yl):] = 1
        fenda = np.clip(1 - abre * (np.abs(xx - xc[:, None]) < 1.6), 0, 1)
        g = np.clip((np.arange(SH)[:, None] - (fr - OY)) / 60, 0, 1)
        cola(canvas, SIN_W, BAL_A * (1 - abre), OX + dx, OY + dy)
        cola(canvas, SIN_L, A_L * fenda * abre, OX + dx, OY + dy)
        off = abre * g * 2.5
        sR = SIN_R.copy(); aR2 = A_R * fenda * abre
        for y in range(max(0, yl), SH):
            sh = int(round(off[y, 0]))
            if sh: sR[y] = np.roll(sR[y], sh, 0); aR2[y] = np.roll(aR2[y], sh, 0)
        cola(canvas, sR, aR2, OX + dx, OY + dy)
    elif not soltou:
        cola(canvas, SIN_W, BAL_A, OX + dx, OY + dy)
    else:
        desenha2(canvas, SIN_R, A_R, PIV_R, 0.0, np.float32([dx, dy]))
        aw = desenha2(canvas, SIN_L, A_L, HINGE, thL, offL + np.float32([dx, dy]), luz=1 - 0.12 * abs(math.sin(thL)))
        mk = mascara(q)
        if mk is not None:      # a metade que cai passa atrás do braço/corpo dela
            mk = mk * aw
            canvas[:] = canvas * (1 - mk[..., None]) + f * mk[..., None]
    m = mascara_frente(q)
    if m is not None:
        canvas = canvas * (1 - m[..., None]) + f * m[..., None]
    return canvas


if __name__ == "__main__":
    st = args_stills()
    if st: rodar(C["video"], st, quadro)
    else: rodar(C["video"], list(range(C["q0"], C["q1"] + 1)), quadro, saida="video_mudo.mov")
