# Componentes de UI

## streamlit-antd-components (sac)

Biblioteca externa (não faz parte do Streamlit padrão). Import:

```python
import streamlit_antd_components as sac
```

### ⚠️ Onde se estiliza um componente `sac` — e onde **não**

O `sac` é custom component (`components.declare_component`), então cada
instância vive **dentro de um iframe**. Duas consequências que não são
óbvias e que já custaram código morto no projeto:

1. **Seletor `.ant-*` em `assets/dashboard_style.css` não faz nada.** CSS
   do documento pai não atravessa o iframe. Não falha, não avisa: só não
   aplica.
2. **`var(--mg-*)` também não atravessa.** Custom properties são
   herdadas pela árvore do documento, e o iframe é outro documento — as
   vars estão no `:root` do pai. Mesmo que o seletor casasse, o valor
   seria irresolvível.

**O único caminho que funciona** é a injeção via JS em
`ui/theme.py`, que alcança `iframe.contentDocument` e escreve um
`<style id="mgcred-theme">` dentro de cada iframe. É por isso que aquele
bloco recebe as cores em hex (de `_NATIVE_THEME`) em vez de usar as vars
do design system — não é descuido, é a consequência (2) acima.

O `sac.segmented` da versão atual desenha com Mantine e pega as cores do
tema nativo. As regras `.ant-segmented*` injetadas não casam com nada
(medido em 2026-12-03); mire `.mantine-SegmentedControl-*`.

Em 2026-08-18 o stylesheet do pai foi zerado de regras `.ant-*`: eram ~85
linhas que nunca aplicaram (tabs, divider, segmented). Se você precisa
mudar a aparência de um `sac.segmented`, mexa em `ui/theme.py`, não no
stylesheet.

**Custo medido (2026-12-02).** Cada instância `sac` é um iframe que
executa o bundle do componente (2,4 MB de JS). Num repro isolado, montar
6 `sac.divider` custou ~430 ms de thread principal no Chromium e +28 MB
de heap JS; 6 separadores nativos custaram ~30 ms, o mesmo que nenhum.
Por isso o `sac.divider` saiu do projeto (próxima seção). Sobram os 6
`sac.segmented`. Antes de acrescentar outro componente `sac`, considere
esse custo e a dependência da injeção de JS para o modo escuro, que falha
na primeira visita (progress 2026-12-02).

### Divisor — separar seções lógicas

Usar entre **toda** seção lógica. Nunca empilhar grupos de KPI sem
divisor.

```python
from src.dashboard.components.divisor import divisor

divisor(label="Analise de Produtos", icon="sell", color="blue")
```

- **Nativo, não `sac`.** É um `st.html` no próprio documento, com estilo
  `.mg-divisor` em `assets/dashboard_style.css` e cores dos tokens
  `--mg-*`. O modo escuro vem do tema, sem JS. Substituiu o
  `sac.divider` em 12/2026.
- `color`: `"blue"` (seção principal), `"gray"` (subseção/tabela),
  `"green"`, `"orange"`. Cor fora dessa lista levanta `ValueError`.
- `icon`: **Material Symbols** (`bar_chart`, `sell`, `storefront`,
  `group`, `table_chart`, `location_on`, …), o mesmo vocabulário do
  `st.pills`. Nome inválido não quebra: a fonte desenha o texto do nome
  na tela. Por isso `tests/test_components_divisor.py` valida todo
  ícone literal contra `streamlit.material_icon_names.ALL_MATERIAL_ICONS`
  e falha se `sac.divider` voltar ao código.
- Rótulo é escapado (`html.escape`) e não passa por markdown: `$` não
  vira LaTeX.

### Tabs — ⛔ `sac.tabs` não é usado em lugar nenhum

🚫 **Não use `sac.tabs`. Nenhuma navegação do projeto usa — nem
primária, nem sub-navegação.** O `sac` roda dentro de um iframe e o CSS
empacotado na lib tem `.ant-tabs-nav-more{display:none}` — o botão de
overflow do antd está escondido, então as abas que não cabem na largura
ficam **inacessíveis** (não apenas cortadas). CSS do documento pai não
atravessa o iframe, logo **não há correção possível do lado do app**.

O critério antigo ("ok onde o número de itens é pequeno e estável") foi
abandonado em 2026-08-18: ele não segura. Analíticos tinha 6 itens
"estáveis" até "Cobrança Consignável" entrar; com 7 rótulos longos,
"Distribuição de Produtos" — o último da lista — sumiu em telas menores.
Item novo é justamente o que ninguém prevê, e o modo de falha é silencioso
(não quebra, não loga: a aba só deixa de existir para quem tem tela
pequena). Toda navegação usa `st.pills`.

### Navegação — `st.pills` (primária e sub)

A nav principal do `app.py` usa `st.pills`:

```python
# Fonte de verdade única das abas: permissao + rotulo + icone + render.
registro_abas = (
    _AbaNav("tab_produtos", "Produtos", "sell",
            lambda: render_tab_produtos(df_f, ...)),
    _AbaNav("tab_rankings_lojas", "Rankings", "emoji_events",
            _render_rankings),          # def local: tem statements
    ...
)
rotulos_visiveis = [
    aba.rotulo for aba in registro_abas if pode_ver(aba.permissao, role)
]
icones_aba = {aba.rotulo: aba.icone for aba in registro_abas}
renders_aba = {aba.rotulo: aba.render for aba in registro_abas}

tab = st.pills(
    "Navegacao principal",
    options=rotulos_visiveis,
    default=rotulos_visiveis[0],
    required=True,                       # nunca cair sem aba selecionada
    format_func=lambda r: f":material/{icones_aba[r]}: {r}",
    label_visibility="collapsed",
    key="nav_principal",
)

_render_aba = renders_aba.get(tab)       # sem else: chave fora do
if _render_aba is not None:              # registro nao renderiza nada
    _render_aba()
```

- **Aba nova = uma entrada no registro** (+ a chave em
  `permissions.MATRIZ`). Não existe `if/elif` de despacho para manter em
  sincronia — era a duplicação que o registro matou.
- O `render` é um **callable de aridade zero**: closure sobre os frames
  já carregados em `main()`. Só o da aba selecionada executa, então
  loader próprio de aba (Rankings, Pagamentos Online, Gestao) continua
  sendo pago só por quem abre a aba. Quando o preparo precisa de
  *statements*, a entrada aponta para um `def` local em vez de lambda.
- O `st.pills` **descarta** valor de `session_state` fora de `options` e
  cai no `default` — o gate de perfil é `rotulos_visiveis`, e `tab` só
  assume rótulo visível.

- O button group nativo tem `flex-wrap: wrap` — as abas **quebram em
  linhas** em vez de sumirem quando não cabem.
- Retorna o rótulo selecionado, então o **render é lazy** (só o branch
  ativo executa). `st.tabs` nativo **não** serve aqui: renderiza o
  conteúdo de todas as abas no mesmo rerun.
- Ícones são Material Symbols (`:material/<nome>:`), não Bootstrap.
  Nomes válidos: `streamlit.material_icon_names.ALL_MATERIAL_ICONS`.
- Estilo em `assets/dashboard_style.css`, escopado por
  `.st-key-nav_principal` (classe que o Streamlit gera para widgets com
  `key`).
- **Seletor de cada pill (Streamlit 1.66):** `button[data-variant="pills"]`,
  com `[aria-checked="true"]` na selecionada e `"false"` nas demais.
  - Até 12/2026 as regras miravam `[data-testid="stBaseButton-pills"]`
    / `-pillsActive`, que a 1.66 não gera mais. Nenhum estilo de pill
    aplicava, e nada avisou.
  - `tests/test_css_seletores.py` lê o bundle do Streamlit instalado e
    falha se o stylesheet citar um `data-testid` que não existe nele. É
    o que pega o próximo upgrade que renomear um testid.
- ⚠️ O flex container **não** é o `[data-testid="stButtonGroup"]` (esse
  é só o wrapper label + grupo), e sim o `> div` filho. Para centralizar
  as pills: `justify-content: center` + `margin-inline: auto` **nesse
  filho**. Não use `width="stretch"` para isso — o wrapper de cada botão
  vira `width: 100%` e cada pill cai numa linha.

#### Sub-navegação — mesmo `st.pills`, um degrau menor

Sub-navs seguem o mesmo componente, com três diferenças. Call sites:
`tabs/analiticos.py` (sub-nav de Analíticos + as sub-tabs internas de
Reconquista), `tabs/rankings.py` e `tabs/produtos.py` (produtos de
"Emissão e Seguros", dentro de um `st.fragment` — ver abaixo).

```python
# Mapa rótulo → Material Symbol, constante de módulo.
_ICONES_ANALITICOS = {"Propostas Pagas": "check_circle", ...}

opcoes = ["Propostas Pagas", "Em Analise", ...]
if not _is_consultor:                       # gate de perfil = a lista
    opcoes.append("Distribuicao de Produtos")

menu = st.pills(
    "Sub-navegacao de Analiticos",
    options=opcoes,
    default=opcoes[0],
    required=True,
    format_func=lambda r: f":material/{_ICONES_ANALITICOS[r]}: {r}",
    label_visibility="collapsed",
    key="nav_analiticos",               # `nav_*` → CSS compartilhado
)
```

1. **Chave `nav_*`.** O CSS é um bloco só em `dashboard_style.css`
   listando `.st-key-nav_analiticos`, `.st-key-nav_rankings`,
   `.st-key-nav_reconquista` e `.st-key-nav_produtos_qtd`. Sub-nav nova
   = nova chave **e** a chave
   acrescentada nesse bloco (o seletor é explícito, não um prefixo:
   `.st-key-nav_*` não existe em CSS).
2. **Alinhada à esquerda**, ao contrário da primária (centralizada) —
   por isso o bloco de sub-nav **não** tem `justify-content: center` nem
   `margin-inline: auto`. É o que preserva a hierarquia visual.
3. **Tipografia um degrau menor** (0.8rem vs 0.85rem; 0.74rem abaixo de
   768px).

O gate de perfil vive na **lista de `options`**, como na primária: o
`st.pills` descarta valor de `session_state` fora de `options` e cai no
`default`, então um consultor nunca fica preso numa sub-aba que deixou de
existir para ele. O mesmo mecanismo serve para gate por **vigência**: a
sub-aba "Promessa Diária" de Reconquista só entra nas `options` a partir
de 09/2026, e quem volta a um mês anterior cai no `default`.

#### `st.tabs` calcula todas as abas — use `st.pills` quando o conteúdo pesa

O `st.tabs` executa o corpo de **todas** as abas a cada rerun; o
navegador só troca a visível. Até 12/2026, "Emissão e Seguros" (aba
Produtos) eram 6 `st.tabs`: o cálculo dos 6 produtos respondia por
35-50% do rerun inteiro no escopo de admin/gerente, em toda interação.
Com `st.pills` só o escolhido é calculado. O preço é que a troca deixa de
ser instantânea (passa a ser rerun); o `st.fragment` abaixo o reduz a
0,3-0,5 s.

**Widget dentro de conteúdo condicional perde o estado.** O Streamlit
apaga o estado de widget que não aparece num run: com `st.pills`, o
toggle "Somente BMG/Help" de CLT voltava a desligado depois de ir a
outro produto e voltar. Copie para uma chave própria e restaure **antes**
de criar o widget, sem `value=`:

```python
persistida = f"_persist_{chave}"
if chave not in st.session_state:
    st.session_state[chave] = st.session_state.get(persistida, False)
valor = st.toggle(rotulo, key=chave)
st.session_state[persistida] = valor
```

#### `st.fragment` — interação que não precisa do app inteiro

Usado em `tabs/produtos.py::_render_emissao_seguros` (12/2026, primeiro
uso no projeto). Clique num widget **dentro** do fragmento re-executa só
a função decorada: cards, prioridades e gráficos do resto da tela não
rodam (medido: troca de produto em 0,3-0,5 s e zero execuções do app
inteiro).

- O fragmento recebe os frames **já recortados** (RLS + filtros) do
  último run completo. Mudança de perfil, filtro ou período vem da
  sidebar, que fica fora dele — e isso é rerun completo, que redesenha o
  fragmento com os frames novos. Nunca carregue nem recorte dado dentro
  do fragmento.
- O fragmento só escreve dentro de si. Nada de `st.sidebar` nem de
  container criado fora dele.
- Candidato bom: seção com widgets próprios cujo efeito fica na seção
  (sub-seleção, flag local). Candidato ruim: widget cujo valor outra
  parte da tela lê.

### Segmented — sub-seleção dentro de uma aba

```python
sel = sac.segmented(
    items=[
        sac.SegmentedItem(label="Lojas",       icon="shop"),
        sac.SegmentedItem(label="Consultores", icon="people"),
    ],
    align="start",
    use_container_width=False,
)
tipo = "loja" if sel == "Lojas" else "consultor"
```

#### Quando o rótulo é dinâmico: `st.pills`, não `sac.segmented`

`sac.segmented` continua o padrão para sub-seleção de rótulo **curto e
fixo** (Pagas/Em Análise/Cancelados, Lojas/Consultores). Quando o rótulo
carrega dado — a sub-nav de Reconquista mostra o período ("Liga ·
09/2026", "Promessa Diária · 09/2026", "Detalhamento · todos os meses";
a partir de 11/2026, "Promessa Diária · Maciça 202612 (05/11 a 02/12)",
via `rotulo_promessa_macica` em `ui/kpi_cards_reforma.py`; o escopo
"Fim de relacionamento · mês" do Detalhamento saiu em 02/10/2026) — use
`st.pills`, pelo mesmo motivo que tirou o `sac.tabs` das sub-navs: o
`sac` roda em iframe, o que não cabe fica **inacessível** e o CSS do
documento pai não atravessa. Rótulo que cresce com o dado não tem
largura previsível. Bônus: widget nativo é dirigível por
`session_state` em `AppTest` (ver `TestRenderReconquistaDetalhamento`);
widget em iframe, não.

**A chave NÃO é `nav_*`** (`key="rec_det_escopo"`): isso é filtro de
tabela, não navegação, e não deve herdar o CSS de sub-nav — fica com o
estilo nativo do `st.pills`, um degrau abaixo da sub-nav. `nav_*` só
para navegação de verdade.

## Tabelas — `exibir_tabela`

Em renderers de tab **nunca** usar `st.dataframe` diretamente. Sempre:

```python
from src.dashboard.components.tables import exibir_tabela

exibir_tabela(df)
exibir_tabela(df, colunas_moeda=["VALOR"], colunas_numero=["pontos"])
```

`exibir_tabela` aplica formatação PT-BR automática, `hide_index=True`,
`width="stretch"` e estilos consistentes com o design system.

Exceção: fora de renderers de tab (ex.: breakdowns rápidos em
`_render_tab_em_analise`) pode-se usar `st.dataframe` direto, sempre com
`width="stretch"` e `hide_index=True`.

## Tab renderer pattern

Cada aba é uma função pública `render_tab_*` em `src/dashboard/tabs/*.py`
(um arquivo por aba: `produtos.py`, `regioes.py`, `rankings.py`,
`analiticos.py`, `evolucao.py`, `em_analise.py`, `detalhes.py`,
`pagamentos_online.py`, `gestao_consultores.py`). `app.py` importa e
despacha pelo registro de abas (acima), conforme o rótulo que o
`st.pills` devolve. Contrato:

- Recebe todos os DataFrames já filtrados (pós-RLS) e os parâmetros de período.
- Chama funções de `src/dashboard/kpis/*.py` para KPIs e
  `src/dashboard/ui/charts.py` para figuras.
- Renderiza com `divisor` → gráfico → divisor → tabela.
- **Não** executa queries nem aplica RLS (já foi feito em `app.py`).

**Exceção — dado que só uma aba consome.** Quando um DataFrame é usado
por uma única aba, ele é carregado *dentro* dela (lazy), não em
`app.py`: quem está em outra aba não paga a query nem a consolidação.
Nesse caso a aba executa a cadeia inteira — `consolidar_dados` →
`aplicar_nomes_display_produto` → `aplicar_rls` → `aplicar_filtros_ui` —
e memoiza o resultado em `st.session_state` sob uma chave que **precisa**
carregar os mesmos componentes de segurança de `_chave_kpis` (período,
perfil efetivo, escopo, filtro de lojas ordenado, filtro de consultor):
a chave é a fronteira entre perfis. Único caso hoje:
`tabs/produtos.py::_carregar_mes_comparativo` (mês anterior e mesmo mês
do ano anterior, para as curvas do gráfico acumulado e do heatmap).

A chave também **precisa** da revisão do dado (`_revisao_frame` do
retorno de `consolidar_dados`), não só do escopo. Sem ela, a função
cacheada nem é chamada enquanto o escopo não muda: o TTL do loader não
tem efeito e o frame fica congelado pela sessão inteira. Por isso
`consolidar_dados` é chamada a cada render — um cache hit, com custo de
milissegundos e sem request — e só nomes, RLS e filtros são memoizados.

**Figura memoizada por estado.** O gráfico completo de produtos e o mapa
região × produto (`tabs/produtos.py::_grafico_produtos_memoizado` e
`_heatmap_memoizado`, ambos sobre `_memo_por_estado`) ficam em
`session_state` e só são refeitos quando a chave muda. A chave tem três
partes:

1. a chave de escopo dos comparativos, que é a fronteira de segurança;
2. `get_theme()`, porque as cores entram na figura;
3. `_revisao_entradas` dos frames e dos feriados que a figura consome,
   que dá a atualidade.

Mesmo desenho de `_chave_kpis`: segurança e atualidade não se
substituem. Figura nova memoizada segue essa receita, e o teste trava
cada parte (`TestGraficoProdutosMemoizado`, `TestHeatmapMemoizado`). O
mapa usa frames pré-RLS de propósito (comparativo da organização), mas o
escopo entra na chave mesmo assim: é a regra, não uma exceção calculada.

```python
# src/dashboard/tabs/produtos.py
def render_tab_produtos(df, df_metas_produto, categorias, ano, mes, dia_atual, df_sup, ...):
    divisor(label="Analise de Produtos", icon="inventory_2", color="blue")

    df_prod = calcular_kpis_por_produto(df, df_metas_produto, categorias, ano, mes, dia_atual, df_sup)
    fig = criar_grafico_produtos(df_prod)
    st.plotly_chart(fig, width="stretch")

    divisor(label="KPIs por Produto", icon="table_chart", color="gray")
    exibir_tabela(df_prod)
```

Gating de render é centralizado em `src/dashboard/permissions.py`:
`app.py` só inclui uma aba nas `options` do `st.pills` se
`pode_ver(aba.permissao, role)` retorna `True`.

## Messages

```python
st.success("OK")
st.info("Info")
st.warning("Atenção")
st.error("Erro")
```

Preferir `st.info` com prefixo `📌 **Resumo:**` para notas explicativas
(padrão observado em breakdowns BMG Med/Vida Familiar).

## Session state

```python
if "key" not in st.session_state:
    st.session_state.key = default_value

st.session_state.key = new_value
st.rerun()  # força rerun após mudança de estado
```

## Tema

A fonte única é o **tema nativo duplo** do Streamlit (`[theme.light]` e
`[theme.dark]` em `.streamlit/config.toml`). Ele segue o sistema
operacional e guarda a escolha no navegador. `src/dashboard/ui/theme.py`
só acompanha:

- `get_theme()` — tema deste run (`"light"` | `"dark"`), resolvido em
  `aplicar_tema()`.
- `set_theme_mode(mode)` — grava o pedido do toggle (`"light"`, `"dark"`
  ou `"system"`). Vale por **um** run: o navegador só informa o tema novo
  (`st.context.theme.type`) na interação seguinte.
- `aplicar_tema()` — injeta as variáveis `--mg-*` dos dois temas e um
  script em `st.iframe` (same-origin, alcança `window.parent`). O script:
  - mantém `html[data-theme]` igual ao tema nativo, sem rerun;
  - cumpre o pedido do toggle clicando no item do menu nativo, com o menu
    invisível durante o clique;
  - clica num botão oculto para refazer gráficos e logo quando o tema
    muda fora do toggle (um rerun por tema, com trava contra laço);
  - injeta as cores nos iframes do `sac`.
- **CSS que só vale num tema** usa `html[data-theme="light"]` ou
  `html[data-theme="dark"]`, não `if get_theme()` no Python.
- **Não defina `color-scheme` no CSS do projeto:** o script lê o tema
  nativo por ele.
- **Não defina `base` em `[theme]`:** fixa um tema só.
- **`<script>` em `st.markdown`/`st.html` não executa** (nem falha nem
  avisa). Script vai em `st.iframe`. Catraca:
  `tests/test_ui_theme.py::TestScriptSoEmIframe`.
- `carregar_estilos_customizados()` — carrega `assets/dashboard_style.css`.
- `ocultar_widgets_nativos()` — esconde menu ⋮, botão de deploy e status
  widget. Esconde os três **individualmente**: ocultar
  `[data-testid="stHeader"]` inteiro leva junto o
  `stExpandSidebarButton` e deixa a sidebar sem como reabrir. Quem
  decide *para quem* ocultar é o chamador (`app.py` aplica a não-admins).
- `render_overlay_fresh_login(nome)` — overlay de transição pós-login
  (fade-out por animação CSS, sem rerun). O chamador consome a flag
  `_fresh_login` de `st.session_state`; o módulo não conhece perfil.
- `CHART_COLORS` / `_CHART_THEME` / `_NATIVE_THEME` — paletas para Plotly
  e tema nativo (a última é igual ao `config.toml`; um teste trava).
  Todas OKLCH-aproximadas em hex (Streamlit não suporta `oklch()` em
  `config.toml`).

`app.py` chama `carregar_estilos_customizados()` e `aplicar_tema()` no
início de `main()`. O segmented toggle na sidebar (☀/🖥/🌙) grava o pedido
e chama `st.rerun()`. Toda cor de gráfico **deve** vir do
`CHART_COLORS` (ver [conventions.md](conventions.md)).

### Design tokens (CSS custom properties)

Todos os componentes consomem tokens `--mg-*` definidos em
`_CSS_VARS` (theme.py) e injetados no `:root`:

**Cores de superfície:**
- `--mg-bg` — app background (warm neutral light / warm black dark)
- `--mg-surface` — card / surface background
- `--mg-surface-elevated` — popovers, tooltips, dropdowns
- `--mg-sidebar-bg` — background da sidebar

**Texto:**
- `--mg-text` — corpo principal
- `--mg-text-muted` — rótulos, captions, secundário
- `--mg-text-subtle` — terciário, hints

**Bordas:**
- `--mg-border` — separadores sutis, bordas de cards
- `--mg-border-strong` — inputs, hover de cards

**Accent + estados:**
- `--mg-primary`, `--mg-primary-hover`, `--mg-primary-soft`,
  `--mg-primary-ring`
- `--mg-success` / `--mg-warning` / `--mg-danger` (+ variantes `-soft`):
  **borda, barra e fundo**
- `--mg-{success,warning,danger,primary}-text`: **texto** de status, com
  pelo menos 4,5:1 nos dois temas (trava:
  `tests/test_contraste_tema.py`). No Python, `get_status_text_color`;
  `get_status_color` devolve hex e serve só para borda e barra.
- `--mg-on-primary` — texto sobre fundo `--mg-primary`

**Sombras (elevation system em camadas):**
- `--mg-shadow-xs` — cards em repouso, status widgets
- `--mg-shadow-sm` — cards default
- `--mg-shadow-md` — cards hover, chart-card hover, hero default
- `--mg-shadow-lg` — popovers, hero hover

**Radius / spacing:**
- `--mg-radius-sm` (6px) / `--mg-radius-md` (8px) /
  `--mg-radius-lg` (12px) / `--mg-radius-xl` (16px)
- `--mg-space-xs` (4) / `sm` (8) / `md` (12) / `lg` (16) /
  `xl` (24) / `2xl` (32) / `3xl` (48)

Novos componentes **devem** consumir esses tokens; nunca hardcode cores
ou sombras em CSS ou HTML inline. Para suavizar texto, use
`--mg-text-muted` ou `--mg-text-subtle`, não `opacity`.

### KPI cards (`.mg-prod-card`)

Sistema unificado em `src/dashboard/ui/kpi_cards.py`. Variantes:

| Classe | Uso |
|---|---|
| `.mg-prod-card` | Base neutra |
| `.mg-prod-card--hero` | KPI principal destacado (Total Pago) |
| `.mg-prod-card--success/warning/danger` | Status por meta |
| `.mg-prod-card--mix` | KPI primário / mix geral (hoje só no card "Mix Geral" de `criar_cards_metas_produto`, que não é chamado — o app só o reexporta) |
| `.mg-prod-card--neutral` | KPI informativo sem meta |

Aliases `.mg-prod-card--accent-teal/indigo` redirecionados para
`--neutral` (mantidos para backwards compat).

Sparklines: helper `_sparkline_svg(values, width=180, height=36)`
retorna SVG inline. Usa classes `.mg-spark-line/area/dot` que herdam
`--mg-primary`.

#### HTML de card: nunca deixar uma variável opcional numa linha própria

No `st.markdown(..., unsafe_allow_html=True)`, uma linha só de espaços
encerra o bloco HTML. O resto do card, recuado 4 ou mais espaços, vira
bloco de código na tela. Uma linha opcional que pode valer `""` vai
colada na linha anterior: `...<br>{linha_opcional}`.

Caso real (09/12/2026): a linha "dos quais MC" dos cards Em Análise e
Cancelados (`render_kpis_contexto`) ficava numa linha própria. Em mês
sem MC no pipeline, o card inteiro aparecia como código. O teste
`TestContextoSemLinhaEmBranco` (`tests/test_ui_cards.py`) exige zero
linhas em branco no HTML.

### Veredito de meta MIX nos cards — sempre pela regra do MIX

Os quadros que dizem se a meta MIX foi batida (Falta para Meta, Para
Onde Estamos Indo, Resumo Executivo, Meta Diária do consultor) recebem
`metas_produto` e passam por `avaliar_regra_mix` /
`projetar_regra_mix` (`kpis/gerais.py`). Nunca derive o veredito de
`kpis["perc_ating_valor"]` ou `kpis["gap_valor"]` (total puro). Exceção
deliberada (11/2026): o **número** do card "📊 % Mix Atingido" e o % /
"Proj. MIX" do Resumo são o total ÷ meta MIX — leitura de volume, não
veredito; o ✅/"✓ Meta Atingida" continua pela regra. Texto do
estado parcial: `mensagem_regra_mix` / `nomes_pendentes_mix`
(`ui/kpi_cards_reforma.py`) — já trocam `$` por `&#36;`, porque duas
moedas na mesma linha de `st.markdown` viram LaTeX. Regra completa em
[business-rules.md](business-rules.md#regra-do-mix--meta-atingida-exige-cada-produto-102026).

### Responsividade dos cards — use `cqi`, não `vw`

`st.columns` só empilha abaixo de **640px de viewport**
(`breakpoints.columns` do Streamlit) — e é media query de *viewport*,
não de container. Entre 640px e ~1200px as colunas apenas encolhem, sem
empilhar. Por isso:

- `.mg-prod-card`, `.mg-kpi-hero` e `.mg-kpi-context` declaram
  `container-type: inline-size` (nome `kpi-card`).
- Tipografia dentro deles usa `clamp(min, Ncqi, max)` — escala pela
  largura **do card**. Nunca `vw`: superdimensiona dentro de coluna
  estreita ou do carrossel `#mg-mix-scroll`.
- **Calibre o coeficiente `cqi` por largura de card real.** Converter
  `vw → cqi` mantendo o número encolhe o texto em telas grandes (o card
  é muito mais estreito que o viewport). Régua do projeto: reproduzir o
  tamanho desejado na largura de card de uma tela grande (~510px para 3
  cards hero, ~395px para 4 cards de contexto, em ~1620px de conteúdo) e
  deixar o `max` acima disso, para o texto acompanhar o card em
  monitores maiores.
- **`cqi` mede o *content box* do container**, não o border box —
  desconte o `padding` do card ao calibrar (o `.mg-kpi-context` tem
  18/20px, e menos nos breakpoints).
- **Quando a mesma classe serve larguras muito diferentes, use
  `calc(fixo + Ncqi)`, não `Ncqi` puro.** `.mg-kpi-context` aparece em
  três regimes: linha `flex:1` (~390–530px), carrossel Produtos MIX
  (~240–340px) e cards de dimensão em `detalhes` (`max-width:300px`).
  Com coeficiente puro, calibrar para um regime trava os outros no
  `min` do `clamp`. A parcela fixa é o piso legível; o `cqi` é o
  crescimento.
- **Media query de viewport anula container query.** Um
  `@media (max-width:1024px){ .x { font-size: 12px } }` sobrescreve o
  `clamp(..., cqi, ...)` e prende o texto no valor fixo. Se o
  breakpoint precisa mesmo reduzir, reduza mantendo a fórmula fluida.
- Grids em HTML custom usam
  `repeat(auto-fit, minmax(min(Npx, 100%), 1fr))`, não `repeat(N, 1fr)`.
- `div[data-testid="column"]` também é container (`kpi-col`), usado
  pelas regras `@container` de `[data-testid="stMetric"]`.

**Markdown não é processado dentro de bloco HTML bruto.** Em
`st.markdown(..., unsafe_allow_html=True)` ou `st.html`, use
`<strong>`; `**negrito**` aparece com os asteriscos literais.

**`_card_contexto` (`ui/kpi_cards_reforma.py`) aplica
`.replace(",", ".")` no card inteiro** — é assim que `f"{n:,}"` vira
separador de milhar BR. O efeito atinge *todo* o HTML do card, não só o
valor: qualquer vírgula literal no `label`/`sub` (texto de legenda ou
CSS como `clamp(10px,1.2vw,20px)`, `rgba(0,0,0,.5)`) sai como ponto.
Escreva a copy do card sem vírgula; se precisar de CSS com vírgula,
coloque-o no `<div>` externo da fileira, que não passa pelo helper.
