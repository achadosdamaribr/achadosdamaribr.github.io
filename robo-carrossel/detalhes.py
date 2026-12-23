#!/usr/bin/env python3
"""Achado Lar – série "achado nos detalhes" (estilo foto anotada, aprovado pela Mariana em 22/12).
anotar(cena, textos): recorta produto + mão, desfoca o fundo, contorna com tracejado e acha sozinho o lugar de cada texto.
Se não couber sem encostar no produto, devolve None e o robô tenta outra cena."""
import base64, io, math, random, re
import cv2
import numpy as np
from PIL import Image, ImageFont
import carrossel as C

W, H = 1080, 1350
CR, RO, RS, VI, ESC = "#FFF6EC", "#F6D9CF", "#F3B9AE", "#7A182C", "#2B1A17"
FT = str(C.F / "ComingSoon.ttf")
ESP = 1.5  # espaço entre letras
_S = {}


def recorte(img):
    """Máscara (0-255) de produto + mão."""
    from rembg import remove, new_session
    if "s" not in _S:
        import os
        try:
            _S["s"] = new_session(os.environ.get("RECORTE", "birefnet-general-lite"))  # precisa de ~6 GB de memória
        except Exception:
            _S["s"] = new_session("isnet-general-use")
    m = np.array(remove(img.convert("RGB"), session=_S["s"], only_mask=True))
    m = ((m > 110) * 255).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    n, r, st, _ = cv2.connectedComponentsWithStats(m)
    if n < 2:
        return m
    maior = st[1:, cv2.CC_STAT_AREA].max()
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] < maior * .06:
            m[r == i] = 0
    return cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))


def encaixar(cena, m, alt, f, braco):
    """Põe a cena (reduzida por f, se faltar espaço) numa tela 1080 x alt e completa as bordas com o próprio fundo.
    Devolve imagem, máscara, onde foi completado e a conversão de coordenadas."""
    im = cv2.cvtColor(np.array(cena.convert("RGB")), cv2.COLOR_RGB2BGR); w, h = int(W * f), int(H * f)
    if f < 1:
        im = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA); m = cv2.resize(m, (w, h))
    lado = 0 if braco and braco[0] < W - braco[2] else W - w if braco else (W - w) // 2  # o braço continua saindo da borda
    topo = (H - h) + (alt - H) // 2; b = (topo, alt - topo - h, lado, W - w - lado)
    ext = cv2.copyMakeBorder(np.zeros((h, w), np.uint8), *b, cv2.BORDER_CONSTANT, value=255)
    return cv2.copyMakeBorder(im, *b, cv2.BORDER_REFLECT_101), cv2.copyMakeBorder(m, *b, cv2.BORDER_CONSTANT, value=0), ext, (lambda x, y: (x * f + lado, y * f + topo))


def fundo(im, m, ext, caixa_braco):
    """Produto nítido, fundo desfocado e um pouco mais escuro; onde foi completado, desfoque bem maior."""
    alt = im.shape[0]; t = (270, alt // 4)
    p = cv2.resize(im, t); mp = cv2.dilate(cv2.resize(m, t), np.ones((9, 9), np.uint8))
    if ext.any():  # reflete o fundo já sem o produto, para não espelhar pedaços dele
        ys, xs = np.nonzero(ext == 0); y0, y1, x0, x1 = ys.min() // 4 + 1, ys.max() // 4, xs.min() // 4 + (1 if xs.min() else 0), (xs.max() + 1) // 4
        d = cv2.inpaint(p[y0:y1, x0:x1], (mp[y0:y1, x0:x1] > 20).astype(np.uint8), 5, cv2.INPAINT_TELEA)
        p = cv2.copyMakeBorder(d, y0, t[1] - y1, x0, t[0] - x1, cv2.BORDER_REFLECT_101)
        forte = cv2.GaussianBlur(cv2.copyMakeBorder(d, y0, t[1] - y1, x0, t[0] - x1, cv2.BORDER_REPLICATE), (0, 0), 26).astype(np.float32)
        g = cv2.GaussianBlur(cv2.dilate(cv2.resize(ext, t), np.ones((31, 31), np.uint8)), (0, 0), 14).astype(np.float32)[..., None] / 255
        bg = (forte * g + p.astype(np.float32) * (1 - g)).astype(np.uint8)
    else:
        bg = cv2.inpaint(p, (mp > 20).astype(np.uint8), 5, cv2.INPAINT_TELEA)
    bg = cv2.GaussianBlur(cv2.resize(bg, (W, alt), interpolation=cv2.INTER_CUBIC), (0, 0), 9).astype(np.float32)
    if caixa_braco:  # a manga nem sempre entra no recorte: ali o fundo fica nítido, com borda suave
        x0, y0, x1, y1 = [int(v) for v in caixa_braco]; z = np.zeros((alt, W), np.uint8); z[max(0, y0):y1, max(0, x0):min(W, x1)] = 255
        if x1 > W - 30:
            z = cv2.copyMakeBorder(z, 0, 0, 0, 120, cv2.BORDER_REPLICATE)
        z = cv2.GaussianBlur(z, (0, 0), 20)[:, :W].astype(np.float32)[..., None] / 255
        bg = im.astype(np.float32) * z + bg * (1 - z)
    al = cv2.GaussianBlur(cv2.erode(m, np.ones((3, 3), np.uint8)), (0, 0), 1.6).astype(np.float32)[..., None] / 255
    so = cv2.GaussianBlur(m, (0, 0), 22).astype(np.float32)[..., None] / 255
    esc_ = np.float32([.84, .82, .84]) * (1 - .22 * so)
    lum = float(np.percentile((bg * esc_).mean(2)[m == 0], 80)) if (m == 0).any() else 120
    if lum > 138:
        esc_ = esc_ * (138 / lum)
    if caixa_braco:
        esc_ = esc_ * (1 - z) + .96 * z
    return (im * al + bg * esc_ * (1 - al)).clip(0, 255).astype(np.uint8)


def larg(t, s):
    return ImageFont.truetype(FT, s).getlength(t) + ESP * len(t)


def quebra(t, s, mx):
    ls, a = [], ""
    for p in t.split():
        if a and larg(a + " " + p, s) > mx:
            ls.append(a); a = p
        else:
            a = (a + " " + p).strip()
    return ls + [a]


class Bloco:
    def __init__(b, tipo, linhas, s, alvo=None):
        b.tipo, b.linhas, b.s, b.alvo = tipo, linhas, s, alvo
        ent = {"faixa": 1.62, "check": 1.28}.get(tipo, 1.16); b.ent = int(s * ent)
        b.w = int(max(larg(l, s) for l in linhas)) + {"faixa": 92, "check": 58}.get(tipo, 0) + (int(s * .9) if tipo == "faixa" else 0)
        b.h = b.ent * len(linhas); b.x = b.y = 0
        b.rot = {"faixa": -5, "nota": -4}.get(tipo, 0)

    def caixa(b, f=0):
        e = int(abs(math.sin(math.radians(b.rot))) * b.w / 2) + f
        return b.x - f, b.y - e, b.x + b.w + f, b.y + b.h + e


def posicionar(b, ocup, dist, pref, alt, rnd):
    """Procura o lugar livre de menor custo. ocup: 255 = ocupado (imagem integral)."""
    e = int(abs(math.sin(math.radians(b.rot))) * b.w / 2) + 8
    melhor = None
    for y in range(44 + e, alt - 84 - b.h - e, 14):
        for x in range(40, W - 40 - b.w, 14):
            x0, y0, x1, y1 = x - 12, y - e, x + b.w + 12, y + b.h + e
            if ocup[y1, min(x1, W)] - ocup[y0, min(x1, W)] - ocup[y1, max(x0, 0)] + ocup[y0, max(x0, 0)] > 0:
                continue
            c = pref(x + b.w / 2, y + b.h / 2) + rnd.random() * 6
            if melhor is None or c < melhor[0]:
                melhor = (c, x, y)
    if not melhor:
        return False
    _, b.x, b.y = melhor
    return True


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;")


def faixa_svg(b, rnd):
    R, q = rnd.uniform, []
    n = len(b.linhas)
    for i, l in enumerate(b.linhas):
        lw = larg(l, b.s) + 84 + (b.s * .95 if i == n - 1 else 0)
        x = b.x + (b.w - lw) * (.15 if i % 2 == 0 and n > 1 else .85 if n > 1 else .5); y = b.y + i * b.ent; h = b.ent + 5
        p = [(x + lw * k / 7, y + R(-3, 3)) for k in range(8)] + [(x + lw + R(-15, 19), y + h * k / 8) for k in range(1, 8)]
        p += [(x + lw * k / 7, y + h + R(-3, 3)) for k in range(7, -1, -1)] + [(x + R(-19, 13), y + h * k / 8) for k in range(7, 0, -1)]
        q.append((f'<path d="M{" L".join(f"{a:.0f} {c:.0f}" for a, c in p)}Z" fill="{RO}" stroke="{RO}" stroke-width="5" stroke-linejoin="round"/>',
                  f'<text x="{x + 42:.0f}" y="{y + b.ent * .5 + b.s * .33:.0f}" font-size="{b.s}" fill="{ESC}" stroke="{ESC}" stroke-width="1.1">{esc(l)}</text>'
                  + (coracao(x + lw - 42 - b.s * .3, y + b.ent * .5, b.s / 30, VI) if i == n - 1 else "")))
    cx, cy = b.x + b.w / 2, b.y + b.h / 2
    return f'<g transform="rotate({b.rot} {cx:.0f} {cy:.0f})">{"".join(a for a, _ in q)}{"".join(t for _, t in q)}</g>'


def coracao(x, y, s, c=RS, r=-8):
    return f'<path transform="translate({x:.0f} {y:.0f}) rotate({r}) scale({s:.2f})" d="M0 9C-15 -3 -11 -15 -4 -13C-1 -12 0 -8 0 -6C1 -10 4 -14 8 -13C15 -10 11 1 0 10" fill="none" stroke="{c}" stroke-width="{3.4 / s:.2f}" stroke-linecap="round"/>'


def brilho(x, y, s, c=CR):
    return f'<path transform="translate({x:.0f} {y:.0f}) scale({s:.2f})" d="M0 -14C1.5 -4 4 -1.5 11 0C4 1.5 1.5 4 0 14C-1.5 4 -4 1.5 -11 0C-4 -1.5 -1.5 -4 0 -14Z" fill="none" stroke="{c}" stroke-width="{3 / s:.2f}" stroke-linejoin="round"/>'


def flor(x, y, s, c=RS):
    q = "".join(f'<ellipse cx="0" cy="-10" rx="5" ry="8" transform="rotate({i * 72})"/>' for i in range(5))
    return f'<g transform="translate({x:.0f} {y:.0f}) scale({s:.2f})" fill="none" stroke="{c}" stroke-width="{3 / s:.2f}">{q}<circle r="2.6"/></g>'


def texto_svg(b):
    cx, cy = b.x + b.w / 2, b.y + b.h / 2; t = ""
    for i, l in enumerate(b.linhas):
        y = b.y + i * b.ent + b.ent * .5 + b.s * .33; x = b.x
        if b.tipo == "check":
            q = b.s * .66
            t += f'<rect x="{x}" y="{y - q:.0f}" width="{q:.0f}" height="{q:.0f}" rx="4" fill="none" stroke="{CR}" stroke-width="4"/><path d="M{x + 6} {y - q * .55:.0f}L{x + q * .45:.0f} {y - q * .22:.0f}L{x + q * 1.15:.0f} {y - q * 1.25:.0f}" fill="none" stroke="{CR}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
            x += 54
        t += f'<text x="{x}" y="{y:.0f}" font-size="{b.s}" fill="{CR}" stroke="{CR}" stroke-width="1.4">{esc(l)}</text>'
    return f'<g transform="rotate({b.rot} {cx:.0f} {cy:.0f})">{t}</g>'


def seta(b, m_out, blocos, rnd):
    """Curva da borda do texto até encostar no contorno do produto, na direção do detalhe."""
    tx, ty = b.alvo; x0, y0, x1, y1 = b.caixa(10); cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    dx, dy = tx - cx, ty - cy
    k = min((x1 - cx) / abs(dx) if dx else 9, (y1 - cy) / abs(dy) if dy else 9)
    sx, sy = cx + dx * k, cy + dy * k
    n = int(math.hypot(tx - sx, ty - sy)); fim = None
    for i in range(0, max(n, 1), 3):
        x, y = sx + (tx - sx) * i / n, sy + (ty - sy) * i / n
        if 0 <= int(y) < m_out.shape[0] and 0 <= int(x) < W and m_out[int(y), int(x)]:
            fim = (x, y); break
    if not fim:
        return "", None
    d = math.hypot(fim[0] - sx, fim[1] - sy)
    if d < 26:
        return "", None  # já está encostado: dispensa seta
    ux, uy = (fim[0] - sx) / d, (fim[1] - sy) / d
    fx, fy = fim[0] - ux * 8, fim[1] - uy * 8
    for lado in rnd.sample([1, -1], 2):
        g = min(60, d * .28) * lado; mx, my = (sx + fx) / 2 - uy * g, (sy + fy) / 2 + ux * g
        pts = [((1 - t) ** 2 * sx + 2 * t * (1 - t) * mx + t * t * fx, (1 - t) ** 2 * sy + 2 * t * (1 - t) * my + t * t * fy) for t in np.linspace(0, 1, 24)]
        if any(o is not b and o.caixa(6)[0] < x < o.caixa(6)[2] and o.caixa(6)[1] < y < o.caixa(6)[3] for o in blocos for x, y in pts):
            continue
        a = math.degrees(math.atan2(fy - my, fx - mx))
        return (f'<path d="M{sx:.0f} {sy:.0f}Q{mx:.0f} {my:.0f} {fx:.0f} {fy:.0f}" fill="none" stroke="{CR}" stroke-width="5" stroke-linecap="round"/>'
                f'<path transform="translate({fx:.0f} {fy:.0f}) rotate({a:.0f})" d="M-17 -12L0 0L-17 12" fill="none" stroke="{CR}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'), pts
    return "", None


def contorno(m, braco, alt):
    """Tracejado em volta do produto, aberto onde entra o braço e nas bordas da foto."""
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (53, 53)); g = cv2.dilate(m, k)
    g = ((cv2.GaussianBlur(g, (0, 0), 13) > 127) * 255).astype(np.uint8)
    cs, _ = cv2.findContours(g, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); s = []
    for c in cs:
        if len(c) < 260:
            continue
        pts = c[:, 0, :]; ok = (pts[:, 0] > 16) & (pts[:, 0] < W - 16) & (pts[:, 1] > 16) & (pts[:, 1] < alt - 16)
        if braco is not None:
            ok &= braco[pts[:, 1], pts[:, 0]] == 0
        if ok.all():
            tr = [pts]
        else:
            i0 = int(np.argmin(ok)); p2, o2 = np.roll(pts, -i0, 0), np.roll(ok, -i0); tr, a = [], []
            for p, o in zip(p2, o2):
                if o:
                    a.append(p)
                elif a:
                    tr.append(np.array(a)); a = []
            if a:
                tr.append(np.array(a))
        for t in tr:
            if len(t) > 70:
                s.append(f'<path d="M{" L".join(f"{x} {y}" for x, y in t[::5])}" fill="none" stroke="{CR}" stroke-width="6" stroke-dasharray="24 17" stroke-linecap="round" stroke-linejoin="round"/>')
    return "".join(s), g


def render(svg, alt):
    from playwright.sync_api import sync_playwright
    b64 = base64.b64encode(open(FT, "rb").read()).decode(); n64 = base64.b64encode(open(C.F / "Nunito.ttf", "rb").read()).decode()
    h = f"<style>@font-face{{font-family:H;src:url(data:font/ttf;base64,{b64})}}@font-face{{font-family:N;src:url(data:font/ttf;base64,{n64})}}body{{margin:0}}</style>{svg}"
    with sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception:
            b = p.chromium.launch(channel="chrome")  # GitHub: o Chrome já vem instalado
        g = b.new_page(viewport=dict(width=W, height=alt)); g.set_content(h); g.evaluate("document.fonts.ready"); g.wait_for_timeout(400)
        im = Image.open(io.BytesIO(g.screenshot())).convert("RGB"); b.close()
    return im


def anotar(cena, frase=None, notas=(), checks=(), frase2=None, braco=None, story=False, semente=1, mascara=None, escala=1.0):
    """cena 1080x1350. notas: [(texto, (x, y) do detalhe na cena)]. braco: caixa (x0, y0, x1, y1) da mão/braço ou None."""
    rnd = random.Random(semente); alt = 1920 if story else H
    m = mascara if mascara is not None else recorte(cena)
    area = (m > 0).mean()
    if not .06 < area < .62:
        return None, f"recorte ruim ({area:.0%})"
    m0 = m; im, m, ext, conv = encaixar(cena, m, alt, escala, braco)

    def falta(motivo):  # não coube: mostra a cena um pouco menor, com mais fundo em volta
        if escala > .8:
            return anotar(cena, frase, notas, checks, frase2, braco, story, semente, m0, escala - .1)
        return None, motivo
    bm = cb = None
    if braco:
        cb = (*conv(*braco[:2]), *conv(*braco[2:])); bm = np.zeros((alt, W), np.uint8); x0, y0, x1, y1 = [int(v) for v in cb]; bm[max(0, y0):y1, max(0, x0):x1] = 255
    base = fundo(im, m, ext, cb)
    tr, out = contorno(m, bm, alt)
    ocup = cv2.dilate(out, np.ones((21, 21), np.uint8)); livre = ocup.copy(); blocos = []
    if story:  # o Instagram cobre o alto e o pé do story
        ocup[:190] = 255; ocup[alt - 250:] = 255
    ys, xs = np.nonzero(m); cxp, cyp = xs.mean(), ys.mean()

    def por(b, pref):
        integ = cv2.integral((ocup > 0).astype(np.uint8))
        if not posicionar(b, integ, None, pref, alt, rnd):
            return False
        x0, y0, x1, y1 = b.caixa(14); ocup[max(0, y0):y1, max(0, x0):x1] = 255; blocos.append(b); return True

    if frase:  # principal: em cima, a maior que couber
        for s in (78, 72, 66, 60, 54):
            ls = quebra(frase, s, 560 if len(frase) > 14 else 700)
            if len(ls) <= 2 and por(Bloco("faixa", ls, s), lambda x, y: y * 1.2 + abs(x - 380) * .15):
                break
        else:
            return falta("sem espaço para a frase")
    dt = cv2.distanceTransform((out == 0).astype(np.uint8), cv2.DIST_L2, 5)

    def folga(b, x, y):  # deixa 70 a 150 px entre o texto e o contorno, para a seta aparecer
        q = [(x, y - b.h / 2), (x, y + b.h / 2), (x - b.w / 2, y), (x + b.w / 2, y)]
        d = min(dt[int(min(max(j, 0), alt - 1)), int(min(max(i, 0), W - 1))] for i, j in q)
        # a seta não pode atravessar o produto para chegar no detalhe
        meio = sum(m[int(y + (al[1] - y) * k / 14), int(x + (al[0] - x) * k / 14)] > 0 for k in range(1, 14) if 0 <= int(x + (al[0] - x) * k / 14) < W and 0 <= int(y + (al[1] - y) * k / 14) < alt)
        return ((70 - d) * 5 if d < 70 else max(0, d - 150) * .5) + meio * 22
    postas = 0
    for t, (ax, ay) in notas:
        al = conv(ax, ay)
        for s, mx in ((50, 400), (46, 330), (44, 260)):
            ls = quebra(t, s, mx)
            b = Bloco("nota", ls, s, al)
            if len(ls) <= 3 and por(b, lambda x, y: math.hypot(x - al[0], (y - al[1]) * 1.1) + folga(b, x, y)):
                postas += 1; break
    if notas and postas < min(2, len(notas)):
        return falta("sem espaço para os comentários")
    if checks:
        for s in (48, 44):
            if por(Bloco("check", list(checks), s), lambda x, y: (alt - y) * .8 + abs(x - 190) * .3):
                break
    if frase2:
        for s in (52, 46):
            ls = quebra(frase2, s, 470)
            if len(ls) <= 2 and por(Bloco("faixa", ls, s), lambda x, y: (alt - y) * .8 + abs(x - 800) * .3):
                if blocos[-1].y < alt * .6:
                    blocos.pop()  # colada na frase principal fica pesado: melhor sem
                break
    setas = ""
    for b in blocos:
        if b.alvo:
            q, pts = seta(b, out, blocos, rnd); setas += q
            if not pts and min(dt[int(min(max(j, 0), alt - 1)), int(min(max(i, 0), W - 1))] for i, j in ((b.x + b.w / 2, b.y), (b.x + b.w / 2, b.y + b.h), (b.x, b.y + b.h / 2), (b.x + b.w, b.y + b.h / 2))) > 60:
                b.tipo = "fora"  # comentário longe e sem seta não faz sentido: sai
            for x, y in pts or []:
                cv2.circle(ocup, (int(x), int(y)), 26, 255, -1)
    if bm is not None:
        ocup[bm > 0] = 255  # nada de desenho em cima do braço
    ocup[alt - 70:] = 255; ocup[:24] = 255; ocup[:, :22] = 255; ocup[:, W - 22:] = 255
    if story:
        ocup[60:190] = livre[60:190]; ocup[alt - 250:alt - 90] = livre[alt - 250:alt - 90]
    # desenhinhos: só onde sobrou espaço
    des = ""; feitos = []
    for i in range(14 if not story else 24):
        d = cv2.distanceTransform((ocup == 0).astype(np.uint8), cv2.DIST_L2, 5); ys, xs = np.nonzero(d > 34)
        if not len(ys):
            break
        k = rnd.randrange(len(ys)); x, y = int(xs[k]), int(ys[k]); f = [brilho, flor, brilho, coracao][i % 4]
        if any(g is f and math.hypot(x - a, y - c) < 330 for g, a, c in feitos):
            f = next((g for g in (brilho, coracao, flor) if not any(h is g and math.hypot(x - a, y - c) < 330 for h, a, c in feitos)), brilho)
        feitos.append((f, x, y))
        des += f(x, y, rnd.uniform(1.5, 2.0) if f is not flor else rnd.uniform(1.8, 2.2), *( [CR] if i % 8 == 7 else [])); cv2.circle(ocup, (x, y), 78, 255, -1)
    j = base64.b64encode(cv2.imencode(".jpg", base, [1, 94])[1]).decode()
    pe = alt - 20 if not story else alt - 60
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{alt}" viewBox="0 0 {W} {alt}" font-family="H" letter-spacing="{ESP}">'
           f'<defs><filter id="s" x="0" y="0" width="{W}" height="{alt}" filterUnits="userSpaceOnUse"><feDropShadow dx="0" dy="2" stdDeviation="4" flood-color="#2a1608" flood-opacity=".8"/></filter></defs>'
           f'<image href="data:image/jpeg;base64,{j}" width="{W}" height="{alt}"/><g filter="url(#s)">{tr}{setas}{des}{"".join(texto_svg(b) for b in blocos if b.tipo not in ("faixa", "fora"))}</g>'
           f'{"".join(faixa_svg(b, rnd) for b in blocos if b.tipo == "faixa")}'
           f'<g font-family="N" font-size="25" fill="{CR}" letter-spacing="0" filter="url(#s)"><text x="{W / 2}" y="{pe}" text-anchor="middle">@meu.achadolar  ·  imagem ilustrativa feita com IA</text></g></svg>')
    return render(svg, alt), ""


# ---------------- textos (Gemini olha a cena pronta) ----------------
SEM_PROVA = re.compile(r"resistent|dur[aá]ve|melhor|barat|pre[cç]o|garant|qualidade|imperme|inox|bambu(?! )|original|econom|silencios|potent|r[aá]pid|segur|vale|inteligent|f[aá]cil|firme|equil[ií]b|alcan|tudo|sempre|nunca|confort|pr[aá]tic|encaixe|perfeit|incr[ií]v|transform|link|comiss|afiliad|\d+ ?(cm|ml|l|w|kg|reais)|r\$", re.I)


def julgar(prod, nome, notas):
    """Segundo olhar, só nas frases: fica com o que dá para comprovar na foto da loja ou no nome."""
    import os, requests
    ped = (f"Foto da loja do produto \"{nome}\". Outra pessoa escreveu estes comentários sobre ele:\n" + "\n".join(f"{i}. {t}" for i, (t, _) in enumerate(notas)) +
           "\nPara cada um responda: prova = o que exatamente na foto ou no nome comprova (ou \"nada\"); comprovado = true só se a peça citada existe na foto e a frase não promete resultado, facilidade, resistência ou uso; "
           "natural = true só se a frase soa natural em português do Brasil, como uma amiga falaria; graca = nota de 0 a 10 de quanto a frase é gostosa de ler. "
           'Seja severo. Responda só JSON {"itens": [{"n": número, "prova": texto, "comprovado": bool, "natural": bool, "graca": número}]}')
    r = requests.post("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent", headers={"x-goog-api-key": os.environ["GEMINI_KEY"]}, timeout=90,
                      json={"contents": [{"parts": [{"text": ped}, {"inline_data": {"mime_type": "image/jpeg", "data": C._jpg64(prod)}}]}], "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}})
    it = C._json(r.json()["candidates"][0]["content"]["parts"][0]["text"]).get("itens", [])
    bons = sorted([x for x in it if x.get("comprovado") is True and x.get("natural") is True and isinstance(x.get("n"), int) and x["n"] < len(notas)], key=lambda x: -float(x.get("graca") or 0))
    fica = []
    for x in bons:  # não repete a mesma parte do produto
        t, (a, b) = notas[x["n"]]
        if all(math.hypot(a - c, b - d) > 90 for _, (c, d) in fica):
            fica.append((t, (a, b)))
    print("  juiz:", [(notas[x["n"]][0], x.get("comprovado"), x.get("natural"), x.get("graca")) for x in it if isinstance(x.get("n"), int) and x["n"] < len(notas)])
    return fica[:3]


def textos(prod, cena, nome, evitar=()):
    """Frase, comentários com o ponto do detalhe, checklist e caixa do braço. Só o que se vê ou está no nome."""
    ped = (f"Imagem 1: foto da loja do produto \"{nome}\". Imagem 2: cena com o mesmo produto. Você escreve anotações à mão sobre a imagem 2, em português do Brasil, "
           "tom de amiga carinhosa, tudo minúsculo, com acentos certos.\nResponda só JSON:\n"
           '{"frase": frase principal de 14 a 32 letras que cita o produto pelo nome simples (ex.: "o mini mop mais lindinho!"),\n'
           ' "notas": lista de 7 objetos {"texto": comentário de 8 a 30 letras sobre UM detalhe visível, "ponto": [y, x] desse detalhe na imagem 2, de 0 a 1000},\n'
           ' "checks": 3 qualidades de 1 a 2 palavras (até 14 letras), diferentes das notas,\n'
           ' "frase2": frase curta de fechamento de 12 a 24 letras sobre o cômodo ou a rotina,\n'
           ' "braco": [y0, x0, y1, x1] caixa de mão, braço e manga na imagem 2, de 0 a 1000, ou null se não houver mão,\n'
           ' "produto": [y0, x0, y1, x1] caixa justa só do produto (com o que faz parte dele), sem móvel nem mão, de 0 a 1000}\n'
           "Jeito das notas: descreva com carinho o que se VÊ, como quem aponta com o dedo. Bom: 'a luz passa pelos vãos', 'trancinha feita de corda', 'toque de cobre aqui', 'tampa que combina', 'dobra no meio' (se o nome disser dobrável). "
           "Ruim: promessa de resultado ('alcança tudo', 'aperta fácil', 'dá equilíbrio') e descrição seca ('cabo branco', 'base marrom', 'detalhe lindo'). Se citar cor, confira na imagem 1. "
           "Os checks são adjetivos que completam 'ele é...': 'delicado', 'compacto', 'dobrável', 'charmoso'; nunca cor, material nem nome de peça.\n"
           "Regras: escreva apenas o que qualquer pessoa vê nas DUAS imagens ou lê no nome do produto. Não invente material, medida, resistência, qualidade, preço, resultado nem uso. "
           "Cada nota fala de uma parte diferente do produto e o ponto fica em cima dessa parte. Não fale da mão, da manga nem do cenário. Não use os objetos do cenário."
           + (f" Já foi dito em outro slide, não repita: {', '.join(evitar)}." if evitar else ""))
    import os, requests
    for m in ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"] * 2:
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", headers={"x-goog-api-key": os.environ["GEMINI_KEY"]}, timeout=120,
                              json={"contents": [{"parts": [{"text": ped}, {"text": "Imagem 1:"}, {"inline_data": {"mime_type": "image/jpeg", "data": C._jpg64(prod)}},
                                                            {"text": "Imagem 2:"}, {"inline_data": {"mime_type": "image/jpeg", "data": C._jpg64(cena, 1024)}}]}],
                                    "generationConfig": {"temperature": .7, "responseMimeType": "application/json"}})
            j = C._json(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            lim = lambda t, a, b: isinstance(t, str) and a <= len(t.strip()) <= b and not SEM_PROVA.search(t)
            if not lim(j.get("frase"), 10, 36):
                print("frase recusada", j.get("frase")); continue
            notas = [(n["texto"].strip().lower(), (n["ponto"][1] * W / 1000, n["ponto"][0] * H / 1000)) for n in j.get("notas", []) if lim(n.get("texto"), 5, 34) and len(n.get("ponto") or []) == 2]
            if len(notas) < 2:
                print("notas recusadas", j.get("notas")); continue
            notas = julgar(prod, nome, notas)
            if len(notas) < 2:
                print("o juiz das frases deixou só", notas); continue
            ch = [c.strip().lower() for c in j.get("checks", []) if lim(c, 3, 16)][:3]; b = j.get("braco")
            return {"frase": j["frase"].strip().lower(), "notas": notas[:3], "checks": ch if len(ch) > 1 else [], "frase2": j["frase2"].strip().lower() if lim(j.get("frase2"), 8, 28) else None,
                    "braco": (b[1] * W / 1000 - 10, b[0] * H / 1000 - 10, b[3] * W / 1000 + 10, b[2] * H / 1000 + 10) if isinstance(b, list) and len(b) == 4 else None,
                    "produto": [q[1] * W / 1000, q[0] * H / 1000, q[3] * W / 1000, q[2] * H / 1000] if isinstance(q := j.get("produto"), list) and len(q) == 4 else None}
        except Exception as e:
            print("textos:", m, e)
    return None


def final(cena, semente=1):
    """Último slide no mesmo estilo: fundo desfocado, faixas e desenhinhos."""
    rnd = random.Random(semente); im = cv2.cvtColor(np.array(cena.convert("RGB")), cv2.COLOR_RGB2BGR)
    bg = (cv2.GaussianBlur(im, (0, 0), 16).astype(np.float32) * .72).clip(0, 255).astype(np.uint8); j = base64.b64encode(cv2.imencode(".jpg", bg, [1, 92])[1]).decode()
    a = Bloco("nota", ["quer achados assim?"], 62); b = Bloco("faixa", ["comenta CASA"], 116); c = Bloco("nota", ["e eu te mostro", "onde achar"], 62)
    y = 400
    for k in (a, b, c):
        k.x, k.y = (W - k.w) // 2, y; y += k.h + 74
    ocup = np.zeros((H, W), np.uint8)
    for k in (a, b, c):
        x0, y0, x1, y1 = k.caixa(24); ocup[y0:y1, max(0, x0):x1] = 255
    ocup[H - 80:] = 255; ocup[:40] = 255; ocup[:, :36] = 255; ocup[:, W - 36:] = 255; des = ""
    for i in range(18):
        d = cv2.distanceTransform((ocup == 0).astype(np.uint8), cv2.DIST_L2, 5); ys, xs = np.nonzero(d > 36)
        if not len(ys):
            break
        k = rnd.randrange(len(ys)); x, yy = int(xs[k]), int(ys[k]); f = [brilho, flor, coracao][i % 3]
        des += f(x, yy, rnd.uniform(1.8, 2.4)); cv2.circle(ocup, (x, yy), 105, 255, -1)
    return render(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="H" letter-spacing="{ESP}"><defs><filter id="s" x="0" y="0" width="{W}" height="{H}" filterUnits="userSpaceOnUse"><feDropShadow dx="0" dy="2" stdDeviation="4" flood-color="#2a1608" flood-opacity=".8"/></filter></defs>'
                  f'<image href="data:image/jpeg;base64,{j}" width="{W}" height="{H}"/><g filter="url(#s)">{des}{texto_svg(a)}{texto_svg(c)}</g>{faixa_svg(b, rnd)}'
                  f'<text x="{W / 2}" y="{H - 24}" font-family="N" font-size="25" fill="{CR}" letter-spacing="0" text-anchor="middle">@meu.achadolar</text></svg>', H)


def limpar(m, produto, braco):
    """Tira do recorte o móvel onde o produto está apoiado: só fica o que está na caixa do produto ou do braço."""
    if not produto:
        return m
    k = np.zeros_like(m); f = 14
    for c in (produto, braco):
        if c:
            x0, y0, x1, y1 = [int(v) for v in c]; k[max(0, y0 - f):y1 + f, max(0, x0 - f):x1 + f] = 255
    r = cv2.bitwise_and(m, k)
    return r if (r > 0).sum() > .35 * (m > 0).sum() else m
