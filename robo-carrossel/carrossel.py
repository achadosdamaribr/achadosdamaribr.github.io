#!/usr/bin/env python3
"""Achado Lar – carrossel no estilo novo (referência @homedeamiga).

Capa: foto inteira de ambiente + "Da série:" cursiva + título arredondado grosso branco com 1 palavra
sobre mancha suave caramelo + linha final em CAIXA ALTA fina espaçada.
Produto: foto inteira do produto no ambiente + só o nome em serifada itálica branca num canto.
Imagens: Cloudflare FLUX.2 (produto real como referência) quando houver CF_API_TOKEN;
senão, foto de ambiente do Pixabay + produto recortado (rembg) com sombra.
"""
import base64, csv, io, json, os, random, re, sys, unicodedata
from pathlib import Path
import requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

RAIZ = Path(__file__).resolve().parent
F = RAIZ / "fontes"
W, H = 1080, 1350
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0 Safari/537.36"}
CARAMELO = (201, 122, 58)
GENTE = re.compile(r"woman|man\b|men\b|girl|boy|people|person|child|kid|lady|family|couple|hand|dog|cat", re.I)


def norm(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def fonte(nome, tam, peso=None):
    f = ImageFont.truetype(str(F / nome), tam)
    if peso:
        try:
            f.set_variation_by_axes([peso])
        except Exception:
            pass
    return f


TITULO = lambda t: fonte("Nunito.ttf", t, 850)
CURSIVA = lambda t: fonte("DancingScript.ttf", t, 600)
CAPS = lambda t: fonte("JosefinSans.ttf", t, 300)
NOME = lambda t: fonte("PlayfairDisplay-Italic.ttf", t, 500)


# ---------------- imagens ----------------
def baixar_img(url):
    r = requests.get(url, headers=UA, timeout=60); r.raise_for_status()
    return Image.open(io.BytesIO(r.content)).convert("RGB")


def cobrir(im, w=W, h=H):
    esc = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * esc) + 1, int(im.height * esc) + 1), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def pixabay(busca, usados):
    r = requests.get("https://pixabay.com/api/", params={"key": os.environ["PIXABAY_KEY"], "q": busca, "image_type": "photo",
                     "orientation": "vertical", "safesearch": "true", "order": "popular", "per_page": 80, "min_width": 1080}, timeout=60)
    hits = [h for h in r.json().get("hits", []) if not GENTE.search(h.get("tags", "")) and h["id"] not in usados]
    if not hits:
        raise RuntimeError("sem foto para " + busca)
    h = random.choice(hits[:25]); usados.add(h["id"])
    return cobrir(baixar_img(h["largeImageURL"]))


def cloudflare(prompt, ref=None):
    files = {"prompt": (None, prompt), "width": (None, "1088"), "height": (None, "1360")}
    if ref is not None:
        r2 = ref.copy(); r2.thumbnail((500, 500)); b = io.BytesIO(); r2.save(b, "PNG")
        files["input_image_0"] = ("p.png", b.getvalue(), "image/png")
    for m in ["flux-2-klein-9b", "flux-2-klein-4b"]:
        r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CF_ACCOUNT_ID']}/ai/run/@cf/black-forest-labs/{m}",
                          headers={"Authorization": "Bearer " + os.environ["CF_API_TOKEN"]}, files=files, timeout=240)
        if r.status_code < 400:
            j = r.json(); im = (j.get("result") or {}).get("image") or j.get("image")
            return cobrir(Image.open(io.BytesIO(base64.b64decode(im))).convert("RGB"))
        print("cloudflare falhou", m, r.status_code, r.text[:200], file=sys.stderr)
    raise RuntimeError("cloudflare indisponível")


ESTILO = ("photorealistic interior photograph for a home decor Instagram, cozy modern Brazilian apartment, warm golden lamp light, "
          "soft LED strip light, natural wood, rattan and cane, linen, beige and cream walls, plants, fresh flowers, shallow depth of field, "
          "magazine quality, no text, no letters, no logos, no watermark, no people")


def produto_na_cena(foto, onde, busca_fundo, usados):
    """Produto real dentro do ambiente. Devolve (imagem, feito_com_ia)."""
    prod = baixar_img(foto)
    if os.environ.get("CF_API_TOKEN"):
        try:
            p = (f"Place the exact product from image 0 {onde}. Keep the product identical: same shape, colors, materials, proportions "
                 f"and details. The product is the clear main subject, fully visible, in the lower two thirds of the frame. " + ESTILO)
            return cloudflare(p, prod), True
        except Exception as e:
            print("sem IA:", e, file=sys.stderr)
    # plano B grátis: fundo real do Pixabay desfocado + produto recortado com sombra
    from rembg import remove, new_session
    global _SESS
    try:
        _SESS
    except NameError:
        _SESS = new_session("isnet-general-use")
    fundo = pixabay(busca_fundo, usados).filter(ImageFilter.GaussianBlur(6))
    fundo = ImageEnhance.Brightness(fundo).enhance(0.92)
    cut = remove(prod.convert("RGBA"), session=_SESS); cut = cut.crop(cut.getbbox())
    alvo = int(W * 0.62)
    esc = min(alvo / cut.width, (H * 0.55) / cut.height); cut = cut.resize((int(cut.width * esc), int(cut.height * esc)), Image.LANCZOS)
    x, y = (W - cut.width) // 2, int(H * 0.88) - cut.height
    sombra = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).ellipse([x + cut.width * 0.08, y + cut.height - 30, x + cut.width * 0.92, y + cut.height + 40], fill=(40, 25, 15, 130))
    sombra = sombra.filter(ImageFilter.GaussianBlur(28))
    base = fundo.convert("RGBA"); base.alpha_composite(sombra); base.alpha_composite(cut, (x, y))
    return base.convert("RGB"), False


# ---------------- texto ----------------
def largura(d, t, f):
    return d.textlength(t, font=f)


def quebrar(d, texto, f, maxw):
    linhas, atual = [], ""
    for p in texto.split():
        t = (atual + " " + p).strip()
        if largura(d, t.replace("*", ""), f) <= maxw:
            atual = t
        else:
            linhas.append(atual); atual = p
    if atual:
        linhas.append(atual)
    return linhas


def sombra_texto(img, desenhar, raio=10, opac=110):
    """Desenha o texto numa camada, cria sombra suave e cola as duas."""
    cam = Image.new("RGBA", img.size, (0, 0, 0, 0)); desenhar(ImageDraw.Draw(cam), (255, 255, 255, 255))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0)); desenhar(ImageDraw.Draw(sh), (0, 0, 0, opac))
    sh = sh.filter(ImageFilter.GaussianBlur(raio))
    img.alpha_composite(sh, (0, 4)); img.alpha_composite(cam)


def capa(foto, serie, titulo, destaque, linha_final, selo_ia):
    img = foto.convert("RGBA")
    # escurece de leve o miolo para o texto respirar
    vinheta = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(vinheta).ellipse([-200, 250, W + 200, 1050], fill=(30, 20, 10, 70))
    img.alpha_composite(vinheta.filter(ImageFilter.GaussianBlur(120)))
    d = ImageDraw.Draw(img)
    ft = TITULO(96); linhas = quebrar(d, titulo, ft, W - 150)
    alt = int(sum(ft.getmetrics()) * 0.98)
    y0 = int(H * 0.36) - len(linhas) * alt // 2
    # mancha caramelo atrás da palavra destaque
    mancha = Image.new("RGBA", (W, H), (0, 0, 0, 0)); md = ImageDraw.Draw(mancha)
    for i, ln in enumerate(linhas):
        if destaque.lower() in ln.lower():
            lw = largura(d, ln, ft); x = (W - lw) / 2
            pre = ln.lower().index(destaque.lower())
            xs = x + largura(d, ln[:pre], ft); xe = xs + largura(d, ln[pre:pre + len(destaque)], ft)
            yy = y0 + i * alt
            md.rounded_rectangle([xs - 22, yy + 18, xe + 22, yy + alt - 4], 40, fill=CARAMELO + (175,))
    img.alpha_composite(mancha.filter(ImageFilter.GaussianBlur(16)))
    fc = CURSIVA(70)

    def tudo(dd, cor):
        xs = (W - max(largura(dd, l, ft) for l in linhas)) / 2
        dd.text((xs - 10, y0 - 92), serie, font=fc, fill=cor)
        for i, ln in enumerate(linhas):
            dd.text(((W - largura(dd, ln, ft)) / 2, y0 + i * alt), ln, font=ft, fill=cor)
        fcap = CAPS(40); t = " ".join(linha_final.upper())
        dd.text(((W - largura(dd, t, fcap)) / 2, y0 + len(linhas) * alt + 24), t, font=fcap, fill=cor)
    sombra_texto(img, tudo)
    rodape(img, selo_ia)
    return img.convert("RGB")


def slide_produto(foto, nome, canto, selo_ia, preco=None):
    img = foto.convert("RGBA"); d = ImageDraw.Draw(img)
    fn = NOME(58); linhas = quebrar(d, nome, fn, 520)[:3]
    alt = int(sum(fn.getmetrics()) * 0.95)
    x = 70 if canto == "esq" else W - 70 - max(largura(d, l, fn) for l in linhas)
    y = 110

    def tudo(dd, cor):
        for i, ln in enumerate(linhas):
            xx = x if canto == "esq" else W - 70 - largura(dd, ln, fn)
            dd.text((xx, y + i * alt), ln, font=fn, fill=cor)
        if preco:
            fp = fonte("Nunito.ttf", 40, 800); t = preco
            xx = x if canto == "esq" else W - 70 - largura(dd, t, fp)
            dd.text((xx, y + len(linhas) * alt + 8), t, font=fp, fill=cor)
    sombra_texto(img, tudo, raio=12, opac=140)
    rodape(img, selo_ia)
    return img.convert("RGB")


def slide_final(foto, palavra):
    img = foto.convert("RGBA").filter(ImageFilter.GaussianBlur(10))
    img.alpha_composite(Image.new("RGBA", (W, H), (35, 22, 14, 90)))
    d = ImageDraw.Draw(img)

    def tudo(dd, cor):
        fc = CURSIVA(80); t = "quer os links?"; dd.text(((W - largura(dd, t, fc)) / 2, 430), t, font=fc, fill=cor)
        ft = TITULO(110); t = f"comenta {palavra}"; dd.text(((W - largura(dd, t, ft)) / 2, 540), t, font=ft, fill=cor)
        fcap = CAPS(38); t = " ".join("QUE EU TE ENVIO NO DIRECT"); dd.text(((W - largura(dd, t, fcap)) / 2, 700), t, font=fcap, fill=cor)
    sombra_texto(img, tudo)
    rodape(img, False)
    return img.convert("RGB")


def rodape(img, selo_ia):
    d = ImageDraw.Draw(img); f = fonte("Nunito.ttf", 26, 700); t = "@meu.achadolar"
    w = largura(d, t, f); x, y = (W - w) / 2, H - 70
    pil = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(pil).rounded_rectangle([x - 22, y - 8, x + w + 22, y + 38], 24, fill=(255, 255, 255, 70))
    img.alpha_composite(pil); d.text((x, y - 2), t, font=f, fill=(255, 255, 255, 235))
    if selo_ia:
        fi = fonte("Nunito.ttf", 22, 600); ti = "imagem ilustrativa feita com IA"
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).text((W - 40 - largura(d, ti, fi), H - 112), ti, font=fi, fill=(0, 0, 0, 160))
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(4)))
        d.text((W - 40 - largura(d, ti, fi), H - 112), ti, font=fi, fill=(255, 255, 255, 220))


# ---------------- teste ----------------
TEMAS = {
    "sala": dict(serie="Da série:", titulo="montando uma casa aconchegante com achados lindos", destaque="aconchegante",
                 linha="da Shopee", palavra="CASA", fundo_capa="cozy living room interior", fundo_prod="living room interior warm",
                 itens=[(r"abajur|luminaria de mesa", "on a wooden nightstand beside a bed with linen bedding"),
                        (r"mesa lateral|mesinha|mesa de canto", "next to a beige sofa with a knitted throw in a cozy living room"),
                        (r"capa de almofada|almofada", "on a cream sofa in a cozy living room"),
                        (r"\bvaso", "on a wooden sideboard in a cozy living room"),
                        (r"espelho", "on the wall of a cozy entryway above a cane bench"),
                        (r"cesto|cesta", "on the floor of a cozy living room next to a sofa")]),
    "banheiro": dict(serie="Da série:", titulo="deixando o banheiro com cara de spa", destaque="spa",
                 linha="achados da Shopee", palavra="CASA",
                 capa="A cozy small modern bathroom like a spa, light beige tiles, wooden vanity with a round mirror, warm LED light, "
                      "rolled white towels, plants, candles, the upper half of the frame is a calm softly lit wall",
                 fundo_capa="bathroom interior", fundo_prod="bathroom interior",
                 itens=[(r"espelh.*banheiro|espelheira|armario.*banheiro", "mounted on the wall of a cozy beige bathroom above a wooden vanity"),
                        (r"saboneteira|dispenser|porta sabonete", "on a light stone bathroom countertop next to a sink with a plant"),
                        (r"tapete.*banheiro|tapete.*antiderrapante", "on the floor of a cozy bathroom in front of the shower"),
                        (r"organizador.*banheiro|prateleira.*banheiro|porta shampoo", "in a cozy beige bathroom with rolled towels"),
                        (r"toalha", "neatly folded and hanging in a cozy spa-like bathroom"),
                        (r"lixeira", "on the floor of a cozy beige bathroom next to the vanity")]),
}


def nome_bonito(n):
    n = re.sub(r"\(.*?\)|\[.*?\]", "", n)
    n = re.sub(r"\b(kit|jogo)\s+\d+\s*", "", n, flags=re.I)
    n = re.sub(r"\S*\d+\S*", "", n)
    n = re.split(r"\b(com|para|em|de\s+\w+\s+e)\b", n, flags=re.I)[0] if len(n.split()) > 3 else n
    n = re.sub(r"\b(kit|com|para|de|do|da)\b\s*$", "", n, flags=re.I)
    pal = n.lower().split()[:4]
    return " ".join(pal)


def main():
    random.seed(int(os.environ.get("SEMENTE", "7")))
    saida = Path(os.environ.get("SAIDA", RAIZ.parent / "carrossel-teste")); saida.mkdir(parents=True, exist_ok=True)
    linhas = list(csv.reader(io.StringIO(requests.get(os.environ["CATALOGO_CSV"], timeout=60).content.decode("utf-8"))))[1:]
    usados = set(); info = []
    t = TEMAS[os.environ.get("TEMA", "sala")]
    for velho in saida.glob("*.jpg"):
        velho.unlink()
    ia_capa = False
    try:
        if os.environ.get("CF_API_TOKEN"):
            fc = cloudflare(t.get("capa", "A cozy small modern living room at golden hour, beige sofa, round wooden coffee table, "
                            "floor lamp, plants, the upper half of the frame is a calm softly lit wall") + ", " + ESTILO); ia_capa = True
        else:
            fc = pixabay(t["fundo_capa"], usados)
    except Exception:
        fc = pixabay(t["fundo_capa"], usados)
    capa(fc, t["serie"], t["titulo"], t["destaque"], t["linha"], ia_capa).save(saida / "01-capa.jpg", quality=92)
    k = 2; ultimo = fc
    for rx, onde in t["itens"]:
        cand = [l for l in linhas if len(l) >= 6 and "magalu" not in norm(l[1]) and "magazine" not in norm(l[1]) and re.search(rx, norm(l[3])) and l[5].startswith("http")]
        random.shuffle(cand)
        for l in cand[:4]:
            try:
                img, ia = produto_na_cena(l[5], onde, t["fundo_prod"], usados)
                slide_produto(img, nome_bonito(l[3]), "esq" if k % 2 else "dir", ia).save(saida / f"{k:02d}-produto.jpg", quality=92)
                info.append({"slide": k, "produto": l[3], "loja": l[1], "id": l[2], "ia": ia}); k += 1; ultimo = img; break
            except Exception as e:
                print("pulei", l[2], e, file=sys.stderr)
    slide_final(ultimo, t["palavra"]).save(saida / f"{k:02d}-final.jpg", quality=92)
    (saida / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1))
    print(json.dumps(info, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
