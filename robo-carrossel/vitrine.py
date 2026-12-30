#!/usr/bin/env python3
"""Achado Lar – página de achados e feeds do Pinterest (30/12/2026).
Roda depois da produção diária. Lê posts/fila.json e gera:
  achados/index.html                 todos os achados, do mais novo para o mais antigo, com filtro por cômodo
  achados/AAAA-MM-DD/index.html      os achados de um post (é para cá que os Pins apontam)
  pins/<comodo>.xml                  feed RSS: o Pinterest lê sozinho e publica na pasta do cômodo
Só biblioteca padrão + Pillow. Sem Claude, sem token.
Links das lojas: aba "Links" da planilha do catálogo (id, link). O link fica gravado em posts/links.json."""
import csv, datetime as dt, html, io, json, os, re, sys, urllib.request
from email.utils import format_datetime
from pathlib import Path
from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
SITE = "https://achadosdamaribr.github.io"
GRUPO = "https://chat.whatsapp.com/Khlq2DFNEdqArulIjYvBjl"
CANAL = "https://whatsapp.com/channel/0029VbEGiS6KwqSYzWrMeR1Y"
LINKS_CSV = "https://docs.google.com/spreadsheets/d/1U6Fum6TjyKa6zz-Vfe4esgTB3ju7x57bepA1067RBAg/gviz/tq?tqx=out:csv&sheet=Links"
FUSO = dt.timezone(dt.timedelta(hours=-3))
# posição do tema em producao.TEMAS -> cômodo da pasta
COMODO_TEMA = ["sala", "sala", "sala", "banheiro", "cozinha", "quarto", "cozinha", "lavanderia"]
NOMES = {"cozinha": "Cozinha", "banheiro": "Banheiro", "quarto": "Quarto", "sala": "Sala", "lavanderia": "Lavanderia"}
PASTAS = {"cozinha": "Cozinha organizada", "banheiro": "Banheiro com cara de hotel", "quarto": "Quarto aconchegante",
          "sala": "Sala aconchegante", "lavanderia": "Lavanderia e limpeza"}
DETALHES = [(r"mini mop|garrafa|copo|caneca|mixer|espumador|processador|panela|frigideira|bule|chaleira", "cozinha"),
            (r"abajur|luminaria|umidificador|difusor", "quarto"), (r"saboneteira|dispenser", "banheiro")]
PINS_POR_POST, PINS_POR_DIA = 4, 6
DOMINIOS = re.compile(r"^https://(meli\.la|s\.shopee\.com\.br|shope\.ee|www\.magazinevoce\.com\.br/magazinecuradoriasdamari)/")
e = lambda s: html.escape(str(s), quote=True)


def dia(f):
    d, m, a = f["data"].split("/"); return dt.date(int(a), int(m), int(d))


def ler_links():
    """{id: link}. Junta o que já estava gravado com a aba Links (assim o link não some quando o catálogo muda)."""
    p = RAIZ / "posts" / "links.json"
    guard = json.loads(p.read_text()) if p.exists() else {}
    novos = {}
    try:
        txt = urllib.request.urlopen(LINKS_CSV, timeout=60).read().decode("utf-8")
        novos = {l[0].strip(): l[1].strip() for l in csv.reader(io.StringIO(txt)) if len(l) > 1 and DOMINIOS.match(l[1].strip())}
    except Exception as ex:
        print("aba Links não abriu, uso só os guardados:", ex, file=sys.stderr)
    return guard, novos


def comodo(f):
    if f.get("serie") == "detalhes":
        return next((c for rx, c in DETALHES if re.search(rx, f.get("tipo", ""))), "sala")
    return COMODO_TEMA[f["tema_id"]] if "tema_id" in f else "sala"


def itens(f, links):
    """Achados do post: nome curto (o da legenda), loja, link e imagens."""
    curtos = re.findall(r"^\d+\. (.+)$", f["legenda"], re.M)
    meio = [u.rsplit("/", 1)[1] for u in f["imagens"][1:-1]]
    d = dia(f).isoformat(); r = []
    for k, p in enumerate(f["produtos"]):
        if f.get("serie") == "detalhes":
            m = re.search(r"Olha de pertinho: (.+)", f["legenda"]); nome = m.group(1) if m else p["nome"][:50]
        else:
            nome = curtos[k] if len(curtos) == len(f["produtos"]) else p["nome"][:50]
        slide = meio[k] if k < len(meio) else f["imagens"][0].rsplit("/", 1)[1]
        r.append(dict(id=p["id"], nome=nome[0].upper() + nome[1:], loja=p["loja"], link=links.get(p["id"], ""), slide=slide, data=d))
    return r


def miniatura(it):
    """Foto leve (600 px) da cena sem texto; se não houver, do slide."""
    dst = RAIZ / "achados" / "img" / f"{it['data']}-{it['id']}.jpg"
    if not dst.exists():
        cena = RAIZ / "posts" / it["data"] / "cenas" / f"{it['id']}.jpg"
        org = cena if cena.exists() else RAIZ / "posts" / it["data"] / it["slide"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        im = Image.open(org).convert("RGB"); im.thumbnail((600, 750)); im.save(dst, quality=80, optimize=True)
    return f"/achados/img/{dst.name}"


CSS = """:root{--cereja:#A3192E;--rosa:#F7D3D8;--vinho:#3A2228;--creme:#FFFAF9}
*{box-sizing:border-box}body{margin:0;background:var(--creme);color:var(--vinho);font:16px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif}
header{display:flex;align-items:center;gap:10px;padding:14px 16px;background:#fff;border-bottom:1px solid var(--rosa)}
header img{width:42px;height:42px;border-radius:50%}header a{color:var(--cereja);text-decoration:none;font-weight:700}
main{max-width:980px;margin:auto;padding:20px 16px 48px}
h1{font-family:Georgia,serif;font-weight:400;color:var(--cereja);font-size:clamp(1.6rem,6vw,2.3rem);line-height:1.15;margin:4px 0 8px;text-wrap:balance}
.sub{margin:0 0 18px;max-width:60ch}
nav{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 20px}
nav button,nav a{font:inherit;font-size:.95rem;border:1.5px solid var(--cereja);background:#fff;color:var(--cereja);border-radius:999px;padding:9px 16px;cursor:pointer;text-decoration:none}
nav button[aria-pressed=true]{background:var(--cereja);color:#fff}
.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:14px;padding:0;margin:0;list-style:none}
.c{display:flex;flex-direction:column;background:#fff;border:1px solid var(--rosa);border-radius:16px;overflow:hidden}
.c[hidden]{display:none}.c img{width:100%;height:auto;aspect-ratio:4/5;object-fit:cover;display:block;background:var(--rosa)}
.c div{padding:11px 12px 13px;display:flex;flex-direction:column;gap:9px;flex:1}
.c h2{font-size:1rem;font-weight:600;margin:0;line-height:1.25}
.c a,.c span{margin-top:auto;text-align:center;border-radius:10px;padding:11px 8px;font-size:.93rem;font-weight:700;text-decoration:none}
.c a{background:var(--cereja);color:#fff}.c span{background:#f4ecec;font-weight:400}
.z{margin-top:34px;background:#fff;border:1.5px solid var(--rosa);border-radius:18px;padding:20px;text-align:center}
.z h2{font-family:Georgia,serif;font-weight:400;color:var(--cereja);margin:0 0 6px;font-size:1.4rem}.z p{margin:0 0 14px}
.z a{display:inline-block;margin:4px;border-radius:999px;padding:12px 20px;text-decoration:none;font-weight:700}
.z .w{background:#1c7c3f;color:#fff}.z .k{border:1.5px solid #1c7c3f;color:#1c7c3f}
.n{font-size:.88rem;margin-top:24px}a:focus-visible,button:focus-visible{outline:3px solid #e0a3ab;outline-offset:2px}"""
# origem da visita: ?o=pin, ?o=ig, ?o=fb... (contador grátis, sem dado pessoal)
JS = """(function(){var o=(new URLSearchParams(location.search).get('o')||'').replace(/[^a-z]/g,'');
if(['pin','ig','fb','grupo'].indexOf(o)<0)o=/pinterest/.test(document.referrer)?'pin':/instagram/.test(document.referrer)?'ig':/facebook/.test(document.referrer)?'fb':'outros';
function h(k){try{fetch('https://abacus.jasoncameron.dev/hit/achadosdamaribr-achados/'+k+'-'+o,{keepalive:true,mode:'no-cors',cache:'no-store'})}catch(e){}}
h('visitas');document.querySelectorAll('[data-k]').forEach(function(a){a.addEventListener('click',function(){h(a.getAttribute('data-k'))})});
var b=document.querySelectorAll('nav button');b.forEach(function(x){x.addEventListener('click',function(){b.forEach(function(y){y.setAttribute('aria-pressed',y===x)});
document.querySelectorAll('.c').forEach(function(c){c.hidden=x.dataset.c!=='todos'&&c.dataset.c!==x.dataset.c})})})})();"""


def cartao(it, com):
    loja = {"Mercado Livre": "Ver no Mercado Livre", "Shopee": "Ver na Shopee"}.get(it["loja"], "Ver na Magalu")
    bt = f'<a href="{e(it["link"])}" data-k="loja" target="_blank" rel="sponsored noopener">{loja}</a>' if it["link"] else "<span>Fora da lista agora</span>"
    return (f'<li class="c" data-c="{com}"><img src="{miniatura(it)}" alt="{e(it["nome"])}" width="600" height="750" loading="lazy">'
            f'<div><h2>{e(it["nome"])}</h2>{bt}</div></li>')


def pagina(titulo, sub, nav, cards, canon, img):
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(titulo)} | Achado Lar</title><meta name="description" content="{e(sub)}"><link rel="canonical" href="{SITE}{canon}">
<meta property="og:title" content="{e(titulo)}"><meta property="og:image" content="{SITE}{img}"><meta property="og:type" content="website">
<link rel="icon" href="/logo.png"><style>{CSS}</style></head><body>
<header><img src="/logo.png" alt="" width="42" height="42"><a href="/achados/">Achado Lar</a></header>
<main><h1>{e(titulo)}</h1><p class="sub">{e(sub)}</p>{nav}<ul class="g">{''.join(cards)}</ul>
<section class="z"><h2>Quer ver as ofertas do dia?</h2><p>No grupo grátis do WhatsApp chega oferta de casa todo dia.</p>
<a class="w" data-k="grupo" href="{GRUPO}" rel="noopener">Entrar no grupo</a><a class="k" data-k="canal" href="{CANAL}" rel="noopener">Seguir o canal</a></section>
<p class="n">As imagens são ilustrativas, feitas com IA a partir da foto do produto. Confira fotos, medidas e preço na loja antes de comprar. Compra, entrega e troca são com a loja.</p>
</main><script>{JS}</script></body></html>
"""


def gravar(p, txt):
    p.parent.mkdir(parents=True, exist_ok=True); p.write_text(txt, encoding="utf-8")


def feeds(posts, agora):
    """Libera até PINS_POR_DIA por dia, do mais antigo para o mais novo. O que já foi liberado fica em pins/liberados.json."""
    est = RAIZ / "pins" / "liberados.json"
    lib = json.loads(est.read_text()) if est.exists() else {}
    hoje = agora.date().isoformat(); usados = sum(v[:10] == hoje for v in lib.values()); saida = {c: [] for c in NOMES}
    # na estreia, cada pasta recebe pelo menos 1 Pin (o Pinterest pode recusar feed vazio)
    vaz = {c for c in NOMES if not any(k.startswith(tuple(dia(f).isoformat() for f, cc, _ in posts if cc == c) or ("-",)) for k in lib)}
    for f, com, its in posts:
        g = f"{dia(f).isoformat()}/" + f["imagens"][0].rsplit("/", 1)[1]
        if com in vaz and usados < PINS_POR_DIA and dia(f) <= agora.date():
            lib[g] = agora.isoformat(timespec="seconds"); usados += 1; vaz.discard(com)
    for f, com, its in posts:
        d = dia(f).isoformat(); capa = f["imagens"][0].rsplit("/", 1)[1]
        lista = [(capa, f["tema"].replace("achado nos detalhes: ", ""), "Veja todos os achados desta lista.")]
        if f.get("serie") != "detalhes":
            lista += [(i["slide"], f'{i["nome"]} | achados para {NOMES[com].lower()}', f'Achado para casa: {i["nome"].lower()}.') for i in its if i["link"]][:PINS_POR_POST - 1]
        for arq, tit, desc in lista:
            g = f"{d}/{arq}"
            if g not in lib:
                if usados >= PINS_POR_DIA or dia(f) > agora.date():
                    continue
                lib[g] = agora.isoformat(timespec="seconds"); usados += 1
            saida[com].append((lib[g], g, tit[0].upper() + tit[1:], f"#publi {desc} Toque para ver na loja. Imagem ilustrativa feita com IA."))
    for com, L in saida.items():
        xs = "".join(f"<item><title>{e(t[:100])}</title><description>{e(ds)}</description><link>{SITE}/achados/{g[:10]}/?o=pin</link>"
                     f'<guid isPermaLink="false">{e(g)}</guid><pubDate>{format_datetime(dt.datetime.fromisoformat(q))}</pubDate>'
                     f'<enclosure url="{SITE}/posts/{g}" type="image/jpeg" length="{(RAIZ / "posts" / g).stat().st_size}"/></item>'
                     for q, g, t, ds in sorted(L, reverse=True)[:60])
        gravar(RAIZ / "pins" / f"{com}.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
               f"<title>{PASTAS[com]} | Achado Lar</title><link>{SITE}/achados/</link><description>Achados para casa</description><language>pt-BR</language>{xs}</channel></rss>\n")
    gravar(est, json.dumps(lib, indent=1)); return lib


def main():
    agora = dt.datetime.now(FUSO)
    fila = sorted(json.loads((RAIZ / "posts" / "fila.json").read_text()), key=dia)
    fila = [f for f in fila if dia(f) <= agora.date() + dt.timedelta(days=1) and not f.get("aguardar")]
    guard, novos = ler_links()
    for f in fila:
        for p in f["produtos"]:
            if p["id"] in novos:
                guard[p["id"]] = novos[p["id"]]
    gravar(RAIZ / "posts" / "links.json", json.dumps(guard, indent=1, sort_keys=True))
    posts = [(f, comodo(f), itens(f, guard)) for f in fila]
    for f, com, its in posts:
        d = dia(f).isoformat(); t = f["tema"].replace("achado nos detalhes: ", "")
        gravar(RAIZ / "achados" / d / "index.html", pagina(t[0].upper() + t[1:], "Toque no botão para ver o produto na loja.",
               '<nav><a href="/achados/">Ver todos os achados</a></nav>', [cartao(i, com) for i in its], f"/achados/{d}/", f"/posts/{d}/" + f["imagens"][0].rsplit("/", 1)[1]))
    vistos, cards, usados = set(), [], set()
    for f, com, its in reversed(posts):
        for i in its:
            if i["id"] not in vistos and i["link"]:
                vistos.add(i["id"]); usados.add(com); cards.append(cartao(i, com))
    nav = '<nav aria-label="Cômodos"><button data-c="todos" aria-pressed="true">Todos</button>' + "".join(f'<button data-c="{c}" aria-pressed="false">{n}</button>' for c, n in NOMES.items() if c in usados) + "</nav>"
    ult = posts[-1][0]
    gravar(RAIZ / "achados" / "index.html", pagina("Achados pra sua casa", "Os produtos que aparecem nos posts, com o caminho direto para a loja.", nav, cards[:240], "/achados/",
           f"/posts/{dia(ult).isoformat()}/" + ult["imagens"][0].rsplit("/", 1)[1]))
    lib = feeds(posts, agora)
    print(len(posts), "posts,", len(cards), "achados na página,", len(lib), "pins liberados")


if __name__ == "__main__":
    main()
