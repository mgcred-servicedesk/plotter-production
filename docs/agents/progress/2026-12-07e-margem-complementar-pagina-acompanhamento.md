# 2026-12-07 — Página "Acompanhamento MC" (Margem Complementar)

**Agente:** Claude Code (subagente `ui-dash`)
**Tipo:** feature
**Arquivos tocados:** `src/dashboard/pages/margem_complementar.py` (novo),
`src/dashboard/tabs/em_analise.py`, `src/dashboard/permissions.py`,
`src/dashboard/ui/kpi_cards_reforma.py`, `app.py`
**Commit(s):** — (não commitado)

## Objetivo

Trocar o bloco "Aguardando maciça" (fim da aba Em Análise, preso ao mês
global e sem os filtros da aba) por uma página dedicada com a Margem
Complementar da temporada inteira, incluindo a duplicidade entre
consultores/lojas (migration 161). Plano aprovado pelo usuário.

## O que foi feito

- Página `pages/margem_complementar.py`: seletor de temporada próprio
  (`st.pills`, padrão = vigente pela data de hoje; mai–set = última
  fechada; opções Y e Y−1 sempre, Y−2 só se tiver MC no escopo), filtros
  Região → Loja → Consultor em cascata por cima de `aplicar_rls` +
  filtros da sidebar, e quatro `st.tabs`: Visão geral (cards, duplicidade,
  previsão, comparativo), Funil por safra, Por loja / consultor (com
  "Em duplicidade" e "Abertas em disputa"), Propostas (toggle "Só
  clientes em duplicidade" + legenda da regra do banco).
- Aba Em Análise: o bloco completo saiu; ficou um resumo compacto
  (abertos, previsão em faixa, clientes em duplicidade, disputa ativa;
  fora de temporada: pagos, conversão final, cancelados no fechamento) com
  o botão "Abrir acompanhamento da Margem Complementar".
- Fileira de drill-down dos cards: botão "🔍 Margem Complementar" via
  callback `on_abrir_mc` (só quando há MC no escopo; só quem vê a fileira).
- `permissions.MATRIZ["mc_acompanhamento"]`: os cinco perfis.
- `app.py`: roteamento fail-closed nos ramos sem pagos (antes do aviso de
  período vazio) e no fluxo principal (depois dos filtros da sidebar,
  antes dos KPIs do mês); a aba principal é restaurada ao voltar.

## Decisões não óbvias

- **Estado da página é do módulo dono.** `abrir_acompanhamento_mc` só
  marca a flag; quem clica faz o `st.rerun()`. `kpi_cards_reforma` recebe
  o callback e não conhece a chave (mesmo padrão do `on_refresh`).
- **Sem query param.** A página abre só por soft-rerun. Um
  `?card=margem_complementar` forjado cai no leitor fail-closed que já
  existe (fora de `_CARDS_VALIDOS`) e é descartado.
- **Rota no fluxo principal depois da sidebar fase 2**, não logo após a
  carga: sair antes dos widgets de Loja/Consultor apagaria o estado deles
  (widget com key não renderizado perde o valor). Nos ramos sem pagos a
  sidebar fase 2 já não é renderizada hoje — a página herda isso.
- **Volta para a aba de origem.** O `st.pills` da navegação perde o estado
  enquanto a página está aberta; `app.py` guarda o rótulo
  (`_nav_principal_retorno_mc`) e o usa como `default` no retorno. Como a
  identidade do `st.pills` é só a key (`key_as_main_identity={"click_mode"}`
  na 1.68), trocar o `default` não reseta a seleção nos runs seguintes.
- **`st.tabs`, não `st.pills`, dentro da página.** Tudo já está calculado
  antes de renderizar (custo de render baixo: ~130 ms para a página
  inteira, admin) e o `st.tabs` mantém o estado do toggle e da paginação
  ao trocar de aba; a sub-nav `nav_*` exigiria CSS novo em
  `assets/dashboard_style.css`.
- **Cabeçalho "Fila (posição indicativa)"**, não "Posição na fila…":
  "Posição" (maiúsculo) é palavra-chave numérica de `exibir_tabela` e o
  formatter quebrava o texto "1º"/"—".
- **Botão da fileira com falha de carga aparece** (erro registrado no
  log): a página mostra o `st.error`, em vez de a entrada sumir calada.
- **Região do filtro = `REGIAO` (point-in-time)**, como os filtros da aba
  Em Análise; o recorte de RLS do gerente segue por `REGIAO_ATUAL`.
- **Sem memoização em `session_state`.** Resumo ~40 ms e página ~130 ms
  por rerun (admin, dado real); memoizar exigiria uma chave que é
  fronteira de perfil — risco maior que o ganho.

## Pendências / follow-ups

- [ ] `business-rules.md` § "Bloco 'Aguardando maciça' (fase 2)",
  item "Posição/visibilidade (D/E)": ainda descreve o bloco no fim da aba
  preso ao mês selecionado. Atualizar para resumo + página (não editado
  aqui porque o arquivo está sendo alterado em paralelo).
- [ ] Mês sem pagos, sem análise e sem cancelados ("Nenhum dado
  encontrado"): a rota abre a página, mas não há botão de entrada nesse
  ramo. Decidir se o resumo deve aparecer ali.
- [ ] Testes de render da página (AppTest) ficaram com o subagente de
  testes; o smoke desta sessão está na seção de referências.

## Referências

- Docs consultados: [business-rules.md](../business-rules.md) §
  "Margem Complementar (temporada)", [ui-components.md](../ui-components.md),
  [conventions.md](../conventions.md), [rls.md](../rls.md).
- Smoke real (07/12/2026, admin): 2026/27 → 1.421 digitados, 1.008
  abertos, 22 clientes / 57 propostas em duplicidade, 20 abertas de 10
  clientes em disputa, previsão 476–522; 2025/26 → 2.736 digitados, 924
  pagos, 89 clientes / 201 propostas em duplicidade, 309 cancelados no
  fechamento.

## Ciclo do registro

Registre resultados e decisões, sem repetir logs ou comandos já versionados. Em consolidações autorizadas, preserve as decisões válidas, confirme a continuidade e remeta ao [índice do histórico](README.md). Não marque aplicação, deploy ou publicação como concluídos apenas por haver código local.
