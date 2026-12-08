# 2026-12-07 — Margem Complementar: UI, loader e migrations 159/160 (fase 1)

**Agente:** Claude Code (orquestração + subagentes `ui-dash`, `testing`, `dba`)
**Tipo:** feature
**Arquivos tocados:** `src/dashboard/pages/detalhes_cards.py`, `src/dashboard/tabs/em_analise.py`, `src/dashboard/tabs/analiticos.py`, `src/dashboard/ui/kpi_cards.py`, `src/dashboard/ui/kpi_cards_reforma.py`, `src/dashboard/loaders.py`, `tests/test_kpis_margem_complementar.py` (novo), `tests/test_loaders.py`, `database/migrations/159_digitacao_detalhe_margem_complementar.sql`, `database/migrations/160_margem_complementar_temporada.sql`, `docs/agents/business-rules.md`
**Commit(s):** — (não commitado)

## Objetivo

Continuação de [2026-12-07b](2026-12-07b-margem-complementar-kpis.md):
exibir a separação da Margem Complementar (MC) nas telas e preparar no
banco a digitação com flag MC (159) e a RPC da temporada para o bloco
"Aguardando maciça" (160, fase 2).

## O que foi feito

- Quadros por produto (Digitação do Último Dia, Análise por Produto,
  Cancelados por Produto) aplicam `separar_margem_complementar`.
- "dos quais MC" nos cards Em Análise e Cancelados (principais e de
  reserva), na aba Em Análise e nas páginas de detalhe — só com qtd MC > 0,
  com legenda em `st.caption` (`LEGENDA_MARGEM_COMPLEMENTAR`).
- Assertividade: colunas "Propostas MC" / "Redigitadas MC" só com MC no
  recorte (antes removidas, para não vazar nome cru das colunas novas).
- Loader da digitação mapeia `eh_margem_complementar` (False com a RPC
  antiga) — sem isso a flag da 159 nunca chegava ao frame.
- 34 testes de KPI + 3 de loader; mecanismos sabotados e revertidos.
- Migrations 159 e 160 **escritas, não aplicadas** (aplicação pelo
  usuário no SQL Editor; conferência por md5 LF no bloco de cada arquivo).

## Decisões não óbvias

- **Regra C com desempate** (usuário, 07/12): ordem `(data_cadastro,
  cancelado antes de vivo, contrato_id, id)`. O desempate só por
  `contrato_id` deixava de marcar 8 cancelados com proposta viva do mesmo
  dia de id menor — a viva os substituiu, então "cancelado antes de vivo".
  2027: 182 dos 413 cancelados marcados (era 200 com `>=` puro).
- **Seguro Prestamista fora da 160** (usuário): 36 linhas de 10/2025 que
  inflavam o funil e se auto-marcavam na Regra C com o contrato do dia.
- **Status `LIQUIDADA` à parte na 160** (usuário): o pipeline exclui
  `Liquidada`; zero hoje; o app deve falhar alto se aparecer.
- **Fechamento da temporada no Python**, não na RPC: a data de referência é
  o período do dashboard, e a regra fica testável sem migration.
- **`ANY(ARRAY(...))` em vez de JOIN na 160**: com JOIN o planner varria a
  faixa de datas inteira (13,8 mil buffers vs 1,7 mil).

## Pendências / follow-ups

- [x] Aplicar 159 e 160 no SQL Editor e conferir md5 (159: `65e15551…`;
      160: `1fbd7610…`; wrappers `b3ad48c5…` / `91f5e026…`). Aplicadas pelo
      usuário em 07/12/2026; md5, GRANTs, paridade diária (30 dias, 0
      divergentes) e contagens conferidos.
- [ ] Fase 2: loader + `kpis/margem_complementar.py` + bloco "Aguardando
      maciça" na aba Em Análise (regras D/E/F e fechamento em business-rules).
- [x] Bug pré-existente (não relacionado): ramo "sem pagos" de `app.py`
      (~l.429) chama `calcular_kpis_analise(df_analise, pd.DataFrame(), du)`
      — `KeyError` em `df["VALOR"]` com `df_analise` não vazio. Corrigido
      na chamada (frame vazio COM `VALOR`); a função continua falhando
      alto com frame de pagos sem a coluna (frame malformado no caminho
      normal). 2 testes em `TestCalcularKpisAnalise`.
- [x] `data-layer.md`: TTL de em análise/cancelados corrigido para o do
      código (15 min / 6 h); temporada MC fechada fica em 24 h (usuário).
- [ ] Opcional: tabela "Por Produto" da aba Em Análise não separa MC nem
      Portabilidade.

## Referências

- Docs: [business-rules.md § Margem Complementar (temporada)](../business-rules.md#margem-complementar-temporada)
