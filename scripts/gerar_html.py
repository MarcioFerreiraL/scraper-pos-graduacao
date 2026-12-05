#!/usr/bin/env python3
"""Gera filtro-upe/pos-graduacao/visualizacao-pos-graduacao.html (autocontido, só totais).

Uso: python3 -I scripts/gerar_html.py <pasta-do-dataset>
"""
import collections as C
import csv
import json
import sys
from pathlib import Path

csv.field_size_limit(10**7)
base = Path(sys.argv[1]).resolve()
F = base / "filtro-upe" / "pos-graduacao"


def ler(rel):
    with open(F / rel, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


disc = ler("capes/discentes.csv")
doc = ler("capes/docentes.csv")
prog = ler("capes/programas.csv")
bolsas = ler("capes/bolsas_concedidas.csv")
custeio = ler("capes/custeio_proap.csv")
suc_ano = ler("sucupira/programas_por_ano.csv")
producao = ler("sucupira/producao_2021_2024.csv")

ANOS = ["2021", "2022", "2023", "2024"]
GRAUS = ["MESTRADO", "MESTRADO PROFISSIONAL", "DOUTORADO", "DOUTORADO PROFISSIONAL"]
NOMES_GRAU = ["Mestrado", "Mestrado profissional", "Doutorado", "Doutorado profissional"]
SAIU = ("DESLIGADO", "ABANDONOU")


def nome(p):
    p = p.split(" - ")[0] if p.startswith(("PROEF", "PROFNIT", "PROFBIO", "HEBIATRIA")) else p
    t = p.title()
    for a in (" E ", " De ", " Da ", " Do ", " Das ", " Dos ", " Em "):
        t = t.replace(a, a.lower())
    return t.replace("Proef", "PROEF").replace("Upe", "UPE").replace("Uepb", "UEPB").replace("Fesp", "FESP")


def conta(linhas, chave):
    return C.Counter(chave(x) for x in linhas)


d24 = [x for x in disc if x["AN_BASE"] == "2024"]


def por_grau(situacao):
    c = conta([x for x in disc if x["NM_SITUACAO_DISCENTE"] in situacao], lambda x: (x["AN_BASE"], x["DS_GRAU_ACADEMICO_DISCENTE"]))
    return [{"rotulo": a, "valores": [c[(a, g)] for g in GRAUS]} for a in ANOS]


matr = conta([x for x in d24 if x["NM_SITUACAO_DISCENTE"] == "MATRICULADO"], lambda x: x["NM_PROGRAMA_IES"])
saiu = conta([x for x in d24 if x["NM_SITUACAO_DISCENTE"] in SAIU], lambda x: x["NM_PROGRAMA_IES"])
barras = lambda c, n=None: [{"rotulo": nome(k), "valores": [v]} for k, v in c.most_common(n) if v]

meses = []
for g, rot in zip(GRAUS[:3], NOMES_GRAU[:3]):
    pontos = []
    for a in ANOS:
        v = [int(x["QT_MES_TITULACAO"]) for x in disc if x["AN_BASE"] == a and x["DS_GRAU_ACADEMICO_DISCENTE"] == g
             and x["NM_SITUACAO_DISCENTE"] == "TITULADO" and x["QT_MES_TITULACAO"].isdigit()]
        pontos.append(round(sum(v) / len(v), 1) if v else None)
    meses.append(pontos)

ORDEM_IDADE = ["20 A 24 ANOS", "25 A 29 ANOS", "30 A 34 ANOS", "35 A 39 ANOS", "40 A 44 ANOS", "45 A 49 ANOS", "50 A 54 ANOS",
               "55 A 59 ANOS", "60 A 64 ANOS", "65 A 69 ANOS", "70 OU MAIS"]
idade = conta(d24, lambda x: x["DS_FAIXA_ETARIA"])

sede24 = [p for p in prog if p["AN_BASE"] == "2024" and "sede" in p["vinculo_upe"]]
notas = conta(sede24, lambda p: p["CD_CONCEITO_PROGRAMA"])
municipios = conta(sede24, lambda p: p["NM_MUNICIPIO_PROGRAMA_IES"])
serie_prog = conta(suc_ano, lambda x: (x["ano"], x["vinculo_upe"]))
anos_prog = sorted({x["ano"] for x in suc_ano})

docentes = conta(doc, lambda x: (x["AN_BASE"], x["DS_CATEGORIA_DOCENTE"]))
pessoas = {a: len({x["ID_PESSOA"] for x in doc if x["AN_BASE"] == a}) for a in ANOS}
perm24 = conta([x for x in doc if x["AN_BASE"] == "2024" and x["DS_CATEGORIA_DOCENTE"] == "PERMANENTE"], lambda x: x["NM_PROGRAMA_IES"])
razao = sorted(((nome(p), round(matr[p] / n, 1)) for p, n in perm24.items() if matr[p]), key=lambda t: -t[1])


def soma(linhas, chave, campo):
    c = C.Counter()
    for x in linhas:
        c[chave(x)] += float(x[campo] or 0)
    return c


b_ano = soma(bolsas, lambda x: x["AN_REFERENCIA"], "QT_BOLSAS_CONCEDIDAS")
NIVEIS_B = ["MESTRADO", "DOUTORADO"]
b_nivel = soma(bolsas, lambda x: (x["AN_REFERENCIA"], x["NM_NIVEL_PADRAO"] if x["NM_NIVEL_PADRAO"] in NIVEIS_B else "OUTRAS"), "QT_BOLSAS_CONCEDIDAS")
b_prog = soma([x for x in bolsas if x["AN_REFERENCIA"] == "2025" and x["NM_PROGRAMA"] not in ("NI", "PRÓ-REITORIA")], lambda x: x["NM_PROGRAMA"], "QT_BOLSAS_CONCEDIDAS")
c_ano = soma(custeio, lambda x: x["AN_CONCESSAO"], "VL_CONCEDIDO")
anos_b = sorted(b_ano)

vistos = set()
prodc = C.Counter()
for x in producao:
    if x["id"] not in vistos:
        vistos.add(x["id"])
        prodc[(x["anoBase"], x["nomeTipoProducao"])] += 1
TIPOS = ["BIBLIOGRÁFICA", "TÉCNICA", "ARTÍSTICO-CULTURAL"]



m24 = sum(matr.values())
t24 = sum(1 for x in d24 if x["NM_SITUACAO_DISCENTE"] == "TITULADO")
KPIS = [
    ("Matriculados", f"{m24:,}".replace(",", "."), "2024"),
    ("Titulados no ano", str(t24), "2024"),
    ("Saíram sem titular", str(sum(saiu.values())), "2024 · desligados e abandonos"),
    ("Programas com sede na UPE", str(len(sede24)), "2024"),
    ("Docentes (pessoas)", str(pessoas["2024"]), "2024"),
    ("Bolsas CAPES", str(int(b_ano["2025"])), "2025"),
    ("Custeio PROAP", f"R$ {c_ano['2025']/1000:,.0f} mil".replace(",", "."), "2025"),
]


def g(id, pagina, titulo, tipo, categorias, series, prioridade, pergunta, recharts, fonte, **extra):
    return dict(id=id, pagina=pagina, titulo=titulo, tipo=tipo, dados=categorias, series=series, prioridade=prioridade,
                pergunta=pergunta, recharts=recharts, fonte=fonte, **extra)


CAPES = "CAPES, dados abertos"
G = [
    g("matr", "Alunos", "Matriculados por ano e nível", "empilhada", por_grau(("MATRICULADO",)), NOMES_GRAU, 1, "O número de alunos está crescendo? Em que nível?", "BarChart com stackId", CAPES + " (discentes)"),
    g("tit", "Alunos", "Titulados por ano e nível", "empilhada", por_grau(("TITULADO",)), NOMES_GRAU, 1, "Quantos mestres e doutores a UPE forma por ano?", "BarChart com stackId", CAPES + " (discentes)"),
    g("matrp", "Alunos", "Matriculados por programa, 2024", "horizontal", barras(matr), ["Matriculados"], 1, "Onde estão os alunos?", "BarChart layout=vertical (RankedBarsChart já existe)", CAPES + " (discentes)"),
    g("saiu", "Alunos", "Desligamentos e abandonos por programa, 2024", "horizontal", barras(saiu), ["Saíram sem titular"], 1, "Quais programas perdem mais alunos?", "RankedBarsChart", CAPES + " (discentes)", nota="Números absolutos: programas maiores tendem a ter mais saídas."),
    g("meses", "Alunos", "Meses até a titulação (média)", "linha", [{"rotulo": a, "valores": [s[i] for s in meses]} for i, a in enumerate(ANOS)], NOMES_GRAU[:3], 2, "Os alunos titulam no prazo?", "LineChart", CAPES + " (discentes)"),
    g("idade", "Alunos", "Faixa etária dos discentes, 2024", "vertical", [{"rotulo": k.replace(" ANOS", "").replace(" A ", "–").replace(" OU MAIS", "+"), "valores": [idade[k]]} for k in ORDEM_IDADE if idade[k]], ["Discentes"], 3, "Qual é o perfil de idade?", "BarChart", CAPES + " (discentes)"),
    g("serie", "Programas e notas", "Programas da UPE por ano", "empilhada", [{"rotulo": a, "valores": [serie_prog[(a, "sede")], serie_prog[(a, "rede")]]} for a in anos_prog], ["Sede na UPE", "Em rede, sede em outra instituição"], 2, "Como a oferta cresceu?", "BarChart com stackId", "API da Sucupira"),
    g("notas", "Programas e notas", "Programas por nota CAPES, 2024", "vertical", [{"rotulo": "Nota " + k, "valores": [notas[k]]} for k in sorted(notas)], ["Programas"], 1, "Qual é a qualidade avaliada dos programas?", "BarChart (CountColumnsChart já existe)", CAPES + " (programas)", nota="Só programas com sede na UPE."),
    g("mun", "Programas e notas", "Programas por município, 2024", "horizontal", [{"rotulo": nome(k), "valores": [v]} for k, v in municipios.most_common()], ["Programas"], 2, "A pós-graduação está interiorizada?", "RankedBarsChart", CAPES + " (programas)"),
    g("doc", "Docentes e produção", "Vínculos de docentes por ano", "empilhada", [{"rotulo": a, "valores": [docentes[(a, "PERMANENTE")], docentes[(a, "COLABORADOR")] + docentes[(a, "VISITANTE")]]} for a in ANOS], ["Permanentes", "Colaboradores e visitantes"], 2, "O corpo docente acompanha o crescimento?", "BarChart com stackId", CAPES + " (docentes)", nota="Vínculos, não pessoas: " + ", ".join(f"{a}: {pessoas[a]} pessoas" for a in ANOS) + "."),
    g("razao", "Docentes e produção", "Matriculados por docente permanente, 2024", "horizontal", [{"rotulo": k, "valores": [v]} for k, v in razao], ["Alunos por docente"], 2, "Quais programas estão mais sobrecarregados?", "RankedBarsChart", CAPES + " (discentes e docentes)", nota="Indicador calculado aqui, não é índice oficial da CAPES."),
    g("prod", "Docentes e produção", "Produção intelectual por tipo", "empilhada", [{"rotulo": a, "valores": [prodc[(a, t)] for t in TIPOS]} for a in ("2023", "2024")], ["Bibliográfica", "Técnica", "Artístico-cultural"], 3, "O que os programas produzem?", "BarChart com stackId", "API da Sucupira", nota="2021 e 2022 ficaram de fora: a coleta desses anos está incompleta."),
    g("bano", "Fomento", "Bolsas CAPES por ano e nível", "empilhada", [{"rotulo": a, "valores": [int(b_nivel[(a, n)]) for n in NIVEIS_B + ["OUTRAS"]]} for a in anos_b], ["Mestrado", "Doutorado", "Outras"], 1, "O fomento está crescendo?", "BarChart com stackId", CAPES + " (concessão de bolsas)"),
    g("bprog", "Fomento", "Bolsas CAPES por programa, 2025", "horizontal", [{"rotulo": nome(k), "valores": [int(v)]} for k, v in b_prog.most_common()], ["Bolsas"], 1, "Como as bolsas se distribuem?", "RankedBarsChart", CAPES + " (concessão de bolsas)", nota="Sem as linhas 'Pró-Reitoria' e 'não informado'."),
    g("cus", "Fomento", "Custeio PROAP concedido (R$ mil)", "vertical", [{"rotulo": a, "valores": [round(c_ano[a] / 1000)]} for a in sorted(c_ano)], ["R$ mil"], 2, "Quanto a UPE recebe de custeio?", "BarChart", CAPES + " (custeio e capital)"),
]

dados = json.dumps({"kpis": KPIS, "graficos": G}, ensure_ascii=False).replace("</", "<\\/")
modelo = (Path(__file__).with_name("modelo.html")).read_text(encoding="utf-8")
destino = F / "visualizacao-pos-graduacao.html"
destino.write_text(modelo.replace("/*DADOS*/null", dados), encoding="utf-8")
print("ok", destino.name, destino.stat().st_size, "bytes;", len(G), "gráficos")
