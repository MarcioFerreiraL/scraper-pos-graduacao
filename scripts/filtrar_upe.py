#!/usr/bin/env python3
"""Cria filtro-upe/: só o que tem vínculo com a UPE, limpo e em um formato único.

Uso: python3 -I scripts/filtrar_upe.py <pasta-do-dataset>
Saída: CSV UTF-8 separado por vírgula. Os originais não são alterados.
"""
import collections as C
import csv
import json
import re
import shutil
import sys
from pathlib import Path

csv.field_size_limit(10**7)
base = Path(sys.argv[1]).resolve()
saida = base / "filtro-upe"
if saida.exists():
    shutil.rmtree(saida)  # pasta gerada só por este script
LOG = []  # (arquivo gerado, linhas, observação)
SIGLAS_VISTAS = C.Counter()


def tem_upe(v):
    """'UPE', 'FESP/UPE', 'UNIR;UPE'... mas não UPF nem UEPB."""
    return "UPE" in re.split(r"[/;,|\s-]+", str(v or "").strip().upper())


def limpo(v):
    return re.sub(r"\s+", " ", str("" if v is None else v)).strip()


def ler_csv(arq):
    try:
        arq.read_bytes().decode("utf-8")
        cod = "utf-8-sig"
    except UnicodeDecodeError:
        cod = "latin-1"
    with open(arq, encoding=cod, newline="") as f:
        cab = f.readline()
        f.seek(0)
        yield from csv.DictReader(f, delimiter=";" if cab.count(";") > cab.count(",") else ",")


def numero(v):
    s = limpo(v).replace("R$", "").strip()
    if not s:
        return ""
    if s.rfind(",") > s.rfind("."):
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", "")
    try:
        n = float(s)
    except ValueError:
        return limpo(v)
    return str(int(n)) if n.is_integer() else f"{n:.2f}"


# o que é do setor de Pesquisa; todo o resto é de Pós-Graduação
DE_PESQUISA = {"propegi/produtividade.csv"}


def gravar(rel, linhas, nota="", colunas=None):
    """Grava na pasta do setor, removendo linhas idênticas. Devolve o número de linhas."""
    rel = ("pesquisa/" if rel in DE_PESQUISA else "pos-graduacao/") + rel
    unicas, vistos = [], set()
    for r in linhas:
        k = tuple(sorted((c, str(v)) for c, v in r.items() if c != "arquivo_origem"))
        if k not in vistos:
            vistos.add(k)
            unicas.append(r)
    repetidas = len(linhas) - len(unicas)
    if not unicas:
        LOG.append((rel, 0, "sem linhas da UPE; arquivo não criado"))
        return 0
    cols = colunas or list(dict.fromkeys(c for r in unicas for c in r))
    destino = saida / rel
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(destino, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(unicas)
    if repetidas:
        nota = f"{nota} {repetidas} linhas idênticas removidas.".strip()
    LOG.append((rel, len(unicas), nota))
    print("ok", rel, len(unicas), flush=True)
    return len(unicas)


# ---------------------------------------------------------------- CAPES
CAPES = base / "01-capes-dados-abertos"
ANO = ("AN_BASE", "AN_REFERENCIA", "AN_CONCESSAO")


def filtrar_capes(pasta, vinculos, numericos=(), codigos_extra=frozenset()):
    """vinculos: [(coluna, rótulo)]. Para cada ano vale só o arquivo mais novo que o traz."""
    anos_feitos, linhas = set(), []
    for arq in sorted((CAPES / pasta).glob("*.csv"), key=lambda p: p.name[-14:], reverse=True):
        achadas = []
        for r in ler_csv(arq):
            tipos = [rot for col, rot in vinculos if tem_upe(r.get(col))]
            if not tipos and codigos_extra and r.get("CD_PROGRAMA_IES") in codigos_extra:
                tipos = ["rede"]
            if not tipos:
                continue
            for col, _ in vinculos:
                if tem_upe(r.get(col)):
                    SIGLAS_VISTAS[limpo(r.get(col))] += 1
            d = {k: limpo(v) for k, v in r.items() if k and k != "_id"}
            for k in d:
                if k.startswith(numericos or ("\0",)):
                    d[k] = numero(d[k])
            achadas.append({"vinculo_upe": "+".join(dict.fromkeys(tipos)), "arquivo_origem": arq.name, **d})
        ano_de = lambda d: next((d[a] for a in ANO if d.get(a)), "")
        novos = {ano_de(d) for d in achadas} - anos_feitos
        # arquivos de nomes diferentes (institucionais x estratégicos) cobrem o mesmo ano e se somam
        if pasta != "bolsistas-dpb":
            achadas = [d for d in achadas if ano_de(d) in novos]
        anos_feitos |= novos
        linhas += achadas
    linhas.sort(key=lambda d: (next((d[a] for a in ANO if d.get(a)), ""), d.get("NM_PROGRAMA_IES", d.get("NM_PROGRAMA", ""))))
    return linhas


programas = filtrar_capes("programas", [("SG_ENTIDADE_ENSINO", "sede"), ("SG_ENTIDADE_ENSINO_REDE", "rede")])
gravar("capes/programas.csv", programas, "Sede na UPE ou rede com participação da UPE.")
codigos_rede = frozenset(p["CD_PROGRAMA_IES"] for p in programas if p["vinculo_upe"] == "rede")
gravar("capes/cursos.csv", filtrar_capes("cursos", [("SG_ENTIDADE_ENSINO", "sede")], codigos_extra=codigos_rede))
gravar("capes/discentes.csv", filtrar_capes("discentes", [("SG_ENTIDADE_ENSINO", "instituicao")]), "Dados pessoais.")
gravar("capes/docentes.csv", filtrar_capes("docentes", [("SG_ENTIDADE_ENSINO", "instituicao")]), "Dados pessoais. Uma linha por vínculo.")
egressos = [d for d in filtrar_capes("docentes", [("SG_IES_TITULACAO", "titulacao")]) if not tem_upe(d["SG_ENTIDADE_ENSINO"])]
gravar("capes/docentes_titulados_na_upe_em_outras_ies.csv", egressos, "Egressos da UPE que lecionam em programas de outras instituições. Não somar com os docentes da UPE.")
gravar("capes/bolsas_concedidas.csv", filtrar_capes("bolsas-concessao", [("SG_IES_CAPES", "instituicao")], numericos=("QT_",)), "Quantidades, sem nomes.")
gravar("capes/custeio_proap.csv", filtrar_capes("custeio-proap", [("SG_IES_CAPES", "instituicao")], numericos=("VL_",)), "Valores em reais, com ponto decimal.")
bolsistas = filtrar_capes("bolsistas-dpb", [("SG_IES_ESTUDO", "estuda"), ("SG_IES_ORIGEM", "origem")], numericos=("VL_", "QT_"))
gravar("capes/bolsistas.csv", bolsistas, "Dados pessoais. 'estuda': bolsa usada na UPE; 'origem': vínculo de origem na UPE.")

# ---------------------------------------------------------------- Sucupira
SUC = base / "02-sucupira-api"


def carregar(p):
    return json.loads(p.read_text(encoding="utf-8"))


def plano(d):
    return {k: limpo(json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v) for k, v in d.items()}


def vinc(sigla):
    return "sede" if tem_upe(sigla) else "rede"


atuais = carregar(SUC / "programas" / "programas_atuais.json")
gravar("sucupira/programas_atuais.csv", [{"vinculo_upe": vinc(x.get("siglaIes")), **plano(x)} for x in atuais])
por_ano = []
for arq in sorted((SUC / "programas").glob("programas_2*.json")):
    por_ano += [{"ano": arq.stem.split("_")[1], "vinculo_upe": vinc(x.get("siglaIes")), **plano(x)} for x in carregar(arq)]
gravar("sucupira/programas_por_ano.csv", por_ano)

det, cursos = [], []
for arq in sorted((SUC / "programas-detalhe").glob("[0-9]*.json")):
    d = carregar(arq)
    o = d.get("online") or {}
    det.append({"idPrograma": d.get("idPrograma"), "codigo": d.get("codigo"), "nome": limpo(d.get("nome")),
                "vinculo_upe": vinc(d.get("siglaIes")), "siglaIes": d.get("siglaIes"), "conceito": d.get("conceito"),
                "anoInicio": o.get("anoInicio"), "municipio": o.get("endMunicipio"), "coordenador": limpo(o.get("nomeCoordenador")),
                "email": limpo(o.get("contatoEmail")), "site": limpo(o.get("contatoUrl"))})
    cursos += [{"idPrograma": d.get("idPrograma"), "programa": limpo(d.get("nome")), "grau": c.get("grau"), "conceito": c.get("conceito"),
                "situacao": c.get("situacao"), "dataInicio": str(c.get("dataInicio"))[:10]} for c in o.get("cursos") or []]
gravar("sucupira/programas_detalhe.csv", det, "Dados pessoais: coordenador e e-mail.")
gravar("sucupira/cursos.csv", cursos)

disc = []
for arq in sorted((SUC / "disciplinas").glob("[0-9]*.json")):
    disc += [{"idPrograma": arq.stem.split("_")[0], "ano": "2024", "vinculo_upe": vinc(x.get("siglaIes")), **plano(x)} for x in carregar(arq)]
gravar("sucupira/disciplinas_2024.csv", disc, "Programas em que a UPE participa.")

proj = carregar(SUC / "projetos" / "projetos_pesquisa.json")
gravar("sucupira/projetos_pesquisa.csv", [plano(x) for x in proj if tem_upe(x.get("siglaIes"))],
       f"INCOMPLETO (páginas com erro na API). Dados pessoais. {sum(1 for x in proj if not tem_upe(x.get('siglaIes')))} de outras siglas descartados.")
prod, fora = [], 0
for arq in sorted((SUC / "producao").glob("producao_*.json")):
    for x in carregar(arq):
        if tem_upe(x.get("siglaIes")):
            prod.append(plano(x))
        else:
            fora += 1
gravar("sucupira/producao_2021_2024.csv", prod, f"2021 e 2022 INCOMPLETOS. Dados pessoais (autores). {fora} de outras siglas descartados.")

# ---------------------------------------------------------------- Geocapes
for nome in ("discentes", "docentes", "bolsas", "programas"):
    linhas = [plano(x) for x in carregar(base / "03-geocapes" / f"{nome}_upe.json")
              if tem_upe(x.get("Sigla") or x.get("IES"))]
    gravar(f"geocapes/{nome}.csv", sorted(linhas, key=lambda d: d.get("Ano", "")))

# ---------------------------------------------------------------- PROPEGI (site antigo)
OLD = base / "04-propegi-site-antigo" / "csv-processados"

bruto = [r for r in ler_csv(OLD / "stricto_sensu_processado.csv")]
censo = [r for r in bruto if r["ABA_ORIGEM"].startswith("Censo")]
meio = len(censo) // 2
chave = lambda r: [limpo(r[c]) for c in ("PROGRAMA", "SITUAÇÃO", "NIVEL", "MASCULINO", "FEMININO", "TOTAL")]
if [chave(r) for r in censo[:meio]] == [chave(r) for r in censo[meio:]]:
    censo = censo[:meio]
    LOG.append(("pos-graduacao/propegi/censo_*.csv", meio, f"O censo vinha duplicado: {meio} linhas repetidas removidas."))
corte = next(i for i, r in enumerate(censo) if "QUANTIDADE" in r["PROGRAMA"].upper())

programa = situacao = ""
por_programa = []
for r in censo[:corte]:
    p, s, n = limpo(r["PROGRAMA"]), limpo(r["SITUAÇÃO"]).upper(), limpo(r["NIVEL"]).upper()
    programa = p or programa
    if s and s not in ("MESTRADO", "DOUTORADO", "TOTAL"):
        situacao = s
    if n in ("MESTRADO", "DOUTORADO"):
        por_programa.append({"programa": programa, "situacao": situacao, "nivel": n, "masculino": numero(r["MASCULINO"]),
                             "feminino": numero(r["FEMININO"]), "total": numero(r["TOTAL"])})
gravar("propegi/censo_stricto_por_programa.csv", por_programa,
       "Censo de 22/01/2025. Células mescladas preenchidas; linhas de total removidas.")

unidade, por_unidade = "", []
for r in censo[corte + 1:]:
    unidade = limpo(r["PROGRAMA"]) or unidade
    nivel, qtd = limpo(r["SITUAÇÃO"]).upper(), numero(r["MASCULINO"])
    if unidade and nivel in ("MESTRADO", "DOUTORADO") and qtd:
        por_unidade.append({"unidade": unidade, "nivel": nivel, "alunos": qtd})
gravar("propegi/censo_stricto_por_unidade.csv", por_unidade, "Bloco 'Quantidade de alunos por unidade' do censo. O significado exato não está descrito na planilha.")
gravar("propegi/profletras_discentes.csv",
       [{"discente": limpo(r["Discente"]).title(), "unidade": limpo(r["Unidade"]).title()} for r in bruto
        if r["ABA_ORIGEM"] == "PROFLETRAS" and limpo(r["Discente"])], "Dados pessoais.")


def padrao(v, mapa):
    return mapa.get(limpo(v).lower(), limpo(v))


MODALIDADE = {"hibrido": "Híbrido", "híbrida": "Híbrido", "híbrido": "Híbrido", "à distância": "EAD"}
AREA = {"ciências social aplicadas": "Ciências Sociais Aplicadas"}
lato = []
for r in ler_csv(OLD / "lato_sensu_processado.csv"):
    d = {k: ("" if limpo(v).upper() == "EM BRANCO" else limpo(v)) for k, v in r.items() if k and k != "ABA_ORIGEM"}
    if not d.get("DENOMINAÇÃO"):
        continue
    d["MODALIDADE"] = padrao(d.get("MODALIDADE"), MODALIDADE)
    d["GRANDE ÁREA E ÁREA DE CONHECIMENTO"] = padrao(d.get("GRANDE ÁREA E ÁREA DE CONHECIMENTO"), AREA)
    d.pop("PASTA DO CURSO", None)
    d.pop("LINK DO CADASTRO e-MEC", None)
    lato.append(d)
gravar("propegi/lato_sensu_cursos.csv", lato,
       "Modalidade e área padronizadas; 'EM BRANCO' virou vazio; colunas com texto de link ('Clique aqui') removidas. Dados pessoais de coordenadores.")

gravar("propegi/pdse.csv", [{k: limpo(v) for k, v in r.items() if k} for r in ler_csv(OLD / "pdse_processado.csv")], "Dados pessoais.")

SEXO = {"m": "M", "masculino": "M", "f": "F", "feminino": "F"}
gcub = []
for r in ler_csv(OLD / "gcub_processado.csv"):
    g = lambda *c: next((limpo(r.get(x)) for x in c if limpo(r.get(x))), "")
    nivel = g("Nível") or (re.search(r"\((Mestrado|Doutorado)\)", g("PPG"), re.I) or [""] * 2)[1].title()
    gcub.append({"nome": g("Nome", "Discente").title(), "sexo": SEXO.get(g("Sexo").lower(), g("Sexo")), "ppg": g("PPG"), "nivel": nivel,
                 "pais_origem": g("Páis de origem", "País de origem"), "agencia_bolsa": g("Agência Bolsa"), "edital": g("ABA_ORIGEM"),
                 "homologacao": g("Homologação"), "email": g("e-mail")})
gravar("propegi/mobilidade_gcub_paec.csv", gcub, "Dois layouts unidos em uma tabela. Dados pessoais.")

produt = [{k: limpo(v) for k, v in r.items() if k} for r in ler_csv(OLD / "produtividade_processado.csv")]
produt = [r for r in produt if r.get("Docente") not in ("", "Docente")]
gravar("propegi/produtividade.csv", produt, "Linha de cabeçalho repetida removida. Dados pessoais.")

# ---------------------------------------------------------------- READMEs
ORIGEM = {
    "capes": ("CAPES: dados abertos filtrados pela UPE", "Origem: `../../01-capes-dados-abertos/` (https://dadosabertos.capes.gov.br). A coluna `arquivo_origem` diz de qual arquivo veio cada linha. Nomes de coluna mantidos como na fonte."),
    "sucupira": ("Sucupira: API filtrada pela UPE", "Origem: `../../02-sucupira-api/` (https://apigw-proxy.capes.gov.br/observatorio). `vinculo_upe`: `sede` (sigla da UPE) ou `rede` (a UPE participa e a sede é outra)."),
    "geocapes": ("Geocapes: totais anuais da UPE", "Origem: `../../03-geocapes/` (https://geocapes.capes.gov.br/geocapes/)."),
    "propegi": ("PROPEGI: dados do site antigo, limpos", "Origem: `../../04-propegi-site-antigo/csv-processados/` (repositório `PROPEGI-OB-UPE/dashboard-propegi`, commit `09c7d27`)."),
}


def celula(s):
    return str(s).replace("|", "/")


SETORES = {"pos-graduacao": "Pós-Graduação", "pesquisa": "Pesquisa"}
for setor, nome_setor in SETORES.items():
    subs = []
    for sub, (titulo, origem) in ORIGEM.items():
        itens = [(rel, n, nota) for rel, n, nota in LOG if rel.startswith(f"{setor}/{sub}/")]
        if not itens:
            continue
        subs.append(sub)
        txt = [f"# {titulo}", "", origem.replace("../../", "../../../"), "", "| Arquivo | Linhas | Observação |", "| --- | --- | --- |"]
        txt += [f"| `{rel.rsplit('/', 1)[1]}` | {n} | {celula(nota)} |" for rel, n, nota in itens]
        (saida / setor / sub / "README.md").write_text("\n".join(txt) + "\n", encoding="utf-8")
    extra = ("[`visualizacao-pos-graduacao.html`](visualizacao-pos-graduacao.html): gráficos e sugestões para o painel. Só totais, **sem dados pessoais**."
             if setor == "pos-graduacao" else
             "Por enquanto só as bolsas de produtividade. Iniciação científica, FACEPE e bolsas da UPE ainda não foram coletadas.")
    (saida / setor / "README.md").write_text("\n".join([f"# {nome_setor}", "", extra, "", "## Pastas", ""] + [f"- [{x}]({x}/README.md)" for x in subs]) + "\n", encoding="utf-8")

(saida / "README.md").write_text(f"""# filtro-upe

Só o que tem vínculo com a UPE, limpo. Gerado por `../scripts/filtrar_upe.py`; os originais não mudam.
CSV em UTF-8, separado por vírgula.

**Contém dados pessoais** (nomes, documentos mascarados, e-mails). Não publicar nem enviar para git.

## Critério de vínculo

- Sigla da instituição com `UPE` como parte inteira: `UPE` e `FESP/UPE` (a mantenedora). UPF e UEPB ficam de fora.
- Programas em rede em que a UPE participa (`vinculo_upe = rede`).
- Docentes de outras instituições que se titularam na UPE ficam em arquivo separado.

Nos programas em rede, o campo `SG_ENTIDADE_ENSINO_REDE` lista todas as instituições participantes: por isso aparecem outras siglas nas mesmas linhas.

## Setores

- [pos-graduacao](pos-graduacao/README.md): dados e a visualização em HTML. Rodar `../scripts/gerar_html.py` depois de `filtrar_upe.py`, que recria esta pasta.
- [pesquisa](pesquisa/README.md): para tratar quando o trabalho for nesse setor.

Ficaram em Pós-Graduação, por serem dos programas: produção e projetos da Sucupira, e o arquivo de bolsistas da CAPES (que inclui poucas bolsas de iniciação à extensão).

## Limpeza aplicada

- Codificação e separador unificados; espaços repetidos removidos.
- Linhas idênticas removidas; para cada ano vale a publicação mais nova.
- Números de custeio e bolsas com ponto decimal.
- Censo da PROPEGI sem a duplicata; modalidade e área do lato sensu padronizadas.

Não corrigido: nomes de programa escritos de formas diferentes entre as fontes, e alguns títulos de produção que já vêm da Sucupira com acentuação quebrada.
""", encoding="utf-8")
