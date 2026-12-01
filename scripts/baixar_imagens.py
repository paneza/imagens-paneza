"""
Baixa todas as imagens da planilha de mídia da Shopee para a pasta imagens/
e gera uma cópia da planilha com os links trocados para o GitHub.

Uso (o GitHub Actions roda sozinho):
    python scripts/baixar_imagens.py planilha/shopee_midia.xlsx
"""
import os
import re
import sys
import time
import zipfile
import csv
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd
import requests

ENTRADA = Path(sys.argv[1] if len(sys.argv) > 1 else "planilha/shopee_midia.xlsx")
PASTA_IMG = Path("imagens")
PASTA_SAIDA = Path("saida")
REPO = os.environ.get("GITHUB_REPOSITORY", "SEU_USUARIO/SEU_REPO")
BRANCH = os.environ.get("GITHUB_REF_NAME", "main")
BASE = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "image/jpeg,image/png,image/*;q=0.8",
    "Referer": "https://shopee.com.br/",
}
EXT = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}


def limpar(txt: str) -> str:
    txt = re.sub(r"[^A-Za-z0-9._-]+", "-", str(txt)).strip("-")
    return txt or "sem-sku"


def coletar_urls(df: pd.DataFrame) -> dict:
    """url -> pasta (SKU de referência). Dados começam na linha 7 da planilha."""
    mapa = {}
    for _, linha in df.iloc[6:].iterrows():
        sku = limpar(linha.iloc[1]) if pd.notna(linha.iloc[1]) else limpar(linha.iloc[0])
        for val in linha.values:
            if isinstance(val, str) and val.startswith("http"):
                mapa.setdefault(val.strip(), sku)
    return mapa


def baixar(url: str, pasta: str):
    nome_base = limpar(url.rstrip("/").split("/")[-1])
    destino_dir = PASTA_IMG / pasta
    # já baixada antes? (permite rodar de novo sem rebaixar tudo)
    existentes = list(destino_dir.glob(nome_base + ".*")) if destino_dir.exists() else []
    if existentes:
        return url, existentes[0], None
    for tentativa in range(4):
        try:
            r = requests.get(url, headers=HEADERS, timeout=30)
            tipo = r.headers.get("Content-Type", "").split(";")[0].strip()
            if r.status_code == 200 and tipo.startswith("image/"):
                destino_dir.mkdir(parents=True, exist_ok=True)
                arq = destino_dir / (nome_base + EXT.get(tipo, ".jpg"))
                arq.write_bytes(r.content)
                return url, arq, None
            erro = f"HTTP {r.status_code} {tipo}"
        except Exception as e:  # noqa: BLE001
            erro = str(e)
        time.sleep(2 * (tentativa + 1))
    return url, None, erro


def trocar_links_no_xlsx(origem: Path, destino: Path, troca: dict):
    """Troca os links direto no XML do xlsx, mantendo o modelo da Shopee intacto."""
    with zipfile.ZipFile(origem) as zin, zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            dados = zin.read(item.filename)
            if item.filename.startswith("xl/") and item.filename.endswith(".xml"):
                txt = dados.decode("utf-8")
                for antigo, novo in troca.items():
                    if antigo in txt:
                        txt = txt.replace(antigo, novo)
                dados = txt.encode("utf-8")
            zout.writestr(item, dados)


def main():
    df = pd.read_excel(ENTRADA, header=None, engine="calamine")
    mapa = coletar_urls(df)
    print(f"{len(mapa)} imagens únicas encontradas")

    troca, falhas = {}, []
    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = [ex.submit(baixar, u, p) for u, p in mapa.items()]
        for i, f in enumerate(as_completed(futs), 1):
            url, arq, erro = f.result()
            if arq:
                troca[url] = BASE + arq.as_posix()
            else:
                falhas.append((url, erro))
            if i % 250 == 0:
                print(f"  {i}/{len(mapa)}")

    PASTA_SAIDA.mkdir(exist_ok=True)
    # links mais longos primeiro, para não trocar pedaço de outro link
    troca_ord = dict(sorted(troca.items(), key=lambda kv: -len(kv[0])))
    trocar_links_no_xlsx(ENTRADA, PASTA_SAIDA / "shopee_midia_links_github.xlsx", troca_ord)

    with open(PASTA_SAIDA / "de_para_links.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["sku", "link_shopee", "link_github"])
        for url, novo in troca.items():
            w.writerow([mapa[url], url, novo])
    with open(PASTA_SAIDA / "falhas.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["link_shopee", "erro"])
        w.writerows(falhas)

    print(f"OK: {len(troca)} baixadas | falhas: {len(falhas)}")


# ---------------------------------------------------------------- fotos da loja -> 1000x1000
def fotos_quadradas_da_loja():
    """Se existir planilha/nuvem.json ({prefixo: caminho do produto na loja}), baixa as fotos
    de cada produto em paneza.com.br e salva 1000x1000, fundo branco, calcado centralizado."""
    arq = Path("planilha/nuvem.json")
    if not arq.exists():
        return
    import json, subprocess, io
    try:
        from PIL import Image, ImageChops
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "pillow"])
        from PIL import Image, ImageChops
    mapa = json.loads(arq.read_text(encoding="utf-8"))
    saida = {}
    antigo = {}
    arq_saida = PASTA_SAIDA / "nuvem_links.json"
    if arq_saida.exists():
        antigo = json.loads(arq_saida.read_text(encoding="utf-8"))
    for pref, caminho in mapa.items():
        if pref in antigo and antigo[pref]:
            saida[pref] = antigo[pref]  # ja feito antes
            continue
        if isinstance(caminho, list):  # lista de links diretos de imagem
            urls = caminho
            html = ""
        else:
            html = requests.get("https://paneza.com.br" + caminho, headers=HEADERS, timeout=40).text
            urls = None
        vistos = set()
        if urls is None:
            urls = []
        for m in re.finditer(r'data-zoom-url="([^"]+)"', html):
            u = m.group(1)
            u = "https:" + u if u.startswith("//") else u
            chave = u.rsplit("/", 1)[-1].split("-")[0]
            if chave not in vistos:
                vistos.add(chave)
                urls.append(u)
        pasta = PASTA_IMG / "nuvem" / limpar(pref)
        pasta.mkdir(parents=True, exist_ok=True)
        links = []
        for n, u in enumerate(urls, 1):
            try:
                img = Image.open(io.BytesIO(requests.get(u, headers=HEADERS, timeout=40).content))
                if img.mode in ("RGBA", "LA", "P"):
                    img = img.convert("RGBA")
                    fundo = Image.new("RGBA", img.size, (255, 255, 255, 255))
                    fundo.alpha_composite(img)
                    img = fundo
                img = img.convert("RGB")
                # recorta a borda branca em volta do calcado
                cinza = img.convert("L").point(lambda v: 255 if v < 245 else 0)
                caixa = cinza.getbbox()
                if caixa:
                    img = img.crop(caixa)
                # cabe em 900x900 e centraliza num quadro branco 1000x1000
                img.thumbnail((900, 900), Image.LANCZOS)
                quadro = Image.new("RGB", (1000, 1000), (255, 255, 255))
                quadro.paste(img, ((1000 - img.width) // 2, (1000 - img.height) // 2))
                destino = pasta / f"{n:02d}.jpg"
                quadro.save(destino, "JPEG", quality=92)
                links.append(BASE + destino.as_posix())
            except Exception as e:  # noqa: BLE001
                print(f"  {pref}: falhou uma foto ({e})")
        saida[pref] = links
        print(f"  {pref}: {len(links)} fotos 1000x1000")
    for k, v in antigo.items():
        saida.setdefault(k, v)
    PASTA_SAIDA.mkdir(exist_ok=True)
    (PASTA_SAIDA / "nuvem_links.json").write_text(json.dumps(saida, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
    fotos_quadradas_da_loja()
