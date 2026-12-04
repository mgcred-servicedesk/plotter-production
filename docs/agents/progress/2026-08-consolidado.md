# Histórico de agosto de 2026

Agosto concentrou a decomposição do dashboard, a revisão dos cálculos de produtividade e a introdução dos ledgers temporais. Os 48 registros foram reunidos aqui; planos antigos não são instruções de aplicação.

## Decisões e resultados a conservar

- O `app.py` decide o fluxo; loaders consultam, KPIs calculam e módulos de UI apresentam. Extrações preservaram o comportamento antes de novas mudanças.
- As seis fachadas de KPI separam os dados pós-RLS dos agregados organizacionais deliberadamente pré-RLS. Não misturar esses universos ao refatorar.
- O período e o refresh usam callbacks para evitar ciclos entre sidebar e abas. Caches de dados e memos de sessão são mecanismos diferentes.
- Supervisão e vínculo precisam de vigência histórica. A escolha inicial do primeiro dia foi substituída pelo último dia da competência; não restaurar a alternativa revogada.
- Correções humanas e datas declaradas não devem ser apagadas por inferências de produção ou cargas do RH.
- O headcount ponderado inclui quem tem vínculo mesmo sem produção. O inteiro histórico vem do ledger; o cadastro atual permanece como diagnóstico.
- Numerador e denominador da média por consultor devem usar a mesma população. Supervisor e Vai e Vem ficam fora dessa média; os totais de loja e rede têm regras próprias.
- Headcount ponderado e produtividade individual têm bases distintas: piso e rateio não podem ser copiados para os dias individuais.
- A base transitória individual declara `ELIGIBLE_LINK_DAYS` e `absenceCoverage = NONE`; não representa frequência ou dias efetivamente trabalhados.
- A produção de Cobrança Consignável passou a usar a origem de valor definida no domínio; não criar uma coluna paralela usada apenas em algumas telas.
- Nos contadores e na distribuição, supervisor pode compor o total da loja sem receber uma linha de consultor.
- O assistente usa ferramentas para consultar dados; testes do loop separam o mecanismo de orquestração das ferramentas reais.
- RLS sem policy significa negação; a policy explícita documenta intenção. Verificar drift entre migrations e catálogo antes de agir.
- O registro de compactação anterior preservou a repetição dos princípios críticos. A decisão de não consolidar progressos foi substituída pela autorização de 04/12.

## Encadeamentos posteriores

- O plano de produtividade de 31/08 teve implementação registrada em 01/09. Contrato e decisões continuam relevantes; a lista inicial de subtarefas não é um backlog integral.
- Normalização de nomes, cache comparativo, paginação e critérios de Emissão receberam correções em setembro, outubro e novembro.
- Nenhum comando histórico de rematerialização autoriza uma nova execução. Conferir dados e snapshots atuais antes de repetir.

## Registros compactos e rastreabilidade

Cada seção corresponde a um original guardado no [backup integral](../../archives/progress-originais-2026-12-04.zip). Resultados são históricos; conferir aplicação, deploy e pendências no ambiente responsável. As regras operacionais estão nos [documentos de domínio](../README.md).

<a id="2026-08-04-carregar-periodo-dashboard"></a>

### 2026-08-04 — `carregar_periodo_dashboard` extraída para `loaders.py` (ST-05)

**Resultado registrado:** Nova função pública `carregar_periodo_dashboard(mes, ano, on_progress=None)` em `src/dashboard/loaders.py`, em seção própria ("Carga do periodo do dashboard") logo após o cluster de consolidação.

- **`NamedTuple` em vez de tupla simples** — são sete valores e cinco deles são `pd.DataFrame`; trocar `df_metas` por `df_sup` na ordem seria um erro silencioso. `NamedTuple` desempacota exatamente como tupla, então o call site não muda de estilo. **Sinalizado:** é um padrão ausente do codebase até aqui (só tuplas anônimas e `Tuple[...]`); adotado porque a aridade justifica, não como convenção nova a espalhar.
- **Onde cortar o `on_progress`** — a função recebe `Callable[[str], None]` e emite o **rótulo cru** ("Carregando contratos pagos..."). A formatação `:shimmer[...]` e o ciclo de vida do widget ficam no `_upd_status` de `main()`. O loader sabe em que etapa está; só a UI sabe como isso se desenha. Wrapper interno `_progresso` faz o guard de `None` uma vez, em vez de repetir `if on_progress is not None` quatro vezes.
- **Nenhum cache na função nova** — cada loader chamado já tem política própria de TTL (`_atual` vs `_historico`). Um `@st.cache_data` aqui duplicaria a chave `(mes, ano)` com invalidação mais grossa e faria o botão "Atualizar Dados" ter dois níveis de cache para limpar. Documentado na docstring.
- **RLS continua fora** — a função devolve os frames **completos**, sem `aplicar_rls`. `main()` precisa dos snapshots pré-RLS (`df_full`, `df_metas_full`, ...) para o heatmap comparativo; aplicar RLS dentro do loader quebraria isso. O contrato "loader não recorta por perfil" está na docstring para não ser revertido por engano.
- **Mudança de ordem aceita** — `aplicar_nomes_display_produto` agora roda **antes** do teardown do `st.status` (antes rodava depois). É rename puro em pandas, não altera contagem de linhas e não toca UI; o único consumidor entre os dois pontos (`_n_cancel_admin = len(df_cancelados)`) é invariante a rename.
- **Premissa a validar:** o instante único de `datetime.now()` usado como `referencia` das duas janelas agora é capturado **dentro** do loader. Continua sendo um só instante para os dois frames (que era o ponto da ST-03), mas deixou de ser injetável a partir de `main()`. Se algum dia for preciso congelar esse instante em teste E2E, o parâmetro precisa subir para a assinatura de `carregar_periodo_dashboard`.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-04-compactar-contexto-docs"></a>

### 2026-08-04 — Compactação pontual da documentação de agentes

A repetição dos princípios críticos nos pontos de entrada é intencional e permanece. A decisão antiga de manter todos os progressos individuais foi substituída pela consolidação autorizada em 04/12/2026.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-08-04-css-inline-extraido-para-ui-theme"></a>

### 2026-08-04 — CSS/HTML inline de `main()` extraído para `ui/theme.py` (ST-02)

**Resultado registrado:** `ocultar_widgets_nativos()` — CSS que esconde `stMainMenu`, `stAppDeployButton` e `stStatusWidget`.

- **A decisão ficou no chamador; só o markup migrou.** `main()` mantém `if _perfil_logado != "admin":` e o `st.session_state.pop("_fresh_login")`. Alternativa descartada: `ocultar_widgets_nativos(perfil)` com early-return e overlay lendo `usuario_logado()` por dentro — faria `theme.py` (hoje importa **só** `streamlit` + `html`) depender de `src.dashboard.auth` e passar a conhecer regra de perfil. Um módulo de estilo não deve saber quem é admin.
- **`render_*` e não `aplicar_*` para o overlay.** `theme.py` usa verbo em português (`aplicar_tema`, `carregar_estilos_customizados`), e `ocultar_widgets_nativos` segue essa linha. Para o overlay valeu o prefixo `render_*` do resto de `ui/` (`render_header`, `render_theme_toggle`): é um componente visível, não configuração de tema, e o nome mantém a amarração com a chave `_fresh_login`.
- **A indentação do CSS mudou (12 → 8 espaços) e isso é visível no markdown do hide-widgets.** É artefato de nesting (saiu de dentro de `if` dentro de `main()`). Manter 12 espaços preservaria o hash bruto, mas destoaria de `aplicar_tema()` no mesmo arquivo. O overlay **não** muda de hash: sua string começa com `\n`, então todas as linhas têm prefixo comum e o dedent do `st.markdown` remove a indentação inteira; a do hide-widgets começa com `<style>` na linha 1 (prefixo comum zero), então o dedent é no-op e a diferença sobrevive. Diferença provada whitespace-only (abaixo).
- **Nada mais dentro de `main()` mudou.** Comentários que explicavam o *markup* foram para os docstrings; os que explicam a *decisão* (gate por perfil, consumo da flag) ficaram no call site.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-04-diagnostico-pontuacao-extraido"></a>

### 2026-08-04 — Diagnóstico de pontuação extraído para `pages/dashboard_pontuacao.py` (ST-08)

**Resultado registrado:** `render_diagnostico_pontuacao(diag)` em `src/dashboard/pages/dashboard_pontuacao.py`.

- **Destino: `pages/dashboard_pontuacao.py`, não módulo novo.** O critério foi tema (é sobre a mesma pontuação) contra custo (um módulo inteiro para ~45 linhas). Alternativas descartadas: `pages/diagnostico.py` — módulo novo para uma função só; e `ui/diagnostico_pontuacao.py` — semanticamente o lugar mais exato (é componente inline, não página), mas paga o mesmo custo e ainda adiciona uma linha de import em `app.py`.
- **O gate ficou em `main()`.** Mesma linha editorial da ST-02/ST-06: o módulo renderiza, `app.py` decide *quando*. `diag and _is_admin` combina duas coisas que a função não deveria conhecer — a existência do side-effect no `session_state` e a regra de perfil.
- **`st.dataframe` não virou `exibir_tabela`.** `ui-components.md` permite `st.dataframe` direto fora de renderers de tab, e trocar mudaria formatação/estilo — mudança de comportamento fora do escopo de uma extração mecânica.
- **A função recebe `diag` por parâmetro, não lê o `session_state`.** Mantém o único leitor de `_diag_pontuacao` no codebase em `app.py` (o único escritor continua sendo `consolidar_dados`, loaders.py).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-04-extracao-regras-pipeline-app-py"></a>

### 2026-08-04 — Extração das regras de pipeline duplicadas em `app.py` (ST-03)

**Resultado registrado:** `_aplicar_conta_valor` → **`aplicar_conta_valor`** (pública) em `kpis/detalhes_cards.py`, agora com **duas cláusulas cumulativas**: `conta_valor=False` **ou** `TIPO OPER.` ∈ `TIPOS_OPER_EMISSAO` (novo `frozenset` com `CARTÃO BENEFICIO` / `Venda Pré-Adesão`).

- **Por que a regra de VALOR ficou em `kpis/detalhes_cards.py`?** — decisão do usuário: já existia lá `_aplicar_conta_valor` com 4 call sites e testes. Estender > criar uma terceira implementação.
- **Por que o corte de 30 dias foi para `kpis/gerais.py`, e não junto da outra regra?** — `detalhes_cards.py` é, por docstring, "funções puras de **detalhamento (drill-down) dos cards**". O corte de 30 dias não é drill-down: filtra o DF que alimenta **todas** as abas. O precedente mais forte para filtro puro transversal sobre DF de contratos é `gerais.py` (`excluir_supervisores`, `excluir_lojas_backoffice` + constante `LOJAS_BACKOFFICE` ao lado do helper). Bônus: `app.py` já importava de `gerais`.
- **Por que manter o nome `aplicar_conta_valor` mesmo cobrindo duas cláusulas?** — `business-rules.md` ("Emissão de cartão") define os dois `TIPO OPER.` como produtos cuja categoria *deveria* ter `conta_valor=False`; a cláusula é o **fallback** da mesma regra, não uma regra nova. Renomear invalidaria 4 call sites e os testes sem ganho semântico.
- **Por que `referencia` explícita?** — o código antigo calculava `data_corte` **uma vez** para os dois DFs. `datetime.now()` dentro da função daria dois cortes distintos. O parâmetro preserva o comportamento e torna a função determinística em teste.
- **Extensão do `TIPO OPER.` é no-op nos call sites antigos** (checado): `df` (pagas) já chega com `VALOR = 0` nessas linhas via `consolidar_dados` (`loaders.py`, `is_emissao_cartao`), e `df_analise` / `df_cancelados` são zerados na carga em `app.py`.
- **Ganho colateral (mutação de DF cacheado):** o código antigo fazia `df_analise.loc[...] = 0` **in place** sobre o retorno de `carregar_contratos_em_analise` / `_cancelados`, que delegam a funções `@st.cache_data`. Era seguro só porque `cache_data` devolve cópia a cada acesso — dependência frágil e não documentada. `aplicar_conta_valor` faz `df.copy()`, então a carga não escreve mais no objeto do loader.
- **Premissa:** `DATA_CADASTRO` é datetime garantido pelo loader (`pd.to_datetime(errors="coerce")`). A comparação foi mantida **crua** (sem coerção defensiva) para preservar o comportamento e porque dtype errado deve falhar alto, não ser silenciosamente filtrado. `NaT` sai da janela — igual ao comportamento anterior.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-04-fix-categoria-fallback-periodo-personalizado"></a>

### 2026-08-04 — Fix: categoria_codigo NULL zera produtos no período personalizado da Gestão

**Resultado registrado:** Confirmado contra o Supabase real: 1.643 linhas com `tipo_produto = 'CLT'` em jan–jun/2026, todas com `categoria_codigo = NULL` (categoria_id não backfillado — ver migration 061 e `_TIPO_PARA_CATEGORIA` em `loaders.py`).

- **Fallback aplicado uma vez no DataFrame concatenado, não por mês** — evita repetir a leitura de `carregar_categorias()` (já é `@st.cache_data(ttl=86400)`, então seria barato de qualquer forma, mas manter uma única chamada por intervalo é mais simples e consistente com o resto da função, que já concatena antes de filtrar por data).
- **Não tentei verificar a correção com uma query real no Supabase** (script bare fora do Streamlit) — bateu em `statement timeout` (57014) no compute Nano ao buscar meses inteiros fora do fluxo normal da app. Evitei repetir a query pesada contra a instância (ver `project_supabase_disk_io_nano` na memória). A cobertura ficou no teste unitário, que exercita a função real `_preencher_categoria_fallback` (só os loaders de rede foram mockados).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-04-lazy-load-produtos-para-tabs-produtos"></a>

### 2026-08-04 — Lazy-load dos meses de comparação movido para `tabs/produtos.py` (ST-09)

**Resultado registrado:** `_carregar_mes_comparativo(mes, ano, *, prefixo, rotulo)` e `_chave_mes_comparativo(mes, ano)` em `src/dashboard/tabs/produtos.py`. Os dois blocos viraram duas chamadas: **Assinatura de `render_tab_produtos` mudou**: saíram `df_ant`, `du_dec_ant` e `df_ano_ant` (3 parâmetros a menos). Ela já recebia `mes`/`ano` e já computava `mes_ant`/`ano_ant` para `carregar_feriados` — agora computa uma vez só, no topo. `app.py`: o branch `if tab == "Produtos":` ficou com um comentário de 3 linhas + a chamada; sumiram a inicialização morta (`df_ant_full = pd.DataFrame()` / `du_dec_ant = 0`) e dois imports que ficaram órfãos (`consolidar_dados`, `aplicar_nomes_display_produto`). 947 → 859 linhas; `tabs/produtos.py` 670 → 785.

- **Os dois blocos foram deduplicados numa função só.** Eram idênticos exceto por (mes, ano), pelo par de chaves de `session_state` e pelo texto da mensagem. Dois parâmetros resolvem: `prefixo` (raiz das duas chaves) e `rotulo`. Só **dois** call sites — mas a duplicação aqui é a cadeia RLS+filtros, e chave de cache duplicada é justamente o tipo de código onde as duas cópias divergem em silêncio e um perfil passa a ver dado de outro. Deduplicar reduz essa superfície, não só linhas.
- **`prefixo`, não dois nomes de chave.** As chaves continuam `_df_ant_cache` / `_df_ant_chave` / `_df_ano_ant_cache` / `_df_ano_ant_chave`, byte a byte — o botão "Atualizar Dados" em `app.py` faz `pop` de `_df_ant_cache`/`_df_ant_chave` pelo nome literal, e mudar a nomenclatura quebraria isso silenciosamente.
- **A mensagem de log foi harmonizada; a de tela, não.** Os dois `st.warning` saem com o texto exato de antes ("…o mês anterior (07/2026): …" / "…o comparativo YoY (08/2025): …"), porque é o que o usuário lê. O `logger.exception` do YoY passou de "mesmo mês / ano anterior" para "comparativo YoY" — mesma informação, um parâmetro a menos na assinatura.
- **A chamada fica no topo de `render_tab_produtos`, antes do primeiro `sac.divider`.** Preserva a posição do `st.warning` de falha de carga: no bloco antigo ele era emitido antes de qualquer render da aba.
- **`_chave_mes_comparativo` chama `_obter_perfil_efetivo()` em vez de receber `role`/`perfil_efetivo`.** O módulo já fazia isso duas vezes (`render_tab_produtos` e `_render_produto_regional`); manter o mesmo idioma evita adicionar dois parâmetros à assinatura pública só para reconstruir uma tupla que a função consegue montar sozinha. A tupla resultante é idêntica à que `app.py` montava.
- **`logger` de módulo em `tabs/`, primeiro caso.** Nenhum arquivo de `tabs/` ou `pages/` tinha logger; o `logger.exception` veio junto com o código movido e não podia ser descartado (erro não se engole). É o idioma já usado em `app.py` e `loaders.py`.
- **Contrato de tab renderer atualizado em `ui-components.md`.** O doc dizia que renderer "não executa queries nem aplica RLS"; esta ST cria a primeira exceção deliberada, então o doc ganhou a regra da exceção (dado consumido por uma aba só carrega dentro dela, e a chave de cache precisa carregar os seis componentes de `_chave_kpis`).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-04-nomes-display-produto-loaders"></a>

### 2026-08-04 — `aplicar_nomes_display_produto` extraída para `loaders.py` (ST-04)

**Resultado registrado:** Nova função pública `aplicar_nomes_display_produto(frame)` em `src/dashboard/loaders.py`, na seção "Categorias e periodos", imediatamente após `carregar_categorias`. Corpo idêntico ao da closure.

- **Por que `loaders.py` e não um módulo novo de "display"?** — decisão do usuário. A troca acontece na **fronteira de carga**, antes de qualquer cálculo, e o módulo já expõe transformações puras públicas ao lado dos loaders (`meses_do_intervalo`, `filtrar_por_intervalo`). Não é regra de negócio nem renderização: é normalização de vocabulário sobre o que acabou de ser carregado.
- **Por que ao lado de `carregar_categorias`?** — `categorias` é um dos frames de entrada da função e a única outra fonte de `grupo_dashboard` além dos contratos. Mantém as duas pontas do vocabulário juntas.
- **Unificar o bloco de `categorias` muda comportamento?** — Não, em conteúdo. O bloco antigo fazia `.copy()` **incondicional** + `replace` guardado só por `in columns`; a função guarda também por `.empty` e, nesse caso degenerado, devolve **o próprio objeto** em vez de uma cópia. Equivalência verificada em 5 cenários (normal, `grupo_dashboard` nulo, vazio sem colunas, vazio com a coluna, sem a coluna): `equals`, colunas, índice e dtypes idênticos nos cinco.
- **A cópia defensiva perdida importa?** — Não. Nenhum consumidor de `categorias` escreve nela (só máscaras booleanas de leitura em `kpis/produtos.py`, `kpis/regioes.py`, `ui/prioridades_acao.py`), e `carregar_categorias()` é `@st.cache_data`, que já devolve uma cópia por chamada — o objeto do cache nunca era o alvo do `.copy()`.
- **Premissa a validar:** a checagem `frame.empty` continua sendo uma otimização, não semântica. Se algum dia um consumidor passar a mutar o frame retornado, o contrato "devolve o próprio objeto quando não há o que renomear" precisa virar cópia sempre.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-04-obter-kpis-periodo-extraida"></a>

### 2026-08-04 — `obter_kpis_periodo` extraída para `kpis/gerais.py` (ST-07)

**Resultado registrado:** Nova função pública `obter_kpis_periodo(...)` (keyword-only) em `src/dashboard/kpis/gerais.py`, em seção própria ("Composicao dos KPIs do periodo (com cache manual)") no fim do arquivo.

- **Onde ficaram `_ritmo_organizacao` / `_serie_diaria_pago`: em `kpis/gerais.py`.** São cálculo puro sobre DataFrames, não chamam `st.*` e só são consumidos pelo bloco extraído. Mantê-los em `app.py` para injetá-los como parâmetro deixaria código de KPI fora do módulo de KPI e acoplaria `main()` a um detalhe interno da composição. Foram copiados **verbatim** (inclusive a sintaxe `str | None`, que difere do `Optional[...]` do resto de `gerais.py`) — mover sem editar mantém o diff auditável como movimentação pura; alinhar o estilo seria mudança fora do escopo, e o ruff do projeto (`select = E4,E7,E9,F`) não cobre `UP*`. **Não existem duas cópias**: `app.py` não tem mais as funções.
- **`session_state` injetado, não importado.** Nenhum módulo de `kpis/` importa Streamlit no topo (`src/shared/dias_uteis.py` até usa `st.cache_data`, mas com import **adiado** dentro da função). Importar `streamlit` em `kpis/gerais.py` quebraria essa invariante e contrariaria o precedente da ST-05 (a função extraída não conhece Streamlit; quem chama decide a UI). O parâmetro é tipado `MutableMapping[str, Any]`: `st.session_state` satisfaz estruturalmente e um `dict` comum serve em teste. **Consequência para a ST-T2:** a função é exercitável sem runtime do Streamlit.
- **O cache continua sendo gravado como `dict`**, não como o `NamedTuple`. Assim o formato de `_kpis_cache` não muda: os `pop` do botão "Atualizar Dados" (`app.py`) seguem válidos e um cache remanescente de sessão viva não vira `AttributeError`. O `KpisPeriodo` é construído na saída, via `KpisPeriodo(**session_state["_kpis_cache"])`.
- **`NamedTuple` em vez de tupla anônima** — oito valores, quatro deles `Dict`. Mesmo argumento do `DadosPeriodo` da ST-05, que já estabeleceu o padrão nesta branch; não é padrão novo sendo introduzido aqui.
- **`_chave_kpis` como função separada** — é uma abstração a mais, mas isola a fronteira de segurança num ponto testável e documentável. Sem ela, provar a equivalência da chave exigiria executar todo o pipeline de cálculo. A docstring dela descreve os seis componentes e por que cada um existe.
- **Os dois filtros de UI passaram a ser relidos do `session_state` dentro da função** (antes vinham das locais `_ui_lojas` / `_consultor_selecionado` de `main()`). A chave já lia `st.session_state` diretamente; agora o bloco todo tem uma fonte só. Auditado: os **únicos** escritores de `ui_filtro_lojas` / `ui_filtro_consultor` no codebase estão em `src/dashboard/ui/sidebar.py` e rodam em `render_sidebar_filtros_perfil`, chamado **antes** da chamada. Contrato registrado na docstring.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-04-pagina-config-extraida-para-pages-config"></a>

### 2026-08-04 — Página de Config extraída para `pages/config.py` (ST-06)

**Resultado registrado:** Novo `src/dashboard/pages/config.py` com `render_pagina_config()` — segue o padrão de `pages/dashboard_pontuacao.py` (módulo por página, função `render_*`, docstring explicando o contrato).

- **O `return` ficou no chamador, não virou early-return da função.** `render_pagina_config()` não sinaliza "encerre o render"; quem decide que a config substitui o dashboard é `main()`. Alternativa descartada: a função retornar `bool` ("renderizei config") para `main()` fazer `if render_pagina_config(): return` — inverteria a leitura do fluxo e esconderia o short-circuit dentro de um valor de retorno.
- **O gate `st.session_state.get("mostrar_config")` também ficou em `main()`.** Mesma linha da ST-02 (`ocultar_widgets_nativos`): o módulo renderiza, o `app.py` decide *quando*. A flag continua sendo escrita em `ui/sidebar.py` e lida em um lugar só.
- **O branch por perfil migrou junto (não ficou em `main()`).** É a estrutura *da página* — o `user_mgmt` já faz o seu próprio gating interno (`render_pagina_usuarios()` sem args cai em "Alterar Minha Senha"); o que a config decide é qual seção mostrar, e isso pertence à página. Diferente do caso da ST-02, onde o gate era regra de perfil aplicada a um módulo de estilo.
- **`render_pagina_config` e não `render_config` / `render_pagina_configuracoes`.** Casa com `render_pagina_usuarios` / `render_pagina_feriados`, que são exatamente o que a página compõe.
- **O botão "← Voltar ao Dashboard" não ganhou `key`.** Existe outro botão com o mesmo rótulo no drill-down de cards (`card_page`), mas os dois nunca renderizam no mesmo run e o ID auto-gerado do Streamlit depende dos parâmetros do widget, não do arquivo de origem — mover o código não muda o ID. Adicionar `key` seria mudança de comportamento fora do escopo da ST.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-04-sidebar-extraida-para-ui-sidebar"></a>

### 2026-08-04 — Sidebar extraída de `app.py` para `ui/sidebar.py` (ST-01)

**Resultado registrado:** Novo `src/dashboard/ui/sidebar.py` com as 8 funções. `app.py` cai de 1591 para 1227 linhas.

- **Duas funções continuaram privadas.** A subtarefa pedia tornar as 8 públicas; `_limpar_filtros_ui` e `_render_consultor_subselect` não têm call site fora do módulo, e `ui/` já tem precedente de helper privado (`_sparkline_svg` em `kpi_cards.py`, `_MESES_PT` em `header.py`). Mantê-las com `_` faz o `import` de `app.py` descrever a API real da sidebar em vez de listar detalhe interno. Promover depois é trivial; despromover, não.
- **`aplicar_filtros_ui`/`filtrar_metas_ui` moram na sidebar mesmo não renderizando nada.** Elas são o *lado leitor* das chaves que a sidebar escreve (`ui_filtro_lojas`, `ui_filtro_consultor`). Separá-las em outro módulo espalharia o contrato de `session_state` por dois arquivos. O contrato completo está documentado no docstring do módulo.
- **Sem ciclo de import.** `ui/sidebar.py` importa `auth`, `loaders`, `rls` e `ui/theme`; nenhum deles importa `ui/*`. `loaders` importa `rls` e `kpis/*`, o que mantém a direção sidebar → dados.
- **`render_sidebar_visualizar_como` continua sem `st.rerun()`.** O comentário que explica isso (a sidebar roda antes do `aplicar_rls`, o rerun do widget basta) foi junto — é a razão de a ordem das duas fases de sidebar em `main()` ser load-bearing. Não reordenar.
- **Nada dentro de `main()` mudou além dos nomes chamados.** A ST não autorizava reorganizar a lógica em volta das chamadas.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-04-teste-obter-kpis-periodo"></a>

### 2026-08-04 — Testes de `obter_kpis_periodo` (ST-T2)

**Resultado registrado:** Nova classe `TestObterKpisPeriodo` em `tests/test_kpis_gerais.py` (6 casos): `test_cache_miss_dispara_calculo_e_grava_estado` — primeira chamada grava `_kpis_chave`/`_kpis_cache` corretamente. `test_cache_hit_nao_recalcula` — spy (`monkeypatch`) em `calcular_kpis_gerais` (contagem de chamadas) + identidade de `id(session_state["_kpis_cache"])` entre duas chamadas com a mesma chave: prova que a segunda não recalcula nem substitui o dict.

- **Escopo variado, `role` fixo (`gerente_comercial`) no teste de invalidação.** A docstring de `_chave_kpis` é explícita: "é o que separa dois gerentes de mesmo role" — variar só o `role` seria um teste mais fraco (o `role` sozinho já muda a tupla). Escolhido para casar com o precedente `test_escopos_distintos_nao_colidem` de `TestChaveKpis`.
- **`df_full` (pré-RLS) mantido igual entre os dois cenários de escopo.** Só `df` (recorte pós-RLS) muda entre A e B — reflete o contrato real documentado na docstring de `obter_kpis_periodo` (`df_full` é a base da organização inteira, independente de quem chama).
- **`df_metas_produto` fixo (uma única linha, `LOJA="A"`) em todos os cenários.** `calcular_kpis_gerais` soma o MIX de TODO `df_metas_produto` sem filtrar por `LOJA` (diferente de `calcular_metas_produto_diarias`/ `calcular_kpis_qtd_produtos`, que filtram) — variar essa fixture por cenário só adicionaria aritmética sem valor de sinal. Confirmado lendo o corpo de `calcular_kpis_gerais` antes de escrever o teste.
- **Adicionado teste do guard de `meta_mix = 0`** mesmo não estando nos 5 itens originais do pedido — a ST-07 já tinha sinalizado esse caso explicitamente como "alvo natural da ST-T2" no seu handoff. É comportamento já especificado (docstring + código de `obter_kpis_periodo`), não uma regra de negócio inferida.
- **Spy por `monkeypatch.setattr` no módulo, chamando a função original por dentro** (em vez de mock puro) — mantém o resultado real (os demais testes de campo/valor continuam válidos) enquanto ainda prova ausência de recomputação. Não há padrão de "spy com contador" pré existente no repo; optei por isso em vez de instalar uma lib de mock nova, e documentei aqui para visibilidade.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-04-testes-pipeline-conta-valor-janela-recente"></a>

### 2026-08-04 — Testes de `aplicar_conta_valor` e `filtrar_janela_recente` (ST-T1)

**Resultado registrado:** `TestAplicarContaValor` (`tests/test_kpis_detalhes_cards.py`) já tinha 3 testes cobrindo a cláusula antiga (`conta_valor`); adicionados +6: cláusula `TIPO OPER.` zera `VALOR` mesmo com `conta_valor=True` (o caso mais importante — comportamento novo da ST-03), valor fora de `TIPOS_OPER_EMISSAO` é preservado, as duas cláusulas são cumulativas e independentes, ausência de `VALOR`/`TIPO OPER.` não quebra, df vazio não quebra.

- **`filtrar_janela_recente` não chama `pd.to_datetime` internamente** — diferente de `filtrar_ultimo_dia` (que faz `pd.to_datetime(errors= "coerce")` antes de comparar), `filtrar_janela_recente` compara `df["DATA_CADASTRO"] >= corte` cru, assumindo que o loader já entrega datetime. Confirmado lendo o código (não estava óbvio pelo nome/uso). Os testes usam objetos `datetime` reais na coluna — strings ISO quebrariam a comparação com `TypeError`. Já estava documentado na premissa da ST-03, mas vale reforçar para quem for reusar a função fora do pipeline atual.
- **Não dupliquei os 3 testes já existentes** de `TestAplicarContaValor` (cobriam só a cláusula `conta_valor`) — apenas complementei com a cláusula `TIPO OPER.` e os casos de borda que faltavam.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-05-decomposicao-obter-kpis-periodo-isp"></a>

### 2026-08-05 — `obter_kpis_periodo` decomposta em seis funções (ISP, ST-01)

**Resultado registrado:** Seis funções cacheadas + uma pura, todas em `kpis/gerais.py`: | Função | Devolve | Par de chaves | |---|---|---| | `obter_kpis_gerais_periodo` | `Dict` | `_kpis_gerais_cache/_chave` | | `obter_kpis_pipeline_periodo` | `KpisPipeline` | `_kpis_pipeline_cache/_chave` | | `obter_medias_periodo` | `Dict` | `_medias_cache/_chave` | | `obter_medias_organizacao_periodo` | `Dict[str, float]` | `_medias_organizacao_cache/_chave` | | `obter_metas_prod_diarias_periodo` | `List[Dict]` | `_metas_prod_diarias_cache/_chave` | | `obter_kpis_qtd_periodo` | `List[Dict]` | `_kpis_qtd_cache/_chave` | | `serie_diaria_pago` | `Optional[list]` | — (sem cache) | **Removidos:** `obter_kpis_periodo` e o NamedTuple `KpisPeriodo`.

- **Por que `medias` e `medias_organizacao` separadas, se ambas são "médias"?** Sensibilidade de escopo. `obter_medias_periodo` só recebe frame **pós-RLS**; `obter_medias_organizacao_periodo` recebe `df_full`/`df_sup_full` **pré-RLS de propósito**. Com as duas no mesmo call site, auditar "quem toca dado fora do escopo do perfil" vira leitura de nome de função, não de corpo de função. Agrupá-las esconderia exatamente o que mais precisa ficar visível. O aviso do docstring antigo ("deles não sai nenhuma linha para a tela, só médias e contagens agregadas") foi preservado literalmente.
- **Por que `analise` e `cancelados` juntas (`KpisPipeline`), se ISP pediria separá-las?** Nenhum consumidor pede só uma, e `calcular_kpis_cancelados` já depende de `df_analise`. Separar criaria dois pares de chaves para dado sempre consumido em bloco — custo de manutenção sem ganho de ISP real. ISP é sobre não *obrigar* o cliente a depender do que não usa; aqui todo cliente usa as duas.
- **`du_total` via chamada interna, não via parâmetro.** `metas_prod_diarias` e `kpis_qtd` precisam do `du_total`, que só nasce dentro do grupo "gerais". Passá-lo por parâmetro criaria um contrato de **ordem implícito** no call site ("chame gerais antes, senão passa zero") — justamente o acoplamento que a decomposição quis remover. As duas chamam `obter_kpis_gerais_periodo` internamente: mesmo `session_state`, mesma `_chave_kpis`, logo **cache hit** se `app.py` já a chamou no mesmo rerun (medido: 0 recálculos no segundo rerun). Preço: as duas aceitam `df_metas`/`dia_atual`/`df_sup` sem usá-los diretamente — documentado no docstring de cada uma.
- **`obter_kpis_qtd_periodo` mistura pós e pré-RLS de propósito.** Precisa de `df_full`/`df_sup_full` para `_ritmo_organizacao` (média DU de referência da região). Não é acoplamento acidental: é a mesma regra de negócio de sempre — ritmo comparativo exige a região inteira, não o escopo do usuário. Dali saem só a base agregada e o normalizador.
- **`serie_diaria_pago` sem cache.** Um `groupby` por dia sobre frame já em memória não paga mais um par de chaves em `session_state`.
- **Cache do pipeline gravado como `dict`**, com `KpisPipeline` construído na saída — precedente da ST-07 (cache remanescente de sessão viva com formato antigo falha alto em vez de virar `AttributeError` mudo).
- **`limpar_cache_kpis` com doze `pop` escritos por extenso**, não montados por prefixo em loop: auditoria de cache de KPI começa por `grep` do nome da chave, e nome montado em runtime some do grep.
- **`_kpis_cache`/`_kpis_chave` (par antigo) não são mais popados.** Numa sessão viva durante o deploy, o dict antigo fica órfão até a sessão morrer — ninguém mais o lê. Premissa a validar: aceitável em troca de não carregar código de legado que precisaria ser removido depois.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-05-drilldown-de-cards-extraido-para-pages-detalhes-cards"></a>

### 2026-08-05 — Drill-down de cards extraído para `pages/detalhes_cards.py` (ST-10)

**Resultado registrado:** Novo `render_drilldown_card(card_page, *, df, df_analise, df_cancelados, df_sup, du_decorridos, du_total, mes, ano, perfil)` no fim de `src/dashboard/pages/detalhes_cards.py`: botão de voltar + dispatch dos quatro casos (`em_analise`, `cancelados`, `media_consultor`, `media_loja`).

- **O `return` e o gate `pode_ver("cards_gerenciais", role)` ficaram em `main()`** — mesma linha da ST-06: o módulo renderiza, `app.py` decide *quando*. Alternativa descartada: a função retornar `bool` para `if render_drilldown_card(...): return`, que esconderia o short-circuit dentro de um valor de retorno.
- **A carga do detalhe de digitação migrou junto (não ficou em `main()`).** Três dos quatro ramos não a consomem; deixá-la fora obrigaria `main()` a carregar dado que só um ramo usa, ou a passar um DataFrame vazio. É o mesmo critério da ST-09 (dado que só um consumidor usa vive junto de quem o usa) — e o enunciado da ST já previa `mes`/`ano` entre os parâmetros.
- **`render_drilldown_card` e não `render_detalhe_*`.** O prefixo `render_detalhe_` está reservado às quatro páginas; esta é a roteadora. O sufixo `_card` casa com a chave de estado (`card_page`) e com a chave de permissão (`cards_drilldown`).
- **`card_page` posicional, resto keyword-only.** Acompanha o estilo do módulo (as quatro páginas são `*`-only) e deixa o call site legível sem repetir `card_page=_card_page`.
- **Não usei o walrus (`if _card_page := ...`) sugerido no enunciado.** Não há nenhum `:=` no codebase hoje; manter as duas linhas atuais deixa o diff mínimo e não estreia idioma novo numa ST de extração mecânica. Se o time quiser adotar, é decisão à parte.
- **Chave desconhecida renderiza só o botão de voltar** (nenhum `else` com erro). É exatamente o comportamento anterior — a cadeia `if/elif` sem `else` já era assim. O fail-closed real está a montante (`_CARDS_VALIDOS` na promoção do query param).
- **O botão "← Voltar ao Dashboard" continua sem `key`** — mesma justificativa da ST-06: o outro botão de mesmo rótulo (página de Config) nunca renderiza no mesmo run, e o ID auto-gerado depende dos parâmetros do widget, não do arquivo de origem.
- **Docstring do módulo atualizada** para dizer que o dispatch agora mora nele (a nota de permissões continua válida e não mudou).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-05-kpis-periodo-isp-call-site"></a>

### 2026-08-05 — Call site de KPIs: 6 funções por grupo e cálculo adiado

**Resultado registrado:** Import: `obter_kpis_periodo` → as 6 `obter_*_periodo` + `serie_diaria_pago`. `calcular_kpis_analise` e `limpar_cache_kpis` seguem como estavam.

- **Por que o Ponto B fica DEPOIS dos dois early-returns, e não junto do Ponto A?** Entre os dois pontos existem dois `return`: a view de pontuação (`dashboard_view == "pontuacao"` → `render_dashboard_pontuacao`, que recebe só `kpis`) e o drill-down de card (`card_page` setado → `render_drilldown_card`, que lê só `kpis["du_total"]`). Nenhum dos dois consome os outros cinco grupos.
- **Por que o Ponto B fica dentro do `if pode_ver("cards_gerenciais", role)` e não fora dele?** É o único lugar depois dos dois `return` — o segundo deles mora dentro desse `if`. Hoje a matriz de permissões dá `cards_gerenciais` a **todos** os cinco perfis, então nenhum caminho de render perde variável; foi verificado por `grep` que nada referencia esses nomes depois do bloco.
- **`serie_diaria_pago` entra no Ponto B mesmo sendo pura e sem cache.** Ela é barata, mas só alimenta `render_kpis_reforma`; deixá-la no Ponto A faria a pontuação e o drill-down pagarem um `groupby` por dia à toa, contrariando a intenção da mudança.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-05-periodo-extraido-para-ui-sidebar"></a>

### 2026-08-05 — Bloco "Período" extraído de `main()` para `ui/sidebar.py` (ST-11)

**Resultado registrado:** Novo `render_periodo(*, on_refresh) -> tuple[int, int]` em `src/dashboard/ui/sidebar.py`, com o bloco inteiro. Única função de render do módulo que devolve valor — `ano`/`mes` governam o resto de `main()` (carga dos frames, header, chaves de cache), então voltam pelo `return` e não por `session_state`.

- **O callback `on_refresh` existe por causa de um ciclo de import.** A correção "óbvia" — a sidebar importar as duas funções de limpeza — é impossível: `tabs/produtos.py` já importa `ui/sidebar.py::aplicar_filtros_ui`, então `ui/sidebar` → `tabs/produtos` fecharia o ciclo (e `app.py` importa `tabs.produtos` **antes** de `ui.sidebar`, então quebraria no boot, não num caso de borda). Descartei o import tardio dentro do handler do botão: esconde a dependência e mantém a sidebar sabendo *quais* módulos têm cache.
- **`_periodo_carregado` continua removido pelo nome, em `app.py`.** É estado do próprio `main()` (trava do skeleton da primeira carga), não de um módulo dono — não ganhou função dedicada, conforme o enunciado.
- **As funções de limpeza foram criadas (não simplifiquei para um pop-list migrado).** O enunciado dava liberdade para simplificar, mas a ST-09 já pagou um bugfix por isso: `_df_ano_ant_*` nasceu no lazy-load e só entrou no botão depois, por correção manual (`40a0999`). Movido para a sidebar, o pop-list ficaria **mais** longe de quem cria as chaves, não menos. Custo real: 2 funções de 3 linhas.
- **`_PREFIXOS_COMPARATIVO` alimenta carga E limpeza.** Os dois call sites de `_carregar_mes_comparativo` passaram a usar `_PREFIXO_MES_ANT` / `_PREFIXO_ANO_ANT` em vez de literais. É o que torna estrutural a correção acima: um terceiro comparativo passa a ser limpo de graça, sem ninguém lembrar do botão.
- **`limpar_cache_kpis` recebe `session_state`**, como `obter_kpis_periodo`: nenhum módulo de `kpis/` importa Streamlit no topo, e assim a função é testável com um `dict` comum.
- **`MESES_PT_TITULO` derivado, não escrito à mão.** Escrever a segunda lista capitalizada em `settings.py` recriaria o problema num arquivo novo. Derivar de `MESES_PT` torna a divergência de grafia impossível. Fecha o follow-up de [2026-04-a-07-consolidado.md#2026-07-30-gestao-intervalo-de-datas](2026-04-a-07-consolidado.md#2026-07-30-gestao-intervalo-de-datas) ("migrar `_MESES_PT` de header.py e o dict inline de app.py — 3 cópias hoje"), que pedia a migração quando alguma cópia fosse tocada.
- **⚠️ Mudança visível de comportamento (única):** o mês 3 no selectbox agora aparece como **"Março"**, não "Marco". Era a divergência entre as cópias; o breadcrumb do header já escrevia "Março" no mesmo rerun, e o próprio rótulo do expander já é "Período". Não há como deduplicar mantendo as duas grafias.
- **`from datetime import datetime` subiu para o topo de `sidebar.py`.** O `from datetime import datetime as _dt` local só existia porque `app.py` já tinha `datetime` no escopo do módulo; no módulo novo não há colisão.
- **Nada além do bloco mudou em `main()`.** A ST não autorizava reorganizar a lógica em volta da chamada.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-05-registro-unico-de-abas-ocp"></a>

### 2026-08-05 — Registro único de abas em `main()` (Fase 2 — OCP)

**Resultado registrado:** `_AbaNav(NamedTuple)` no topo de `app.py` (seção de helpers de `main()`): `permissao`, `rotulo`, `icone`, `render`. O `render` é um callable de **aridade zero**.

- **`NamedTuple` em vez de tupla crua, dataclass ou dict de dicts.** Precedente da casa (`DadosPeriodo`, `KpisPeriodo`); com 3 dos 4 campos `str`, posição sozinha é frágil. Dict de dicts perderia o autocomplete e não é usado em lugar nenhum do projeto.
- **Lambda para 7 abas, `def` local para 2.** Não é escolha estética: Rankings e Gestao têm *statements* (atribuição, `def` aninhado) antes da chamada, e lambda não aceita statement. Inliná-los na lista de argumentos caberia sintaticamente, mas enterraria os comentários que explicam por que os universos passam por `aplicar_rls`.
- **O registro é local a `main()`, não módulo.** Foi decisão do enunciado, e a closure é o que a viabiliza: sem ela, um registro no escopo do módulo obrigaria a criar um objeto de contexto com ~17 campos só para atravessar a fronteira. O custo é `app.py` **crescer** 81 linhas — a Fase 1 encolhia, esta ST não.
- **`renders_aba` e `icones_aba` são montados a partir das 9 entradas, não só das visíveis.** Idêntico ao comportamento anterior (o `if/elif` também não checava permissão; o gate está — e continua — em `options` do `st.pills`). Montar só as visíveis seria um pouco mais fail-closed, mas mudaria um caminho hoje inalcançável, e a validação mostrou por quê ele é inalcançável: o `st.pills` **descarta** valor de `session_state` fora de `options` e cai no `default` (provado com `nav_principal` forjado para `"Gestao"` num supervisor). Se algum dia o gate mudar de lugar, essa é a linha a revisitar.
- **Sem `else` no despacho.** `dict.get` + `if is not None` reproduz exatamente o "nenhum ramo casou" anterior. Nenhum `st.warning` novo.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-05-testes-obter-por-funcao-isp"></a>

### 2026-08-05 — `TestObterKpisPeriodo` substituída por 6 classes por função (ST-03)

**Resultado registrado:** Import: `KpisPeriodo`/`obter_kpis_periodo` → `KpisPipeline` + `PRODUTOS_DASHBOARD` + as 6 `obter_*_periodo`.

- **Builders como funções simples, não fixtures, para os kwargs.** Os 3 DataFrames "grandes" (escopo A/B, metas produto) viraram `@pytest.fixture` no módulo (reuso automático em todas as classes do arquivo, sem repetir a definição); os kwargs-dict por função **não** viraram fixture porque cada teste varia `df`/`perfil`/`role` em combinações diferentes (mesma função poderia receber 4 combinações distintas até no mesmo teste) — fixture fixa o valor por execução do teste, função simples deixa parametrizar. Precedente já existente no repo: `_prep` em `test_ui_tables.py` e `_set_perfil` em `test_rls_cancelados.py` são funções módulo-level, não fixtures.
- **`TestLimparCacheKpis` como classe própria**, não distribuída dentro das 6 outras. A subtarefa listava os testes de `limpar_cache_kpis` junto da antiga `TestObterKpisPeriodo`, mas essa função é testada por direito próprio (`limpar_cache_kpis` é pública, testada com sua própria classe pela convenção `Test<NomeDaFuncao>` do projeto) e o teste é inerentemente cross-cutting (chama as 6 para provar que uma única função esquece todas) — não cabia em nenhuma das 6 sem favorecer uma arbitrariamente.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-06-plano-clt-consignado-emissao-seguros"></a>

### 2026-08-06 — Plano: contadores CLT/Consignado em "Emissão e Seguros — Análise Regional"

**Resultado registrado:** Localizada a seção alvo: `src/dashboard/tabs/produtos.py:792-814` (`sac.divider` + `st.tabs` sobre `_PRODS_QTD`, linhas 51-99), renderizada por `_render_produto_regional` (linha 284). O mask builder atual (linhas 336-344) só suporta `tipo_oper` (`.isin()`) OU `subtipo` (match único) — **não** suporta `categoria_codigo`, `SUBTIPO.isin([...])` (múltiplos valores) nem `BANCO`. Precisa ser estendido, não só receber novos itens de config.

- **BANCO para o filtro BMG/Help = `BANCO.isin(["BMG", "HELP"])`.** Confirmado diretamente pelo usuário. Ressalva registrada durante o planejamento: `"HELP"` aparece dezenas de vezes no codebase como prefixo de **nome de loja** (`HELP BANGU`, `HELP CAMPO GRANDE`, migrations 050/062) — não confundir a coluna `LOJA`/nome do PDV com a coluna `BANCO` ao implementar o filtro. O dado de teste em `tests/test_kpis_detalhes_cards.py:673,687` que mostrava `"HELP"` como valor de `BANCO` era fixture sintética, mas bateu com a confirmação do usuário.
- **Escopo restrito à Análise Regional.** Os novos contadores **não** vão para o card-resumo "Emissão e Seguros" (`kpi_cards.py`) nesta etapa — só para as abas em `produtos.py`. Motivo: CLT e Consignado já têm cards de meta em R$ no resumo; adicionar contagem ali seria escopo extra/possível redundância, decisão de produto adiada.
- **Toggle BMG/Help vive dentro das abas CLT e Consignado** (revisado em 2026-08-06 — inicialmente previsto só para Consignado) e afeta **somente o número total** exibido em cada aba — não repropaga para tabelas detalhadas de loja/região dentro das mesmas abas (nessa primeira versão).
- **Rótulos propostos (não confirmados ainda):** "CLT" e "Consignado (Novo/Refin)", consistentes com os rótulos já usados nas abas existentes (Super Conta, BMG Med, Vida Familiar). Confirmar ao implementar.
- Query read-only sobre `v_contratos_dashboard` (base completa de pagos) confirmou/ajustou premissas:
- **`categoria_codigo` de CLT é derivado, não vem do banco.** As linhas `TIPO_PRODUTO='CLT'` só viram `CONSIG_PRIV` via `_preencher_categoria_fallback` (`loaders.py:219-273`). O filtro `categoria_codigo == "CONSIG_PRIV"` só é válido **no DataFrame do app**, nunca em SQL direto.
- **`CONSIG_ITAU` e `CONSIG_C6` têm 0 linhas hoje** — todo consignado chega como `CONSIG_BMG` no ETL, independente do banco real. Manter os 3 no `.isin()` é inofensivo (robusto a mudança futura do ETL); a distinção de banco existe só na coluna `BANCO`.
- **`HELP` nunca ocorre como `BANCO` em CLT nem em Consignado.** Valores reais de `BANCO` nessas categorias: `BMG`, `C6 BANK`, `ITAU-360`, `MASTER`, `VCTEX`. `HELP` (40k+ linhas na base) só aparece em CNC / CNC 13º / Antecipação de Benefício / CPT — categorias fora do escopo desta feature. **Decisão do usuário: manter `BANCO.isin(["BMG","HELP"])` mesmo assim** (sem efeito prático hoje, preparado para o caso de um dia existir CLT/Consignado via Help) — rótulo do toggle continua "BMG/Help".
- **Normalização necessária.** A base não é uniformemente maiúscula (`Portabilidade` × `PORTABILIDADE` convivem em `SUBTIPO`/`TIPO_PRODUTO` em outros pontos). Todos os filtros (`SUBTIPO`, `BANCO`) devem aplicar `.astype(str).str.strip().str.upper()` antes de comparar — mesmo padrão já usado em `loaders.py:1665-1670` (Super Conta) e `_PORTAB_BANCO_TO_CONSIG` (`loaders.py:110-119`).
- **93 linhas de CLT têm `TIPO OPER. = 'Seguro Prestamista'`.** Achado não previsto no escopo original. **Decisão do usuário: excluir essas linhas do contador de CLT pago** — CLT pago passa a ser `categoria_codigo == "CONSIG_PRIV" & TIPO OPER. normalizado != "SEGURO PRESTAMISTA"`.
- **Risco anotado, não bloqueante:** `MARGEM COMPLEMENTAR` (~925 linhas, ~8% do consignado) fica fora do contador Novo/Refin por não ser nem Novo nem Refin — comportamento consistente com o pedido original (só Novo+Refin contam), não precisa de decisão adicional.
- **Risco anotado, não bloqueante:** `ITAU-360` (valor real de `BANCO`) não está listado em `_PORTAB_BANCO_TO_CONSIG`, que só reconhece `ITAU`/`ITAÚ`/variações com espaço — divergência preexistente com `business-rules.md:21-26`, sem impacto nesta feature, mas vale um follow-up separado.
- **Especificação final do filtro** (para a ST-02 implementar):
- Ordem de aplicação: categoria → subtipo/tipo-oper → banco (quando a flag estiver ativa). Guardar cada acesso de coluna com `if col in df.columns`, seguindo o padrão já usado em `_render_produto_regional` (`produtos.py:336-352`).
- Arquivo tocado: `src/dashboard/tabs/produtos.py` (só ele).
- **Mask builder extraído para `_mask_subtab(df, sub)`** (módulo-level, junto de `_contar_por_regiao`). Antes era um `if/else` inline dentro de `_render_produto_regional` que aceitava `tipo_oper` **ou** `subtipo`. Agora combina por **AND** os critérios presentes no dict de subtab: `tipo_oper` (isin cru), `subtipo` (== normalizado), `categoria` (`categoria_codigo.isin`), `subtipos` (`SUBTIPO.isin` normalizado) e `excluir_tipo_oper` (`~TIPO OPER..isin` normalizado). `_norm`, `_mask_falsa` e `_mask_banco` são helpers novos do mesmo módulo.
- **`tipo_oper` continua sem normalização** — de propósito. Os rótulos de `_PRODS_QTD` ("CARTÃO BENEFICIO", "Venda Pré-Adesão", "BMG MED", "Seguro") batem 1:1 com o dado; normalizar mudaria a contagem das 4 abas antigas (ex.: "Seguro" passaria a casar com "SEGURO PRESTAMISTA" se alguém trocasse `==` por comparação normalizada frouxa).
- **Coluna ausente zera a contagem**, inclusive para `excluir_tipo_oper`: sem `TIPO OPER.` não dá para provar a exclusão do Seguro Prestamista, e total silenciosamente inflado é pior que zero. Mantém o comportamento defensivo que já existia.
- **Coluna "Análise" virou opcional.** Aba que não declara `col_dig_tipo` nem `col_dig_subtipo` (as duas novas) recebe `df_dig` só com as chaves de merge — o `col_exib` já filtrava por coluna existente, então a coluna some sozinha. Decisão: CLT/Consignado **não** ganham contagem de digitados nesta versão (não estava na especificação); se fizer sentido depois, é só acrescentar a chave na config.
- **Total + toggle**: `_render_total_produto` desenha `st.columns([1, 2])` com `st.metric("Propostas pagas", …, help=…)` à esquerda e o `st.toggle("Somente BMG/Help", key=…)` à direita. O widget é instanciado **antes** do `st.metric` (a coluna é container: ordem de execução não muda o layout) porque o valor da flag entra na conta. Só renderiza para cfg que declara `total_label` — as 4 abas antigas ficam visualmente idênticas.
- **Chaves de `session_state`**: `prod_qtd_clt_bmg_help` e `prod_qtd_consig_bmg_help` (uma por aba, independentes). Não há cascata a resetar — o toggle é binário e suas opções nunca somem do recorte, ao contrário do selectbox de `_filtrar_detalhamento`.
- **Divergência assumida (registrada, não é bug):** o total conta sobre `df_p` (frame já sem supervisores) **sem** depender de `REGIAO`/`LOJA` preenchidos; as tabelas usam `groupby(["REGIAO","LOJA"])`, que descarta linha sem região. Com linha órfã, o total do topo fica ≥ soma dos totais das tabelas.
- **Rótulos confirmados na implementação:** abas "CLT" e "Consignado (Novo/Refin)"; KPI "Propostas pagas" (a aba já nomeia o produto); toggle "Somente BMG/Help".
- Validação (a suíte formal é a ST-03):
- Script de não-regressão comparando `_mask_subtab` contra uma cópia do builder antigo, para as 4 abas antigas × 4 frames (completo, sem `TIPO OPER.`, sem `SUBTIPO`, vazio): máscaras **idênticas**.
- Máscaras novas sobre fixture sintética: CLT ignora as duas grafias de Seguro Prestamista; Consignado pega NOVO/`"refin "` e descarta `PORTABILIDADE` (categoria) e `MARGEM COMPLEMENTAR`; flag BMG/Help mantém `"Help"`/`"bmg "` e corta `C6 BANK`.
- Render headless (`streamlit.testing.v1.AppTest`) das 6 abas em perfil regional e `gerente_comercial`, incluindo os cenários de frame vazio e de produto sem nenhuma linha: sem exceção, toggle altera só o KPI (Consignado 3 → 2), tabelas inalteradas.
- `.venv/bin/ruff check src/ app.py` limpo; `pytest tests/` 436 passed.
- Arquivo criado: `tests/test_tabs_produtos.py` (novo — não havia testes para `src/dashboard/tabs/produtos.py`; `tests/test_kpis_produtos.py` já existente testa um módulo diferente, `src/dashboard/kpis/produtos.py`).
- 20 testes, 4 classes (`TestNorm`, `TestMaskFalsa`, `TestMaskSubtab`, `TestMaskBanco`), marker `unit`, seguindo a convenção de `tests/test_tabs_analiticos.py` (precedente mais próximo: também testa helper puro de um módulo `tabs/*.py`).
- Testado diretamente via import (`_norm`, `_mask_falsa`, `_mask_subtab`, `_mask_banco`, `_BANCOS_BMG_HELP`, `_PRODS_QTD`) — sem `AppTest`/Streamlit, a lógica é pandas puro.
- **Não-regressão das 4 abas antigas**: em vez de dicts sintéticos, os testes buscam a config real de `_PRODS_QTD` por rótulo (`_cfg("Emissão")["subtabs"][0]`, etc.) e usam o valor exato de `tipo_oper`/`subtipo` do config para montar o DataFrame — mais robusto a mudança de rótulo do que hardcodar a string acentuada duas vezes. Confirma que `tipo_oper` continua **sem** normalização (case-sensitive) e que `subtipo` continua normalizado.
- **Caso mais importante coberto**: `test_consignado_exclui_portabilidade_mesmo_com_subtipo_novo_refin` — linha com `categoria_codigo="PORTABILIDADE"` e `SUBTIPO` em `["NOVO","REFIN"]` não conta, provando que o filtro por `categoria_codigo` já exclui Portabilidade/Refin-da-Portabilidade sem lógica extra.
- **Defensivo**: testado que a ausência de `TIPO OPER.` não quebra `_mask_subtab` com `excluir_tipo_oper` (usando a config real de CLT) e, isoladamente, que cada um dos outros 4 critérios (`tipo_oper`, `subtipo`, `categoria`, `subtipos`) zera sozinho quando a coluna correspondente falta.
- `.venv/bin/python -m pytest tests/` → **456 passed** (20 novos + 436 pré-existentes), 1 warning pré-existente e não relacionado (`test_ui_tables.py::TestFormatacaoDatas::test_codigo_parecido_com_data_nao_e_convertido`). `.venv/bin/ruff check tests/test_tabs_produtos.py` → limpo.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-06-popover-consultor-cortado-bug-upstream"></a>

### 2026-08-06 — Popover do filtro de Consultor corta a última opção (bug upstream, resolvido via upgrade do Streamlit)

**Resultado registrado:** Diagnosticado (sem browser tooling — via prints de DevTools que o usuário coletou a pedido) que a causa **não é falta de `max-height`/ `overflow` em CSS**. É um bug de posicionamento no próprio Streamlit 1.60 (frontend usa `react-aria-components` para `st.selectbox`, não mais BaseWeb).

- **Por que não uma correção de CSS?** O offset errado (`translate(20px, 853px)`) é calculado em JavaScript pelo próprio Streamlit a cada abertura do dropdown, com base em quão fundo o campo está dentro do scroll da sidebar. CSS `!important` não recalcula esse número — só sobrescreve propriedades estáticas. Forçar uma posição fixa via CSS quebraria outros dropdowns do app que hoje funcionam bem (ex.: campos mais no topo da sidebar).
- **Por que não patchear via JS injetado?** `st.markdown(..., unsafe_allow_html=True)` sanitiza `<script>` tags (Streamlit não executa). Rodar JS arbitrário exigiria `st.components.v1.html` (iframe, sandboxing complica manipular o DOM pai) — desproporcional para esse bug e fora do escopo sem aprovação explícita.
- **Caso relacionado já corrigido pelo Streamlit:** [issue #9387](https://github.com/streamlit/streamlit/issues/9387) / [PR #16087](https://github.com/streamlit/streamlit/pull/16087) descreve e corrige exatamente essa classe de bug — mas para `st.popover`, não para o `ComboBox` usado por `st.selectbox` (componentes diferentes no frontend do Streamlit). A correção não se aplica ao nosso caso.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-10-evolucao-du-regiao-pre-rls"></a>

### 2026-08-10 — Comparativo regional de Evolução Média DU ignora RLS de propósito

**Resultado registrado:** `_carregar_mes_comparativo` agora também cacheia um snapshot **pré-RLS** do mês de comparação (`<prefixo>_cache_full`), no mesmo espírito do `df_full` que o mês atual já tinha (padrão existente em `app.py` / `obter_medias_organizacao_periodo`).

- **Causa raiz real:** não era falta de bypass de RLS — o "Mês Atual" (`df_full`) já era pré-RLS. O problema estava só no "Mês Anterior" (`df_ant`), carregado por `_carregar_mes_comparativo`, que sempre aplicava `aplicar_rls`. Para um perfil `gerente_comercial`, isso zerava (não apenas ocultava) o "Mês Anterior" de toda região que não fosse a dele — `calcular_evolucao_media_du` faz `serie_ant.get(regiao, 0)`, então região ausente vira R$0 / 0% de evolução, não um erro visível.
- **Por que não tornar `df_ant` sempre pré-RLS?** — esse mesmo frame alimenta o gráfico "Análise Completa de Produtos" (`criar_grafico_produtos`, mais abaixo na aba), que precisa continuar respeitando o escopo do perfil. Só o bloco `pode_heatmap` (Comparativo Regional) precisa da versão organização-inteira.
- **Por que reaproveitar o cache em vez de nova query?** — `consolidar_dados` já é chamado uma vez por `_carregar_mes_comparativo`; o frame pré-RLS é só uma referência anterior ao `aplicar_rls`, sem custo adicional de Supabase.
- **Escopo do bypass:** só agregados por região chegam à tela a partir desse frame (soma de `VALOR` por `REGIAO` / dias úteis) — nenhuma linha crua, mesma garantia documentada em `obter_medias_organizacao_periodo` (`src/dashboard/kpis/gerais.py`).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-10-fix-evolucao-du-regiao-mes-comparativo"></a>

### 2026-08-10 — Fix: comparativo "Mês Anterior" zerado por região no painel Evolução Média DU

**Resultado registrado:** `_carregar_mes_comparativo` (`produtos.py`) agora cacheia, em paralelo ao `<prefixo>_cache` pós-RLS, um snapshot **pré-RLS** (`<prefixo>_cache_full`) do mesmo mês — mesma ideia do `df_full` que `app.py` já mantém pro mês atual (`app.py:391-399`), sem query extra (só guarda a referência ao frame antes de `aplicar_rls`).

- **Por que isso é seguro (não é bypass de RLS):** o lado "Mês Atual" do mesmo painel já usava `df_full` (pré-RLS) desde antes desta mudança — o painel é uma comparação **entre regiões**, propositalmente cross-perfil. O bug era a **assimetria**: só um lado do comparativo ficava pré-RLS. `calcular_evolucao_media_du` (`src/dashboard/kpis/regioes.py:283`) só devolve `groupby("REGIAO")` agregado — Região/Mês Anterior/Mês Atual/% Evolução + linha TOTAL — nunca contrato ou consultor individual, então nenhuma linha crua vaza para um perfil que não deveria vê-la.
- **Sintoma antes do fix:** para `gerente_comercial`, toda região que não fosse a sua aparecia com "Mês Anterior" = 0, inflando ou zerando o `% Evolução` de forma incoerente (ex: -100% ou "N/A" para regiões alheias, mesmo com produção real no mês anterior).
- **Escopo desta correção:** só o painel "Evolução Média DU por Região" (`render_tab_produtos`, chamada a `calcular_evolucao_media_du`). Não mexe em nenhuma outra tabela/KPI da aba Produtos — as demais seguem 100% pós-RLS.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-08-11-acelerador-combinado-reconquista-cobranca-consignavel"></a>

### 2026-08-11/12 — Acelerador combinado (Reconquista + Cobrança Consignável): implementação completa

**Resultado registrado:** `_por_consultor_reconquista(clientes)` — espelho de `_por_loja_reconquista` agrupando por `consultor` (mesma base elegível, mesmos 3 estados).

- **Threshold do deflator não é mais hardcoded.** Antes: `acelerador <= 2` em Python. Agora: `faixa_agregada["is_deflator"]`, resolvido pela RPC contra a tabela configurável — se a faixa negativa mudar no banco, a barra acompanha sozinha.
- **`DROP FUNCTION` antes do `CREATE OR REPLACE`** na 066: `CREATE OR REPLACE` não altera tipo de retorno de função existente. Mesma razão para `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` ao lado do `CREATE TABLE IF NOT EXISTS`.
- **`acelerador_no_escopo` continua `True` para supervisor.** A restrição "só consultor" na barra-resumo é de **apresentação** (soma da equipe, prêmio é por consultor individual); a contagem e a tabela `por_consultor` seguem valendo para os dois perfis.
- **`faixa_agregada = None` quando não há faixa**, nunca uma faixa default — mesmo contrato de "sem linha = recurso desligado" da RPC.
- **Por que a contagem não deriva mais de `por_consultor`**: os dois passaram a ter gates diferentes (`por_consultor` vazio por design para admin/gestor/gerente_comercial); somar a partir dele sempre daria 0 pra esses perfis. Para consultor/supervisor os dois ainda batem, porque derivam do mesmo `aplicar_rls(carregar_cobranca_consignavel(...))`.
- **Por que o vazamento de inativos não era bug de cache/RLS**: `carregar_consultores_ativos` já excluía a consultora desligada corretamente — o bug estava na composição do universo da tabela (lógica de merge), não na fonte de "ativos". "Atualizar dados" não resolvia porque os dados já estavam certos.
- **Trade-off aceito no fix de inativos**: consultor ativo cujo nome só aparece em `rec`/`cobr` (nunca no roster, ex.: cadastro atrasado em relação ao upload do angry-man) deixa de aparecer na tabela. Julgado correto — fonte de verdade de "quem é ativo" é o cadastro, não "quem produziu" ([[project_universo_consultores_vai_e_vem]]).
- **Período da Cobrança Consignável é `(mes, ano)` da apuração**, sem a defasagem da reconquista — confirmado intencional (ver "Fechamento de decisões" acima).
- **Filtro server-side por `periodo_id`, não por range de data** — índices de data foram reduzidos nas migrations 055/060 (compute Nano). Mês reconferido no frame (`DATA.dt.month/year`) como defesa contra erro do ETL no `periodo_id`.
- **`_norm_texto` replicado em vez de importar de `tabs/produtos.py`** — camada de dados não depende de UI (`architecture.md`). Conjunto de bancos aqui é mais estreito que a flag "BMG/Help" de Produtos: HELP não entra.
- **Comparação por tolerância (0,005)** entre VLR BRUTO e VLR BASE evita ruído de float; `valor_bruto` ausente neutralizado com `fillna(VALOR)` (mesmo efeito do `COALESCE` da view 065, defesa se a migration ainda não estiver aplicada).
- **RLS fora do cache** — `carregar_cobranca_consignavel` devolve dados globais; `aplicar_rls` só em `_por_consultor_acelerador`. Cachear pós-RLS envenenaria a chave entre perfis.
- **Equipe do supervisor derivada do escopo do perfil** (fail-closed do RLS), não de `carregar_supervisores()` (cadastro de RH, pode ser mais largo que o escopo concedido — seria vazamento).
- **Falha de RPC/coluna ausente degrada com `logger.exception`** (migrations 065/066 ainda não aplicadas) — aba renderiza com contagem 0/rótulo vazio, erro fica no log. Não é o padrão dos demais `_fetch_*` (que propagam); restrito a estes dois pontos.
- **Import direto de `excluir_supervisores` em vez de replicar**: a regra "camada de dados não depende de UI" é sobre `tabs/` (UI), não sobre `kpis/` — `loaders.py` já importa de `kpis/gerais.py` e `kpis/detalhes_cards.py`, sem risco de import circular.
- **Card agregado não é afetado pela exclusão de supervisor** — `totais["cobranca_consignavel"]` continua somando direto sobre RLS, sem passar por `universo`/`excluir_supervisores`: se o supervisor tiver contrato em nome próprio, ainda conta no total agregado (consistente com "Produção de supervisor — conta pro total, marcada, fora do ranking" em business-rules.md).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-12-aba-chat-ia-wiring-ui"></a>

### 2026-08-12 — Aba "Assistente IA": UI e wiring

**Resultado registrado:** `tabs/chat_ia.py` com `render_tab_chat_ia(contexto)`: divider `sac`, historico em `st.chat_message`, `st.chat_input` e spinner no padrao `:shimmer[...]` da casa.

- **A UI nao acrescenta a pergunta ao historico antes de chamar `responder`.** O briefing pedia isso, mas `agent.responder` ja monta `[*historico, {"role": "user", "content": pergunta}]` internamente e devolve o historico completo — pre-acrescentar duplicaria a pergunta no payload da Messages API e na tela. O codigo e a fonte da verdade.
- **Chave de validade da conversa tem SEIS componentes, nao cinco.** O briefing listava `(mes, ano, role, lojas, consultor)`; usamos os mesmos seis de `_chave_kpis` / `_chave_mes_comparativo`, incluindo o **escopo do perfil efetivo**. Sem ele, um admin em "Visualizar Como" alternando entre dois gerentes de mesmo `role` mantinha na tela texto calculado para o escopo do outro — exatamente o vazamento que a invalidacao existe para impedir. Segue o precedente de `tabs/produtos.py` (`_obter_perfil_efetivo()` lido dentro da aba).
- **Erro do agent vira `st.warning` separado, nao turno de conversa.** `responder` devolve o historico ORIGINAL quando falha (API ausente, rede, limite de turnos), entao o texto amigavel nao entra no historico. A aba detecta pelo tamanho (`len(novo) > turnos_antes`) e guarda o texto em `chat_ia_aviso`, limpo no proximo sucesso e no reset de escopo. Sem isso a pergunta sumiria sem explicacao.
- **O aviso de "conversa reiniciada" so aparece se havia conversa.** Comparar a chave contra `session_state` vazio dispararia o aviso na primeira visita a aba.
- **Icone `smart_toy`** (Material Symbols, validado em `ALL_MATERIAL_ICONS`) — `forum` le como forum de discussao.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-12-chat-ia-testes"></a>

### 2026-08-12 — Testes do chat de IA (tools + agent loop)

**Resultado registrado:** `test_chat_ia_tools.py` (19 testes): `ChatContext` sintético via helper `_contexto(**overrides)` (usa `NamedTuple._replace`); reusa os fixtures compartilhados `df_rank`/`df_metas_lojas`/`sem_feriados` de `conftest.py` em vez de criar novos. Monkeypatch de `carregar_universo_lojas`/`carregar_consultores_ativos`/ `consolidar_dados`/`aplicar_rls`/`aplicar_rls_supervisores`/ `aplicar_filtros_ui` sempre no namespace de `src.dashboard.chat_ia.tools` (não no módulo de origem), pois é lá que esses nomes são resolvidos em tempo de chamada.

- **`agent.py` testado com `construir_dispatch` inteiramente mockado**, não com as tools reais de `tools.py`. O laço de `responder` é o alvo do arquivo — dispatch, `tool_result`/`is_error`, limite de turnos, tool desconhecida — e usar as tools reais exigiria montar dados de KPI só para exercitar um mecanismo de orquestração que não depende deles. `tools.py` já tem sua própria suíte para a lógica de negócio.
- **`calcular_dias_uteis` NÃO é mockado** nos testes de `tool_comparar_entidades` (só `consolidar_dados`/`aplicar_rls`/ `aplicar_rls_supervisores`/`aplicar_filtros_ui`, como pedido). É cálculo de calendário puro — a fixture `sem_feriados` (já existente em `conftest.py`) neutraliza o único ponto que tocaria o Supabase (feriados). O teste `test_resultado_basico_bate_com_calculo_direto` chama `calcular_dias_uteis(2026, 2, 1)` diretamente para derivar o `du_dec_ant` esperado, em vez de hardcodar o valor — evita duplicar um número mágico que quebraria se o calendário/regra de feriados mudasse.
- **Confirmado por teste (não é bug):** `direcao="crescimento"` inclui entidades com `status="nova"` (loja/consultor que saiu de zero conta como "cresceu", sem `variacao_pct` calculável) e `direcao="queda"` inclui `status="descontinuada"` — comportamento deliberado descrito no próprio código (`tools.py`, comentário acima da máscara). Não foi tratado como bug.
- **`test_limite_nunca_excede_maximo`** usa 30 lojas (não um número menor) precisamente para provar que o clamp em `_LIMITE_MAXIMO=25` é aplicado de fato — com poucas entidades o `.head(limite)` não provaria nada mesmo se o clamp estivesse quebrado.
- Nenhum bug encontrado em `tools.py`/`agent.py` durante a escrita dos testes — código correto na primeira execução (24/24 passed sem ajuste de asserts após a primeira rodada, só o fix de lint E741).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-12-distribuicao-produtos-por-loja"></a>

### 2026-08-12 — Distribuição de Produtos: Top N → paginação + visão por Loja/Consultor

**Resultado registrado:** `calcular_distribuicao_produtos_por_loja(df)` nova em `kpis/produtos.py`, logo após `calcular_distribuicao_produtos`: mesmo pivot/máscaras, eixo `LOJA` em vez de `CONSULTOR`, **sem** `excluir_supervisores`. Guard-clause sem `"LOJA"` → `(DataFrame(), [], [])`. Colunas: `LOJA` | `REGIAO` (se existir) | valores (ordem alfabética) | `TOTAL` | aceleradores presentes (`BMG Med`, `Vida Familiar`, `Emissao`, `Super Conta`). Retorno idêntico em forma ao da versão por consultor — pluga direto em `exibir_tabela`.

- **Supervisor entra no total da loja, sem exclusão.** Decisão de negócio confirmada com o usuário antes da implementação; segue o precedente já documentado em [business-rules.md](../business-rules.md) § "Produção de supervisor — conta pro total, marcada, fora do ranking": supervisor nunca vira linha própria em nenhuma visão, mas sua produção soma no agregado de loja (igual ao card "Aceleradores").
- **`drop_duplicates("LOJA")` no merge de região, não do par `(LOJA, REGIAO)`.** Loja que troca de região no meio do período (vigência temporal SCD2, `loja_regiao_vigencia`) duplicaria a linha inteira com o par — a versão por consultor usa o par e tem esse bug pré-existente (ver follow-up).
- **Busca de consultor com key local (`dist_prod_busca_cons`), sem reaproveitar `_render_consultor_subselect`** (`ui/sidebar.py`): aquele grava em `session_state["ui_filtro_consultor"]`, filtro **global** que vazaria a seleção para o resto do dashboard.
- **Supervisor sem toggle nem busca** — decisão de negócio confirmada: sempre vê por consultor (equipe já pequena via RLS de loja).
- **`st.caption` de transparência** na visão por loja, avisando que o total inclui produção do supervisor — sem isso, alternar o toggle faz os números mudarem sem explicação aparente.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-08-13-aba-cobranca-consignavel"></a>

### 2026-08-13 — Nova aba "Cobranca Consignavel" em Analiticos

**Resultado registrado:** `_COLS_COBRANCA_CONSIGNAVEL` (loaders.py) ganhou `contrato_id` e `num_proposta` — mesmo padrao de `_COLS_CONTRATOS_PAGOS` — para dar Nº ADE as linhas da listagem.

- **Visivel ao consultor** (diferente de "Distribuicao de Produtos", oculta para esse perfil): a listagem é do próprio RLS-scoped do usuário — simétrico a "Propostas Pagas"/"Reconquista", que já são visíveis ao consultor. Cobrança Consignável premia o consultor individualmente, então ver as próprias propostas que contam faz sentido.
- **Mostra Valor + Valor Bruto**, não só Valor: é exatamente o par que define se a linha qualifica (`VLR BRUTO != VLR BASE`), útil para auditoria. Não mostra TIPO OPER./SUBTIPO — são constantes por construção do filtro (sempre CONTRATO NOVO/NOVO), sem valor informativo na tabela.
- **Vazio tratado de forma única** (não distingue "fora da vigência < 08/2026" de "vigente mas sem propostas no período"): mesma mensagem genérica de "sem dados", consistente com as abas irmãs (Propostas Pagas, Cancelados etc.) — evita complexidade extra sem ganho real para o usuário.
- **Sem novo fetch**: a Cobranca Consignavel já era calculada dentro de `carregar_reconquista` (RLS aplicado, TTL de cache já resolvido); bastou expor a variável que já existia, em vez de chamar `carregar_cobranca_consignavel` de novo a partir da UI (evitaria reaplicar RLS/refetch redundante).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-13-chat-ia-multi-provider-admin-only"></a>

### 2026-08-13 — Chat IA multi-provider (admin-only no lançamento)

**Resultado registrado:** `agent.py` foi refatorado para runtime agnóstico com loop manual de tool-use preservado, mantendo `tools.py` como única fonte de cálculo de KPI.

- **Aba visível para todos, uso só admin** — em vez de ocultar a aba por perfil, manteve-se visibilidade para comunicar roadmap dentro da própria interface.
- **Fallback separado da seleção por perfil** — provider principal vem do perfil; estratégia de fallback (`friendly_error`, `retry_same_provider_once`, `switch_provider_once`) é decisão isolada em chave própria.
- **Histórico canônico no agent** — a UI deixou de depender da forma nativa de um SDK específico, reduzindo acoplamento sem alterar a renderização existente.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-13-distribuicao-produtos-clt-consignado-toggle-banco"></a>

### 2026-08-13 — Distribuição de Produtos: contadores CLT/Consignado + toggle BMG/Help

**Resultado registrado:** `_mascaras_aceleradores(df)` (`kpis/produtos.py`): 4-tuple → 6-tuple, acrescentando `mask_clt` e `mask_consig`: **CLT** — `categoria_codigo == "CONSIG_PRIV"` **e** `TIPO OPER.` ≠ `SEGURO PRESTAMISTA` (normalizado). **Consignado** — `categoria_codigo ∈ {CONSIG_BMG, CONSIG_ITAU, CONSIG_C6}` **e** `SUBTIPO ∈ {NOVO, REFIN}` (normalizado; exclui Portabilidade/Margem Complementar automaticamente).

- **Coluna de quantidade chama-se `CLT (Qtd)`, não `CLT`.** `CONSIG_PRIV` tem `grupo_dashboard = 'CLT'` (`database/schema.sql:1242`), então o pivot de valor já emite uma coluna `CLT`. Nome repetido faria `pv_val.merge(pv_qtd)` gerar `CLT_x`/`CLT_y`, e os filtros `[c for c in ... if c in distrib.columns]` derrubariam **as duas** — R$ de CLT sumiria do TOTAL sem erro nenhum (reproduzido antes do fix). `CONSIGNADO` (valor) × `Consignado (Novo/Refin)` (qtd) não colidem, só CLT levou sufixo. Coberto por teste de regressão dedicado nas duas funções.
- **`mask_cred` (pivot de valor) não mudou** — CLT/Consignado já apareciam nas colunas de valor via `grupo_dashboard`; as colunas novas são só quantidade somada por cima, mesmo tratamento que Super Conta já recebe (conta em valor **e** em quantidade). Excluir de `mask_cred` teria removido receita real do TOTAL.
- **Filtro de banco no topo da função, não por coluna** — decisão explícita do usuário: o toggle aqui afeta **todos** os produtos (CNC, FGTS, Saque, aceleradores...), não só CLT/Consignado, diferente do toggle da Análise Regional (que só existe dentro das abas CLT/ Consignado). `BANCO` ausente + flag ligada zera a tabela inteira, mesma regra de "critério sem coluna zera a contagem".
- **`_BANCOS_BMG_HELP` duplicada, não importada** de `tabs/produtos.py:54` — importar da UI para a camada de KPI inverteria a direção de dependência entre camadas. Se a lista mudar, mudar nos dois lugares (comentário cruzado em ambos os arquivos).
- **Assimetria valor × quantidade é esperada, não bug**: no R$ da coluna `CLT` entra `Seguro Prestamista`, na `CLT (Qtd)` não; no R$ de `CONSIGNADO` entra `MARGEM COMPLEMENTAR`, na quantidade não.
- **`BANCO` ausente + flag ligada confirmado empiricamente** (não assumido): resultado é `DataFrame` vazio com só a coluna `TOTAL` (`colunas_moeda == ["TOTAL"]`, `colunas_numero == []`).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-14-producao-valor-bruto-cobranca-consignavel"></a>

### 2026-08-14 — Produção pelo VLR BRUTO em Cobrança Consignável

**Resultado registrado:** **Migration 067**: função `fn_eh_cobranca_consignavel` (critério único) + duas colunas ao final de `v_contratos_dashboard`: `is_cobranca_consignavel` e `valor_consolidado = CASE WHEN qualifica THEN GREATEST(valor_bruto, valor) ELSE valor END`. Bloco de validação com 8 queries de conferência.

- **Trocar a fonte de `VALOR` em vez de tocar os 40 consumidores.** A alternativa (coluna `VALOR_CONSOLIDADO` paralela, aplicada só nos KPIs de produção) deixaria ranking, ticket médio, metas e gráficos em `VLR BASE` — números divergentes entre abas, sem ninguém saber qual está certo. Como consequência aceita e confirmada, a **pontuação segue junto** (`pontos = VALOR × PTS`).
- **Critério em função SQL, não inline na view.** O predicado alimenta DUAS colunas derivadas; inline, ficaria escrito duas vezes e uma edição futura poderia atualizar só uma — produção subindo com a flag dizendo que não qualifica. Como função, as duas não têm como divergir, e alterar a regra vira `CREATE OR REPLACE FUNCTION` sem reescrever a view (evitando a restrição de ordem de colunas do `CREATE OR REPLACE VIEW`).
- ~~**`fn_eh_cobranca_consignavel` SEM `SET search_path = ''`**~~ — **REVERTIDO pela migration 069** (ver "Reversão do desvio de `search_path`" abaixo). O raciocínio original fica registrado porque a parte do `proconfig` continua verdadeira e não deve ser redescoberta do zero: a cláusula `SET` grava `pg_proc.proconfig` e o planner **recusa inlinear** função SQL com `proconfig` (`inline_function`, `clauses.c`). O que estava errado era a magnitude (ver abaixo), não o mecanismo. `PARALLEL SAFE` é obrigatório pelo mesmo tipo de razão e **segue valendo**: o default é `PARALLEL UNSAFE`, que desabilitaria plano paralelo em *toda* query da view.
- **`GREATEST` (nunca reduzir), decidido contra o literal da regra.** Se o `VLR BRUTO` vier menor que o `VLR BASE` (dado sujo do ETL), a produção não cai. A linha **continua** contando no contador — o critério de lá é `|bruto − base| > 0,005` em qualquer direção, então a contagem já em produção desde 08/2026 não mudou de comportamento.
- **Escopo só-pagos.** `v_contratos_em_analise`, `v_contratos_cancelados` e as RPCs `obter_digitacao_diaria*` seguem em `VLR BASE` — decisão de negócio, não limitação técnica (as duas views têm os joins necessários, se um dia for preciso estender).
- **Sem fallback defensivo em `_fetch_contratos_pagos`.** Um `try/except` que caísse para `valor` faria o dashboard exibir duas definições de produção conforme o estado do banco — o "engulir erro silenciosamente" que o `AGENTS.md` proíbe, em cima do número principal do negócio. Sem defesa o PostgREST devolve `42703` e o app quebra na carga, antes de qualquer usuário ver número errado (fail-closed). A janela é fechada pela ordem de deploy, e a 067 é semanticamente neutra enquanto `valor_bruto` for NULL. **Assimetria intencional** com `_fetch_cobranca_consignavel`, que *mantém* o `try/except`: lá o degradado é zero, o caso neutro documentado de um contador de acelerador — aqui não existe "produção neutra".
- **`VALOR_BASE` fica cru** — não recebe os zeramentos de `conta_valor=False` nem de emissão que o `VALOR` recebe em `_executar_consolidacao`. Precedente no próprio arquivo: `PONTOS` (taxa crua) convive com `pontos` (computado). Consequência: a invariante `VALOR >= VALOR_BASE` vale na camada de **fetch**, não no frame consolidado — é onde o teste a ancora.
- **Divergência aceita com `_preencher_categoria_fallback`.** O mapa `_TIPO_PARA_CATEGORIA` leva `CONSIG`/`CONSIG BMG` → `CONSIG_BMG` quando `produtos.categoria_id` é NULL; o SQL usa `cp.codigo` cru. Uma linha assim não recebe o uplift — subnotifica, nunca superestima. **Zero mudança no contador** (o frame da Cobrança Consignável nunca aplicou o fallback). Replicar o mapa em SQL foi descartado: recriaria a duplicação de regra em duas linguagens que a 067 existe para eliminar. Monitorado pela query 6 do bloco de validação.
- **Constantes `_BANCOS_COBRANCA_CONSIGNAVEL` e `_TOLERANCIA_VALOR` removidas** (autorizado): mantê-las criaria duas fontes do mesmo critério em duas linguagens, e o ruff não avisaria (F401 não pega constante de módulo).
- **Padrão de teste novo autorizado**: fake fluente de `_sb()` (`from_`/ `select`/`eq`/`order`/`limit` → `self`), isolado no arquivo novo. Sem ele não há como afirmar que o filtro é server-side, que é justamente a garantia central da mudança.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-15-caderno-headcount-deduplicado"></a>

### 2026-08-15 — Caderno: headcount deduplicado para produtividade

#### Problema

A migration 072 filtrava todas as linhas de `consultores` cujo status
começava por `ATIVO` e depois contava nomes distintos por loja. Como o RH
pode gravar uma nova linha para desligamento ou transferência sem remover a
linha ativa antiga, vínculos históricos continuavam no denominador da
produtividade.

Com os dados de 2026-08-15, a RPC publicada retornava 177 consultores para o
fechamento de junho. A mesma fonte, processada na ordem canônica do dashboard,
retornou 114; 30 lojas tinham diferença de headcount.

#### Correção

A migration 073 substitui `obter_caderno_fechamento` mantendo todo o contrato
da 072 e altera apenas a formação do headcount:

1. normaliza o nome (`trim`, espaços internos e caixa);
2. conserva um registro por nome, escolhendo o maior `updated_at`;
3. aplica o status ativo por prefixo, preservando o comportamento legado de
   status vazio;
4. exclui nomes presentes na lista global normalizada de supervisores;
5. exclui consultores do backoffice `VAI E VEM`.

O `loja_id` usado é o do registro mais recente, portanto um vínculo anterior
não continua contando na loja de origem.

#### Limitação temporal conhecida

`consultores` é uma fotografia do RH e não possui `periodo_id` nem vigência.
Assim, a migration replica exatamente o universo atual do dashboard, mas não
reconstrói qual era o headcount em uma competência passada. Para impedir que
uma atualização futura do RH altere um fechamento já publicado, o Caderno
deverá persistir o headcount no snapshot/versionamento do fechamento.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-08-15-colaboracao-codex-claude-devin"></a>

### 2026-08-15 — Colaboração entre Codex, Claude e Devin

**Resultado registrado:** Criado contrato canônico com papéis, dois canais, continuidade e handoff.

- **Responsabilidade primária, não exclusividade.** Devin pode executar UI e QA, mas sua ausência aciona `ui-dash`/`testing` e outros subagentes do Claude em vez de bloquear a entrega.
- **Codex revisa, não vira terceiro canal de implementação.** Isso preserva uma linha clara de execução e adiciona controle sobre decisões duradouras.
- **Histórico preservado.** O documento Devin de março recebeu contexto e links atuais; seu registro original não foi apagado.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-18-responsividade-subnavs"></a>

### 2026-08-18 — Responsividade: sub-navegações migradas de `sac.tabs` para `st.pills`

**Resultado registrado:** **Três sub-navegações migradas de `sac.tabs` para `st.pills`**, com o padrão já documentado da nav principal: `analiticos.py` — sub-nav de Analíticos (7 itens, o bug reportado), `key="nav_analiticos"`; `rankings.py` — sub-nav de Rankings (até 5 itens, mesmo bug latente), `key="nav_rankings"`;

- **Não é problema de largura/CSS — não existe correção de CSS.** O `sac` roda em iframe e a própria lib empacota `.ant-tabs-nav-more{display:none}` (verificado no pacote instalado: `streamlit_antd_components/frontend/build/static/css/main.d8bbe754.chunk.css`). É o botão de overflow do antd. Escondido, o que não cabe fica **inacessível**, não apenas cortado — e CSS do documento pai não atravessa o iframe.
- **Isto era um follow-up previsto**, em [2026-04-a-07-consolidado.md#2026-07-31-responsividade-nav-e-cards](2026-04-a-07-consolidado.md#2026-07-31-responsividade-nav-e-cards): *"`sac.tabs` continua em uso em sub-navegações (`rankings.py`, `analiticos.py`) … Avaliar migração se crescerem."* Cresceram.
- **O critério "poucos itens, estáveis" foi abandonado, não reajustado.** Era o critério que autorizava `sac.tabs` em sub-navs. Analíticos tinha 6 itens "estáveis" até Cobrança Consignável entrar. Item novo é exatamente o que ninguém prevê, e o modo de falha é **silencioso** — não quebra, não loga, a aba só deixa de existir para quem tem tela pequena. Um critério que depende de prever o crescimento não é critério. Zero call sites de `sac.tabs` restam.
- **Por que `st.pills` e não `st.tabs`?** Mesma razão de 2026-07-31: `st.tabs` renderiza o conteúdo de **todas** as abas no mesmo rerun. Com o Supabase em Nano, seria regressão séria — a sub-nav de Analíticos tem 7 renderers. O `st.pills` devolve o rótulo, então o `if/elif` de despacho **não mudou** e o render segue lazy.
- **Sub-nav é o mesmo componente, um degrau menor.** Alinhada à esquerda (o `sac.tabs` daqui usava `align="start"`) e tipografia menor, para preservar a hierarquia contra a nav primária, que é centralizada. Por isso o bloco de sub-nav **não** repete `justify-content:center` + `margin-inline:auto`.
- **Um bloco de CSS listando as três chaves, não três blocos.** O estilo de sub-nav é um só; duplicar por chave garantiria divergência. Custo: o seletor é explícito (`.st-key-nav_*` não existe em CSS), então sub-nav nova exige acrescentar a chave no bloco — registrado em `ui-components.md`.
- **`rocket_launch` em Aceleradores, não `bolt`.** `bolt` é a tradução literal do antigo `lightning-charge`, mas já é o ícone da aba principal Pagamentos Online. Escolha do usuário entre as opções apresentadas.
- **Chave da sub-tab de Reconquista mudou** (`acel_reconquista_tabs` → `nav_reconquista`), para entrar no seletor compartilhado. Descarta o estado de navegação em sessões abertas no deploy — cai no `default` ("Por Loja"), sem erro.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-18-vigencia-supervisor-plano"></a>

### 2026-08-18 — Vigência temporal de supervisor: diagnóstico e plano

**Resultado registrado:** Usuário levantou que o cálculo de consultores ativos ao longo do tempo confronta a lista de vendedores da loja com a tabela `supervisores` e omite quem casa — mas o caso de **consultor promovido a supervisor** não foi previsto no design do banco. Pesquisar e planejar uma melhoria.

- **Âncora temporal = competência, ÚLTIMO dia** (revisado ainda em 2026-08-18 — ver "Revisão da âncora" abaixo). A escolha original está registrada logo em seguida, com o motivo da troca.
- ~~**Âncora temporal = competência, 1º dia.**~~ O papel vigente no dia 1º vale para o mês inteiro. Promovido em 20/jul → julho fecha como consultor (produção conta, entra no denominador), agosto é o 1º mês como supervisor. Uma regra só para produção e headcount — descartada a data exata do contrato (`data_cadastro`), que deixaria o mês internamente inconsistente: a pessoa apareceria no ranking de julho e fora do headcount de julho ao mesmo tempo.
- **Backfill = congelar + corrigir casos conhecidos.** Piso `2020-01-01` para todos (reproduz exatamente o número de hoje) + correção pontual com datas reais das promoções conhecidas e das 5 saídas. Descartado "corrigir tudo com datas do RH" (mudaria números já publicados sem necessidade) e "só congelar" (deixaria os 86 contratos errados de pé).
- **Escopo = só vigência de supervisor.** Vigência do roster de consultores (admissão/desligamento) e modelo genérico de cargo ficam como track separado.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-19-distribuicao-produtos-seletor-de-banco"></a>

### 2026-08-19 — Distribuição de Produtos: toggle BMG/Help vira seletor de banco

**Resultado registrado:** `st.toggle("Somente BMG/Help")` → `st.selectbox("Banco", …)` com `Todos` (padrão) | `BMG/Help` (preset composto) | um item por banco presente no frame (`_selecionar_banco`, `analiticos.py`).

- **Por que o preset "BMG/Help" continua na lista?** Tirar seria regressão para quem já usa o recorte. Ele não é um banco — é o par que a régua de comissionamento de CLT/Consignado trata junto —, mas convive com opções atômicas na mesma lista de propósito.
- **Por que as abas CLT/Consignado (`tabs/produtos.py`) NÃO mudaram?** Lá BMG/Help é regra de negócio (o banco distingue a régua de comissionamento); o binário é a pergunta certa. Na Distribuição, que cobre todos os grupos, banco é só dimensão de análise. A divergência entre as duas superfícies passou a ser **deliberada e documentada**.
- **Por que opções canônicas e não valores crus?** A base não é uniforme (`BMG` × `BANCO BMG`, `C6` × `C6 BANK`, `ITAÚ` × `BANCO ITAÚ`). Sem canonizar, o mesmo banco viraria duas opções partindo a produção ao meio. O `_BANCO_ALIAS` só formaliza equivalências **já declaradas** no codebase (`_BANCOS_BMG_HELP` e `_PORTAB_BANCO_TO_CONSIG` do `loaders.py`) — não inventa nenhuma.
- **`ITAU-360` ficou fora do mapa de alias de propósito.** É canal próprio na base; fundir com `ITAU` seria decisão de negócio, não de normalização. Se um dia for para fundir, é escolha do usuário.
- **`BANCOS_BMG_HELP` é derivado, não escrito à mão.** `tuple(sorted({canonizar_banco(b) for b in _BANCOS_BMG_HELP}))` — a tupla-fonte continua literalmente idêntica à de `tabs/produtos.py`, então a nota de sincronização entre os dois arquivos segue válida.
- **Chave de sessão nova (`dist_prod_banco`).** A antiga `dist_prod_bmg_help` guardava `bool`; reusar o nome num selectbox quebraria toda sessão já aberta.
- **`somente_bmg_help` foi removido, não deprecado** — autorizado pelo usuário. Só `analiticos.py` chamava essas funções, então não havia outro consumidor a preservar.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-19-reconquista-detalhamento-todas-apuracoes"></a>

### 2026-08-19 — Reconquista: analítico deixa de ficar preso à apuração vigente

**Resultado registrado:** **A trava era o fetch, não a UI.** `_fetch_reconquista(ref_ano, ref_mes)` filtrava `v_reconquista` no servidor por mês, e o Detalhamento só recebia esse corte. Removido.

- **Por que puxar a base inteira em vez de um 4º fetch "todos"?** A tabela é truncada e realimentada a cada import: 3.248 linhas em 8 apurações (medido em 08/2026), 4 páginas keyset. Filtrar por mês no servidor custava 3 consultas por período **e** refazia tudo a cada troca de mês. É exceção deliberada ao "filtre no servidor", não licença geral — registrada em `data-layer.md`. Se a base crescer uma ordem de grandeza, o filtro volta.
- **KPIs continuam presos à apuração vigente, e isso não é limitação.** A apuração da campanha é mensal; somar apurações daria uma conversão que não corresponde a prêmio nenhum. Só o Detalhamento navega o histórico. Escolha do usuário entre as opções apresentadas.
- **Escopo abre no vigente** (comportamento de hoje), com um clique para a lista inteira — o hábito de conferência do mês não muda. Escolha do usuário.
- **`st.pills` e não `sac.segmented`** para o escopo, contrariando o padrão de sub-seleção dentro de aba: o rótulo carrega o período ("Todas as apurações · 02/2026 a 09/2026"), então não tem largura previsível, e `sac` roda em iframe — o que não cabe fica inacessível (mesmo modo de falha da migração de 2026-08-18). Ganho extra: widget nativo é dirigível por `session_state` no `AppTest`, que é como os testes de render do escopo funcionam. Documentado em `ui-components.md`; `sac.segmented` **segue** o padrão para rótulo curto e fixo.
- **Chave `rec_det_escopo`, fora do padrão `nav_*`**, de propósito: não é navegação e não deve herdar o CSS de sub-nav.
- **Apuração vigente vazia não encerra mais a sub-aba.** A guarda de `_render_reconquista` retornava cedo quando o mês vigente não tinha leads — o que, agora, esconderia justamente o histórico que o usuário quer consultar. Passa a encerrar só quando não há lead nenhum no escopo do perfil.
- **Destaque só no escopo completo**: no vigente toda linha é vigente e o realce viraria ruído. (Como `highlight_mask` força `st.dataframe` no lugar do AG Grid, não há custo — `exibir_tabela` já usa `st.dataframe` por padrão neste projeto.)

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-20-consultor-vigencia-granularidade-dia"></a>

### 2026-08-20 — Consultor: ledger em granularidade de dia (087) e regras de headcount ponderado

**Resultado registrado:** **Diagnóstico.** Existiam três contagens distintas de "consultor ativo": denominador das médias de KPI — vem da **produção** (`df["CONSULTOR"].nunique()` em `kpis/gerais.py`, `pontuacao.py`, `produtos.py`): quem não digitou contrato no mês não existe; universo de controle — vem do **cadastro** (`carregar_consultores_ativos`);

- **Produção prova presença; a falta dela não prova ausência.** Princípio que amarra o resto. Medido: a cobertura de dias com digitação é 82% (mediana) em meses de regime, mas **21% dos meses de regime têm cobertura < 25%** — usar digitação como medida de dias presentes classificaria um quinto do quadro como ausente. Serve para *provar presença* e *fechar ausência*, nunca para abri-la. Também elimina a circularidade de derivar o denominador da produtividade da própria produção.
- **RH acerta o começo, digitação acerta o fim.** Validado nos 4 nomes com `Obs`: ERICA (marcada `Licenciado (a)` hoje) voltou a produzir em jul/2026 — 8 e 9 contratos; ANA LETICIA (`Ativo (a)` + "Afastamento médico") é a maior produtora desde mar/2026. A `Obs` está desatualizada em 2 dos 4 casos. Por isso a **data de retorno não precisa vir do RH**: a janela de afastamento entra aberta e a primeira digitação a fecha.
- **Discriminador de transferência intra-mês = sobreposição das janelas de dias**, não um limiar de percentual. Medido: dos 38 pares (pessoa, mês) com mais de uma loja, 25 têm janelas disjuntas (transferência real) e 13 se sobrepõem — e são exatamente os de minoria ínfima (286/4, 96/1, 93/4), digitação avulsa. Mês decide **qual** loja (protege do ruído, como na 086); dia decide **quando** troca.
- **Fronteira exata quando verificada, de mês quando inferida.** Entrada e transferência ganham data exata; **saída sem data do RH fecha no fim do mês** — fechar no dia seguinte ao último contrato encolheria o denominador por inferência (quem vendeu dia 10 e trabalhou até dia 30 sumiria de 20 DU).
- **Piso de 50% aplica-se ao peso TOTAL da pessoa, nunca à repartição entre lojas.** Se aplicado na repartição, um split real de 30/70 vira 50/50 e a transferência perde a informação de maior permanência.
- **Ausência declarada de mês inteiro pesa 0, sem piso.** Caso ERICA: 7 meses de licença numa loja de 5 consultores — o piso de 50% recuperaria menos da metade do erro (denominador 4,5 em vez de 4,0).
- **`consultores.created_at` não é data de admissão** — 239 das 425 linhas nasceram na carga inicial de 21/03/2026. Só serve para quem entrou nas cargas incrementais posteriores; é assim que a 087 trata os `BACKFILL_PISO`.
- **Coluna `DESDE` da 088 (prevista pela 086) fica cancelada** — decisão do usuário: admissão = primeiro contrato digitado. Supervisor mantém a lógica própria das 076/082.
- **Piso de 50% só vale para fronteira INFERIDA** (aprovado 2026-08-20). Fronteira declarada com data — retorno, afastamento, promoção, transferência — usa a fração pura. O caso que forçou a distinção: ERICA volta em 19/06 e vira supervisora em 15/07; com piso, junho e julho empatavam em 0,50, apagando a diferença entre 8 e 10 dias úteis. Sem piso: 0,36 e 0,43.
- **A exclusão de supervisor tem de ser feita pelo LEITOR**, subtraindo a janela de supervisão da janela de vínculo — nunca no backfill. É o que permite corrigir o papel de alguém sem reprocessar o ledger de consultor.
- **`consultor_vigencia` é vínculo pessoa↔loja, não papel.** A pessoa continua vinculada à loja enquanto supervisora e enquanto afastada; quem zera o peso é o ledger de afastamento, e quem tira do eixo consultor é o de supervisão. Três ledgers ortogonais, um por pergunta.
- **Assumimos** que a competência 05/2025 subestima o headcount para sempre: 124 das 297 pessoas (42%) têm o primeiro contrato no início da base e são marcadas `BACKFILL_CENSURADO`.
- **MARIANA era consultora e foi promovida** — confirmado pelo usuário em 2026-08-20. Libera os 611 contratos de volta ao eixo consultor em 6 competências publicadas.
- **`consultor_afastamento` não é legível por `anon`**, ao contrário de `supervisor_vigencia` e `consultor_vigencia`. Ela guarda motivo de afastamento — dado pessoal sensível (saúde, gravidez) — e o projeto usa uma chave Supabase compartilhada: o que `anon` lê, qualquer portador da chave lê. RLS fail-closed, sem policy de leitura; o acesso é por RPC `SECURITY DEFINER` que devolve **peso agregado, nunca o tipo nem o nome**. O dashboard precisa saber que a pessoa pesa 0; não precisa saber por quê.
- **Data de início da licença da ERICA = 12/01/2026 é ESTIMADA**, escolhida pelo usuário para linearizar a sucessão de HELP ALCANTARA (MARIANA assume em 13/01). Não contradiz o dado: produção zero em dez/2025 e jan/2026 é compatível com presença, porque ela era supervisora — supervisor nesta base produz de 1 a 22 contratos/mês.
- **Fallback é fallback, não verdade.** Admissão e desligamento derivados da produção são provisórios; quando o arquivo trouxer a data real ela sobrescreve e a linha vira `origem = 'ETL'`. É exatamente para isso que a coluna `origem` existe desde a 086 — separar fato informado de inferência. **Consequência dura:** depois que o ETL começar a escrever, não pode mais haver rebuild em massa de `consultor_vigencia` (o rebuild preserva `ETL`/`MANUAL` mas reinsere derivadas, duplicando janelas).
- **Afastamento entra em modo SNAPSHOT** (usuário, 2026-08-20), com UPSERT para correção. O motivo é a assimetria medida: o RH acerta o início e erra o fim, então ausência do arquivo passa a significar retorno — ninguém precisa informar. SNAPSHOT vazio é recusado, senão um arquivo quebrado fecharia todas as janelas e inflaria o denominador em silêncio.
- **`pglast` adicionado a `requirements-dev.txt`** com consentimento explícito do usuário, para validar sintaxe e corpos plpgsql das migrations antes da execução.
- `consultor_vigencia` fecha por **saída inferida** em 129 janelas (contra 99 por transferência e 168 abertas): sem data de desligamento, a janela termina no fim do mês do último contrato. Isso **infere ausência a partir do silêncio**, que é o oposto do princípio adotado — mas não há alternativa sem a data real.
- A defasagem **não é mensurável** no schema atual: `consultores` não tem coluna de desligamento, e `updated_at` é carimbo de lote (158 dos 160 desligados na mesma data, 11/08/2026). Dá para medir a **sensibilidade** — de quanto o headcount sobe se a saída real for K meses depois do último contrato:
- Direção do erro: subestimar o denominador **infla a produtividade**. As médias por loja publicadas hoje são, nesse eixo, otimistas.
- Limite superior, não estimativa: só vale para quem ficou **trabalhando** sem vender. Quem ficou afastado pesa 0 de qualquer forma — e o único caso verificável (ANNA CLARA, 8 meses de defasagem) era exatamente esse, neutro. O valor real depende da proporção entre os dois, que só a data de desligamento do RH resolve.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-21-angry-man-headcount-etl"></a>

### 2026-08-21 — angry-man alinhado ao headcount ponderado (migration 094)

**Resultado registrado:** **Migration 094 — `fn_headcount_replace`.** Fecha o contrato que a 090 abriu pela metade: uma RPC para o arquivo HC inteiro, numa transação, atualizando `consultores` + `consultor_vigencia` + (delegado) `consultor_afastamento`. Era a peça que `docs/HEADCOUNT_ETL.md` §4.2 registrava como "ainda não escrita".

- **`p_reabrir_ativos` não é o padrão.** Pessoa que a planilha declara ativa e cuja janela o backfill fechou por inferência é contradição real, e a precedência ("declarado vence inferido") mandaria reabrir. Mas reabrir muda número já publicado, retroativamente e em massa. Simulado com o export de março que está no repositório: **46 janelas seriam reabertas**, das quais 45 são apenas a planilha estar velha (`Ativo (a)` nela, `Desligado (a)` no banco) e 1 é HELOINA. O padrão diagnostica; reabrir é ato explícito. Mesma lição da 090: o caminho que mexe em tudo de uma vez não pode ser alcançável por acidente.
- **`origem = 'MANUAL'` é intocável.** Não estava no contrato. Sem essa guarda, a primeira carga do HC sobrescreveria as janelas MANUAL de ERICA — que as 088/089 foram escritas para criar — e faria isso de novo a cada upload, em silêncio. A 077 já tinha resolvido o mesmo conflito para supervisores: divergência se **reporta**, não se aplica. Aqui a regra é a mesma.
- **Produção não se desmente.** Admissão declarada depois do primeiro contrato digitado é contradição factual; a 094 reporta e não escreve. A assimetria é deliberada e vem da 087 — produção prova presença, a falta dela não prova ausência. Por isso o inverso não vale: desligamento sem produção posterior é aceito sem discussão.
- **Modo `SKIP`, que não existe na 090.** `SNAPSHOT` vazio é recusado de propósito. Mas "arquivo sem as colunas" e "arquivo dizendo que ninguém está afastado" são afirmações diferentes que um array vazio não distingue. SQL não vê a diferença; o `angry-man` vê. Quem decide é a presença da **coluna**, não do valor.
- **Card próprio para o Caderno, não gancho pós-import.** Uma janela de vigência atravessa várias competências, então a carga de agosto pode mudar o denominador de maio. Pendurar a materialização no fim de um import sugeriria que só a competência importada muda — que é falso. Em série, nunca em paralelo: ~4 s cada, em compute Nano.
- **`RETURNING xmax = 0` descartado.** Distinguiria insert de update numa passada, mas depende de detalhe interno não garantido pela documentação. A contagem prévia custa um index scan e não depende de nada.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-21-bereshit-headcount-ponderado"></a>

### 2026-08-21 — bereshit adaptado ao headcount ponderado (contrato v1.7)

**Resultado registrado:** Documentar no `angry-man` o *porquê* das mudanças de headcount, para o agente de lá evoluir em sincronia. Depois, verificar se o `bereshit` está adequado à 092 — e, não estando, adequá-lo.

- **Campos novos são opcionais, e a ausência é declarada.** `diagnostics.missingWeightedHeadcount` sinaliza competência ainda não republicada, no mesmo padrão que `missingGoldGoals` já usava. Sem isso a tela misturaria dois regimes sem dizer qual está lendo — que é o defeito original em nova forma.
- **A queda para cabeças é por LINHA, não global.** Uma competência pré-092 não tem peso nenhum, e basta ser consistente dentro dela. Global, uma competência parcialmente republicada misturaria bases.
- **Peso 0 é preservado, nunca tratado como ausente.** Zero é legítimo — toda a loja afastada o mês inteiro. Confundir com ausência faria a loja cair no fallback e voltar a dividir por gente que não estava lá. Coberto por teste.
- **`gente_mes` entrou no export CSV.** Sem a coluna, quem abrisse a planilha dividiria pago por `consultores_ativos` e concluiria que o relatório está errado — exatamente o que a coluna existe para impedir.
- **A coluna só aparece quando o peso DIFERE da contagem.** Onde os dois são iguais, a coluna extra sugere uma distinção que não há.
- **O demo tem `activeConsultants` ≠ `countedInRegistry` de propósito.** Se fossem iguais no fixture, um código que lesse o campo errado passaria em todos os testes.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-21-caderno-headcount-ponderado"></a>

### 2026-08-21 — Caderno: headcount point-in-time e produtividade sobre o peso (092)

**Resultado registrado:** **092 escrita e validada** (ainda **não aplicada**). Cópia da 085 com o diff restrito às CTEs de headcount e produtividade — produção, metas, ranking, série mensal, MIX e produto ficam byte-idênticos, conferido por `diff` do corpo da função.

- **`activeConsultants` passa a sair do ledger** (usuário, 2026-08-21). A decisão de 20/08 — "segue inteiro (auditoria de cadastro)" — comportava as duas leituras: *continua sendo inteiro* ou *continua vindo do cadastro*. A diferença chega a 16 pessoas (07/2025). Escolhido point-in-time; a alternativa deixaria o Caderno publicando dois inteiros que discordam entre si e **não** resolveria o drift, porque a versão ao vivo continuaria sendo reescrita por qualquer carga de RH.
- **A identidade do `headcountDiagnostics` muda de significado.** Até a 085 valia `activeRegistered = activeConsultants + supervisorsExcluded + withoutActiveStore + backofficeExcluded`. Com `activeConsultants` vindo de outra foto, essa soma deixa de fechar. Em vez de largar a auditoria, o número antigo entra no próprio bloco como **`countedInRegistry`** e a identidade continua valendo lá dentro. Ler `countedInRegistry <> activeConsultants` não é defeito: é a distância entre o cadastro de hoje e o quadro daquele mês, agora visível em vez de silenciosa.
- **Os dois filtros do leitor ficam no leitor.** A 091 devolve toda loja com vínculo, inclusive backoffice (VAI E VEM aparece com peso 2,0) e loja inativa — ela responde "quem estava onde", não "o que entra no Caderno". Reaplicar `tem_loja_ativa` e `NOT eh_backoffice` na 092 mantém a 091 reutilizável pelo dashboard (093) sem herdar as regras de recorte do relatório.
- **Peso 0 com pago > 0 devolve produtividade 0**, mesmo idioma que a 085 já usava para `ativos = 0`. Medido: 1 loja em 07/2025 (PDV BELFORD ROXO II, sem nenhuma linha no ledger) contra 2 no critério antigo — o ledger piora nada aqui.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-21-performance-advisor-triagem"></a>

### 2026-08-21 — Triagem dos 17 avisos de performance (plano Nano)

**Resultado registrado:** Triagem dos 17 sob o critério da [054](../../../database/migrations/054_work_mem_authenticator.sql): **14 são para ignorar** (todos previstos ou já decididos), 3 dependiam da 031.

- **O critério certo não é "índice não usado", é "índice em tabela que escreve".** A 054 já tinha medido: neste banco a leitura não consome disco (cache hit 99,9999%, o banco inteiro cabe em memória) — o dreno de Disk IO é **escrita**. Logo um índice em tabela estática de 60 linhas custa literalmente nada, e o advisor não sabe disso. Foi esse critério que separou os 17 em "agir" e "aceitar", não a severidade do lint.
- **A 031 nunca tinha sido aplicada** — descoberto aqui. `reconquista_snapshot` existe com **exatamente 6.410 linhas**, o mesmo número que o cabeçalho da 031 previa quando foi escrita: a tabela está congelada desde a v2 (028-030). Os 3 `idx_rsnap_*` flagrados são exatamente os que a [060](../../../database/migrations/060_drop_indexes_nao_usados_churn.sql#L34) dizia que "somem com a 031". Grep por todos os objetos v1 em `src/`, `app.py`, `scripts/` e `tests/` volta vazio — nenhum consumidor.
- **Aplicar a 031 quase não economiza IO, e isso foi dito ao usuário.** A tabela é estática: sem escrita não há WAL nem página suja, e o autovacuum mal a toca. O ganho é higiene (alguns MB, 3 avisos a menos, uma pendência de julho fechada) — não economia de Disk IO. Decisão do usuário: exportar e aplicar.
- **Os 3 FKs sem índice: não criar nenhum.** Criar seria o oposto do que o Nano pede — custo de escrita e disco para zero benefício de leitura:
- `produtos.categoria_id` — o índice foi dropado **de propósito** pela 060, que já registrou o INFO como aceito. É o aviso previsto chegando.
- `supervisor_vigencia.loja_id` (58 linhas) — o único acesso (`loaders.py:1536`) usa embedding do PostgREST, que resolve filho→pai pela **PK de `lojas`**; nunca filtra por `loja_id`.
- `loja_regiao_vigencia.regiao_id` (83 linhas) — o LATERAL da [044:78-87](../../../database/migrations/044_views_regiao_vigencia.sql#L78-L87) filtra por `vig.loja_id` (coberto por `idx_lrv_loja_periodo`) e só **projeta** `regiao_id`, que depois casa com `regioes.id` (PK).
- O índice de FK só serviria a `DELETE`/`UPDATE` no pai, que é raro e admin, contra tabelas de 58 e 83 linhas.
- **Os 11 índices não usados: manter.** Nove já tinham decisão de **2026-07-09** registrada no cabeçalho da 060. Os 2 novos são de `gestao_presets`, criada pela 064 — a tabela tem **0 linhas**, então "nunca usado" é ausência de dado, não índice errado.
- **Por que o backup foi feito via API e não pelo Studio** — 6.410 linhas paginadas de 1000 em 1000 com `order("id")`; a contagem confere com o planner e com o número do cabeçalho da 031, o que o export manual não verificaria. Destino `data/`, que é gitignored (`.gitignore:184`) — os CSVs têm dado de cliente (`cod_ade`, `saldo_contabil`, `link`).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-21-rls-deny-explicito"></a>

### 2026-08-21 — RLS deny explícito (advisor `0008_rls_enabled_no_policy`)

**Resultado registrado:** Diagnóstico dos dois casos, que são de naturezas **opostas**.

- **O aviso não é vulnerabilidade.** RLS ligado sem policy é o estado *mais restritivo possível* (nega tudo para quem não faz bypass). O linter reporta porque a causa comum do padrão é esquecimento — a tabela fica muda para a aplicação e ninguém entende por quê.
- **`consultor_afastamento` já era intencional.** A [089](../../../database/migrations/089_consultor_afastamento.sql) fecha de propósito: guarda motivo de afastamento (saúde, gravidez), e com uma chave Supabase compartilhada o que `anon` lê qualquer portador lê. A policy nova não muda comportamento — escreve a **intenção** no catálogo, que o par (RLS ligado, zero policies) não consegue comunicar nem ao linter nem a quem ler o schema daqui a um ano.
- **`reconquista` era drift real, e é o achado que motivou o arquivo.** A [028](../../../database/migrations/028_reconquista_v2_tabela.sql) cria a tabela com **zero** linhas de RLS ou GRANT, e nenhuma migration posterior liga RLS nela — mas o banco tem RLS ligado. Foi ligado fora do fluxo de migrations (botão do Studio). Aplicar `database/migrations/` do zero produzia um banco diferente do de produção, que é justamente a garantia que o diretório existe para dar.
- **Efeito silencioso do drift:** a [030](../../../database/migrations/030_reconquista_v2_view.sql) declara `v_reconquista WITH (security_invoker = on)` para "respeitar as policies de quem consulta". Sem policy na tabela base, a view devolve **zero linhas** para qualquer role sem bypass — o design declarado no cabeçalho da 030 é hoje letra morta. Passou despercebido porque a chave do `.env` é `service_role` (`BYPASSRLS`) e o recorte por perfil é client-side (`_filtrar_rls_reconquista`, `loaders.py:2203`).
- **Por que fechar e não abrir** (decisão do usuário, 2026-08-21) — abrir com `USING (true)` + `GRANT` no padrão 076/086 faria o `security_invoker` da view voltar a funcionar. Descartado: 076/086 guardam estrutura organizacional, `reconquista` guarda **carteira de cliente** (`co_adesao`, `saldo_contabil`, `link_aceite`). Enquanto a chave for única e compartilhada, liberar `anon` é liberar para todo portador.
- **Por que não replicar `pol_contratos_select` (011)** — policy por perfil via `obter_perfil_atual()` / `usuario_escopos` tem custo alto e benefício zero enquanto todo acesso for `service_role`, que sequer avalia policy. Registrado no COMMENT da policy como o caminho a seguir **se** o projeto sair da chave única: `pol_reconquista_deny` é o ponto exato a substituir.
- **Numeração `093`** — o "093" citado no cabeçalho da 091 e nos follow-ups de [2026-08-21-caderno-headcount-ponderado](2026-08-consolidado.md#2026-08-21-caderno-headcount-ponderado) é um passo **Python** (`carregar_consultores_ativos` com coluna `PESO`), que não gera arquivo `.sql`. Não há conflito; o cabeçalho da 093 diz isso explicitamente.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-25-denominador-ponderado-dashboard"></a>

### 2026-08-25 — Dashboard passa a dividir pelo headcount ponderado

**Resultado registrado:** **`carregar_headcount_ponderado(mes, ano)`** (`loaders.py`): lê `fn_headcount_ponderado` (091) e devolve `[LOJA, PESO, CABECAS, DU_COMPETENCIA, REGIAO, REGIAO_ATUAL]`. Reaplica os **mesmos dois filtros** que a 092 reaplica sobre a 091 — loja inativa e backoffice — porque a 091 responde "quem estava onde", não "o que entra na média". REGIAO vem da região atual da loja, para passar pelo mesmo `aplicar_rls`.

- **O escopo vem do FILTRO, nunca da produção.** Loja dentro do escopo continua no denominador mesmo sem contrato no período. É o princípio que `aplicar_rls_metas` já seguia ("não usa a presença de contratos como proxy de escopo"), e usar contrato como proxy reintroduziria exatamente o viés que a mudança corrige.
- **Produtores viram diagnóstico, não somem.** Decisão do usuário, e é o mesmo movimento que a 092 fez do outro lado: a contagem antiga virou `countedInRegistry`. Ver a diferença entre os dois números é o que expõe a patologia; escondê-la seria repetir o erro em outra direção.
- **Consultor selecionado cai no denominador antigo.** A 091 agrega por LOJA e não existe peso por pessoa. Restringir a uma pessoa deixaria o denominador da loja inteira contra a produção de uma só — pior que o problema original. `peso_headcount_escopo` devolve `None` e o card diz qual denominador usou.
- **Mês corrente usa o peso da competência inteira.** A 091 calcula sobre os DU cheios do mês; a divisão por `du_decorridos` continua separada. Quem saiu no meio já entra com peso parcial, e quem está com janela aberta pesa 1,0 de qualquer forma. Peso pro-rata do decorrido seria outro cálculo — não foi feito.
- **`peso_headcount` entra por parâmetro, não por query.** As funções de KPI não consultam o banco (convenção do projeto, e `loaders.py` já importa de `kpis/gerais.py` — o caminho inverso seria import circular). Quem carrega e recorta é o `app.py`.
- **`carregar_consultores_ativos()` não foi tocada.** Ela responde outra pergunta — "quem existe no cadastro hoje", usada para listar quem não produziu e para os filtros da sidebar. Deixou de ser denominador de média, mas continua correta no papel dela.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-25-headcount-guardas-cadastro"></a>

### 2026-08-25 — Guardas de cadastro no headcount (migration 095)

**Resultado registrado:** **Migration 095 — `fn_headcount_replace`, mesma assinatura.** Três guardas, nenhuma mudando número publicado hoje: **`desligados_com_janela_aberta` + `desligados_sem_data`** no bloco `diagnostico`. Era o espelho ausente de `ativos_com_janela_fechada`. **Status só muda quando a planilha fala** — `coalesce(planilha, banco, 'Ativo (a)')`.

- **A 095 não fecha janela, só reporta.** Fechar exigiria uma data, e a única disponível é inferida (fim do mês do último contrato) — o oposto de "declarado vence inferido". E fechar por status seria parâmetro novo, logo assinatura nova, logo `DROP FUNCTION` + redeploy coordenado do `angry-man` (o aviso da 094 sobre sobrecarga). Fica como decisão separada do usuário. A migration faz o número **aparecer**.
- **Assinatura preservada de propósito.** Só campos novos no envelope, nada removido nem renomeado, então a versão atual do `angry-man` continua funcionando sem redeploy — apenas não mostra os campos novos. `cadastro.atualizados` muda de significado (linhas alteradas, não linhas tocadas) e ganha `inalterados` ao lado; nenhuma decisão automática depende dele.
- **Tudo-ou-nada assimétrico, e a régua é o efeito.** Recusa que **escreve** aborta (afastamento, porque fecha janela e muda o denominador); recusa que apenas **mantém o estado atual** avisa e segue (data ilegível, que cai no fallback já vigente). Derrubar o arquivo inteiro por uma célula de data mal digitada seria pior que o defeito. Registrado em `docs/HEADCOUNT_ETL.md` §4.4.
- **Contador conta PESSOA e exige que nenhuma linha a declare ativa.** Desligado numa loja e ativo em outra é transferência, não saída — 77 das 328 pessoas têm mais de uma loja, então contar linha daria falso positivo em massa.
- **`pglast` em vez de banco de teste.** A 095 foi validada com `parse_sql` + `parse_plpgsql` (requirements-dev) e cada statement novo reparseado isolado. Não substitui execução — o bloco de validação do arquivo cobre o resto.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-31-performance-por-colaborador-gestao"></a>

### 2026-08-31 — Performance por colaborador na aba Gestão (sem migration)

**Resultado registrado:** **`carregar_vinculos_consultores(mes, ano)`** (`loaders.py`): dias úteis elegíveis por `(consultor, loja)`, com `BASE_DIAS = ELIGIBLE_LINK_DAYS` e `COBERTURA_AFASTAMENTO = NONE` em toda linha. Reaplica os mesmos filtros de `carregar_headcount_ponderado` (loja inativa, backoffice) e exclui supervisor pela âncora da competência. Sem afastamento, sem piso de 50%, sem rateio — as três diferenças deliberadas contra a 091, documentadas na docstring.

- **Visão nominal individual, com guarda-corpo** — revoga a decisão 6 e o item "ranking nominal no dashboard" do *Fora de escopo*. O argumento: a decisão 6 protegia contra decisão de RH sem cobertura de afastamento, não contra visibilidade — Rankings e Gestão **já** mostram consultor por nome com valor e meta. O que faltava era o denominador. Sem score automático e sem lista pré-montada de "piores"; o corte é do usuário, num slider.
- **Mora na aba Gestão**, não em Evolução (que o plano indicava). Evolução é visível aos cinco perfis (`tab_evolucao: True` para todos); dado nominal ali exigiria um gate novo dentro da aba. `tab_gestao` já é admin/gestor/gerente_comercial.
- **Escopo v1**: métrica + painel + tendência.
- As sete decisões de produto do plano seguem valendo: `paidEffective / consideredWorkingDays`, evento de pagamento, carteira atual, competências fechadas na série, benchmark por razão das somas, e nenhuma leitura de `consultor_afastamento`.
- **Dias da pessoa vão para a loja de MAIOR permanência**, junto com o dinheiro dela. Atribuir dias por segmento e produção por loja de identificação criaria loja com os dias de uma pessoa e a produção de outra. Numerador e denominador seguem a mesma regra de atribuição; qualquer distorção de transferência é idêntica dos dois lados (5 pessoas em 07/2026).
- **Produção sem vínculo é `NaN`, nunca 0.** Zero é afirmação sobre a pessoa; o furo está no ledger. Essas linhas saem dos dois lados de todo benchmark e viram diagnóstico nominal — nunca recebem denominador emprestado.
- **Elegível sem venda fica na tabela.** Removê-lo faria a média da loja subir no mês em que mais gente deixou de vender — a mesma patologia que o denominador ponderado corrigiu em 2026-08-25.
- **A série exclui o mês corrente** e não liga pontos sobre lacuna (`connectgaps=False`).
- **Aviso da base é `st.warning`, não `caption`.** A leitura errada ("fulano trabalha pouco") é o risco central desta base, e ela não tem como se defender sozinha na tela.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-31-plano-produtividade-gerencial-sem-afastamentos"></a>

### 2026-08-31 — Plano: produtividade gerencial sem cobertura de afastamentos

**Resultado registrado:** Materializar na origem a produtividade individual prevista no contrato v2 do Bereshit e usar parte dessa base no dashboard do `Numeros_venda` para mostrar a evolução de produtividade no nível do gerente comercial.

- As decisões abaixo delimitam o incremento e evitam que o implementador reabra o escopo das fases futuras:
- **Métrica:** `paidEffective / consideredWorkingDays`, apresentada como “produtividade por dia elegível”. Não é a mesma unidade de `paidByConsultants / weightedHeadcount`, que permanece como produtividade mensal por gente-mês nos cards existentes.
- **Evento do numerador:** pagamento, usando `data_status_pagamento`, porque `paidEffective` e a competência atual já seguem essa data. A tela deve dizer “produção paga”; a série não mede cadência de digitação.
- **Território:** carteira atual do gerente olhando para trás, consistente com `aplicar_rls(... REGIAO_ATUAL)`. Região/gerente histórico permanece no payload para auditoria, mas não concede acesso.
- **Período:** somente competências fechadas na curva. O mês corrente pode continuar nos cards operacionais existentes, mas não entra na variação da nova série nesta fase.
- **Benchmark:** loja e carteira do gerente são calculados pela razão das somas (`sum(paid) / sum(days)`), nunca pela média simples das produtividades individuais.
- **Uso:** exploração gerencial agregada e por loja. O fato individual é materializado para o contrato do Bereshit, mas o dashboard não cria ranking nominal ou lista de “piores consultores” nesta fase.
- **Ausências:** a apuração não lê `consultor_afastamento`, mesmo que haja algumas linhas manuais. Misturar cobertura parcial e ausência total sem uma versão declarada seria menos auditável que a regra transitória.
- Qualquer mudança nessas sete decisões exige nova confirmação do usuário e atualização deste documento antes da implementação.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-08-31-populacao-unica-numerador-dashboard"></a>

### 2026-08-31 — Numerador dos cards de média por consultor entra na mesma população do peso

**Resultado registrado:** **`producao_consultores`** no retorno de `calcular_medias_du_por_nivel` e **`pontos_consultores`** no de `calcular_medias_pontos_por_nivel`: a soma sobre `df_sem_sup` que as duas funções já calculavam e descartavam. É o análogo exato do `paidByConsultants` da 096.

- **A correção vale nos DOIS caminhos do denominador**, não só no ponderado. O fallback por produtores tinha a mesma mistura de populações. Deixar só um lado corrigido faria o card calcular a manchete de dois jeitos dependendo de um branch — pior de raciocinar que o bug original. `business-rules.md` ("Exclusão de supervisores") manda excluir supervisor de **toda** média por consultor, sem ressalva quanto ao denominador.
- **Média por LOJA ficou como estava.** Ali somar supervisor é a regra correta (`business-rules.md`: produção de supervisor entra anônima e somada no total da loja). Não é a mesma pergunta que a média por consultor.
- **Meta, gap e projeção da rede seguem com `total_vendas` cheio.** Auditei os outros usos de `total_vendas`/`total_pontos`: são comparações contra meta, onde incluir supervisor é a regra de 2026-08-10. Só os dois cards de média por consultor estavam errados.
- **Premissa do usuário corrigida antes de implementar.** A justificativa dada foi que o gente-mês "considera consultores ativos que realmente produziram". Ele faz o oposto: conta todo mundo com vínculo, **inclusive quem vendeu zero**, fracionado pelo tempo ativo (R2 da 091). Excluir os zerados era o denominador antigo, e é o viés que a mudança de 25/ago removeu. A metade sobre fracionar pelo tempo ativo está certa, e é o que torna o gente-mês a base correta.

**Continuidade:** Ver os pontos de continuidade ao final.

## Continuidade a revalidar

Os itens abaixo ficaram sem encerramento explícito nas fontes lidas. Não são tarefas automaticamente autorizadas: conferir código, registros posteriores, aplicação e deploy antes de executá-los. Itens expressamente encerrados ou revogados foram retirados desta lista e indicados na síntese.

- O lazy-load de mês anterior/YoY da aba Produtos (`app.py`, dentro de `if tab == "Produtos"`) repete `consolidar_dados` + `aplicar_nomes_display_produto` + `aplicar_rls`. Não é a mesma composição desta ST (não carrega categorias/metas/pipeline) e não entrou aqui. Avaliar numa rodada futura se cabe uma variante enxuta. — Origem: [2026-08-04](#2026-08-04-carregar-periodo-dashboard).
- `DadosPeriodo` não tem teste dedicado — a função é composição de loaders que batem no Supabase, então cobri-la exige fake do cliente ou monkeypatch dos seis loaders. Decidir com o `test-automation` se vale. — Origem: [2026-08-04](#2026-08-04-carregar-periodo-dashboard).
- **Bug latente pré-existente, preservado de propósito:** em `main()`, `(_user.get("nome", "").split()[0]) if _user else ""` levanta `IndexError` se o usuário existir com `nome` vazio ou só espaços (`"".split()` → `[]`). Não estava no escopo da ST-02 (extração mecânica), então o comportamento foi mantido byte a byte. Correção sugerida: `(_user.get("nome") or "").split()` com guarda de lista vazia. Decidir com o dono do fluxo de auth. — Origem: [2026-08-04](#2026-08-04-css-inline-extraido-para-ui-theme).
- O `sha1` bruto do markdown como critério de diff tem falso positivo garantido quando a extração muda o nível de aninhamento **e** a string não começa com `\n`. O pattern `validar-refactor-de-ui-com-apptest.md` foi atualizado com a contramedida (emitir hash bruto + normalizado). — Origem: [2026-08-04](#2026-08-04-css-inline-extraido-para-ui-theme).
- Herdada da ST-01, ainda aberta: `main()` monta inline o bloco "Período" (expander ano/mês + "Atualizar Dados") e o `st.image` do logo — sidebar que não migrou. — Origem: [2026-08-04](#2026-08-04-css-inline-extraido-para-ui-theme).
- Herdada da ST-01/ST-02/ST-06: `main()` monta inline o bloco "Período" (expander ano/mês + "Atualizar Dados") e o `st.image` do logo — sidebar que não migrou. — Origem: [2026-08-04](#2026-08-04-diagnostico-pontuacao-extraido).
- Herdada da ST-02: `IndexError` latente em `(_user.get("nome", "").split()[0]) if _user else ""` quando o nome é vazio/só espaços. — Origem: [2026-08-04](#2026-08-04-diagnostico-pontuacao-extraido), [2026-08-04](#2026-08-04-lazy-load-produtos-para-tabs-produtos), [2026-08-04](#2026-08-04-pagina-config-extraida-para-pages-config), [2026-08-05](#2026-08-05-drilldown-de-cards-extraido-para-pages-detalhes-cards).
- Herdada da ST-06: o bloco de drill-down (`card_page`) dentro de `main()` espelha o padrão da config (botão de voltar + `return`) e é candidato natural a uma extração equivalente. — Origem: [2026-08-04](#2026-08-04-diagnostico-pontuacao-extraido).
- Novo: o diagnóstico renderiza **antes** do dispatch de view, então aparece nas duas (vendas e pontuação). Comportamento preservado da versão anterior — se isso for indesejado, é mudança de comportamento e precisa de decisão do usuário, não de refactor. — Origem: [2026-08-04](#2026-08-04-diagnostico-pontuacao-extraido).
- O par `["CARTÃO BENEFICIO", "Venda Pré-Adesão"]` continua **hardcoded em outros 4 pontos**: `loaders.py:1650`, `kpis/gerais.py:_PRODUTOS_QTD`, `tabs/produtos.py:44`, `tabs/em_analise.py:73`. Consolidar em `TIPOS_OPER_EMISSAO` (ou em `config/settings.py`, ao lado de `PRODUTOS_EMISSAO`, que é coisa **diferente** — aquele é `TIPO_PRODUTO`). Cruza data-layer + UI: exige orquestração, não foi feito aqui. — Origem: [2026-08-04](#2026-08-04-extracao-regras-pipeline-app-py).
- `loaders.py` (`consolidar_dados`) mantém sua própria aplicação da regra porque também zera `pontos` e deriva `is_emissao_cartao` — não é duplicação pura de `aplicar_conta_valor`. Avaliar se o trecho de VALOR pode delegar. — Origem: [2026-08-04](#2026-08-04-extracao-regras-pipeline-app-py).
- Considerar corrigir a causa raiz no ETL (categoria_id não backfillado quando um `tipo_produto` é renomeado na planilha de origem) — o fallback é um remendo em memória, não a correção definitiva (já apontado no docstring de `_preencher_categoria_fallback`). — Origem: [2026-08-04](#2026-08-04-fix-categoria-fallback-periodo-personalizado).
- **Novo (bug pré-existente, não tocado):** o botão "Atualizar Dados" em `app.py` faz `pop` de `_df_ant_cache`/`_df_ant_chave` mas **não** de `_df_ano_ant_cache`/`_df_ano_ant_chave`. Como a chave YoY não muda, o comparativo do ano anterior sobrevive ao "Atualizar Dados" e pode ficar velho. Fora do escopo desta ST (é correção de comportamento, não refactor) — decisão do usuário. — Origem: [2026-08-04](#2026-08-04-lazy-load-produtos-para-tabs-produtos).
- Herdada da ST-01/ST-02/ST-06/ST-08: `main()` monta inline o bloco "Período" (expander ano/mês + "Atualizar Dados") e o `st.image` do logo — sidebar que não migrou. — Origem: [2026-08-04](#2026-08-04-lazy-load-produtos-para-tabs-produtos).
- Herdada da ST-06/ST-08: o bloco de drill-down (`card_page`) dentro de `main()` continua candidato natural a extração equivalente. — Origem: [2026-08-04](#2026-08-04-lazy-load-produtos-para-tabs-produtos).
- `src/dashboard/kpis/produtos.py:47` aplica `NOMES_DISPLAY_PRODUTO` de novo, por docstring como "rede de segurança", dentro de uma função maior. Não é call site da closure e não entrou nesta ST. Avaliar se pode delegar a `aplicar_nomes_display_produto` ou se a rede de segurança deixou de ser necessária agora que a troca é única e centralizada na carga. — Origem: [2026-08-04](#2026-08-04-nomes-display-produto-loaders).
- `src/dashboard/tabs/regioes.py:79` usa `NOMES_DISPLAY_PRODUTO.get(g, g)` sobre uma lista de labels (não um DataFrame) — fora do contrato da função. Só mapear se algum dia houver variante para sequências. — Origem: [2026-08-04](#2026-08-04-nomes-display-produto-loaders).
- `tests/test_app_helpers.py` agora testa código que vive em `kpis/gerais.py` — o nome do arquivo ficou histórico. Renomear (ex.: `test_kpis_periodo.py`) é decisão da **ST-T2**; não foi feito aqui para não conflitar com a ST de testes nem apagar histórico de arquivo sem instrução. — Origem: [2026-08-04](#2026-08-04-obter-kpis-periodo-extraida).
- `obter_kpis_periodo` em si não tem teste dedicado (só os helpers e a chave). É o alvo natural da **ST-T2**: cache miss × hit, invalidação por troca de escopo e o guard de divisão por zero de `perc_ating_valor` quando `meta_mix = 0`. Smoke manual feito nesta ST cobriu os três caminhos, mas não ficou versionado. — Origem: [2026-08-04](#2026-08-04-obter-kpis-periodo-extraida).
- `du_decorridos` é calculado duas vezes em `main()` (antes e depois do RLS, linhas ~426 e ~541) e só o segundo chega aqui. Não foi tocado — é pré-existente e fora do escopo da ST-07. — Origem: [2026-08-04](#2026-08-04-obter-kpis-periodo-extraida).
- Herdada da ST-01/ST-02, ainda aberta: `main()` monta inline o bloco "Período" (expander ano/mês + "Atualizar Dados") e o `st.image` do logo — sidebar que não migrou. — Origem: [2026-08-04](#2026-08-04-pagina-config-extraida-para-pages-config).
- O bloco de drill-down (`card_page`) dentro de `main()` espelha o padrão da config (botão de voltar + `return`) e é candidato natural a uma extração equivalente — fora do escopo desta ST. — Origem: [2026-08-04](#2026-08-04-pagina-config-extraida-para-pages-config).
- `src/dashboard/ui/sidebar.py` não tem teste dedicado. O padrão de `AppTest` usado na validação é executável em CI se houver um Supabase de teste — hoje ele bate na instância real. Decidir com o `test-automation` se vale um smoke test por perfil. — Origem: [2026-08-04](#2026-08-04-sidebar-extraida-para-ui-sidebar).
- `tests/test_app_helpers.py` ainda tem nome desatualizado (testa código que vive em `kpis/gerais.py`) — segue como já sinalizado na ST-07, não é desta ST. — Origem: [2026-08-04](#2026-08-04-teste-obter-kpis-periodo).
- `du_decorridos` calculado duas vezes em `main()` — pré-existente, fora de escopo (idem ST-07). — Origem: [2026-08-04](#2026-08-04-teste-obter-kpis-periodo).
- Nenhuma nova. O item de consolidar `["CARTÃO BENEFICIO", "Venda Pré-Adesão"]` hardcoded em outros 4 pontos (`loaders.py`, `kpis/gerais.py`, `tabs/produtos.py`, `tabs/em_analise.py`) continua em aberto na ST-03 — fora do escopo de testes. — Origem: [2026-08-04](#2026-08-04-testes-pipeline-conta-valor-janela-recente).
- Divergência comentário × matriz: `# Consultor nao ve cards gerenciais` em `app.py` vs. `cards_gerenciais["consultor"] = True` em `permissions.py`. Decidir qual é a verdade (ajustar comentário ou fechar a permissão) — mudança de comportamento, fora do escopo de extração. — Origem: [2026-08-05](#2026-08-05-drilldown-de-cards-extraido-para-pages-detalhes-cards).
- Herdada da ST-01/ST-02/ST-06, ainda aberta: `main()` monta inline o bloco "Período" (expander ano/mês + "Atualizar Dados") e o `st.image` do logo — sidebar que não migrou. — Origem: [2026-08-05](#2026-08-05-drilldown-de-cards-extraido-para-pages-detalhes-cards).
- Comentário obsoleto em `app.py` ("Consultor nao ve cards gerenciais") diverge de `permissions.MATRIZ` — corrigir fora desta ST. — Origem: [2026-08-05](#2026-08-05-kpis-periodo-isp-call-site).
- O `st.image` do logo continua inline no `with st.sidebar:` — era o outro item da pendência da ST-01. Sozinho é uma linha; vale mover só se `render_periodo`/`render_sidebar_usuario` ganharem um `render_sidebar()` guarda-chuva (decisão de Fase 2). — Origem: [2026-08-05](#2026-08-05-periodo-extraido-para-ui-sidebar).
- `_diag_pontuacao` é sobrescrito pelo `consolidar_dados` do mês anterior (chamado dentro da aba Produtos): o dict que fica no `session_state` ao fim do rerun **não** é o que foi renderizado. Não afeta a tela (o expander renderiza antes), mas confunde quem inspeciona o estado. Fora do escopo desta ST. — Origem: [2026-08-05](#2026-08-05-periodo-extraido-para-ui-sidebar).
- Herdada da ST-01: `ui/sidebar.py` continua sem teste dedicado. `render_periodo` é o candidato mais fácil (default de período + `on_refresh` chamado uma vez), se houver Supabase de teste. — Origem: [2026-08-05](#2026-08-05-periodo-extraido-para-ui-sidebar).
- `tabs/pagamentos_online.py` é a única aba cujo loader **não** passa por `aplicar_rls` — preservado como está por instrução explícita desta ST. Vale uma decisão consciente (é global por natureza? deveria recortar?) numa ST de RLS, não numa de OCP. — Origem: [2026-08-05](#2026-08-05-registro-unico-de-abas-ocp).
- O registro poderia virar dado de módulo se as abas passassem a receber um contexto único em vez de ~17 parâmetros posicionais. É a próxima fronteira de OCP, e é decisão de arquitetura — não cabia aqui. — Origem: [2026-08-05](#2026-08-05-registro-unico-de-abas-ocp).
- O helper de inventário `AppTest` + o congelamento de loaders vivem só no scratchpad de cada sessão. Se a Fase 2 continuar exigindo a matriz inteira, vale promovê-lo a `tests/` ou `tools/`. — Origem: [2026-08-05](#2026-08-05-registro-unico-de-abas-ocp).
- Nenhuma. ST-03 fecha a fase 3 (`refactor/kpis-periodo-isp-fase3`): ST-01 (lógica), ST-02 (call site), ST-03 (testes) concluídas. — Origem: [2026-08-05](#2026-08-05-testes-obter-por-funcao-isp).
- Avaliar se CLT/Consignado devem ganhar coluna "Análise" (digitados) — ficaram sem, por não estar na especificação. Basta acrescentar `col_dig_tipo`/`col_dig_subtipo` na config de `_PRODS_QTD` se fizer sentido. — Origem: [2026-08-06](#2026-08-06-plano-clt-consignado-emissao-seguros).
- Reavaliar depois se os cards-resumo (`kpi_cards.py` / `calcular_kpis_qtd_produtos`, config desacoplada) também devem ganhar os novos contadores (adiado nesta rodada). — Origem: [2026-08-06](#2026-08-06-plano-clt-consignado-emissao-seguros).
- **Divergência preexistente `ITAU-360`:** valor real de `BANCO` que não está em `_PORTAB_BANCO_TO_CONSIG` (que só reconhece `ITAU`/`ITAÚ`/variações com espaço) → portabilidade desse banco pontuaria 0. Não é desta feature; exige decisão sobre `business-rules.md:21-26` (tabela do alias) vs. o dado real. — Origem: [2026-08-06](#2026-08-06-plano-clt-consignado-emissao-seguros).
- Abrir issue no `streamlit/streamlit` com a reprodução (prints de DevTools já coletados nesta investigação) — opcional agora que há um workaround via upgrade; útil só se alguém mais for atingido numa versão anterior. Não feito, sem decisão do usuário sobre isso. — Origem: [2026-08-06](#2026-08-06-popover-consultor-cortado-bug-upstream).
- Compactar a sidebar acima do filtro de Consultor — não é mais necessário para este bug especificamente, mas pode valer por outros motivos de UX. Não avaliado. — Origem: [2026-08-06](#2026-08-06-popover-consultor-cortado-bug-upstream).
- Nenhuma. Mudança testada (`pytest tests/` completo, 463 passed) e `ruff check` limpo. — Origem: [2026-08-10](#2026-08-10-evolucao-du-regiao-pre-rls).
- Aplicar as migrations 065/066 no Supabase (ainda não executado — até lá, Cobrança Consignável fica em 0/vazio por design, não é bug). — Origem: [2026-08-11](#2026-08-11-acelerador-combinado-reconquista-cobranca-consignavel).
- Testes automatizados em `tests/test_loaders.py`/`test_ui_cards.py` para: os 5 perfis, consultor desligado com produção, supervisor duplicado como consultor, os 3 regimes da barra-resumo. Só houve simulação manual até aqui. — Origem: [2026-08-11](#2026-08-11-acelerador-combinado-reconquista-cobranca-consignavel).
- `angry-man` precisa popular `valor_bruto`/`valor_liquido` (`HEADER_MAP` em `src/services/import-contratos.ts`, outro repositório) — sem isso a contagem é estruturalmente 0. — Origem: [2026-08-11](#2026-08-11-acelerador-combinado-reconquista-cobranca-consignavel).
- Validar com o usuário: perfis fora do gate (`admin`/`gestor`/ `gerente_comercial`) continuam com `cobranca_consignavel = 0` nos cards da tabela detalhada (não a barra) — ainda não perguntado explicitamente. — Origem: [2026-08-11](#2026-08-11-acelerador-combinado-reconquista-cobranca-consignavel).
- Sinalizado, não corrigido: `business-rules.md:400-402` documenta que consultores do Vai e Vem não devem entrar nos "aceleradores por consultor" — `_por_consultor_acelerador` não filtra `LOJAS_BACKOFFICE` hoje. Mesma categoria de gap (regra documentada, não implementada nesta feature). — Origem: [2026-08-11](#2026-08-11-acelerador-combinado-reconquista-cobranca-consignavel).
- "Atualizar Dados" (`_limpar_caches_periodo`) nao limpa a conversa. O escopo nao mudou, entao nao ha vazamento — mas os numeros citados em respostas antigas ficam desatualizados. Se for para limpar, o dono do estado e `tabs/chat_ia.py` e deve expor uma funcao de limpeza chamada por `app.py` (padrao de `limpar_cache_comparativos`). — Origem: [2026-08-12](#2026-08-12-aba-chat-ia-wiring-ui).
- Docstring de `permissions.py` nao documenta `tab_gestao` (lacuna pre-existente, nao tocada aqui para nao misturar escopo). — Origem: [2026-08-12](#2026-08-12-aba-chat-ia-wiring-ui).
- Nenhuma identificada. `tools.py`/`agent.py` seguem sem cobertura de integração real (por design — API Anthropic real fora do escopo de teste automatizado deste projeto). — Origem: [2026-08-12](#2026-08-12-chat-ia-testes).
- Nenhum teste automatizado dedicado foi adicionado (`tests/`) — mesma lacuna já sinalizada no progress anterior (`2026-08-consolidado.md#2026-08-11-acelerador-combinado-reconquista-cobranca-consignavel`) para toda a feature de Cobrança Consignável/acelerador combinado. Funções de renderização deste arquivo não têm testes dedicados hoje (só helpers puros, ver `tests/test_tabs_analiticos.py`), então isso segue o padrão existente do arquivo, não é uma lacuna nova. — Origem: [2026-08-13](#2026-08-13-aba-cobranca-consignavel).
- Verificação visual em browser (login real) não foi feita — sem credenciais de teste disponíveis nesta sessão. — Origem: [2026-08-13](#2026-08-13-aba-cobranca-consignavel).
- Definir mapeamento final de provider por perfil para quando o rollout deixar de ser admin-only. — Origem: [2026-08-13](#2026-08-13-chat-ia-multi-provider-admin-only).
- Validar em ambiente com credenciais reais o fluxo OpenAI (chat.completions + tool calling), além da cobertura unitária. — Origem: [2026-08-13](#2026-08-13-chat-ia-multi-provider-admin-only).
- Se a lista de bancos BMG/Help mudar, sincronizar as duas cópias de `_BANCOS_BMG_HELP` (`kpis/produtos.py` e `tabs/produtos.py`). — Origem: [2026-08-13](#2026-08-13-distribuicao-produtos-clt-consignado-toggle-banco).
- Rótulo `CLT (Qtd)` é literal em código + testes + docs — mudança de rótulo no futuro exige atualizar os três. — Origem: [2026-08-13](#2026-08-13-distribuicao-produtos-clt-consignado-toggle-banco).
- **Aplicar a migration 069** e rodar as validações 2.1-2.5. A 2.5 (nenhuma função com `proconfig IS NULL`) é a que fecha o advisor. Opcionalmente a seção 3 mede o inlining perdido — se o delta passar de ~1 s (não esperado), reemitir sem a cláusula numa 070, nunca editando a 069. — Origem: [2026-08-14](#2026-08-14-producao-valor-bruto-cobranca-consignavel).
- **Deploy do código Python** — 067/068 já estão no banco e validadas; o dashboard em produção ainda roda a versão que lê `valor` como `VALOR`. Sem risco no intervalo: as colunas novas existem e são ignoradas pelo select explícito antigo. — Origem: [2026-08-14](#2026-08-14-producao-valor-bruto-cobranca-consignavel).
- Bug encontrado na auditoria e **corrigido nesta sessão** por `database/migrations/068_faixas_acelerador_is_deflator.sql`. — Origem: [2026-08-14](#2026-08-14-producao-valor-bruto-cobranca-consignavel).
- **Sintoma:** `carregar_faixa_acelerador` faz `bool(linhas[0].get("is_deflator"))` sobre o retorno da RPC, que devolvia só `{rotulo, is_fallback}`. `.get` de chave ausente → `None` → `False`. Não quebra, mas o alerta de deflator em [`kpi_cards_reforma.py:892`](../../../src/dashboard/ui/kpi_cards_reforma.py) **nunca dispara** — a faixa "0 a 2" não é sinalizada como desconto. — Origem: [2026-08-14](#2026-08-14-producao-valor-bruto-cobranca-consignavel).
- **Causa:** a 066 foi aplicada em 2026-08-11 numa versão sem `is_deflator`; o arquivo ganhou a coluna depois (commit `b7b4dcd`, 2026-08-12), editado in-place — a violação da regra de imutabilidade é a causa raiz. — Origem: [2026-08-14](#2026-08-14-producao-valor-bruto-cobranca-consignavel).
- **Re-executar a 066 não resolveria.** O arquivo é idempotente na *estrutura* (`ADD COLUMN IF NOT EXISTS`, `DROP FUNCTION` antes do `CREATE`), mas o seed usa `ON CONFLICT ... DO NOTHING` e as 4 linhas de Ago/26 já existem: a coluna nasceria com `DEFAULT false` e a faixa "0 a 2" continuaria sem a flag. O núcleo da 068 é justamente o `UPDATE` que faltava. — Origem: [2026-08-14](#2026-08-14-producao-valor-bruto-cobranca-consignavel).
- **Decisão do `UPDATE`:** marca `ordem = 1` **apenas em períodos que ainda não têm nenhum deflator** (`NOT EXISTS`). Duas propriedades: idempotente, e não sobrescreve configuração deliberada — a 066 descreve a tabela como "configuração editável por SQL, sem deploy", então um período onde alguém já moveu a flag fica intacto. — Origem: [2026-08-14](#2026-08-14-producao-valor-bruto-cobranca-consignavel).
- **Nenhuma mudança de Python.** `_fetch_faixa_acelerador` já lê a chave com default `False`; assim que a RPC passar a devolvê-la, a flag flui sozinha. — Origem: [2026-08-14](#2026-08-14-producao-valor-bruto-cobranca-consignavel).
- **Escopo mínimo:** não toca em RLS/policy (aplicadas pela 066, inalteradas), não re-seeda faixas, não tem relação com a 067. Sem GRANTs a restaurar — a 066 nunca definiu nenhum sobre essa RPC (usa o `EXECUTE` default de `PUBLIC`). — Origem: [2026-08-14](#2026-08-14-producao-valor-bruto-cobranca-consignavel).
- Ganho de custo não medido: `_fetch_cobranca_consignavel` deixou de paginar o período inteiro (~16k linhas, ~16 round-trips) e passou a 1 request recortado. Capturar baseline de `EXPLAIN (ANALYZE, BUFFERS)` antes da 067 para comparação (query 8 do bloco de validação). — Origem: [2026-08-14](#2026-08-14-producao-valor-bruto-cobranca-consignavel).
- **`angry-man` com 10 arquivos não commitados** (incl. `import-contratos.ts`, `package.json` 1.1.0 → 1.2.0). O build 1.2.0 já foi gerado e distribuído, e o dado já está no banco — o risco é **perder o fonte de algo que já está em produção**, não a feature parar. — Origem: [2026-08-14](#2026-08-14-producao-valor-bruto-cobranca-consignavel).
- Vale confirmar com o negócio se **CLT** também pode ter Cobrança Consignável. Os dados dizem que não (razão constante de 1,0753 = spread estrutural), mas é uma leitura de dado, não uma regra escrita. — Origem: [2026-08-14](#2026-08-14-producao-valor-bruto-cobranca-consignavel).
- **Decisão de UI em aberto (levantada na auditoria):** a sub-aba "Propostas Pagas" exibe a coluna "Valor" já **consolidada**. Nas 2 propostas de Cobrança Consignável isso diverge do `VLR BASE` do arquivo de origem, e ali não há coluna de VLR BASE para conciliar. Hoje o trio Base/Bruto/Considerado só existe na sub-aba Cobrança Consignável. Opções: (a) manter — quem concilia usa a sub-aba dedicada; (b) acrescentar "Valor Base" em Propostas Pagas. Não alterado sem decisão sua. — Origem: [2026-08-14](#2026-08-14-producao-valor-bruto-cobranca-consignavel).
- Verificação visual em browser não feita — sem credenciais de teste nesta sessão (mesma lacuna do progress de 2026-08-13). — Origem: [2026-08-14](#2026-08-14-producao-valor-bruto-cobranca-consignavel).
- Validar o primeiro handoff real Claude ↔ Devin contra o contrato e ajustar apenas se surgir uma lacuna operacional concreta. — Origem: [2026-08-15](#2026-08-15-colaboracao-codex-claude-devin).
- **Validar visualmente pós-login em 768px / 1024px / 1366px, nos dois temas.** A verificação feita foi: `ruff check` limpo, suíte completa (565 passed) e boot do app (HTTP 200, sem exceção no log). **A suíte não cobre navegação nem CSS** — `test_tabs_analiticos.py` testa `_opcoes_coluna` e hierarquia de produto. É regressão-guard, não cobertura do que mudou. A nav só renderiza autenticada. Confirmar em tela dois pontos distintos: (a) as sub-navs quebram em linhas em vez de esconder itens; (b) `sac.divider` e `sac.segmented` seguem corretos em claro/escuro após a remoção das regras `.ant-*` do stylesheet (efeito esperado: nenhum). — Origem: [2026-08-18](#2026-08-18-responsividade-subnavs).
- Herdado de 2026-07-31, ainda aberto: fileiras de card com `display:flex` sem `flex-wrap` (`kpi_cards_reforma.py:172` e `:309`, `kpi_cards_pontuacao.py:116` e `:204`). — Origem: [2026-08-18](#2026-08-18-responsividade-subnavs).
- **Usuário:** rodar a 076 no SQL Editor (bloco de verificação no rodapé da migration). Não foi executada nem validada contra um Postgres — não há instância local, e DDL em produção é decisão sua. — Origem: [2026-08-18](#2026-08-18-vigencia-supervisor-plano).
- Verificar se há outras promoções não informadas. Candidatos por produção que só começa em 2026 — sinal fraco, não distingue promoção de contratação nova: GLEICIANE DA PENHA (03/2026), ROBERTA PEIXOTO LAZARO (04/2026), WESLEY STELLET LIMA. — Origem: [2026-08-18](#2026-08-18-vigencia-supervisor-plano).
- angry-man (opcional, não bloqueia): passar a data efetiva real da mudança em vez de depender do `current_date` da 077. — Origem: [2026-08-18](#2026-08-18-vigencia-supervisor-plano).
- **Achado fora do escopo, não corrigido:** `chat_ia/tools.py:84` chama `aplicar_rls_supervisores(df_sup_cmp, df_cmp)`. É exatamente o defeito 1 do doc [2026-07-09](2026-04-a-07-consolidado.md#2026-07-09-supervisor-como-consultor-exclusao-global): recortar por escopo a lista que serve **só para exclusão** faz supervisor vazar como consultor para `gerente_comercial`/`supervisor`. O `app.py` removeu essas chamadas por esse motivo; o chat de IA (criado em 08/2026) reintroduziu a única que existe hoje. Com `df_supervisores_ant` agora em uso, o vazamento passa a valer também para o período de comparação. Correção sugerida: remover a chamada (a lista de exclusão é sempre global). **Não alterado** — decisão do usuário, fora do escopo desta tarefa. — Origem: [2026-08-18](#2026-08-18-vigencia-supervisor-plano).
- Deploy do código Python (depende só das migrations, já aplicadas). — Origem: [2026-08-18](#2026-08-18-vigencia-supervisor-plano).
- **Template da planilha**: `angry-man/public/templates/Supervisores.xlsx` também precisa da coluna `DESDE`. Sem isso quem baixar o modelo segue produzindo planilha sem a coluna, e o import cai em `current_date` em silêncio. — Origem: [2026-08-18](#2026-08-18-vigencia-supervisor-plano).
- **Correção da 080 (não editar a migration, já aplicada):** o comentário dela manda re-materializar após correção retroativa no ledger. Está **incompleto** — o gatilho real é qualquer alteração em `consultores`, porque o headcount de mês passado lê o roster de HOJE. Comprovado em 2026-08-18: 3 cadastros novos (CAIQUE, JOAO BATISTA, CARLA) criados depois do backfill mudaram `activeRegistered` de 163 para 165 **em todas as competências**, inclusive 06/2025. A validação nº 2 da 080 (`publicado == ao vivo`) é, por isso, um teste ruim: falha de rotina sem indicar problema. Decisão pendente do usuário: Caderno publicado **congelado** (republicar é ato deliberado — recomendado, é o que "fechamento" significa) ou **sincronizado** (gancho pós-import no angry-man). Só a vigência do roster faz os dois coincidirem. — Origem: [2026-08-18](#2026-08-18-vigencia-supervisor-plano).
- Publicar/republicar competência pelo bereshit: `fn_materializar_caderno` já é chamável com a service role que ele usa no servidor — falta a ação de UI. Hoje publica-se pelo SQL Editor. — Origem: [2026-08-18](#2026-08-18-vigencia-supervisor-plano).
- Verificar se HELP COPACABANA NOVA teve supervisor **antes** da RAIANE: o ledger só tem a linha dela, mas a loja produz desde pelo menos 05/2026. Um antecessor perdido seria outro caso EMANUELE (produção de supervisor contando como de consultor). Pode ter sido coberta pela supervisora de HELP COPACABANA — são lojas irmãs. — Origem: [2026-08-18](#2026-08-18-vigencia-supervisor-plano).
- Auditar os **44 pisos `2020-01-01`** restantes — são "vigência presumida, não confirmada", e o caso ALCÂNTARA mostra que cada um pode esconder uma promoção ou saída não registrada. — Origem: [2026-08-18](#2026-08-18-vigencia-supervisor-plano).
- Validar em produção se a lista de bancos que aparece na Distribuição bate com a expectativa do usuário (a `_BANCO_ALIAS` cobre as variantes conhecidas hoje; se a base trouxer grafia nova, ela aparece como opção própria em vez de fundir). — Origem: [2026-08-19](#2026-08-19-distribuicao-produtos-seletor-de-banco).
- Decidir se `ITAU-360` deve fundir com `ITAU` (hoje: não funde). — Origem: [2026-08-19](#2026-08-19-distribuicao-produtos-seletor-de-banco).
- A tabela do Detalhamento passou a paginar em 100 linhas (antes rolava inteira). Alinha com as demais tabelas da aba; confirmar com o usuário se o hábito de rolagem faz falta no escopo vigente. — Origem: [2026-08-19](#2026-08-19-reconquista-detalhamento-todas-apuracoes).
- `v_reconquista` não tem `flag_elegibilidade` em índice nem a base tem índice por `ref_ano/ref_mes` — irrelevante hoje (a leitura é full scan de 3k linhas por design), revisitar se a base crescer. — Origem: [2026-08-19](#2026-08-19-reconquista-detalhamento-todas-apuracoes).
- **REMATERIALIZAÇÃO — segurar até a 091.** Ver "Snapshot: duas divergências sobrepostas" abaixo. **A instrução da 088 está incompleta** (e a migration é imutável, então fica corrigida aqui) — Origem: [2026-08-20](#2026-08-20-consultor-vigencia-granularidade-dia).
- **091 — `fn_headcount_replace(p_rows jsonb)`**: uma RPC para o arquivo inteiro (foto + datas + afastamento numa transação), no desenho da 077 — Origem: [2026-08-20](#2026-08-20-consultor-vigencia-granularidade-dia).
- **Deploy coordenado com o bereshit**: entre a migration entrar e ele ler `weightedHeadcount`, o relatório fica internamente inconsistente (headcount inteiro com produtividade sobre o peso). Têm de sair na mesma janela, junto com a rematerialização — Origem: [2026-08-20](#2026-08-20-consultor-vigencia-granularidade-dia).
- Reconciliar na fonte o **tipo** do afastamento da ERICA: o usuário descreveu licença médica, a planilha registra `Licença maternidade` — Origem: [2026-08-20](#2026-08-20-consultor-vigencia-granularidade-dia).
- **092** — `obter_caderno_fechamento` consumindo a 091: `activeConsultants` segue inteiro, entra `weightedHeadcount`, `productivity` passa a usar o peso. É a migration que **quebra contrato** com o bereshit e destrava a rematerialização das 14 competências — Origem: [2026-08-20](#2026-08-20-consultor-vigencia-granularidade-dia).
- **093** — Python: `carregar_consultores_ativos(mes, ano)` com coluna `PESO` (mudança de assinatura, 6 call sites, já aprovada); denominadores de `gerais.py` / `pontuacao.py` / `produtos.py` somam `PESO` — Origem: [2026-08-20](#2026-08-20-consultor-vigencia-granularidade-dia).
- **Feriados de 2025 — adiado por decisão do usuário** (2026-08-20), não é pendência de bug. **2026 é o ano que tem de estar correto** para o dashboard e o bereshit; anos anteriores serão corrigidos gradativamente. A tabela `feriados` tem 13 linhas, todas de 2026, então o DU de 2025 sai 1-2 dias maior que o real — subestima a fração de quem teve mês parcial em 2025, e é **nulo** para mês cheio (o feriado entra no numerador e no denominador) — Origem: [2026-08-20](#2026-08-20-consultor-vigencia-granularidade-dia).
- `_colapsar_cadastro_recente` desempata por `updated_at` sem critério secundário: as duas linhas da ERICA diferem por **304 ms**, e a ordem inversa a tiraria do universo de ativos — Origem: [2026-08-20](#2026-08-20-consultor-vigencia-granularidade-dia).
- **ETL** — `Obs` vira campo estruturado com vocabulário fechado (`AFASTAMENTO_MEDICO`, `LICENCA_MATERNIDADE`, `LICENCA_NAO_REMUNERADA`, `FERIAS`) + data de início obrigatória e retorno opcional — Origem: [2026-08-20](#2026-08-20-consultor-vigencia-granularidade-dia).
- Avisar as lojas antes da 090: trocar o denominador de "quem produziu" para "ativos ponderados" **derruba todas as médias publicadas** (folga medida de +2 a +11 pessoas por competência). É mudança de patamar, não refinamento. — Origem: [2026-08-20](#2026-08-20-consultor-vigencia-granularidade-dia).
- Os 3 contratos de 2020 (LUDYMILA, MATHEUS, TAIS) parecem erro de digitação de ano — vale corrigir na origem, não só filtrar — Origem: [2026-08-20](#2026-08-20-consultor-vigencia-granularidade-dia).
- **094 é sua para aplicar** — arquivo entregue com bloco de validação (recusas, dry run em `BEGIN/ROLLBACK`, checagem de idempotência). — Origem: [2026-08-21](#2026-08-21-angry-man-headcount-etl).
- ⚠️ **Não carregar o `HC_Colaboradores.xlsx` do repositório.** É export de março; `fn_headcount_replace` faz upsert em `consultores.status` e **reativaria 45 desligados**. Exigir export fresco. Registrado também no cabeçalho da migration. — Origem: [2026-08-21](#2026-08-21-angry-man-headcount-etl).
- **Redeploy da Edge Function `reconquista-rpc`** — a whitelist mudou. Sem isso o modo web falha com "Funcao nao permitida"; o Electron não é afetado (chama a RPC direto). — Origem: [2026-08-21](#2026-08-21-angry-man-headcount-etl).
- **RH acrescentar as cinco colunas** ao HC. Até lá o import roda em `SKIP` e o comportamento é o de hoje. — Origem: [2026-08-21](#2026-08-21-angry-man-headcount-etl).
- **Passo Python** (segue pendente, independente disto): `carregar_consultores_ativos(mes, ano)` com coluna `PESO`; denominadores de `gerais.py` / `pontuacao.py` / `produtos.py` somam `PESO`. É o que faz dashboard e Caderno concordarem. — Origem: [2026-08-21](#2026-08-21-angry-man-headcount-etl).
- Rematerializar as 14 competências — agora com botão próprio no `angry-man`, depois que o bereshit passar a ler `weightedHeadcount`. — Origem: [2026-08-21](#2026-08-21-angry-man-headcount-etl).
- Confirmar com o ETL o contrato de R$ 568,98 que sumiu de HELP SÃO GONÇALO em 07/2026 entre 18/08 e 21/08. — Origem: [2026-08-21](#2026-08-21-angry-man-headcount-etl).
- Revisar o caso HELOINA depois da primeira carga com `TIPO_AFASTAMENTO`: a janela dela precisa ser reaberta e o afastamento registrado. — Origem: [2026-08-21](#2026-08-21-angry-man-headcount-etl).
- **Ordem de deploy, agora com número:** bereshit **primeiro**, rematerialização **depois**. Invertido, o painel acusa WARNING falso em 3 das 4 competências verificadas e a produtividade não confere na tela. — Origem: [2026-08-21](#2026-08-21-bereshit-headcount-ponderado).
- A árvore do bereshit tem a evolução de UI/UX não commitada junto destas mudanças (decisão do usuário em 2026-08-21). Separar no commit se quiser diffs isolados. — Origem: [2026-08-21](#2026-08-21-bereshit-headcount-ponderado).
- Migration 094 segue pendente de aplicação (ver [progress do angry-man](2026-08-consolidado.md#2026-08-21-angry-man-headcount-etl)). — Origem: [2026-08-21](#2026-08-21-bereshit-headcount-ponderado).
- Redeploy da Edge Function `reconquista-rpc` — whitelist alterada. — Origem: [2026-08-21](#2026-08-21-bereshit-headcount-ponderado).
- Passo Python (`carregar_consultores_ativos` com `PESO`) segue pendente. — Origem: [2026-08-21](#2026-08-21-bereshit-headcount-ponderado).
- **Deploy coordenado, na mesma janela** — nesta ordem: (1) aplicar a 092; (2) subir o bereshit lendo `weightedHeadcount`; (3) rematerializar as 14. Entre (1) e (2) o relatório fica internamente inconsistente — Origem: [2026-08-21](#2026-08-21-caderno-headcount-ponderado).
- **Rematerializar as 14 competências**, não as 6 da instrução da 088 — o eixo de headcount muda todas. Bloco pronto no fim da 092 (a tabela `caderno_fechamento_snapshot` usa `ano`/`mes`, não `competencia_*`) — Origem: [2026-08-21](#2026-08-21-caderno-headcount-ponderado).
- **Avisar as lojas da cauda**, não todas — ver a tabela de impacto acima — Origem: [2026-08-21](#2026-08-21-caderno-headcount-ponderado).
- **Passo Python** — `carregar_consultores_ativos(mes, ano)` com coluna `PESO`; denominadores de `gerais.py` / `pontuacao.py` / `produtos.py` somam `PESO`. Segue pendente e é o que faz dashboard e Caderno concordarem. **Não chamar de "093"**: o número virou arquivo `.sql` (`093_rls_deny_explicito.sql`) — a própria migration registra a desambiguação no cabeçalho — Origem: [2026-08-21](#2026-08-21-caderno-headcount-ponderado).
- Confirmar com o ETL o contrato de R$ 568,98 que sumiu de HELP SAO GONCALO em 07/2026 (ver check 7). Se foi cancelamento legítimo, nada a fazer além de rematerializar — Origem: [2026-08-21](#2026-08-21-caderno-headcount-ponderado).
- Janelas com início em **2026-09-01** (CAMILLY e VICTOR voltando para COPACABANA) são futuras em relação a hoje — é o backfill datando a posição do cadastro atual no mês seguinte. Não afeta competência fechada, mas vale confirmar que é intencional antes do ETL escrever — Origem: [2026-08-21](#2026-08-21-caderno-headcount-ponderado).
- **Aplicar a 031** no SQL Editor (backup já feito). Ordem e verificação na seção abaixo — Origem: [2026-08-21](#2026-08-21-performance-advisor-triagem).
- Depois de aplicar, confirmar no advisor que os 3 `idx_rsnap_*` sumiram e que o total cai de 17 para 14 avisos — Origem: [2026-08-21](#2026-08-21-performance-advisor-triagem).
- **Dispensar (dismiss) os 14 restantes** no painel, para o advisor voltar a mostrar só o que é novo. Todos estão justificados aqui e nos cabeçalhos da 060 e da 031 — Origem: [2026-08-21](#2026-08-21-performance-advisor-triagem).
- Auditar drift de índices no mesmo espírito da [2026-08-21-rls-deny-explicito](2026-08-consolidado.md#2026-08-21-rls-deny-explicito): a 031 é o caso inverso do RLS de `reconquista` — migration escrita e nunca aplicada, em vez de mudança aplicada sem migration. Vale um diff entre `pg_indexes`/`pg_class` e o que `database/migrations/` declara — Origem: [2026-08-21](#2026-08-21-performance-advisor-triagem).
- Dispensar (dismiss) os 14 restantes no painel do advisor — Origem: [2026-08-21](#2026-08-21-performance-advisor-triagem).
- Auditar drift de índices (segue aberto) — Origem: [2026-08-21](#2026-08-21-performance-advisor-triagem).
- **093 ainda NÃO aplicada.** Não há Postgres local — a migration não foi validada contra banco nenhum, só revisada. O bloco de validação no fim do arquivo tem os 4 checks — Origem: [2026-08-21](#2026-08-21-rls-deny-explicito).
- Antes de aplicar, checar grants residuais de `anon` em `reconquista` (a 028 nunca revogou os defaults do schema `public`): `SELECT grantee, privilege_type FROM information_schema.role_table_grants WHERE table_name = 'reconquista' AND grantee IN ('anon','authenticated');` — Origem: [2026-08-21](#2026-08-21-rls-deny-explicito).
- Depois de aplicar, confirmar que os dois avisos somem do advisor e que `SELECT count(*) FROM v_reconquista` não muda — Origem: [2026-08-21](#2026-08-21-rls-deny-explicito).
- **Auditar drift semelhante** — se o RLS de `reconquista` foi ligado pelo Studio, pode haver mais objetos em produção que nenhuma migration descreve. Vale um diff entre `pg_class.relrowsecurity` / `pg_policy` e o que `database/migrations/` declara — Origem: [2026-08-21](#2026-08-21-rls-deny-explicito).
- **Rematerializar as 14 competências** depois que o bereshit passar a ler `weightedHeadcount` — o passo 3 da ordem de chamada. — Origem: [2026-08-25](#2026-08-25-denominador-ponderado-dashboard).
- Migration **095** segue pendente de aplicação (ver [progress do mesmo dia](2026-08-consolidado.md#2026-08-25-headcount-guardas-cadastro)). — Origem: [2026-08-25](#2026-08-25-denominador-ponderado-dashboard).
- **Peso por pessoa** não existe. Se o filtro de consultor precisar do denominador ponderado, é uma extensão da 091 — decisão à parte. — Origem: [2026-08-25](#2026-08-25-denominador-ponderado-dashboard).
- Conferir os cards em tela: a verificação foi numérica (loader + KPIs + testes), não visual. — Origem: [2026-08-25](#2026-08-25-denominador-ponderado-dashboard).
- **095 é sua para aplicar** — arquivo com bloco de validação em 7 passos (assinatura única, recusas, idempotência real, `updated_at` intocado, status preservado, contador disparando, transferência não virando saída), todos em `BEGIN/ROLLBACK`. — Origem: [2026-08-25](#2026-08-25-headcount-guardas-cadastro).
- **Decidir sobre fechar janela por status** — parâmetro novo exige `DROP FUNCTION` + redeploy do `angry-man` na mesma janela. Alternativa: RPC dedicada de desligamento pontual. — Origem: [2026-08-25](#2026-08-25-headcount-guardas-cadastro).
- **Passo Python** (segue pendente, e é o que faz dashboard e Caderno concordarem): `carregar_consultores_ativos(mes, ano)` sobre `fn_headcount_ponderado`, denominadores de `gerais.py` / `pontuacao.py` / `produtos.py` somando peso. — Origem: [2026-08-25](#2026-08-25-headcount-guardas-cadastro).
- **Redeploy da Edge Function `reconquista-rpc`** — continua pendente da sessão de 21/ago (whitelist já no código). — Origem: [2026-08-25](#2026-08-25-headcount-guardas-cadastro).
- **RH acrescentar as cinco colunas.** Até lá o import roda em `SKIP`. — Origem: [2026-08-25](#2026-08-25-headcount-guardas-cadastro).
- Itens da revisão **não** implementados, por serem de menor impacto: `Obs` saiu do template (o contrato §2 dizia que continuaria) e `observacao` de afastamento nunca é enviado pelo importador, apesar de constar no contrato §3.1 e ser lido pela 094. — Origem: [2026-08-25](#2026-08-25-headcount-guardas-cadastro).
- `ativos_com_janela_fechada` conta linha, não pessoa — mesma assimetria que o contador novo evita. Não tocado para não mexer em número já reportado. — Origem: [2026-08-25](#2026-08-25-headcount-guardas-cadastro).
- Decidir sobre `excluir_supervisores` (normalizar na origem muda números publicados). — Origem: [2026-08-31](#2026-08-31-performance-por-colaborador-gestao).
- `peso_headcount_escopo` devolve `None` quando há um consultor selecionado na sidebar, porque "não existe peso por pessoa" (`gerais.py:85-89`). Agora existe: `carregar_vinculos_consultores` poderia sustentar o card também nesse filtro. — Origem: [2026-08-31](#2026-08-31-performance-por-colaborador-gestao).
- A frente de origem do plano (ST-00 → ST-11) segue de pé para o contrato do Bereshit e para congelar snapshots por competência. Esta entrega não a substitui — calcula ao vivo, sem congelamento. — Origem: [2026-08-31](#2026-08-31-performance-por-colaborador-gestao).
- Toda linha mensal e semanal publica consideredDaysBasis = ELIGIBLE_LINK_DAYS e absenceCoverage = NONE. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- A apuração transitória não consulta consultor_afastamento e a UI não usa a expressão dias efetivamente trabalhados. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- Numerador individual inclui somente produção paga de consultores, excluindo supervisores pela âncora da competência e excluindo VAI E VEM. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- Soma de paidEffective individual por loja/competência reconcilia com productivity.paidByConsultants da mesma revisão, com tolerância monetária de R$ 0,01. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- 0 <= consideredWorkingDays <= periodWorkingDays em todas as linhas. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- Transferência cria segmentos por consultantId + storeId sem duplicar produção ou dias. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- O identificador provisório é a chave de nome normalizado usada pelos ledgers; a apuração falha com diagnóstico se detectar homônimo ou identidade ambígua. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- Linha com pago = 0 e dias = 0 usa produtividade 0 por proteção; pago > 0 com dias = 0 bloqueia a publicação com diagnóstico e nunca cai para quantidade de produtores. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- Semanas usam ISO segunda-domingo e somente as oito semanas completas mais recentes até o fechamento são publicadas. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- Mensal e semanal derivam da mesma CTE diária e usam a data de pagamento como data do evento pago. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- Competências fechadas permanecem congeladas até rematerialização deliberada. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- A visão gerencial usa somente competências fechadas e interrompe variação quando há lacuna ou mudança de base. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- Gerente sem escopo, sem REGIAO_ATUAL ou sem loja permitida recebe resultado vazio, nunca dados globais. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- Gerente com múltiplas regiões vê somente a união das lojas da própria carteira atual. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- A UI mostra produção dos consultores, dias elegíveis, produtividade por dia elegível, variação contra a competência anterior e decomposição por loja. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- A UI mostra aviso permanente sobre ausência de cobertura e não oferece score, alerta, quadrante ou ranking individual nesta fase. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- Card, série, tabela e exportação reconciliam para o mesmo filtro e competência. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- Loaders novos seguem fetch sem cache + wrappers _atual/_historico; snapshots históricos usam TTL longo. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- Migrations contêm consultas de verificação de invariantes, grants mínimos e rollback documentado. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- ruff check passa em cada Python alterado e a suíte pytest afetada passa integralmente. — Origem: [2026-08-31](#2026-08-31-plano-produtividade-gerencial-sem-afastamentos).
- **Migration 096 ainda não aplicada.** Enquanto isso, numerador e denominador ainda discordam sobre *quem é supervisor*: o numerador usa a âncora do último dia (085), o peso conta dias proporcionais (091). São 0,4348 pessoa (0,38%) em 07/2026, pela medição da própria 096 — que é exatamente o que ela alinha. O Python foi entregue antes da migration que o torna consistente. — Origem: [2026-08-31](#2026-08-31-populacao-unica-numerador-dashboard).
- **`num_lojas` ficou com o viés que `num_consultores` perdeu** (`gerais.py`): ainda conta lojas *que produziram*. Verificado em 06, 07 e 08/2026 — 48 = 48 nos três meses, então hoje é inócuo. Assimetria latente; o frame de headcount já traz a contagem de escopo pronta. — Origem: [2026-08-31](#2026-08-31-populacao-unica-numerador-dashboard).
- **`carregar_consultores_ativos()` devolve 169 pessoas, das quais 47 são supervisores.** Não é bug — todos os consumidores chamam `excluir_supervisores` no ponto de uso, e o padrão está documentado em `loaders.py`. Mas o nome e a docstring da função não avisam. Vale uma linha na docstring antes que o próximo consumidor tropece. — Origem: [2026-08-31](#2026-08-31-populacao-unica-numerador-dashboard).
- Conferir os cards em tela: a verificação foi numérica, não visual. — Origem: [2026-08-31](#2026-08-31-populacao-unica-numerador-dashboard).
