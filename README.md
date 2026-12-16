# scraper-pos-graduacao

Reúne os dados da **pós-graduação da UPE** (instituição 5133 na Sucupira) para a PROPEGI: baixa os dados abertos da CAPES, a API da Sucupira e o Geocapes, coleta no **Observatório da Pós-Graduação** o perfil de todas as pessoas com vínculo com a UPE (2013 a 2025) e gera os agregados e uma apresentação em HTML para o dashboard.

Irmão do [scraper-dgp](../scraper-dgp), que faz o mesmo para os grupos de pesquisa do CNPq. Aqui ficam **só os scripts**: o dataset (com nomes, Lattes e ORCID) fica fora do git, em `dados/` ou onde `DADOS_POS` apontar.

## Etapas

| # | Script | O que faz | Precisa de |
|---|---|---|---|
| 1 | `scripts/baixar.py <dataset> [capes\|sucupira\|geocapes]` | Baixa CAPES Dados Abertos, API da Sucupira e Geocapes | só Python |
| 1b | `scripts/repetir_sucupira.py <dataset> 2021 2022` | Rebaixa projetos e produção de anos que falharam (erro 500) | só Python |
| 2 | `scripts/filtrar_upe.py <dataset>` | Cria `filtro-upe/` só com o que tem vínculo com a UPE | só Python |
| 3 | `scripts/agregar.py <dataset>` | Gera `05-upe-totais/` (totais sem nomes) | só Python |
| 4 | `scripts/gerar_html.py <dataset>` | Visualização HTML só com totais | só Python |
| 5 | `scripts/gerar_readmes.py <dataset>` | Escreve o README de cada pasta do dataset | só Python |
| 6 | `scripts/perfis_upe.py <modo>` | Coleta no Observatório (Playwright) | Playwright |
| 7 | `scripts/gerar_painel.py` | Gera `painel/*.json` (agregados para o dashboard) | só Python |
| 7b | `scripts/gerar_painel_extras.py` | Gera `painel/capes.json`, `geocapes.json`, `programas_extra.json`, `pessoas_extra.json` e `listas/AAAA.json` (campos públicos que antes se perdiam; sem CPF, nomes de pessoas nem Lattes) | só Python |
| 8 | `scripts/gerar_apresentacao.py` | Gera `painel/apresentacao.html` (arquivo único) | só Python |
| 9 | `scripts/bolsas_planilha.py [planilha.xlsx]` | Lê a planilha de acompanhamento de bolsas da PROPEGI e grava `painel/bolsas.json` (só agregados: bolsas por programa e órgão de fomento, ativas e canceladas) | só Python + a planilha baixada como `.xlsx` |

`scripts/worker.sh` relança o `detalhar` do passo 6 se ele travar (usado com 3 processos).

## Como rodar

```bash
export DADOS_POS=~/Repositorio/propegi/dados-pos-graduacao   # pasta do dataset (padrão: ./dados)
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/playwright install chromium

# passos 1 a 5: dados abertos (argumento = pasta do dataset)
python3 -I scripts/baixar.py "$DADOS_POS"

# passo 6: Observatório, na ordem
.venv/bin/python scripts/perfis_upe.py listar        # lista por ano x tipo de vínculo
.venv/bin/python scripts/perfis_upe.py consolidar    # uma linha por pessoa
.venv/bin/python scripts/perfis_upe.py detalhar      # perfil completo (horas; retoma de onde parou)
.venv/bin/python scripts/perfis_upe.py instituicao   # página da UPE por ano
.venv/bin/python scripts/perfis_upe.py instituicao_listas
.venv/bin/python scripts/perfis_upe.py facetas
.venv/bin/python scripts/perfis_upe.py completar     # refaz anos que faltaram nos perfis
.venv/bin/python scripts/perfis_upe.py conferir      # grava 06-perfis-upe/conferencia.md

# passos 7 e 8
python3 scripts/gerar_painel.py && python3 scripts/gerar_apresentacao.py

# passo 9: planilha de bolsas (baixe como .xlsx; fica em $DADOS_POS/07-bolsas/, fora do git)
python3 scripts/bolsas_planilha.py "$DADOS_POS/07-bolsas/planilha.xlsx"
```

Para o `detalhar` com 3 processos: `PYTHON=.venv/bin/python sh scripts/worker.sh 1` (e `2`, `3`). Para parar, crie `06-perfis-upe/parar`.

## Atualização automática (GitHub Actions)

O workflow [`.github/workflows/atualizar-painel.yml`](.github/workflows/atualizar-painel.yml) roda **todo dia 1, às 06:00 UTC**, e sob demanda (aba Actions, campo `anos`). Ele **não refaz a coleta inteira**: só os anos em aberto.

1. **listar**: descobre os anos-alvo (os com `fechado: false` em `painel/anual.json`, mais o ano seguinte se o site já tiver lista) e refaz a lista de pessoas desses anos.
2. **detalhar** (4 jobs em paralelo): lê só os vínculos dos anos-alvo de cada pessoa. Não guarda nome, Lattes nem ORCID.
3. **painel**: refaz a página e as listas da UPE dos anos-alvo, **confere** a lista do site contra os perfis lidos (se faltar gente, falha e não grava nada), recalcula só esses anos em `painel/*.json` e reaproveita os outros anos do que já está versionado, regera `painel/apresentacao.html` e grava no repositório.

**O que fica versionado (o "cache")**: `painel/` (agregados, sem nomes), `05-upe-totais/` e `03-geocapes/discentes_upe.json` (referências CAPES e Geocapes, agregadas). Os perfis não ficam em lugar nenhum: os artefatos entre os jobs guardam só ids e vínculos e expiram em 2 dias.

Limites e cuidados:
- `painel/pessoas.json` (nacionalidade, titulação etc. de **todas** as pessoas) só é refeito na coleta completa, local. A atualização mensal o mantém.
- Anos fechados podem ser revistos pela CAPES: **uma vez por ano** (depois que a CAPES fechar o ano, perto de dezembro) rode a coleta completa local e envie o `painel/` novo, ou chame o workflow com `anos` de vários anos (ex.: `2023,2024,2025`; leva mais horas).
- **Fontes abertas (trimestral)**: em janeiro, abril, julho e outubro (ou marcando `fontes` no disparo manual) um job `fontes` baixa a CAPES Dados Abertos (~1 GB, só em memória do runner), agrega com `agregar.py` e baixa o Geocapes e a API da Sucupira (programas, cursos, disciplinas e atos normativos). Só `05-upe-totais/` e `03-geocapes/discentes_upe.json` são commitados; a pasta da API segue como artefato para o `painel`. Se a CAPES tiver qualquer falha, o job falha, nada é gravado e o painel usa os agregados já versionados. O Geocapes fora do ar só mantém o arquivo anterior. `filtrar_upe.py` não entra: ele gera CSVs com nomes e não é necessário para os totais.
- Cada job tem limite de 6 h no GitHub; com 2.700 pessoas por ano em aberto, cada um dos 4 jobs deve levar bem menos (não medido no Actions).

Local, sem Actions: `python scripts/perfis_upe.py atualizar` (anos-alvo automáticos) ou `atualizar 2025`.

## Cuidados

- **Dados pessoais:** `06-perfis-upe/` tem nomes, Lattes e ORCID. Não vai para git nem para publicação; o que sai (`painel/`) é só agregado.
- **Sem forjar token:** o Observatório exige um token assinado; o script usa o navegador como usuário e lê as respostas da própria página. Pausa de 1,5 s por página.
- **Termos de uso do Observatório:** não foram lidos (pendência).
- **2025 está em aberto** no Observatório: só há vínculos, sem produção, projetos, teses nem egressos.
- O teto de ~10.000 itens da lista do site obriga a coleta por ano x tipo de vínculo.
- **Linha embaixo do nome no site** é a instituição de titulação, não o vínculo.
- A apresentação foi conferida contra CAPES e Geocapes: ver `06-perfis-upe/conferencia.md` no dataset.

## Origem

Scripts escritos em 30/11 e 03 a 05/12/2026 para o Observatório UPE (PROPEGI). Copiados de `~/Repositorio/propegi/dados-pos-graduacao/scripts/` sem alterar a lógica; só mudou como achar o dataset (`DADOS_POS`).
