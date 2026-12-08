"""MURRO: balão de acrílico branco pendurado em 2 fios (cheio de comentários ruins, ou com uma pergunta grande);
a pessoa dá um soco por baixo e ele quebra em poucos BLOCOS grossos que giram em 3D (blocos3d.py), um deles bate
na cabeça dela e quica, os outros deitam no chão; pozinho brilhante, fios soltos balançando, tremida de câmera.
uso (dentro da pasta da cena):  python3 -I <skill>/scripts/murro.py [--stills q1 q2 ...]
Grava pousos.json (quadros em que cada bloco bate no chão) para o audio.py."""
import sys, os, json, math, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import *  # noqa
import blocos3d

C = config(dict(
    video="base.mp4", q0=30, q1=195,
    impacto=73, ponto=[532, 396],               # quadro e ponto onde o punho bate (base do balão)
    cabeca_q=87, cabeca=[735, 872],             # quadro/ponto em que um bloco bate na cabeça (null = nenhum)
    acima_cabeca=95,                            # o bloco bate esse tanto acima do ponto marcado (topo do cabelo)
    caixa=[150, 930, 96, 404], raio=54, rabo=[[596, 652], [640, 456]],
    pergunta="",                                # se preenchida, o balão mostra só essa frase grande
    comentarios=[["anonimo_2931", "isso é fácil, qualquer um faz"],
                 ["critico.de.sofa", "parece feito por IA"],
                 ["zzz_user", "ninguém vai assistir até o fim"]],
    n_blocos=7, chao=[1810, 1890], pernas=[360, 790],
    braco_ate_y=560,                            # a máscara da pessoa só vale acima disso (braço na frente do balão)
))
IMPACTO = C["impacto"]
IMP = np.float32(C["ponto"])
BX0, BX1, BY0, BY1 = C["caixa"]
RAIO = C["raio"]
RABO = tuple(tuple(p) for p in C["rabo"])
FIOS = (BX0 + 100, BX1 - 100)
AVATAR = [((255, 140, 90), (230, 60, 120)), ((90, 170, 255), (120, 90, 230)), ((120, 220, 150), (40, 150, 120))]
SS, PAD = 2, 40
OX, OY = BX0 - PAD, BY0 - PAD
SW, SH = BX1 - BX0 + 2 * PAD, RABO[1][1] - BY0 + 2 * PAD


def forma(d, fill, oy=0):
    k = SS
    d.rounded_rectangle(((BX0 - OX) * k, (BY0 - OY + oy) * k, (BX1 - OX) * k, (BY1 - OY + oy) * k), RAIO * k, fill=fill)
    (a, b), (tx, ty) = RABO
    d.polygon([((a - OX) * k, (BY1 - 2 - OY + oy) * k), ((b - OX) * k, (BY1 - 2 - OY + oy) * k), ((tx - OX) * k, (ty - OY + oy) * k)], fill=fill)


def balao():
    im = Image.new("RGBA", (SW * SS, SH * SS), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    forma(d, (200, 199, 195, 255), oy=12)            # espessura do acrílico
    forma(d, (250, 250, 248, 255))
    g = Image.new("L", im.size, 0)                   # degradê de luz (mais claro em cima) + filete na quina
    ImageDraw.Draw(g).rectangle((0, (BY1 - OY - 120) * SS, SW * SS, SH * SS), fill=255)
    g = g.filter(ImageFilter.GaussianBlur(60 * SS))
    m = Image.new("L", im.size, 0); forma(ImageDraw.Draw(m), 255)
    sh = Image.new("RGBA", im.size, (225, 224, 220, 0)); sh.putalpha(Image.fromarray((np.asarray(g) * (np.asarray(m) / 255) * 0.5).astype(np.uint8)))
    im = Image.alpha_composite(im, sh); d = ImageDraw.Draw(im)
    d.rounded_rectangle(((BX0 - OX + 3) * SS, (BY0 - OY + 2) * SS, (BX1 - OX - 3) * SS, (BY1 - OY - 2) * SS), (RAIO - 3) * SS,
                        outline=(255, 255, 255, 200), width=2 * SS)
    if C["pergunta"]:
        d.text((((BX0 + BX1) / 2 - OX) * SS, ((BY0 + BY1) / 2 - OY - 4) * SS), C["pergunta"], font=fonte(104 * SS, 5),
               fill=(28, 28, 32, 255), anchor="mm")
    else:
        fu, fc = fonte(26 * SS, 2), fonte(37 * SS, 5)
        y = BY0 + 26
        for k, (user, txt) in enumerate(C["comentarios"]):
            c1, c2 = AVATAR[k % len(AVATAR)]
            cx, cy, r = BX0 + 62, y + 44, 30
            av = Image.new("RGBA", (2 * r * SS, 2 * r * SS)); ad = ImageDraw.Draw(av)
            for i in range(2 * r * SS):     # avatar em degradê
                u = i / (2 * r * SS)
                ad.line((0, i, 2 * r * SS, i), fill=tuple(int(c1[j] * (1 - u) + c2[j] * u) for j in range(3)) + (255,))
            mm = Image.new("L", av.size, 0); ImageDraw.Draw(mm).ellipse((0, 0, 2 * r * SS - 1, 2 * r * SS - 1), fill=255); av.putalpha(mm)
            im.alpha_composite(av, ((cx - r - OX) * SS, (cy - r - OY) * SS))
            d = ImageDraw.Draw(im)
            d.text(((BX0 + 110 - OX) * SS, (y + 12 - OY) * SS), user, font=fu, fill=(120, 120, 124, 255))
            d.text(((BX0 + 110 - OX) * SS, (y + 40 - OY) * SS), txt, font=fc, fill=(28, 28, 32, 255))
            hx, hy = BX1 - 62, y + 46     # coraçãozinho
            hp = [(hx + 13 * math.sin(a) ** 3, hy - (11 * math.cos(a) - 4 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)))
                  for a in np.linspace(0, 2 * math.pi, 60)]
            d.line([((x - OX) * SS, (y_ - OY) * SS) for x, y_ in hp], fill=(150, 150, 155, 255), width=3 * SS, joint="curve")
            y += 92
    im = im.resize((SW, SH), Image.LANCZOS)
    return np.asarray(im).astype(np.float32) / 255


BAL = balao()
cab = ((C["cabeca_q"] - IMPACTO) / FPS, np.float32(C["cabeca"])) if C.get("cabeca") else None
BLO = blocos3d.Blocos(BAL, OX, OY, IMP.astype(np.float64), n=C["n_blocos"], cab=cab,
                      chao=tuple(C["chao"]), pernas=tuple(C["pernas"]), acima_cabeca=C["acima_cabeca"])
BAL_SIN = srgb_to_sinal(BAL[..., :3], 1.05)
BAL_A = BAL[..., 3]
SOMBRA = cv2.GaussianBlur(BAL_A, (0, 0), 16)


def tremida(d):
    if d < 0 or d > 0.35: return 0.0, 0.0
    a = 13 * math.exp(-11 * d)
    return a * math.sin(95 * d), a * math.cos(71 * d + 1)


def fios(canvas, q):
    d = (q - IMPACTO) / FPS
    cor = np.float32([0.035, 0.032, 0.03])
    for i, fx in enumerate(FIOS):
        topo = (fx, 0.0)
        if d < 0:
            dx, dy = 2 * math.sin(1.3 * q / FPS), 1.5 * math.sin(1.7 * q / FPS)
            linha(canvas, [topo, (fx + dx, BY0 + dy + 6)], cor, 2.2)
        else:   # soltos: balançam e se enrolam um pouco
            L = BY0 + 6
            ang = (0.32 if i == 0 else -0.28) * math.exp(-1.3 * d) * math.sin(6.5 * d + (0 if i == 0 else 1.1))
            ang += (-0.18 if i == 0 else 0.18) * math.exp(-4 * d) * (1 - math.exp(-20 * d))
            fim = (fx + L * math.sin(ang), L * math.cos(ang) - 14 * (1 - math.exp(-6 * d)))
            meio = ((topo[0] + fim[0]) / 2 + 10 * math.sin(9 * d) * math.exp(-2 * d), fim[1] / 2)
            linha(canvas, [topo, meio, fim], cor, 2.2)


def quadro(f, q):
    t = q / FPS
    d = (q - IMPACTO) / FPS
    canvas = f.copy()
    dx, dy = 2 * math.sin(1.3 * t), 1.5 * math.sin(1.7 * t)
    if d < 0:
        lin = hlg_lin(canvas)              # sombra do balão na parede
        sm = np.zeros((H, W), np.float32)
        x, y = OX + 20 + int(dx), OY + 30 + int(dy)
        sm[y:y + SH, x:x + SW] = SOMBRA[:H - y, :W - x]
        canvas = lin_hlg(lin * (1 - 0.42 * sm[..., None]))
        fios(canvas, q)
        cola(canvas, BAL_SIN, BAL_A, OX + dx, OY + dy)
    else:
        fios(canvas, q)
        cor, al = BLO.camada(d)
        ys_, xs_ = np.nonzero(al > 0.003)
        if len(ys_):
            y0, y1, x0, x1 = ys_.min(), ys_.max() + 1, xs_.min(), xs_.max() + 1
            a = al[y0:y1, x0:x1, None]
            sn = srgb_to_sinal(np.clip(cor[y0:y1, x0:x1], 0, 1), 1.05) + np.clip(cor[y0:y1, x0:x1] - 1, 0, None) * 0.3
            canvas[y0:y1, x0:x1] = canvas[y0:y1, x0:x1] * (1 - a) + sn * a
        for x, y, r, b in BLO.pozinho(d):
            if b < 0.05 or not (0 <= x < W and 0 <= y < H): continue
            cv2.circle(canvas, (int(x), int(y)), max(1, int(round(r))), tuple(float(v) for v in np.clip(canvas[int(y), int(x)] + 0.45 * b, 0, 1)), -1, cv2.LINE_AA)
    m = mascara(q)        # o braço passa na frente do balão (só em cima, perto do soco)
    if m is not None and d < 0.15:
        m[C["braco_ate_y"]:] = 0
        m = cv2.GaussianBlur(m, (0, 0), 1.2)[..., None]
        canvas = canvas * (1 - m) + f * m
    tx, ty = tremida(d)
    if tx or ty:
        canvas = cv2.warpAffine(canvas, np.float32([[1.02, 0, tx - W * 0.01], [0, 1.02, ty - H * 0.01]]), (W, H), borderMode=cv2.BORDER_REFLECT)
    return canvas


if __name__ == "__main__":
    json.dump(dict(pousos=sorted(IMPACTO + p * FPS for p in BLO.pousos)), open("pousos.json", "w"))
    st = args_stills()
    if st: rodar(C["video"], st, quadro)
    else: rodar(C["video"], list(range(C["q0"], C["q1"] + 1)), quadro, saida="video_mudo.mov")
