"""Apaga a pessoa de uma imagem de cenário (ex.: gerada no Gemini) para usar como parede nova.
  python3 -I placa.py imagem.jpg cenario.png [--manter x0,y0,x1,y1 ...]
Preenche o lugar da pessoa com a própria parede (mediana de cada coluna acima da cabeça; abaixo dos ombros, a mediana
de cada linha nas laterais). --manter protege áreas (em px da imagem 1080x1920) que não devem ser apagadas, como luminárias
perto da pessoa. Funciona em parede lisa ou com painéis verticais; confira o resultado."""
import sys, os, subprocess, tempfile
import numpy as np, cv2

src, dst = sys.argv[1], sys.argv[2]
manter = [tuple(int(v) for v in a.split(",")) for a in sys.argv[3:] if a != "--manter"]
W, H = 1080, 1920
im = cv2.imread(src); h, w = im.shape[:2]
if w / h > W / H: nw = int(h * W / H); im = im[:, (w - nw) // 2:(w - nw) // 2 + nw]
else: nh = int(w * H / W); im = im[(h - nh) // 2:(h - nh) // 2 + nh]
im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA)
with tempfile.TemporaryDirectory() as d:
    os.makedirs(f"{d}/a"); os.makedirs(f"{d}/b"); cv2.imwrite(f"{d}/a/00001.jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 95])
    subprocess.run(["swift", os.path.join(os.path.dirname(os.path.abspath(__file__)), "seg.swift"), f"{d}/a", f"{d}/b"], check=True, capture_output=True)
    m = cv2.resize(cv2.imread(f"{d}/b/00001.png", 0), (W, H))
mk = cv2.dilate((m > 40).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (91, 91)))
for x0, y0, x1, y1 in manter: mk[y0:y1, x0:x1] = 0
if mk.sum() < 2000:
    cv2.imwrite(dst, im); print("sem pessoa na imagem; copiada como está"); sys.exit()
ys = np.where(mk.any(1))[0]; topo = int(ys[0]); f = im.astype(np.float32)
a = max(topo - 330, 0); b = max(topo - 20, a + 10)
fill = np.broadcast_to(np.median(f[a:b], axis=0)[None], f.shape).copy()            # colunas: o que há acima da cabeça
larg = mk.sum(1); ombro = int(np.argmax(larg > 0.55 * larg.max()))                  # dos ombros para baixo: laterais de cada linha
lado = np.concatenate([f[:, 20:70], f[:, W - 70:W - 20]], 1)
fill[ombro:] = np.median(lado, axis=1)[ombro:, None]
al = cv2.GaussianBlur(mk.astype(np.float32), (0, 0), 8)[..., None]
cv2.imwrite(dst, np.clip(f * (1 - al) + fill * al, 0, 255).astype(np.uint8)); print("ok", dst)
