#!/usr/bin/env python3
"""Exemplos da série com cenas já geradas (não gasta cota de imagem)."""
import json; from pathlib import Path; from PIL import Image
import carrossel as C, detalhes as D
B = Path("../teste-referencia/base"); S = Path("../teste-referencia/serie"); o = lambda n: Image.open(B / f"{n}.jpg").convert("RGB")
for id_, nome, curto, prod, capa, uso, det in [
    ("abajur", "Abajur Clássico Cabeceira Criado Mudo Quarto Madeira Marrom", "abajur de madeira", "m2-0produto", "m2-2mao", "2-2atual", "m2-1mao"),
    ("cesto", "Cachepot Cesto De Corda Natural Para Plantas", "cesto de corda para plantas", "m3-0produto", "m3-2mao", "3-2atual", "m3-1mao"),
    ("mop", "Mini Mop De Pia Rodinho De Pia Inteligente Dobravel Elegant Branco", "mini mop de pia", "mop2", "mop1", "mop2", None)]:
    P = S / id_; P.mkdir(parents=True, exist_ok=True); im = o(capa); rec = D.recorte(im)
    for n in range(6):
        t = D.textos(o(prod), im, nome)
        if not t: continue
        m = D.limpar(rec, t["produto"], t["braco"]); a, e = D.anotar(im, t["frase"], t["notas"], t["checks"], t["frase2"], t["braco"], semente=n + 5, mascara=m)
        print(id_, "capa", e or "ok", json.dumps(t, ensure_ascii=False))
        if a: break
    if not a: continue
    a.save(P / "01.jpg", quality=92); st, e = D.anotar(im, t["frase"], t["notas"], t["checks"], t["frase2"], t["braco"], semente=n + 6, mascara=m, story=True); print("story", e or "ok")
    if st: st.save(P / "story.jpg", quality=92)
    C.slide_produto(o(uso), curto, "esq", True).save(P / "02.jpg", quality=92)
    if det:
        im = o(det); rec = D.recorte(im)
        for n in range(6):
            t2 = D.textos(o(prod), im, nome, [x for x, _ in t["notas"]] + t["checks"])
            if not t2: continue
            a, e = D.anotar(im, None, t2["notas"][:2], (), None, t2["braco"], semente=n + 9, mascara=D.limpar(rec, t2["produto"], t2["braco"])); print("det", e or "ok", t2["notas"][:2])
            if a: a.save(P / "03.jpg", quality=92); break
    D.final(o(uso), 4).save(P / "04.jpg", quality=92)
