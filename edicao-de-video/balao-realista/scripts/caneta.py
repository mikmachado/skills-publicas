"""Rastreia a PONTA de uma canetinha/canudo colorido quadro a quadro (por cor HSV) -> caneta.json.
   python3 -I caneta.py A B x0 y0 x1 y1 [--cor rosa|azul|verde|amarelo|laranja]
A..B = quadros (1-based, os nomes de quadros/NNNN.jpg); x0 y0 x1 y1 = região onde a caneta anda (perto da boca).
Saída: {"N": [x da ponta, y da ponta (o ponto mais alto), n de pixels, y mais baixo]} e f/caneta.jpg para conferir."""
import sys, json, os, cv2, numpy as np

arg = [a for a in sys.argv[1:] if not a.startswith("--")]
A, B, x0, y0, x1, y1 = (int(v) for v in arg[:6])
cor = sys.argv[sys.argv.index("--cor") + 1] if "--cor" in sys.argv else "rosa"
FAIXAS = {"rosa": [(155, 180), (0, 5)], "laranja": [(5, 22)], "amarelo": [(22, 35)], "verde": [(40, 85)], "azul": [(95, 130)]}
out = {}
for n in range(A, B + 1):
    im = cv2.imread(f"quadros/{n:04d}.jpg")[y0:y1, x0:x1]
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    m = np.zeros(hsv.shape[:2], bool)
    for a, b in FAIXAS[cor]: m |= (hsv[..., 0] >= a) & (hsv[..., 0] <= b)
    m &= (hsv[..., 1] > 110) & (hsv[..., 2] > 120)
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    ys, xs = np.nonzero(m)
    if len(ys) < 30: out[n] = None; continue
    t = ys.min(); sel = ys < t + 8
    out[n] = [float(xs[sel].mean() + x0), float(t + y0), int(len(ys)), float(ys.max() + y0)]
json.dump(out, open("caneta.json", "w"))
faltam = [n for n, v in out.items() if v is None]
print(f"caneta.json: {len(out) - len(faltam)} de {len(out)} quadros com a ponta", f"(sem: {faltam[:12]}...)" if faltam else "")
os.makedirs("f", exist_ok=True)
tiles = []
for n in range(A, B + 1, max(1, (B - A) // 11)):
    im = cv2.imread(f"quadros/{n:04d}.jpg")[y0:y1, x0:x1].copy()
    if out[n]: cv2.circle(im, (int(out[n][0] - x0), int(out[n][1] - y0)), 9, (0, 255, 255), 2)
    cv2.putText(im, str(n), (6, 24), 0, 0.8, (0, 0, 255), 2)
    tiles.append(cv2.resize(im, (240, int(240 * im.shape[0] / im.shape[1]))))
cv2.imwrite("f/caneta.jpg", np.hstack(tiles[:12]))
print("confira f/caneta.jpg: o círculo amarelo tem que estar na ponta da caneta")
