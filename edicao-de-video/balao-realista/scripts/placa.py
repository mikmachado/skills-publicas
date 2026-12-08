"""Desenhos do balão luminoso (sRGB, RGBA float), apagado e aceso, em 4 estilos: branco (o aprovado), neon, vidro, laranja.
Chame configurar(linhas, cx, topo, base, rabo) antes de montar(estilo)."""
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W = 1080
LINHAS = ("4 efeitos que", "ninguém pula")
BCX, BTOP, BBOT = 628, 262, 512
RAIO = 70
RABO = (530, 596, 510)          # rabinho: x esquerdo, x direito na base, x da ponta (aponta pra cabeça dela)
HP = BBOT + 90                  # altura do sprite (de y=0 até abaixo do rabinho)
SS = 2
AV = "/System/Library/Fonts/Avenir Next.ttc"


def configurar(linhas, cx, topo, base, rabo, raio=70):
    """linhas do texto; centro x; topo e base do corpo; rabo = (x esq, x dir na base, x da ponta)."""
    global LINHAS, BCX, BTOP, BBOT, RABO, HP, RAIO
    LINHAS, BCX, BTOP, BBOT, RABO, RAIO = tuple(linhas), cx, topo, base, tuple(rabo), raio
    HP = BBOT + 90


def fnt(tam, idx): return ImageFont.truetype(AV, tam * SS, index=idx)


def largura(f):
    return max(f.getlength(l) for l in LINHAS) / SS


def caixa(pad=70, f=None):
    f = f or fnt(78, 0)
    bw = largura(f) + 2 * pad
    return BCX - bw / 2, BCX + bw / 2


def forma(d, x0, x1, fill=None, outline=None, width=0, oy=0):
    k = SS
    if fill is not None:
        d.rounded_rectangle((x0 * k, (BTOP + oy) * k, x1 * k, (BBOT + oy) * k), RAIO * k, fill=fill)
        d.polygon([(RABO[0] * k, (BBOT - 2 + oy) * k), (RABO[1] * k, (BBOT - 2 + oy) * k), (RABO[2] * k, (BBOT + 52 + oy) * k)], fill=fill)


def contorno_mask(x0, x1, esp):
    """máscara do contorno do balão (corpo + rabinho) como um traço só, para neon/borda."""
    m = Image.new("L", (W * SS, HP * SS), 0)
    forma(ImageDraw.Draw(m), x0, x1, fill=255)
    a = np.asarray(m)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(esp * SS) | 1,) * 2)
    borda = cv2.subtract(a, cv2.erode(a, k))
    return borda


def texto(d, f, cor, dy=0, stroke=0, stroke_cor=None):
    lh = 96
    cy = (BTOP + BBOT) / 2 - 6 + dy
    for i, l in enumerate(LINHAS):
        y = cy + (i - (len(LINHAS) - 1) / 2) * lh
        d.text((BCX * SS, y * SS), l, font=f, fill=cor, anchor="mm", stroke_width=stroke * SS, stroke_fill=stroke_cor)


def fim(im):
    return np.asarray(im.resize((W, HP), Image.LANCZOS)).astype(np.float32) / 255


# ---------------- estilos ----------------
def branco(aceso):
    """caixa de luz de acrílico branco leitoso com letras grafite (como placa de loja)."""
    f = fnt(78, 0); x0, x1 = caixa(70, f)
    im = Image.new("RGBA", (W * SS, HP * SS), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if aceso: borda, face, letra = (205, 196, 184, 255), (255, 252, 246, 255), (52, 50, 54, 255)
    else:     borda, face, letra = (12, 12, 12, 255), (30, 30, 30, 255), (19, 19, 20, 255)
    forma(d, x0, x1, fill=borda, oy=14)
    forma(d, x0, x1, fill=face)
    if aceso:  # centro mais claro, borda levemente mais fria (luz difusa dentro da caixa)
        g = Image.new("L", im.size, 0); ImageDraw.Draw(g).rounded_rectangle(((x0 + 50) * SS, (BTOP + 40) * SS, (x1 - 50) * SS, (BBOT - 40) * SS), 40 * SS, fill=255)
        g = g.filter(ImageFilter.GaussianBlur(40 * SS))
        m = Image.new("L", im.size, 0); forma(ImageDraw.Draw(m), x0, x1, fill=255)
        sombra = Image.new("RGBA", im.size, (222, 218, 214, 255))
        sombra.putalpha(Image.fromarray(((255 - np.asarray(g)) * (np.asarray(m) / 255) * 0.55).astype(np.uint8)))
        im = Image.alpha_composite(im, sombra); d = ImageDraw.Draw(im)
    texto(d, f, letra)
    em = None
    if aceso:
        m = Image.new("L", im.size, 0); forma(ImageDraw.Draw(m), x0, x1, fill=255)
        t = Image.new("L", im.size, 0); texto(ImageDraw.Draw(t), f, 255)
        em = np.asarray(m).astype(np.float32) / 255 * (1 - np.asarray(t).astype(np.float32) / 255 * 0.9)
    return fim(im), em


def neon(aceso):
    """neon branco-quente (letras e contorno em tubo) sobre placa de acrílico preto fumê brilhante."""
    f = fnt(60, 5); x0, x1 = caixa(70, f)
    im = Image.new("RGBA", (W * SS, HP * SS), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    forma(d, x0, x1, fill=(8, 8, 9, 255), oy=10)                      # espessura
    forma(d, x0, x1, fill=(22, 22, 25, 255))                           # acrílico fumê
    # reflexo do acrílico (faixa diagonal suave em cima)
    g = Image.new("L", im.size, 0); ImageDraw.Draw(g).rounded_rectangle(((x0 + 24) * SS, (BTOP + 10) * SS, (x1 - 24) * SS, (BTOP + 60) * SS), 30 * SS, fill=60)
    g = g.filter(ImageFilter.GaussianBlur(14 * SS)); m = Image.new("L", im.size, 0); forma(ImageDraw.Draw(m), x0, x1, fill=255)
    rf = Image.new("RGBA", im.size, (255, 255, 255, 0)); rf.putalpha(Image.fromarray(np.minimum(np.asarray(g), np.asarray(m)))); im = Image.alpha_composite(im, rf)
    tubo = (255, 246, 232) if aceso else (92, 90, 88)
    borda = contorno_mask(x0 + 16, x1 - 16, 7) if False else None
    # contorno em tubo um pouco para dentro da placa
    m2 = Image.new("L", im.size, 0); d2 = ImageDraw.Draw(m2)
    d2.rounded_rectangle(((x0 + 18) * SS, (BTOP + 18) * SS, (x1 - 18) * SS, (BBOT - 18) * SS), (RAIO - 18) * SS, outline=255, width=7 * SS)
    borda = np.asarray(m2)
    cam = Image.new("RGBA", im.size, tubo + (0,)); cam.putalpha(Image.fromarray(borda)); im = Image.alpha_composite(im, cam)
    d = ImageDraw.Draw(im)
    texto(d, f, tubo + (255,))
    em = None
    if aceso:
        t = Image.new("L", im.size, 0); texto(ImageDraw.Draw(t), f, 255)
        em = np.maximum(borda, np.asarray(t)).astype(np.float32) / 255
    return fim(im), em


def vidro(aceso):
    """acrílico transparente com as letras gravadas que acendem (luz pela borda)."""
    f = fnt(64, 0); x0, x1 = caixa(64, f)
    im = Image.new("RGBA", (W * SS, HP * SS), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    forma(d, x0, x1, fill=(235, 240, 245, 40 if aceso else 26), oy=0)
    borda = contorno_mask(x0, x1, 5)
    cor_b = (255, 255, 255) if aceso else (150, 150, 150)
    cam = Image.new("RGBA", im.size, cor_b + (0,)); cam.putalpha(Image.fromarray((borda * (0.95 if aceso else 0.5)).astype(np.uint8)))
    im = Image.alpha_composite(im, cam); d = ImageDraw.Draw(im)
    texto(d, f, (255, 255, 255, 255) if aceso else (170, 170, 172, 120))
    em = None
    if aceso:
        t = Image.new("L", im.size, 0); texto(ImageDraw.Draw(t), f, 255)
        em = np.maximum(borda, np.asarray(t)).astype(np.float32) / 255
    return fim(im), em


def laranja(aceso):
    f = fnt(64, 0); x0, x1 = caixa(64, f)
    im = Image.new("RGBA", (W * SS, HP * SS), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if aceso: borda, face, letra = (178, 84, 22, 255), (255, 150, 66, 255), (255, 255, 255, 255)
    else:     borda, face, letra = (16, 13, 12, 255), (36, 29, 26, 255), (60, 50, 44, 255)
    forma(d, x0, x1, fill=borda, oy=14); forma(d, x0, x1, fill=face); texto(d, f, letra)
    em = None
    if aceso:
        m = Image.new("L", im.size, 0); forma(ImageDraw.Draw(m), x0, x1, fill=255); em = np.asarray(m).astype(np.float32) / 255
    return fim(im), em


ESTILOS = {  # função, ganho do aceso (emissivo), cor da luz (linear), brilho na parede, tinta da sala
    "branco": (branco, 1.45, np.float32([1.0, 0.90, 0.76]), 0.45, np.float32([0.05, 0.02, -0.05])),
    "neon": (neon, 2.2, np.float32([1.0, 0.78, 0.58]), 0.75, np.float32([0.06, 0.0, -0.06])),
    "vidro": (vidro, 2.2, np.float32([0.85, 0.90, 1.0]), 0.7, np.float32([-0.02, 0.0, 0.04])),
    "laranja": (laranja, 1.9, np.float32([1.0, 0.45, 0.12]), 0.55, np.float32([0.10, 0.0, -0.12])),
}


def montar(nome):
    fn, ganho, cor, brilho, tinta = ESTILOS[nome]
    off, _ = fn(False); on, em = fn(True)
    em_small = cv2.resize(em, (W, HP), interpolation=cv2.INTER_AREA)
    return dict(off=off, on=on, emis=em_small, ganho=ganho, cor=cor, brilho=brilho, tinta=tinta)
