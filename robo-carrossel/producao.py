#!/usr/bin/env python3
"""Achado Lar – produção diária no estilo novo (1 carrossel por dia).
Gera o carrossel do dia em posts/AAAA-MM-DD/, escreve a legenda (Gemini, grátis) e acrescenta em posts/fila.json.
O publicador (Apps Script, novos.gs) lê o fila.json e põe na aba Fila para publicar às 12h."""
import csv, datetime as dt, io, json, os, random, re, sys
from pathlib import Path
import requests
import carrossel as C
import estilos as E

RAIZ = Path(__file__).resolve().parent.parent
POSTS = RAIZ / "posts"; POSTS.mkdir(exist_ok=True)
BASE_URL = "https://achadosdamaribr.github.io/posts"
HORA = "12:00"
MIN_PRODUTOS, MAX_PRODUTOS = 3, 6
SERIE_DESDE, SERIE_DIAS = dt.date(2026, 12, 29), (1, 5)  # aprovada pela Mariana em 22/12

EXCL = {
    "bathroom": r"natal|entrada|lavar roupa|maquina de lavar|cozinha|condimento|tempero|pote|panela|papel toalha|alimento|geladeira|mesa|cafe|cama",
    "living room": r"banheiro|cozinha|pia|chuveiro|box|vaso sanitario|panela",
    "kitchen": r"banheiro|vaso sanitario|chuveiro|box|cama|travesseiro|lencol|natal|maquiagem|cosmetico|joia|vassoura",
    "bedroom": r"cozinha|banheiro|panela|chuveiro|box|vaso sanitario|natal",
    "laundry room": r"cozinha|banheiro|cama|panela|natal|louca|maquiagem|geladeira|talher",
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
        (r"^(?!.*(vassoura|cadeira|poltrona|espelho|colchao|cama|\btv\b|televis|monitor|lombar|bicicleta|cortina)).*(dispenser|suporte)", "on a beige kitchen countertop", "kitchen"),
        (r"varal(?!.*(luz|led|lampada))", "in a cozy laundry corner with wicker baskets", "laundry room"),
        (r"tomada|lampada inteligente|sensor", "in a cozy living room", SALA),
        (r"mini processador|mixer|triturador", "on a beige kitchen countertop", "kitchen"),
        (r"porta.*talher|organizador.*gaveta", "inside an open kitchen drawer", "kitchen")]),
    dict(titulo="coisas que deixam sua casa mais eficiente sem gastar muito", destaque="eficiente", comodo="laundry room", itens=[
        (r"organizador", "on a wooden shelf in a cozy laundry corner", "laundry room"),
        (r"cesto.*roupa", "next to a white washing machine", "laundry room"),
        (r"varal(?!.*(luz|led|lampada))", "in a cozy laundry corner", "laundry room"),
        (r"prateleira", "mounted above a white washing machine with baskets", "laundry room"),
        (r"dispenser.*sabao|porta sabao", "on a shelf above a washing machine", "laundry room"),
        (r"mop|vassoura|rodo", "leaning on the wall of a cozy laundry corner", "laundry room")]),
]


# Mão usando o produto: no máximo 2 slides por carrossel, nunca seguidos, só no que a mão usa de verdade.
MAX_MAO = 2
MAOS = [
    (r"robo|aspirador|suporte|papel toalha|porta toalha|toalheiro|teto|parede|pendente|adesiv|capa de sofa|cortina|tapete|quadro|espelh", None),
    (r"cesto|cesta", "holds the rim of the basket, putting it in place"),
    (r"abajur|luminaria", "gently touches the lampshade as if turning the lamp on"),
    (r"almofada", "fluffs the cushion"),
    (r"manta|cobertor", "smooths the blanket"),
    (r"toalha", "straightens the folded towel"),
    (r"vela|difusor|umidificador", "sets it down on the surface, holding it from the side"),
    (r"home spray|aromatizador|odorizador", "holds the bottle upright from the side"),
    (r"\bvaso\b|planta artificial|flores artificiais|arranjo", "holds the side of the vase, putting it in place"),
    (r"saboneteira|dispenser.*(sabonete|sabao)", "presses the top of the dispenser"),
    (r"jogo de cama|lencol|travesseiro", "smooths the bedding"),
    (r"pote", None),  # vidro: a mão atravessa o pote e o revisor não percebe (teste de 22/12)
    (r"mini processador|mixer|triturador", None),
    (r"mop|esfregao|vassoura|rodo", "holds the handle"),
    (r"caixa organizadora|organizador.*(gaveta|geladeira|cozinha|banheiro)", "holds the outer edge, sliding it into place"),
]


def acao_da_mao(nome):
    return next((a for rx, a in MAOS if re.search(rx, C.norm(nome))), None)


# Ganchos por tema (22/12): cada um fala com uma pessoa/situação diferente. O 1º é o original do tema.
# {n} vira a quantidade exata de achados do post (nunca prometer número diferente do que tem nos slides).
# Tema = posição em TEMAS. (título, palavra em destaque)
GANCHOS = [
    [("parece caro, mas é da Shopee", "caro"),
     ("sua sala alugada com cara de casa decorada", "decorada"),
     ("{n} achados pra quando a visita diz que vem", "visita")],
    [("{n} coisas que deixam sua casa mais cheirosa sem gastar muito", "cheirosa"),
     ("pra abrir a porta e sentir cheiro de casa limpa", "cheiro"),
     ("{n} achados pra casa cheirosa o dia todo", "cheirosa")],
    [("{n} coisas que deixam sua casa mais bonita sem gastar muito", "bonita"),
     ("sua sala pede um desses {n} detalhes", "detalhes"),
     ("como mudar a sala sem trocar os móveis", "mudar")],
    [("deixando o banheiro com cara de spa", "spa"),
     ("{n} achados pra banheiro pequeno e sem graça", "pequeno"),
     ("banheiro alugado também pode ser lindo", "lindo")],
    [("{n} itens mais baratos na internet do que no mercado", "baratos"),
     ("{n} achados pra quem quer a cozinha em ordem", "ordem"),
     ("o básico da cozinha pra quem acabou de mudar", "básico")],
    [("{n} pequenas mudanças que trazem paz pra sua casa", "paz"),
     ("pra quem quer um quarto sem bagunça", "bagunça"),
     ("{n} achados pra um quarto mais gostoso", "gostoso")],
    [("eu não sabia que precisava disso até conhecer", "precisava"),
     ("{n} achados que poupam trabalho em casa", "poupam"),
     ("pra quem não quer passar o domingo arrumando a casa", "domingo")],
    [("{n} coisas que deixam sua casa mais eficiente sem gastar muito", "eficiente"),
     ("lavanderia pequena também pode ser organizada", "organizada"),
     ("{n} achados pra quem lava roupa em pouco espaço", "espaço")],
]


def gancho_do_dia(vez, i, n):
    """Título e destaque: cada vez que o tema volta, usa o próximo gancho dele."""
    g = GANCHOS[i]; tit, dest = g[vez % len(g)]
    return tit.replace("{n}", str(n)), dest


def linha_da_capa(titulo, n, loja):
    """Linha final da capa. Se o título ainda não diz quantos são, a linha diz."""
    base = "achados " + NOME_LOJA.get(loja, "da internet")
    return base if re.search(r"\d", titulo) else f"{n} {base}"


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


CLICHE = re.compile(r"comiss|afiliad|\blinks?\b|coment|n[aã]o [eé] s[oó]|mais do que|transform|perfeit|diga adeus|segredo|incr[ií]ve|imperd|eleve|toque especial|"
                    r"sabe aquel|j[aá] pensou|o melhor de tudo|separei|comprei|testei|aqui em casa|—", re.I)
PUBLI = "#publi • "  # Mariana, 30/12: só nas redes sociais, no começo para aparecer sem tocar em "mais"
CHAMADA = ("💌 Comenta CASA que eu te mostro no direct onde encontrar achados assim\n"
           "🏡 Ou entra no grupo grátis do WhatsApp (link na bio). Compra, entrega e troca são com a loja.")


def abertura_ok(ab, titulo):
    """Barra legenda com cara de IA, que repete a capa ou promete o que não entregamos."""
    if not ab or not 40 <= len(ab) <= 300 or ab.strip()[-1].isalpha() or CLICHE.search(ab):  # 25/12: saiu cortada ("O chão da")
        return False
    a, t = C.norm(ab), [w for w in re.findall(r"[a-z]{4,}", C.norm(titulo))]
    return not t or sum(w in a for w in t) / len(t) < 0.6


def legenda(titulo, nomes, lojas):
    loja = "Shopee" if lojas == {"Shopee"} else ("Mercado Livre" if lojas == {"Mercado Livre"} else ("Magalu" if any("agalu" in x or "agazine" in x for x in lojas) else "internet"))
    lista = "\n".join(f"{i}. {n}" for i, n in enumerate(nomes, 1))
    tags = "#achadolar #achadinhos #decoracao " + {"Shopee": "#achadosdashopee", "Mercado Livre": "#achadosmercadolivre", "Magalu": "#achadosmagalu"}.get(loja, "#achadosdacasa")
    if os.environ.get("GEMINI_KEY"):
        pedido = (f"Escreva a abertura de uma legenda de Instagram em português do Brasil. A capa do carrossel já diz: \"{titulo}\". "
                  f"Os achados são: {', '.join(nomes)}. No máximo 2 frases curtas, tom de amiga, 1 ou 2 emojis.\n"
                  "Regras: 1) não repita nem reescreva a frase da capa, acrescente algo novo; "
                  "2) comece por uma situação concreta do dia a dia que UM desses achados resolve, e cite esse achado. A situação tem de ser exatamente a função dele (mop limpa, lixeira guarda lixo, organizador separa coisas); "
                  "3) fale só do que qualquer pessoa vê pelo nome do produto: não invente medida, material, resultado, preço nem que você comprou, testou ou usa; "
                  "4) nada de frase pronta: 'não é só X, é Y', 'transforme', 'perfeito', 'incrível', 'segredo', 'sabe aquele', 'separei'; "
                  "5) sem travessão, sem hashtags e sem as palavras link, comenta, comissão ou afiliado. Responda só o texto.")
        for tent in range(3):
            try:
                r = requests.post("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent",
                                  headers={"x-goog-api-key": os.environ["GEMINI_KEY"]}, timeout=60,
                                  json={"contents": [{"parts": [{"text": pedido}]}], "generationConfig": {"temperature": 0.8}})
                ab = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                if abertura_ok(ab, titulo):
                    return f"{PUBLI}{ab}\n\n{lista}\n\n{CHAMADA}\n\n{tags}"
                print("legenda recusada:", ab, file=sys.stderr)
            except Exception as e:
                print("legenda sem Gemini:", e, file=sys.stderr)
    return f"{PUBLI}Qual desses combina mais com a sua casa? 🏡\n\n{lista}\n\n{CHAMADA}\n\n{tags}"


def main():
    agora = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3)))
    hoje = agora.date()
    if agora.hour >= 18:  # rodando à noite: prepara o post de amanhã (o GitHub atrasa várias horas)
        hoje += dt.timedelta(days=1)
    data = dt.date.fromisoformat(os.environ["DATA"]) if os.environ.get("DATA") else hoje
    fila_p = POSTS / "fila.json"
    fila = json.loads(fila_p.read_text()) if fila_p.exists() else []
    if any(f["data"] == data.strftime("%d/%m/%Y") for f in fila):
        print("já existe post para", data); return
    if data >= SERIE_DESDE and data.weekday() in SERIE_DIAS and any(f.get("serie") == "detalhes" for f in fila):  # terça e sábado; só depois do ok da Mariana no post de estreia
        import serie
        try:
            if serie.do_dia(data, fila, fila_p):
                return
        except Exception as e:
            print("série falhou, sai a lista do dia:", e, file=sys.stderr)
        fila = json.loads(fila_p.read_text()) if fila_p.exists() else []
    listas = [f for f in fila if f.get("serie") != "detalhes"]
    usados_p = POSTS / "usados.json"
    ids_usados = set(json.loads(usados_p.read_text())) if usados_p.exists() else set()
    i_tema = (data.toordinal() + int(os.environ.get("DESLOCA", "0"))) % len(TEMAS)
    t = dict(TEMAS[i_tema])
    loja = os.environ.get("LOJA") or CICLO_LOJAS[data.toordinal() % len(CICLO_LOJAS)]
    random.seed(data.toordinal())
    linhas = list(csv.reader(io.StringIO(requests.get(os.environ["CATALOGO_CSV"], timeout=60).content.decode("utf-8"))))
    linhas = [l for l in linhas if len(l) > 2 and l[2].strip().isdigit()]  # sem cabeçalho (a planilha pode vir sem ele)
    import vitrine  # só entra produto que tem link da loja, para a página de achados não ficar sem botão
    com_link = vitrine.ler_links()[1]
    if len(com_link) > 200:
        linhas = [l for l in linhas if l[2] in com_link]
    def tem(lj, i):  # quantos tipos de item do tema i têm produto dessa loja
        return sum(any(len(l) >= 6 and eh_loja(l, lj) and re.search(rx, C.norm(l[3])) and not re.search(EXCL[cm], C.norm(l[3]))
                       and l[2] not in ids_usados and l[5].startswith("http") for l in linhas) for rx, _, cm in TEMAS[i]["itens"])
    if not MAGALU_OK and loja == "Magalu":
        loja = "Mercado Livre"
    # Primeiro troca o TEMA (sem repetir os 3 últimos), só depois a loja: assim o mix de lojas é respeitado.
    recentes = {f.get("tema_id") for f in listas[-3:]}
    roda = [(i_tema + k) % len(TEMAS) for k in range(len(TEMAS))]
    lojas_ordem = [loja] + [x for x in ["Mercado Livre", "Magalu", "Shopee"] if x != loja and (x != "Magalu" or MAGALU_OK)]
    opcoes = ([(lojas_ordem[0], i) for i in roda if i not in recentes] + [(x, i) for x in lojas_ordem[1:] for i in roda if i not in recentes]
              + [(x, i) for x in lojas_ordem for i in roda])
    loja, i_tema = next(((x, i) for x, i in opcoes if tem(x, i) >= MIN_PRODUTOS + 1), (loja, i_tema))
    t = dict(TEMAS[i_tema])
    print("loja do dia:", loja, file=sys.stderr)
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
            acao = acao_da_mao(l[3])
            if sum(p[3] for p in prontos) >= MAX_MAO or (prontos and prontos[-1][3]):
                acao = None
            for tent in range(1, 5 if acao else 4):  # com mão: 2 tentativas; se sair estranha, volta para a cena sem mão
                mao = acao if tent <= 2 else None
                if acao and tent == 3:
                    extra = ""
                try:
                    img, ia = C.produto_na_cena(l[5], onde, "", set(), prod=prod, extra=extra,
                                                semente=random.randint(1, 10**6), proibido=PROIB[comodo], mao=mao)
                except SystemExit:
                    raise
                except Exception as e:
                    print("gerar falhou", l[2], e, file=sys.stderr); break
                if not ia:
                    break
                ok, motivo, resp = C.revisar(prod, img, comodo, bool(mao))
                revisao.append({"id": l[2], "produto": l[3][:80], "tentativa": tent, "mao": bool(mao), "aprovada": ok, "motivo": motivo})
                print("revisão", l[2], tent, "mão" if mao else "", ok, motivo, file=sys.stderr)
                if ok:
                    nome = str(resp.get("nome_curto") or "").strip().lower()
                    if not (2 <= len(nome.split()) <= 5) or len(nome) > 40:
                        nome = C.nome_bonito(l[3])
                    prontos.append((img, nome, l, bool(mao))); ids_usados.add(l[2]); feito = True; break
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
    titulo, t["destaque"] = gancho_do_dia(sum(f.get("tema_id") == i_tema for f in listas), i_tema, len(prontos))
    t["titulo"] = titulo.replace("da Shopee", NOME_LOJA[loja])
    linha = linha_da_capa(t["titulo"], len(prontos), loja)
    cenas = saida / "cenas"; cenas.mkdir(exist_ok=True)  # cenas sem texto: ponto de partida dos vídeos
    for img, nome, l, _ in prontos:
        img.convert("RGB").save(cenas / f"{l[2]}.jpg", quality=92)
    fc = C.cloudflare(CAPA[t["comodo"]] + ", the upper half of the frame is an empty plain softly lit wall with no mirror, no window and no art, " + C.ESTILO)
    arqs = ["01-capa.jpg"]
    estilo = E.proximo([f.get("estilo") for f in listas])  # nunca repete o estilo da capa anterior
    E.capa(fc, "Da série:", t["titulo"], t["destaque"], linha, True, estilo).save(saida / arqs[0], quality=92)
    for k, (img, nome, l, _) in enumerate(prontos, 2):
        a = f"{k:02d}-produto.jpg"; C.slide_produto(img, nome, "esq" if k % 2 else "dir", True).save(saida / a, quality=92); arqs.append(a)
    a = f"{len(prontos) + 2:02d}-final.jpg"; E.slide_final(prontos[-1][0], "CASA", estilo).save(saida / a, quality=92); arqs.append(a)
    texto = legenda(t["titulo"], [p[1] for p in prontos], lojas)
    item = {"data": data.strftime("%d/%m/%Y"), "hora": HORA, "redes": "FB+IG",
            "loja": loja, "imagens": [f"{BASE_URL}/{data.isoformat()}/{a}" for a in arqs], "legenda": texto, "tema": t["titulo"], "tema_id": i_tema, "destaque": t["destaque"], "linha": linha, "estilo": estilo,
            "produtos": [{"id": p[2][2], "loja": p[2][1], "nome": p[2][3], "foto": p[2][5], "mao": p[3]} for p in prontos]}
    fila.append(item)
    fila_p.write_text(json.dumps(fila, ensure_ascii=False, indent=1))
    usados_p.write_text(json.dumps(sorted(ids_usados)))
    print(json.dumps(item, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
