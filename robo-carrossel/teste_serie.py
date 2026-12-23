#!/usr/bin/env python3
"""Teste do caminho completo da série com cenas já prontas (não gasta cota de imagem nem publica)."""
import datetime as dt, json, shutil
from pathlib import Path
from PIL import Image
import carrossel as C, producao as P, serie as S
B = Path("../teste-referencia/base"); E_ = Path("../teste-referencia/serie").resolve(); shutil.rmtree(E_, ignore_errors=True); E_.mkdir(parents=True)
cenas = {True: ["m2-2mao", "m2-1mao"], False: ["2-2atual", "m2-1mao"]}; vez = {True: 0, False: 0}
def falsa(prompt, ref=None, semente=None):
    if "different three-quarter" in prompt: n = "2-2atual"
    else:
        m = "woman's hand" in prompt; n = cenas[m][vez[m] % 2 if m else 0]; vez[m] += 1
    print("cena de teste", n); return Image.open(B / f"{n}.jpg").convert("RGB")
C.cloudflare = falsa; S.ITENS = [i for i in S.ITENS if "abajur" in i[0]]
S.ITENS[0] = ("abajur classico cabeceira",) + S.ITENS[0][1:]
for n in ("fila.json", "usados.json"): shutil.copy(P.POSTS / n, E_ / n)
P.POSTS = E_
print("RESULTADO", S.do_dia(dt.date(2026, 12, 29), json.loads((E_ / "fila.json").read_text()), E_ / "fila.json"))
