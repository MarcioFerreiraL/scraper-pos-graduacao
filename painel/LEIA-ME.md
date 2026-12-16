# Painel da pós-graduação da UPE: dados para o dashboard

Gerado em 05/12/2026 por `scripts/gerar_painel.py` (JSONs) e `scripts/gerar_apresentacao.py` (HTML). **Só agregados: sem nomes nem identificadores de pessoas.** Para atualizar, rode os dois scripts nessa ordem (biblioteca padrão do Python).

| Arquivo | Conteúdo |
| --- | --- |
| `apresentacao.html` | Apresentação de arquivo único, dados embutidos, abre sem servidor |
| `anual.json` | `series[ano]`: pessoas por tipo de vínculo, discentes (situação, grau, ingressantes), docentes (categoria, regime, vínculo com a IES), egressos, programas, produção (por tipo), projetos, teses, comparativo CAPES/Geocapes, bolsas, custeio e dados da instituição |
| `programas.json` | `programas[]`: dados do programa (grau, modalidade, grande área, conceito) e `anos[ano]` com docentes, discentes, matriculados, titulados, ingressantes, egressos, produções, projetos e teses. Complemento da API aberta da Sucupira (`02-sucupira-api`): `cursos` (grau, conceito, créditos), `areas_concentracao`, `linhas_pesquisa`, `ano_inicio`, `regime_letivo`, `modalidade_ensino` e `disciplinas` por ano coletado (total, créditos, por tipo, grau e área). Sem contatos nem nomes de pessoas |
| `pessoas.json` | Distribuições agregadas: nacionalidade, grau/IES/área de titulação, egressos por ano, país de origem dos pós-docs, origem dos participantes externos |
| `qualidade.json` | Comparação com a CAPES por ano, ressalvas e fontes |

## Como ler
- Ano de coleta = `anoBase` do Observatório. **2025 está em aberto** (`fechado: false`): só tem vínculos de docentes, discentes e pós-doc.
- `vinculos.*` = pessoas distintas por tipo no ano. Uma pessoa pode estar em mais de um tipo, então `pessoas_distintas` não é a soma.
- Programas: chave `idPrograma`. Produção, projetos e teses casam pelo **nome** do programa (sem id).
- `externo_capes` traz os valores de referência da CAPES e do Geocapes (2021 a 2024).

## Cuidados
- Fonte dos perfis: coleta local no Observatório da Sucupira (pasta `06-perfis-upe`, que tem nomes e **não vai para git**). Esta pasta `painel` não tem dados pessoais, mas continua sob o `.gitignore` de `dados-pos-graduacao`.
- Conferência detalhada: `06-perfis-upe/conferencia.md`.

## bolsas.json (planilha de bolsas da PROPEGI)
Gerado por `scripts/bolsas_planilha.py` a partir da planilha "Acompanhamento de bolsas" (baixada como `.xlsx`; a planilha tem nomes e CPF e **não vai para o git**). Só agregados: `totais` (ativas e canceladas por nível), `por_fomento` (CAPES, FACEPE, CNPq, PFA, PIBPG-CNPq, PROEB etc., com as grafias agrupadas) e `por_programa` (nível, ativas, canceladas e bolsas por fomento). `qualidade` lista abas lidas, linhas sem fomento, grafias agrupadas e quantos CPFs aparecem repetidos. Não é atualizado pelo workflow do GitHub Actions (a planilha é privada): rode no computador e comite o arquivo.

## Campos públicos extras (scripts/gerar_painel_extras.py)
Tudo o que as fontes públicas trazem e o painel antigo descartava, **sem CPF, documento, nome de discente/docente/bolsista, data de nascimento, orientador, Lattes nem ORCID**.

| Arquivo | Conteúdo |
| --- | --- |
| `capes.json` | Todas as tabelas de `05-upe-totais` (`tabelas[nome] = {colunas, linhas}`) e `totais_upe` por ano. Discentes: faixa etária, nacionalidade, país, ano de matrícula, tempo até a titulação (faixas, média e mediana por programa). Docentes: categoria, regime, vínculo, faixa etária, nacionalidade, doutor, bolsa de produtividade, titulação (grau, área, IES, país, ano). Cursos, áreas e especialidades dos programas, concessão de bolsas e custeio com área e município, e **bolsistas da DPB** (quantidade e valor em reais por programa, nível, fonte e IES de origem; a UPE aparece como `FESP/UPE` em 2023 e 2024) |
| `geocapes.json` | Geocapes da UPE: discentes, docentes (permanentes, colaboradores, visitantes), programas por nível e bolsas por tipo |
| `programas_extra.json` | Por `idPrograma`: coordenador e contato institucional, endereço, cursos completos, áreas e linhas com início e fim, instituições e **lista de disciplinas por ano** |
| `pessoas_extra.json` | `por_ano`: carga horária, tempo na IES, admissões e saídas de docentes, atividades quantitativas, discentes por curso e orientação, duração de pós-doc, participações de externos, egressos por grau. `geral`: anos de atuação e quantos perfis têm Lattes, ORCID, Scopus (só a contagem) |
| `listas/AAAA.json` | Produções, projetos de pesquisa e teses/dissertações do ano com título, tipo, programa e data (produção também com o número de autores). Sem autores nem responsáveis |
| `bolsas.json` → `cronograma` | Da planilha da PROPEGI: início do curso e da bolsa por ano, término previsto por mês, duração prevista e quantas linhas têm observação (o texto não é guardado) |
| `programas.json` → `atos_normativos[].url/descricao` | Link da portaria no Diário Oficial e descrição do ato |

Limites: contagens de `capes.json` por programa não somam pessoas distintas (quem está em dois programas conta nos dois). `listas/2025.json` está vazio até a CAPES fechar o ano.


## Só gente da UPE
`pessoas.json`, `pessoas_extra.json` e `anual.json` contam só quem tem vínculo próprio com a UPE (docente, discente, egresso ou pós-doc, `idIes` 5133). Participantes externos, que são de outras instituições, não entram em nenhuma contagem, e `participantes_externos` e `participantes_externos_origem_por_ano` deixaram de ser gravados.

`pessoas.json` → `distribuicao_producoes_por_pessoa` conta só as produções registradas na UPE (siglas `UPE` e `FESP/UPE`). O perfil de cada pessoa traz também as produções de outras instituições, que não entram.
