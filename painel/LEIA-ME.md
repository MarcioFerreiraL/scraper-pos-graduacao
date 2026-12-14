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
