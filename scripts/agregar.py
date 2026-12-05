#!/usr/bin/env python3
"""Gera totais da UPE (sem nomes nem documentos) a partir dos CSVs da CAPES.

Uso: python3 -I scripts/agregar.py <pasta-do-dataset>
"""
import collections as C
import csv
import sys
from pathlib import Path

csv.field_size_limit(10**7)
base = Path(sys.argv[1]).resolve()
capes = base / "01-capes-dados-abertos"
saida = base / "05-upe-totais"
saida.mkdir(exist_ok=True)


def ler(pasta, campo_ies):
    """Linhas da UPE nos CSVs da pasta. O mesmo ano repetido em dois arquivos é lido uma vez."""
    anos_lidos = set()
    arquivos = sorted((capes / pasta).glob("*.csv"), reverse=True)  # publicação mais nova primeiro
    for arq in arquivos:
        try:  # os arquivos da CAPES vêm ora em UTF-8, ora em Latin-1
            arq.read_bytes().decode("utf-8")
            codificacao = "utf-8-sig"
        except UnicodeDecodeError:
            codificacao = "latin-1"
        with open(arq, encoding=codificacao, newline="") as f:
            amostra = f.readline()
            f.seek(0)
            linhas = [r for r in csv.DictReader(f, delimiter=";" if ";" in amostra else ",") if r.get(campo_ies) == "UPE"]
        anos = {r.get("AN_BASE") or r.get("AN_REFERENCIA") or r.get("AN_CONCESSAO") for r in linhas}
        novos = anos - anos_lidos
        anos_lidos |= novos
        yield from (r for r in linhas if (r.get("AN_BASE") or r.get("AN_REFERENCIA") or r.get("AN_CONCESSAO")) in novos)


def numero(v):
    s = str(v).strip()
    if s.rfind(",") > s.rfind("."):
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return 0.0


def gravar(nome, colunas, linhas):
    with open(saida / nome, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(colunas)
        w.writerows(linhas)
    print("ok", nome, len(linhas))


d = C.Counter()
ing = C.Counter()
for r in ler("discentes", "SG_ENTIDADE_ENSINO"):
    k = (r["AN_BASE"], r["CD_PROGRAMA_IES"], r["NM_PROGRAMA_IES"], r["DS_GRAU_ACADEMICO_DISCENTE"], r["NM_SITUACAO_DISCENTE"])
    d[k] += 1
    if r["ST_INGRESSANTE"] == "SIM":
        ing[k] += 1
gravar("discentes_por_programa.csv", ["ano", "codigo_programa", "programa", "grau", "situacao", "discentes", "ingressantes"],
       [[*k, n, ing[k]] for k, n in sorted(d.items())])

v = C.Counter()
pessoas = C.defaultdict(set)
for r in ler("docentes", "SG_ENTIDADE_ENSINO"):
    k = (r["AN_BASE"], r["CD_PROGRAMA_IES"], r["NM_PROGRAMA_IES"], r["DS_CATEGORIA_DOCENTE"])
    v[k] += 1
    pessoas[r["AN_BASE"]].add(r["ID_PESSOA"])
gravar("docentes_por_programa.csv", ["ano", "codigo_programa", "programa", "categoria", "vinculos"], [[*k, n] for k, n in sorted(v.items())])
gravar("docentes_pessoas_por_ano.csv", ["ano", "pessoas_unicas"], [[a, len(s)] for a, s in sorted(pessoas.items())])

gravar("programas.csv", ["ano", "codigo_programa", "programa", "grau", "modalidade", "nota", "situacao", "municipio", "grande_area", "ano_inicio"],
       sorted([r["AN_BASE"], r["CD_PROGRAMA_IES"], r["NM_PROGRAMA_IES"], r["NM_GRAU_PROGRAMA"], r["NM_MODALIDADE_PROGRAMA"],
               r["CD_CONCEITO_PROGRAMA"], r["DS_SITUACAO_PROGRAMA"], r["NM_MUNICIPIO_PROGRAMA_IES"], r["NM_GRANDE_AREA_CONHECIMENTO"],
               r["AN_INICIO_PROGRAMA"]] for r in ler("programas", "SG_ENTIDADE_ENSINO")))

b = C.Counter()
for r in ler("bolsas-concessao", "SG_IES_CAPES"):
    b[(r["AN_REFERENCIA"], r["NM_PROGRAMA"], r["NM_NIVEL_PADRAO"], r["SG_PROGRAMA_FOMENTO"])] += numero(r["QT_BOLSAS_CONCEDIDAS"])
gravar("bolsas_por_programa.csv", ["ano", "programa", "nivel", "fomento", "bolsas"], [[*k, int(n)] for k, n in sorted(b.items())])

p = C.Counter()
for r in ler("custeio-proap", "SG_IES_CAPES"):
    p[(r["AN_CONCESSAO"], r["NM_PPG"], r["SG_PROGRAMA_FOMENTO"], r["TP_NATUREZA_DESPESA"])] += numero(r["VL_CONCEDIDO"])
gravar("custeio_por_programa.csv", ["ano", "programa", "fomento", "natureza", "valor_concedido_reais"], [[*k, f"{n:.2f}"] for k, n in sorted(p.items())])
