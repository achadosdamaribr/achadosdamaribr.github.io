#!/usr/bin/env python3
"""Achado Lar – rodízio de 12 capas em rodízio (pedido da Mariana, 22/12: as capas estavam todas iguais).
Cada estilo muda a fonte da frase principal, a fonte e a cor da palavra de destaque, o jeito de destacar e o alinhamento.
O slide final do mesmo post usa o mesmo estilo. Base: as 18 referências de claude/referencias-legendas-na-foto.md."""
import math, re
from PIL import Image, ImageDraw, ImageFilter
import carrossel as C

W, H = C.W, C.H
BRANCO, CREME, AMARELO = (255, 255, 255), (255, 244, 220), (255, 233, 140)
ROSA, PESSEGO, VERDE_CLARO = (255, 205, 210), (255, 196, 140), (214, 226, 178)
CARAMELO, CEREJA, VERDE, TERRACOTA = (201, 122, 58), (163, 25, 46), (62, 84, 48), (190, 92, 40)

# base/dest = (arquivo, peso ou None, tamanho). modo = como a palavra é destacada.
VINHO, BLUSH = (122, 24, 44), (252, 228, 228)
ESTILOS = {
    # delicados, clássicos e femininos (pedido da Mariana, 22/12 à noite: pincelada e adesivo estavam grosseiros)
    "princesa":  dict(base=("Cormorant.ttf", 700, 122), dest=("GreatVibes.ttf", None, 245), cor=BRANCO, cor_d=BRANCO, modo="brilho", fundo=ROSA, traco=2,
                      alinha="centro", sozinha=True, serie=("Montserrat.ttf", 700, 34), serie_caps=True),
    "seda":      dict(base=("Cormorant.ttf", 700, 122), dest=("Cormorant-Italic.ttf", 700, 164), cor=BRANCO, cor_d=VINHO, modo="seda", fundo=BLUSH,
                      alinha="centro", sozinha=True, serie=("Montserrat.ttf", 700, 34), serie_caps=True),
    "faixa":     dict(base=("Nunito.ttf", 850, 96), dest=("Nunito.ttf", 850, 96), cor=BRANCO, cor_d=BRANCO, modo="faixa", fundo=CARAMELO,
                      alinha="centro", serie=("DancingScript.ttf", 600, 70)),
    "revista":   dict(base=("PlayfairDisplay.ttf", 800, 92), dest=("PlayfairDisplay-Italic.ttf", 800, 150), cor=CREME, cor_d=AMARELO, modo="risco", fundo=AMARELO,
                      alinha="esq", serie=("Montserrat.ttf", 700, 34), serie_caps=True),
    "cursiva":   dict(base=("Montserrat.ttf", 800, 78), dest=("OleoScript-Bold.ttf", None, 172), cor=BRANCO, cor_d=AMARELO, modo="nada", fundo=AMARELO,
                      alinha="centro", sozinha=True, serie=("Montserrat.ttf", 700, 34), serie_caps=True),
    "pilula":    dict(base=("Bitter.ttf", 900, 104), dest=("Bitter.ttf", 900, 112), cor=BRANCO, cor_d=BRANCO, modo="pilula", fundo=VERDE, escuro=85,
                      alinha="esq", serie=("Pacifico.ttf", None, 54)),
    "mao":       dict(base=("CaveatBrush.ttf", None, 112), dest=("Poppins-Black.ttf", None, 118), cor=BRANCO, cor_d=BRANCO, modo="circulo", fundo=AMARELO,
                      alinha="centro", caps_d=True, sozinha=True, serie=("CaveatBrush.ttf", None, 62)),
}
# Variações de cor (gosto da Mariana, 22/12: amou "revista" e "mao"; por isso aparecem mais vezes)
for _n, _b, _m in [("revista-rosa", "revista", dict(cor_d=ROSA, fundo=ROSA)), ("revista-pessego", "revista", dict(cor_d=PESSEGO, fundo=PESSEGO)),
                   ("revista-verde", "revista", dict(cor_d=VERDE_CLARO, fundo=VERDE_CLARO)), ("mao-rosa", "mao", dict(fundo=ROSA)),
                   ("princesa-rosa", "princesa", dict(dest=("Parisienne.ttf", None, 215), cor_d=ROSA, fundo=CREME))]:
    ESTILOS[_n] = {**ESTILOS[_b], **_m}
ORDEM = ["faixa", "revista", "seda", "mao", "revista-rosa", "princesa", "cursiva", "revista-pessego", "pilula", "mao-rosa", "revista-verde", "princesa-rosa"]


def proximo(usados):
    """Estilo do próximo post: continua a ordem a partir do último usado."""
    ult = next((e for e in reversed(usados) if e in ORDEM), None)
    return ORDEM[(ORDEM.index(ult) + 1) % len(ORDEM)] if ult else ORDEM[0]


def _f(spec, k=1.0):
    return C.fonte(spec[0], int(spec[2] * k), spec[1])


def _palavras(titulo, destaque, e):
    """[(texto, é destaque, cola na anterior)]"""
    m = re.search(re.escape(destaque), titulo, re.I)
    a, d, b = titulo[:m.start()], titulo[m.start():m.end()], titulo[m.end():]
    pt = re.match(r"[,.!?:]+", b)  # a vírgula fica junto da palavra marcada
    if pt:
        d, b = d + pt.group(), b[pt.end():]
    if e.get("caps"):
        a, d, b = a.upper(), d.upper(), b.upper()
    if e.get("caps_d"):
        d = d.upper()
    out = [(p, False, False) for p in a.split()] + [(d, True, False)]
    cola = bool(b) and not b[0].isspace()
    for i, p in enumerate(b.split()):
        out.append((p, False, cola and i == 0))
    return out


def _linhas(d, pal, e, fb, fd, maxw):
    esp = d.textlength(" ", font=fb); linhas, atual, larg = [], [], 0
    for t, dest, cola in pal:
        w = d.textlength(t, font=fd if dest else fb); s = 0 if (not atual or cola) else esp
        if atual and e["modo"] in ("faixa", "pilula", "seda") and (dest or atual[-1][1]):
            s += 24
        so = e.get("sozinha") and not cola and atual and (dest or atual[-1][1] or (len(atual) > 1 and atual[-2][1] and atual[-1][0] in ",.!?"))
        if atual and not cola and (larg + s + w > maxw or so):
            linhas.append(atual); atual, larg, s = [], 0, 0
        atual.append((t, dest, larg + s, w)); larg += s + w
    linhas.append(atual)
    for i in range(1, len(linhas)):  # linha com uma palavrinha só ("a", "de"): puxa a anterior junto
        if len(linhas[i]) == 1 and len(linhas[i][0][0]) <= 3 and not linhas[i][0][1] and len(linhas[i - 1]) > 2 and not linhas[i - 1][-1][1]:
            t, _, _, w = linhas[i - 1].pop(); q = linhas[i][0]
            linhas[i] = [(t, False, 0, w), (q[0], False, w + esp, q[3])]
    return linhas


def _altura(d, l, e, fb, fd, k):
    """(quanto a linha sobe, quanto desce) a partir da linha de base, contando a marca da palavra."""
    up, dn = 0, 0
    for t, dest, _, _ in l:
        b = d.textbbox((0, 0), t, font=fd if dest else fb, anchor="ls"); m = {"faixa": 18, "pilula": 20, "seda": 24, "brilho": 10, "circulo": 42, "nada": 16}.get(e["modo"], 0) if dest else 0
        up, dn = max(up, -b[1] + m), max(dn, b[3] + m + (30 if dest and e["modo"] == "risco" else 0))
    z = e["base"][2] * k
    return max(up, z * .72), max(dn, z * .2)


def _escurecer(img, caixa, alvo=105):
    """Escurece só atrás do texto, e só o quanto a foto precisar, para a letra clara ficar legível."""
    x0, y0, x1, y1 = [int(v) for v in caixa]
    reg = img.convert("L").crop((max(0, x0), max(0, y0), min(W, x1), min(H, y1))).resize((40, 40))
    px = sorted(reg.getdata()); lum = px[int(len(px) * .7)]
    if lum <= alvo:
        return
    a = min(165, int(255 * (1 - alvo / lum) * 1.05))
    m = Image.new("L", (W // 4, H // 4), 0)
    ImageDraw.Draw(m).rounded_rectangle([(x0 - 120) // 4, (y0 - 90) // 4, (x1 + 120) // 4, (y1 + 90) // 4], 50, fill=a)
    m = m.filter(ImageFilter.GaussianBlur(26)).resize((W, H))
    cam = Image.new("RGBA", (W, H), (38, 24, 14, 255)); cam.putalpha(m); img.alpha_composite(cam)


def _estrela(dd, x, y, r, cor):
    """Brilho de 4 pontas, fininho."""
    pts = []
    for i in range(8):
        a = math.pi / 4 * i - math.pi / 2; q = r if i % 2 == 0 else r * .2
        pts.append((x + q * math.cos(a), y + q * math.sin(a)))
    dd.polygon(pts, fill=cor + (255,))


def bloco(img, titulo, destaque, nome, serie=None, linha=None, centro=0.36, maxw=W - 150):
    """Escreve série + título com destaque + linha final, no estilo pedido."""
    e = ESTILOS[nome]; d = ImageDraw.Draw(img); pal = _palavras(titulo, destaque, e); k = 1.0
    while True:  # diminui até caber (no máx. 5 linhas e nenhuma palavra maior que a largura)
        fb, fd = _f(e["base"], k), _f(e["dest"], k); ls = _linhas(d, pal, e, fb, fd, maxw)
        larg = [l[-1][2] + l[-1][3] for l in ls]
        hs = [_altura(d, l, e, fb, fd, k) for l in ls]; gap = e["base"][2] * k * .14
        alts = [int(u + n + gap) for u, n in hs]
        if (max(larg) <= maxw and sum(alts) <= 540 and len(ls) <= 5) or k < 0.55:
            break
        k -= 0.04
    esq = e["alinha"] == "esq"; x_esq = 92
    y0 = int(H * centro) - sum(alts) // 2; y = max(y0, 230 if serie else 120); topo = y
    fcap = C.fonte("Montserrat.ttf", 32, 700); tl = " ".join((linha or "").upper())
    while linha and d.textlength(tl, font=fcap) > W - 130:
        fcap = C.fonte("Montserrat.ttf", fcap.size - 1, 700)
    base = topo + sum(alts); xs0 = x_esq if esq else (W - max(larg)) / 2
    _escurecer(img, (min(xs0, (W - d.textlength(tl, font=fcap)) / 2 if linha and not esq else xs0), topo - (90 if serie else 0), xs0 + max(larg), base + (80 if linha else 0)), e.get("escuro", 105))
    pos = []
    for l, w, a, (u, _) in zip(ls, larg, alts, hs):
        x = x_esq if esq else (W - w) / 2
        by = y + int(u)  # linha de base
        pos += [(t, dest, x + dx, by, tw) for t, dest, dx, tw in l]; y += a
    td, _, xd, yd, wd = next(p for p in pos if p[1])
    bb = d.textbbox((xd, yd), td, font=fd, anchor="ls"); cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2; hd = bb[3] - bb[1]
    # marca atrás da palavra
    deco = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dd = ImageDraw.Draw(deco); m = e["modo"]
    if m == "faixa":
        dd.rounded_rectangle([bb[0] - 20, bb[1] - 18, bb[2] + 20, bb[3] + 18], 22, fill=e["fundo"] + (245,))
    elif m == "pilula":
        dd.rounded_rectangle([bb[0] - 26, bb[1] - 20, bb[2] + 26, bb[3] + 20], 200, fill=e["fundo"] + (250,))
    elif m == "seda":  # fita clara de cantos redondos, com um fiozinho por dentro
        cx0, cy0, cx1, cy1 = bb[0] - 40, bb[1] - 22, bb[2] + 40, bb[3] + 22
        dd.rounded_rectangle([cx0, cy0, cx1, cy1], 200, fill=e["fundo"] + (250,)); dd.rounded_rectangle([cx0 + 8, cy0 + 8, cx1 - 8, cy1 - 8], 200, outline=(222, 160, 168, 255), width=2)
    elif m == "brilho":
        _estrela(dd, bb[2] + 30, bb[1] + 14, 27, e["fundo"]); _estrela(dd, bb[2] + 62, bb[1] + 50, 14, e["fundo"]); _estrela(dd, bb[0] - 28, bb[3] - 26, 18, e["fundo"])
    elif m == "risco":
        pts = [(bb[0] - 6 + (wd + 20) * i / 40, bb[3] + 20 + 7 * math.sin(i / 40 * math.pi * 1.5) - i * .25) for i in range(41)]
        dd.line(pts, fill=e["fundo"] + (255,), width=9, joint="curve")
    elif m == "circulo":
        for v in (0, 1):  # dois traços de caneta, meio tortos
            rx, ry = wd / 2 + 44 + 8 * v, hd / 2 + 34 - 5 * v
            pts = [(cx + rx * math.cos(t) * (1 + .02 * math.sin(3 * t + v)), cy + ry * math.sin(t) + 5 * v + 4 * math.cos(2 * t)) for t in [2.4 + v * .5 + i / 60 * 6.6 for i in range(61)]]
            dd.line(pts, fill=e["fundo"] + (255,), width=6, joint="curve")
    img.alpha_composite(deco)
    fs = C.fonte(e["serie"][0], e["serie"][2], e["serie"][1]); ts = " ".join(serie.upper().rstrip(":")) if serie and e.get("serie_caps") else serie

    def tudo(q, cor):
        s = cor[:3] == (0, 0, 0)
        if serie:
            q.text((xs0 if esq or not e.get("sozinha") else (W - q.textlength(ts, font=fs)) / 2, topo - 26), ts, font=fs, fill=cor if s else e["cor"] + (255,), anchor="ls")
        for t, dest, x, by, tw in pos:
            if s and dest and m == "seda":  # letra escura na fita clara: sem sombra
                continue
            q.text((x, by), t, font=fd if dest else fb, fill=cor if s else (e["cor_d"] if dest else e["cor"]) + (255,), anchor="ls", stroke_width=e.get("traco", 0) if dest else 0, stroke_fill=cor if s else e["cor_d"] + (255,))
        if linha:
            q.text((xs0 if esq else (W - q.textlength(tl, font=fcap)) / 2, base + 58), tl, font=fcap, fill=cor if s else e["cor"] + (255,), anchor="ls")
    C.sombra_texto(img, tudo, raio=9, opac=150)


def capa(foto, serie, titulo, destaque, linha, selo_ia, estilo="faixa"):
    img = foto.convert("RGBA"); bloco(img, titulo, destaque, estilo, serie, linha); C.rodape(img, selo_ia)
    return img.convert("RGB")


def slide_final(foto, palavra, estilo="faixa"):
    img = foto.convert("RGBA").filter(ImageFilter.GaussianBlur(10)); img.alpha_composite(Image.new("RGBA", (W, H), (35, 22, 14, 90)))
    if ESTILOS[estilo]["modo"] == "brilho":  # letra cursiva toda em maiúscula não dá para ler
        palavra = palavra.capitalize()
    bloco(img, f"comenta {palavra}", palavra, estilo, "quer achados assim?", "e eu te mostro onde achar", centro=0.46); C.rodape(img, False)
    return img.convert("RGB")
