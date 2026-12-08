# 2026-12-08 — Reconquista: Efetivadas pelo Extrator de Reconquistas (≥ 11/2026)

**Agente:** Claude Code
**Tipo:** feature
**Arquivos tocados:** `database/migrations/162_reconquista_extrator.sql`, `src/dashboard/kpis/reconquista.py`, `src/dashboard/loaders.py`, `src/dashboard/ui/kpi_cards_reforma.py`, `src/dashboard/tabs/analiticos.py`, `tests/test_reconquista_extrator.py`, `docs/agents/business-rules.md`, `docs/agents/data-layer.md`; no angry-man: `src/services/import-reconquista-extrator.ts`, registry/App/FileUpload, `reconquista-rpc`
**Commit(s):** angry-man `415fa54`, `456014c` (1.7.0; também `7a193c1`..`ff1e2a4`, separação do 1.6.0 que estava sem commit). Numeros_venda: — (não commitado)

## Objetivo

Decisão do usuário: a partir de 11/2026 as Efetivadas da Reconquista
saem do "Extrator - Reconquistas" do banco (elegíveis, por "Mês da
reconquista"). A liga segue importada, mas deixa de ser o KPI principal.

## O que foi feito

- Migration 162 (aplicada pelo usuário no SQL Editor; md5 do corpo
  `462c5480e13f6090e510bbfbd672874e` conferido, privilégios
  false/false/true, sem grants anon/authenticated, RLS ligado).
- angry-man 1.7.0: card com dois arquivos (extrator + Extrator Geral);
  matrícula → ADE em memória, só a ADE sai. Edge Function
  `reconquista-rpc` v15 publicada pelo MCP (verify_jwt=false mantido;
  smoke: OPTIONS 200, POST sem token 401).
- Dashboard: `extrator_status`, `totais["efetivadas"]` pelo extrator,
  `liga_efetivadas` como linha secundaria, acelerador por consultor pelo
  extrator, sub-aba "Reconquistas".

## Decisões não óbvias

- **ADE via Extrator Geral, não hash da matrícula.** O usuário escolheu
  primeiro HMAC na Edge Function; trocou quando o Geral cobriu 261/261
  com ADE única. Ganha cruzamento com liga/promessa/carteira e dispensa
  segredo e mudança de lógica na Edge Function.
- **Geral do mesmo mês é obrigatório.** A ADE de um cliente pode mudar
  entre meses; misturar meses daria tradução errada.
- **Liga ausente não bloqueia mais o acelerador ≥ 11/2026**; extrator
  ausente bloqueia, e a liga nunca entra no lugar dele.
- **6 reconquistas de 11/2026 já contadas na liga de 09/2026:** contam
  nos dois meses, sem badge (decisão do usuário).
- **Nível de atribuição só informativo** (decisão do usuário).
- **Badges de Promessa/Carteira seguem pela liga.**
- O ensaio da 162 pelo MCP (transação com rollback) e o
  `apply_migration` voltaram `declined` pela confirmação do conector;
  o usuário aplicou no SQL Editor (por isso a 162 não aparece em
  `list_migrations`).

## Pendências / follow-ups

- [ ] Importar 11/2026 pelo angry-man 1.7.0 (esperado: 261 linhas, 260
  elegíveis) e conferir o card.
- [ ] Distribuir o angry-man 1.7.0 (build/instalador, deploy web) e
  fazer push dos commits.
- [ ] Pedir ao BI o `co_adesao` direto no Extrator de Reconquistas, para
  dispensar o Geral.
- [ ] Fase 2 (sugerida pelo usuário): o Extrator Geral como base
  analítica (funil, oportunidades, eficiência). Avaliar volume (~40 mil
  linhas/mês no Nano), lista fechada de colunas e sobreposição com a
  Carteira Elegível.
- [ ] Revisão anterior, ainda aberta: status `RECONQUISTA` na Promessa
  Diária fica fora das colunas "FDR e Promessa"/"Só Promessa" da quebra
  (11/2026: 13 linhas).

## Referências

- Docs: [business-rules.md § Extrator de Reconquistas](../business-rules.md#extrator-de-reconquistas--efetivadas-a-partir-de-112026)
- angry-man: `docs/importacao.md` § *Reconquista — Extrator de Reconquistas*
