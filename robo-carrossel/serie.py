#!/usr/bin/env python3
"""Série "achado nos detalhes": carrossel de UM produto, com a capa anotada, e a versão para story.
producao.py chama do_dia() às terças e sábados. No máximo TETO imagens por post (a cota grátis conta as últimas 24 h)."""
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
TETO = int(os.environ.get("TETO", "16"))


def gerar(prompt, prod, ok, n=3):
    extra = ""
    for t in range(n):
        if gastas[0] >= TETO:
            print("  teto de imagens"); break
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


def montar(l, item):
    """Devolve {capa, slides, story, cena, nome} ou None."""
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
        return None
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
    nc = str(resp.get("nome_curto") or "").strip().lower()
    if not 2 <= len(nc.split()) <= 5:
        nc = C.nome_bonito(nome)
    sl = [dados["capa"]] + ([C.slide_produto(c2, nc, "esq", True)] if c2 is not None else []) + ([dados["det"]] if dados.get("det") else [])
    if len(sl) < 2:
        return None  # só a capa é pouco para um carrossel
    return {"slides": sl + [D.final(c2 or c1, sem)], "story": dados["story"], "cena": c1, "nome": nc, "t": dados["t"]}


def legenda(nome, t, loja):
    """Curta e sem promessa: só o que está escrito na arte."""
    n = [x for x, _ in t["notas"]]
    tags = "#achadolar #achadinhos #decoracao " + {"Shopee": "#achadosdashopee", "Mercado Livre": "#achadosmercadolivre", "Magalu": "#achadosmagalu"}.get(loja, "#achadosdacasa")
    return f"{P.PUBLI}{t['frase'][0].upper() + t['frase'][1:].rstrip('!')} 🤎\n\nOlha de pertinho: {nome}\n" + "\n".join("✨ " + x for x in n) + f"\n\nQual detalhe você mais gostou?\n\n{P.CHAMADA}\n\n{tags}"


def do_dia(data, fila, fila_p):
    """Gera o post da série e acrescenta em fila.json. False = não deu, sai a lista normal."""
    L = [l for l in csv.reader(io.StringIO(requests.get(os.environ["CATALOGO_CSV"], timeout=60).content.decode("utf-8"))) if len(l) > 5 and l[2].strip().isdigit()]
    import vitrine; ln = vitrine.ler_links()[1]
    L = [l for l in L if l[2] in ln] if len(ln) > 200 else L
    up = P.POSTS / "usados.json"; usados = set(json.loads(up.read_text())) if up.exists() else set()
    random.seed(data.toordinal()); antes = [f.get("tipo") for f in fila if f.get("serie") == "detalhes"][-5:]
    loja1 = P.CICLO_LOJAS[data.toordinal() % len(P.CICLO_LOJAS)]; itens = [i for i in ITENS if i[0] not in antes]; random.shuffle(itens); tent = 0
    for it in itens:
        cs = [l for l in L if re.search(it[0], C.norm(l[3])) and not NAO.search(C.norm(l[3])) and l[2] not in usados and l[5].startswith("http")]
        cs = [l for l in cs if P.eh_loja(l, loja1)] or [l for l in cs if P.eh_loja(l, "Mercado Livre") or P.eh_loja(l, "Shopee")]
        if not cs:
            continue
        l = random.choice(cs); tent += 1; print("PRODUTO", l[2], l[1], l[3][:80])
        try:
            r = montar(l, it)
        except Exception as e:
            print("falhou", e); r = None
        if r:
            break
        if tent >= 3 or gastas[0] >= TETO:
            return False
    else:
        return False
    s = P.POSTS / data.isoformat(); s.mkdir(parents=True, exist_ok=True); (s / "cenas").mkdir(exist_ok=True); arqs = []
    for i, im in enumerate(r["slides"], 1):
        a = f"{i:02d}-{'capa' if i == 1 else 'final' if i == len(r['slides']) else 'detalhe'}.jpg"; im.save(s / a, quality=92); arqs.append(a)
    r["cena"].save(s / "cenas" / f"{l[2]}.jpg", quality=92); url = f"{P.BASE_URL}/{data.isoformat()}/"
    loja = next((x for x in P.NOME_LOJA if P.eh_loja(l, x)), l[1])
    item = {"data": data.strftime("%d/%m/%Y"), "hora": P.HORA, "redes": "FB+IG", "loja": loja, "serie": "detalhes", "tipo": it[0], "imagens": [url + a for a in arqs],
            "legenda": legenda(r["nome"], r["t"], loja), "tema": "achado nos detalhes: " + r["t"]["frase"], "produtos": [{"id": l[2], "loja": l[1], "nome": l[3], "foto": l[5], "mao": True}]}
    if r["story"]:
        r["story"].save(s / "story.jpg", quality=92); item["story"] = {"hora": "13:30", "imagem": url + "story.jpg"}
    if os.environ.get("AGUARDAR"):
        item["aguardar"] = True  # só entra na fila do publicador depois do ok da Mariana
    fila.append(item); fila_p.write_text(json.dumps(fila, ensure_ascii=False, indent=1)); up.write_text(json.dumps(sorted(usados | {l[2]})))
    print("imagens gastas", gastas[0]); print(json.dumps(item, ensure_ascii=False, indent=1)); return True


if __name__ == "__main__":  # ensaio em pasta separada, sem publicar
    import datetime as dt, shutil
    E_ = Path(__file__).resolve().parent.parent / "teste-referencia" / "serie"; shutil.rmtree(E_, ignore_errors=True); E_.mkdir(parents=True)
    for n in ("fila.json", "usados.json"):
        shutil.copy(P.POSTS / n, E_ / n)
    P.POSTS = E_; print(do_dia(dt.date.fromisoformat(os.environ.get("DATA", "2026-12-29")), json.loads((E_ / "fila.json").read_text()), E_ / "fila.json"))
