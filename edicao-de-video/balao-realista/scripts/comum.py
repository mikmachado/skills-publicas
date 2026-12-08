"""Peças comuns dos balões realistas: configuração da cena, HLG (HDR do iPhone), leitura/gravação em 16 bits,
colagem de sprites, linhas e fontes. Tudo é desenhado no SINAL HLG BT.2020 para o vídeo continuar HDR."""
import sys, os, json, subprocess, numpy as np, cv2
from PIL import ImageFont

W, H, FPS = 1080, 1920, 30
A_, B_, C_ = 0.17883277, 0.28466892, 0.55991073
AV = "/System/Library/Fonts/Avenir Next.ttc"
SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SFX = os.path.join(SKILL, "sfx")


# ---------------- configuração ----------------
def config(padrao):
    """lê cena.json da pasta atual por cima dos valores padrão (os do vídeo de exemplo)."""
    c = dict(padrao)
    if os.path.exists("cena.json"):
        c.update(json.load(open("cena.json")))
    return c


def args_stills():
    """--stills q1 q2 ...  -> lista de quadros, ou None (render completo)."""
    if len(sys.argv) > 1 and sys.argv[1] == "--stills":
        return sorted(int(a) for a in sys.argv[2:])
    return None


# ---------------- HLG ----------------
def hlg_lin(s):
    return np.where(s <= 0.5, s * s / 3, (np.exp((s - C_) / A_) + B_) / 12)


def lin_hlg(e):
    e = np.clip(e, 0, 1)
    return np.where(e <= 1 / 12, np.sqrt(3 * e), A_ * np.log(np.maximum(12 * e - B_, 1e-6)) + C_)


def _curva_hlg():
    """passa uma rampa de cinza sRGB pelo ffmpeg (npl=700, receita medida) uma vez só."""
    cache = os.path.expanduser("~/.cache/balao-realista/rampa_hlg.npy")
    if os.path.exists(cache):
        return np.load(cache)
    r = np.repeat(np.arange(256, dtype=np.uint8)[None, :, None], 3, 2)
    p = subprocess.run(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "256x1", "-i", "-",
                        "-vf", "zscale=tin=iec61966-2-1:min=709:pin=709:rin=full:t=linear:npl=700:p=2020,"
                               "format=gbrpf32le,zscale=t=arib-std-b67:npl=700,format=rgb48le",
                        "-f", "rawvideo", "-"], input=r.tobytes(), capture_output=True, check=True)
    h = np.frombuffer(p.stdout, np.uint16).reshape(1, 256, 3).astype(np.float32)[0, :, 1] / 65535.0
    os.makedirs(os.path.dirname(cache), exist_ok=True); np.save(cache, h)
    return h


_ramp = np.linspace(0, 1, 256)
_h = _curva_hlg()
_lin = np.where(_ramp <= 0.04045, _ramp / 12.92, ((_ramp + 0.055) / 1.055) ** 2.4)
M709_2020 = np.float32([[0.6274, 0.3293, 0.0433], [0.0691, 0.9195, 0.0114], [0.0164, 0.0880, 0.8956]])


def lin_to_hlg(lin):
    """linear (1.0 = branco do sRGB) -> sinal HLG; acima de 1 continua a curva HLG (brilho HDR)."""
    out = np.interp(np.minimum(lin, 1.0), _lin, _h).astype(np.float32)
    acima = lin > 1.0
    if np.any(acima):
        e1 = (np.exp((_h[-1] - C_) / A_) + B_) / 12
        out = np.where(acima, A_ * np.log(np.maximum(12 * e1 * lin - B_, 1e-6)) + C_, out)
    return np.clip(out, 0, 1)


def srgb_to_sinal(rgb, ganho=1.0):
    """rgb float sRGB 0..1 (HxWx3) -> sinal HLG 2020. ganho>1 deixa mais brilhante (HDR)."""
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    lin = np.clip(lin @ M709_2020.T, 0, None) * ganho
    return lin_to_hlg(lin)


# ---------------- vídeo ----------------
def leitor(src):
    return subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-vf", "fps=30,scale=in_range=tv:in_color_matrix=bt2020,format=rgb48le",
                             "-f", "rawvideo", "-"], stdout=subprocess.PIPE)


def escritor(saida):
    return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                             "-vf", "scale=out_range=tv:out_color_matrix=bt2020", "-c:v", "libx265", "-preset", "medium", "-crf", "14",
                             "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1",
                             "-x265-params", "colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc:range=limited:log-level=error",
                             "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc", saida], stdin=subprocess.PIPE)


def still(out, nome):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb48le", "-s", f"{W}x{H}", "-i", "-",
                    "-vf", "zscale=tin=arib-std-b67:min=2020_ncl:pin=2020:t=bt709:p=bt709:m=bt709:npl=1000,format=rgb24", nome],
                   input=(np.clip(out, 0, 1) * 65535).astype(np.uint16).tobytes(), check=True)


def rodar(src, quadros, fn, saida=None, prefixo="f/s"):
    """fn(sinal_float, q) -> sinal. quadros: lista crescente. saida=None -> stills em f/s_QQQQ.png."""
    os.makedirs("f", exist_ok=True)
    rd = leitor(src); atual = -1; f = None
    wr = escritor(saida) if saida else None
    for q in quadros:
        while atual < q:
            buf = rd.stdout.read(W * H * 6); atual += 1
            if atual == q: f = np.frombuffer(buf, np.uint16).reshape(H, W, 3).astype(np.float32) / 65535
        out = fn(f, q)
        if wr:
            wr.stdin.write((np.clip(out, 0, 1) * 65535).astype(np.uint16).tobytes())
            if q % 30 == 0: print(q, flush=True)
        else:
            still(out, f"{prefixo}_{q:04d}.png")
    rd.kill()
    if wr: wr.stdin.close(); wr.wait()


# ---------------- desenho ----------------
def cola(canvas, sin, alfa, x, y):
    """cola sprite (sinal HxWx3, alfa HxW) com canto em (x, y)."""
    h, w = sin.shape[:2]
    x, y = int(round(x)), int(round(y))
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0: return
    s = sin[y0 - y:y1 - y, x0 - x:x1 - x]; a = alfa[y0 - y:y1 - y, x0 - x:x1 - x, None]
    canvas[y0:y1, x0:x1] = canvas[y0:y1, x0:x1] * (1 - a) + s * a


def linha(canvas, pts, cor_lin, esp, alfa=1.0):
    """polilinha antialiased; cor em luz linear."""
    m = np.zeros((H, W), np.uint8)
    cv2.polylines(m, [np.int32(np.round(np.array(pts) * 4))], False, 255, max(1, int(round(esp))), cv2.LINE_AA, shift=2)
    a = (m.astype(np.float32) / 255 * alfa)[..., None]
    canvas[:] = canvas * (1 - a) + lin_hlg(np.float32(cor_lin)) * a


def fonte(tam, idx=0):
    """Avenir Next: idx 0 regular, 2 demi/medium, 5 bold (no Mac)."""
    return ImageFont.truetype(AV, tam, index=idx)


def mascara(q, pasta="mask"):
    """máscara da pessoa (SegFormer) do quadro q (0-based) se existir, com borda mais dura."""
    p = f"{pasta}/{q + 1:04d}.png"
    if not os.path.exists(p): return None
    m = cv2.imread(p, 0).astype(np.float32) / 255
    return np.clip((m - 0.5) * 3 + 0.5, 0, 1)


def parede_limpa(quadros):
    """mediana de quadros (1-based) sem a mão: referência para achar o que passa na frente."""
    return np.median([cv2.imread(f"quadros/{n:04d}.jpg").astype(np.float32) for n in quadros], 0)
