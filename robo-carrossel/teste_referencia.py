#!/usr/bin/env python3
"""TESTE (não publica nada): produto + FOTO REAL de ambiente, como no carrossel da @carolglago.
Para cada produto gera A = jeito atual (só texto) e B = trocando o objeto de uma foto real do Pixabay pelo produto.
Saída em teste-referencia/. No máximo ~10 imagens de cota."""
import base64, csv, io, json, os, random, re, sys
import requests
from PIL import Image
import carrossel as C, producao as P

SAIDA = C.RAIZ.parent / "teste-referencia"; SAIDA.mkdir(exist_ok=True)
ROSTO = re.compile(r"\b(face|portrait|girl|boy|child|baby|kid|model|couple|family|man|people|dog|cat|beer|wine|tattoo)\b", re.I)
# (id do produto, buscas no Pixabay, objeto a trocar, com mão?, cômodo, texto do jeito atual)
CASOS = [
    ("76846892", ["hand holding bottle", "hand holding thermos", "hand holding coffee cup"], "bottle, cup or thermos", True, "kitchen", "on a wooden kitchen table"),
    ("68701323", ["hand candle home", "candle table cozy", "aroma diffuser"], "candle, diffuser or small object", False, "living room", "on a wooden side table"),
    ("68708085", ["bedside lamp bedroom", "table lamp nightstand"], "lamp", False, "bedroom", "on a wooden nightstand beside a bed"),
    ("76839035", ["plant basket interior", "wicker basket home", "basket living room"], "basket or plant pot", False, "living room", "on the floor beside a sofa"),
    ("67884683", ["kitchen jars shelf", "glass jar kitchen counter", "kitchen counter wood"], "jar, container or group of jars", False, "kitchen", "on a wooden kitchen counter"),
]


def gemini(partes, js=True):
    for m in ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]:
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", headers={"x-goog-api-key": os.environ["GEMINI_KEY"]}, timeout=120,
                          json={"contents": [{"parts": partes}], "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}})
        if r.status_code < 400:
            return C._json(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        print("gemini", m, r.status_code, r.text[:150], file=sys.stderr)
    return {}


img_p = lambda im, l=768: {"inline_data": {"mime_type": "image/jpeg", "data": C._jpg64(im, l)}}


def referencia(buscas, objeto, mao, prod):
    """Escolhe no Pixabay a foto real que melhor recebe o produto. Quem escolhe é o Gemini."""
    hits = []
    for q in buscas:
        r = requests.get("https://pixabay.com/api/", timeout=60, params={"key": os.environ["PIXABAY_KEY"], "q": q, "image_type": "photo", "orientation": "vertical",
                         "safesearch": "true", "per_page": 40, "min_width": 1080})
        hits += [h for h in r.json().get("hits", []) if not ROSTO.search(h.get("tags", ""))]
    hits = list({h["id"]: h for h in hits}.values())[:14]
    ims = [C.baixar_img(h["webformatURL"]) for h in hits]
    partes = [{"text": "PRODUCT:"}, img_p(prod, 512)]
    for i, im in enumerate(ims):
        partes += [{"text": f"PHOTO {i}:"}, img_p(im, 420)]
    partes.append({"text": f"Pick the one PHOTO that is the best real-life background to swap its {objeto} for the PRODUCT. Required: a real photograph (not illustration, not AI-looking), exactly one clearly visible {objeto} "
                   f"that is large in the frame, similar size and camera angle to the product, cozy warm home mood, no face visible, no brand or text" + (", a hand holding or touching the object" if mao else "")
                   + '. Answer JSON {"indice": number or -1 if none fits, "objeto": "short English description of the object to replace", "motivo": "short"}'})
    e = gemini(partes); i = int(e.get("indice", -1))
    if not 0 <= i < len(hits):
        return None
    return hits[i], C.baixar_img(hits[i]["largeImageURL"]), e.get("objeto") or objeto


def editar(prod, ref, objeto, mao, extra=""):
    files = {"width": (None, "1088"), "height": (None, "1360"), "seed": (None, str(random.randint(1, 10**6)))}
    files["prompt"] = (None, f"Edit image 1: replace the {objeto} with the product from image 0. Keep everything else in image 1 the same: room, background, light, shadows, camera angle and framing"
                       + (", and the same hand and sleeve, holding the product naturally with five fingers" if mao else "")
                       + ". The product keeps its exact original shape, colors, material, pattern and proportions from image 0, at its real-life size, with natural contact shadows and the same light as the room. "
                       f"The original {objeto} is gone. Photorealistic, natural phone photo look, real textures, no text, no logos, no watermark. {extra}")
    for k, im in enumerate([prod, C.cobrir(ref)]):
        x = im.convert("RGB").copy(); x.thumbnail((510, 510)); b = io.BytesIO(); x.save(b, "PNG"); files[f"input_image_{k}"] = (f"{k}.png", b.getvalue(), "image/png")
    r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CF_ACCOUNT_ID']}/ai/run/@cf/black-forest-labs/flux-2-klein-4b",
                      headers={"Authorization": "Bearer " + os.environ["CF_API_TOKEN"]}, files=files, timeout=240)
    if r.status_code >= 400:
        print("cloudflare", r.status_code, r.text[:300], file=sys.stderr); raise SystemExit("COTA") if r.status_code == 429 else RuntimeError("barrada")
    j = r.json(); return C.cobrir(Image.open(io.BytesIO(base64.b64decode((j.get("result") or {}).get("image") or j["image"]))).convert("RGB"))


def tentar(f, n=3):
    """O filtro da IA às vezes barra foto normal: tenta de novo com outra semente."""
    for _ in range(n):
        try:
            return f()
        except Exception as e:
            print("de novo:", e, file=sys.stderr)


MAO = ("A real woman's hand with short natural nails and a cozy cream knit sleeve enters from the side of the frame and {acao}. Only one hand and part of the forearm are visible, anatomically correct with five fingers, no face, no body. "
       "Candid photo taken with a phone at home, natural soft window light mixed with a warm lamp, real textures, slight natural imperfections, shallow depth of field, cozy lived-in Brazilian apartment, light wood, linen, plants. "
       "No text, no letters, no logos added, no watermark, no other hands.")
# (id, cômodo, onde, ação da mão)
CASOS2 = [
    ("76846892", "kitchen", "in a cozy kitchen with a wooden counter", "holds the product upright around its body"),
    ("67884683", "kitchen", "on a light wooden kitchen counter", "gently lifts the lid of one of the jars"),
    ("68708085", "bedroom", "on a wooden nightstand beside a bed with linen bedding", "touches the lampshade as if turning the lamp on"),
    ("76839035", "living room", "in a bright cozy living room", "adjusts the basket on a small wooden bench, holding its rim"),
    ("76842884", "laundry room", "in a small tidy laundry area", "drops a folded beige towel into the basket"),
    ("69785370", "living room", "draped over the arm of a beige sofa", "smooths the blanket"),
]


def main2():
    r = requests.get(os.environ["CATALOGO_CSV"], timeout=60); linhas = [l for l in csv.reader(io.StringIO(r.content.decode("utf-8"))) if len(l) >= 6]
    info = []
    for n, (pid, comodo, onde, acao) in enumerate(CASOS2):
        l = next(x for x in linhas if x[2] == pid)
        try:
            prod = P.foto_produto(l)
        except Exception as e:
            print("sem produto", pid, e, file=sys.stderr); continue
        prod.convert("RGB").save(SAIDA / f"m{n}-0produto.jpg")
        pr = (f"Photograph of the product from image 0 {onde}. Keep the product identical: same shape, colors, materials, number of pieces, proportions and details, at real-life size. It is the clear main subject, sharp and fully visible, "
              "in the lower two thirds of the frame. " + MAO.format(acao=acao))
        for k in (1, 2):
            im = tentar(lambda: C.cloudflare(pr, prod, random.randint(1, 10**6)))
            if im:
                im.save(SAIDA / f"m{n}-{k}mao.jpg", quality=90)
                j = gemini([{"text": "PRODUCT:"}, img_p(prod), {"text": "SCENE:"}, img_p(im), {"text": 'Strict check of the SCENE. JSON booleans, true = DEFECT: "mao_errada" (more than one hand, wrong number of fingers, fused, broken or impossible grip), "rosto" (any face or body), "flutuando", "produto_diferente". Plus "motivo".'}])
                info.append({"caso": n, "k": k, "produto": l[3][:60], "revisor": C.revisar(prod, im, comodo)[:2], "mao": j})
    (SAIDA / "info-mao.json").write_text(json.dumps(info, ensure_ascii=False, indent=1)); print(json.dumps(info, ensure_ascii=False))


main2()
