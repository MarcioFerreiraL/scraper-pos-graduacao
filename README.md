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
| 8 | `scripts/gerar_apresentacao.py` | Gera `painel/apresentacao.html` (arquivo único) | só Python |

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
```

Para o `detalhar` com 3 processos: `PYTHON=.venv/bin/python sh scripts/worker.sh 1` (e `2`, `3`). Para parar, crie `06-perfis-upe/parar`.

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
