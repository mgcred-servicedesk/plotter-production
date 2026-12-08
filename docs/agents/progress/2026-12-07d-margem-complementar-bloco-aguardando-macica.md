# 2026-12-07 — Margem Complementar: bloco "Aguardando maciça" (fase 2, UI)

**Agente:** Claude Code (subagente `ui-dash`)
**Tipo:** feature
**Arquivos tocados:** `src/dashboard/tabs/em_analise.py`, `app.py`
**Commit(s):** — (não commitado)

## Objetivo

Renderizar no fim da aba Em Análise o bloco da temporada MC inteira,
consumindo `carregar_margem_complementar_temporada` e as funções puras de
`kpis/margem_complementar.py` (ver
[2026-12-07b](2026-12-07b-margem-complementar-kpis.md) e
[2026-12-07c](2026-12-07c-margem-complementar-ui-migrations.md)).

## O que foi feito

- `render_tab_em_analise(df_analise, df_sup, mes=None, ano=None)`: os dois
  chamadores do `app.py` passam `mes`/`ano`. Sem eles o bloco não aparece
  (compatível com chamadas antigas).
- `_render_bloco_margem_complementar(mes, ano, df_sup, hoje=None)` no fim
  da aba e também no ramo "Nenhum contrato em análise" (o bloco independe
  do pipeline de 30 dias). Ordem: cabeçalho + legenda → 5 métricas →
  Previsão (só temporada em curso) → Funil por safra → Comparativo →
  Por loja / Por consultor (`st.tabs`, precedente em `analiticos.py`).
- Carga e recorte dentro da aba, no padrão de `tabs/produtos.py`
  (`aplicar_rls` → `aplicar_filtros_ui` quando há filtro de sidebar).

## Decisões não óbvias

- **Tudo é calculado antes do primeiro número na tela**
  (`_calcular_bloco_mc`): um `ValueError` em qualquer etapa (LIQUIDADA no
  escopo atual, na anterior recortada ou na anterior da organização) troca
  o bloco inteiro por `st.error` + detalhe técnico, sem número parcial.
- **Falha de carga da temporada anterior não derruba a atual**: previsão e
  comparativo viram `st.error` cada um; cards, funil e quebras seguem.
  Falha da atual → `st.error` no lugar do bloco.
- **A anterior só é carregada se já fechou** (`temporada_fechada(Y−1,
  hoje)`); senão `comparativo_temporadas`/`prever_pagamentos` levantariam
  "anterior ainda tem ABERTO".
- **Filtros locais da aba (loja/região/status do pipeline) não se aplicam
  ao bloco**; os filtros granulares da sidebar sim (mesmo escopo do
  `df_analise_f`).
- **Supervisor no "Por Consultor"**: linha `"<nome> (Supervisor)"` depois
  dos consultores e antes do Total, via `normalizar_nome` contra o `df_sup`
  do período selecionado (point-in-time do mês, não da temporada). Total
  por consultor = total por loja = `totais_funil`.
- Faixas em R$ usam `formatar_moeda_compacta`; percentuais com vírgula
  (`formatar_decimal`), porque `formatar_percentual` usa ponto e a tabela
  usa vírgula.

## Verificação

- Smoke AppTest com frames sintéticos: em curso (admin e gerente), fechada
  (02/2026), sem MC, fora de temporada (06/2026), LIQUIDADA, erro de I/O
  da atual e da anterior, via aba cheia e vazia.
- Smoke real read-only (admin, `hoje` = 07/12/2026): 2026/27 → 1.421
  digitados, 1.008 abertos, 231 cancelados líquidos (182 redigitados),
  previsão 476–522 (R$ 872,5K–960,5K); 2025/26 (selecionando 02/2026) →
  2.736 digitados, 924 pagos (33,8%), 1.496 líquidos, 316 redigitados,
  309 cancelados no fechamento — batem com o retrato de business-rules.md.

## Follow-ups

- Sem teste automatizado de render do bloco (fora do escopo desta ST;
  testes em paralelo pelo subagente `testing`).
