"""Balão-card de chat inflável (ref. "Esto es un hook"): card de comentário (faixa cinza, "IDEIA", campo
"Escreva algo...") que estufa e vira um balão redondo de vinil. Material: reflexo com as cores do quarto (parede
bege, luz forte à esquerda, chão escuro), Fresnel na borda, solda achatada e franzida, vincos curtos saindo da
costura e brilho por cima da impressão. sprite(inflar) -> (RGBA sRGB float, bico (x, y) no sprite)."""
import math, numpy as np, cv2
from PIL import Image, ImageDraw
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import fonte

R = 320
PAD = 26
S = 2 * (R + PAD)
TW = 1200
SOLDA = 11


TEXTO, SUBTEXTO = "IDEIA", "Escreva algo..."


def configurar(texto, subtexto):
    """palavra grande do card e o texto do campo de baixo (vazio = sem campo)."""
    global TEXTO, SUBTEXTO, TEX
    TEXTO, SUBTEXTO = texto, subtexto
    TEX = _textura(); _cache.clear()


def _textura():
    im = Image.new("RGB", (TW, TW), (246, 246, 247)); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, TW, int(TW * 0.27)), fill=(188, 189, 194))
    d.rectangle((0, int(TW * 0.70), TW, TW), fill=(234, 234, 237))
    d.line((0, int(TW * 0.70), TW, int(TW * 0.70)), fill=(212, 212, 216), width=5)
    f = fonte(215, 5)
    while f.getlength(TEXTO) > TW * 0.78 and f.size > 60: f = fonte(f.size - 10, 5)
    d.text((TW / 2, TW * 0.485), TEXTO, font=f, fill=(36, 36, 40), anchor="mm")
    if SUBTEXTO: d.text((TW / 2, TW * 0.835), SUBTEXTO, font=fonte(74, 0), fill=(146, 146, 152), anchor="mm")
    return np.asarray(im).astype(np.float32) / 255


TEX = _textura()


def _ss(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)


def _env(rx, ry):
    parede = np.float32([0.80, 0.77, 0.70])
    chao = np.float32([0.30, 0.26, 0.22])
    teto = np.float32([0.90, 0.89, 0.86])
    k = _ss(-0.35, -0.6, ry)[..., None]
    c = parede * (1 - k) + chao * k
    kt = _ss(0.5, 0.85, ry)[..., None]
    c = c * (1 - kt) + teto * kt
    luz = _ss(0.10, 0.0, np.abs(rx + 0.52) - 0.07) * _ss(0.12, 0.0, np.abs(ry - 0.5) - 0.11)
    faixa = _ss(0.05, 0.02, np.abs(rx - 0.72) - 0.03) * _ss(0.3, 0.1, np.abs(ry - 0.1) - 0.2)
    return c, luz, faixa


_cache = {}


def sprite(inflar=1.0, seed=4):
    k = round(float(inflar), 2)
    if k in _cache: return _cache[k]
    inf = k
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    x, y = (xx - S / 2) / R, (yy - S / 2) / R
    a = 1.0 - 0.04 * inf
    b = 0.62 + 0.38 * inf
    n = 7.0 - 5.0 * inf
    f = (np.abs(x / a) ** n + np.abs(y / b) ** n) ** (1 / n)
    th = np.arctan2(y, x)
    fm = f * (1 + 0.004 * inf * np.sin(th * 64))
    mask = np.clip((1 - fm) * R * 1.2 + 0.5, 0, 1)
    d = np.clip((1 - f) * R, 0, None)
    di = np.clip(d - SOLDA, 0, None) / max(R - SOLDA, 1)
    h = R * (0.12 + 0.70 * inf) * np.sqrt(np.clip(1 - np.clip(1 - di, 0, 1) ** 2, 0, 1)) ** (1.0 - 0.4 * inf)
    h = h + np.clip(d, 0, SOLDA) * 0.25
    rng = np.random.default_rng(seed)
    rz = cv2.GaussianBlur(rng.normal(0, 1, (S, S)).astype(np.float32), (0, 0), 12); rz /= np.abs(rz).max() + 1e-6
    rz2 = cv2.GaussianBlur(rng.normal(0, 1, (S, S)).astype(np.float32), (0, 0), 3.5); rz2 /= np.abs(rz2).max() + 1e-6
    h = h + (rz * 18 + rz2 * 3.5) * (1 - inf) ** 1.6 * np.clip(d / 12, 0, 1)
    sold = np.exp(-((d - SOLDA * 0.5) / (SOLDA * 0.6)) ** 2)
    h = h + sold * np.sin(th * 64) * 1.6 * inf
    vinco = np.clip(np.sin(th * 22 + 0.7 + 0.3 * np.sin(th * 5)), 0, 1) ** 6
    h = h - vinco * np.exp(-np.clip(d - SOLDA, 0, None) / 26) * (d > SOLDA * 0.8) * 5 * inf
    h = cv2.GaussianBlur(h, (0, 0), 1.4)
    gy, gx = np.gradient(h)
    nn = np.dstack([-gx, -gy, np.ones_like(h)]); nn /= np.linalg.norm(nn, axis=2, keepdims=True)
    nz = nn[..., 2]
    rx, ry = 2 * nz * nn[..., 0], -(2 * nz * nn[..., 1])
    env, luz, faixa = _env(rx, ry)
    L = np.float32([-0.55, -0.55, 0.63]); L /= np.linalg.norm(L)
    dif = np.clip((nn * L).sum(2), 0, 1)
    u, v = x / a, y / b
    rr = np.sqrt(u * u + v * v)
    comp = 1 + 0.10 * inf * rr ** 2
    u2, v2 = u * comp + nn[..., 0] * 0.008 * inf, v * comp + nn[..., 1] * 0.008 * inf
    mx = ((u2 * 0.5 + 0.5) * TW).astype(np.float32); my = ((v2 * 0.5 + 0.5) * TW).astype(np.float32)
    alb = cv2.remap(TEX, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    luzd = 0.64 + 0.36 * dif + 0.10 * np.clip(-nn[..., 1], 0, 1)
    fres = 0.06 + 0.55 * (1 - nz) ** 3
    cor = alb * luzd[..., None] * (1 - fres[..., None]) + env * fres[..., None]
    # reflexos nítidos (vinil brilhante) por cima de tudo, inclusive da tinta
    cor = cor + luz[..., None] * 0.42 + faixa[..., None] * 0.22
    Rv = 2 * nz[..., None] * nn - np.float32([0, 0, 1])
    spec = np.clip((Rv * L).sum(2), 0, 1)
    cor = cor + (spec ** 120 * 0.8 + spec ** 16 * 0.08)[..., None]
    cor = cor * (1 - 0.16 * sold[..., None]) + 0.07 * sold[..., None]
    borda = np.exp(-((d - 1.5) ** 2) / 1.5)
    cor = cor + borda[..., None] * 0.12
    bx, by = S / 2, S / 2 + b * R
    out = (np.dstack([np.clip(cor, 0, 1.6), mask]).astype(np.float32), (bx, by))
    _cache[k] = out
    return out


if __name__ == "__main__":
    tiles = []
    for inf in (0.0, 0.5, 1.0):
        s, p = sprite(inf)
        bg = np.ones((S, S, 3), np.float32) * np.float32([0.80, 0.78, 0.72])
        a_ = s[..., 3:]; bg = bg * (1 - a_) + np.clip(s[..., :3], 0, 1) * a_
        tiles.append(bg)
    os.makedirs("f", exist_ok=True); cv2.imwrite("f/chatbal.jpg", (np.hstack(tiles)[..., ::-1] * 255).astype(np.uint8))
