#!/usr/bin/env python3
"""Escreve o README.md de cada pasta do dataset a partir dos arquivos e de _origem.json.

Uso: python3 -I scripts/gerar_readmes.py <pasta-do-dataset>
"""
import json
import sys
from pathlib import Path

base = Path(sys.argv[1]).resolve()
PESSOAL = "**Contém dados pessoais.** Não publicar, não enviar para git, não repassar. Use `05-upe-totais/` em painéis e apresentações."
CAPES_DA = "Portal de Dados Abertos da CAPES (https://dadosabertos.capes.gov.br), baixado por `scripts/baixar.py`. CSVs ora em UTF-8, ora em Latin-1, em geral separados por `;` (conferir o arquivo). Cobrem o Brasil inteiro: filtre a UPE por `SG_ENTIDADE_ENSINO` ou `SG_IES_CAPES`."
SITE = "Repositório `PROPEGI-OB-UPE/dashboard-propegi` (site antigo em Streamlit), commit `09c7d27` de 02/06/2026, clonado em `sites-antigos/dashboard-propegi`. É de terceiros."

# pasta -> (título, texto de origem, aviso, descrição fixa por arquivo)
PASTAS = {
    "01-capes-dados-abertos": ("CAPES: dados abertos", CAPES_DA, "", {}),
    "01-capes-dados-abertos/discentes": ("Discentes da pós-graduação stricto sensu, 2021 a 2024", CAPES_DA, PESSOAL + " Há nome e documento de cada discente. Não há campo de sexo ou gênero.", {}),
    "01-capes-dados-abertos/docentes": ("Docentes da pós-graduação stricto sensu, 2021 a 2024", CAPES_DA, PESSOAL + " Há nome e documento. Uma linha é um vínculo docente-programa, não uma pessoa.", {}),
    "01-capes-dados-abertos/programas": ("Programas stricto sensu, 2021 a 2024", CAPES_DA, "", {}),
    "01-capes-dados-abertos/cursos": ("Cursos stricto sensu, 2021 a 2024", CAPES_DA, "", {}),
    "01-capes-dados-abertos/bolsas-concessao": ("Concessão de bolsas por instituição e programa, 2022 a 2025", CAPES_DA, "", {}),
    "01-capes-dados-abertos/custeio-proap": ("Custeio e capital PROAP/PROEX, 2022 a 2025", CAPES_DA + " **Os números vêm em três formatos diferentes** conforme o arquivo (`55,616.00`, `50056`, `50.858,00`).", "", {}),
    "01-capes-dados-abertos/bolsistas-dpb": ("Bolsistas da Diretoria de Programas e Bolsas no País, 2022 a 2025", CAPES_DA, PESSOAL + " Há nome e documento dos bolsistas.", {}),
    "01-capes-dados-abertos/planos": ("Plano de Dados Abertos da CAPES", "Baixado de https://www.gov.br/capes/pt-br/acesso-a-informacao/dados-abertos em 30/11/2026.", "",
                                      {"pda-capes-2025-2027.pdf": "Plano 2025-2027: cronograma de publicação e dicionário das variáveis"}),
    "02-sucupira-api": ("Plataforma Sucupira: API pública", "API sem login (https://apigw-proxy.capes.gov.br/observatorio/documentacao). UPE = instituição 5133. `online` é a situação atual; `observatorio` é por ano. Interface sem termos de uso publicados na documentação lida.", "", {}),
    "02-sucupira-api/instituicao": ("Cadastro da UPE", "`/data/{online|observatorio}/ies/5133`.", PESSOAL + " Há contato de dirigente.", {}),
    "02-sucupira-api/programas": ("Programas da UPE: atuais e por ano (2013 a 2025)", "`/data/online/ppg` e `/data/observatorio/ppg`. Inclui programas em rede com sede em outra instituição.", "", {}),
    "02-sucupira-api/programas-detalhe": ("Detalhe de cada programa atual", "`/data/online/ppg/{id}`: cursos, áreas, linhas de pesquisa. O nome do arquivo é o `idPrograma` (programa na coluna Observação).", PESSOAL + " Há nome do coordenador, e-mail e telefone.", {}),
    "02-sucupira-api/disciplinas": ("Disciplinas por programa, 2024", "`/data/observatorio/disciplina`.", "", {}),
    "02-sucupira-api/projetos": ("Projetos de pesquisa da UPE", "`/data/observatorio/projeto_pesquisa` filtrado pela instituição, sem filtro de ano.", PESSOAL + " Há nome do responsável.", {}),
    "02-sucupira-api/producao": ("Produção intelectual da UPE, 2021 a 2024", "`/data/observatorio/producao`, paginado.", PESSOAL + " Há nomes de autores.", {}),
    "03-geocapes": ("Geocapes: totais anuais por instituição", "Interface JSON usada pela própria página https://geocapes.capes.gov.br/geocapes/ (sem documentação: pode mudar). `*_upe.json` só a UPE; `*_todas_ies.json` todas as instituições. Sem nomes de pessoas.", "", {}),
    "04-propegi-site-antigo": ("Dados da PROPEGI no site antigo", SITE, PESSOAL, {}),
    "04-propegi-site-antigo/planilhas-originais": ("Planilhas originais (`dados/Pós/`)", SITE + " As de censo stricto sensu e lato sensu têm versão no Google Sheets da conta `propegi.observatorio@upe.br` (links abaixo, só para contas UPE), sem edição desde 22/04/2026:\n\n- https://docs.google.com/spreadsheets/d/1dNUdspFeRn001aVGb2kg8ws0KK-Tq0S9ftx-5VvKn20/edit\n- https://docs.google.com/spreadsheets/d/1_2UPjlAP4Q1FTMv2x_5KKPi8XKT6xWYP6w-yG9fVRYo/edit", PESSOAL, {
        "Censo Pós-graduação stricto sensu UPE 22.01.2025.xlsx": "Censo stricto sensu; abas Censo 2025 e PROFLETRAS (lista nominal)",
        "Censo Pós-graduação stricto sensu UPE 27.01.2026.xlsx": "Mesmo conteúdo do censo de 2025 (conferido linha a linha)",
        "LISTA DE CURSOS LATO SENSU ÁREA DO CONHECIMENTO.xlsx": "Cursos lato sensu, com coordenadores e valores",
        "Discentes PDSE UPE.xlsx": "Bolsistas de doutorado sanduíche (PDSE). Origem anterior ao repositório não encontrada",
        "Lista Discentes GCUB UPE.xlsx": "Discentes de mobilidade GCUB/PAEC. Origem anterior ao repositório não encontrada",
    }),
    "04-propegi-site-antigo/planilhas-copias-archive": ("Cópias antigas (`dados/dados com etl/data/archive/`)", SITE + " São **diferentes, byte a byte,** das de `planilhas-originais`; o conteúdo não foi comparado.", PESSOAL, {}),
    "04-propegi-site-antigo/csv-processados": ("CSVs lidos pela tela antiga (`data/processed/pos-graduacao/`)", SITE + " Nenhum script do repositório gera estes arquivos. A tela de Pós-Graduação lê só stricto e lato.", PESSOAL, {
        "stricto_sensu_processado.csv": "Censo 2025 **duplicado** (340 linhas em duas metades iguais) + PROFLETRAS. Não somar sem remover a duplicata",
        "lato_sensu_processado.csv": "220 cursos lato sensu, 46 colunas",
        "pdse_processado.csv": "44 bolsistas PDSE; a tela de Pós não lê",
        "gcub_processado.csv": "Mobilidade GCUB/PAEC, dois layouts empilhados; a tela de Pós não lê",
        "produtividade_processado.csv": "Bolsistas de produtividade (usado pela tela de Pesquisa)",
    }),
    "04-propegi-site-antigo/csv-etl": ("Saída do ETL (`dados/dados com etl/data/processed/pos_graduacao/`)", SITE + " Gerados por `etl/pos_graduacao/*.py` a partir das planilhas do Google. A tela não os usa.", PESSOAL, {
        "censo_stricto_sensu.csv": "Censo stricto (só a primeira aba)",
        "lato_sensu.csv": "Lato sensu, 60 colunas, com matrículas de 2025 e turmas por semestre",
    }),
    "05-upe-totais": ("Totais da UPE, sem dados pessoais", "Gerados por `scripts/agregar.py` a partir de `01-capes-dados-abertos`. UTF-8, separados por vírgula. Conferidos com o Geocapes de 2021 a 2024.", "Filtro: instituição = UPE. Programas em rede com sede em outra instituição podem não aparecer em `programas.csv`.", {
        "discentes_por_programa.csv": "Discentes por ano, programa, grau e situação; coluna de ingressantes",
        "docentes_por_programa.csv": "Vínculos de docentes por ano, programa e categoria",
        "docentes_pessoas_por_ano.csv": "Docentes únicos por ano",
        "programas.csv": "Programas com sede na UPE: grau, nota, situação, município",
        "bolsas_por_programa.csv": "Bolsas concedidas por ano, programa e nível; 2022 a 2025, iguais ao Geocapes",
        "custeio_por_programa.csv": "Valores concedidos de custeio e capital, em reais",
    }),
    "scripts": ("Scripts", "Escritos para este dataset em 30/11/2026. Só biblioteca padrão do Python.", "", {
        "baixar.py": "Baixa CAPES, Sucupira e Geocapes", "agregar.py": "Gera 05-upe-totais",
        "gerar_readmes.py": "Gera os README.md", "baixar.log": "Registro do download principal",
        "filtrar_upe.py": "Gera filtro-upe", "gerar_html.py": "Gera a visualização em HTML", "modelo.html": "Modelo da visualização", "repetir_sucupira.py": "Rebaixa projetos e produção dos anos informados", "repetir.log": "Resultado da repetição",
    }),
}


def tamanho(n):
    return f"{n/1e6:.1f} MB" if n >= 1e6 else f"{max(1, round(n/1e3))} KB"


def celula(s):
    return str(s or "").replace("|", "/").replace("\n", " ")


for rel, (titulo, origem, aviso, notas) in PASTAS.items():
    pasta = base / rel
    if not pasta.is_dir():
        continue
    o = pasta / "_origem.json"
    info = json.loads(o.read_text(encoding="utf-8")) if o.exists() else {}
    conj = pasta / "_conjunto.json"
    txt = [f"# {titulo}", "", "## Origem", "", origem, ""]
    if conj.exists():
        c = json.loads(conj.read_text(encoding="utf-8"))
        txt += [f"- Conjunto: [{c['titulo']}]({c['pagina']})", f"- Licença: {c.get('licenca') or 'não informada'}",
                f"- Atualizado na fonte: {str(c.get('atualizado'))[:10]}", ""]
    if aviso:
        txt += ["## Atenção", "", aviso, ""]
    arquivos = sorted(p for p in pasta.iterdir() if p.is_file() and p.name not in ("README.md", "_origem.json", "_conjunto.json"))
    if arquivos:
        txt += ["## Arquivos", "", "| Arquivo | Tamanho | Observação | Endereço de origem |", "| --- | --- | --- | --- |"]
        for a in arquivos:
            i = info.get(a.name, {})
            obs = notas.get(a.name) or i.get("nota") or i.get("titulo") or ""
            if "registros" in i:
                obs = f"{obs} ({i['registros']} registros)".strip()
            url = f"<{i['url']}>" if i.get("url", "").startswith("http") and " " not in i["url"] else celula(i.get("url", ""))
            txt.append(f"| `{a.name}` | {tamanho(a.stat().st_size)} | {celula(obs)} | {url} |")
        txt.append("")
        datas = sorted({i.get("baixado_em") for i in info.values() if i.get("baixado_em")})
        if datas:
            txt += [f"Baixado em: {', '.join(datas)}. O `_origem.json` guarda a URL, a data e, nos arquivos da CAPES, o SHA-256.", ""]
    subs = sorted(p for p in pasta.iterdir() if p.is_dir() and p.name != "__pycache__")
    if subs:
        txt += ["## Subpastas", ""] + [f"- [`{s.name}/`]({s.name}/README.md)" for s in subs] + [""]
    (pasta / "README.md").write_text("\n".join(txt), encoding="utf-8")
    print("README", rel)

total = sum(p.stat().st_size for p in base.rglob("*") if p.is_file())
(base / "README.md").write_text(f"""# Dataset da pós-graduação da UPE

Reunido em 30/11/2026 para o painel do Observatório (PROPEGI). Tamanho: {tamanho(total)}.

| Pasta | O que tem | Dados pessoais |
| --- | --- | --- |
| [01-capes-dados-abertos](01-capes-dados-abertos/README.md) | Discentes, docentes, programas, cursos, bolsas e custeio (Brasil inteiro) | **Sim** |
| [02-sucupira-api](02-sucupira-api/README.md) | Programas, cursos, disciplinas, projetos e produção da UPE | **Sim** |
| [03-geocapes](03-geocapes/README.md) | Totais anuais por instituição | Não |
| [04-propegi-site-antigo](04-propegi-site-antigo/README.md) | Planilhas e CSVs da PROPEGI | **Sim** |
| [05-upe-totais](05-upe-totais/README.md) | Totais da UPE prontos para painel | Não |
| [filtro-upe](filtro-upe/README.md) | Só o que tem vínculo com a UPE, limpo (gerado por `scripts/filtrar_upe.py`) | **Sim** |
| [scripts](scripts/README.md) | Download, totais e READMEs | Não |

## Cuidados

- **Não coloque esta pasta em git nem em nuvem pública.** As pastas 01, 02 e 04 têm nomes, documentos e contatos (LGPD).
- O que falta: **gênero** (só nas planilhas da PROPEGI), discentes de **2025 em diante** e fonte externa de **lato sensu**.
- **Sucupira incompleta:** projetos de pesquisa e produção de **2021 e 2022** têm páginas faltando (a API devolveu erro 500 em 7 páginas de 50 registros). Produção de 2023 e 2024 veio até o fim.
- O censo da PROPEGI não bate com a CAPES (1.883 matriculados em jan/2025 contra 1.455 em 2024). Causa não conhecida.

## O que existe e **não** foi baixado

- Conjuntos da CAPES de 1987 a 2020 (discentes, docentes, programas, produção, teses).
- Conjuntos de produção, projetos, teses, financiadores e membros de projetos de 2021 a 2024 (a produção da UPE veio pela API da Sucupira).
- Conjuntos da CAPES sobre educação básica, UAB, cooperação internacional, orçamento e servidores.
- Cadastro e-MEC de especializações (não consultado).

## Como atualizar

```bash
python3 -I scripts/baixar.py . geocapes capes sucupira
python3 -I scripts/agregar.py .
python3 -I scripts/filtrar_upe.py .
python3 -I scripts/gerar_html.py .
python3 -I scripts/gerar_readmes.py .
```

Se a Sucupira falhar em projetos ou produção: `python3 scripts/repetir_sucupira.py . 2021 2022`.
""", encoding="utf-8")
print("README raiz")
