#!/usr/bin/env python3
"""Gera totais da UPE (sem nomes nem documentos) a partir dos CSVs da CAPES.

Uso: python3 -I scripts/agregar.py <pasta-do-dataset>
"""
import collections as C
import csv
import re
import sys
from pathlib import Path

csv.field_size_limit(10**7)
base = Path(sys.argv[1]).resolve()
capes = base / "01-capes-dados-abertos"
saida = base / "05-upe-totais"
saida.mkdir(exist_ok=True)


def ler(pasta, campo_ies, siglas=("UPE",)):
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
            linhas = [r for r in csv.DictReader(f, delimiter=";" if ";" in amostra else ",") if r.get(campo_ies) in siglas]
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


# ---------------------------------------------------------------------------------------------------------------
# Campos extras (só dados públicos, agregados). Nada de nome, documento, CPF, data de nascimento ou orientador.
# Formato longo (ano, programa, dimensao, valor, quantidade) para o painel montar o gráfico que quiser.
# ---------------------------------------------------------------------------------------------------------------
def g(r, *nomes):
    """Primeiro campo preenchido entre os nomes (a CAPES troca nomes de coluna entre os arquivos)."""
    for n in nomes:
        v = r.get(n)
        if v not in (None, ""):
            return v.strip()
    return ""


MESES = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}


def data_iso(v):
    """A CAPES grava datas como 18SEP2012:00:00:00; devolve 2012-09-18 (ou o texto original se não reconhecer)."""
    m = re.match(r"(\d{2})([A-Z]{3})(\d{4})", v or "")
    return f"{m.group(3)}-{MESES[m.group(2)]:02d}-{m.group(1)}" if m and m.group(2) in MESES else (v or "")


def vazio(v):
    return v or "(sem informação)"


def faixa_meses(m):
    try:
        m = int(m)
    except (TypeError, ValueError):
        return "(sem informação)"
    for lim, rot in ((24, "até 24 meses"), (36, "25 a 36 meses"), (48, "37 a 48 meses"), (60, "49 a 60 meses")):
        if m <= lim:
            return rot
    return "mais de 60 meses"


# Discentes: faixa etária, nacionalidade, país, ano de matrícula e tempo até a titulação (sem nome, documento, ano de nascimento nem orientador)
perfil = C.defaultdict(set)
pessoa_disc = C.defaultdict(set)   # (ano, dimensão, pessoa) -> valores nos vínculos de matriculado
tempo = C.defaultdict(list)
for r in ler("discentes", "SG_ENTIDADE_ENSINO"):
    chave = (r["AN_BASE"], r["CD_PROGRAMA_IES"], r["NM_PROGRAMA_IES"], r["DS_GRAU_ACADEMICO_DISCENTE"], r["NM_SITUACAO_DISCENTE"])
    pid = r["ID_PESSOA"]
    for dim, val in (("faixa_etaria", g(r, "DS_FAIXA_ETARIA")), ("tipo_nacionalidade", g(r, "DS_TIPO_NACIONALIDADE_DISCENTE")),
                     ("pais_nacionalidade", g(r, "NM_PAIS_NACIONALIDADE_DISCENTE")), ("ano_matricula", data_iso(g(r, "DT_MATRICULA_DISCENTE"))[:4]),
                     ("ano_situacao", data_iso(g(r, "DT_SITUACAO_DISCENTE"))[:4]), ("regiao_programa", g(r, "NM_REGIAO")), ("uf_programa", g(r, "SG_UF_PROGRAMA"))):
        perfil[(*chave, dim, vazio(val))].add(pid)
        if r["NM_SITUACAO_DISCENTE"] == "MATRICULADO":
            pessoa_disc[(r["AN_BASE"], dim, pid)].add(vazio(val))
    if r["NM_SITUACAO_DISCENTE"] == "TITULADO":
        m = g(r, "QT_MES_TITULACAO")
        perfil[(*chave, "tempo_titulacao", faixa_meses(m))].add(pid)
        if m.isdigit():
            tempo[chave].append(int(m))
gravar("discentes_perfil.csv", ["ano", "codigo_programa", "programa", "grau", "situacao", "dimensao", "valor", "pessoas"],
       [[*k, len(v)] for k, v in sorted(perfil.items())])


def unica(valores):
    """Uma pessoa em dois programas pode ter dois valores; conta uma vez, no primeiro em ordem alfabética (a faixa etária e a bolsa não mudam no ano)."""
    return sorted(valores)[0]


def total_pessoas(por_pessoa, ordens=None):
    """(ano, dimensão, pessoa) -> valores  =>  linhas (ano, dimensão, valor, pessoas distintas na UPE)."""
    cont = C.Counter()
    for (ano, dim, _), vals in por_pessoa.items():
        ordem = (ordens or {}).get(dim)
        v = next((o for o in ordem if o in vals), None) if ordem else None
        cont[(ano, dim, v if v is not None else unica(vals))] += 1
    return [[*k, n] for k, n in sorted(cont.items())]


gravar("discentes_perfil_upe.csv", ["ano", "dimensao", "valor", "pessoas"], total_pessoas(pessoa_disc))
gravar("tempo_titulacao.csv", ["ano", "codigo_programa", "programa", "grau", "titulados", "meses_media", "meses_mediana", "meses_min", "meses_max"],
       [[k[0], k[1], k[2], k[3], len(m), f"{sum(m) / len(m):.1f}", sorted(m)[len(m) // 2], min(m), max(m)] for k, m in sorted(tempo.items())])

# Docentes: regime, vínculo, faixa etária, nacionalidade, titulação, bolsa de produtividade (sem nome, documento nem ano de nascimento)
doc = C.defaultdict(set)
pessoa_doc = C.defaultdict(set)
for r in ler("docentes", "SG_ENTIDADE_ENSINO"):
    chave = (r["AN_BASE"], r["CD_PROGRAMA_IES"], r["NM_PROGRAMA_IES"])
    for dim, val in (("categoria", g(r, "DS_CATEGORIA_DOCENTE")), ("regime_trabalho", g(r, "DS_REGIME_TRABALHO")),
                     ("vinculo_ies", g(r, "DS_TIPO_VINCULO_DOCENTE_IES")), ("faixa_etaria", g(r, "DS_FAIXA_ETARIA")),
                     ("tipo_nacionalidade", g(r, "DS_TIPO_NACIONALIDADE_DOCENTE")), ("pais_nacionalidade", g(r, "NM_PAIS_NACIONALIDADE_DOCENTE")),
                     ("doutor", g(r, "IN_DOUTOR")), ("bolsa_produtividade", g(r, "CD_CAT_BOLSA_PRODUTIVIDADE")),
                     ("grau_titulacao", g(r, "NM_GRAU_TITULACAO")), ("area_titulacao", g(r, "NM_AREA_BASICA_TITULACAO")),
                     ("ies_titulacao", g(r, "SG_IES_TITULACAO", "NM_IES_TITULACAO")), ("pais_ies_titulacao", g(r, "NM_PAIS_IES_TITULACAO")),
                     ("ano_titulacao", g(r, "AN_TITULACAO"))):
        doc[(*chave, dim, vazio(val))].add(r["ID_PESSOA"])
        pessoa_doc[(r["AN_BASE"], dim, r["ID_PESSOA"])].add(vazio(val))
gravar("docentes_perfil.csv", ["ano", "codigo_programa", "programa", "dimensao", "valor", "pessoas"], [[*k, len(v)] for k, v in sorted(doc.items())])
gravar("docentes_perfil_upe.csv", ["ano", "dimensao", "valor", "pessoas"],
       total_pessoas(pessoa_doc, {"categoria": ["PERMANENTE", "COLABORADOR", "VISITANTE"], "regime_trabalho": ["DEDICAÇÃO EXCLUSIVA", "INTEGRAL", "PARCIAL"],
                                  "vinculo_ies": ["SERVIDOR PÚBLICO", "COLABORADOR"]}))

# Cursos de cada programa
cur = {}
for r in ler("cursos", "SG_ENTIDADE_ENSINO"):
    cur[(r["AN_BASE"], r["CD_PROGRAMA_IES"], g(r, "CD_CURSO_PPG"))] = [
        r["AN_BASE"], r["CD_PROGRAMA_IES"], r["NM_PROGRAMA_IES"], g(r, "CD_CURSO_PPG"), g(r, "NM_CURSO"), g(r, "NM_GRAU_CURSO"),
        g(r, "CD_CONCEITO_CURSO"), g(r, "DS_SITUACAO_CURSO"), data_iso(g(r, "DT_SITUACAO_CURSO")), g(r, "AN_INICIO_PREVISTO"), g(r, "NM_AREA_AVALIACAO"),
        g(r, "NM_AREA_CONHECIMENTO"), g(r, "NM_SUBAREA_CONHECIMENTO"), g(r, "NM_ESPECIALIDADE")]
gravar("cursos.csv", ["ano", "codigo_programa", "programa", "codigo_curso", "curso", "grau", "conceito", "situacao", "data_situacao", "ano_inicio_previsto",
                      "area_avaliacao", "area_conhecimento", "subarea", "especialidade"], [v for _, v in sorted(cur.items())])

# Programas: campos que o programas.csv acima não leva
gravar("programas_extra.csv", ["ano", "codigo_programa", "area_avaliacao", "area_conhecimento", "area_basica", "subarea", "especialidade", "em_rede",
                               "sigla_rede", "dependencia", "organizacao_academica", "regiao", "uf", "ano_inicio_curso", "data_situacao", "nome_ingles"],
       sorted([r["AN_BASE"], r["CD_PROGRAMA_IES"], g(r, "NM_AREA_AVALIACAO"), g(r, "NM_AREA_CONHECIMENTO"), g(r, "NM_AREA_BASICA"), g(r, "NM_SUBAREA_CONHECIMENTO"),
               g(r, "NM_ESPECIALIDADE"), g(r, "IN_REDE"), g(r, "SG_ENTIDADE_ENSINO_REDE"), g(r, "DS_DEPENDENCIA_ADMINISTRATIVA"), g(r, "DS_ORGANIZACAO_ACADEMICA"),
               g(r, "NM_REGIAO"), g(r, "SG_UF_PROGRAMA"), g(r, "AN_INICIO_CURSO"), data_iso(g(r, "DT_SITUACAO_PROGRAMA")), g(r, "NM_PROGRAMA_IDIOMA")]
              for r in ler("programas", "SG_ENTIDADE_ENSINO")))

# Concessão de bolsas: com área e tipo do programa
bc = C.Counter()
for r in ler("bolsas-concessao", "SG_IES_CAPES"):
    bc[(g(r, "AN_REFERENCIA"), g(r, "CD_PROGRAMA"), g(r, "NM_PROGRAMA"), g(r, "NM_NIVEL_PADRAO"), g(r, "SG_PROGRAMA_FOMENTO"), g(r, "NM_GRANDE_AREA"),
        g(r, "NM_AREA_AVALIACAO"), g(r, "NM_AREA_CONHECIMENTO"), g(r, "TP_PROGRAMA", "TIPO_PROGRAMA"), g(r, "NM_COLEGIO_PPG"), g(r, "NM_MUNICIPIO_PPG"))] += numero(r["QT_BOLSAS_CONCEDIDAS"])
gravar("bolsas_concedidas_detalhe.csv", ["ano", "codigo_programa", "programa", "nivel", "fomento", "grande_area", "area_avaliacao", "area_conhecimento",
                                         "tipo_programa", "colegio", "municipio", "bolsas"], [[*k, int(n)] for k, n in sorted(bc.items())])

# Custeio: com área e município do programa
cc = C.Counter()
for r in ler("custeio-proap", "SG_IES_CAPES"):
    cc[(g(r, "AN_CONCESSAO"), g(r, "CD_PPG"), g(r, "NM_PPG"), g(r, "SG_PROGRAMA_FOMENTO"), g(r, "TP_NATUREZA_DESPESA"), g(r, "NM_GRANDE_AREA", "NM_GRANDE AREA"),
        g(r, "NM_AREA_AVALIACAO", "NM_AREA AVALIACAO", "NM_AREA_ AVALIACAO"), g(r, "NM_MUNICIPIO_PPG"), g(r, "NM_COLEGIO_PPG", "NM_COLEGIO"))] += numero(r["VL_CONCEDIDO"])
gravar("custeio_detalhe.csv", ["ano", "codigo_programa", "programa", "fomento", "natureza", "grande_area", "area_avaliacao", "municipio", "colegio", "valor_concedido_reais"],
       [[*k, f"{n:.2f}"] for k, n in sorted(cc.items())])

# Bolsistas da DPB (UPE aparece como "FESP/UPE" em 2023 e 2024). Só totais por programa, nível, fonte de bolsa e IES de origem.
bd = C.defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0])
UPE_BOLSISTAS = ("UPE", "FESP/UPE")
for arq in sorted((capes / "bolsistas-dpb").glob("*.csv")):
    if "qualificacao" in arq.name:
        continue
    try:
        arq.read_bytes().decode("utf-8")
        cod = "utf-8-sig"
    except UnicodeDecodeError:
        cod = "latin-1"
    with open(arq, encoding=cod, newline="") as f:
        amostra = f.readline()
        f.seek(0)
        for r in csv.DictReader(f, delimiter=";" if ";" in amostra else ","):
            if g(r, "SG_IES_ESTUDO") not in UPE_BOLSISTAS:
                continue
            k = (g(r, "AN_REFERENCIA"), g(r, "SG_PROGRAMA_CAPES"), g(r, "DS_NIVEL"), g(r, "CD_PROGRAMA_PPG"), g(r, "NM_PROGRAMA_PPG"),
                 g(r, "CD_CONCEITO_PROGRAMA", "CONCEITO_ANO"), g(r, "NM_GRANDE_AREA_ANO", "NM_GRANDE_AREA"), g(r, "NM_AREA_AVALIACAO_ANO", "NM_AREA_AVALIACAO"),
                 g(r, "SG_IES_ORIGEM"), g(r, "SG_UF_IES_ORIGEM"), g(r, "NM_REGIAO_IES_ORIGEM"), g(r, "CS_STATUS_JURIDICO_IES_ORIGEM"), g(r, "NM_MUNICIPIO_IES_ORIGEM"), g(r, "NM_MUNICIPIO_PPG", "NM_MUNICIPIO_IES_ESTUDO"), arq.name.split("-")[3])
            a = bd[k]
            a[0] += 1
            a[1] += numero(g(r, "QT_BOLSA_ANO"))
            a[2] += numero(g(r, "VL_BOLSA_ANO"))
            a[3] += numero(g(r, "QT_TAXA_ANO"))
            a[4] += numero(g(r, "VL_TAXA_ANO"))
gravar("bolsistas_dpb.csv", ["ano", "programa_capes", "nivel", "codigo_programa", "programa", "conceito", "grande_area", "area_avaliacao", "ies_origem",
                             "uf_origem", "regiao_origem", "status_juridico_origem", "municipio_origem", "municipio_programa", "conjunto", "linhas", "qt_bolsa_ano", "valor_bolsa_ano_reais", "qt_taxa_ano", "valor_taxa_ano_reais"],
       [[*k, a[0], f"{a[1]:.0f}", f"{a[2]:.2f}", f"{a[3]:.0f}", f"{a[4]:.2f}"] for k, a in sorted(bd.items())])
