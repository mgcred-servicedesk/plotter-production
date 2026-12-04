# 2026-12-02 — Rerun mais barato (prioridades) e "Atualizar Dados" só para admin

**Agente:** Claude Code
**Tipo:** refactor (performance) / bugfix
**Arquivos tocados:** `src/dashboard/ui/prioridades_acao.py`, `src/dashboard/kpis/gerais.py`, `src/dashboard/loaders.py`, `src/dashboard/permissions.py`, `src/dashboard/ui/sidebar.py`, `app.py`, `tests/test_ui_prioridades_acao.py`, `tests/test_permissions.py`, `tests/test_limpeza_cache_atualizar_dados.py` (novo), `docs/agents/data-layer.md`, `docs/agents/ui-components.md`, `docs/agents/patterns/medir-custo-do-rerun.md` (novo)
**Commit(s):** —

## Objetivo

Aplicar o que o usuário aprovou do
[diagnóstico de 27/11](2026-11-consolidado.md#2026-11-27c-diagnostico-renderizacao):

1. prioridades por loja sem o laço caro;
2. `excluir_supervisores` normalizando só nomes distintos;
3. "Atualizar Dados" só para admin e com limpeza seletiva;
4. conferir o `pg_stat_statements` de cancelados;
5. medir no navegador (Playwright + Chromium).

## O que foi feito

- **`calcular_prioridades_loja`:** as posições por loja, por loja ×
  grupo e por loja nas metas são calculadas uma vez. A exclusão de
  supervisores roda uma vez sobre o frame.
  - Cada soma continua sendo `Series.sum` sobre as mesmas linhas, na
    mesma ordem. A paridade antiga × nova deu igualdade exata nas
    entradas reais capturadas (admin, gerente, supervisor de 11/2026) e
    em 400 frames aleatórios com nulos, metas duplicadas, meta em texto
    e grafias variadas.
  - No admin, a função foi de 638 ms para 95 ms.
- **`render_prioridades_acao`:** regiões só são calculadas no layout
  padrão (admin/gestor), e lojas no padrão e no do gerente. Para
  supervisor e consultor, nenhuma das duas.
- **`excluir_supervisores`:** normaliza os nomes distintos e filtra pelo
  nome cru. Vale para todos os pontos que chamam a função.
- **Botão "Atualizar Dados":**
  - só o perfil logado `admin` vê
    (`permissions.MATRIZ['atualizar_dados']`);
  - `render_periodo(on_refresh=None)` omite o botão;
  - `_limpar_caches_periodo` troca o `st.cache_data.clear()` por
    `loaders.limpar_caches_atualizar_dados()` (33 caches) mais
    `limpar_cache_feriados()`, e preserva os 15 `*_historico`.
- O aviso de feriados indisponíveis dizia "Atualize os dados" e passou a
  dizer "Recarregue a página". A falha de feriados não fica em cache,
  então qualquer rerun já tenta de novo.
- **Medição sobre VCR,** com a versão anterior (o stage aplicado num
  worktree) e a nova em rodadas alternadas, 3 vezes. Rerun quente:

  | Perfil | Antes | Depois | Bloco de prioridades |
  |---|---|---|---|
  | admin | 1,61–1,78 s | 0,96–1,17 s | 0,85 → 0,23 s |
  | gerente | 1,08–1,17 s | 0,95–1,11 s | 0,23 → 0,09 s |
  | supervisor | 0,43–0,47 s | 0,40–0,51 s | 0,07 → 0,04 s |

- **Render idêntico** nos 3 perfis × abas Produtos/Rankings, com as 24
  tabelas comparadas pelo conteúdo decodificado. As únicas diferenças
  são as do botão: o texto de ajuda mudou no admin, e o botão sumiu nos
  demais perfis.
- **Navegador** (Chromium headless, local, VCR, admin):
  - Clique na aba até a tela ficar ociosa: de 1,7–2,4 s para 1,2–1,7 s.
  - O navegador ainda gasta 1,4–1,8 s de tarefas na thread principal por
    troca de aba, com 5 a 10 tarefas longas.
  - Num repro isolado, 6 `sac.divider` custam 428 ms e +28 MB de heap
    JS. Os mesmos 6 separadores nativos custam 30 ms.
  - Plotly: cerca de 250 ms na aba Produtos.
- **Cancelados (`pg_stat_statements` + medição):**
  - No banco, a função roda em cerca de 205 ms, estável em 7 chamadas
    seguidas na mesma sessão. A 149 segue valendo.
  - O statement do PostgREST, medido pelo delta do
    `pg_stat_statements` em 4 chamadas, fica em cerca de 540 ms.
  - Do cliente, o tempo até o primeiro byte varia de 0,9 a 6,0 s, e o
    download leva 0,6 s (2,5 MB, 2.916 linhas).
  - O excedente está fora do Postgres: PostgREST e gateway no Nano, mais
    a distância até us-west-2.
  - A média histórica (2,4 s em 1.626 chamadas) mistura o antes e o
    depois da 149, porque o `stats_reset` é de 15/10.

## Decisões não óbvias

- **Catálogos são limpos pelo botão.** Isso diverge do "preservando
  catálogos" proposto em 27/11. `categorias` alimenta a consolidação do
  mês corrente (`consolidar_pontuacao`, categoria de fallback), e
  preservá-la faria um import de Tabelas seguido de refresh consolidar o
  mês com categoria velha por até 24 h. Recarregar os catálogos custa
  1–2 s. Para voltar ao que foi proposto, basta mover as 5 funções de
  catálogo para `CACHES_PRESERVADOS_NO_REFRESH` e ajustar a catraca.
- **`carregar_periodo` também é limpo,** apesar de o docstring dizer
  "imutável". A linha do mês novo pode não existir ainda quando o
  `None` é cacheado por 24 h.
- **Gate pelo perfil LOGADO,** não pelo simulado no Visualizar Como: a
  limpeza vale para todos os usuários do processo.
- **Catraca por AST:** todo `@st.cache_data` de `loaders.py` precisa
  estar em exatamente uma das duas tuplas, e a de preservados tem de ser
  exatamente a dos `*_historico`.
- **Sabotagem:** 13 mecanismos desfeitos à mão, e todos derrubaram ao
  menos um teste. Nas prioridades foram 6: corte por perfil, exclusão
  sem `df_sup`, grupo sem venda, meta do grupo, normalização e valor da
  loja. No refresh foram 7: clear global, histórico limpo, cache fora da
  lista, gestor com botão, sidebar ignorando `None`, app sem filtro de
  perfil e limpar sem `.clear()`. sha256 conferido na restauração.

## Pendências / follow-ups

- [ ] **Decisão do usuário:** trocar `sac.divider` por separador nativo.
      São 40 usos; cerca de 70 ms de thread principal e cerca de 5 MB de
      heap por instância, na montagem. É mudança de convenção
      (ui-components.md).
- [ ] Aba Produtos (default de todos): `_render_produto_regional` ×6
      ainda pesa cerca de 25% do rerun do admin.
- [ ] Reconquista e Prestamista: processamento depois do cache, cerca de
      0,1 s cada por rerun.
- [ ] Cancelados: o payload de 2,5 MB é a alavanca que sobra do lado do
      app (selecionar só as colunas usadas). O resto é Nano e região.
- [ ] Confirmar no navegador o `st.markdown("<script>")` de
      `aplicar_tema`. Ele provavelmente nunca executa, e a regra
      `html[data-theme="dark"] .mg-badge-gestor` nunca aplicaria.
- [ ] `playwright` não está no `requirements.txt` (pendência antiga do
      pattern de CSS).

## Patterns criados ou atualizados

- [patterns/medir-custo-do-rerun.md](../patterns/medir-custo-do-rerun.md)
  — tempo do script sem profiler, VCR, versão anterior a partir do stage,
  rodadas alternadas, paridade de render pelo conteúdo e métricas do
  navegador via CDP.

## Referências

- [progress/2026-11-27c](2026-11-consolidado.md#2026-11-27c-diagnostico-renderizacao),
  [progress/2026-11-26b](2026-11-consolidado.md#2026-11-26b-performance-cancelados-materialized)
- Docs: [data-layer.md](../data-layer.md), [ui-components.md](../ui-components.md)

## Atualização — `sac.divider` trocado pelo separador nativo (2026-12-02)

- **Decisão do usuário:** trocar o `sac.divider` em todo o código.
- **`components/divisor.py`:** `divisor(label, icon, color)`, um
  `st.html` com a classe `.mg-divisor` (CSS em `dashboard_style.css`,
  cores pelos tokens `--mg-*`).
  - As 40 chamadas foram migradas por script (AST + regex).
  - Ícones passaram de Bootstrap para Material Symbols, e `align` saiu
    (todo uso era `"left"`).
  - O `import ... as sac` saiu dos arquivos que só tinham o divider.
  - As regras `.ant-divider` saíram do JS de tema.
- **Validação visual** (Playwright, modos claro e escuro):
  - Uma regra global `span { color: var(--mg-text) !important }` anulava
    a cor da variante. Corrigido com `.mg-divisor > span { color:
    inherit !important }` e travado em teste.
  - A faixa branca dos separadores no modo escuro sumiu junto com o
    iframe.
- **Navegador, troca de aba (admin, VCR):**
  - Rankings: até ocioso 1,26 → 0,90 s; thread principal 1.590 →
    867 ms; tarefas longas 10 → 5; iframes 9 → 3.
  - Produtos: 1,65 → 1,41 s; 1.602 → 1.301 ms; iframes 6 → 3.
- **Testes** (`tests/test_components_divisor.py`):
  - todo ícone literal é Material Symbol válido — pegou um
    `calendar-check` que o mapa de migração tinha deixado passar;
  - nenhum `sac.divider` volta ao código;
  - escape do rótulo, regra CSS de cada cor e herança da cor nos spans;
  - sabotagem dos dois guardas de CSS: ambos falham.
  - Suíte completa: 1.969 passando.
- **Mudança visível:** o separador "Rankings por Regiao" passou de
  violeta para azul. Violeta não tem token, e cor no projeto não é
  decoração (conventions.md).

### Achados anteriores à troca (não corrigidos)

- **O JS de tema de `aplicar_tema` não tematiza os iframes na primeira
  visita** quando o tema do sistema difere do tema da tela. O script
  tenta `p.location.replace`, o sandbox do `st.iframe` bloqueia (sem
  `allow-top-navigation`), e ele sai com `return` antes de `run()` e do
  `MutationObserver`. Sobra para os 6 `sac.segmented`.
  - A detecção do tema do sistema também nunca troca o tema, pela mesma
    razão.
- **Confirmado no navegador:** `html[data-theme]` fica `null`. O
  `<script>` em `st.markdown` não executa.

## Atualização — aba Produtos (2026-12-02)

- **Decisão do usuário:** opções 2 e 1, com `st.fragment` (primeiro uso
  no projeto) e figura do gráfico guardada por estado.
- **Opção 2:**
  - `_mask_supervisor` normaliza só os nomes distintos;
  - `_render_produto_regional` calcula a máscara de supervisor uma vez
    (servia à exclusão e à legenda), e as máscaras de cada coluna também
    (serviam à contagem e à marcação de loja com supervisor).
- **Opção 1 + fragmento:** "Emissão e Seguros" saiu de 6 `st.tabs`
  (todas calculadas a cada rerun) para `st.pills` (`nav_produtos_qtd`,
  no bloco CSS de sub-nav), dentro de `@st.fragment
  _render_emissao_seguros`.
  - A flag "Somente BMG/Help" persiste via `_persist_<key>`: o Streamlit
    apaga o estado de widget não desenhado.
- **Gráfico:** `_grafico_produtos_memoizado` guarda a figura em
  `session_state`. A chave tem três partes: escopo dos comparativos
  (segurança), tema e revisão dos frames e feriados (atualidade).
  `limpar_cache_comparativos` também a limpa.
- **Medição sobre VCR,** com a versão anterior desta rodada (o
  `produtos.py` do HEAD + a migração do divisor) alternada com a nova,
  2 vezes. Rerun quente:

  | Perfil | Antes | Depois |
  |---|---|---|
  | admin | 0,96–1,29 s | 0,53–0,57 s |
  | gerente | 0,92–1,01 s | 0,42–0,63 s |
  | supervisor | 0,37–0,47 s | 0,19–0,23 s |

  Desde o diagnóstico de 27/11, o admin foi de cerca de 1,6 s para cerca
  de 0,55 s.
- **Navegador:**
  - Troca para a aba Produtos: até ocioso 1,51 → 1,16 s; tarefas longas
    6 → 2; DOM 5.419 → 3.746 nós.
  - Troca de produto: com `st.tabs`, 0,07–0,16 s (só no cliente). Com
    pills + fragmento, 0,30–0,46 s e **zero execuções do app inteiro**
    (contador no servidor de medição).
- **Testes** (`tests/test_tabs_produtos.py`):
  - só o produto escolhido é calculado;
  - os ícones da sub-nav são válidos;
  - a flag sobrevive a ir e voltar;
  - a figura é refeita por dado, tema, recorte, filtro de loja e feriado,
    e é limpa pelo refresh;
  - paridade do `_mask_supervisor` com a normalização linha a linha.
  - **Sabotagem:** 8 mecanismos. Um deles (`df_p = df`) não derrubava
    nada, porque supervisor com acento só sai do esqueleto do gerente
    por causa do `df_p`. Ganhou teste
    (`TestEsqueletoDoGerenteSemSupervisorAcentuado`) e agora derruba.
  - Suíte completa: 1.983 passando.

### Achado anterior (não corrigido)

- **O CSS das pills de navegação não aplica no Streamlit 1.66.**
  - As regras miram `[data-testid="stBaseButton-pills"]` e
    `stBaseButton-pillsActive`. Na 1.66 os botões são
    `<button role="radio" aria-checked>` sem `data-testid`; nenhum
    elemento da página casa.
  - Medido na nav principal: a pill sai com o estilo padrão (raio
    9999px, 14px, padding 4px 12px), não com o do projeto (raio 8px,
    0,85rem, 0,45rem 0,9rem).
  - Vale para a nav principal e as 4 sub-navs. Correção: trocar o
    seletor para `button[role="radio"]` /
    `button[role="radio"][aria-checked="true"]`, validado por medição.

## Atualização — CSS das pills, script de tema e mapa guardado (2026-12-02)

**Decisão do usuário:** itens 1, 2 e 3 da lista de próximos passos.

### 1. CSS das pills

- No `dashboard_style.css`, 55 seletores trocados:
  - `[data-testid="stBaseButton-pills"]` →
    `button[data-variant="pills"][aria-checked="false"]`;
  - `-pillsActive` → `[aria-checked="true"]`.
- **Medido no navegador.** Antes, as pills tinham o estilo padrão do
  Streamlit: raio 9999px, 14px, peso 400, e texto da ativa na cor do
  texto. Depois, o estilo do projeto:
  - nav principal: raio 8px, 0,85rem, peso 600;
  - sub-navs: raio 6px, 0,8rem;
  - texto da ativa na cor primária.
- **Catraca `tests/test_css_seletores.py`:** todo `data-testid` do
  stylesheet tem de existir no bundle do Streamlit instalado.
  - A auditoria achou mais um morto anterior, `stSidebarCollapsedControl`
    (CSS da tela de login). Fica numa lista explícita do teste, sem
    apagar.
  - No CSS embutido no Python há ainda `stMainMenuPopoverThemeItem`, que
    a catraca não lê.

### 2. Script de tema (`aplicar_tema`)

- `html[data-theme]` passou a ser marcado pelo script do iframe. O
  `<script>` em `st.markdown` foi removido. A regra
  `html[data-theme="dark"] .mg-badge-gestor` passa a valer.
- O observer é refeito a cada execução (cores atuais), e a injeção
  escuta todo `load`.
  - **Corrida achada na validação:** iframe do mesmo domínio nasce com
    `contentDocument` about:blank, nunca nulo, e o estilo se perdia.
- **Modo "system":** a recarga parte de um `<script>` criado no
  documento pai, que o sandbox não bloqueia.
  - Só antes do login (`pode_recarregar=usuario_logado() is None`):
    recarregar é sessão nova, e o login se perderia.
  - `sessionStorage` impede laço. Saiu o `localStorage` `mgcred_theme`,
    que não tinha leitor no Python.
- **Validado com Playwright** (SO emulado, 3 rodadas idênticas):
  - antes do login com SO escuro: abertura, `?_theme=dark` e URL limpa
    (1 recarga, tela escura);
  - SO claro: nenhuma recarga;
  - logado: nenhuma recarga, iframe do `sac` tematizado (antes vinha
    "sem estilo");
  - troca para "Escuro" no meio da sessão: `data-theme` dark e iframe com
    a cor escura.
- **Testes** (`tests/test_ui_theme.py`): catraca de `<script>` fora de
  `st.iframe`; o `app.py` real libera a recarga só sem login; modo
  explícito não recarrega. Sabotagem de 3 mecanismos, todos derrubam.
  - As partes de JS (navegação pelo pai, observer, `load`) ficam
    cobertas só pela validação no navegador.

### 3. Mapa região × produto guardado

- `_memo_por_estado` (helper comum) + `_heatmap_memoizado`, com a mesma
  receita de chave. O cálculo do ranking e a figura só rodam quando o
  estado muda; ranking vazio vira `None`, que também fica guardado.
- **Rerun quente sobre VCR,** comparado às rodadas da etapa anterior
  (não alternadas):

  | Perfil | Antes | Depois |
  |---|---|---|
  | admin | ~0,55 s | ~0,45 s |
  | gerente | ~0,50 s | ~0,33 s |
  | supervisor | ~0,19 s | ~0,19 s (não vê o mapa) |

- **Testes** (`TestHeatmapMemoizado`): reuso, região excluída antes do
  cálculo, refazer por dado, tema e recorte, ranking vazio e limpeza.
  - Sabotagem: tema, escopo, limpeza e helper que nunca refaz derrubam
    testes. Uma sabotagem mal montada (só acrescentava constante à
    chave) foi descartada.

**Suíte completa: 1.995 passando; ruff limpo.**

### Limitações conhecidas

- Quem escolhe "Sistema" no meio da sessão só passa ao tema do SO no
  próximo login.
- Modo claro ou escuro escolhido no seletor não persiste entre sessões
  (já era assim).
