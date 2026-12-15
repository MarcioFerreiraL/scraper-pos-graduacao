#!/usr/bin/env python3
"""Baixa os dados públicos da pós-graduação (CAPES, Sucupira, Geocapes) para o dataset.

Uso: python3 -I scripts/baixar.py <pasta-do-dataset> [capes|sucupira|geocapes ...]
Só usa a biblioteca padrão. Arquivos da CAPES já baixados com o tamanho certo são pulados.
"""
import datetime as dt
import hashlib
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

CKAN = "https://dadosabertos.capes.gov.br/api/3/action/"
SUC = "https://apigw-proxy.capes.gov.br/observatorio"
GEO = "https://geocapes.capes.gov.br/geocapes/rest/"
IES_UPE = "5133"
IES_PETROLINA = "1146537"   # UPE – Campus Petrolina (UPE-PETROLINA): cadastro próprio no Observatório
HOJE = dt.date.today().isoformat()
FALHAS = []

PACOTES = {
    "discentes": "2021-a-2024-discentes-da-pos-graduacao-stricto-sensu-do-brasil",
    "docentes": "2021-a-2024-docentes-da-pos-graduacao-stricto-sensu-no-brasil",
    "programas": "2021-a-2024-programas-da-pos-graduacao-stricto-sensu-no-brasil",
    "cursos": "2021-a-2024-cursos-da-pos-graduacao-stricto-sensu-no-brasil",
    "bolsas-concessao": "2022-a-2025-concessao-de-bolsas-a-instituicoes-de-ensino-superior-apoiadas-pela-capes",
    "custeio-proap": "2022-a-2025-custeio-e-capital-dos-programas-de-fomento-proap-e-proex-da-dpb",
    "bolsistas-dpb": "2022-a-2025-bolsistas-dos-programas-da-diretoria-de-programas-e-bolsas-no-pais-dpb",
}


def pedir(url, timeout=60, tentativas=4):
    ultimo = None
    for i in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "dataset-pos/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # rede instável: tenta de novo
            ultimo = e
            time.sleep(2 * (i + 1))
    raise ultimo


def pedir_json(url, **kw):
    return json.loads(pedir(url, **kw))


def salvar_json(caminho, dados):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")


def registrar(pasta, nome, **info):
    """Anota a origem de cada arquivo em <pasta>/_origem.json."""
    f = pasta / "_origem.json"
    d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    d[nome] = {"baixado_em": HOJE, **info}
    salvar_json(f, d)


def sha256(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def capes(base):
    for pasta_nome, pacote in PACOTES.items():
        pasta = base / "01-capes-dados-abertos" / pasta_nome
        pasta.mkdir(parents=True, exist_ok=True)
        meta = pedir_json(CKAN + "package_show?id=" + pacote)["result"]
        salvar_json(pasta / "_conjunto.json", {"titulo": meta["title"], "pagina": "https://dadosabertos.capes.gov.br/dataset/" + pacote,
                    "descricao": meta.get("notes"), "licenca": meta.get("license_title"), "atualizado": meta.get("metadata_modified")})
        for r in meta["resources"]:
            if r["format"].upper() not in ("CSV", "PDF"):
                continue  # XLSX repete o CSV
            nome = r["url"].rsplit("/", 1)[-1]
            destino = pasta / nome
            esperado = r.get("size")
            try:
                if not (destino.exists() and (not esperado or destino.stat().st_size == int(esperado))):
                    parcial = destino.with_suffix(destino.suffix + ".parcial")
                    with urllib.request.urlopen(r["url"], timeout=120) as resp, open(parcial, "wb") as f:
                        while bloco := resp.read(1 << 20):
                            f.write(bloco)
                    if esperado and parcial.stat().st_size != int(esperado):
                        raise IOError(f"tamanho {parcial.stat().st_size} diferente do esperado {esperado}")
                    parcial.rename(destino)
                registrar(pasta, nome, url=r["url"], titulo=r.get("name"), bytes=destino.stat().st_size,
                          sha256=sha256(destino), atualizado_na_fonte=r.get("last_modified"))
                print("ok", pasta_nome, nome, destino.stat().st_size, flush=True)
            except Exception as e:
                FALHAS.append(f"capes {pasta_nome}/{nome}: {e}")
                print("FALHOU", nome, e, flush=True)


def consulta(caminho, filtros, pagina=0, tamanho=200):
    q = urllib.parse.quote(";".join(f"{k}:({v})" for k, v in filtros))
    return pedir_json(f"{SUC}{caminho}?query={q}&page={pagina}&size={tamanho}", timeout=45).get("content") or []


def paginar(caminho, filtros, limite_paginas=800, tamanho=50):
    """Devolve (itens, completo). Se uma página falhar, mantém o que já veio e marca como incompleto."""
    vistos, itens, puladas, seguidas = set(), [], [], 0
    for p in range(limite_paginas):
        try:
            lote = consulta(caminho, filtros, p, tamanho)
            seguidas = 0
        except Exception as e:  # algumas páginas da API dão erro 500: pula e segue
            puladas.append(p)
            seguidas += 1
            FALHAS.append(f"sucupira {caminho} {filtros} página {p} pulada: {e}")
            if seguidas >= 8:
                return itens, False
            continue
        novos = [x for x in lote if x.get("id") not in vistos]
        if not novos:
            return itens, not puladas
        vistos.update(x.get("id") for x in novos)
        itens += novos
    return itens, False


def sucupira(base):
    pasta = base / "02-sucupira-api"

    def gravar(sub, nome, dados, url, nota=""):
        salvar_json(pasta / sub / nome, dados)
        registrar(pasta / sub, nome, url=url, registros=len(dados) if isinstance(dados, list) else 1, nota=nota)
        print("ok sucupira", sub, nome, len(dados) if isinstance(dados, list) else 1, flush=True)

    def tentar(rotulo, funcao):
        try:
            funcao()
        except Exception as e:
            FALHAS.append(f"sucupira {rotulo}: {e}")
            print("FALHOU", rotulo, e, flush=True)

    tentar("instituicao", lambda: [gravar("instituicao", f"upe_{o}.json", pedir_json(f"{SUC}/data/{o}/ies/{IES_UPE}"),
                                          f"{SUC}/data/{o}/ies/{IES_UPE}") for o in ("online", "observatorio")])
    tentar("instituicao petrolina", lambda: [gravar("instituicao", f"upe-petrolina_{o}.json", pedir_json(f"{SUC}/data/{o}/ies/{IES_PETROLINA}"),
                                                    f"{SUC}/data/{o}/ies/{IES_PETROLINA}") for o in ("online", "observatorio")])
    atuais = []

    def programas():
        nonlocal atuais
        atuais = consulta("/data/online/ppg", [("id-ies", IES_UPE)], tamanho=500)
        gravar("programas", "programas_atuais.json", atuais, f"{SUC}/data/online/ppg?query=id-ies:({IES_UPE})")
        for ano in range(2013, 2026):
            d = consulta("/data/observatorio/ppg", [("ano-base", ano), ("id-ies", IES_UPE)], tamanho=500)
            gravar("programas", f"programas_{ano}.json", d, f"{SUC}/data/observatorio/ppg?query=ano-base:({ano});id-ies:({IES_UPE})")

    tentar("programas", programas)
    tentar("programas petrolina", lambda: gravar("programas", "programas_petrolina.json",
           consulta("/data/observatorio/ppg", [("ano-base", 2025), ("id-ies", IES_PETROLINA)], tamanho=500),
           f"{SUC}/data/observatorio/ppg?query=ano-base:(2025);id-ies:({IES_PETROLINA})"))
    for p in atuais:
        i = p["idPrograma"]
        tentar(f"detalhe {i}", lambda: gravar("programas-detalhe", f"{i}.json", pedir_json(f"{SUC}/data/online/ppg/{i}"),
                                              f"{SUC}/data/online/ppg/{i}", p["nome"]))
        tentar(f"disciplinas {i}", lambda: gravar("disciplinas", f"{i}_2024.json",
               paginar("/data/observatorio/disciplina", [("ano-base", 2024), ("id-programa", i)])[0],
               f"{SUC}/data/observatorio/disciplina?query=ano-base:(2024);id-programa:({i})", p["nome"]))

    def projetos():
        d, completo = paginar("/data/observatorio/projeto_pesquisa", [("id-ies", IES_UPE)])
        gravar("projetos", "projetos_pesquisa.json", d, f"{SUC}/data/observatorio/projeto_pesquisa?query=id-ies:({IES_UPE})",
               "completo" if completo else "INCOMPLETO: limite de páginas")

    tentar("projetos", projetos)
    for ano in range(2021, 2025):
        def producao(ano=ano):
            d, completo = paginar("/data/observatorio/producao", [("ano-base", ano), ("id-ies", IES_UPE)])
            gravar("producao", f"producao_{ano}.json", d, f"{SUC}/data/observatorio/producao?query=ano-base:({ano});id-ies:({IES_UPE})",
                   "paginação esgotada" if completo else "INCOMPLETO: limite de páginas")
        tentar(f"producao {ano}", producao)


def geocapes(base):
    pasta = base / "03-geocapes"
    for ind, nome in {1: "bolsas", 3: "discentes", 5: "docentes", 4: "programas"}.items():
        try:
            fotos = pedir_json(GEO + f"fotosDados/?indicador={ind}")
        except Exception as e:
            FALHAS.append(f"geocapes {nome}: {e}")
            continue
        pais, upe = [], []
        usadas = []
        for foto in fotos:
            try:
                visoes = pedir_json(GEO + f"fotoDados/{foto['id']}/dadosAnaliticos?idioma=POR")
                alvo = [v for v in visoes if v.get("nomevisao") in ("IES", "Instituição")]
                if not alvo:
                    continue
                linhas = pedir_json(GEO + f"fotoDados/{foto['id']}/dadosAnaliticos/{alvo[0]['id']}")
                pais += linhas
                upe += [x for x in linhas if "UPE" in (x.get("Sigla"), x.get("IES"))]
                usadas.append({"ano": foto.get("ano"), "foto": foto["id"], "visao": alvo[0]["id"]})
            except Exception as e:
                FALHAS.append(f"geocapes {nome} ano {foto.get('ano')}: {e}")
        for arq, dados in ((f"{nome}_todas_ies.json", pais), (f"{nome}_upe.json", upe)):
            salvar_json(pasta / arq, dados)
            registrar(pasta, arq, url=GEO + f"fotosDados/?indicador={ind}", registros=len(dados), fotos=usadas)
        print("ok geocapes", nome, len(pais), len(upe), flush=True)


if __name__ == "__main__":
    base = Path(sys.argv[1]).resolve()
    alvos = sys.argv[2:] or ["geocapes", "capes", "sucupira"]
    for a in alvos:
        {"capes": capes, "sucupira": sucupira, "geocapes": geocapes}[a](base)
    salvar_json(base / "scripts" / f"falhas_{'-'.join(alvos)}.json", FALHAS)
    print("FIM", alvos, "falhas:", len(FALHAS))
