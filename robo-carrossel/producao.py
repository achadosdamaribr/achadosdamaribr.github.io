#!/usr/bin/env python3
"""Achado Lar – produção diária no estilo novo (1 carrossel por dia).
Gera o carrossel do dia em posts/AAAA-MM-DD/, escreve a legenda (Gemini, grátis) e acrescenta em posts/fila.json.
O publicador (Apps Script, novos.gs) lê o fila.json e põe na aba Fila para publicar às 12h."""
import csv, datetime as dt, io, json, os, random, re, sys
from pathlib import Path
import requests
import carrossel as C

RAIZ = Path(__file__).resolve().parent.parent
POSTS = RAIZ / "posts"; POSTS.mkdir(exist_ok=True)
BASE_URL = "https://achadosdamaribr.github.io/posts"
HORA = "12:00"
MIN_PRODUTOS, MAX_PRODUTOS = 3, 6

EXCL = {
    "bathroom": r"natal|entrada|lavar roupa|maquina de lavar|cozinha|condimento|tempero|pote|panela|papel toalha|alimento|geladeira|mesa|cafe|cama",
    "living room": r"banheiro|cozinha|pia|chuveiro|box|vaso sanitario|panela",
    "kitchen": r"banheiro|vaso sanitario|chuveiro|box|cama|travesseiro|lencol|natal",
    "bedroom": r"cozinha|banheiro|panela|chuveiro|box|vaso sanitario|natal",
    "laundry room": r"cozinha|banheiro|cama|panela|natal",
}
PROIB = {
    "bathroom": "food, kitchen utensils, kitchen paper towels, pots, bedroom or living room furniture",
    "living room": "kitchen utensils, food, bathroom items, toilets",
    "kitchen": "bathroom items, toilets, beds",
    "bedroom": "kitchen utensils, food, bathroom items, toilets",
    "laundry room": "food, kitchen utensils, beds",
}
CAPA = {
    "bathroom": "A cozy small modern bathroom like a spa, light beige tiles, wooden vanity, warm LED light, rolled white towels, plants, candles",
    "living room": "A cozy small modern living room at golden hour, beige sofa, round wooden coffee table, floor lamp, plants",
    "kitchen": "A cozy small modern kitchen, light wood cabinets, beige countertop, plants, warm under-cabinet LED light, fruit bowl",
    "bedroom": "A cozy small modern bedroom, linen bedding in beige, wooden nightstand with lamp, plants, warm light",
    "laundry room": "A cozy small modern laundry corner, white washing machine, wooden shelves, wicker baskets, plants, warm light",
}
SALA = "living room"
# (regex no nome do produto, onde colocar, cômodo)
TEMAS = [
    dict(titulo="parece caro, mas é da Shopee", destaque="caro", comodo=SALA, itens=[
        (r"abajur|luminaria", "on a wooden side table beside a beige sofa", SALA),
        (r"espelho", "on the wall of a cozy living room above a wooden sideboard", SALA),
        (r"\bvaso\b", "on a wooden sideboard in a cozy living room", SALA),
        (r"capa de almofada|almofada", "on a cream sofa in a cozy living room", SALA),
        (r"quadro", "hanging on the wall above a beige sofa", SALA),
        (r"mesa lateral|mesinha|mesa de canto", "next to a beige sofa with a knitted throw", SALA)]),
    dict(titulo="coisas que deixam sua casa mais cheirosa sem gastar muito", destaque="cheirosa", comodo=SALA, itens=[
        (r"difusor", "on a wooden sideboard in a cozy living room", SALA),
        (r"vela", "on a wooden coffee table in a cozy living room", SALA),
        (r"aromatizador|home spray|odorizador", "on a light stone bathroom countertop next to a plant", "bathroom"),
        (r"sache|sachê|perfumado", "inside an open wooden drawer with folded linen in a cozy bedroom", "bedroom"),
        (r"umidificador", "on a wooden nightstand in a cozy bedroom", "bedroom"),
        (r"incenso", "on a wooden shelf in a cozy living room", SALA)]),
    dict(titulo="coisas que deixam sua casa mais bonita sem gastar muito", destaque="bonita", comodo=SALA, itens=[
        (r"cortina", "hanging on a window in a cozy living room", SALA),
        (r"tapete(?!.*banheiro)", "on the floor of a cozy living room under a wooden coffee table", SALA),
        (r"cesto|cesta", "on the floor of a cozy living room next to a sofa", SALA),
        (r"planta artificial|flores artificiais|arranjo", "on a wooden sideboard in a cozy living room", SALA),
        (r"manta|cobertor", "draped over a beige sofa in a cozy living room", SALA),
        (r"luminaria|fita led|luz", "lighting a cozy living room corner", SALA)]),
    dict(titulo="deixando o banheiro com cara de spa", destaque="spa", comodo="bathroom", itens=[
        (r"espelh.*banheiro|espelheira|armario.*banheiro", "mounted on the wall of a cozy beige bathroom above a wooden vanity", "bathroom"),
        (r"saboneteira|dispenser.*sabonete|porta sabonete", "on a light stone bathroom countertop next to a sink with a plant", "bathroom"),
        (r"tapete.*banheiro|tapete.*antiderrapante", "on the floor of a cozy bathroom in front of the shower", "bathroom"),
        (r"organizador.*banheiro|prateleira.*banheiro|porta shampoo", "in a cozy beige bathroom with rolled towels", "bathroom"),
        (r"toalha", "neatly folded and hanging in a cozy spa-like bathroom", "bathroom"),
        (r"lixeira", "on the floor of a cozy beige bathroom next to the vanity", "bathroom")]),
    dict(titulo="itens mais baratos na internet do que no mercado", destaque="baratos", comodo="kitchen", itens=[
        (r"pote hermetico|potes", "on a beige kitchen countertop", "kitchen"),
        (r"pano|esponja", "next to a kitchen sink on a beige countertop", "kitchen"),
        (r"escorredor", "next to a kitchen sink on a beige countertop", "kitchen"),
        (r"porta tempero|condimento", "on a wooden kitchen shelf", "kitchen"),
        (r"organizador.*geladeira|organizador.*cozinha", "inside a clean open kitchen cabinet", "kitchen"),
        (r"filme pvc|papel manteiga|saco.*freezer|saco zip", "on a beige kitchen countertop", "kitchen")]),
    dict(titulo="pequenas mudanças que trazem paz pra sua casa", destaque="paz", comodo="bedroom", itens=[
        (r"organizador|caixa organizadora", "on a wooden shelf in a calm tidy bedroom", "bedroom"),
        (r"abajur|luminaria", "on a wooden nightstand beside a bed with linen bedding", "bedroom"),
        (r"cabide", "several of these hangers hanging neatly in a row, evenly spaced and untangled, on the rail of an open wooden wardrobe in a calm bedroom", "bedroom"),
        (r"jogo de cama|lencol|travesseiro", "on a neatly made bed in a calm bedroom", "bedroom"),
        (r"sapateira", "in a calm tidy entryway", SALA),
        (r"cesto.*roupa|cesto", "in the corner of a calm bedroom", "bedroom")]),
    dict(titulo="eu não sabia que precisava disso até conhecer", destaque="precisava", comodo="kitchen", itens=[
        (r"mop|esfregao", "leaning on the wall of a clean cozy laundry corner", "laundry room"),
        (r"dispenser|suporte", "on a beige kitchen countertop", "kitchen"),
        (r"varal", "in a cozy laundry corner with wicker baskets", "laundry room"),
        (r"tomada|lampada inteligente|sensor", "in a cozy living room", SALA),
        (r"mini processador|mixer|triturador", "on a beige kitchen countertop", "kitchen"),
        (r"porta.*talher|organizador.*gaveta", "inside an open kitchen drawer", "kitchen")]),
    dict(titulo="coisas que deixam sua casa mais eficiente sem gastar muito", destaque="eficiente", comodo="laundry room", itens=[
        (r"organizador", "on a wooden shelf in a cozy laundry corner", "laundry room"),
        (r"cesto.*roupa", "next to a white washing machine", "laundry room"),
        (r"varal", "in a cozy laundry corner", "laundry room"),
        (r"prateleira", "mounted above a white washing machine with baskets", "laundry room"),
        (r"dispenser.*sabao|porta sabao", "on a shelf above a washing machine", "laundry room"),
        (r"mop|vassoura|rodo", "leaning on the wall of a cozy laundry corner", "laundry room")]),
]


# Mix de lojas (Mariana, 22/12): ~70% Mercado Livre, 10% Magalu, 20% Shopee (ciclo de 10 dias)
CICLO_LOJAS = ["Mercado Livre", "Shopee", "Mercado Livre", "Mercado Livre", "Magalu", "Mercado Livre", "Shopee", "Mercado Livre", "Mercado Livre", "Mercado Livre"]
# As fotos da Magalu não baixam no GitHub (o site bloqueia servidores). Enquanto não houver um jeito permitido,
# os dias da Magalu usam o Mercado Livre.
FOTOS_MAGALU = RAIZ / "magalu-fotos"  # fotos baixadas pelo Chrome da Mariana (magalu-<id>.jpg)
MAGALU_OK = FOTOS_MAGALU.exists() and any(FOTOS_MAGALU.glob("magalu-*.jpg"))
NOME_LOJA = {"Mercado Livre": "do Mercado Livre", "Magalu": "da Magalu", "Shopee": "da Shopee"}


def eh_loja(l, loja):
    n = C.norm(l[1])
    if "magalu" in n or "magazine" in n:  # Magalu só com foto guardada
        return loja == "Magalu" and (FOTOS_MAGALU / f"magalu-{l[2]}.jpg").exists()
    return C.norm(loja) in n


def foto_produto(l):
    f = FOTOS_MAGALU / f"magalu-{l[2]}.jpg"
    if f.exists():
        from PIL import Image
        return Image.open(f).convert("RGB")
    return C.baixar_img(l[5])


def legenda(titulo, nomes, lojas):
    loja = "Shopee" if lojas == {"Shopee"} else ("Mercado Livre" if lojas == {"Mercado Livre"} else ("Magalu" if any("agalu" in x or "agazine" in x for x in lojas) else "internet"))
    lista = "\n".join(f"{i}. {n}" for i, n in enumerate(nomes, 1))
    fixo = ("💌 Comenta CASA que eu te mando os links no direct\n"
            "🔗 Link do grupo na bio. Compra, entrega e troca são com a loja.")
    tags = "#achadolar #achadinhos #casaaconchegante #decoracao " + {"Shopee": "#achadosdashopee", "Mercado Livre": "#achadosmercadolivre", "Magalu": "#achadosmagalu"}.get(loja, "#achadosdacasa")
    if os.environ.get("GEMINI_KEY"):
        pedido = (f"Escreva a abertura de uma legenda de Instagram em português do Brasil para um carrossel chamado \"{titulo}\" "
                  f"com estes achados para casa: {', '.join(nomes)}. No máximo 2 frases curtas, tom de amiga, 1 ou 2 emojis, "
                  "sem preço, sem hashtags, sem as palavras comissão, afiliado, link ou comenta. Responda só o texto.")
        try:
            r = requests.post("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent",
                              headers={"x-goog-api-key": os.environ["GEMINI_KEY"]}, timeout=60,
                              json={"contents": [{"parts": [{"text": pedido}]}], "generationConfig": {"temperature": 0.8}})
            ab = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            if ab and not re.search(r"comiss|afiliad", ab, re.I) and len(ab) < 300:
                return f"{ab}\n\n{lista}\n\n{fixo}\n\n{tags}"
        except Exception as e:
            print("legenda sem Gemini:", e, file=sys.stderr)
    return f"{titulo[0].upper() + titulo[1:]} ✨ achados {NOME_LOJA.get(loja, 'da internet')} que eu salvei pra você.\n\n{lista}\n\n{fixo}\n\n{tags}"


def main():
    hoje = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).date()
    data = dt.date.fromisoformat(os.environ["DATA"]) if os.environ.get("DATA") else hoje
    fila_p = POSTS / "fila.json"
    fila = json.loads(fila_p.read_text()) if fila_p.exists() else []
    if any(f["data"] == data.strftime("%d/%m/%Y") for f in fila):
        print("já existe post para", data); return
    usados_p = POSTS / "usados.json"
    ids_usados = set(json.loads(usados_p.read_text())) if usados_p.exists() else set()
    t = dict(TEMAS[(data.toordinal() + int(os.environ.get("DESLOCA", "0"))) % len(TEMAS)])
    loja = os.environ.get("LOJA") or CICLO_LOJAS[data.toordinal() % len(CICLO_LOJAS)]
    random.seed(data.toordinal())
    linhas = list(csv.reader(io.StringIO(requests.get(os.environ["CATALOGO_CSV"], timeout=60).content.decode("utf-8"))))[1:]
    def tem(lj):  # quantos itens do tema têm produto dessa loja
        return sum(any(len(l) >= 6 and eh_loja(l, lj) and re.search(rx, C.norm(l[3])) and not re.search(EXCL[cm], C.norm(l[3]))
                       and l[2] not in ids_usados and l[5].startswith("http") for l in linhas) for rx, _, cm in t["itens"])
    ordem = [loja] + [x for x in ["Mercado Livre", "Magalu", "Shopee"] if x != loja]
    if not MAGALU_OK:
        ordem = [x for x in ordem if x != "Magalu"]
    loja = next((x for x in ordem if tem(x) >= MIN_PRODUTOS + 1), loja)
    print("loja do dia:", loja, file=sys.stderr)
    t["titulo"] = t["titulo"].replace("da Shopee", NOME_LOJA[loja])
    saida = POSTS / data.isoformat(); saida.mkdir(exist_ok=True)
    for v in saida.glob("*.jpg"):
        v.unlink()
    prontos, revisao = [], []
    for rx, onde, comodo in t["itens"]:
        if len(prontos) >= MAX_PRODUTOS:
            break
        cand = [l for l in linhas if len(l) >= 6 and eh_loja(l, loja)
                and re.search(rx, C.norm(l[3])) and not re.search(EXCL[comodo], C.norm(l[3]))
                and l[2] not in ids_usados and l[5].startswith("http")]
        random.shuffle(cand)
        feito = False
        for l in cand[:3]:
            try:
                prod = foto_produto(l)
            except Exception as e:
                print("foto falhou", l[2], e, file=sys.stderr); continue
            extra = ""
            for tent in range(1, 4):
                try:
                    img, ia = C.produto_na_cena(l[5], onde, "", set(), prod=prod, extra=extra,
                                                semente=random.randint(1, 10**6), proibido=PROIB[comodo])
                except SystemExit:
                    raise
                except Exception as e:
                    print("gerar falhou", l[2], e, file=sys.stderr); break
                if not ia:
                    break
                ok, motivo, resp = C.revisar(prod, img, comodo)
                revisao.append({"id": l[2], "produto": l[3][:80], "tentativa": tent, "aprovada": ok, "motivo": motivo})
                print("revisão", l[2], tent, ok, motivo, file=sys.stderr)
                if ok:
                    nome = str(resp.get("nome_curto") or "").strip().lower()
                    if not (2 <= len(nome.split()) <= 5) or len(nome) > 40:
                        nome = C.nome_bonito(l[3])
                    prontos.append((img, nome, l)); ids_usados.add(l[2]); feito = True; break
                extra = " ".join(C.CORRECAO.get(d.split("=")[0], "") for d in motivo.split(" | ")[0].split(", "))
                if tent == 2:
                    extra += " Simple clean composition on a plain surface."
            if feito:
                break
    (saida / "revisao.json").write_text(json.dumps(revisao, ensure_ascii=False, indent=1))
    if len(prontos) < MIN_PRODUTOS:
        print(f"só {len(prontos)} produtos aprovados: sem post hoje", file=sys.stderr)
        for v in saida.glob("*.jpg"):
            v.unlink()
        return
    lojas = {p[2][1] for p in prontos}
    linha = "achados " + NOME_LOJA[loja]
    fc = C.cloudflare(CAPA[t["comodo"]] + ", the upper half of the frame is an empty plain softly lit wall with no mirror, no window and no art, " + C.ESTILO)
    arqs = ["01-capa.jpg"]
    C.capa(fc, "Da série:", t["titulo"], t["destaque"], linha, True).save(saida / arqs[0], quality=92)
    for k, (img, nome, l) in enumerate(prontos, 2):
        a = f"{k:02d}-produto.jpg"; C.slide_produto(img, nome, "esq" if k % 2 else "dir", True).save(saida / a, quality=92); arqs.append(a)
    a = f"{len(prontos) + 2:02d}-final.jpg"; C.slide_final(prontos[-1][0], "CASA").save(saida / a, quality=92); arqs.append(a)
    texto = legenda(t["titulo"], [p[1] for p in prontos], lojas)
    item = {"data": data.strftime("%d/%m/%Y"), "hora": HORA, "redes": "FB+IG",
            "loja": loja, "imagens": [f"{BASE_URL}/{data.isoformat()}/{a}" for a in arqs], "legenda": texto, "tema": t["titulo"],
            "produtos": [{"id": p[2][2], "loja": p[2][1], "nome": p[2][3]} for p in prontos]}
    fila.append(item)
    fila_p.write_text(json.dumps(fila, ensure_ascii=False, indent=1))
    usados_p.write_text(json.dumps(sorted(ids_usados)))
    print(json.dumps(item, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
