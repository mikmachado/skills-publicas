"""Balão que quebra em poucos BLOCOS grossos (acrílico/espuma) girando em 3D com perspectiva.
Cada bloco = polígono do Voronoi extrudado em espessura T; face da frente com a textura do balão,
verso liso, laterais brancas sombreadas; borrão de movimento por sub-amostras; pozinho brilhante."""
import math, numpy as np, cv2
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Rot, Slerp

W, H = 1080, 1920
F = 1700.0                      # distância focal (px)
T = 38.0                        # espessura do bloco
G = 1700.0
LUZ = np.float64([-0.35, -0.65, 0.68]); LUZ /= np.linalg.norm(LUZ)
CHAO = (1810, 1890)
PERNAS = (360, 790)


class Blocos:
    def __init__(self, bal_rgba, ox, oy, imp, seed=7, n=7, cab=None, chao=CHAO, pernas=PERNAS, acima_cabeca=95):
        """cab = (segundos após o soco, ponto da cabeça) ou None; chao = faixa y onde os blocos deitam;
        pernas = faixa x onde não pousam (passam na frente e saem por baixo)."""
        self.ox, self.oy = ox, oy
        self.chao, self.pernas = chao, pernas
        rng = np.random.default_rng(seed)
        A = bal_rgba[..., 3]
        h, w = A.shape
        ys, xs = np.nonzero(A > 0.5)
        # sementes: grade solta + uma perto do soco -> poucos pedaços grandes
        gx = np.linspace(xs.min(), xs.max(), 4)[[0, 1, 2, 3]]
        seeds = []
        for i, x in enumerate(gx):
            for y in (ys.min() + (ys.max() - ys.min()) * 0.3, ys.min() + (ys.max() - ys.min()) * 0.75):
                seeds.append([x + rng.normal(0, 40), y + rng.normal(0, 25)])
        seeds = np.float32(seeds)
        seeds = seeds[rng.permutation(len(seeds))[:n]]
        seeds = np.vstack([seeds, [imp[0] - ox, imp[1] - oy - 40]])
        yy, xx = np.mgrid[0:h, 0:w]
        lab = cKDTree(seeds).query(np.stack([xx.ravel(), yy.ravel()], 1))[1].reshape(h, w)
        self.b = []
        for k in range(len(seeds)):
            mk = ((lab == k) & (A > 0.5)).astype(np.uint8)
            if mk.sum() < 1500: continue
            cs, _ = cv2.findContours(mk, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            c = max(cs, key=cv2.contourArea)
            poly = cv2.approxPolyDP(c, 2.5, True)[:, 0].astype(np.float64)
            if cv2.contourArea(poly.astype(np.float32)) < 0: poly = poly[::-1]
            cen = poly.mean(0)
            x0, y0 = poly.min(0).astype(int) - 2; x1, y1 = poly.max(0).astype(int) + 3
            x0, y0 = max(x0, 0), max(y0, 0)
            tex = bal_rgba[y0:y1, x0:x1].copy()
            m2 = np.zeros(tex.shape[:2], np.uint8)
            cv2.fillPoly(m2, [np.int32((poly - [x0, y0]) * 4)], 255, cv2.LINE_AA, shift=2)
            tex[..., 3] = np.minimum(tex[..., 3], m2 / 255)
            c0 = cen + [ox, oy]
            dist = np.linalg.norm(c0 - imp); dirc = (c0 - imp) / max(dist, 1)
            spd = rng.uniform(280, 520)
            v = dirc * spd * np.float64([1.3, 0.5]) + [rng.normal(0, 60), -rng.uniform(220, 420)]
            eixo = rng.normal(0, 1, 3); eixo[2] *= 0.5; eixo /= np.linalg.norm(eixo)
            self.b.append(dict(poly=poly - cen, tex=tex, toff=np.float64([x0, y0]) - cen, c0=c0, v=v,
                               vz=rng.uniform(-150, 380), eixo=eixo, w=rng.uniform(2.5, 5.5) * rng.choice([-1, 1]),
                               area=mk.sum()))
        # um bloco médio vai bater na cabeça dela (cab = (segundos após o soco, ponto))
        self.cab = None
        if cab is not None:
            dh, alvo = cab
            alvo = np.float64(alvo) - [0, acima_cabeca]
            cand = sorted(self.b, key=lambda b: abs(b["area"] - 9000) / 3000 + np.linalg.norm(b["c0"] - alvo) / 600)
            b = cand[0]; self.cab = b
            b["v"] = (alvo - b["c0"] - 0.5 * np.float64([0, G]) * dh * dh) / dh
            b["vz"] = 0.0; b["dh"] = dh; b["alvo"] = alvo
        self.pousos = []
        self._simula()
        # pozinho brilhante
        npz = 220
        a = rng.uniform(0, 2 * math.pi, npz); r = rng.uniform(0, 1, npz) ** 0.5
        self.pz = dict(p0=imp + np.stack([np.cos(a), np.sin(a)], 1) * r[:, None] * 160,
                       v=np.stack([np.cos(a), np.sin(a)], 1) * rng.uniform(60, 420, (npz, 1)) + [0, -120],
                       tam=rng.uniform(1.2, 3.2, npz), vida=rng.uniform(0.8, 2.2, npz), ph=rng.uniform(0, 6.3, npz),
                       fr=rng.uniform(8, 20, npz))

    # ---- física com pouso no chão (deita o bloco) ----
    def _simula(self, fps=30, dur=5.0):
        dt = 1 / 240
        for k, b in enumerate(self.b):
            p = b["c0"].astype(np.float64).copy(); v = b["v"].copy(); z = 0.0
            rot = Rot.identity(); est = []; modo = "voo"; t_ch = None; bateu = False
            for i in range(int(dur / dt)):
                d = i * dt
                if b is self.cab and not bateu and d >= b["dh"]:
                    p = b["alvo"].copy(); v = np.float64([320.0, -520.0]); b["w"] *= 1.6; bateu = True
                if modo == "voo":
                    v[1] += G * dt; p += v * dt; z += b["vz"] * dt * math.exp(-d)
                    rot = Rot.from_rotvec(b["eixo"] * b["w"] * dt) * rot
                    if p[1] > self.chao[0] + (k * 13) % 70 and v[1] > 0 and not (self.pernas[0] < p[0] < self.pernas[1]) and -60 < p[0] < W + 60:
                        modo = "chao"; t_ch = d; self.pousos.append(d)
                        # orientação deitada: normal para cima, giro aleatório no plano
                        yaw = Rot.from_rotvec([0, 0, (k * 1.7) % 6.28])
                        flat = Rot.from_rotvec([math.pi / 2 * 0.92, 0, 0]) * yaw
                        r0 = rot; vx = v[0] * 0.25
                else:
                    u = min(1.0, (d - t_ch) / 0.12)
                    key = Rot.concatenate([r0, flat])
                    rot = Slerp([0, 1], key)([u])[0]
                    p[0] += vx * math.exp(-10 * (d - t_ch)) * dt
                if i % (240 // fps) == 0:
                    est.append((p.copy(), z, rot.as_matrix()))
            b["est"] = est

    # ---- desenho ----
    def _proj(self, P, z0, pts3):
        s = F / (F - (z0 + pts3[:, 2]))
        return np.stack([P[0] + pts3[:, 0] * s, P[1] + pts3[:, 1] * s], 1), z0 + pts3[:, 2]

    def _bloco(self, cor, alfa, b, P, z0, R):
        poly = b["poly"]; n = len(poly)
        fr = np.column_stack([poly, np.full(n, T / 2)]) @ R.T
        bk = np.column_stack([poly, np.full(n, -T / 2)]) @ R.T
        pf, _ = self._proj(P, z0, fr); pb, _ = self._proj(P, z0, bk)
        nrm = R @ np.float64([0, 0, 1])
        frente_vis = nrm[2] > 0
        # laterais visíveis (de trás pra frente)
        lados = []
        for i in range(n):
            j = (i + 1) % n
            e = poly[j] - poly[i]
            on = np.float64([e[1], -e[0], 0]); on /= np.linalg.norm(on) + 1e-9
            no = R @ on
            if no[2] <= 0.02: continue
            zc = (fr[i, 2] + fr[j, 2] + bk[i, 2] + bk[j, 2]) / 4
            lados.append((zc, i, j, no))
        for zc, i, j, no in sorted(lados):
            q = np.float32([pf[i], pf[j], pb[j], pb[i]])
            sh = 0.72 + 0.30 * max(0.0, float(no @ LUZ))
            self._poli(cor, alfa, q, np.float32([0.93, 0.93, 0.91]) * sh)
        # tampa visível
        if frente_vis:
            sh = 0.80 + 0.22 * max(0.0, float(nrm @ LUZ))
            spec = 0.35 * max(0.0, float(nrm @ (LUZ + [0, 0, 1]) / np.linalg.norm(LUZ + [0, 0, 1]))) ** 30
            # homografia: plano local (x,y) -> tela (4 cantos de uma caixa no plano)
            box = np.float64([[-50, -50], [50, -50], [50, 50], [-50, 50]])
            b3 = np.column_stack([box, np.full(4, T / 2)]) @ R.T
            dst, _ = self._proj(P, z0, b3)
            Hm = cv2.getPerspectiveTransform(np.float32(box - b["toff"]), np.float32(dst))
            self._tex(cor, alfa, b["tex"], Hm, pf, sh, spec)
        else:
            sh = 0.78 + 0.22 * max(0.0, float(-nrm @ LUZ))
            self._poli(cor, alfa, np.float32(pb), np.float32([0.92, 0.92, 0.90]) * sh)

    def _poli(self, cor, alfa, q, c):
        x0, y0 = np.maximum(np.floor(q.min(0)).astype(int) - 1, 0); x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 2, [W, H])
        if x1 <= x0 or y1 <= y0: return
        m = np.zeros((y1 - y0, x1 - x0), np.uint8)
        cv2.fillPoly(m, [np.int32((q - [x0, y0]) * 8)], 255, cv2.LINE_AA, shift=3)
        a = (m.astype(np.float32) / 255)[..., None]
        cor[y0:y1, x0:x1] = cor[y0:y1, x0:x1] * (1 - a) + c * a
        alfa[y0:y1, x0:x1] = alfa[y0:y1, x0:x1] * (1 - a[..., 0]) + a[..., 0]

    def _tex(self, cor, alfa, tex, Hm, pf, sh, spec):
        x0, y0 = np.maximum(np.floor(pf.min(0)).astype(int) - 2, 0); x1, y1 = np.minimum(np.ceil(pf.max(0)).astype(int) + 3, [W, H])
        if x1 <= x0 or y1 <= y0: return
        Tm = np.float64([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]]) @ Hm
        wt = cv2.warpPerspective(tex, Tm, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
        a = wt[..., 3:4]
        c = np.clip(wt[..., :3] * sh + spec, 0, 1.2)
        cor[y0:y1, x0:x1] = cor[y0:y1, x0:x1] * (1 - a) + c * a
        alfa[y0:y1, x0:x1] = alfa[y0:y1, x0:x1] * (1 - a[..., 0]) + a[..., 0]

    def camada(self, d, sub=3, dur_q=1 / 30):
        """(cor sRGB HxWx3, alfa HxW) dos blocos no instante d (s após o soco), com borrão de movimento."""
        cor_t = np.zeros((H, W, 3), np.float32); a_t = np.zeros((H, W), np.float32)
        ns = sub if d < 1.2 else 1
        for k in range(ns):
            dd = d - dur_q * 0.5 * k / max(ns - 1, 1)
            cor = np.zeros((H, W, 3), np.float32); alfa = np.zeros((H, W), np.float32)
            i = int(round(max(dd, 0) * 30 * 8)) / 8          # interpola entre estados guardados
            for b in sorted(self.b, key=lambda b: b["est"][min(int(i), len(b["est"]) - 1)][1]):
                e = b["est"]; i0 = min(int(i), len(e) - 1); i1 = min(i0 + 1, len(e) - 1); u = i - int(i)
                P = e[i0][0] * (1 - u) + e[i1][0] * u; z0 = e[i0][1] * (1 - u) + e[i1][1] * u
                R = Rot.from_matrix(e[i0][2]) if u < 0.5 else Rot.from_matrix(e[i1][2])
                if P[1] > H + 300 or P[0] < -400 or P[0] > W + 400: continue
                self._bloco(cor, alfa, b, P, z0, R.as_matrix())
            cor_t += cor * alfa[..., None]; a_t += alfa
        a = a_t / ns
        cor = cor_t / np.maximum(a_t[..., None], 1e-6)
        return cor, a

    def pozinho(self, d):
        """lista de (x, y, raio, brilho) do pó brilhante."""
        z = self.pz
        p = z["p0"] + z["v"] * (1 - np.exp(-2.5 * d))[..., None] / 2.5 + np.float64([0, 90]) * d * d
        vivo = d < z["vida"]
        br = np.clip(1 - d / z["vida"], 0, 1) * (0.5 + 0.5 * np.sin(z["fr"] * d + z["ph"])) ** 2
        return [(p[i, 0], p[i, 1], z["tam"][i], br[i]) for i in np.nonzero(vivo)[0]]
