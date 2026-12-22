#!/usr/bin/env python3
"""ENSAIO (não publica nada): roda a produção de verdade para DATA numa pasta separada, confere o revisor da mão e lista vídeos do Pixabay."""
import json, os, shutil, sys
import requests
from PIL import Image
S = os.path.abspath("../teste-referencia"); os.environ.setdefault("DATA", "2026-12-24")
import carrossel as C, producao as P
# 1) revisor: m1-2 tem a mão atravessando o pote (tem de reprovar); os outros parecem bons
from pathlib import Path
A = Path(S) / "antigas"
for f, cm in [("m0-1", "kitchen"), ("m0-2", "living room"), ("m1-1", "living room"), ("m1-2", "living room"), ("m2-1", "bedroom"), ("m2-2", "bedroom"), ("m3-1", "living room"), ("m3-2", "living room"), ("m4-1", "living room")]:
    print("REVISOR", f, C.revisar(Image.open(A / f"{f[:2]}-0produto.jpg"), Image.open(A / f"{f}mao.jpg"), cm, True)[:2])
# 2) vídeos do Pixabay
V = Path(S) / "videos"; V.mkdir(exist_ok=True); info = {}
for q in ["cozy home", "folding clothes", "cleaning home hands", "candle home", "making bed", "coffee morning hands", "kitchen organizing", "living room", "curtain window light", "watering plants"]:
    h = requests.get("https://pixabay.com/api/videos/", params={"key": os.environ["PIXABAY_KEY"], "q": q, "per_page": 50, "safesearch": "true"}, timeout=60).json()
    vert = [x for x in h.get("hits", []) if x["videos"]["medium"]["height"] > x["videos"]["medium"]["width"]]
    info[q] = {"total": h.get("total"), "em_pe_nos_50": len(vert)}
    for k, x in enumerate((vert + [y for y in h.get("hits", []) if y not in vert])[:5]):
        try:
            C.baixar_img(x["videos"]["medium"]["thumbnail"]).save(V / f"{q.replace(' ', '-')}-{k}{'v' if x in vert else 'h'}.jpg")
        except Exception as e:
            print("thumb", e)
print("VIDEOS", json.dumps(info))
# 3) produção completa em pasta separada
E_ = Path(S) / "ensaio"; shutil.rmtree(E_, ignore_errors=True); E_.mkdir()
for n in ("fila.json", "usados.json"):
    shutil.copy(P.POSTS / n, E_ / n)
P.POSTS = E_; P.main()
