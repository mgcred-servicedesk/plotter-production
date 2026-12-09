# Camada de Dados — Supabase

## Cliente

```python
from src.config.supabase_client import get_supabase_client

def _sb():
    return get_supabase_client()
```

## Views e RPCs (preferir sobre joins na aplicação)

| Objeto | Tipo | Uso |
|---|---|---|
| `v_contratos_dashboard` | view | contratos pagos com joins + flags já resolvidos + `created_at` (rótulo "Atualizado em" no status bar). Expõe também `valor_bruto`/`valor_liquido` (065, com `COALESCE` para `valor`) e `is_cobranca_consignavel`/`valor_consolidado` (067) — **nenhuma delas é NULL** |
| `obter_contratos_pagos_json(p_mes, p_ano)` | RPC | pagos do período de `v_contratos_dashboard` num JSON único, com as colunas de `_COLS_CONTRATOS_PAGOS` (163). Fonte de `_fetch_contratos_pagos`: o keyset da view reexecutava os joins a cada página (~9 s/mês). Coluna nova no loader exige `CREATE OR REPLACE` da função — o loader **recusa** resposta sem a coluna (`RespostaContratosPagosIncompleta`) |
| `v_contratos_cancelados` | view | contratos cancelados agregados |
| `obter_cancelados_classificados(p_mes, p_ano)` | RPC | cancelados (30 dias) + coluna `classificacao` (redigitada/recuperada/liquido); matching por nome+categoria no banco (ver [business-rules.md](business-rules.md)) |
| `obter_pontuacao_periodo(p_mes, p_ano)` | RPC | pontuação final por consultor/loja/região |

> **Depreciado:** `obter_contratos_cancelados(p_mes, p_ano)` (migration 003)
> foi substituída por `obter_cancelados_classificados`. Mantida no banco por
> ora; **remover em migration futura** (`DROP FUNCTION`) quando confirmado que
> nada mais a consome.

Migrações em `database/migrations/` (numeradas sequencialmente a partir de 001). Nunca consultar
`contratos` diretamente quando uma view cobre o caso — a view já
encapsula joins, filtros de status e resolução de `grupo_dashboard`/`grupo_meta`.

### Atributos obrigatórios em toda função SQL nova

Não são opcionais nem estilísticos — cada um tem consequência observável:

| Atributo | Por quê |
|---|---|
| `SET search_path = ''` (ou `= public` se a função referenciar tabelas sem qualificar) | O Supabase Security Advisor sinaliza o que faltar (`function_search_path_mutable`). `pg_catalog` continua sendo pesquisado implicitamente, então builtins e operadores resolvem normalmente com o path vazio |
| `PARALLEL SAFE` quando a função é pura | O default é `PARALLEL UNSAFE`, e **uma** função unsafe na lista de SELECT desabilita plano paralelo para *toda* query sobre a view que a usa |
| `IMMUTABLE` / `STABLE` conforme o caso | O default é `VOLATILE`, que impede qualquer avaliação antecipada |

> **`CREATE OR REPLACE FUNCTION` não herda atributo omitido.** O manual: *"All
> other function properties are assigned the values specified or implied in the
> command"* — o que não for **repetido** volta ao default. Ao substituir uma
> função, reemita `IMMUTABLE`/`STABLE`, `PARALLEL SAFE` e o `SET search_path`
> mesmo que não sejam o objeto da mudança, e confirme depois com
> `SELECT provolatile, proparallel, prosecdef, proconfig FROM pg_proc WHERE proname = '...'`.

Custo conhecido de `SET search_path`: a cláusula grava `pg_proc.proconfig`, e o
planner **recusa inlinear** função SQL nessa condição (`inline_function`,
`clauses.c`) — a função passa a custar ~1-3 µs por chamada em vez de virar
expressão. Isso quase nunca importa (ver migration 069: ~32k chamadas ⇒
~30-100 ms, uma vez a cada 30 min de cache). Se em algum caso importar, **meça
o `EXPLAIN ANALYZE` antes** de abrir exceção, e registre a medição.

## Loaders (`src/dashboard/loaders.py`)

Todas as funções `carregar_*` consumidas pelo `app.py` vivem em um
único módulo `src/dashboard/loaders.py`. Cada uma segue o padrão
descrito abaixo (`_fetch_*` + `_*_atual` + `_*_historico` + wrapper
público). Principais:

| Função | Retorno | Cache `_atual` / `_historico` |
|---|---|---|
| `carregar_periodo_dashboard(mes, ano, on_progress=None)` | `DadosPeriodo` (7 frames do período, já normalizados) | — (compõe os loaders abaixo; sem cache próprio) |
| `consolidar_dados(mes, ano)` | `(df, df_metas, df_sup)` pagos | 30 min / 24 h |
| `carregar_contratos_em_analise(mes, ano)` | DataFrame pipeline | 15 min / 6 h |
| `carregar_contratos_cancelados(mes, ano)` | DataFrame cancelados | 15 min / 6 h |
| `carregar_margem_complementar_temporada(ano_macica)` | DataFrame MC da temporada (ver [seção](#margem-complementar--temporada-migration-160)) | 15 min / 24 h (por temporada, não por mês) |
| `carregar_metas_produto(mes, ano)` | DataFrame metas por produto | 6 h / 24 h |
| `carregar_metas_consultor(mes, ano, loja)` | dict `{meta_prata, meta_ouro}` | 6 h / 24 h |
| `carregar_pontuacao_efetiva(mes, ano)` | DataFrame via RPC | 6 h / 24 h |
| `carregar_categorias()` | DataFrame estático | 24 h |
| `carregar_lojas_regioes()` | `(lojas, regioes)` | 24 h |
| `carregar_consultores_cadastro()` | lista de nomes | 24 h |
| `carregar_ultimo_periodo()` | `{mes, ano}` mais recente | 24 h |

`carregar_periodo_dashboard` é o entrypoint que o `main()` usa: compõe a
carga do período inteiro, aplica as regras do pipeline
(`aplicar_conta_valor` + `filtrar_janela_recente`, mesmo instante de
referência para análise e cancelados) e normaliza os nomes de display.
**Não aplica RLS** — devolve os frames completos, porque o `main()`
precisa dos snapshots pré-RLS. O progresso é reportado por callback
(`on_progress: Callable[[str], None]`): a camada de dados não conhece
`st.status`/`st.empty`; quem exibe decide o formato do rótulo.

### Exemplo — view (paginada por keyset)

> Keyset numa view **pesada** paga os joins dela a cada página. Os
> pagos do mês inteiro saem por `obter_contratos_pagos_json` (163); o
> keyset de `v_contratos_dashboard` segue só em recortes pequenos com
> filtro próprio (ex.: Cobrança Consignável).

```python
all_data = _paginar_keyset(
    lambda: (
        _sb()
        .from_("v_contratos_dashboard")
        .select("*")
        .eq("periodo_id", periodo["id"])
        .order("id")
        .limit(_PAGE_SIZE)
    ),
    "id",
)
```

### Exemplo — RPC

```python
resp = (
    _sb()
    .rpc("obter_pontuacao_periodo", {"p_mes": mes, "p_ano": ano})
    .execute()
)
df = pd.DataFrame(resp.data or [])
```

RPC com resultset potencialmente **> 1000 linhas**: nunca paginar com
`.range()` — o PostgREST reexecuta a função inteira a cada página.
Padrão do projeto: variante `*_json` (migration 057) que agrega o
resultado da função original em JSON único (`json_agg` +
`COALESCE('[]')`) e é chamada **uma vez**, sem `.range()`/`.limit()`:

```python
resp = _sb().rpc("obter_cancelados_classificados_json", params).execute()
all_data = resp.data or []   # lista já parseada pelo postgrest-py
```

As funções originais (`RETURNS TABLE`) são mantidas para debug/uso
manual no SQL Editor.

## Paginação

Supabase limita respostas a 1000 linhas. O padrão canônico é **keyset
pagination** via helper `_paginar_keyset` (loaders.py) — cursor
`WHERE chave > último ORDER BY chave LIMIT N`:

```python
_PAGE_SIZE = 1000

all_data = _paginar_keyset(
    lambda: (
        _sb()
        .from_("v_reconquista")
        .select("*")
        .order("co_adesao")
        .limit(_PAGE_SIZE)
    ),
    "co_adesao",
)
```

Regras:

- A `coluna_chave` deve ser **única** (PK ou UNIQUE) — chave repetida
  faz linhas serem puladas entre páginas. Chaves em uso:
  `v_contratos_dashboard.id` (PK), `v_pagamentos_online_efetivo.proposta`
  (PK), `v_reconquista.co_adesao` (UNIQUE), `consultores.id` (PK),
  `consultor_vigencia.id` (PK), `supervisor_vigencia.id` (PK).
  `v_reconquista_liga.co_adesao`, `v_reconquista_promessa.co_adesao`,
  `v_reconquista_elegivel.co_adesao` e `v_reconquista_extrator.co_adesao`
  são únicos **só por período** (UNIQUE `(periodo_id, co_adesao)`): o
  keyset por `co_adesao` só vale com `.eq("ano")` + `.eq("mes")`
  (`_liga_periodo`, `_promessa_periodo`, `_carteira_periodo`,
  `_extrator_periodo`). Leitura de vários períodos é período a período,
  como `_liga_desde` / `_promessa_desde` (badges da Promessa Diária e da
  Carteira Elegível).
- **Loader sob demanda:** `carregar_carteira_elegivel` não entra em
  `carregar_reconquista` — só a sub-aba *Carteira Elegível* o chama (o
  card não precisa das ~3 mil linhas). A aba importa o loader direto,
  como `tabs/produtos.py`.
- **Nunca paginar por `nome`.** `consultores` tem nomes duplicados de
  propósito (desligamento em linha nova) — é o que
  `_colapsar_cadastro_recente` existe para resolver. Chave repetida
  pula linhas na virada da página.
- A query base deve trazer `.order(coluna_chave)` e `.limit(_PAGE_SIZE)`.
- **OFFSET é proibido em novos loaders**: cada página com OFFSET
  reordena o resultset inteiro (sort que spilla para temp files —
  dreno do Disk IO Budget, ver migration 054 e progress doc
  2026-07-08). A exigência de ordenação estável do commit `705885b`
  continua valendo — agora garantida pela chave única.

### Paginar não custa request a mais enquanto couber numa página

`_paginar_keyset` encerra quando a página volta **incompleta**
(`len(batch) < limite`). Com o volume de hoje — ~112 consultores
ativos, ~400 linhas no ledger de vínculos — é exatamente a mesma
leitura única de antes: **uma** requisição. A segunda só aparece quando
há mais de uma página, que é justamente o caso em que a leitura sem
paginação perderia dado.

Isso importa no plano Nano, e é por isso que
`tests/test_loaders_paginacao_cadastro.py` **mede páginas servidas**,
não só o resultado. O único custo extra é quando o total é múltiplo
exato de `_PAGE_SIZE`: página cheia é indistinguível de "há mais", e
uma requisição a mais confirma o fim.

> **Ao escrever teste de loader, use `ClienteFakePaginado`**
> (`tests/conftest.py`). Os duplos antigos ignoravam
> `.order`/`.limit`/`.gt` e devolviam tudo num `.execute()` — com eles,
> um loader **sem** paginação passava exatamente como um paginado. Foi
> por isso que o truncamento silencioso do item 6 da revisão de 09/2026
> nunca apareceu na suíte.

### Exceção deliberada: Reconquista pagina a base inteira

`_reconquista_todos()` **não** filtra por mês no servidor — pagina
`v_reconquista` inteira (uma vez, TTL 10min) e o loader fatia em pandas
(`_fatiar_ref`). A tabela é truncada e realimentada a cada import e cabe
em poucos milhares de linhas (3,2k em 8 apurações, 08/2026); com o
filtro server-side eram **três** consultas por período selecionado
(mês, anterior, próximo) e trocar de mês refazia todas. Trocar de mês
agora não bate no Supabase, e é essa mesma base que serve a lista
completa do analítico.

Não é licença para largar filtro no cliente: vale porque a base é
pequena, limitada por construção (truncate a cada carga) e **inteira**
consumida pela tela. Base que cresce sem teto continua filtrando no
servidor.

## Estratégia de cache — `_atual` vs `_historico`

Mês corrente é volátil; meses passados são imutáveis. Todo loader de
dados quebra em **três funções**:

1. **Wrapper público** `carregar_*` — faz branch com `_eh_mes_atual()`.
2. **`_fetch_*`** — executa a query (sem cache).
3. **Dois wrappers cacheados** `_*_atual` (TTL curto) e `_*_historico` (TTL longo).

```python
def _eh_mes_atual(mes: int, ano: int) -> bool:
    hoje = datetime.now()
    return mes == hoje.month and ano == hoje.year


def carregar_contratos_pagos(mes: int, ano: int) -> pd.DataFrame:
    """TTL real: 30min para mes corrente, 24h para historico."""
    if _eh_mes_atual(mes, ano):
        return _contratos_pagos_atual(mes, ano)
    return _contratos_pagos_historico(mes, ano)


def _fetch_contratos_pagos(mes: int, ano: int) -> pd.DataFrame:
    """Executa a query sem cache."""
    ...


@st.cache_data(ttl=1800)   # 30 min
def _contratos_pagos_atual(mes: int, ano: int) -> pd.DataFrame:
    return _fetch_contratos_pagos(mes, ano)


@st.cache_data(ttl=86400)  # 24 h
def _contratos_pagos_historico(mes: int, ano: int) -> pd.DataFrame:
    return _fetch_contratos_pagos(mes, ano)
```

### Convenções de TTL

| Tipo de dado | `_atual` | `_historico` |
|---|---|---|
| Contratos pagos (`consolidar_dados`) | 1800s (30 min) | 86400s (24 h) |
| Contratos em análise e cancelados | 900s (15 min) | 21600s (6 h) |
| Margem Complementar — temporada (`_atual` = até 30/04 da maciça) | 900s (15 min) | 86400s (24 h) |
| Pontuação (RPC) | 21600s (6 h) | 86400s (24 h) |
| Metas / Metas por produto | 21600s (6 h) | 86400s (24 h) |
| Categorias, Períodos, Feriados | 86400s (24 h) | — (imutável) |

Config estática sem `mes`/`ano` pode usar um único `@st.cache_data(ttl=86400)`.

### Invalidar cache quando a **semântica** muda (`cache_version`)

TTL resolve dado velho, não **definição** velha. Quando o significado de
uma coluna muda (ex: `VALOR` passando de `VLR BASE` para
`valor_consolidado` na migration 067), o cache de 24 h do histórico
continuaria servindo o número calculado pela regra antiga.

O mecanismo canônico do projeto é um parâmetro `cache_version: int` na
assinatura da função cacheada, passado explicitamente pelo dispatcher.
Incrementá-lo faz as próximas chamadas usarem outra chave de cache.
O nome **não pode começar com `_`**: o Streamlit exclui esses argumentos
do hash. O antigo `_cache_version` não versionava os argumentos; editar
o código do próprio wrapper podia invalidar o cache incidentalmente.

```python
def consolidar_dados(mes, ano):
    if _eh_mes_atual(mes, ano):
        resultado = _consolidar_atual(mes, ano, cache_version=4)
    else:
        resultado = _consolidar_historico(mes, ano, cache_version=4)
```

Bumpar ao mudar a semântica de um frame, **sempre com comentário dizendo
o porquê** (o histórico de bumps é a única trilha do que mudou). Cobre o
deploy de *código*; mudança de *dado* com o app no ar (ex: o ETL passando
a popular uma coluna) é resolvida pelo botão "Atualizar Dados" do seletor
de período — **só admin** (`permissions.MATRIZ['atualizar_dados']`).

O botão **não** usa `st.cache_data.clear()`. O cache é do processo, e o
clear global derrubava inclusive os meses fechados de todos os usuários.
A próxima tela de cada um pagava a carga fria inteira, medida em 42–74 s
(progress 2026-11-27c). `_limpar_caches_periodo` chama:

- `loaders.limpar_caches_atualizar_dados()`, que limpa
  `CACHES_ATUALIZAR_DADOS`: mês corrente, fotos vivas, cadastros e
  catálogos. `categorias` entra porque alimenta a consolidação do mês;
- `dias_uteis.limpar_cache_feriados()`.

`CACHES_PRESERVADOS_NO_REFRESH` são os `*_historico`. Correção de dado
de mês fechado vai pelo `cache_version` no deploy, ou espera o TTL de 24h.

**Cache novo em `loaders.py` precisa entrar numa das duas tuplas.** A
catraca `tests/test_limpeza_cache_atualizar_dados.py` lê os
`@st.cache_data` do módulo via AST e falha se algum ficar de fora. Ela
também falha se a lista de preservados deixar de ser exatamente a dos
`*_historico`.

Validar o versionamento com o wrapper decorado e um fetch falso: chamadas
com a mesma versão reutilizam o resultado; outra versão executa o fetch
novamente. Inspecionar apenas a assinatura não comprova invalidação.
Cada cache interno continua com TTL e versão próprios: versionar uma
consolidação não invalida automaticamente os loaders que ela chama.

## Colunas padronizadas após `_fetch_*`

| Coluna | Tipo | Notas |
|---|---|---|
| `LOJA` | str | uppercase |
| `REGIAO` | str | uppercase |
| `CONSULTOR` | str | uppercase |
| `TIPO_PRODUTO` | str | uppercase |
| `TIPO OPER.` | str | de `tipo_operacao` — identifica BMG MED, Seguro, etc. |
| `SUBTIPO` | str | uppercase; subproduto (`NOVO`, `REFIN`, `MARGEM COMPLEMENTAR`, `SUPER CONTA`, `13º`). Exibido como "Subproduto" na aba Analíticos |
| `VALOR` | float | **valor CONSOLIDADO** — vem de `valor_consolidado` (migration 067), não de `valor`. Igual ao `VLR BASE` fora da Cobrança Consignável; `VLR BRUTO` nela. É o que todo KPI de produção e a pontuação somam. Ver [business-rules.md](business-rules.md#produção-pelo-vlr-bruto-valor-consolidado) |
| `VALOR_BASE` | float | `VLR BASE` cru (`contratos.valor`), só auditoria/exibição. **Nunca somar como produção**: não recebe os zeramentos de `conta_valor`/emissão que o `VALOR` recebe. Invariante na camada de fetch: `VALOR >= VALOR_BASE` |
| `pontos` | float | lowercase — campo computado |
| `DATA` | datetime | `pd.to_datetime(..., errors="coerce")` |
| `CREATED_AT` | datetime (UTC) | `pd.to_datetime(..., utc=True)`; usado pelo status bar para "Atualizado em" (convertido para `America/Sao_Paulo` na exibição) |
| `grupo_dashboard` | str \| None | da view / `categorias_produto` |
| `grupo_meta` | str \| None | idem |
| `conta_valor` | bool | se False → `VALOR = 0` no agregado |
| `conta_pontuacao` | bool | se False → `pontos = 0` |

### Fallback de categoria (`produtos.categoria_id` NULL)

O ETL faz upsert integral de `produtos` a cada import; quando a planilha
renomeia um tipo (ex: `CONSIG PRIV` → `CLT`, `CNC ANT` → `ANT. DE BENEF.`)
o `categoria_id` volta a `NULL` e as linhas chegam sem
`categoria_codigo`/`grupo_dashboard` (migration `061`).

`_preencher_categoria_fallback(df)` (loaders) mapeia `TIPO_PRODUTO` →
`categoria_codigo` via `_TIPO_PARA_CATEGORIA` e reidrata
`grupo_dashboard`/`grupo_meta`/`conta_valor`/`conta_pontuacao` a partir de
`carregar_categorias()`. Aplicado nos **três** fluxos de contrato — pagos
(`_executar_consolidacao`), em análise e cancelados (`_fetch_*`). Só
preenche colunas que já existem no frame (em análise/cancelados não
expõem `grupo_meta` nem `conta_pontuacao`). Correção definitiva é no ETL.

### Modalidade da tabela versionada (`produtos_modalidade_periodo`)

Migration 135. Tabela `(produto_id, periodo_id)` PK → `modalidade`
(`NORMAL`|`FLEX`), `competencia` (1º dia do mês, preenchida por trigger a
partir de `periodos` — o importador não envia), `created_at`/`updated_at`.
Escrita só via `fn_admin_import` (está no `v_allowed`): upsert com
`p_on_conflict = 'produto_id,periodo_id'` ou delete+insert com
`p_delete_where = {"periodo_id": ...}` (o DELETE roda a cada chamada —
`deleteWhere` só no primeiro lote do mês). Leitura ampla igual a
`produtos`/`pontuacao` (RLS + `SELECT USING (true)` + GRANT SELECT
anon/authenticated) — o angry-man lê com a chave anon para achar o
último mês importado; **não** trocar por policy deny.

Regra de negócio em
[business-rules.md](business-rules.md#modalidade-da-tabela-normal--flex--por-tabela-e-mês).
Superfícies SQL:

| Objeto | O que expõe |
|---|---|
| `fn_modalidade_tabela(produto_id uuid, data_cadastro date) → text` | canônica; `'SEM TABELA'` sem produto |
| `fn_modalidade_tabela_fallback(produto_id uuid, data_cadastro date) → boolean` | `TRUE` se não veio do mês exato; nunca NULL |
| `v_contratos_dashboard.modalidade` / `.modalidade_fallback` (2 últimas colunas) | mesma regra **inline** (subquery escalar) |
| `obter_contratos_em_analise_json` / `obter_cancelados_classificados_json` | chaves `modalidade`, `modalidade_fallback` no fim de cada objeto |

- **Custo.** A view replica a regra inline em vez de chamar a função:
  função SQL com subquery nunca é inlinada, e a chamada custou ~30x a
  subquery escalar (medido em ~99k linhas, 825 ms × 27 ms). Coluna não
  selecionada não entra no plano — **selecione `modalidade` só onde for
  usar** (nada de `select("*")` na view). Mudar a regra = mudar a função
  **e** a view (validação de paridade no fim da migration 135).
- O dashboard Python ainda **não** lê essas colunas (`_COLS_CONTRATOS_PAGOS`
  não as inclui) — entra quando alguma tela consumir.

## Dias úteis e feriados

**Nunca** calcular dias úteis inline. Sempre:

```python
from src.shared.dias_uteis import calcular_dias_uteis

du_total, du_dec, du_rest = calcular_dias_uteis(ano, mes, dia_atual)
```

O módulo carrega feriados da tabela `feriados` (cache 24h) e exclui
sábados/domingos. CRUD de feriados vive em `src/dashboard/feriados_mgmt.py`
(página admin).

### Ausência de feriado × falha ao consultar

São estados **distintos**, e confundi-los custava 24 horas de números
errados:

| Resultado | Significa | Cacheado? |
|---|---|---|
| `set()` | nenhum feriado no período | sim |
| `FeriadosIndisponiveis` | a consulta falhou | **não** |

Até 09/2026 a falha também devolvia `set()`, de dentro da função
cacheada: uma indisponibilidade de 1 segundo virava "nenhum feriado
neste mês" pelo TTL inteiro. Sem erro na tela — só `total_du` inflado,
meta diária menor e projeção maior.

`st.cache_data` **não guarda exceção** (verificado, com teste), então
deixar o erro subir já garante que a próxima tentativa refaça a
consulta. `carregar_feriados` segue devolvendo `set()` para não
derrubar o dashboard, mas antes registra: log de erro e marca em
`periodos_com_feriados_indisponiveis()`, que `app.py` lê para avisar o
usuário de que os dias úteis daquele período estão estimados. Um
sucesso posterior apaga a marca.

**Padrão a repetir:** dentro de função cacheada, falha de I/O deve
*levantar*, nunca devolver o valor-vazio do caminho feliz — senão o
cache promove o erro a resposta válida.

### Quem depende do calendário (e é limpo no CRUD)

Feriado não mora só no cache de feriados. O CRUD
(`feriados_mgmt._limpar_cache_feriados`) limpa **só** o que deriva dias
úteis — nunca `st.cache_data.clear()`, que derruba contratos e metas de
todos os usuários:

| Onde | Como depende | Como é invalidado |
|---|---|---|
| cache de feriados (`dias_uteis`) | direto | `limpar_cache_feriados()` |
| `carregar_headcount_ponderado` | RPC `fn_headcount_ponderado` lê `feriados` no SQL | `loaders.limpar_caches_de_calendario()` |
| `_vinculos_consultores_atual/_historico` | `_dias_uteis_competencia` | idem |
| KPIs em `session_state` (gerais, metas diárias, qtd) | `du_total` calculado por dentro | calendário na revisão da chave (`_revisao_calendario`) — cada sessão invalida sozinha |

Cache novo que dependa de feriado entra em `loaders.CACHES_DE_CALENDARIO`.
A catraca `tests/test_limpeza_cache_calendario.py` deriva a lista do
código e das migrations (última definição de cada função SQL) e falha
se faltar alguém.

## Fim de relacionamento — Liga (migration 143)

`fim_relacionamento_liga` armazena a foto completa do arquivo por
`periodo_id`, inclusive `qtde = 0`; o total contabilizado soma `qtde`.
A competencia escolhida e a visao do arquivo (10/2026 na primeira carga),
nao o mes de `data_fim_relacionamento`. As datas de contrato e fim de
relacionamento sao preservadas. O recorte de 90 dias vem da fonte e nao
e recalculado pelo relogio do dashboard/importador.

A RPC `fn_importar_fim_relacionamento_liga(p_periodo_id, p_rows)` valida
TODO o lote antes de substituir a competencia numa unica transacao.
Rejeita lote vazio, ADE duplicada, qtde fora de 0/1, identificadores
invalidos e datas ausentes/impossiveis. Trava a linha do periodo para
serializar reimportacoes concorrentes. Resolve loja por `cod_bmg` com
sucessora e consultor por nome exato (sem diferenca de caixa) + loja,
priorizando a loja encontrada; conserva textos quando nao resolve.

A view `v_fim_relacionamento_liga` e `security_invoker`, com os escopos
`regiao`, `loja` e `consultor`. Tabela/view negam anon/authenticated;
leitura do dashboard usa service_role e aplica `_filtro_rls_reconquista`
antes de totais/filtros/render. Escrita e RPC somente service_role,
via JWT admin/gestor na Edge Function `reconquista-rpc` do Angry-man.
O novo analitico nao altera os KPIs de Reconquista nem o acelerador.

A migration inclui bloco independente `FDR_VALIDATION_BEGIN` para
conferir carga/reimportacao, preservacao de qtde 0, competencias
isoladas, rejeicoes e permissoes dentro de `BEGIN`/`ROLLBACK`.

## Margem Complementar — temporada (migration 160)

`carregar_margem_complementar_temporada(ano_macica)` chama a RPC
`obter_margem_complementar_temporada_json(p_ano_macica)` uma vez (padrão
057, ~1,5–3 mil linhas, sem paginação; retry de 57014 via
`_executar_rpc`, qualquer outro erro sobe e nunca é cacheado como
vazio). Regra de negócio em
[business-rules.md#margem-complementar-temporada](business-rules.md#margem-complementar-temporada).

- **Frame** (`COLUNAS_MARGEM_COMPLEMENTAR_TEMPORADA`, contrato fixo de
  `kpis/margem_complementar.py`): `ID` (str), `CONTRATO_ID`,
  `NUM_PROPOSTA`, `DATA_CADASTRO`, `LOJA`, `REGIAO` (point-in-time),
  `REGIAO_ATUAL`, `CONSULTOR`, `BANCO`, `TIPO OPER.` (textos nulos →
  `""`), `VALOR` (float; nulo levanta), `STATUS_MC` (estado observado:
  `PAGO`/`CANCELADO`/`ABERTO`/`LIQUIDADA`), `DATA_STATUS_BANCO`,
  `DATA_STATUS_PAGAMENTO` (datetime64, NaT se nulo),
  `REDIGITADA_TEMPORADA` (bool). Temporada sem MC = frame vazio com
  essas colunas. Sem nome de cliente.
- **Sem RLS no loader**: frame global; o consumidor aplica `aplicar_rls`
  (colunas `REGIAO_ATUAL`/`LOJA`/`CONSULTOR` presentes).
- **Cache por temporada, não por mês**:
  `_margem_complementar_temporada_atual` (TTL 15 min) enquanto
  hoje ≤ 30/04/Y — inclui temporada futura, que vem vazia —;
  `_margem_complementar_temporada_historico` (TTL 24 h) depois. Ambos
  com `cache_version=1`; o `_atual` entra em `CACHES_ATUALIZAR_DADOS`, o
  `_historico` em `CACHES_PRESERVADOS_NO_REFRESH`.
- **`produto_id = ANY(ARRAY(subquery))` em vez de JOIN com `produtos`**
  (decisão da 160): com o array o planner faz BitmapAnd entre
  `idx_contratos_produto_id` e `idx_contratos_cadastro_status`; com JOIN
  varria a faixa de datas inteira (25.868 contratos, 13.817 buffers, 1,3 s
  em 2027 contra 1.694 buffers, 0,38 s). Repetir o padrão ao filtrar
  contratos por atributo de produto numa janela longa.
