"""LENTE: uma notificação de vidro fosco ("Reels · agora / Seu Reels teve 12 visualizações") está NA LENTE, na frente
de tudo, desde o 1º quadro. A pessoa limpa a câmera com a manga e a notificação some em faixas seguindo o movimento
real do braço (diferença entre quadros, só manchas grandes), deixando uma mancha leve.
uso (dentro da pasta da cena):  python3 -I <skill>/scripts/lente.py [--stills q1 q2 ...]
Grava esfrega.json (intensidade da esfregada por quadro) para o audio.py."""
import sys, os, json, numpy as np, cv2
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import *  # noqa

C = config(dict(
    video="base.mp4", q0=0, q1=178,
    caixa=[118, 962, 852, 1078], raio=46,       # onde a notificação fica (em cima do rosto)
    app="Reels", quando="agora",
    titulo="Seu Reels teve 12 visualizações", sub="Toque para ver os detalhes",
    limpa=22,                                   # quadro em que a manga começa a esfregar
    sumir=150,                                  # a partir daqui o restinho some de vez
    limiar=22,                                  # diferença entre quadros que conta como "manga passando"
))
NX0, NX1, NY0, NY1 = C["caixa"]
Q0, Q1 = C["q0"], C["q1"]
R, SS = C["raio"], 2


def notif():
    w, h = NX1 - NX0, NY1 - NY0
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    ix, iy, isz = 34, (h - 104) // 2, 104      # ícone genérico de vídeo curto (degradê + play), sem logo de marca
    n = isz * SS; yy, xx = np.mgrid[0:n, 0:n] / n
    u = np.clip(0.55 * (1 - yy) + 0.45 * xx, 0, 1)[..., None]
    c1, c2, c3 = np.float32([255, 200, 80]), np.float32([240, 60, 120]), np.float32([125, 60, 220])
    cor = np.where(u < 0.5, c1 * (1 - 2 * u) + c2 * 2 * u, c2 * (2 - 2 * u) + c3 * (2 * u - 1))[::-1]
    ic = Image.fromarray(np.dstack([cor, np.full((n, n, 1), 255)]).astype(np.uint8), "RGBA")
    mk = Image.new("L", ic.size, 0); ImageDraw.Draw(mk).rounded_rectangle((0, 0, n - 1, n - 1), 24 * SS, fill=255)
    ic.putalpha(mk); icd = ImageDraw.Draw(ic)
    icd.rounded_rectangle((26 * SS, 26 * SS, (isz - 26) * SS, (isz - 26) * SS), 13 * SS, outline=(255, 255, 255, 255), width=5 * SS)
    icd.polygon([(45 * SS, 40 * SS), (45 * SS, 64 * SS), (65 * SS, 52 * SS)], fill=(255, 255, 255, 255))
    im.alpha_composite(ic, (ix * SS, iy * SS)); d = ImageDraw.Draw(im)
    tx = ix + isz + 30
    d.text((tx * SS, 66 * SS), C["app"], font=fonte(42 * SS, 2), fill=(20, 20, 24, 255), anchor="ls")
    d.text(((w - 36) * SS, 66 * SS), C["quando"], font=fonte(34 * SS, 0), fill=(96, 96, 104, 255), anchor="rs")
    d.text((tx * SS, 122 * SS), C["titulo"], font=fonte(41 * SS, 0), fill=(20, 20, 24, 255), anchor="ls")
    d.text((tx * SS, 172 * SS), C["sub"], font=fonte(33 * SS, 0), fill=(100, 100, 108, 255), anchor="ls")
    a = np.asarray(im.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255
    caixa = Image.new("L", (w * SS, h * SS), 0); ImageDraw.Draw(caixa).rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), R * SS, fill=255)
    return a, np.asarray(caixa.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255


CONT, CAIXA = notif()
CONT_SIN = srgb_to_sinal(CONT[..., :3], 1.0)
BRANCO = srgb_to_sinal(np.float32([[[0.97, 0.97, 0.975]]]), 1.0)[0, 0]
h_, w_ = CAIXA.shape
rng = np.random.default_rng(9)
FAIXA = cv2.GaussianBlur(rng.random((h_, w_)).astype(np.float32), (0, 0), sigmaX=60, sigmaY=3)   # listras da manga
FAIXA = (FAIXA - FAIXA.min()) / (np.ptp(FAIXA) + 1e-6)

# opacidade restante por quadro, seguindo o braço
K = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
ALFA, MANCHA = {}, {}
_alfa = np.ones((h_, w_), np.float32); _mancha = np.zeros((h_, w_), np.float32)
prev = None
for q in range(Q0, Q1 + 1):
    g = cv2.GaussianBlur(cv2.cvtColor(cv2.imread(f"quadros/{q + 1:04d}.jpg"), cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 3)
    if prev is not None and q >= C["limpa"]:
        m = (np.abs(g - prev) > C["limiar"]).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, K)[NY0:NY1, NX0:NX1].astype(np.float32)
        m = cv2.GaussianBlur(m, (0, 0), sigmaX=14, sigmaY=5)
        forca = m * (0.35 + 0.55 * np.clip(FAIXA * 1.3 + 0.2 * rng.random() - 0.1, 0, 1))
        _mancha = np.maximum(_mancha * 0.985, forca * _alfa)
        _alfa = _alfa * (1 - forca)
    else:
        _mancha *= 0.985
    prev = g
    if q > C["sumir"]: _alfa = _alfa * np.where(_alfa < 0.4, 0.8, 1.0)
    ALFA[q] = _alfa.copy(); MANCHA[q] = _mancha.copy()


def quadro(f, q):
    canvas = f.copy()
    reg = f[NY0:NY1, NX0:NX1]
    al = CAIXA * ALFA[q]
    ca = CONT[..., 3] * ALFA[q]
    fosco = cv2.GaussianBlur(reg, (0, 0), 22) * 0.35 + BRANCO * 0.65       # vidro fosco: a imagem desfocada clareada
    out = reg * (1 - al[..., None]) + fosco * al[..., None]
    out = out * (1 - ca[..., None]) + CONT_SIN * ca[..., None]
    mm = cv2.GaussianBlur(MANCHA[q] * CAIXA, (0, 0), 6)[..., None] * 0.22    # mancha que fica na lente
    halo = cv2.GaussianBlur(out, (0, 0), 9) * 0.8 + BRANCO * 0.2
    canvas[NY0:NY1, NX0:NX1] = out * (1 - mm) + halo * mm
    return canvas


if __name__ == "__main__":
    json.dump([0.0] + [float((ALFA[q - 1] - ALFA[q]).clip(0).mean()) for q in range(Q0 + 1, Q1 + 1)], open("esfrega.json", "w"))
    st = args_stills()
    if st: rodar(C["video"], st, quadro)
    else: rodar(C["video"], list(range(Q0, Q1 + 1)), quadro, saida="video_mudo.mov")
