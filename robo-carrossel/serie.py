#!/usr/bin/env python3
"""Série "achado nos detalhes": carrossel de UM produto, com a capa anotada, e a versão para story.
Por enquanto só EXEMPLOS (não publica): python serie.py  →  teste-referencia/serie/<id>/"""
import csv, io, json, os, random, re, sys
from pathlib import Path
import requests
import carrossel as C, producao as P, detalhes as D

# só o que a mão segura ou ajeita: (nome do produto, cômodo, onde fica, ação da mão)
ITENS = [
    (r"mini mop|rodinho de pia", "kitchen", "on a light kitchen counter", "holds the product up by its handle"),
    (r"garrafa|copo termico|caneca", "kitchen", "in a cozy kitchen", "holds the product up around its body"),
    (r"cesto|cesta(?!.*basica)", "living room", "on a small wooden bench", "touches the rim of the basket"),
    (r"abajur|luminaria.*mesa", "bedroom", "on a wooden nightstand", "touches the base of the lamp"),
    (r"umidificador|difusor", "bedroom", "on a wooden nightstand", "holds the product from the side"),
    (r"\bvaso\b|arranjo", "living room", "on a wooden side table", "holds the side of the vase"),
    (r"saboneteira|dispenser.*(sabonete|sabao|detergente)", "bathroom", "on a light stone countertop", "presses the top of the dispenser"),
    (r"mixer|espumador|mini processador", "kitchen", "on a light kitchen counter", "holds the product up by its body"),
    (r"almofada", "living room", "on a beige sofa", "holds the cushion by one side"),
    (r"panela|frigideira|bule|chaleira", "kitchen", "on a light kitchen counter", "holds the product up by its handle"),
]
NAO = re.compile(r"kit \d{2}|\d{2} (pecas|potes)|teto|parede|pendente|capa|forro|poste|tapete|bebe|carro|solar|ergonom|enchimento|encosto")
gastas = [0]


def gerar(prompt, prod, ok, n=3):
    extra = ""
    for t in range(n):
        gastas[0] += 1
        try:
            im = C.cloudflare(prompt + " " + extra, prod, random.randint(1, 10**6))
        except SystemExit:
            print("COTA"); raise
        except Exception as e:
            print("  gerar:", e); continue
        r = ok(im)
        if r is not None:
            return im, r
        extra = "Exact same product as image 0, complete and undistorted."
    return None, None


def montar(l, item, pasta):
    rx, comodo, onde, acao = item; prod = P.foto_produto(l); nome = l[3]; sem = int(l[2]) % 9973
    igual = ("Keep the product identical to image 0: same shape, colors, materials, number of parts, proportions and details, at real-life size. ")
    est = C.ESTILO.replace(", no people", "")

    def bom(im, mao, perto=False):
        a, mot, resp = C.revisar(prod, im, comodo, mao)
        if not a and perto and re.fullmatch(r"(comodo_visto=\w*|fora_do_comodo)(, comodo_visto=\w*)?", mot.split(" | ")[0]):
            a = True
        print("  revisor", "mão" if mao else "", a, mot[:110]); return resp if a else None

    dados = {}
    def ok1(im):
        if bom(im, True) is None:
            return None
        t = D.textos(prod, im, nome)
        if not t:
            return None
        m = D.limpar(D.recorte(im), t["produto"], t["braco"]); a, e = D.anotar(im, t["frase"], t["notas"], t["checks"], t["frase2"], t["braco"], semente=sem, mascara=m)
        print("  anotar", e or "ok", json.dumps(t, ensure_ascii=False))
        if a is None:
            return None
        s, e2 = D.anotar(im, t["frase"], t["notas"], t["checks"], t["frase2"], t["braco"], semente=sem + 1, mascara=m, story=True)
        dados.update(t=t, capa=a, story=s); return True
    p1 = (f"Photograph of exactly one of the product from image 0 {onde}, in a cozy {comodo}. {igual}The whole product is visible, centered, slightly below the middle, taking about half of the frame height, "
          "with generous empty space on the left, on the right and in the upper quarter of the frame. Very simple uncluttered softly blurred background. "
          + C.MAO.format(acao=acao) + f"Do not include {P.PROIB[comodo]}. " + est)
    c1, _ = gerar(p1, prod, ok1, 4)
    if c1 is None:
        return False
    resp = {}
    def ok2(im):
        r = bom(im, False)
        if r is not None:
            resp.update(r); return True
    c2, _ = gerar(f"Place exactly one of the product from image 0 {onde}, being used as intended in a cozy {comodo}, everyday home scene. {igual}The product is the clear main subject, fully visible, in the lower two thirds. "
                  f"Do not include {P.PROIB[comodo]}. " + C.ESTILO, prod, ok2)
    def ok3(im):
        if bom(im, False, True) is None:
            return None
        t = D.textos(prod, im, nome, [n for n, _ in dados["t"]["notas"]] + dados["t"]["checks"])
        if not t:
            return None
        a, e = D.anotar(im, None, t["notas"][:2], (), None, None, semente=sem + 2, mascara=D.limpar(D.recorte(im), t["produto"], None))
        print("  anotar3", e or "ok", t["notas"][:2])
        if a is None:
            return None
        dados["det"] = a; return True
    gerar(f"Photograph of exactly one of the product from image 0 {onde}, seen from a different three-quarter angle, slightly from above, so its details are easy to see. {igual}The whole product is visible, centered, taking about 60% of the frame, "
          f"with empty space around it and a very simple softly blurred cozy {comodo} background. Do not include {P.PROIB[comodo]}. " + C.ESTILO, prod, ok3)
    pasta.mkdir(parents=True, exist_ok=True)
    nc = str(resp.get("nome_curto") or C.nome_bonito(nome)).lower(); sl = [dados["capa"]]
    if c2 is not None:
        sl.append(C.slide_produto(c2, nc, "esq", True))
    if dados.get("det"):
        sl.append(dados["det"])
    sl.append(D.final(c2 or c1, sem))
    for i, im in enumerate(sl, 1):
        im.save(pasta / f"{i:02d}.jpg", quality=92)
    if dados["story"]:
        dados["story"].save(pasta / "story.jpg", quality=92)
    c1.save(pasta / "cena.jpg", quality=92)
    print("PRONTO", l[2], nome[:60], len(sl), "slides", "story" if dados["story"] else "sem story"); return True


if __name__ == "__main__":
    S = Path(__file__).resolve().parent.parent / "teste-referencia" / "serie"
    L = [l for l in csv.reader(io.StringIO(requests.get(os.environ["CATALOGO_CSV"], timeout=60).content.decode("utf-8"))) if len(l) > 5 and l[2].strip().isdigit()]
    usados = set(json.loads((P.POSTS / "usados.json").read_text())); random.seed(int(os.environ.get("SEMENTE", "7")))
    itens = ITENS[:]; random.shuffle(itens); feitos = 0; quero = int(os.environ.get("QUANTOS", "3")); teto = int(os.environ.get("TETO", "24"))
    for it in itens:
        cs = [l for l in L if (P.eh_loja(l, "Mercado Livre") or P.eh_loja(l, "Shopee")) and re.search(it[0], C.norm(l[3])) and not NAO.search(C.norm(l[3])) and l[2] not in usados and l[5].startswith("http")]
        print("ITEM", it[0][:30], len(cs), [c[3][:35] for c in cs[:4]])
        if feitos >= quero or gastas[0] >= teto or not cs:
            continue
        l = random.choice(cs); print("PRODUTO", l[2], l[3][:80])
        try:
            feitos += montar(l, it, S / l[2])
        except Exception as e:
            print("falhou", e)
    print("imagens gastas", gastas[0])
