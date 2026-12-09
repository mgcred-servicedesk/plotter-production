# 2026-12-09 — Contratos pagos numa RPC só (performance da Campanha)

**Agente:** Claude Code
**Tipo:** refactor (performance)
**Arquivos tocados:** `database/migrations/163_obter_contratos_pagos_json.sql`, `src/dashboard/loaders.py`, `tests/test_loaders_cobranca_consignavel.py`, `tests/test_loaders_modalidade.py`, `docs/agents/data-layer.md`
**Commit(s):** —

## Objetivo

A página da Campanha Semestral levava ~55-70 s com cache frio. O usuário
escolheu atacar a causa (opção 1 de 3): uma RPC `_json` por mês.

## O que foi feito

- Diagnóstico (09/12): 6 meses consolidados em série; em cada mês
  ~9 s eram a busca de pagos, keyset de `v_contratos_dashboard` em 7
  páginas de 1000. Cada página reexecuta os joins da view (~0,6 s de
  banco); o mês inteiro numa consulta custa ~0,9-1,2 s. Pontuação,
  metas, supervisores e o cálculo da campanha somam < 1,5 s.
- Migration 163: `obter_contratos_pagos_json(p_mes, p_ano)`, wrapper
  sobre a view com as colunas de `_COLS_CONTRATOS_PAGOS`.
- `_fetch_contratos_pagos` faz uma chamada via `_executar_rpc` (retry
  57014 incluso). Atinge também o mês corrente do dashboard de vendas.

## Decisões não óbvias

- **Wrapper sobre a view, não cópia dela** — a regra de "pago", a
  região point-in-time e a modalidade seguem num lugar só.
- **Colunas explícitas + recusa** — `v.*` custaria 7,3 MB/mês contra
  5,3 MB. Para a lista do SQL não divergir em silêncio da Python, o
  loader levanta `RespostaContratosPagosIncompleta` se faltar coluna, e
  um teste lê a última migration que define a função e exige todas as
  colunas (pega a divergência antes do deploy).
- **EXECUTE só para service_role** — mais estreito que a 057; o
  dashboard usa service_role.
- **Descartados:** paralelizar os 6 meses (Nano com pouca CPU, risco de
  timeout; fica como complemento se ainda faltar) e TTL maior/refresh em
  segundo plano (dado mais velho — recusado pelo usuário antes).
- **Cobrança Consignável segue no keyset** — recorte pequeno com filtro
  próprio, fora do escopo.

## Pendências / follow-ups

- [x] 163 aplicada pelo usuário no SQL Editor (09/12).
- [x] Conferido por SELECT: md5 do corpo `2e6783b4dd81dc033196d2289930b12d`
      (LF), EXECUTE só service_role, mês inexistente → `[]`, contagem
      RPC = view em jul-dez/2026.
- [x] Paridade keyset × RPC (linhas cruas e DataFrame final) idêntica nos
      6 meses. Busca de pagos: 94 s → 19 s somados; Campanha com cache
      frio, ponta a ponta do loader: ~27 s (antes ~55-70 s).
- [ ] Deploy do app e medir o tempo frio da Campanha em produção.
- [ ] Se ainda pesar: paralelizar os meses (opção 2) por cima da RPC.
