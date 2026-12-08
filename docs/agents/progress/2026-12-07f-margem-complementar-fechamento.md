# 2026-12-07 — Margem Complementar: duplicidade, testes de tela e fechamento

**Agente:** Claude Code (orquestração + subagentes `biz-rules`, `ui-dash`, `testing`)
**Tipo:** feature
**Arquivos tocados:** `database/migrations/161_margem_complementar_duplicidade.sql`, `src/dashboard/loaders.py`, `src/dashboard/kpis/margem_complementar.py`, `app.py`, `tests/conftest.py`, `tests/test_kpis_margem_complementar_duplicidade.py`, `tests/test_pages_margem_complementar.py`, `tests/test_loaders_margem_complementar_temporada.py`, `tests/test_kpis_margem_complementar_temporada.py`
**Commit(s):** — (não commitado)

## Objetivo

Fechar a série de 07/12 ([b](2026-12-07b-margem-complementar-kpis.md),
[c](2026-12-07c-margem-complementar-ui-migrations.md),
[d](2026-12-07d-margem-complementar-bloco-aguardando-macica.md),
[e](2026-12-07e-margem-complementar-pagina-acompanhamento.md)): duplicidade
de cliente entre consultores/lojas, entrada da página no ramo sem dado e
testes de render.

## O que foi feito

- Migration 161 aplicada pelo usuário e conferida (md5 `b3fc88a9…`,
  wrapper `91f5e026…`, GRANTs, 57/22/20/10, 19 chaves sem nome).
- Loader mapeia as 4 colunas da 161 e **levanta** se a RPC vier sem elas;
  `cache_version` 1 → 2.
- Ramo "Nenhum dado encontrado" de `app.py` chama
  `render_resumo_margem_complementar()` (resumo + botão da página).
- Helpers de teste MC movidos para `tests/conftest.py` (`linhas_mc`,
  `fechar_mc`, `MC_HOJE`, `MC_Y_ATUAL`) — sem import entre arquivos de teste.
- 80 testes de render (AppTest) da página/resumo/roteamento; suíte 2478.

## Decisões não óbvias

- **Posição na fila só em disputa ativa (decisão A, usuário).** 2025/26
  mostrou 52 pagas "fora da vez": 34 do mesmo consultor (provável
  multi-benefício — sem CPF/benefício na base), 13 atrás de aberto zumbi.
  Entre consultores/lojas distintos a regra do banco se confirma (89
  clientes: 49 nenhum pago, 32 um, 6 por 2 consultores/lojas).
- **`chave_cliente` opaca** (dense_rank sobre md5 do nome) só para contar
  clientes no recorte do perfil; nunca exibida; muda a cada chamada.
- **Memória de agentes:** o usuário pediu para apagar as notas; apagadas
  só as 3 criadas nesta sessão (MC) + linhas de índice. As 56 de sessões
  anteriores em `.claude/agent-memory/` (fora do git) foram mantidas —
  apagar seria irreversível e o pedido se referia às desta sessão.

## Pendências / follow-ups

- [ ] Teste da condição composta do botão da fileira em `app.py`
      (`cards_drilldown and ha_margem_complementar_no_escopo()`) — só as
      metades estão cobertas.
- [ ] Retorno à aba de origem (`_nav_principal_retorno_mc`) no fluxo
      principal sem teste.
- [ ] Commit e deploy (migrations 159/160/161 já aplicadas; o app novo
      exige a 161).
