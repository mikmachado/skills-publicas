# Folhas de contato: 1 quadro por segundo (o tempo em segundos escrito no canto), 8 colunas, 24 por folha.
import cv2, numpy as np, os, sys, json
P = sys.argv[1]; fs = sorted(os.listdir(f'{P}/cache/px'))
d = json.load(open(f'{P}/cache/rosto.json'))
print('rosto encontrado em', sum(v is not None for v in d), 'de', len(d), 'quadros')
ims = []
for i in range(0, len(fs), 30):
    im = cv2.resize(cv2.imread(f'{P}/cache/px/{fs[i]}'), (270, 480))
    cv2.putText(im, f'{i / 30:.0f}s', (8, 34), 0, 1.0, (0, 0, 0), 5); cv2.putText(im, f'{i / 30:.0f}s', (8, 34), 0, 1.0, (0, 220, 255), 2)
    if d[i] is None: cv2.putText(im, 'sem rosto', (8, 470), 0, 0.8, (0, 0, 255), 2)
    ims.append(im)
for k in range(0, len(ims), 24):
    g = ims[k:k + 24]; g += [np.zeros_like(ims[0])] * (-len(g) % 8)
    cv2.imwrite(f'{P}/analise/folha_{k // 24 + 1}.jpg', np.vstack([np.hstack(g[r:r + 8]) for r in range(0, len(g), 8)]), [cv2.IMWRITE_JPEG_QUALITY, 85])
print('folhas em', f'{P}/analise/')

# Zoom: python3 -I folhas.py PASTA INICIO FIM -> analise/zoom_INICIO-FIM.jpg (5 quadros/s, so o rosto, tempo com 1 decimal)
if len(sys.argv) > 3:
    a, b = float(sys.argv[2]), float(sys.argv[3]); ims = []
    for i in range(int(a * 30), min(len(fs), int(b * 30)), 6):
        v = d[i]; im = cv2.imread(f'{P}/cache/px/{fs[i]}')
        if v is not None:   # recorta em volta do rosto
            cx, cy, w = v[0] + v[2] / 2, v[1] + v[3] / 2, v[2] * 1.9
            x0, y0 = int(max(0, cx - w / 2)), int(max(0, cy - w * 0.66)); im = im[y0:y0 + int(w * 1.33), x0:x0 + int(w)]
        im = cv2.resize(im, (180, 240))
        cv2.putText(im, f'{i / 30:.1f}', (4, 20), 0, 0.6, (0, 0, 0), 3); cv2.putText(im, f'{i / 30:.1f}', (4, 20), 0, 0.6, (0, 220, 255), 1)
        ims.append(im)
    ims += [np.zeros_like(ims[0])] * (-len(ims) % 12)
    out = f'{P}/analise/zoom_{a:g}-{b:g}.jpg'
    cv2.imwrite(out, np.vstack([np.hstack(ims[r:r + 12]) for r in range(0, len(ims), 12)]), [cv2.IMWRITE_JPEG_QUALITY, 85]); print(out)
