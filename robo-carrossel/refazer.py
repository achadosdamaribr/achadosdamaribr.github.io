#!/usr/bin/env python3
"""Refaz partes de um post já gerado: REFAZER_CAPA=1 refaz a capa; REFAZER_IDS=id1,id2 refaz os slides desses produtos."""
import csv, io, json, os, random, re, sys
import requests
import carrossel as C
import producao as P

data = os.environ["DATA"]  # AAAA-MM-DD
fila = json.loads((P.POSTS / "fila.json").read_text())
br = "/".join(reversed(data.split("-")))
it = next(f for f in fila if f["data"] == br)
if "tema_id" in it:  # posts a partir de 24/12
    t = dict(P.TEMAS[it["tema_id"]]); t["destaque"] = it["destaque"]
else:
    t = dict(next(x for x in P.TEMAS if x["titulo"].replace("da Shopee", "") == re.sub(r"do Mercado Livre|da Magalu|da Shopee", "", it["tema"])))
t["titulo"] = it["tema"]
saida = P.POSTS / data
arqs = [u.rsplit("/", 1)[1] for u in it["imagens"]]
linhas = list(csv.reader(io.StringIO(requests.get(os.environ["CATALOGO_CSV"], timeout=60).content.decode("utf-8"))))
random.seed(); falhas = []
ajuste = json.loads(os.environ.get("AJUSTE") or "{}")  # {"id": {"onde": "...", "comodo": "...", "mao": false, "nome": "..."}}
for pid in [x for x in os.environ.get("REFAZER_IDS", "").split(",") if x]:
    k = [p["id"] for p in it["produtos"]].index(pid)
    q = it["produtos"][k]  # a foto fica guardada no post: o produto pode ter saído do catálogo
    l = ["", q["loja"], pid, q["nome"], "", q["foto"]] if q.get("foto") else next(r for r in linhas if len(r) >= 6 and r[2] == pid)
    rx, onde, comodo = next((i for i in t["itens"] if re.search(i[0], C.norm(l[3]))), (None, "in a cozy home", t["comodo"]))
    aj = ajuste.get(pid, {}); onde, comodo = aj.get("onde", onde), aj.get("comodo", comodo)
    prod = P.foto_produto(l); extra = ""
    acao = P.acao_da_mao(l[3]) if q.get("mao") and aj.get("mao", True) else None
    for tent in range(1, 5 if acao else 4):
        mao = acao if tent <= 2 else None
        try:
            img, ia = C.produto_na_cena(l[5], onde, "", set(), prod=prod, extra=extra, semente=random.randint(1, 10**6), proibido=P.PROIB[comodo], mao=mao)
        except SystemExit:
            raise
        except Exception as e:
            print("gerar falhou", pid, e, file=sys.stderr); continue
        ok, motivo, resp = C.revisar(prod, img, comodo, bool(mao))
        print("revisão", pid, tent, ok, motivo, file=sys.stderr)
        if ok:
            nome = aj.get("nome") or str(resp.get("nome_curto") or "").strip().lower() or C.nome_bonito(l[3])
            a = arqs[k + 1]; num = int(a[:2])
            C.slide_produto(img, nome, "esq" if num % 2 else "dir", True).save(saida / a, quality=92)
            (saida / "cenas").mkdir(exist_ok=True); img.convert("RGB").save(saida / "cenas" / f"{pid}.jpg", quality=92)
            break
        extra = " ".join(C.CORRECAO.get(d.split("=")[0], "") for d in motivo.split(" | ")[0].split(", "))
    else:
        print("não consegui refazer", pid, file=sys.stderr); falhas.append(pid)  # fica o slide antigo; segue para a capa
if os.environ.get("REFAZER_CAPA"):
    n = len(it["produtos"])
    linha = it.get("linha") or P.linha_da_capa(t["titulo"], n, it.get("loja"))
    fc = C.cloudflare(P.CAPA[t["comodo"]] + ", the upper half of the frame is an empty plain softly lit wall with no mirror, no window and no art, " + C.ESTILO)
    P.E.capa(fc, "Da série:", t["titulo"], t["destaque"], linha, True, it.get("estilo") or "faixa").save(saida / arqs[0], quality=92)
print("ok" if not falhas else "não refeitos (ficou o slide antigo): " + ", ".join(falhas))
