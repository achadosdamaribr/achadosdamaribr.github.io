import csv, io, os, random, re, requests
import carrossel as C, producao as P
L=[l for l in csv.reader(io.StringIO(requests.get(os.environ["CATALOGO_CSV"],timeout=60).content.decode())) if len(l)>5 and l[2].strip().isdigit()]
random.seed(3)
for i in (6,7):
    for rx,_,cm in P.TEMAS[i]["itens"]:
        c=[l[3][:45] for l in L if P.eh_loja(l,"Mercado Livre") and re.search(rx,C.norm(l[3])) and not re.search(P.EXCL[cm],C.norm(l[3]))]
        print("CAND",i,rx[-28:],len(c),random.sample(c,min(5,len(c))))
for i,t in enumerate(P.TEMAS):
    acoes=[P.acao_da_mao(next((l[3] for l in L if re.search(rx,C.norm(l[3]))),"")) for rx,_,_ in t["itens"]]; print("MAO",i,sum(map(bool,acoes)))
N=["mini mop dobrável","organizador de talheres","lixeira com sensor","mini mixer elétrico"]
print("SENTIDO",P.faz_sentido("Deixar a pia limpa rapidinho é outra vida quando se usa a lixeira inteligente branca.",N))
for k in range(4): print("LEG",P.legenda("eu não sabia que precisava disso até conhecer",N,{"Mercado Livre"}).split("\n")[0])
