# Corta os trechos de expressao do video (luma 16 bits), alinha e normaliza a escala pelos olhos
# e guarda em cache/clips. Tambem gera cache/seg_in para o recorte da pessoa.
# Uso: python3 -I recortar.py PASTA
import json, subprocess, numpy as np, cv2, os, sys
from scipy.ndimage import gaussian_filter1d
P = sys.argv[1]; os.chdir(P); PROJ = json.load(open('projeto.json'))
SRC = os.path.expanduser(PROJ['video'])
W, H = 2160, 3840
E = (1080, 880)                     # meio dos olhos no espaco alinhado (4K)
IO = 260.0                          # distancia entre os olhos no espaco alinhado (4K)
HI = (636, 360, 1524, 1556)         # regiao do rosto em alta no 4K alinhado
d = json.load(open('cache/rosto.json'))
ok = np.array([v is not None for v in d])
a = np.array([v if v is not None else [np.nan] * 12 for v in d], float) * 4   # px 540x960 -> 4K
for c in range(12):   # preenche quadros sem rosto
    col = a[:, c]; idx = np.arange(len(col)); col[~ok] = np.interp(idx[~ok], idx[ok], col[ok])
mid = gaussian_filter1d((a[:, 4:6] + a[:, 6:8]) / 2, 4, axis=0)
ang = gaussian_filter1d(np.arctan2(a[:, 7] - a[:, 5], a[:, 6] - a[:, 4]), 4)   # inclinacao da linha dos olhos
io = np.median(np.hypot(a[ok, 6] - a[ok, 4], a[ok, 7] - a[ok, 5])); S = IO / io
print(f'escala {S:.2f} (olhos a {io:.0f}px no 4K)')
tr = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=color_transfer', '-of', 'csv=p=0', SRC],
                    capture_output=True, text=True).stdout.strip().strip(',').split('\n')[0].strip(',')
HDR = tr == 'arib-std-b67'
print('HLG HDR' if HDR else f'SDR ({tr or "?"})')
VF = f'fps=30,scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}'
os.makedirs('cache/clips', exist_ok=True); os.makedirs('cache/seg_in', exist_ok=True)
meta = {'_hdr': HDR}
for nome, (s, dur) in PROJ['trechos'].items():
    n = int(round(dur * 30))
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', str(s), '-t', str(dur + 0.2), '-i', SRC, '-vf', VF, '-frames:v', str(n),
                          '-pix_fmt', 'gray16le', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    hi = np.lib.format.open_memmap(f'cache/clips/{nome}_hi.npy', 'w+', np.uint16, (n, HI[3] - HI[1], HI[2] - HI[0]))
    wd = np.lib.format.open_memmap(f'cache/clips/{nome}_wd.npy', 'w+', np.uint16, (n, H // 2, W // 2))
    k = 0
    while k < n:
        buf = p.stdout.read(W * H * 2)
        if len(buf) < W * H * 2: break
        f = np.frombuffer(buf, np.uint16).reshape(H, W)
        i = min(len(mid) - 1, int(round(s * 30)) + k)
        c, sn = np.cos(-ang[i]) * S, np.sin(-ang[i]) * S   # gira para deixar os olhos na horizontal
        M = np.float32([[c, -sn, E[0] - (c * mid[i, 0] - sn * mid[i, 1])], [sn, c, E[1] - (sn * mid[i, 0] + c * mid[i, 1])]])
        al = cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        hi[k] = al[HI[1]:HI[3], HI[0]:HI[2]]
        w2 = cv2.resize(al, (W // 2, H // 2), interpolation=cv2.INTER_AREA); wd[k] = w2
        cv2.imwrite(f'cache/seg_in/{nome}_{k:03d}.jpg', (w2 >> 8).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92])
        k += 1
    p.stdout.close(); p.wait(); meta[nome] = k
    print(nome, k, 'quadros', flush=True)
json.dump(meta, open('cache/clips/meta.json', 'w'))
