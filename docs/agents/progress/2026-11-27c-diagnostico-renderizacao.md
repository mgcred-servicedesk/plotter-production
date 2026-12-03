# 2026-11-27 — Diagnóstico da renderização do dashboard (medido)

**Agente:** Claude Code
**Tipo:** research
**Arquivos tocados:** apenas esta entrada de progresso
**Commit(s):** —

## Objetivo

O usuário pediu uma checagem da renderização para identificar o que
otimizar. Nenhum código foi alterado.

## O que foi feito

- O app foi executado headless (`AppTest`), com o login injetado em
  `session_state` e `app.py` rodando dentro de um wrapper com `cProfile`.
  - Cenários: admin em todas as abas, a view de Pontuação e supervisor
    com escopo de uma loja.
  - Período 11/2026 (mês aberto), um processo por perfil.
  - Também foram medidos o tamanho do proto de cada elemento (proxy do
    payload) e o tempo sem profiler (o `cProfile` infla o pandas ~2×).
- **Interação com cache quente** (mudar de aba, mexer num filtro). É o
  tempo de Python no servidor, sem o navegador:

  | Perfil | Vendas/Produtos | Outras abas | Pontuação |
  |---|---|---|---|
  | admin (escopo total) | 1,9–2,2 s | 1,2–1,9 s | 0,17 s |
  | supervisor (1 loja) | 0,6 s | — | — |

- **Onde vai o tempo do admin** (perfil com cProfile, Vendas):
  - `render_prioridades_acao` responde por 42–70% de toda reexecução, em
    **qualquer aba**, porque roda no bloco fixo acima das abas.
    - Quase tudo é `calcular_prioridades_loja`: um laço por loja com
      máscara booleana sobre o frame inteiro, outra máscara por grupo
      MIX sobre a loja e outra sobre `df_metas_produto`.
    - Mais um `excluir_supervisores` por loja: 42 chamadas por rerun,
      cada uma normalizando nome linha a linha.
  - Aba Produtos (default de todos): `_render_produto_regional` ×6,
    ~25% do rerun.
  - `carregar_reconquista` (pós-cache: promessas, acelerador por
    consultor) e as quebras do Prestamista: ~0,1 s cada por rerun.
  - **Não pesam:** leitura do `st.cache_data` (29 hits, 34 ms) e
    `inspect.stack()` do `sac` (~2 ms por componente).
- **Para quem vale:** dos 60 usuários ativos, 48 são supervisores, com
  escopo de loja e 0,6 s por interação. O custo de ~2 s recai sobre
  admin + gestor + gerente_comercial (12 usuários).
  - Para supervisor e consultor, `calcular_prioridades_loja` e
    `calcular_prioridades_regiao` são calculadas e não exibidas. Hoje é
    barato (36 ms com uma loja).
- **Carga fria do período:** 42 s, 51 s e 74 s nas três medições, com
  59 requisições HTTP em série.
  - Pagos do mês: 7 páginas keyset de ~755 KB, ~1 s cada, 9 s no total.
  - **`obter_cancelados_classificados_json`: 4,0 s e 9,4 s** em duas
    chamadas isoladas seguidas (2,4 MB, 2.916 linhas). A 149 registrou
    ~190 ms aquecido ontem.
  - `categorias_produto` (5 KB) levou 3,25 s numa chamada: sinal de CPU
    disputada no Nano.
  - Meses de comparação da aba Produtos (anterior + YoY): 18 s. São
    "lazy", mas Produtos é a aba default, então entram na primeira carga.
  - Reconquista: 13 s frios.
- **Botão "Atualizar Dados"** (todos os perfis): `st.cache_data.clear()`
  é global. Derruba os caches de todos os usuários, inclusive os
  históricos de 24 h, e a próxima tela de cada um paga a carga fria
  acima.
- **Navegador** (só por inspeção, sem Chromium disponível):
  - Cada `sac.*` é um iframe que executa o bundle de 2,4 MB do
    componente: de 2 a 7 por tela, mais 2 `st.iframe` fixos (tema e
    carrossel MIX).
  - O JS de tema instala um `MutationObserver` em `body` com
    `subtree: true` e reinjeta estilo em todos os iframes a cada iframe
    novo.
  - O bloco fixo manda ~200 KB de markdown/HTML por tela: CSS de 60 KB e
    cards de prioridades de 45, 30, 12 e 7,6 KB.
  - Blocos ≥ 10 KB inalterados vão por referência de hash
    (`global.minCachedMessageSize`), então a rede não é o gargalo. O DOM
    continua pesado.

## Decisões não óbvias

- **O gargalo de interação é CPU pandas no servidor, não rede nem
  cache.** O Streamlit reexecuta o script inteiro a cada clique, e o
  bloco de prioridades roda antes do despacho da aba, então nenhuma aba
  escapa dele.
- **`_perf_view_label`**: no `AppTest` o `sac.segmented` devolve o
  default, então a view de Pontuação só foi alcançada com um patch do
  `sac.segmented` no wrapper do harness.
- **Provável código morto:** `aplicar_tema` usa
  `st.markdown("<script>…")` para setar `html[data-theme]`, e script em
  `st.markdown` não executa. A única regra que depende disso é
  `html[data-theme="dark"] .mg-badge-gestor`. Precisa ser confirmado no
  navegador.

## Pendências / follow-ups

- [ ] Decisão do usuário sobre o que otimizar (lista priorizada na
      conversa de 27/11).
- [ ] Cancelados 4–9 s contra ~190 ms ontem: conferir
      `pg_stat_statements` (follow-up já aberto na
      [2026-11-26b](2026-11-26b-performance-cancelados-materialized.md)).
- [ ] Medição no navegador (Playwright) exige baixar o Chromium (~117 MB).
      Não feito, porque instalar depende de OK.

## Patterns criados ou atualizados

Nenhum. Candidato: "perfilar reexecução do Streamlit com `AppTest` +
`cProfile` num wrapper" (harness no scratchpad da sessão).

## Referências

- [patterns/validar-refactor-de-ui-com-apptest.md](../patterns/validar-refactor-de-ui-com-apptest.md)
- [ui-components.md](../ui-components.md), [data-layer.md](../data-layer.md)

## Status dos follow-ups (2026-12-02)

> Seção anexada ao fim (append-only). Detalhes em
> [2026-12-02](2026-12-02-rerun-prioridades-e-refresh-admin.md).

- **Decisão do usuário:** itens 1 e 2 (prioridades e
  `excluir_supervisores`) e o botão "Atualizar Dados" só para admin, com
  limpeza seletiva. Feitos.
- **Cancelados:** no banco, cerca de 205 ms. O excedente está entre o
  PostgREST e o cliente (Nano + região). Sem regressão da 149.
- **Medição no navegador:** feita, com o Chromium baixado.
- **`aplicar_tema` / `data-theme`:** segue pendente.
