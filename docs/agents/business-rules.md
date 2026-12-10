# Regras de Negócio

Regras obrigatórias em qualquer cálculo de KPI. Divergir delas quebra
produção.

## Pontuação

`pontos = VALOR × PTS`

- `PTS` vem da tabela `pontuacao` via RPC `obter_pontuacao_periodo(p_mes, p_ano)`.
- `VALOR` é o campo `valor` do contrato, sempre convertido com `float(c.get("valor", 0))`.
- Se `conta_pontuacao = False` na categoria → `pontos = 0`.
- Se `conta_valor = False` na categoria → `VALOR = 0` no agregado.

### Portabilidade — alias por banco

> **A partir de 10/2026 a Portabilidade tem taxa própria.** Ver
> [Portabilidade — taxa própria](#portabilidade--taxa-própria--102026).
> O alias abaixo vale até 09/2026 e como fallback.

Até 09/2026 a categoria `PORTABILIDADE` **não tinha entrada própria
consumida** em `pontuacao`. O multiplicador é herdado do `CONSIG_<banco>`
correspondente ao `BANCO` do contrato:

| `BANCO` (normalizado) | Categoria de pts usada |
|---|---|
| `BMG` / `BANCO BMG` | `CONSIG_BMG` |
| `C6 BANK` / `C6` / `BANCO C6` | `CONSIG_C6` |
| `ITAU` / `ITAÚ` / `BANCO ITAU` / `BANCO ITAÚ` | `CONSIG_ITAU` |

`CONSIG_PRIV` **não se aplica a portabilidade** (produto distinto). Bancos
não mapeados permanecem com `PONTOS = 0`.

Resolvido em código ([`src/dashboard/loaders.py`](../../src/dashboard/loaders.py)
— constante `_PORTAB_BANCO_TO_CONSIG` + override após o lookup de `PONTOS`)
e não via tabela `pontuacao` porque o diferencial é `BANCO`, granularidade
maior que categoria. A migration 013 explicitamente deixou portabilidade
fora do alias estrutural por causa dessa granularidade.

### Portabilidade — taxa própria (≥ 10/2026)

Em 10/2026 a tabela de pontuação passou a trazer a linha
`PORTABILIDADE` (**0,5**), **única para qualquer banco** (decisão do
usuário, 2026-10-08). A partir da vigência, ela substitui o alias por
banco acima.

| Critério (AND) | Regra |
|---|---|
| `categoria_codigo` | = `PORTABILIDADE` |
| `DATA` (pagamento) | ≥ `2026-10-01` |
| Linha `PORTABILIDADE` no período | presente |

- **A trava de vigência não é redundante.** 03/2026 e 04/2026 têm linha
  `PORTABILIDADE = 1,0` importada e nunca consumida. Sem a trava, "usar
  a linha quando existir" reescreveria esses dois meses fechados.
- **Sem a linha no período, o alias por banco permanece** e a contagem
  vai para o diagnóstico (`portabilidade_sem_pontuacao`, expander de
  admin) — mesmo critério do saque Gov: zerar apagaria produção paga.
- **Duas superfícies, de propósito.** Python
  ([`kpis/consolidacao.py`](../../src/dashboard/kpis/consolidacao.py),
  `_mascara_portabilidade_taxa_propria`) e SQL (migration 131, `WHEN`
  novo no `CASE` de `categoria_pontos`). Catraca:
  `tests/test_kpis_consolidacao.py::TestPortabilidadeTaxaPropria`.
- **A coluna `PRODUTO PTS` da planilha de Tabelas não participa.** O
  importador de produtos do angry-man a ignora desde 2026-09-09;
  pontuação entra só pela planilha de pontos (`pontos_modelo`).

### Saque no cartão Gov — alias por convênio (≥ 09/2026)

`SAQUE` e `SAQUE_BENEFICIO` não pontuam pelo próprio código: aliasam para
`CARTAO` (`categoria_pts_id`, migration 013), hoje **2,5**. O saque feito
no **cartão Gov** pontua **1 real = 1 ponto**, pela categoria `CARTAO_GOV`
(migration 122).

| Critério (AND) | Regra |
|---|---|
| `categoria_codigo` | ∈ {`SAQUE`, `SAQUE_BENEFICIO`} |
| `CONVENIO` | normalizado = `GOVERNO DO RJ` |
| `DATA` (pagamento) | ≥ `2026-09-01` |

**Por que convênio e não produto.** `produtos.categoria_id` é resolvido por
`tipo`/`subtipo` da planilha de produtos (`angry-man`,
`import-produtos.ts`), e Gov e INSS compartilham tipo **e** nome de tabela
— medido em 2026-09-25:

| `tabela` | `CONVENIO` | contratos |
|---|---|---|
| SAQUE COMPLEMENTAR - Digital Token - Não | INSS | 4.286 |
| SAQUE COMPLEMENTAR - Digital Token - Não | GOVERNO DO RJ | 9 |
| SAQUE COMPLEMENTAR | GOVERNO DO RJ | 105 |

Apontar esse produto para uma categoria Gov levaria **4.286 saques INSS**
junto. O único campo que separa os dois é o `CONVENIO`, que vive no
contrato — mesma situação do `BANCO` na
[Portabilidade](#portabilidade--alias-por-banco), e mesmo desfecho: vive em
código, não em `categoria_pts_id`.

- **Só `GOVERNO DO RJ`.** SIAPE, prefeituras, COMLURB e GOVERNO MG foram
  oferecidos e **recusados** (decisão do usuário, 2026-09-25). SIAPE
  sozinho moveria 1,49 milhão de pontos no histórico.
- **Não é retroativo.** Mês fechado continua como foi apurado e
  comunicado. Sem o corte de vigência, 615.968,95 pontos se moveriam de
  05/2025 a 08/2026. O corte é por `DATA` porque `periodo_id` é derivado
  de `data_status_pagamento` — logo `DATA >= 01/09/2026` é exatamente
  "competência ≥ 09/2026", e vale também na consolidação por intervalo,
  que atravessa meses. Medido: **0 de 17.304** linhas de saque têm `DATA`
  nula, então o corte não deixa contrato de fora por dado ausente.
- **Sem linha de `CARTAO_GOV` na pontuação do período, a taxa antiga
  permanece** e a contagem vai para o diagnóstico
  (`saque_gov_sem_pontuacao`, exibido no expander de admin). Cair para 0
  apagaria produção paga em silêncio — o pior dos dois erros.
- **`SAQUE_BENEFICIO` entra junto** (premissa): os dois aliasam para
  `CARTAO` e há produto Gov nos dois (`MFACIL CONSIG GOV RJ` em `SAQUE`,
  `CREDCESTA GOV RJ` em `SAQUE_BENEFICIO`). Sem efeito em 09/2026 — não há
  `SAQUE_BENEFICIO` Gov pago no mês.
- **Regra duplicada em duas superfícies, de propósito.** Python
  ([`kpis/consolidacao.py`](../../src/dashboard/kpis/consolidacao.py),
  `_mascara_saque_gov`) para o dashboard e SQL (migration 123, `CASE` de
  `categoria_pontos`) para o Caderno. Mexer numa sem a outra faz o mês
  fechar com dois números. Catraca: `tests/test_kpis_consolidacao.py::TestSaqueCartaoGov`.

> **O que a migration 122 deixou pela metade.** Ela criou a categoria e
> destravou o import (`Produto inválido: "CARTAO GOV"`), e a linha de 1,0
> passou a chegar em `pontuacao`. Mas era **tarifa sem consumidor**:
> nenhum produto aponta para `CARTAO_GOV` e nenhuma categoria a usa como
> `categoria_pts_id`, então os saques Gov seguiam a 2,5 e nenhum número se
> movia. Em 09/2026 isso valia 13.622,70 pontos (2 contratos, 9.081,80).

### Diagnóstico de categorias sem pontuação

Categoria presente nos contratos mas **ausente** da tabela `pontuacao` do
período pontua **zero** e distorce silenciosamente os KPIs. O dashboard
detecta isso na carga (`app.py`) e emite `st.warning`:

- `N contratos sem categoria` — `TIPO_PRODUTO` não mapeado em `categorias_produto`.
- `N categorias sem pontuacao` — categoria do contrato sem entrada em `pontuacao`.

Revisar no início de cada período e ao introduzir produtos novos. (Sucessor
vivo do antigo aviso baseado na planilha `pontuacao/pontos_{mes}.xlsx`.)

## Modalidade da tabela (NORMAL / FLEX) — por tabela e mês

Cada tabela comercial (`produtos.tabela`) é **NORMAL** ou **FLEX**. A
planilha de tabelas passa a ser importada **todo mês** (angry-man, com
período selecionado, como a de pontuação) e uma tabela pode trocar de
modalidade de um mês para o outro. O histórico fica em
`produtos_modalidade_periodo` (migration 135); `produtos.tipo_operacao`
continua sendo só a **última** importação.

> Não confundir com `contratos.tipo_operacao` (Contrato Novo / Refin /
> BMG MED / Seguro) — é outra coluna, outra regra.

**Regra (decisão do usuário, 2026-10-09)** — para a tabela da proposta
(`contratos.produto_id`), no **mês de `data_cadastro`** (não o
`periodo_id`, que é a competência do pagamento):

1. versão da própria tabela no mês do cadastro;
2. senão, a versão mais recente dela **anterior** a esse mês;
3. senão, `produtos.tipo_operacao` (a última importação vale para todos
   os meses anteriores à primeira versão);
4. proposta sem `produto_id` → `'SEM TABELA'`.

`modalidade_fallback = TRUE` sempre que o valor **não** veio do mês exato
do cadastro (casos 2, 3 e 4). Versão de mês **posterior** ao cadastro
nunca é usada.

Onde está: `fn_modalidade_tabela` / `fn_modalidade_tabela_fallback`
(canônicas), espelhadas inline em `v_contratos_dashboard.modalidade` /
`.modalidade_fallback` e expostas nas chaves homônimas de
`obter_contratos_em_analise_json` e `obter_cancelados_classificados_json`.
O Caderno (`obter_caderno_fechamento`, migration 136) usa
`v.modalidade` para `classificacao_validade`; reclassifica um mês só na
próxima rematerialização dele.

- **Os PTS/pontos da planilha de tabelas continuam ignorados** — pontuação
  vem só de `pontuacao`.
- **Critério de prazo — pendente.** O Caderno ainda classifica como FLEX o
  CONSIG (BMG/Itaú/C6) `NOVO` com prazo `< 96`, independentemente da
  tabela. Se esse critério vai ser substituído pela modalidade versionada
  (ou mudar de limiar) é decisão em aberto do negócio; até lá ele fica
  como está.

## Emissão de cartão

`TIPO_PRODUTO ∈ PRODUTOS_EMISSAO` (`EMISSAO`, `EMISSAO CC`, `EMISSAO CB`) —
**critério único**, em `kpis/consolidacao.py::eh_emissao`. A flag
`is_emissao_cartao` dos pagos, a zeragem de valor de análise/cancelados
(`aplicar_conta_valor`), `mascaras_aceleradores`, os cards de quantidade e
as abas Produtos/Em Análise chamam essa função; o Caderno (SQL) usa o mesmo
produto.

> **Por que o produto e não a operação (decisão de 09/2026).** Até então
> metade das superfícies usava `TIPO OPER. ∈ {CARTÃO BENEFICIO, Venda
> Pré-Adesão}`. Na base inteira os dois critérios concordavam, exceto em 3
> propostas de **operação de cartão com produto de SAQUE** (abr/2025 e
> dez/2025) — saque é produção com valor. O caso que motivou a zeragem por
> operação (`292ab90`, "Pré-Adesão de produto CONSIG") não existe mais na
> base. Na aba Produtos a operação segue como **dimensão de exibição** (as
> colunas "Cartão Benefício" / "Venda Pré-Adesão"), sempre restrita a
> produto de emissão. Catraca: `tests/test_criterio_emissao.py`.
>
> Emissão está zerada desde jun/2026 por pausa burocrática na emissão de
> cartões — **não** é bug nem produto descontinuado.

- **Contam apenas como quantidade**.
- `conta_valor = False` e `conta_pontuacao = False` em `categorias_produto`.
- Excluídos de somatórios de valor e pontos; aparecem em KPIs de "unidades produzidas".

## Seguros (BMG Med / Vida Familiar)

Identificação via coluna `TIPO OPER.` (vem de `tipo_operacao` no banco):

| `TIPO OPER.` | Rótulo na UI |
|---|---|
| `BMG MED` | "Med" |
| `Seguro` | "Vida Familiar" |

Regras:

- **Contam apenas como quantidade** (igual cartão).
- No Supabase, esses contratos **não** recebem `status_pagamento_cliente = 'PAGO AO CLIENTE'`.
- Entram em "Contratos Pagos" via `sub_status_banco = 'Liquidada'` combinado com `tipo_operacao ∈ {BMG MED, Seguro}`.
- Têm breakdown próprio no renderer `_render_tab_em_analise` (commit `adae6c1`).

## Super Conta

`SUBTIPO = SUPER CONTA` — subcategoria de CNC.

- **Conta duplamente**: para valor/pontos **como CNC** E separadamente como produção de Super Conta (quantidade).
- No DB: categoria `SUPER_CONTA` com `grupo_dashboard = 'CNC'` e entrada própria em `pontuacao` com o mesmo multiplicador do CNC.

## CLT e Consignado (Novo/Refin) pagos

Contadores de **quantidade** de propostas pagas, exibidos nas abas `CLT` e
`Consignado (Novo/Refin)` da seção "Emissão e Seguros — Análise Regional".

| Contador | Critério (combinado por **AND**) |
|---|---|
| **CLT** | `categoria_codigo = CONSIG_PRIV` **e** `TIPO OPER.` ≠ `SEGURO PRESTAMISTA` |
| **Consignado (Novo/Refin)** | `categoria_codigo ∈ {CONSIG_BMG, CONSIG_ITAU, CONSIG_C6}` **e** `SUBTIPO ∈ {NOVO, REFIN}` |

Comparações de `SUBTIPO` / `TIPO OPER.` / `BANCO` são feitas
**normalizadas** (`.astype(str).str.strip().str.upper()`) — a base não é
uniformemente maiúscula (`Portabilidade` e `PORTABILIDADE` convivem).

- **Não** usam a exceção `sub_status_banco = 'Liquidada'` dos
  [Seguros](#seguros-bmg-med--vida-familiar): a view que alimenta o
  dashboard (`v_contratos_dashboard`, não `contratos_pagos` —
  `src/dashboard/loaders.py:337`) só aplica essa exceção a
  `tipo_operacao ∈ {BMG MED, Seguro}`; para CLT/Consignado toda linha já
  chega paga por `status_pagamento_cliente = 'PAGO AO CLIENTE'`.
- `categoria_codigo` de CLT é **derivado no app** — as linhas chegam com
  categoria nula do banco e só viram `CONSIG_PRIV` em
  `_preencher_categoria_fallback`
  ([`src/dashboard/loaders.py`](../../src/dashboard/loaders.py)). O filtro
  vale no DataFrame do dashboard, **nunca** em SQL direto.
- **Seguro Prestamista fica fora do CLT**: ~93 linhas de `CONSIG_PRIV` têm
  `TIPO OPER. = 'Seguro Prestamista'` — são seguro, não crédito CLT.
- **Portabilidade se exclui sozinha, sem lógica extra.** O alias
  [Portabilidade — alias por banco](#portabilidade--alias-por-banco)
  sobrescreve **apenas** a coluna `PONTOS`; o `categoria_codigo` da linha
  continua `PORTABILIDADE`. Logo Portabilidade e Refin da Portabilidade
  (que carregam `SUBTIPO = REFIN`) já não passam pelo filtro de categoria.
- `MARGEM COMPLEMENTAR` (~8% do consignado) fica de fora por não ser Novo
  nem Refin — comportamento pretendido.
- `CONSIG_ITAU` / `CONSIG_C6` têm **0 linhas** hoje (o ETL manda todo
  consignado para `CONSIG_BMG`); permanecem no filtro por robustez, sem
  efeito prático. A distinção de banco existe **só** na coluna `BANCO`.

### Contadores dos demais produtos (Emissão, Super Conta, BMG Med, Vida Familiar)

Em 2026-08-10 o mesmo contador de topo ("Propostas pagas") foi estendido às
outras 4 abas da seção — **sem** a flag "Somente BMG/Help", que só faz
sentido para CLT/Consignado (onde o banco distingue a régua de
comissionamento; nos demais produtos o banco não é critério de negócio):

| Contador | Critério |
|---|---|
| **Emissão** | produto de emissão (`eh_emissao`); as duas subtabs dividem por `TIPO OPER.` (Cartão Benefício / Venda Pré-Adesão) e o total soma as duas |
| **Super Conta** | `SUBTIPO = SUPER CONTA` |
| **BMG Med** | `TIPO OPER. = BMG MED` |
| **Vida Familiar** | `TIPO OPER. = Seguro` |

BMG Med e Vida Familiar entram no DataFrame pela exceção
`sub_status_banco = 'Liquidada'` (ver
[Seguros](#seguros-bmg-med--vida-familiar)), não por
`PAGO AO CLIENTE` — mas isso já está resolvido na origem
(`v_contratos_dashboard`): toda linha do frame já é paga-ou-liquidada por
construção, então a contagem simples por `TIPO OPER.` não precisa (nem
deve) replicar esse filtro — mesma lógica já vale para CLT/Consignado
acima.

Mesma implementação genérica de `_render_total_produto` /
`_render_produto_regional` (aba sem `toggle_banco` na config simplesmente
não desenha o toggle — ver [Onde está implementado](#onde-está-implementado)).

### Flag "Somente BMG/Help"

Toggle disponível nas abas CLT e Consignado:

| Aspecto | Regra |
|---|---|
| Filtro | `BANCO ∈ {BMG, BANCO BMG, HELP, BANCO HELP}` (normalizado) |
| Alcance | **A aba inteira** — o total no topo **e** as tabelas abaixo, em todos os perfis: por região/loja (Admin/Gestor) e por loja/consultor (`gerente_comercial`) |
| Escopo | Só a aba onde o toggle está ligado (chave de sessão por aba); não afeta a outra aba nem o resto do dashboard |

O recorte é **um só**: a mesma máscara de banco usada no total entra por
`AND` no filtro de cada subtab antes de alimentar as tabelas. Consequências:

- O total do topo **bate** com a soma das tabelas (salvo linha sem
  `REGIAO`/`LOJA`, que entra no total e não no `groupby` — ver
  [Onde está implementado](#onde-está-implementado)).
- Na visão por região não há esqueleto de linhas: região/loja que fica sem
  nenhuma linha após o filtro **some da tela**. Na visão `gerente_comercial`
  o esqueleto de consultores preserva as linhas zeradas.
- `BANCO` ausente do frame com a flag ligada **zera a aba inteira** (total e
  tabelas), coerente com "critério sem coluna zera a contagem".

> **Histórico:** até 2026-08-10 a flag restringia **apenas o total**, e as
> tabelas seguiam com todos os bancos. Isso foi reportado como
> "`gerente_comercial` não consegue filtrar produção": esse perfil usa a
> tabela por loja/consultor como visão principal, não o KPI agregado, então
> a flag parecia não fazer nada. Não era RLS nem dado (`BANCO` nunca nula,
> nenhuma região órfã, o toggle corta ~10-20% da produção e nunca zera) —
> era o alcance da flag. Ver
> [progress/2026-08-06](progress/2026-08-consolidado.md#2026-08-06-plano-clt-consignado-emissao-seguros)
> (ST-05/ST-06).

Hoje `HELP` **nunca** ocorre como `BANCO` em CLT nem em Consignado
(validado contra a base completa: `HELP` só aparece em CNC / CNC 13º /
Antecipação de Benefício / CPT), então a flag equivale na prática a
`BANCO = BMG`. Mantida assim por decisão de produto, preparada para o caso
de um dia existir CLT/Consignado via Help. Não confundir com o prefixo
`HELP` em **nome de loja** (`HELP BANGU`, …) — o filtro é sobre `BANCO`,
não `LOJA`.

### Reuso em "Distribuição de Produtos" (Analíticos)

Desde 2026-08-13 os **mesmos dois critérios** alimentam duas colunas de
quantidade na tabela "Distribuição de Produtos"
([`src/dashboard/kpis/produtos.py`](../../src/dashboard/kpis/produtos.py),
`_mascaras_aceleradores`), nas visões por consultor e por loja — ao lado
de BMG Med, Vida Familiar, Emissão e Super Conta.

> **Onde cada critério mora.** BMG Med, Vida Familiar, Emissão e Super
> Conta têm **uma** definição: `mascaras_aceleradores`
> ([`kpis/gerais.py`](../../src/dashboard/kpis/gerais.py)), de onde
> `kpis/produtos.py` as importa desde 09/2026 — antes eram
> reimplementadas lá com o mesmo texto, e concordavam por coincidência.
> Emissão delega a `consolidacao.eh_emissao`. Super Conta prefere a flag canônica `is_super_conta` (derivada em
> `kpis/consolidacao.py`) e só cai para o `SUBTIPO` quando o frame não a
> traz. CLT e Consignado ficam só em `kpis/produtos.py`: são quantidade
> por cima do pivot de valor, não aceleradores.
>
> Os expanders de Emissão e Super Conta da sub-aba **Aceleradores**
> (`tabs/analiticos.py`) também usam `mascaras_aceleradores` desde
> 09/2026 — antes reimplementavam a máscara inline. BMG Med e Vida
> Familiar ali seguem por `kpis/seguros.py` (união das três fontes).
>
> Emissão tinha um segundo critério (por `TIPO OPER.`) até 09/2026 —
> unificado por produto, ver [Emissão de cartão](#emissão-de-cartão).
>
> A aba de Produtos tem uma **terceira** superfície, `_PRODS_QTD` +
> `_mask_subtab` ([`tabs/produtos.py`](../../src/dashboard/tabs/produtos.py)):
> config declarativa com critérios mais granulares (digitação, subtipos,
> exclusões por tipo de operação) que alimentam as sub-abas. **Não** é
> a mesma coisa que as 4 máscaras e não foi unificada — unificar seria
> redesenho, não consolidação.

As colunas:

| Coluna na tabela | Critério |
|---|---|
| `CLT (Qtd)` | idêntico ao contador **CLT** acima |
| `Consignado (Novo/Refin)` | idêntico ao contador **Consignado** acima |

- **São quantidade acrescentada por cima, não substituem o valor.** O R$
  desses produtos já aparecia (e continua aparecendo) nas colunas de valor
  do pivot, via `grupo_dashboard` — `CONSIG_PRIV → CLT` e
  `CONSIG_{BMG,ITAU,C6} → CONSIGNADO`. A máscara de valor (`mask_cred`)
  **não mudou**: continua excluindo só BMG Med / Vida Familiar / Emissão.
  É o mesmo tratamento que [Super Conta](#super-conta) já recebia — conta
  duas vezes, em valor **e** em quantidade.
- Consequência esperada, **não** é divergência: numa mesma linha o R$ da
  coluna `CLT` pode não bater com `CLT (Qtd)` — o valor inclui
  `Seguro Prestamista` (é `grupo_dashboard = CLT`) e a quantidade não;
  em Consignado o valor inclui `MARGEM COMPLEMENTAR` e a quantidade não.
- **Por que `CLT (Qtd)` e não `CLT`**: `CONSIG_PRIV` tem
  `grupo_dashboard = 'CLT'`, então o pivot de valor já emite uma coluna
  chamada `CLT`. Duas colunas homônimas viram `CLT_x`/`CLT_y` no merge e
  **as duas** caem nos filtros `c in distrib.columns` — o R$ de CLT sumiria
  do `TOTAL` silenciosamente. `CONSIGNADO` (valor) × `Consignado
  (Novo/Refin)` (qtd) não colidem, por isso só CLT leva sufixo.

#### Seletor de banco: aqui é selectbox, não toggle

Desde 2026-08-19 a "Distribuição de Produtos" **não** tem toggle
booleano: tem um `st.selectbox("Banco", …)` (`_selecionar_banco`,
[`src/dashboard/tabs/analiticos.py`](../../src/dashboard/tabs/analiticos.py)).

| Opção | Recorte aplicado |
|---|---|
| `Todos` (padrão) | Nenhum — nem exige a coluna `BANCO` |
| `BMG/Help` | Preset composto: `BANCO ∈ {BMG, HELP}` (canônico) — preserva o alcance do toggle anterior |
| `BMG`, `C6`, `MASTER`, … | Um banco só, derivado dos valores presentes no próprio frame |

**Por que aqui divergiu do toggle das abas CLT/Consignado:** naquelas
abas BMG/Help é *regra de comissionamento* — o banco distingue a régua, e
o recorte binário é a pergunta certa. Na Distribuição, que cobre **todos**
os grupos (CNC, FGTS, Saque, PACK, aceleradores), banco não é critério de
negócio: é uma dimensão de análise como qualquer outra. A divergência é
**deliberada** — `produtos.py` continua com `st.toggle`, e deve continuar.

**Valores canônicos.** As opções passam por `canonizar_banco`
([`src/dashboard/kpis/produtos.py`](../../src/dashboard/kpis/produtos.py)):
`_BANCO_ALIAS` funde as variantes de grafia da base (`BANCO BMG → BMG`,
`C6 BANK`/`BANCO C6 → C6`, `BANCO ITAÚ → ITAU`), senão o mesmo banco
apareceria como duas opções partindo a produção ao meio. `ITAU-360` fica
**fora** do mapa de propósito: é canal próprio na base, e fundi-lo com
`ITAU` seria decisão de negócio, não de normalização.

**Alcance do recorte** — o parâmetro é `bancos` (tupla canônica, ou
`None` para "Todos"):

| | "Emissão e Seguros — Análise Regional" | "Distribuição de Produtos" |
|---|---|---|
| Widget | `st.toggle` booleano | `st.selectbox` (Todos / preset / banco) |
| Alcance | Só a aba onde está ligado (CLT **ou** Consignado) | **A tabela inteira**: todas as colunas de valor, todas as de quantidade e o `TOTAL` |
| Como é aplicado | Composição de máscaras por subtab (`AND` em `_mask_subtab`) | Recorte de linhas no topo da função, antes de qualquer máscara |
| Produtos afetados | Só CLT / Consignado | **Todos** — CNC, FGTS, Saque, aceleradores etc. |

O recorte no topo é o que faz pivot de valor, as 6 máscaras, o `TOTAL` e
os merges de `LOJA`/`REGIAO` herdarem o filtro sem branch extra. `BANCO`
ausente do frame com um banco selecionado **zera a tabela inteira** —
mesma regra de "critério declarado sem coluna zera a contagem"; com
`Todos` não zera nada, porque não há critério declarado.

**Duas armadilhas registradas** (ambas com teste):

- A chave de sessão é `dist_prod_banco`, **nova**. A antiga
  `dist_prod_bmg_help` guardava `bool`; reusar o nome num selectbox
  quebraria toda sessão já aberta.
- Guard de cascata antes de instanciar o widget: trocar mês/loja na
  sidebar pode tirar da base o banco selecionado, e o valor órfão volta
  para `Todos` — mesmo padrão do Subproduto em `_filtrar_detalhamento`.

A lista `_BANCOS_BMG_HELP` está **duplicada** em `kpis/produtos.py` e
`tabs/produtos.py` de propósito (importar da UI para a camada de KPI
inverteria a direção de dependência) — se mudar, mudar nos dois.

### Produção de supervisor — conta pro total, marcada, fora do ranking

Diferente do resto do dashboard (ver
[Exclusão de supervisores](#exclusão-de-supervisores)), os contadores desta
seção **não** excluem produção de supervisor do total — desde 2026-08-10
ela conta pra loja/aba, igual ao card "Aceleradores"
(`calcular_kpis_qtd_produtos`), só que **marcada**, nunca misturada ao
ranking/média de consultor:

| Visão | Como aparece |
|---|---|
| KPI do topo | Soma tudo (com supervisor); se houver produção de supervisor, `st.caption` abaixo do metric informa quanto |
| Admin/Gestor (por região/loja) | Produção de supervisor entra **anônima e somada** no total da loja (não há linha por pessoa nesta visão); loja afetada ganha `" *"` no nome, com legenda no rodapé da seção |
| `gerente_comercial` (por loja/consultor) | Linha própria por loja, rotulada `"<nome> (Supervisor)"`, sempre **depois** dos consultores reais (nunca entra no `sort_values` por produção) e **antes** da linha "Total" — que soma tudo, incluindo essa linha |

Motivo da mudança: o card "Aceleradores" sempre somou supervisor (nunca
chamou `excluir_supervisores`); estes contadores excluíam por completo —
divergência que apareceu como "os números não batem" entre as duas
superfícies para Super Conta/BMG Med (produtos onde havia produção de
supervisor no período; nos demais o gap era zero por coincidência de não
ter produção de supervisor naquele mês). A correção alinha o total com o
Aceleradores sem violar a regra geral: supervisor não vira uma linha de
"consultor" em nenhum ranking, esqueleto (consultores zerados) ou coluna
"Análise" (digitados de supervisor não são computados — fica sempre `0`
nessa linha, limitação conhecida, não bug).

### Onde está implementado

[`src/dashboard/tabs/produtos.py`](../../src/dashboard/tabs/produtos.py):
config `_PRODS_QTD`, filtros em `_mask_subtab` / `_mask_banco` /
`_mask_supervisor`, total e toggle em `_render_total_produto`. Critério
declarado cuja coluna não existe no frame **zera** a contagem (total
inflado silenciosamente é pior que zero). Testes em
`tests/test_tabs_produtos.py`.

O alcance único da flag (total + tabelas) sai de `_render_total_produto`
devolvendo a **máscara de banco já aplicada ao total** (`None` quando não há
filtro ativo); `_render_produto_regional` reaplica essa mesma máscara por
`AND` em `_mask_subtab(df, sub)` antes de chamar `_contar_por_regiao` ou
`_contar_por_loja_consultor` — um recorte só, sem branch por perfil. Desde
2026-08-10 esse `df` é o frame **completo** (com supervisor) — `df_p`
(via `_excluir_sup`) continua existindo, mas só serve pro esqueleto de
consultores zerados e pro frame de digitados (`df_a`), nunca mais pras
contagens de efetivados. Na visão por consultor, a produção de supervisor
é separada do `df_merged` **antes** do merge com esqueleto/digitados (que
são exclusivos de consultor de verdade) e reintroduzida só na hora de
renderizar, como linha à parte. O total é contado sem depender de
`REGIAO`/`LOJA`; as tabelas usam `groupby`, que descarta linha órfã — com
órfã, total ≥ soma das tabelas.

Esses contadores **não** estão nos cards-resumo (`kpi_cards.py` /
`calcular_kpis_qtd_produtos`, config desacoplada de `_PRODS_QTD`) —
decisão explícita de escopo. (`calcular_kpis_qtd_produtos` sempre somou
supervisor; ver seção acima.)

Follow-ups conhecidos, não bloqueantes: CLT/Consignado não têm coluna
"Análise" (digitados) — se ganharem, a flag de banco precisa ser estendida
ao frame de digitados (`df_a`), que hoje não recebe a máscara;
`ITAU-360` — valor real de `BANCO` — não está em
`_PORTAB_BANCO_TO_CONSIG`, divergência preexistente que não afeta estes
contadores. Ver
[progress/2026-08-06](progress/2026-08-consolidado.md#2026-08-06-plano-clt-consignado-emissao-seguros).

## PACK — meta conjunta e desmembramento

`grupo_dashboard = 'PACK'` agrupa três categorias (`FGTS`, `ANT_BENEF`,
`CNC_13`) que **dividem uma única meta** (`grupo_meta =
FGTS_ANT_BENEF_13`). Não existe alvo por categoria — daí a regra de
exibição:

| Superfície | Dimensão de produto |
|---|---|
| Compara valor × meta: aba Produtos, heatmap região×produto, KPIs por região, cards MIX (valor e pontos), prioridades | **PACK agregado** (`grupo_dashboard`), rotulado `PACK_LABEL_AGREGADO` |
| Não compara com meta: Analíticos, Em Análise, rankings por produto, "sem produção", distribuição por consultor, aba Gestão, páginas de detalhe dos cards | **desmembrado** em `PRODUTO_DETALHADO` |

- Rótulos canônicos em [`src/config/settings.py`](../../src/config/settings.py):
  `PACK_SPLIT_LABELS` (chaveado por `categoria_codigo`) e
  `PACK_LABEL_AGREGADO` (junção dos três). São os nomes do tipo **na
  planilha de origem** — os mesmos que aparecem em `TIPO_PRODUTO`.
  Rótulo novo de produto entra ali, nunca hardcoded na tab.
- O desmembramento é client-side e puro: `adicionar_produto_detalhado(df)`
  (`src/dashboard/kpis/produtos.py`) deriva `PRODUTO_DETALHADO` de
  `categoria_codigo`, com fallback para `grupo_dashboard` quando a
  categoria não veio (digitação legada, join de produto não resolvido).
- **No Caderno (Bereshit)** o MIX não compara com meta, então segue a forma
  desmembrada: FGTS, Antecipação de Benefício e, a partir da migration 145
  (contrato v1.10), CNC 13º em grupo próprio. Até a 145 o Caderno somava o
  13º ao CNC; a 146 separa também os Cadernos já publicados, trocando só o
  grupo CNC e só onde CNC + CNC 13º batem com o CNC publicado. O payload
  declara `contractVersion` para o leitor saber qual composição está lendo.
  Juntar os dois é ruim para o negócio (decisão de 2026-10-29).

## Pipeline "Em Análise"

O sistema de origem só retorna `status_banco ∈ {EM ANALISE, CANCELADO}` e
**não** atualiza o `status_banco` quando o contrato é pago. O dashboard
deriva "Em Análise" excluindo do conjunto:

| Condição excluída | Motivo |
|---|---|
| `status_pagamento_cliente = 'PAGO AO CLIENTE'` | já pago → remover do pipeline |
| `status_banco = 'CANCELADO'` | cancelado → nunca aparece |
| `sub_status_banco = 'Liquidada'` | seguro liquidado → já "pago" |

Essas três exclusões são **cumulativas**.

A Margem Complementar **não** sai do frame (as listas de Analíticos a
mostram); desde 10/12/2026 ela sai dos **KPIs** do pipeline — ver
[Margem Complementar (temporada)](#margem-complementar-temporada).

### Quadro "Digitação do Último Dia" (página Em Análise)

Pivot dimensão × produto da **digitação** (todos os status, valor bruto),
via `obter_digitacao_diaria_detalhe` (≥ migration 132).

- **Portabilidade em coluna própria** — `categoria_codigo = PORTABILIDADE`
  sai do `CONSIGNADO` (que fica só com Novo/Refin) e vira `PORTABILIDADE`
  (`separar_portabilidade`, em `kpis/produtos.py`). Vale para este
  quadro, para a **Análise por Produto** da mesma página e para a
  **Distribuição de Produtos** (Analíticos, por consultor e por loja —
  coluna de valor `PORTABILIDADE`; a contagem `Consignado (Novo/Refin)`
  não muda, Portabilidade já ficava fora dela). As demais telas que usam
  `PRODUTO_DETALHADO` (Rankings, demais Analíticos, Cancelados) seguem
  somando Portabilidade em `CONSIGNADO` — assim como toda visão que
  compara com meta (`PRODUTOS_DASHBOARD`, ver [Metas](#metas)).
- **Margem Complementar fora do quadro** (decisão de 10/12/2026, supera a
  coluna própria `MARGEM COMPL.` de 07/12) — este quadro, os Últimos 7 Dias,
  a Análise por Produto e Cancelados por Produto recebem os frames **sem**
  MC; a coluna `MARGEM COMPL.` deixou de existir. A digitação diária de MC
  fica na aba "Digitação diária" da página Acompanhamento MC. Ver
  [Margem Complementar (temporada)](#margem-complementar-temporada).
- **CLT e ANT. DE BENEF. não caem em OUTROS** — o ETL grava os dois sem
  categoria (ver migration 061); a RPC devolve `tipo_produto` **só** nas
  linhas sem categoria e o loader aplica `_preencher_categoria_fallback`,
  como pagos/em análise/cancelados. Contorno no dashboard; a correção na
  origem (mapa `TIPO_TO_CATEGORIA` do angry-man) segue pendente.
- **Produto sem categoria nunca vira OUTROS** — se o fallback também não
  reconhece o tipo, a coluna leva o próprio `TIPO_PRODUTO` em maiúsculas
  (`rotular_produto_sem_grupo`). Colunas zeradas em todas as linhas são
  ocultadas (`ocultar_colunas_zeradas`) — é o caso de BMG Med/Seguro,
  que chegam com valor 0.

## `CANCELADO` entre os pagos — conta de propósito (alerta)

`v_contratos_dashboard` filtra **só** por `status_pagamento_cliente`
(mais a exceção de seguros `Liquidada`) e **não** exclui
`status_banco = 'CANCELADO'`. Isso é deliberado. Um pago com `CANCELADO` é
um de dois casos, e as datas não separam um do outro:

| Caso | O que aconteceu |
|---|---|
| Reativação | cancelada, depois reativada e paga. Até ago/2026 a origem deixava o status congelado em `CANCELADO` (20 linhas históricas, nov/25–fev/26, vendas reais). Desde set/2026 a origem passa a `EM ANÁLISE` |
| Estorno | paga ao cliente e cancelada depois (ex.: 3011756, out/2026, cadastro, pagamento e cancelamento no mesmo dia) |

- **Decisão do usuário (06/10/2026): não filtrar.** Um filtro de estorno
  chegou a ser escrito e foi descartado antes de aplicar. A linha contando
  como pago é **sinal de que a proposta saiu da ordem natural** e deve ser
  investigada por uma pessoa, não escondida por regra.
- Consequência conhecida: uma apuração manual que recorta por
  `status_banco = 'EM ANÁLISE'` fica **abaixo** do dashboard pelo valor
  dessas linhas. É explicação, não bug.
- Nunca propor migration que exclua `CANCELADO` da view de pagos sem pedido
  explícito.

Para listar os casos de um mês a investigar:

```sql
SELECT contrato_id, num_proposta, loja, consultor, tipo_operacao,
       sub_status_banco, data_cadastro, data_status_banco,
       data_status_pagamento, valor_consolidado
FROM v_contratos_dashboard
WHERE status_pagamento_cliente = 'PAGO AO CLIENTE'
  AND upper(btrim(coalesce(status_banco, ''))) = 'CANCELADO'
  AND data_status_pagamento BETWEEN '2026-10-01' AND '2026-10-31'
ORDER BY data_status_pagamento;
```

## Cancelados — contenção de redigitação

O total de cancelados infla com **redigitações** (a mesma proposta digitada
várias vezes por erro de averbação do banco ou de operação) e com canceladas
que foram redigitadas e **pagas** depois. Para informar o churn corretamente,
a RPC `obter_cancelados_classificados` (migration `032`) classifica cada
cancelado em uma de três classes — matching **no banco**, pelo nome do cliente
(`contratos.cliente`, homônimos = risco aceito), em janela de **7 dias** e por
**`categoria_codigo`** ("mesmo produto"):

| Classe | Critério | Conta? |
|---|---|---|
| `redigitada` | existe outro **cancelamento** do mesmo nome+categoria com `data_cadastro` posterior em ≤7d (vale em cadeia: A→B→C com gaps ≤7d mantém só C) | Não |
| `recuperada` | não-redigitada, mas existe **paga** do mesmo nome+categoria com `data_cadastro` entre o cancelamento e +7d | Não |
| `liquido` | representante final sem paga em 7d (conta mesmo que o cliente seja pago **depois** dos 7d) | **Sim** |

`nome_norm = upper(trim(regexp_replace(cliente, '\s+', ' ', 'g')))`; nome vazio
nunca casa. O **nome nunca sai do banco** — só a coluna `classificacao` (por isso
o matching é SQL, não Python; ver [data-layer.md](data-layer.md)). `valor`/`qtd`/
churn de cancelados passam a usar apenas `liquido`; redigitadas/recuperadas
voltam como contexto (`qtd_bruto`, `qtd_redigitadas`, `qtd_recuperadas`).
Desde 10/12/2026 o card inteiro (valor, qtd, contexto e churn) é **sem**
Margem Complementar — ver
[Margem Complementar (temporada)](#margem-complementar-temporada).

**RLS:** o dashboard lê em **escopo completo** (cliente Supabase único; sem GUC
por usuário) e o filtro por perfil é **client-side** via `aplicar_rls(df)`
([rls.md](rls.md)). Logo a classificação é computada no SQL sobre **toda** a
base — redigitações/recuperações por qualquer consultor **são detectadas** — e
só depois as linhas são filtradas ao escopo do usuário. (A RPC é `SECURITY
INVOKER` e herda esse escopo completo.)

### Oportunidades perdidas (por nível de perfil)

A RPC marca a venda capturada **fora do próprio nível** — representante
(não-redigitada) que **não** foi recuperado no próprio nível, mas foi pago por
alguém de fora dele em ≤7 dias:

| Flag | Verdadeiro quando pago por… | Exibido p/ perfil |
|---|---|---|
| `recuperada_outro` | **outro consultor** | consultor |
| `recuperada_outra_loja` | **outra loja** | supervisor |
| `recuperada_outra_regiao` | **outra região** | gerente_comercial |

A semântica respeita o nível: recaptura **dentro** do próprio nível não é perda
(ex.: outro consultor da mesma loja não é perda da loja). Como a leitura é
full-scope, tudo é detectável no SQL; após `aplicar_rls` sobram as canceladas do
escopo do usuário, e o flag do nível alimenta a seção **"Oportunidades
perdidas"** (qtd + valor perdido). São subconjunto de `recuperada`: **não**
alteram a contagem de líquidos. A identidade de quem capturou a venda **não** é
exposta (só o flag e o valor saem do banco). As três colunas vêm da RPC
`obter_cancelados_classificados` (migration 033 — ver [data-layer.md](data-layer.md)).
Desde 10/12/2026 a Margem Complementar fica **fora** da contagem
(`calcular_oportunidades_perdidas` a exclui internamente), embora as listas
de Analíticos › Cancelados a mostrem.

### Assertividade dos consultores

`assertividade = (1 − redigitadas / total_propostas) × 100` por consultor, com
`total_propostas = pagas + em análise + canceladas (bruto)`. Mede o retrabalho
operacional (redigitação). Como as fontes têm janelas de carga distintas, o
denominador é uma aproximação do período.

Desde 10/12/2026 a Margem Complementar fica **fora** das três fontes (pagas
inclusive) e das redigitadas — a fórmula não muda, só o universo. O recorte
"das quais MC" de 07/12/2026 (`total_propostas_mc`, `redigitadas_mc`,
`total_redigitadas_mc`) foi removido. Ver
[Margem Complementar (temporada)](#margem-complementar-temporada).

## Margem Complementar (temporada)

Consignado BMG sazonal (`categoria_codigo = CONSIG_BMG`, grupo `CONSIGNADO`).
Digitado de outubro a janeiro, fica em análise aguardando o aumento de
rendimento do cliente na maciça de jan→fev; paga em janeiro (pico 19–27) e
fevereiro (02–18), com cauda até abril. Fora da temporada o subtipo não
aparece na digitação.

### Identificação

- **Só pelo subtipo do produto**, sem data de corte: `SUBTIPO` normalizado
  (strip + upper) = `MARGEM COMPLEMENTAR`, **ou** a flag booleana
  `eh_margem_complementar` em frames agregados que não trazem `SUBTIPO`
  (RPC de digitação detalhada, migration 159). Com as duas colunas, vale o
  OU; sem nenhuma, nada é MC (critério sem coluna zera a contagem).
- Fonte única: `mascara_margem_complementar`
  ([`kpis/gerais.py`](../../src/dashboard/kpis/gerais.py)), constantes
  `SUBTIPO_MARGEM_COMPLEMENTAR` e `COL_FLAG_MARGEM_COMPLEMENTAR`.
- Na base (07/12/2026) os 45 produtos com esse subtipo são todos
  `CONSIG_BMG / CONSIGNADO`.

### Temporada

| Aspecto | Regra |
|---|---|
| Janela | digitação de **01/out (Y−1) a 30/abr (Y)** |
| Rótulo | `Temporada (Y−1)/YY` — ex.: digitação de 12/11/2026 → `Temporada 2026/27` |
| Temporada fechada | após 30/abr (Y), toda MC da temporada **aberta e sem pagamento** conta como **CANCELADA** |

A temporada 2026/27 começou em 12/11/2026. Retrato em 07/12/2026: 1.421
digitados (R$ 2,75 mi), 0 pagos, 413 cancelados, 1.008 abertos (R$ 1,94 mi).

**Base histórica — Temporada 2025/26:** 2.772 digitados, 925 pagos (33%),
1.847 cancelados. Os cancelados **incluem 309** propostas que a origem deixou
`EM ANALISE` sem nunca pagar — confirmado pelo usuário que são canceladas de
fato (aplicação da regra de temporada fechada). Sem os 36 Seguro Prestamista
(fora do bloco, ver abaixo): 2.736 digitados, 924 pagos (33,8%), 1.812
cancelados (1.503 + 309).

### Tratamento por tela (decisão de 10/12/2026)

Supera a decisão de 07/12/2026 (fase 1), que mantinha a MC **dentro** dos
totais de Em Análise/Cancelados com um "dos quais MC" e a separava em coluna
própria `MARGEM COMPL.` nos quadros por produto. Agora **digitação, em
análise e cancelamento de MC saem do pipeline geral** e são acompanhados só
na página "Acompanhamento MC". **Pagos não mudam.**

| Tela / cálculo | Tratamento |
|---|---|
| Cards Em Análise e Cancelados (principais, ramo sem pagos e páginas de detalhe) | **Sem MC.** Nota discreta "Não inclui Margem Complementar (N · R$ X)" com a MC excluída da **mesma** janela de 30 dias (migration 046): `valor_analise_mc` / `qtd_analise_mc` em `calcular_kpis_analise`; `valor_cancelados_mc` / `qtd_cancelados_mc` (MC **líquida**) em `calcular_kpis_cancelados`. No card Cancelados, `qtd_bruto` / `qtd_redigitadas` / `qtd_recuperadas` também são sem MC |
| Índice de perda e variação da análise | Sem MC em **todos** os componentes, inclusive pagos: `indice_perda` = líquidos sem MC / (pagos sem MC + líquidos sem MC + análise sem MC); `variacao_analise` usa `valor_total_digitado` = pagos sem MC + análise sem MC |
| Detalhe do card Em Análise (Digitação do Último Dia, Últimos 7 Dias, Análise por Produto) e Cancelados por Produto | Sem MC; a coluna `MARGEM COMPL.` deixa de existir. A digitação diária de MC vai para a aba "Digitação diária" da página Acompanhamento MC |
| Aba Em Análise, Dashboard de Pontuação (pontos em análise), Prioridades de Ação, aba Produtos (digitados em análise), barra de status e chat de IA | Sem MC |
| Analíticos — listas Em Análise e Cancelados e busca por ADE | **Com MC.** Os cards Valor Total / Ticket Médio / Quantidade são sem MC; um 4º card "Margem Compl." mostra a parcela MC (só quando há MC no recorte) |
| Analíticos — sub-aba "Margem Complementar" (logo depois de Cancelados) | **Só MC, temporada vigente inteira** (`temporada_padrao` pela data de hoje; fora de temporada, mai–set, a última, já encerrada), sem seletor: **independe do mês selecionado** e da janela de 30 dias das listas. Mesma fonte, recorte (`aplicar_rls` + sidebar) e definições da página Acompanhamento MC (`render_margem_complementar_analiticos`, em [`pages/margem_complementar.py`](../../src/dashboard/pages/margem_complementar.py)): cards Digitados / Em análise (= "Abertos aguardando") / Pagos / Cancelados líquidos (Regra C, redigitados à parte) de `totais_funil` — o **R$ é o número do card** e a quantidade vai embaixo; no card de cancelados, o destaque é o R$ líquido e a linha de baixo traz também o **total cancelado** (líquidos + redigitados, qtd e R$), para a conta fechar com Digitados. Região → Loja → Consultor recortam cards e lista; Status (Todos / Em análise / Pago / Cancelado) só a lista. Lista sem `ID`/`CONTRATO_ID`/`CHAVE_CLIENTE` (nem no CSV); "Cancelado" inclui os redigitados |
| Analíticos — assertividade e oportunidades perdidas | Sem MC (na assertividade, pagas inclusive) — ver [Assertividade dos consultores](#assertividade-dos-consultores) e [Oportunidades perdidas](#oportunidades-perdidas-por-nível-de-perfil) |
| Pagos: produção, metas, pontuação, MIX, rankings, Distribuição de Produtos, contador "Consignado (Novo/Refin)" | **Inalterados.** MC paga conta normalmente em `CONSIGNADO`; toda visão que compara com meta mantém MC em `CONSIGNADO`. O contador de quantidade já deixava a MC fora (não é Novo nem Refin) — ver [CLT e Consignado](#clt-e-consignado-novorefin-pagos) |

Contrato da camada de KPI ([`kpis/gerais.py`](../../src/dashboard/kpis/gerais.py)):

- **Recorte único:** `excluir_margem_complementar(df)` devolve só as linhas
  não-MC (df vazio ou sem coluna de critério → todas as linhas; recorte todo
  MC → frame vazio **com** as colunas). Nunca aplicar em pagos de
  produção/meta/pontuação.
- **Frames entram com MC.** `calcular_kpis_analise`,
  `calcular_kpis_cancelados` (e o wrapper `obter_kpis_pipeline_periodo`),
  `calcular_assertividade_consultores` e `calcular_oportunidades_perdidas`
  excluem a MC internamente. São idempotentes: com frames já sem MC dão as
  mesmas chaves principais e `*_mc` = 0 — por isso o app passa os frames
  **com** MC, senão a nota "Não inclui" some.
- **Máscara pura (só subtipo/flag).** Um contrato que fosse Portabilidade e
  MC ao mesmo tempo sairia do pipeline. Hoje não existe nenhum (os 45
  produtos MC são `CONSIG_BMG`).
- `separar_margem_complementar` (coluna `MARGEM COMPL.` nos quadros por
  produto, irmã de `separar_portabilidade`) foi **removida em 10/12/2026**:
  os quadros passaram a receber frames sem MC.

> **A nota "Não inclui Margem Complementar" encolhe a partir de ~12/12 mesmo
> com a temporada cheia.** A parte excluída (`*_mc`) é medida na mesma janela
> de 30 dias de digitação do pipeline; a temporada começou em 12/11, então a
> partir de ~12/12 as primeiras MCs (ainda abertas, aguardando a maciça) saem
> da janela. É efeito da janela, não pagamento nem cancelamento — a visão da
> temporada inteira é a página "Acompanhamento MC".

### Bloco "Aguardando maciça" (fase 2)

Regras de domínio em
[`kpis/margem_complementar.py`](../../src/dashboard/kpis/margem_complementar.py)
(funções puras; carga e recorte no loader, render na aba Em Análise).

- **Posição/visibilidade (D/E) — revisto em 07/12/2026:** o bloco virou a
  **página "Acompanhamento MC"** ([`pages/margem_complementar.py`](../../src/dashboard/pages/margem_complementar.py)),
  aberta por botão (soft-rerun, sem query param), para **todos os perfis**
  (chave `mc_acompanhamento` em `permissions.MATRIZ`), cada um no seu
  recorte (`aplicar_rls` + filtros da sidebar + filtros próprios da página
  Região → Loja → Consultor). **Não depende do mês global:** seletor de
  temporada próprio; padrão = temporada vigente pela data de hoje (fora de
  temporada, a última fechada). Entradas: resumo compacto + botão no fim da
  aba Em Análise (todos os perfis) e "🔍 Margem Complementar" na fileira de
  drill-down dos cards (quem a vê), só com MC no escopo. A aba não mantém
  mais o bloco completo.
- **Previsão (F):** em faixa, aplicando a curva de pagamento e a taxa de
  conversão **da organização** aos abertos do escopo do usuário.
- **Cancelado líquido no bloco (C):** cancelado MC com outra proposta MC
  posterior do **mesmo cliente na mesma temporada** (qualquer status) **não**
  conta como líquido. Vale **só no bloco**: a tela Cancelados geral e a
  assertividade continuam com a regra de 7 dias
  ([Cancelados — contenção de redigitação](#cancelados--contenção-de-redigitação))
  — e, desde 10/12/2026, nem contam MC (só as listas de Analíticos a mostram).
  "Posterior" = ordem `(data_cadastro, cancelado antes de vivo, contrato_id)`
  (decisão de 07/12/2026): entre dois cancelados do mesmo dia só o de menor
  `contrato_id` sai do líquido — o último continua contando; um cancelado com
  proposta viva (aberta/paga) do mesmo cliente no mesmo dia sai do líquido
  mesmo que tenha `contrato_id` maior. Em 07/12/2026: 182 dos 413 cancelados
  da temporada 2026/27. Calculado no banco (flag `redigitada_temporada` da
  RPC `obter_margem_complementar_temporada`, migration 160) — o nome do
  cliente não sai do banco.
- **Seguro Prestamista fora do universo do bloco** (decisão de 07/12/2026):
  produtos MC com `tipo_operacao = 'Seguro Prestamista'` (36 linhas em
  10/2025) não entram na RPC da temporada.
- **Status `LIQUIDADA`** (`sub_status_banco = 'Liquidada'` fora de seguro,
  nem pago nem cancelado): a RPC o devolve à parte, porque o pipeline Em
  Análise exclui essas linhas. Zero hoje; o app deve **falhar alto** se
  aparecer, nunca contar como aberto.

#### Fórmulas do bloco (`kpis/margem_complementar.py`)

| Item | Regra |
|---|---|
| Temporada do período | `temporada_do_periodo(mes, ano)`: out–dez → ano+1; jan–abr → ano; mai–set → `None` (bloco não aparece) |
| Fechamento | `aplicar_fechamento_temporada(df, Y, hoje)`: se `hoje > 30/04/Y`, `ABERTO` vira `CANCELADO` em `STATUS_FINAL` (`STATUS_MC` preservado; `CANCELADO_POR_FECHAMENTO` marca quem virou). **`hoje` é a data de observação, não o mês selecionado**: a RPC devolve o status de hoje (não há histórico), então selecionar 02/2026 em 12/2026 mostra os 309 abertos de 2025/26 já como cancelados. A migration 160 dizia "data de referência do período selecionado" — superado por esta decisão (07/12/2026) |
| Falhar alto | `ValueError` para `STATUS_MC` fora de PAGO/CANCELADO/ABERTO (inclui `LIQUIDADA` e nulo), `REDIGITADA_TEMPORADA` nula, `DATA_CADASTRO` nula ou fora da janela da temporada, e `PAGO` sem `DATA_STATUS_PAGAMENTO` na temporada de referência da previsão |
| Funil (por safra = mês de `DATA_CADASTRO`, e total) | digitados (qtd, R$); pagos (qtd, R$); cancelado líquido = `CANCELADO` final **e** `REDIGITADA_TEMPORADA = False` (qtd, R$); cancelado redigitado (qtd, R$ — `cancelados_redig_valor` desde 10/12/2026); abertos (qtd, R$). Invariante, em qtd **e** em R$: digitados = pagos + canc. líquido + canc. redigitado + abertos. Conversão = pagos / digitados, por **proposta** (qtd e R$), indefinida (NaN/`None`) sem base, nunca 0%. Superadas e assertividade de digitação (10/12/2026): ver [Assertividade de digitação (MC)](#assertividade-de-digitação-mc--decisão-de-10122026) |
| Recorte loja/consultor | `quebra_temporada(df, niveis)`: mesmas métricas; não exclui ninguém (supervisor etc.) — o recorte é decisão de quem chama |
| Comparativo | `comparativo_temporadas`: (a) conversão **final** da anterior (fechada), total e por safra; (b) digitação acumulada até a **mesma data** — `corte = min(hoje, 30/04/Y)` ↔ mesma data um ano antes (07/12/2026 ↔ 07/12/2025; 29/02 → 28/02), qtd e R$, total e por mês de safra |

**Limitação do comparativo:** o status da temporada anterior **naquela mesma
data** não é reconstruível — o banco só guarda o status atual (não há
histórico). Por isso o comparativo "até a mesma data" é só de digitação; a
conversão da anterior é sempre a final.

**Previsão (`prever_pagamentos`) — faixa, nunca número exato.** Base = temporada
anterior da **organização inteira** (frame sem recorte, pós-fechamento; só
agregados saem dela), aplicada aos digitados do **escopo** do usuário:

```
c_s        = conversão final da safra de MESMO MÊS na anterior, se ela teve
             >= 100 digitados (VOLUME_MINIMO_SAFRA); senão a conversão total
             da anterior (safra sem par ou de volume ínfimo — out/2025: 46
             digitados, 2%)
c_min/max  = mín/máx de c_s entre as safras relevantes (>= 100 digitados)
esperado   = Σ_safra d_s × c_s   (central)  ·  Σ d_s × c_min .. Σ d_s × c_max
             (garantido mín <= central <= máx)
restante   = clamp(esperado − pagos_atuais, 0, abertos_atuais)
final      = pagos_atuais + restante
```

(o mesmo em R$, com somas de `VALOR` e conversões em valor). A UI mostra a
faixa mín–máx; o central serve para ordenar/testar, não para exibir sozinho.
`None` ("sem base", nunca zero) quando a anterior está vazia ou tem menos de 2
safras relevantes (com uma só, mín = máx). O restante se distribui por mês de
pagamento (até dez · jan · fev · mar–abr · mai em diante) pela curva dos
pagos da anterior **com `DATA_STATUS_PAGAMENTO` posterior à mesma data um ano
antes** — o que já passou do calendário não recebe previsão.

Leitura estatística: com uma única temporada de base, a variação entre anos
não é estimável; a faixa usa a dispersão entre safras da anterior como
substituto. A previsão cobre só o que **já foi digitado** (safras futuras não
entram) e assume que o escopo converte como a organização.

Retrato (07/12/2026), organização: 2025/26 fechada → 2.736 digitados, 924
pagos (33,8%; 31,9% em R$), 1.496 cancelados líquidos (1.231 + 265 abertos
que o fechamento cancelou) e 316 redigitados; safras relevantes 11/2025
(36,7%), 12/2025 (34,8%), 01/2026 (33,5%). 2026/27 → 1.421 digitados (11/2026:
1.139; 12/2026: 282), 1.008 abertos, 231 cancelados líquidos, 182 redigitados;
previsão ≈ 476–522 pagamentos (≈ R$ 0,87–0,96 mi), ~41% em jan e ~55% em fev.

#### Duplicidade entre consultores/lojas e fila de averbação (07/12/2026)

**Regra do banco:** para cada cliente, a proposta MC digitada **primeiro** tem
o direito de averbar e pagar; se ela falhar, a próxima entra na fila. Quando o
mesmo cliente é digitado por consultores e/ou lojas distintos, em regra só uma
paga. O dashboard **aponta** a duplicidade — marca que o cliente tem outra
digitação — **sem revelar qual é o outro consultor/loja**.

Flags calculadas no banco (RPC `obter_margem_complementar_temporada`,
migration 161) sobre a **organização inteira**; no recorte de um consultor a
flag aponta, de propósito, digitação **fora** do recorte:

| Coluna | Definição |
|---|---|
| `DUPLICIDADE_CLIENTE` | cliente com MC na temporada por **≥ 2 consultores distintos OU ≥ 2 lojas distintas**, contando **todas** as digitações, inclusive canceladas (decisão do usuário). Redigitação do mesmo consultor na mesma loja **não** é duplicidade (a Regra C já cobre) |
| `DISPUTA_ATIVA` | idem, só entre as propostas **vivas** (status ≠ `CANCELADO`) — as que competem agora na fila. Subconjunto de `DUPLICIDADE_CLIENTE` |
| `POSICAO_FILA` | posição da proposta entre as vivas do cliente na ordem `(data_cadastro, contrato_id)`; 1 = vez de averbar; `NA` se a proposta está cancelada (a seguinte sobe) |
| `CHAVE_CLIENTE` | chave **opaca** (embaralhada, muda a cada chamada) só para contar clientes distintos; `NA` para nome vazio |

Regras do app (`kpis/margem_complementar.py`):

- **Decisão A — fila só em disputa:** o KPI só preenche
  `POSICAO_FILA_EXIBIDA` para proposta **viva em disputa ativa**
  (`FILA_SO_EM_DISPUTA = True`; trocar para `False` preenche toda proposta
  viva). Entre propostas do **mesmo** consultor a ordem não decide nada (ver
  multi-benefício abaixo). **Desde 08/12/2026 a página não exibe a posição**
  (nem na tabela nem no CSV): aproximada e lida como afirmação.
- **Tom não afirmativo na UI (08/12/2026):** como o casamento é por nome
  (limitações abaixo), a página fala em **"possível duplicidade"** e
  **"possível disputa"**, com a ressalva `_RESSALVA_DUP` (homônimos /
  multi-benefício; sinal para conferência, não confirmação). Rótulos:
  cards "Clientes com possível duplicidade" / "Possível disputa"; colunas das
  quebras "Possível duplicidade" / "Possível disputa"; coluna da lista
  "⚠ Possível duplicidade"; toggle "Só possíveis duplicidades". Nomes de
  colunas/funções do KPI (`DUPLICIDADE_CLIENTE`, `DISPUTA_ATIVA`…) não mudam.
- **Viva = `STATUS_FINAL` ≠ `CANCELADO`** (não o status observado): o ABERTO
  que o fechamento da temporada cancelou sai da fila.
- **Temporada fechada** (`fechada=True`, após 30/abr): não há mais fila —
  disputa ativa e posição **não** são exibidas (`None`/`NA`, nunca 0); a
  duplicidade continua (histórico). `fechada` incoerente com o frame
  (ABERTO com `fechada=True`, ou `CANCELADO_POR_FECHAMENTO` com
  `fechada=False`) → `ValueError`.
- `totais_duplicidade(df_final, fechada)`: `clientes_dup` (clientes distintos
  com duplicidade no escopo), `propostas_dup` e `valor_propostas_dup` (todas
  as propostas do escopo desses clientes, inclusive canceladas);
  `abertas_disputa`/`valor_abertas_disputa` (`STATUS_FINAL = ABERTO` e
  `DISPUTA_ATIVA`) e `clientes_disputa` (clientes distintos **dessas
  abertas**) — os três `None` com a temporada fechada.
- `quebra_duplicidade(df_final, niveis, fechada)`: `propostas_dup_qtd` e
  `abertas_disputa_qtd` por loja/consultor, uma linha por grupo do frame
  (inclusive zero) para a UI juntar a `quebra_temporada` pelos mesmos níveis.
  `quebra_temporada`/`totais_funil`/`COLS_METRICAS` não ganham colunas de
  duplicidade (a assertividade de digitação, de 10/12/2026, ganha — ver
  [abaixo](#assertividade-de-digitação-mc--decisão-de-10122026)).
- `lista_propostas_temporada(df_final, fechada, somente_duplicidade=False)`:
  colunas `COLS_LISTA_PROPOSTAS`; na lista, `DISPUTA_ATIVA` é por
  **proposta** (viva **e** cliente em disputa). Ordem: disputa ativa,
  duplicidade, `DATA_CADASTRO` desc, `NUM_PROPOSTA` — **nunca** agrupada por
  cliente (numa visão de gerente, agrupar revelaria qual é a outra digitação).
- **Falhar alto:** coluna da 161 ausente, flag nula, disputa sem duplicidade
  ou duplicidade sem `CHAVE_CLIENTE` → `ValueError` (nunca assumir "sem
  duplicidade"). Proposta viva no banco sem posição **só avisa no log**
  (desde 08/12/2026; a posição não é exibida, então não derruba a página) e
  fica `NA`.

**Privacidade:** a flag diz que existe outra digitação, nunca de quem. O nome
do cliente não sai do banco; `CHAVE_CLIENTE` (e `ID`/`CONTRATO_ID`) **nunca**
aparece em tabela ou retorno destinado à tela.

**Limitações:**

- **Sem CPF** na base: o casamento é pelo nome normalizado (`cliente_norm`),
  então **homônimos** podem gerar falsa duplicidade (risco aceito, como em
  cancelados). Nome vazio nunca casa.
- **Sem hora** da digitação: no mesmo dia a fila desempata por `contrato_id`
  — a posição é **aproximada** (por isso "indicativa").
- **Multi-benefício:** sem CPF/benefício na base, um cliente pode ter **mais
  de uma MC paga legítima** (provável mais de um benefício). Em 2025/26, 34
  pagas "fora da vez" eram do **mesmo** consultor — origem da decisão A.

**Evidência (2025/26):** entre consultores/lojas distintos a regra do banco se
confirma — 89 clientes em duplicidade: 49 nenhum pago, 32 um pago, 6 pagos por
2 consultores/lojas.

Retrato 2026/27 (07/12/2026), organização: 57 propostas de 22 clientes em
duplicidade; 20 propostas **abertas** de 10 clientes em disputa ativa; 413
propostas fora da fila (canceladas, `POSICAO_FILA` nula).

#### Assertividade de digitação (MC) — decisão de 10/12/2026

**Definição.** `assertividade_digitacao = 1 − superadas_qtd ÷
digitados_qtd`, por proposta; `None`/NaN sem base (sem digitados), nunca
0% inventado. Uma proposta MC é **superada** quando existe **outra**
proposta MC da mesma temporada, do **mesmo cliente** (`CHAVE_CLIENTE`
igual e não nula, migration 161) e do **mesmo consultor** (`CONSULTOR`
comparado por `normalizar_nome`), que vem **depois** dela. Não confundir
com a [Assertividade dos consultores](#assertividade-dos-consultores) do
pipeline, que não conta MC.

| Decisão | Regra |
|---|---|
| Status | **Qualquer** status da superada (cancelada, aberta e, se aparecer, paga): toda proposta refeita pelo mesmo consultor conta como erro de digitação. A posterior também pode ter qualquer status (como na Regra C) |
| Só o mesmo consultor | Refeita por **outro** consultor não conta: já aparece como "possível duplicidade" |
| Ordem de "depois" | A mesma da Regra C (migration 160): `(DATA_CADASTRO, cancelado antes de vivo, CONTRATO_ID, ID)`, pelo **dia** (a coluna é DATE, a hora não desempata) e pelo status **do banco** (`STATUS_MC`), como a 160 — nunca o `STATUS_FINAL` do fechamento. Por isso toda superada também tem `REDIGITADA_TEMPORADA = True` (mesma ordem, partição menor; 0 exceções em 10/12/2026). No mesmo dia, o cancelado vem antes da proposta viva do mesmo consultor: o cancelado é o superado |
| Nunca casam | `CHAVE_CLIENTE` nula (cliente sem nome) nunca é superada nem supera. Consultor nulo ou vazio também não (nome ausente não é "o mesmo consultor", contrato de `normalizar_nome`) — premissa a validar pelo usuário; 0 linhas em 10/12/2026 |
| Marca na temporada inteira | `marcar_superadas_mesmo_consultor(df)` ([`kpis/margem_complementar.py`](../../src/dashboard/kpis/margem_complementar.py)) grava `SUPERADA_MESMO_CONSULTOR` sobre a temporada **inteira**, logo após a carga: **antes** do RLS, dos filtros da sidebar e da página e de `aplicar_fechamento_temporada` (a página fecha já no recorte). A marca é da proposta: num recorte, a proposta posterior que ficou de fora (ex.: o consultor refez a MC em outra loja) se perderia — em 10/12/2026, 1 caso no recorte por loja |
| Abertos e previsão | **Inalterados**: a aberta superada continua em `abertos_*` e na previsão. O aviso "dos quais N superadas · R$ X" embaixo do card Abertos é só informativo |

Agregados, em `totais_funil`, `funil_por_safra` e `quebra_temporada` (a
superada conta na safra, loja e consultor **dela**):

- `superadas_qtd` / `superadas_valor`: superadas em qualquer status;
- `abertos_superados_qtd` / `abertos_superados_valor`: superadas com
  `STATUS_FINAL = ABERTO` (zero com a temporada fechada);
- `assertividade_digitacao`: razão calculada **depois** da agregação,
  como as conversões.
- `COLS_METRICAS = COLS_METRICAS_SOMA + COLS_METRICAS_RAZAO`. Quem separa
  somas de razões usa os dois grupos, nunca a posição na lista.
- Invariantes, em qtd **e** R$: `abertos_superados ≤ abertos` e
  `superadas ≤ digitados`, além da soma de digitados que já existia.

**Falhar alto.** Funil (`totais_funil`, `funil_por_safra`,
`quebra_temporada`) com frame não vazio sem a coluna ou com a marca nula →
`ValueError`. Nunca assume "nenhuma superada" nem deriva a marca do frame
que recebeu, que na página já é o recorte. Vale também para a temporada
anterior, porque a previsão e o comparativo passam pelo funil: a página
marca as duas logo após carregar. `marcar_superadas_mesmo_consultor`
levanta `ValueError` com coluna ausente (`CHAVE_CLIENTE`, `CONSULTOR`,
`DATA_CADASTRO`, `CONTRATO_ID`, `ID`, `STATUS_MC`) ou com
`DATA_CADASTRO`/`STATUS_MC` nulo numa linha que entra na comparação.
Frame vazio ou `None` → vazio com a coluna, como no fechamento.

**Ressalva: tom não afirmativo.** O casamento é pelo **nome** do cliente
(sem CPF/benefício na base) e pelo nome do consultor. Homônimos e cliente
com mais de um benefício podem gerar falsa "superada": é um **indício para
conferência**, não uma afirmação, com a mesma ressalva da possível
duplicidade. `CHAVE_CLIENTE` continua opaca: não aparece em tela, log nem
retorno, só na contagem.

**Onde aparece.** A Visão geral usa valores em reais nos cards de status
e de possível duplicidade ou disputa, com as quantidades abaixo. Cancelados
líquidos tem o total cancelado na legenda. A conversão divide o valor pago
pelo digitado. O card Abertos indica a quantidade e o valor das superadas
ainda abertas. Há um card de assertividade e as quebras por loja e consultor
mostram as colunas "Superadas" e "Assertividade". O resumo da aba Em Análise
também destaca os valores. A previsão exibe a faixa esperada em reais.

Retrato (10/12/2026), organização: temporada 2026/27 → 1.601 digitados,
283 superadas (201 canceladas e 82 abertas; R$ 531.892,46), assertividade
82,3%; 82 abertas superadas somam R$ 149.446,08 (11/2026: 79,3%; 12/2026:
89,8%). 2025/26 (fechada) → 307 superadas de 2.736 (88,8%).

## Metas

### Estrutura

- **Meta Prata** (base) e **Meta Ouro** (premium), em pontos.
- Metas gerais (tabela `metas`, `escopo='GERAL'` ou por loja).
- Metas por produto (tabela `metas_produto`).
- **Consignado = Novo + Refin + Portabilidade** no realizado e na meta
  (`PRODUTOS_DASHBOARD["CONSIGNADO"]` inclui `PORTABILIDADE`, alinhado a
  `categorias_produto`, onde ela tem `grupo_meta = CONSIGNADO`). Vale para
  card de Consignado, MIX em valor e em pontos, Gestão e prioridades. As
  visões que **não** comparam com meta (Digitação, Distribuição de
  Produtos, aba de quantidade "Consignado (Novo/Refin)") seguem mostrando
  Portabilidade em separado.

### Meta do consultor — escopo CONSULTOR, nunca rateio

A tabela `metas` tem escopo `LOJA` e escopo `CONSULTOR`. O escopo
`CONSULTOR` é chaveado por `loja_id` (não existe `consultor_id`): cada
linha é o alvo **individual** de cada consultor daquela loja. Carrega
por `carregar_metas_produto_consultor(mes, ano)` — pivot por loja, com
`META_PRATA` / `META_OURO` em **pontos** (produto `GERAL`).

- **Atingimento do consultor = pontos dele / `META_PRATA` (escopo
  CONSULTOR) da loja dele.** Vale no ranking de consultores
  (`calcular_ranking_consultores`) e nos cards/KPIs gerais quando o
  recorte é um único consultor (`role == "consultor"` ou
  `ui_filtro_consultor` preenchido).
- **Proibido ratear a meta da loja** (`META_PRATA_loja / nº de
  consultores que produziram). O rateio subestimava a meta individual
  em 33% a 60% em 43 das 47 lojas — a meta da loja é deliberadamente
  menor que (meta individual × headcount): 35,4M contra 57,5M em
  08/2026 — e premiava quem estava em loja com equipe desfalcada, onde
  o divisor era pequeno.
- **Sem fallback silencioso**: loja fora do frame, `META_PRATA` nulo ou
  ≤ 0 ⇒ meta 0 ⇒ atingimento 0%, **com aviso na tela** (a aba Rankings
  nomeia as lojas afetadas; o `app.py` avisa no recorte de consultor).
  Hoje as 47 lojas têm meta individual; `DIGITAL` e `VAI E VEM` não têm
  meta em nenhum dos dois escopos (VAI E VEM já sai do ranking por
  `excluir_lojas_backoffice`; DIGITAL aparece e dispara o aviso).
- `calcular_kpis_gerais` **soma** as linhas de `META_PRATA`. Uma pessoa
  tem UMA meta, então o frame do recorte por consultor tem **uma única
  linha** — montada por `metas_pontos_consultor` (`kpis/gerais.py`), que
  preserva as demais colunas do escopo LOJA (`REGIAO`, `REGIAO_ATUAL`).
- O mesmo vale para as **metas por produto** (MIX = soma de CLT, CNC,
  Consignado, Saque e FGTS/Ant./13º; cards por produto; aceleradores):
  no recorte de um consultor o pivot CONSULTOR é reduzido à linha da
  loja principal por `metas_produto_loja_principal` (`kpis/gerais.py`).
  Sem isso o MIX somava a meta individual de cada loja do recorte —
  dobrava para quem produziu em duas lojas e multiplicava por N quando
  o gerente marcava N lojas antes de escolher o consultor.
- O ranking de **lojas** continua usando a meta de escopo LOJA — ali é
  o alvo correto.

### Meta de acelerador — quantidade, só no escopo CONSULTOR

Os quatro aceleradores (`BMG_MED`, `EMISSAO`, `SUPER_CONTA`,
`VIDA_FAMILIAR`) têm alvo **individual** em **quantidade de contratos**:
PRATA 6, OURO 12 a 15. O alvo existe **só no escopo CONSULTOR** — a
empresa não define meta de acelerador por loja, e o escopo LOJA volta
sem essas colunas (meta 0, que é o correto).

- **Nunca extrapolar** (meta individual × headcount) para produzir uma
  meta de loja: a própria empresa define a meta GERAL da loja MENOR que
  individual × headcount (35,4M contra 57,5M em 08/2026), então a
  extrapolação contradiz a prática observada.
- **Nunca somar lojas no recorte de um consultor.** Em
  `calcular_kpis_qtd_produtos` a meta vem de `LOJA.isin(lojas_do_recorte)`
  + `.sum()`; com um único consultor o recorte usa apenas a **loja
  principal** dele (`resolver_loja_principal`), senão quem produziu em
  duas lojas no mês recebe 6 + 6 = 12.
- Aba Gestão: `matriz_metas` devolve os quatro aceleradores no nível
  PRATA, e a base "% da meta" funciona para eles. **Eles nunca entram
  no `COL_TOTAL`** — o Total soma R$ (ou a métrica ativa dos produtos)
  e acelerador é contagem.
- Mapa rótulo → coluna: `ACELERADORES_COL_META` (`kpis/gerais.py`),
  irmão de `PRODUTOS_DASHBOARD_COL_META`.

### Loja do consultor — maior produção no período

Com a meta individual, a loja deixou de ser rótulo e virou **chave da
meta**, então precisa ser determinística (era `("LOJA", "first")` — a
primeira linha na ordem de chegada):

> A loja do consultor no período é aquela onde ele somou **mais
> pontos**; empate exato resolve pelo **nome da loja em ordem
> alfabética**. A mesma loja vale para exibir e para buscar a meta.

Helper único: `resolver_loja_principal` (`kpis/gerais.py`), usado por
`_agrupar` (escopo consultor) e por `metas_pontos_consultor`. Escopo
`loja` não muda. Afeta 3 a 6 consultores por mês (transferência no meio
do mês; 6 em 08/2026).

### Regra do MIX — "meta atingida" exige cada produto (10/2026)

No dashboard de vendas, a meta MIX só está **atingida** quando o total do
MIX bate `meta_mix` **e** cada produto com meta (CNC, CLT, Consignado,
Saque, FGTS/Ant./13º) bate **100%** da própria meta. Produto com meta 0
(Saque hoje) fica fora da regra. O excedente de um produto **nunca
compensa** a falta de outro — nem no realizado, nem na projeção.

Vale para todos os perfis, no escopo de cada um (empresa, região, loja,
consultor): o produto é comparado somado no escopo contra a meta somada
do escopo.

**Contas** (`kpis/gerais.py`, fonte única — nenhum quadro refaz a conta):

| Função | Devolve |
|---|---|
| `avaliar_regra_mix(metas_produto, total_vendas, meta_mix)` | `atingida`, `parcial`, `pendentes` (produto + falta), `falta`, `perc` |
| `projetar_regra_mix(metas_produto, projecao, meta_mix)` | a mesma regra sobre a `projecao` de cada produto (a mesma dos cards por produto) |

- **Falta** = o maior entre a falta no total e a **soma das faltas por
  produto**. Alimenta "Falta para Meta", "Necessário/dia", "Faltam"/"Gap"
  do Resumo e a Meta Diária do consultor.
- **% de atingimento pela regra** (`avaliar_regra_mix(...)["perc"]`) =
  `(meta_mix − falta) ÷ meta_mix` enquanto a regra não fecha (só chega a
  100% com tudo batido). Atingida: o % real do total. Desde 11/2026 o
  dashboard de vendas não exibe esse % — o card e o Resumo mostram o
  total ÷ meta (ver abaixo); segue exibido na coluna "Atingimento MIX %"
  da Performance do time (aba Gestão).
- **% de projeção pela regra** = a mesma conta de `projetar_regra_mix`.
  Produto projetado abaixo da meta ⇔ ritmo diário abaixo da meta diária
  restante; esses produtos substituem o "x% acima/abaixo do necessário"
  do total. Exibido no "Para Onde Estamos Indo".
- **Estado parcial** (total ou algum produto já batido, outro abaixo):
  nunca "meta atingida"; o quadro lista o que falta por produto
  (`mensagem_regra_mix`, `ui/kpi_cards_reforma.py`).

**Quadros:**

| Quadro | O que segue a regra |
|---|---|
| 📊 % Mix Atingido | nada — % e "Projeção:" são total ÷ meta MIX (ver abaixo) |
| 🎯 Falta para Meta | valor, "✓ Meta Atingida" e o que falta por produto |
| Para Onde Estamos Indo | Necessário/dia, % da Projeção Fim, "Fecharemos…", frase de ritmo e linha do que falta |
| Resumo Executivo | status (✅ só atingida), Faltam, Gap, o que falta por produto e pill 🔥 de ritmo |
| Meta Diária (consultor) | "Meta atingida!", necessário por DU e o que falta |

**% Mix Atingido — total ÷ meta (11/2026).** O card hero (antes "%
Meta Atingida") voltou a mostrar `total_vendas ÷ meta_mix`
(`kpis["perc_ating_valor"]`) e "Projeção:" `projecao ÷ meta_mix`; o
Resumo Executivo mostra os mesmos dois números ("X% do MIX atingido",
"Proj. MIX"). Decisão do usuário em 2026-11-06: o % do total é a leitura
de volume; passar de 100% **não** é meta atingida — o veredito, a falta
e o ritmo por produto continuam pela regra nos demais quadros, e por
isso o card convive com "Falta para Meta" pendente (ex.: 114% ao lado
de "falta bater: CLT"). A cor do % segue o total.

**Fora da regra, de propósito:** `kpis["perc_ating_valor"]` e
`kpis["gap_valor"]` seguem sendo o total puro (dado, não veredito); o
% e a projeção do card "% Mix Atingido" e do Resumo (acima); o valor em
R$ da projeção (card Pagos, Projeção Fim) é a venda total prevista; os
cards de cada produto já são por produto; a página de Pontuação compara
pontos com a Meta Prata (outra meta).

Exemplos 10/2026 (dia 16): 6 consultores com o total batido e produto
pendente liam "meta atingida". Stella: 100,8% no total → 79,4% pela
regra. Bruna (Consignado a 161%): 106,0% → 73,9%; projeção 202% → 87,1%
(ritmo abaixo em CLT e FGTS/Ant./13º; CNC projeta acima da meta).

### Meta diária restante

```
meta_diaria = (Meta Prata - pontos_atuais) / DU_restantes
```

- `pontos_atuais`: pontuação acumulada do período vigente.
- `DU_restantes`: via `calcular_dias_uteis(ano, mes, dia_atual)` — considera feriados do DB.

### Projeção

```python
media_du  = total / du_dec if du_dec > 0 else 0
projecao  = media_du * du_total
perc_proj = projecao / meta * 100 if meta > 0 else 0
```

A fórmula vale por produto (cards por produto) e para pontos × Meta Prata
(página de Pontuação). O **% de projeção do MIX em R$** depende do
quadro: no card "% Mix Atingido" e no "Proj. MIX" do Resumo é
`projecao / meta_mix` (total); no "Para Onde Estamos Indo" segue a
[regra do MIX](#regra-do-mix--meta-atingida-exige-cada-produto-102026)
(`projetar_regra_mix`), em que a projeção que sobra num produto não
compensa a que falta em outro.

## Emissão de contrato — zeragem de valor

Commit `292ab90`: contratos de categoria "emissão" (quando aplicável) têm
`VALOR` zerado na consolidação para não inflar totais. Ver script
`scripts/diagnostico/diagnosticar_valor_total.py` para referência.

## Exclusão de supervisores

Supervisores **não aparecem** em análises consultor-level. Helper único em
[`kpis/gerais.py`](../../src/dashboard/kpis/gerais.py):

```python
def excluir_supervisores(df, df_sup):
    if df_sup is not None and "SUPERVISOR" in df_sup.columns and "CONSULTOR" in df.columns:
        supervisores = set(normalizar_nome(df_sup["SUPERVISOR"].dropna()))
        return df[~normalizar_nome(df["CONSULTOR"]).isin(supervisores)].copy()
    return df.copy()
```

Aplicar **antes** de rankings, contagens de consultores e médias por consultor.

- **Quem é supervisor é point-in-time.** `df_sup` vem de
  `carregar_supervisores(mes, ano)`, que lê o ledger `supervisor_vigencia`
  (076), não a tabela `supervisores` (foto do presente). Vale o papel do
  **último dia** da competência para o mês inteiro — mesma âncora da
  `obter_caderno_fechamento` (migration 085), para produção e headcount não
  discordarem sobre quem era supervisor.
- **Comparação por nome normalizado** (`normalizar_nome`, `src/shared/texto.py`:
  caixa, espaços nas pontas e acento). O nome do supervisor vem do cadastro e
  o do consultor vem dos contratos, e as grafias divergem: em 08/2026
  `Djane Maria Pereira dos Santos` (contratos) escapava de
  `DJANE MARIA PEREIRA DOS SANTOS` (supervisores) e entrava no ranking de
  consultores.
- **Nunca montar set de supervisor à mão.** Use `excluir_supervisores` ou
  `contar_consultores`. Se precisar do set, monte com
  `set(normalizar_nome(df_sup["SUPERVISOR"].dropna()))` e normalize também
  o outro lado. Em 11/2026 a mesma DJANE voltou a vazar como consultora
  (cadastro de HELP BONSUCESSO em caixa mista) por 7 cópias locais da
  regra que paravam no `strip`: contagem de consultores, prioridades de
  ação, filtro do sidebar e card da aba Em Análise. Ver
  [progress/2026-11-27](progress/2026-11-consolidado.md#2026-11-27-supervisor-nome-cru-fora-do-excluir).
- **Regra única com o Caderno (2026-10-29).** `normalizar_nome` (Python) e
  `public.fn_normalizar_nome` (SQL, migration 144) fazem a mesma coisa: caixa,
  pontas, acento dobrado e espaço interno colapsado. Até a 144 cada lado fazia
  metade — o SQL colapsava espaço sem dobrar acento, e aqui era o contrário.
  As colunas `nome_normalizado` dos ledgers e todas as funções que comparam
  nome usam a função. Mudar uma das duas sem a outra volta a separar dashboard
  e Caderno sobre quem é supervisor. Ver
  [progress/2026-10-29](progress/2026-10-consolidado.md#2026-10-29-nome-unico-e-cnc13-no-caderno).
- **Média por loja não é análise consultor-level:** nela a venda do
  supervisor conta como produção da loja (decisão de 2026-10-07,
  `calcular_medias_du_por_nivel`). Só a média por consultor exclui.

> **Exceção documentada:** os contadores de "Emissão e Seguros — Análise
> Regional" (ver
> [Produção de supervisor — conta pro total, marcada, fora do
> ranking](#produção-de-supervisor--conta-pro-total-marcada-fora-do-ranking))
> voltam a somar produção de supervisor no **total** (loja/aba), mas
> continuam nunca deixando o supervisor virar uma linha de "consultor" em
> ranking, esqueleto ou média — a regra acima (nunca aparecer em
> análises consultor-level) segue valendo, só o total deixou de excluir.

## Lojas de backoffice (Vai e Vem)

`VAI E VEM` não é loja de venda: é o **setor de digitação de contratos via
backoffice**. Ele digita contratos impossíveis nas lojas e, quando a proposta
é paga, a produção é **repassada ao consultor de loja** que iniciou a
negociação (raro ficar contrato pago sem remanejar). Consequências:

- Consultores do Vai e Vem **não são ranqueados**, não entram na listagem de
  zerados, nos aceleradores por consultor nem nas médias por consultor; a
  loja não entra nas médias por loja.
- Constante `LOJAS_BACKOFFICE` + helper `excluir_lojas_backoffice` em
  `src/dashboard/kpis/gerais.py`; aplicados em `_preparar` (escopo consultor)
  e nos universos de `rankings.py`, nas médias de `gerais.py`/`pontuacao.py`
  e em `calcular_aceleradores_consultor` (`ui/prioridades_acao.py`).
- **Exceção**: somas de contratos **cancelados** e **em análise** contam o
  Vai e Vem normalmente (sem filtro).
- A loja em si **segue** no ranking/zerados de lojas (escopo da exclusão é o
  eixo consultor).
- Não confundir com `_REGIOES_EXCLUIR_MEDIA` (região `ALEXANDRE` = DIGITAL +
  VAI E VEM, usada só na média da organização p/ gerente_comercial): DIGITAL
  **conta** nas métricas de consultor — a exclusão nova é por **loja**.
- No Caderno de Fechamento, `VAI E VEM` fica fora de lojas, regiões, ranking,
  produtividade e headcount, mas sua produção e seus pontos entram no
  resultado geral da rede. Desde a migration 108, a série mensal marca essas
  linhas como `NETWORK_ONLY`; linhas territoriais usam `STORE_REGION`. Não
  remover o backoffice do total da rede e não atribuí-lo a uma região para
  forçar conciliação.

## Produtividade por dia elegível (individual)

Métrica individual do dashboard — **`produção paga / dias úteis de vínculo`**,
em `src/dashboard/kpis/produtividade.py`, alimentada por
`carregar_vinculos_consultores` (ledger `consultor_vigencia`, migrations
086/087). Existe porque nenhuma superfície media a pessoa contra o **próprio
tempo**: quem entrou no dia 20 era lido como mau vendedor ao lado de quem
ficou o mês inteiro.

**A base é de VÍNCULO, não de presença.** Férias, faltas e afastamentos
**não** são descontados — `consultor_afastamento` (089) não é consultado.
Toda linha publica `BASE_DIAS = ELIGIBLE_LINK_DAYS` e
`COBERTURA_AFASTAMENTO = NONE`, e a UI carrega aviso permanente. É leitura
exploratória e de conversa com o time; **não** é insumo de decisão de RH.

Diferenças deliberadas em relação a `fn_headcount_ponderado` (091), que
responde por LOJA e não por pessoa:

| | 091 (peso da loja) | Produtividade individual |
|---|---|---|
| Afastamento | descontado | **não** descontado |
| Piso de 50% em redução inferida | aplica (R2) | **não** aplica |
| Transferência | rateio entre lojas (R3) | segmentos somados na pessoa |

Filtros idênticos aos do denominador dos cards: loja inativa e backoffice
fora; supervisor fora **pela âncora da competência** (papel do último dia
vale pelo mês — migration 085). Numerador e denominador são a **mesma
população** — a regra que a 096 firmou no Caderno.

Benchmarks (loja, região, carteira) usam **razão das somas**
(`sum(produção)/sum(dias)`), nunca a média das produtividades individuais:
média de médias daria o mesmo peso a quem teve 2 dias e a quem teve 23.
Isso vale também para a base **"% da média do grupo/região"** dos Critérios
quando a métrica é `prod_dia` (`_media_do_grupo`, `_media_por_regiao` em
`kpis/gestao.py`): até 2026-09-03 ela usava média aritmética e discordava do
card em 3,3% na rede e 5,6% na região SANDRA (08/2026).

#### Fatia e comparação — duas perguntas, dois pontos neutros

As colunas percentuais **não** respondem a mesma coisa. Cada leitura vale onde
o grupo tem o tamanho certo para ela.

| Coluna | Tipo | Fórmula | Ponto neutro | Faixa |
|---|---|---|---|---|
| `% da loja` | **fatia** | `taxa ÷ Σ taxas da loja` | `100 ÷ n` (25–100%) | 0–100% |
| `% da região` | **fatia** | `taxa ÷ Σ taxas da região` | `100 ÷ n` (3,0–25,0%) | 0–100% |
| `vs. média da carteira` | **comparação** | `taxa ÷ razão das somas do escopo` | **100%** | 0–320%¹ |
| `Na loja` | posição | rank por `R$/dia`, `"2 de 3"` | — | — |

¹ máximo medido em 08/2026; 719% no 2º dia útil de 09/2026.

**Fatias somam exatamente 100% dentro do grupo** (verificado: 47 das 48 lojas e
as 5 regiões em 09/2026 — a exceção é a loja onde ninguém vendeu, cuja fatia é
**ausente**, nunca 0%). O neutro **não** é 100%: é a *fatia justa*, `100 ÷ n`.
Sem a fatia justa impressa ao lado o número não se interpreta, e por isso a UI
calcula e publica a fatia justa de cada tamanho de loja e de cada região do
escopo — nunca um texto fixo.

**A fatia é da TAXA (R$/dia), nunca do dinheiro.** As duas somam 100% e
concordam quase sempre (1 loja de 48 muda de ordem interna; diferença mediana
de 0,0 p.p.), mas divergem até 34,2 p.p. exatamente sobre quem teve mês
parcial — que é quem esta métrica existe para não punir. HELP CASCADURA,
08/2026:

| Pessoa | Dias | R$/dia | Na loja | Fatia da taxa | Fatia do dinheiro |
|---|---|---|---|---|---|
| ILUARA BORGES CABRAL | 5 | 2.844,30 | 1 de 4 | **63,2%** | 29,0% |
| JOYCE ANNY DA S. F. DE JESUS | 21 | 1.322,00 | 2 de 4 | 29,4% | 56,6% |
| TACILA DE LIMA GUIMARAES | 21 | 335,50 | 3 de 4 | 7,5% | 14,4% |
| JESSICA TEIXEIRA SANTOS | 21 | 0,00 | 4 de 4 | 0,0% | 0,0% |

Pela fatia do dinheiro, ILUARA — a melhor da loja por dia — apareceria em
segundo, atrás de quem ficou o mês inteiro.

**Por que não índice na loja, e por que não fatia na rede:**

- *Índice na loja* tinha teto mecânico `n × 100%` (medido em 09/2026,
  exatamente 100/200/300/400% nas lojas de 1/2/3/4). Com 48 lojas de até 4
  pessoas e 84% do time em loja de até 3, o mesmo desempenho virava número
  diferente conforme o tamanho da equipe, e quem estava sozinho marcava 100%
  para sempre — dizendo nada. Na fatia, quem está sozinho marca 100% e isso é
  **literalmente verdade**.
- *Fatia na rede* foi medida e descartada: com 122 pessoas a fatia justa é
  **0,82%** e o máximo observado foi **2,76%** — verdadeiro, mas é ruído
  visual, não leitura de destaque.
- *Leave-one-out por loja* foi medido e descartado: com o colega no
  denominador o índice explode (máximo de 30.690% e desvio-padrão de 4.459 nas
  lojas de duas pessoas em 08/2026).

O **corte do slider** incide sobre `vs. média da carteira`, a única coluna com
o mesmo ponto neutro para todo mundo: cortar pela fatia da loja seria severo
numa loja de dois (justo 50%) e generoso numa de quatro (justo 25%).

**Os percentuais são do escopo em tela**, não da rede: `app.py` entrega `df` e
`df_vinculos` já recortados por RLS e pelos filtros da sidebar. Filtrar uma
loja faz "% da região" deixar de ser a região; filtrar um consultor faz os três
valerem 100% por construção. A UI avisa nos dois casos.

`Região` aqui é a **região atual** da loja (`REGIAO_ATUAL`, `loaders.py`), não
a vigente na data do contrato (`loja_regiao_vigencia`) — divergência
deliberada, porque o benchmark compara os times de hoje. O Caderno
(Bereshit) faz o oposto na comparação individual: agrupa pelo gerente
histórico da competência, como em todo o resto do fechamento. Divergência
intencional entre os dois produtos, decidida em 2026-10-29.

Casos de borda com decisão fixa:

- **Elegível sem venda** permanece na tabela com produtividade 0 — removê-lo
  faria a média da loja **subir** no mês em que mais gente deixou de vender.
- **Produção sem janela no ledger** fica com produtividade **ausente**
  (`NaN`), nunca 0 e nunca com denominador emprestado; sai dos dois lados de
  todo benchmark e aparece como diagnóstico nominal na UI. Nos **Critérios**
  em `prod_dia` acima do nível consultor (Loja/Supervisor/Região), a produção
  dessas pessoas é zerada antes de agregar e `construir_tabela` publica
  `attrs["sem_vinculo"] = {"pessoas", "valor"}` — `valor` é o MIX inteiro
  delas, não só os produtos do Total —, que a aba declara numa legenda. A
  exclusão é correta; calada, entregaria uma taxa de grupo com cara de
  completa (decidido em 2026-10-27).
- **Competência ausente** na série é lacuna, não zero: a variação não compara
  meses não consecutivos, e o gráfico não liga os pontos por cima do buraco.
  - Base consolidada **global** vazia no mês (antes do início da base ou carga
    ausente) é competência **indisponível**: o loader devolve `None` e a aba
    lista esses meses num **único aviso**, nunca R$ 0/dia para quem tinha
    vínculo. Escopo filtrado sem venda, com a base presente, segue a regra do
    elegível sem venda (R$ 0/dia).
  - Sem o mês-calendário anterior à última competência na série, **não há
    variação** (frame vazio): a falta é do mês, não das pessoas, e não vira
    "ausente no anterior" para o time inteiro.
- **Percentual ausente** (`NaN`, quando a loja inteira não vendeu e a soma das
  taxas zera) **sobrevive ao corte** do slider e vai para o **topo** da ordem
  crescente. O `<=` sozinho descartava em silêncio, e `na_position="last"`
  punha essas pessoas no fim de uma lista de piores. Nunca vira 0%: fatia de um
  grupo que não produziu é indefinida, não nula.
- **Variação sem percentual** tem quatro causas com nomes distintos
  (`Situacao`): ausente no mês anterior, saiu de zero (não há % sobre zero),
  zerado nos dois, sem dia elegível agora. Contar tudo como "não aparece nas
  duas" transformava a maior virada do mês em ausência — medido em 07→08/2026,
  3 das 18 "lacunas" eram gente presente nos dois meses, duas delas saindo de
  R$ 0 para R$ 918,78 e R$ 3.056,38/dia.
- **Mês corrente** não entra na série — mês pela metade ao lado de meses
  inteiros desenha queda que não existe.

Superfície: sub-visão **Performance do time** na aba Gestão de Consultores
(admin/gestor/gerente_comercial), mais a métrica `prod_dia` na tabela de
critérios da mesma aba.

A média do grupo nos **Critérios** e o card da **Performance** usam a mesma
*definição* de média, mas **não têm de bater em valor**: o `Total` dos
Critérios soma apenas os produtos selecionados no filtro, e a população só
inclui quem não vendeu quando "incluir zerados" está ligado. Divergência de
numerador e de população é esperada; divergência de *definição de média* era o
defeito corrigido.

#### Metas individuais, MIX e ritmo na Performance

`enriquecer_performance` (`kpis/produtividade.py`) acrescenta a cada pessoa a
meta do mês, a regra do MIX e o ritmo necessário. Decidido em 2026-10-28:

- **Meta individual integral**: escopo CONSULTOR da loja principal
  (`resolver_loja_principal`, maior pontuação). Para quem não vendeu, vale a
  loja do vínculo no ledger. `Loja da meta` e `Origem da meta` tornam a
  escolha visível. A meta **não** é proporcionalizada por admissão,
  desligamento ou dias de vínculo.
- **Regra do MIX canônica** (`avaliar_regra_mix`): o excedente de um produto
  não cobre a falta de outro, e o pack usa a meta conjunta uma vez.
- **Dias restantes** contam os dias úteis de vínculo do ledger até o fim do
  mês, menos os já considerados até a data de referência. Vínculo sem término
  conhecido conta até o fim do mês; desligamento futuro já conhecido corta a
  contagem. Férias, faltas e afastamentos não são descontados.
  - **Ritmo necessário** = falta ÷ dias restantes.
  - Competência fechada não tem dias futuros: o ritmo é 0 se a meta foi
    atingida e fica ausente se ficou pendente.
- **`VINCULO FUTURO`**: com o período aberto, quem tem 0 dia elegível até a
  data de referência, mas tem dias de vínculo no mês. É a admissão posterior
  à referência, que é `min(última venda, hoje)`.
  - Recebe meta integral, falta, dias restantes (o mês inteiro) e ritmo.
  - Fica **fora** da produtividade por dia: sem R$/dia, fora de corte,
    ordenação, comparações, benchmarks e da base dos cards "Metas do time".
  - A aba lista essas pessoas num bloco próprio. Qualquer outro caso com 0 dia
    continua `SEM VINCULO`.
- **`SEM META` sempre diz por quê** (`Motivo sem meta`). Vale a primeira causa
  que se aplica, nesta ordem:
  1. sem loja para buscar a meta;
  2. loja fora do pivô;
  3. componente do MIX ausente do pivô ("não cadastrada");
  4. componente `NaN`, negativo ou não numérico ("inválida");
  5. MIX zerado.

  Componente presente com valor 0 é válido e só tira o produto da regra.
- **Divergência intencional** em relação a `calcular_metas_produto_diarias`
  (dashboard principal): lá, coluna ausente vira meta 0 e o MIX sai sem o
  produto; aqui vira `SEM META`, para o MIX não encolher em silêncio. Na
  prática a borda é rara: o pivô CONSULTOR usa `fill_value=0`, então só uma
  coluna ausente em **todas** as lojas do mês chega até aqui.

### Snapshot privado para o Bereshit

A migration 101 materializa a mesma métrica em
`produtividade_individual_snapshot`, separada do Caderno agregado porque o
payload contém nomes. As coleções `consultantProductivity` e
`consultantWeeklyProductivity` são legíveis somente pela `service_role`; o
Bereshit as compõe no servidor depois de validar a sessão.

`fn_materializar_caderno` congela agregado e nominal na mesma transação. A
publicação falha fechado quando a **data de cadastro do contrato pago** não
encontra vínculo da pessoa na loja de origem, quando há sobreposição de loja no
mesmo dia ou quando a soma individual por loja difere mais de R$ 0,01 de
`productivity.paidByConsultants`. Corrigir o ledger ou a atribuição do contrato
é obrigatório; o materializador nunca infere admissão ou transferência pela
primeira venda.

A série continua no eixo de `data_status_pagamento`. Por isso, depois de uma
transferência, um segmento semanal pode ter pagamento na loja antiga e zero
dias nessa loja: o contrato nasceu durante vínculo válido e apenas pagou mais
tarde. Esse segmento não bloqueia a publicação e é consolidado com os dias da
pessoa nas demais lojas da mesma semana antes de calcular produtividade. A
data de cadastro é usada somente para validar a atribuição de origem, nunca
para mudar a competência ou a semana do numerador.

## Universo de consultores ativos — cadastro duplicado

A tabela `consultores` tem nomes duplicados (ex.: desligamento registrado em
linha nova, deixando o `Ativo (a)` antigo órfão). Os loaders
(`carregar_consultores_cadastro` / `carregar_consultores_ativos`) colapsam
cada nome normalizado no registro de `updated_at` **mais recente** antes do
filtro de status, e o status casa por **prefixo** `ativo` (substring aceitaria
`Inativo (a)`). Fonte da verdade do headcount é a planilha do RH — divergência
entre universo e RH indica cadastro desatualizado no Supabase, não bug.

## Seguro Prestamista CNC (IPV)

Acompanhamento do seguro Prestamista nas propostas de CNC (≥ 10/2026,
migration 134). Bloco "🛡️ Prestamista CNC" no Dashboard, entre os
Aceleradores e a Reconquista.

- **Fonte:** export do BI do banco (`Prestamista_CNC.xlsx`, aba `Export`,
  filtro "Prst CNC" + mês). Uma linha por proposta (`Adesão` =
  `contratos.num_proposta`) com `Qtd Elegível` e `Qtd Seguro` em 0/1. O
  arquivo é o **acumulado do mês** até a extração; o angry-man importa
  **por período** (reimportar substitui só aquele mês), como a Liga.
- **Escopo = CNC + Super Conta.** Super Conta é produto CNC no banco (Débito
  em Conta Portabilidade BMG); o filtro "Prst CNC" do BI já o inclui e o IPV
  do banco (40,3% em 10/2026) conta os dois. Na nossa base o Super Conta está
  em `categoria_codigo = SUPER_CONTA` — não filtrar. Cruzamento de 10/2026:
  632 CNC + 80 Super Conta + 1 Antecipação casam com `num_proposta`; as 237
  ADEs que não casam têm Qtd Contrato/Elegível/Seguro = 0 (sem efeito no IPV).
- **Período = mês de PAGAMENTO** (não de digitação): todas as ADEs que
  casam estão "PAGO AO CLIENTE" no mês do arquivo. O arquivo corta no
  pagamento de D-1/D-2 da extração.
- **IPV = Σ Qtd Seguro / Σ Qtd Elegível**, em qualquer nível. É a conta do
  BI (rodapé de 10/2026: 93 / 231 = 40,26%). No arquivo de 10/2026 só a
  apólice "Aprovado" vem com seguro 1; "Aguardando Envio de Arrecadação" é
  elegível com seguro 0 — segue o arquivo, sem reinterpretar o status.
  Sem elegível no recorte o IPV é indefinido ("—"), nunca 0%.
- **Atribuição** loja/consultor vem do próprio arquivo (cod_bmg do prefixo
  de `Franquia` + sucessora; consultor por nome + loja), mesmo critério da
  Liga. Região = a atual da loja.
- **Meta configurável por período** em `prestamista_cnc_meta` (editável por
  SQL, sem deploy): `meta_ipv` (80% desde 10/2026) e `faixa_alerta` (60%).
  Semáforo: 🟢 ≥ meta · 🟡 ≥ alerta · 🔴 abaixo (limites inclusivos).
  Período sem meta herda a do anterior mais recente
  (`obter_meta_prestamista_cnc`); antes do primeiro cadastro não há meta e o
  card mostra o IPV sem semáforo.
- **Visão por perfil** (recorte = `_filtro_rls_reconquista`):
  admin/gestor → global, abas Por região / Por loja / Por consultor
  (região + loja + consultor, preservando a atribuição por unidade); gerente comercial →
  própria região, Por loja / Por consultor; supervisor → própria loja, Por
  consultor; consultor → só o próprio IPV (sem tabela).
- **Estados:** arquivo do mês não importado → aviso; falha de leitura →
  erro explícito (nunca IPV 0); escopo vazio num mês importado → "sem
  propostas no seu escopo".
- **Situação por proposta:** "⚠️ Elegível sem seguro" (elegível 1, seguro 0,
  Status Apólice vazio — a pendência acionável), "⏳ Elegível" (elegível 1,
  seguro 0, Status Apólice preenchido — o seguro já foi digitado, ex.
  "Aguardando Envio de Arrecadação"; não é pendência, mas segue fora do
  numerador do IPV, como no BI), "✅ Com seguro", "Não elegível". ADE fora
  do arquivo fica em branco (sem informação do banco, não "não elegível").
- **Analíticos › Prestamista:** métricas do escopo inteiro (IPV, elegíveis,
  com seguro, seguro digitado, elegíveis sem seguro); "Propostas por
  situação" com uma linha de filtros (Loja, Consultor, Nº ADE) que vale para
  todas as abas — a contagem de cada aba acompanha o filtro — e uma aba por
  situação na ordem de ação (⚠️ sem seguro → ⏳ Elegível → ✅ Com seguro →
  Não elegível; loja/consultor do arquivo + produto/valor/data do contrato
  pago; exportação por aba); IPV por nível conforme o perfil; e o arquivo
  inteiro com filtro de situação.
- **Analíticos › Propostas Pagas:** coluna "Prestamista" casando o Nº ADE
  (texto) com a Adesão (inteiro) e filtro "só elegíveis sem seguro".
- **Resumo Executivo:** pill nas Ações Prioritárias com o IPV, a meta e as
  pendências, colorida pelo semáforo; some sem arquivo importado.
- Código: `kpis/prestamista.py` (regra), `loaders.carregar_prestamista_cnc`
  (carga + RLS), `ui/kpi_cards_reforma.render_cards_prestamista` (card),
  `tabs/analiticos._render_prestamista` (sub-aba),
  `ui/resumo_executivo._pill_prestamista` (resumo).

## Reconquista (v2)

Campanha de retenção. A fonte de cada indicador **depende da apuração**:
o export original foi sendo substituído por arquivos do banco, um
indicador por vez. Nenhum indicador mistura fontes no mesmo mês.

| Apuração | Efetivadas | Promessas | Lista de trabalho |
|---|---|---|---|
| ≤ 08/2026 | Export, status `EFETIVADA`, defasagem de 1 mês | Export, status `PROMESSA`, defasagem de 1 mês | Export |
| 09/2026 | [Liga](#liga--apuração-oficial-a-partir-de-092026) | [Promessa Diária](#promessa-diária--promessas-a-partir-de-092026-v3) | Export (Por Loja / Detalhamento) |
| 10/2026 | Liga | Promessa Diária (mês de `dt_promessa`) | [Carteira Elegível](#carteira-elegível--lista-de-trabalho-a-partir-de-102026) |
| ≥ 11/2026 | [Extrator de Reconquistas](#extrator-de-reconquistas--efetivadas-a-partir-de-112026) (a liga vira métrica própria) | Promessa Diária [pela maciça M+1](#período-pela-maciça-a-partir-de-112026) | Carteira Elegível |

Fora dessa tabela, só analítico, sem entrar em KPI nem acelerador:
[Fim de relacionamento — Liga](#fim-de-relacionamento--liga-analítico-migration-143),
disponível em qualquer período importado.

**Export** (`reconquista_YYYYMM.xlsx`): **1 linha por cliente**
(`co_adesao`), já classificado em `status`. Tabela `reconquista`
(truncada e realimentada a cada carga via RPC `fn_importar_reconquista`);
leitura pela view `v_reconquista`. Loader: `carregar_reconquista(mes, ano)`.
**Deixou de ser importado em 10/2026**, mas a tabela e o loader continuam:
os meses ≤ 08/2026 ainda saem dele. As regras próprias do export estão em
[Regras do export (apurações até 08/2026)](#regras-do-export-apurações-até-082026).

### Extrator de Reconquistas — Efetivadas a partir de 11/2026

**Decisão de 08/12/2026.** A partir da apuração de **11/2026** as
**Efetivadas** (card e acelerador) são os clientes **ELEGÍVEIS** do
*Extrator de Reconquistas* do banco. A liga continua sendo importada,
como **métrica própria**: linha "Liga Help: N contabilizadas" no card
e sub-aba *Liga*. As duas não se somam. 09–10/2026 seguem pela liga.

| | |
|---|---|
| Vigência | `_EXTRATOR_INICIO = (2026, 11)` em `kpis/reconquista.py`; teste: `extrator_vigente(mes, ano)` |
| Granularidade | 1 linha por cliente reconquistado (`co_adesao` = ADE), **por período**. ADE única por período |
| Período | "Mês da reconquista" do arquivo (AAAAMM da maciça em que a reconquista caiu): 202611 = Maciça 05/10 a 04/11 = apuração 11/2026. **Sem defasagem** |
| Import (angry-man ≥ 1.7.0) | Card "Reconquista — Extrator de Reconquistas", **com período obrigatório** e **dois arquivos**: o extrator e o Extrator Geral do mesmo mês |
| Tabela / view / RPC | `reconquista_extrator` / `v_reconquista_extrator` / `fn_importar_reconquista_extrator(p_periodo_id, p_rows)` (migration 162; Edge Function `reconquista-rpc` v15) |
| Helpers | `extrator_vigente`, `totais_extrator`, `efetivadas_por_consultor_extrator`, `reconquistas_por_loja` (`kpis/reconquista.py`) |

**Regra de contagem:** Efetivadas = linhas com `elegivel = true` no
período. A linha NÃO ELEGÍVEL fica guardada e aparece no analítico, fora
da conta. **Nível de atribuição** (N1 a N4) é **só informativo**: não muda
a conta nem a atribuição (decisão do usuário).

**Chave = ADE, nunca a matrícula (LGPD).** O extrator só traz a
`Matrícula`. O importador traduz matrícula → ADE **em memória** com o
Extrator Geral do mesmo mês (`nu_matricula` + `co_adesao`) e envia só a
ADE. A RPC recusa qualquer chave fora da lista fechada, inclusive
`nu_matricula`. Matrícula sem ADE no Geral, com mais de uma ADE, ou duas
matrículas na mesma ADE **recusam o arquivo inteiro**: reconquista sem
ADE ficaria fora da conta. Hash da matrícula foi considerado e
descartado quando o Geral se mostrou suficiente (261/261 em 11/2026).

**Atribuição:** loja pelo `cod_bmg` (prefixo da coluna `Loja`) com
sucessora; consultor pelo nome **igual sem diferença de caixa** + loja
(critério da 143, não `ILIKE`). Se a resolução falha, a view usa o texto
do arquivo (`consultor_identificado = false`).

**Acelerador:** a parcela de Reconquista passa a ser
`efetivadas_por_consultor_extrator` (supervisor tratado por
`montar_acelerador_por_consultor`, como antes). Liga ausente **não**
bloqueia mais o acelerador; extrator ausente bloqueia.

**Extrator ausente ou com erro não vira número.**
`totais["extrator_status"]`:

| Valor | Quando |
|---|---|
| `EXTRATOR_FORA` | Apuração anterior a 11/2026; vale a liga |
| `EXTRATOR_OK` | Período importado |
| `EXTRATOR_NAO_IMPORTADA` | Período sem nenhuma linha, decidido **antes do RLS** |
| `EXTRATOR_ERRO` | Falha ao ler a view |

Nos dois últimos o card mostra "—" e um aviso, sem faixa nem quebra do
acelerador. **A liga não entra no lugar.** Período importado que o RLS
esvazia é `EXTRATOR_OK` com 0.

`totais["liga_efetivadas"]` (só ≥ 11/2026): contagem `qtde = 1` da liga
com `LIGA_OK`, senão `None` (a linha do card diz "não importada" ou
"indisponível").

**Sub-aba "Reconquistas"** (≥ 11/2026, primeira e padrão): métricas
(elegíveis, não elegíveis, sem consultor identificado), quebra por loja,
detalhe com filtros Elegibilidade (abre em *Elegíveis*), Loja, Consultor
e Nível de atribuição, e CSV.

**Badges** "Efetivada" (Promessa Diária) e "Efetivado" (Carteira) **seguem
pela liga** (decisão do usuário).

**Primeiro arquivo (11/2026, cruzado em 08/12/2026):**
- 261 linhas, 260 elegíveis; 44 lojas, 96 consultores; "Mês da
  reconquista" 202611 em todas. Janela da promessa: 257 na maciça
  202611, 3 na 202612, 1 na 202610.
- Liga de 11/2026: 190 contabilizadas, 188 delas no extrator; **43** das
  261 estão na liga com `qtde = 0`; 27 não aparecem em nenhuma fonte.
- **6** das 261 já tinham sido contadas na liga de **09/2026**. Cada mês
  segue a sua fonte: contam nos dois meses, **sem sinalização**
  (decisão do usuário: a liga tem a métrica dela).
- 157 vêm de promessas do período 10/2026 e 13 do 11/2026 (as 13 com
  `status_cliente_atual = RECONQUISTA` na Promessa Diária).

### Liga — apuração oficial a partir de 09/2026

**Decisão de 02/10/2026.** A partir da apuração de **09/2026**, as
**Efetivadas** do dashboard são a contagem que o **banco** contabiliza, ou
seja, o arquivo da *liga* (`Reconquista_<Mês>_Liga.xlsx`, aba `Export`).
Elas não saem mais do status `EFETIVADA` do export.

| | Export `reconquista_YYYYMM.xlsx` | Liga `Reconquista_<Mês>_Liga.xlsx` |
|---|---|---|
| Papel | **Analítico**: clientes indicados pelo banco, elegíveis ou não | **Apuração**: Efetivadas do card e do acelerador |
| Granularidade | 1 linha por cliente; foto única | 1 linha por proposta, **por período** |
| Import (angry-man) | Card "Reconquista MG CRED", apaga e regrava tudo | Card "Reconquista — Liga", **com período obrigatório** |
| Tabela / view | `reconquista` / `v_reconquista` | `reconquista_liga` / `v_reconquista_liga` (migration 127) |
| RPC | `fn_importar_reconquista(p_rows)` | `fn_importar_reconquista_liga(p_periodo_id, p_rows)`: apaga e regrava **só o período** |

**Regra de contagem:** Efetivadas = linhas da liga com `qtde = 1`
(`Qtde Reconquista Relacionamento`) no **período selecionado**.
- **Não há defasagem.** Setembro selecionado = liga importada como Setembro.
- Linhas com `qtde = 0` ficam guardadas e aparecem no analítico "Liga",
  mas ficam fora da conta.
- Helpers: `liga_vigente`, `totais_liga` e `efetivadas_por_consultor_liga`
  em `kpis/reconquista.py`.

**A liga não se cruza com o export.** No primeiro arquivo (09/2026):
- 36 das 118 contabilizadas **não existem** no export;
- as 82 que existem têm `dt_fim_relacionamento` entre 03 e 08/2026, porque
  o banco conta pelo mês da reconquista (maciça), não pelo fim de
  relacionamento;
- 54 EFETIVADA do export vieram com `qtde = 0`.

Por isso nenhum indicador mistura as duas fontes.

**Atribuição:** loja e consultor vêm das colunas `Franquia` e `Consultor`
**da própria liga**, resolvidos como no export: loja pelo `cod_bmg` com
sucessora, consultor pelo nome completo + loja. Se a resolução falha, a
view usa o texto do arquivo.

**Card principal com liga**
- Efetivadas aparece só como **quantidade**. Saem o % de conversão e a
  faixa sobre o prêmio CNC: a liga não traz a base total, e o prêmio já é
  decidido pelo acelerador.
- O **Acelerador combinado** passa a somar Efetivadas da liga e Cobrança
  Consignável. As duas parcelas agora são do **mesmo mês**, e a assimetria
  de janela descrita no acelerador vale só até 08/2026.
- **Promessas** (só apurações **anteriores a 09/2026**) continua vindo do
  export (`dt_fim` em M-1), mas sem a linha "Se efetivadas", porque as
  duas parcelas teriam fontes diferentes. A partir de 09/2026 as Promessas
  saem da Promessa Diária: ver
  [Promessa Diária — Promessas a partir de 09/2026 (V3)](#promessa-diária--promessas-a-partir-de-092026-v3).

**Liga ausente ou com erro de leitura não vira número.**
`totais["liga_status"]` assume um destes valores:

| Valor | Quando |
|---|---|
| `LIGA_FORA` | Apuração anterior a 09/2026; vale a regra antiga |
| `LIGA_OK` | Liga do período importada |
| `LIGA_NAO_IMPORTADA` | Período sem nenhuma linha na liga, antes do RLS |
| `LIGA_ERRO` | Falha ao ler a view |

Nos dois últimos casos:
- o card mostra "—" e um aviso;
- a quebra por consultor e a `faixa_agregada` **não são calculadas**,
  porque sairiam com Efetivadas = 0;
- **não há volta para a regra antiga**.

Liga importada que o RLS esvazia (consultor sem nenhuma proposta) é
`LIGA_OK` com 0, um zero legítimo.

**Antes de 09/2026** nada muda: Efetivadas, conversão e faixa continuam
saindo do export, com a defasagem descrita abaixo.

### Promessa Diária — Promessas a partir de 09/2026 (V3)

**Decisão de 16/10/2026.** A partir da apuração de **09/2026**, as
**Promessas** do card saem do arquivo **Promessa Diária** do banco
(`Promessa_diaria.xlsx`, aba `Export`), e não mais do status `PROMESSA`
do export. Efetivadas continuam da liga, sem mudança. Antes de 09/2026 o
legado do export fica intocado (Promessas por `dt_fim` em M-1, com
variação vs mês anterior).

| | Promessa Diária |
|---|---|
| Vigência | `_PROMESSA_V3_INICIO = (2026, 9)` em `kpis/reconquista.py`. Constante **própria**: hoje coincide com `_LIGA_INICIO`, mas é outra regra |
| Granularidade | 1 linha por proposta (`co_adesao` = ADE), **por período**. ADE única por período |
| Período | 09–10/2026: **mês de `dt_promessa`, sem defasagem**. A partir de 11/2026: **a maciça vigente**, período M = maciça M+1 (ver [Período pela maciça](#período-pela-maciça-a-partir-de-112026)) |
| Import (angry-man) | Card "Reconquista — Promessa Diária" (key `reconquista_promessa`), **com período obrigatório** |
| Tabela / view | `reconquista_promessa` / `v_reconquista_promessa` (migration 137; colunas da maciça na 157) |
| RPC | `fn_importar_reconquista_promessa(p_periodo_id, p_rows)`: apaga e regrava **só o período**, set-based |
| Helpers | `promessa_v3_vigente`, `promessa_por_macica`, `macica_do_periodo`, `totais_promessa`, `marcar_efetivada`, `promessas_por_loja`, `promessas_por_consultor` (`kpis/reconquista.py`) |

**Regra de contagem:** Promessas = linhas com `elegivel = true` no
período.
- `PROMESSA` e `FDR E PROMESSA` contam as duas (FDR = Fim De
  Relacionamento).
- É **fluxo**: todas as promessas feitas no mês, **inclusive as que depois
  efetivaram**.
- `retorno_inss` **não filtra** a contagem. Só alimenta o insight do card.
- `elegivel` é derivado **na RPC**:
  `translate(upper(trim(flag)), 'ÍÃ', 'IA')` = `ELEGIVEL` → true,
  = `NAO ELEGIVEL` → false. O texto bruto fica em `flag_elegibilidade`.

**Import (angry-man + RPC):**
- O arquivo cobre **vários meses**. Em 09–10/2026 o importador enviava só
  as linhas com `dt_promessa` no mês do período escolhido e reportava as
  demais como `descartadas`. A partir de 11/2026 o recorte é a maciça
  M+1 (ver [Período pela maciça](#período-pela-maciça-a-partir-de-112026)).
- Linha sem `co_adesao` é ignorada: linha vazia e o rodapé
  "Filtros aplicados: ..." (que vem na coluna `nu_matricula`).
- **ADE duplicada no período bloqueia o import inteiro**: lista as ADEs e
  nada é gravado. Não há `ON CONFLICT DO NOTHING`, porque "ficar a
  primeira" esconderia um arquivo inconsistente.
- **Flag vazia ou desconhecida rejeita a linha** (importador) e recusa o
  lote (RPC). É o **oposto** do export, onde NULL = ELEGIVEL: aqui a flag
  é a conta, então ausência é erro, não default.
- A RPC recusa, **antes do DELETE**: período inexistente, lote vazio
  (apagaria o período em silêncio), chave fora da lista fechada do
  payload, ADE duplicada, `dt_promessa` fora do mês do período e flag
  desconhecida. Recusa = lote inteiro abortado; o que estava gravado fica.

#### Período pela maciça (a partir de 11/2026)

**Decisão de 07/12/2026.** A partir do período **11/2026** as Promessas
deixam de ser contadas pelo mês de `dt_promessa` e passam a ser
contadas pela **maciça vigente**. A vigência foi decidida primeiro em
12/2026 e antecipada no mesmo dia para 11/2026: as promessas da maciça
202612 (janela 05/11 a 02/12), inclusive as datadas em 01–02/12,
pertencem a novembro (confirmação do usuário).

| | |
|---|---|
| Vigência | `_PROMESSA_MACICA_INICIO = (2026, 11)` em `kpis/reconquista.py`, constante **própria** (separada de `_PROMESSA_V3_INICIO`); teste: `promessa_por_macica(mes, ano)` |
| Regra fixa | Período M mede a maciça **do mês seguinte** (`macica_do_periodo`): 11/2026 → `202612`; 12/2026 → `202701`; 01/2027 → `202702`; 12/2027 → `202801` |
| Import | O importador (angry-man) e a RPC (migration 157) gravam no período M **só** as linhas da maciça M+1. A migration 158 move o corte da RPC para `2026-11-01` |
| Colunas novas na view (no fim) | `macica` (int `AAAAMM`, NULL nas linhas antigas), `janela_macica` (texto bruto, ex. "Maciça 202701 \| 03/12 a 05/01"), `dt_ultima_promessa` (date) |
| Contagem | **Inalterada**: linhas `elegivel = true` do período (fluxo) |
| 09–10/2026 | Ficam **como importados** (pela data). **Não** foram recalculados |

**Duas datas no detalhe:** "Data Promessa" é a `dt_promessa` do BI;
"Última Promessa" é `dt_ultima_promessa`, que é a data que define a
janela da maciça. As duas podem cair em meses diferentes do período
(a janela de 202701 vai de 03/12 a 05/01).

**Dado da regra antiga não vira número.** Num período por maciça,
`carregar_reconquista` olha o frame **global, antes do RLS**: se a view
não tem a coluna `macica`, ou qualquer linha tem `macica` nula (ou não
numérica) ou diferente de `macica_do_periodo`, o status é
`PROMESSA_REIMPORTAR`, com o mesmo tratamento de
`PROMESSA_NAO_IMPORTADA` (chaves `None`, nenhuma quebra, aviso). Basta
uma linha: contar um período misturado seria número com cara de certo.
Decidido antes do RLS para que um recorte não esconda as linhas antigas.

**Rótulos para a UI** (`totais`):
- `promessa_macica`: `macica_do_periodo` (int) em **qualquer** estado de
  um período por maciça (inclusive `REIMPORTAR`, `NAO_IMPORTADA` e
  `ERRO`, para o aviso dizer qual maciça falta); `None` antes de 11/2026.
- `promessa_janela`: texto de `janela_macica` só em `PROMESSA_OK` por
  maciça; senão `None`. Vem do frame global (é da maciça, não do
  escopo). Mais de um valor distinto: usa o mais frequente e loga
  warning.

**Dado real de 07/12/2026** (banco × arquivo do BI):
- 12/2026 tinha **66** linhas gravadas pela regra antiga (sem maciça);
  pela maciça 202701 seriam **25**.
- 11/2026 tem **376** linhas gravadas pela data; a maciça 202612 tem
  **391**; **346** estão nos dois. **Entram 45**: 41 datadas em 01–02/12
  (hoje gravadas em dezembro) e 4 de novembro. **Saem 30**: 26 datadas
  de 01 a 04/11 (maciça 202611, que pela regra seria outubro; outubro
  segue pela data e **não** as recebe) e 4 que não constam mais no
  arquivo do BI. Perda aceita pelo usuário.
- Até a reimportação, 11/2026 e 12/2026 ficam em `PROMESSA_REIMPORTAR`
  (esperado: hoje não têm a coluna `macica` preenchida).

Badge "Efetivada", quebras e o badge "Prometido" da Carteira continuam
comparando por **período** (`ano`, `mes`), nunca pelo mês de
`dt_promessa` (o "Prometido" ganhou a exceção de M-1, ver
[Carteira Elegível](#carteira-elegível--lista-de-trabalho-a-partir-de-102026)). Progress: `2026-12-07-promessa-por-macica.md`.

**Atribuição:** igual à liga. Loja pelo `cod_bmg` (prefixo de
`no_franquia`) com sucessora; consultor pelo nome completo + loja. Se a
resolução falha, a view usa o texto do arquivo.

**Supervisor:** o critério é o **cadastro**
(`carregar_supervisores(mes, ano)` + `excluir_supervisores`), **não** a
coluna `supervisor` do arquivo (guardada só como informativo).
- Promessa em nome de supervisor fica **fora da visão por consultor**
  (`promessas_por_consultor`), mas é **contada e listada na loja**
  (`promessas_por_loja`, card, detalhe).
- Sem o cadastro, a quebra por consultor **não é montada** (`None`, aviso
  na tela): incluir supervisor seria número com cara de certo.
- Caso real: **ERICA CRISTINA MARINS DA SILVA ROSA** aparece como
  supervisora no arquivo, mas não no cadastro. Conta como consultora. Dos
  supervisores do arquivo, 9 de 10 estão no cadastro (set e out).
  Investigado em 16/10/2026: as duas **trocaram de loja em 01/09/2026**
  (ERICA CARREFOUR → HELP ALCANTARA; MARIANA DE OLIVEIRA RODRIGUES HELP
  ALCANTARA → CARREFOUR) e o ledger não registrou — correção datada na
  migration 139 (`fn_aplicar_mudanca_supervisor`, REMANEJAMENTO, origem
  MANUAL). O nome oficial continua **sem "ROSA"** (decisão de 18/08/2026,
  migration 081): o arquivo da Promessa Diária usa "ROSA", então a
  promessa dela fica "sem consultor identificado" e vai para a
  supervisora vigente de HELP ALCANTARA — ela mesma, após a 139.

**Lead sem consultor identificado vai para o supervisor da loja**
(decisão de 16/10/2026):
- "Não identificado" = a RPC não resolveu `consultor_id` (nome do arquivo
  não casa com nenhum consultor cadastrado **na loja da promessa**). A
  view expõe `consultor_identificado` (migration 138).
- O lead **pertence à loja do arquivo**, inclusive quando o nome é de
  alguém que hoje está em outra loja (ex.: supervisora que foi consultora
  na loja anterior). A classificação acontece **antes** da exclusão de
  supervisor.
- Na quebra por consultor esses leads viram uma linha do **supervisor
  vigente da loja no cadastro** (competência), rotulada
  "`<SUPERVISOR> · sem consultor identificado`", só com esses leads —
  única exceção à regra de supervisor fora das visões por pessoa. As
  promessas do próprio supervisor (identificado) continuam fora.
- Loja com mais de um supervisor vigente junta os nomes (`A / B`); loja
  sem supervisor vigente vira "`Sem supervisor vigente · <LOJA>`". O lead
  nunca some.
- View sem a coluna (antes da 138): a quebra por consultor fica
  indisponível (`None`, aviso), em vez de jogar o lead no nome do arquivo.

**Badge "Efetivada MM/AAAA"** (`marcar_efetivada`):
- Efetivada = ADE presente na liga com `qtde = 1` num período **maior ou
  igual** ao mês da promessa. `efetivada_ref` é o primeiro desses
  períodos.
- **Fonte única = liga.** O status `EFETIVADA` do export não é usado.
- A liga do badge é **global, antes do RLS** (`_liga_desde`), e cobre os
  períodos do mês da promessa até o mês corrente. Motivo: a liga pode
  atribuir a efetivação a **outra loja**; cruzar com a liga já recortada
  geraria falso "não efetivada". O cruzamento só expõe um booleano e o
  mês, nada da linha da liga.
- **Falha ao ler a liga ⇒ badge "indisponível"** (NA), nunca "não
  efetivada". `totais["promessas_efetivadas"]` fica `None` e o filtro
  "Efetivada" do analítico é desabilitado.
- Chave: `totais["promessas_efetivadas"]`. **Não confundir** com
  `totais["efetivadas"]`, que é a contagem da liga do card de Efetivadas e
  do acelerador.

**Promessa Diária ausente ou com erro não vira número.**
`totais["promessa_status"]`:

| Valor | Quando |
|---|---|
| `PROMESSA_FORA` | Apuração anterior a 09/2026; vale o export |
| `PROMESSA_OK` | Período importado |
| `PROMESSA_NAO_IMPORTADA` | Período sem nenhuma linha, decidido **antes do RLS** |
| `PROMESSA_ERRO` | Falha ao ler a view |
| `PROMESSA_REIMPORTAR` | Período ≥ 11/2026 (por maciça) com dado da regra antiga: view sem `macica`, ou linha com `macica` nula ou diferente de M+1. Decidido **antes do RLS** |

Nos três últimos casos o card mostra "—" e um aviso, as chaves de
promessa em `totais` ficam `None` e nenhuma quebra é calculada. **Nunca
0, nunca o número do export.** Período importado que o RLS esvazia é
`PROMESSA_OK` com 0, um zero legítimo.

**Card Promessas (V3):** valor = elegíveis do mês, **sem comparação com o
mês anterior** (`totais["promessas_anterior"]` só existe fora da V3).
Subtexto com insights do próprio dado:
- "Retorno INSS: X% aceito · N pendentes · N não aceitos" (% sobre as
  elegíveis; pendente = `retorno_inss` vazio; rótulo fora de `REGISTRO
  ACEITO`/`NÃO ACEITO` aparece como "outros", não some);
- "N já efetivadas (liga)" ou "Efetivação indisponível";
- "+N não elegíveis fora da conta".

**Sub-aba "Promessa Diária"** do analítico (entre Liga e Por Loja; só
aparece com a V3 vigente):
- métricas do escopo (os mesmos números do card);
- detalhe: ADE, Data Promessa (a partir de 11/2026 também Última
  Promessa; ver [Período pela maciça](#período-pela-maciça-a-partir-de-112026)),
  Data Retorno, Retorno INSS, Elegibilidade,
  Situação mês anterior, Situação atual, Loja, Supervisor, Consultor e
  Efetivada;
- filtros do detalhe: Loja, Consultor, Situação, Retorno INSS,
  Elegibilidade (abre em *Elegíveis*) e Efetivada;
- quebras Por Loja e Por Consultor sobre **todas** as elegíveis do escopo,
  sem os filtros do detalhe;
- CSV do detalhe e de cada quebra.

**Continua do export neste ciclo:** o bloco "Clientes na esteira"
(`_render_previa_reconquista`) e a coluna Promessas da sub-aba Por Loja.
Follow-up: rotular os dois como "(export)". *Atualização de 16/10/2026:*
a partir de 10/2026 os dois saem (ver
[Carteira Elegível](#carteira-elegível--lista-de-trabalho-a-partir-de-102026)).
O rótulo "(export)" só faria sentido em 09/2026.

> **LGPD:** não são armazenados, enviados nem exibidos: `nu_matricula`,
> `no_franqueado` e a cadeia de gerência (`no_gerente_executivo`,
> `no_gerente_regional`, `no_gerente_canal_proprio`, `no_gerente_loja`,
> `no_coordenador_loja`). A RPC recusa chave fora da lista fechada, então
> um importador que vaze `nu_matricula` falha alto.

**Primeiro arquivo (lido em 16/10/2026, antes do primeiro import):**

| Período | Linhas | Elegíveis | Não elegíveis | Retorno entre as elegíveis | FDR E PROMESSA |
|---|---|---|---|---|---|
| 09/2026 | 161 | 153 | 8 | 151 aceitos, 2 não aceitos | 77 |
| 10/2026 (até 15/10) | 55 | 42 | 13 | 10 aceitos, 32 pendentes | 0 |

- 50 das 216 ADEs **não existem** no export.
- **0** cruzam com a liga de 09/2026 (esperado: a liga só tem 09/2026).
- O dashboard antigo mostrava **49** Promessas em setembro e **86** em
  outubro, pelo export. A diferença é a mudança de fonte, não erro.

### Carteira Elegível — lista de trabalho a partir de 10/2026

**Decisão de 16/10/2026.** O export antigo (`reconquista_YYYYMM.xlsx`,
tabela `reconquista`) **deixa de ser importado**. A lista de clientes a
trabalhar passa a ser o **Extrator de Elegíveis** do banco
(`Extrator_elegiveis.xlsx`, aba `Export`). É **só analítico**: não entra
em card, apuração nem acelerador.

| | |
|---|---|
| Granularidade | **Foto** mensal, 1 linha por cliente (`co_adesao` = ADE, única) |
| Período | `anomes_referencia` do arquivo; primeiro arquivo = **10/2026** |
| Import (angry-man) | Card "Reconquista — Carteira Elegível", **com período obrigatório**; reimportar substitui só o mês |
| Tabela / view / RPC | `reconquista_elegivel` / `v_reconquista_elegivel` / `fn_importar_reconquista_elegivel(p_periodo_id, p_rows)` (migration 140) |
| Loader | `carregar_carteira_elegivel(mes, ano)` — **próprio**, chamado só pela sub-aba (o card não paga o fetch) |
| Helpers | `carteira_elegivel_vigente`, `marcar_trabalhado`, `ordenar_carteira`, `totais_carteira`, `carteira_por_loja`, `carteira_por_consultor`, `carteira_por_dimensao` em `kpis/reconquista.py` |

**Import — o arquivo inteiro é recusado** (nada gravado) quando:
- alguma linha tem `anomes_referencia` ausente ou diferente do período
  escolhido;
- há ADE repetida;
- há linha sem ADE (ou ADE não numérica) que **não** seja o rodapé do BI.
  Rodapé = até 3 linhas sem ADE com o primeiro campo "Total", vazio ou
  "Filtros aplicados: ..." e o resto vazio. A soma de `saldo_carteira` é
  conferida contra o "Total" (só aviso).

Flag de elegibilidade ou de atuação desconhecida **rejeita a linha**
(reportada; o resto segue), como na Promessa Diária.

**Prioridade:** `flag_atuacao` → `baixa_prioridade` (BAIXA PRIORIDADE =
true, PRIORIDADE = false). No primeiro arquivo, baixa prioridade equivale
a ter `de_motivo_impedido_operar` (311 de 311). Baixa prioridade **conta
como elegível**, mas o detalhe a mostra **depois** de todas as
prioritárias (ordem: prioridade → maior saldo → ADE).

**Saldo da carteira omitido no dashboard** (decisão do usuário,
16/10/2026). Nenhum card, coluna ou CSV da sub-aba mostra o
`saldo_carteira`. O valor continua no banco e no loader (`totais_carteira`
e as quebras ainda o calculam) e segue **só como critério de ordem**
dentro de cada faixa de prioridade. Ele também é conferido no import
contra o "Total" do BI. Reexibir é decisão do usuário: basta tirar o
`drop` em `_tabela_quebra_carteira` / `_tabela_dimensao_carteira` e
devolver a métrica e a coluna em `_render_reconquista_carteira`.

**Badges "Prometido" / "Efetivado"** (a foto não muda até o próximo
import):
- Prometido = ADE em **qualquer** linha da Promessa Diária (elegível ou
  não) num período ≥ o da carteira, **ou** numa linha do período **M-1**
  cujo `status_cliente_atual` ainda é `PROMESSA` ou `FDR E PROMESSA`
  (comparado sem acento/caixa; decisão de 07/12/2026). Se o status
  virou `RECONQUISTA` ou outro valor, M-1 não marca; M-2 e anteriores
  nunca. `prometido_ref` = o período **mais antigo** que casou (M-1
  quando casa em M-1 e em ≥ M), coerente com o "primeiro período" do
  `efetivada_ref`. Regra em
  `kpis/reconquista.py::_marcar_prometido`; leitura em
  `loaders._promessa_desde` (de M-1 até o mês corrente, `status` só em
  M-1). M-1 não importado só não marca; M-1 ilegível (ou sem a coluna
  de status) deixa o badge "indisponível";
- Efetivado = ADE na liga com `qtde = 1` num período ≥ o da carteira.

As duas fontes são lidas **globais** (antes do RLS). Uma fonte ilegível
deixa o badge "indisponível", nunca "não trabalhado".

**Quebra Por Consultor — nenhum lead some.** Vão para a linha
"`<SUPERVISOR VIGENTE DA LOJA> · a distribuir`" (`SUFIXO_A_DISTRIBUIR`):
- a carteira com consultor **não identificado** na loja;
- a carteira em nome de **supervisor** do cadastro (match por
  `normalizar_nome`).

Isso é **diferente** da Promessa Diária, que exclui o supervisor: aqui é
lista de trabalho, e o supervisor distribui (decisão do usuário). Loja
sem supervisor vigente vira "Sem supervisor vigente · <LOJA>". A loja é
sempre a do arquivo, mesmo quando o consultor está cadastrado em outra
(carteira herdada da loja anterior).

**Link da jornada** (`link_reconquista`): guardado e exibido como link
"Abrir" (decisão do usuário). É uma URL pública da jornada do cliente; só
`https://` vira link.

**Saída do export (a partir de 10/2026):**
- as sub-abas **Por Loja** e **Detalhamento** saem e entra **Carteira
  Elegível**;
- o bloco **"Clientes na esteira"** sai do card;
- os meses anteriores seguem com tudo como estava.

A tabela `reconquista`, o fetch do export em `carregar_reconquista` e as
funções de render **continuam**: os meses ≤ 08/2026 ainda leem
Efetivadas, Conversão e o acelerador dela. O card "Reconquista MG CRED"
do angry-man fica sem uso; removê-lo é decisão do usuário.

> **LGPD:** mesma lista fechada da Promessa Diária. `nu_matricula` é lida
> pelo importador **só** nas linhas sem ADE, para reconhecer o rodapé, e
> nunca é enviada.

**Operação (import mensal, log esperado, mensagens de recusa,
conferência SQL):** `angry-man/docs/importacao.md` § *Reconquista —
rotina mensal de importação*. Exige angry-man **≥ 1.4.8** e a Edge
Function `reconquista-rpc` **≥ v13** (modo web).

**Primeiro arquivo (lido em 16/10/2026, antes do import):**
- 2.926 clientes, 2.615 de prioridade e 311 de baixa prioridade;
- saldo de R$ 12,98 mi; 310 com FDR anterior;
- 50 lojas, todas resolvidas por `cod_bmg`;
- 137 sem consultor identificado (86 nomes inexistentes no cadastro, 51
  cadastrados em outra loja);
- 152 em nome de supervisor;
- 1.679 ADEs estão no export antigo; 355 delas ele marcava `NAO ELEGIVEL`
  (foto mais antiga);
- **0** cruzam com a Promessa Diária ou a liga: o extrator já tira quem
  prometeu ou efetivou.

### Fim de relacionamento — Liga (analítico, migration 143)

**Decisão de 21/10/2026.** Foto mensal do banco com os clientes que
encerraram o relacionamento nos últimos 90 dias (aba `Export` do
analítico de Fim de relacionamento da liga). É **só analítico**: não
altera card, KPI, conversão nem acelerador. `qtde = 1` aqui **não** é
Reconquista efetivada.

| | |
|---|---|
| Granularidade | **Foto** por competência, 1 linha por ADE (`co_adesao` única no período), inclusive `qtde = 0` |
| Período | A **competência da visão do banco**, escolhida no import. **Não** é o mês de `data_fim_relacionamento` nem de `data_contrato` (primeira carga: 10/2026, com saídas de 08 a 10/2026) |
| Import (angry-man) | Card "Fim de relacionamento — Liga", **com período obrigatório**; reimportar substitui só a competência |
| Tabela / view / RPC | `fim_relacionamento_liga` / `v_fim_relacionamento_liga` / `fn_importar_fim_relacionamento_liga(p_periodo_id, p_rows)` (migration 143) |
| Loader | `carregar_fim_relacionamento_liga(mes, ano)` — **próprio**, chamado só ao abrir a sub-aba |

**Regra de contagem:** Contabilizadas = linhas com `qtde = 1`
(`Qt Fim Relacionamento`); as de `qtde = 0` ficam guardadas e aparecem no
detalhe como "Não contabilizadas".

**A foto não é recortada de novo.** O recorte de 90 dias é do banco; nem
o importador nem o dashboard refiltram pela data do computador, e saídas
de meses anteriores à competência continuam no detalhe.

**Import — o arquivo inteiro é recusado** (nada gravado) quando há ADE
inválida ou repetida (inclusive linhas idênticas: nenhuma "primeira" é
escolhida em silêncio), `qtde` fora de 0/1, data ausente ou impossível,
lote vazio, rodapé malformado ou divergência do "Total" do BI. Se o mês
de `Flg Max Date` do rodapé for reconhecível, precisa bater com o
período escolhido.

**Atribuição:** igual à liga. Loja pelo `cod_bmg` com sucessora;
consultor pelo nome **exato sem diferença de caixa** + loja (não `ILIKE`,
para `%`/`_` no nome não virarem curinga). Se a resolução falha, a view
usa o texto do arquivo.

**Status** (`carregar_fim_relacionamento_liga(...)["status"]`), decidido
**antes do RLS**:

| Valor | Quando | Tela |
|---|---|---|
| `ok` | Competência importada | Métricas e detalhe; RLS que esvazia o escopo mostra aviso informativo, não zero |
| `nao_importada` | Competência sem nenhuma linha | Aviso "ainda não importado" |
| `erro` | Falha ao ler a view | Erro explícito; nada vira zero |

**Sub-aba "Fim de relacionamento — Liga"**: métricas do escopo
(listadas, contabilizadas, não contabilizadas); detalhe que abre em
*Todas*, com filtros Contabilizada, Loja e Consultor (os filtros recortam
o detalhe e o CSV, não as métricas); CSV do detalhe. Aparece em qualquer
período selecionado, sem corte de vigência.

**Acesso:** tabela e view negam `anon`/`authenticated`; o dashboard lê
com service_role e aplica `_filtro_rls_reconquista`. Escrita só pela RPC,
via Edge Function `reconquista-rpc` **≥ v14** (JWT admin/gestor).
Detalhes de cache e paginação: [data-layer.md](data-layer.md#fim-de-relacionamento--liga-migration-143).
Operação do import: `angry-man/docs/importacao.md` § *Fim de
relacionamento — Liga*.

### Regras do export (apurações até 08/2026)

> **Legado.** As três seções abaixo (Estados, Apuração com defasagem e
> Elegibilidade) descrevem o **export** (`reconquista` / `v_reconquista`).
> Valem para as apurações **≤ 08/2026** e para as sub-abas Por Loja e
> Detalhamento (≤ 09/2026). A partir de 09/2026, Efetivadas e Promessas
> seguem a [Liga](#liga--apuração-oficial-a-partir-de-092026) e a
> [Promessa Diária](#promessa-diária--promessas-a-partir-de-092026-v3),
> sem defasagem; a flag de elegibilidade da Promessa Diária e da Carteira
> Elegível tem regra própria (flag vazia é erro, não ELEGIVEL).

#### Estados (validados 100% contra o arquivo)

- **EFETIVADA** — reconquista confirmada: `dt_macica > dt_fim_relacionamento`.
- **PROMESSA** — aceite via DNA **ou** produção de CNC (exceto antecipação)
  após o fim: (`dt_dna > dt_fim_relacionamento` ou
  `dt_producao > dt_fim_relacionamento`) e não-efetivada.
- **SEM RECONQUISTA** — demais (a trabalhar).

#### Apuração mensal com defasagem de 1 mês

O mês de apuração `M` exibe os contratos com `dt_fim_relacionamento` em
`M-1` (os de `M` só entram na esteira no mês seguinte). A defasagem é
aplicada no **loader** (`_mes_apuracao_anterior`); a view expõe o mês real
de `dt_fim` em `ref_ano`/`ref_mes`.

| Apuração (seleção) | `dt_fim_relacionamento` | EFET / PROM / SEM |
|---|---|---|
| Maio/2026 | Abril/2026 | 36 / 23 / 249 |
| Junho/2026 | Maio/2026 | 0 / 33 / 288 |

EFETIVADA "zerada" no mês mais recente é **esperado**: depende de
`dt_macica > dt_fim`; quando a maciça desses contratos virar (novo
`dt_macica` no próximo export), eles migram para EFETIVADA.

#### Elegibilidade (coluna `flag_elegibilidade`)

O arquivo traz `flag_elegibilidade` (`ELEGIVEL` / `NAO ELEGIVEL`). **Só
ELEGIVEL entram na apuração/conversão** (numerador e denominador); os
`NAO ELEGIVEL` continuam visíveis nos analíticos (detalhe por cliente),
apenas fora da conta. **NULL / sem flag ⇒ ELEGIVEL** (interim, até o
arquivo com a flag ser importado). Helper: `_mask_elegivel` (loaders).

### Analítico da sub-aba Reconquista

**KPIs, conversão, faixa e acelerador:**
- até 08/2026, leem só a apuração vigente: `clientes`, o corte de
  `dt_fim_relacionamento` em `M-1`;
- a partir de 09/2026, as Efetivadas vêm da liga (ver acima).

Somar apurações produziria uma conversão que não corresponde a prêmio
nenhum.

O **analítico** roda em outros recortes. Sub-navegação: **Liga · Promessa
Diária · Fim de relacionamento — Liga · Por Loja · Detalhamento** até
09/2026, e **Liga · Promessa Diária · Carteira Elegível · Fim de
relacionamento — Liga** a partir de 10/2026 (`carteira_elegivel_vigente`;
ver [Carteira Elegível](#carteira-elegível--lista-de-trabalho-a-partir-de-102026)).
Abre em Liga quando o período é contado pela liga, e em Por Loja antes
disso. "Promessa Diária" só entra nas opções com a V3 vigente
(`promessa_status != PROMESSA_FORA`). "Fim de relacionamento — Liga"
entra com qualquer período selecionado.

| Sub-aba | Recorte | Chave do loader |
|---|---|---|
| **Liga** | Liga do período selecionado, `qtde` 1 e 0. O filtro "Contabilizada" abre em *Contabilizadas* | `liga` |
| **Promessa Diária** | Promessa Diária do período selecionado (mês de `dt_promessa` até 10/2026; maciça M+1 a partir de 11/2026), elegíveis e não elegíveis, com o badge da liga. O filtro "Elegibilidade" abre em *Elegíveis*. Ver [Promessa Diária](#promessa-diária--promessas-a-partir-de-092026-v3) | `promessas`, `promessas_por_loja`, `promessas_por_consultor` |
| **Carteira Elegível** (≥ 10/2026) | Foto do mês: métricas, detalhe (prioritários primeiro, badges, link) e quebras por loja, consultor, banco, regra de pagamento e motivo de impedimento | `carregar_carteira_elegivel` (loader próprio) |
| **Fim de relacionamento — Liga** | Foto da competência selecionada, `qtde` 1 e 0. O filtro "Contabilizada" abre em *Todas*. Ver [Fim de relacionamento — Liga](#fim-de-relacionamento--liga-analítico-migration-143) | `carregar_fim_relacionamento_liga` (loader próprio) |
| **Por Loja** (≤ 09/2026) | Export, `dt_fim` no mês selecionado | `clientes_prox` → `por_loja_mes` |
| **Detalhamento** (≤ 09/2026) | Export, **todos os meses**, do mais recente ao mais antigo, com o mês selecionado destacado | `clientes_todos` |

`por_loja` (export, apuração defasada) continua no dict e **ninguém na UI o
lê**.

**Mudanças de 02/10/2026** (decisão do usuário, quando o export virou só
analítico):
- **Por Loja** perdeu a coluna *Faixa Prêmio*. A *Conversão %* continua,
  como **prévia da esteira**.
- **Detalhamento** perdeu o escopo "Fim de relacionamento · mês" (fica só
  *Todos os meses*, com o filtro *Fim de Relacionamento*) e as colunas
  *Apuração* e *Vigência*. Elas posicionavam o lead numa apuração
  defasada que deixou de existir.
- `_marcar_vigencia_reconquista` continua gerando `apuracao_*` e
  `vigencia`. Hoje só `ref_key` e `ref_label` são lidos pela UI.

### KPI — conversão e faixa de prêmio (substitui a meta fixa)

> **Só nas apurações do export (≤ 08/2026)** e, como prévia sem faixa, na
> sub-aba Por Loja (≤ 09/2026). Com a liga, o card mostra só a quantidade
> de Efetivadas (ver [Liga](#liga--apuração-oficial-a-partir-de-092026)).

Sem meta de 30%. O objetivo é o **% de conversão** sobre a base elegível
= `EFETIVADA / total ELEGIVEL` do mês de referência, mapeado numa faixa
de prêmio/deflator sobre o prêmio CNC (indicador — não calcula R$):

| % Conversão | Ajuste sobre prêmio CNC |
|---|---|
| 0 a 10% | −20% |
| 10,1 a 20% | −10% |
| 20,1 a 29,99% | 0 |
| 30 a 39,99% | +10% |
| ≥ 40% | +20% |

Fronteiras contínuas (limite superior inclusivo nas negativas):
`_faixa_premio_conversao` (loaders). PROMESSA é pipeline; SEM RECONQUISTA
é a trabalhar.

### Acelerador combinado — Reconquista + Cobrança Consignável (≥ 08/2026)

Vigente **a partir da apuração de agosto/2026**. Corte simples de data —
não há vigência por linha (nada de SCD2 como em `loja_regiao_vigencia`):
apuração < 08/2026 não tem acelerador combinado. Na prática o corte é
duplo e redundante de propósito: o gate de período no loader **e** a
ausência de faixas cadastradas para o período (sem faixa vigente ⇒
acelerador desligado, não erro).

Não confundir com
[KPI — conversão e faixa de prêmio](#kpi--conversão-e-faixa-de-prêmio-substitui-a-meta-fixa):
aquele é **percentual de conversão, por loja**; este é **contagem, por
consultor**. Os dois convivem.

**Escopo de premiação** — muda em relação ao histórico: até 07/2026 a
regra era apurada manualmente, fora do sistema, e alcançava público mais
amplo. A partir de 08/2026 o dashboard é a apuração oficial e o alcance é:

| Perfil | Premiado por esta regra? |
|---|---|
| `consultor` | Sim — atingimento individual |
| `supervisor` | Sim — 70% do prêmio de **cada** consultor da equipe (ver abaixo) |
| `gerente_comercial` / `gestor` / `admin` | Não — leitura gerencial, sem atingimento próprio |

**Contagem combinada**, por consultor, no mês de apuração:

```
total = EFETIVADA (Reconquista, base ELEGIVEL) + Cobrança Consignável
```

| `qtd_min` | `qtd_max` | Rótulo exibido |
|---|---|---|
| 0 | 2 | 0 a 2 |
| 3 | 5 | 3 a 5 |
| 6 | 8 | 6 a 8 |
| 9 | `NULL` | 9 ou mais |

- **9 exato entra na última faixa**: `qtd_max = NULL` = sem limite
  superior, sem lacuna entre 8 e 9. A tabela de origem do negócio dizia
  "Maior que 9"; o critério confirmado é **≥ 9** — o rótulo exibido não
  pode contradizer o critério.
- As faixas **não são hardcoded**: vêm da tabela
  `faixas_acelerador_reconquista`, configurável **por período**
  (`periodo_id`), mesmo padrão da [Pontuação](#pontuação)
  (`pontuacao` + `obter_pontuacao_periodo`), inclusive o fallback temporal
  — retrocede ao período anterior mais recente com faixas cadastradas.
  Mudar faixa de um mês para outro é edição de dado, **não deploy**.
  Contraste deliberado com `_faixa_premio_conversao`
  ([`src/dashboard/loaders.py:1917`](../../src/dashboard/loaders.py)),
  escada fixa em Python — não é o modelo a seguir aqui.
- **Assimetria de janela entre as duas parcelas** (esperado, não bug;
  **só até 08/2026**):
  - EFETIVADA carrega a defasagem de 1 mês da Reconquista (apuração `M` =
    `dt_fim_relacionamento` em `M-1`);
  - Cobrança Consignável conta pagamentos **do próprio mês `M`**.

  A partir de 09/2026 a parcela de Reconquista é a liga do próprio `M`, e
  as duas parcelas ficam no mesmo mês.

**O dashboard exibe faixa, nunca prêmio.** Decisão de produto: só o
**rótulo** da faixa atingida (ex.: "3 a 5"). Nenhum valor de premiação em
R$ ou percentual aparece — prêmio/deflator é resolvido fora do dashboard.
Mesmo espírito do indicador de conversão (expõe o ajuste, nunca calcula
R$). Se um dia a tabela de faixas ganhar coluna de valor, ela não vai à UI
sem nova decisão.

### Cobrança Consignável — critério

Acelerador **novo e independente** da Reconquista: contagem de contratos
por consultor no mês de apuração, sobre o frame de contratos pagos
(`v_contratos_dashboard`). Desde a migration 130 o critério é **misto**:
um contrato conta se passar pelo **sinal de valor** OU pela **tabela
dedicada**.

**Tabela dedicada (≥ 10/2026).** O banco criou, em 05/10/2026, as tabelas
`COBRANÇA CONSIGNAVEL - NOVO - …` e `COBRANÇA CONSIGNAVEL - REFIN - …`.
Toda proposta paga dessas tabelas conta, **NOVO e REFIN**. Reconhecida
pelo nome em `produtos.tabela` (normalizado, `LIKE 'COBRAN_A
CONSIGN_VEL%'`, o `_` cobre Ç/Á). Função `fn_eh_tabela_cobranca_consignavel`.
Tabela nova da modalidade com outro nome exige `CREATE OR REPLACE` dela.

**Sinal de valor (≥ 08/2026).** Continua valendo porque antes de 05/10
houve propostas da modalidade em tabelas normais (INSS…). Critérios por
**AND**:

| Critério | Regra |
|---|---|
| Período | `status_pagamento_cliente = 'PAGO AO CLIENTE'` **e** `data_status_pagamento` dentro do mês/ano de apuração — **nunca** `data_cadastro` |
| `TIPO OPER.` | normalizado = `CONTRATO NOVO` (a base grava `Contrato Novo`) |
| `SUBTIPO` | normalizado = `NOVO`; `MARGEM COMPLEMENTAR` fica **explicitamente fora** (mesmo recorte do contador [Consignado (Novo/Refin)](#clt-e-consignado-novorefin-pagos)) |
| `categoria_codigo` | = `CONSIG_BMG` — é o que separa Consignado (INSS/público) de **CLT** (Consignado Privado e-Social): as duas linhas compartilham `TIPO OPER.`/`SUBTIPO` e só divergem aqui. Sem ele, CLT contaminaria a contagem |
| `BANCO` | normalizado ∈ {`BMG`, `BANCO BMG`} — mesma normalização da [flag "Somente BMG/Help"](#flag-somente-bmghelp), **sem** `HELP` |
| Valor | `valor_bruto <> valor` (`VLR BRUTO` ≠ `VLR BASE`), com tolerância de meio centavo |
| Corte | `data_status_pagamento >= 2026-08-01` (início da modalidade) |

> **Por que o corte:** a carga retroativa de 09/2025 (feita em 05/10/2026)
> foi o primeiro mês antigo com `VLR BRUTO` preenchido, e sem corte o sinal
> marcava 233 contratos de 09/2025 (+R$ 181.821,56 de produção e
> pontuação) num mês em que a modalidade não existia.

> **Onde a regra mora:** o sinal de valor é `fn_eh_cobranca_consignavel`
> (067) envolvida pelo corte em `fn_eh_cobranca_consignavel_por_valor`
> (130); a coluna `is_cobranca_consignavel` de `v_contratos_dashboard` é
> `por_valor OR tabela`. A tabela acima é
> **espelho documental** — alterar a regra é `CREATE OR REPLACE FUNCTION`
> numa migration nova, nunca reimplementar a máscara em Python. O loader
> aplica o filtro server-side (`.eq("is_cobranca_consignavel", True)`); o
> único resto em pandas é a reconferência de mês.
> A suíte de testes do critério é o **bloco de validação da própria
> migration** (seção 4) — o pytest não alcança SQL.

**Erro de leitura não vira zero.** `totais["consignavel_status"]` é
`CONSIGNAVEL_FORA` (apuração anterior a 08/2026), `CONSIGNAVEL_OK`
(contratos lidos; mês sem proposta é zero legítimo) ou
`CONSIGNAVEL_ERRO` (falha ao ler a view). No erro, o comportamento é o
mesmo da liga sem dado:
- `totais["cobranca_consignavel"]` fica `None`, e o card mostra "—" com
  um aviso;
- a quebra por consultor e a `faixa_agregada` **não são calculadas**,
  porque sairiam com a parcela da Cobrança Consignável = 0;
- a liga, as Promessas e as Efetivadas continuam sendo exibidas.

O loader levanta a exceção em vez de devolver vazio porque
`st.cache_data` guardaria o vazio. Até 11/2026 um timeout virava
"Cobrança Consignável = 0" por 30min (mês corrente) ou 24h (histórico).

- Normalização em SQL = `upper(btrim(coalesce(x, '')))`, equivalente ao
  `.astype(str).str.strip().str.upper()` usado no resto do projeto (`_norm` /
  `_mask_banco`, [`src/dashboard/tabs/produtos.py`](../../src/dashboard/tabs/produtos.py)),
  pelo mesmo motivo de sempre: a base não é uniformemente maiúscula.
- **O filtro de período já vem satisfeito por construção** no frame mensal:
  `contratos.periodo_id` é derivado de `data_status_pagamento`, exposto
  como coluna `DATA` (mapa `_COLS_CONTRATOS_PAGOS`, loaders) — igual aos
  contadores de CLT/Consignado, não se re-filtra pagamento no DataFrame.
- A exceção `sub_status_banco = 'Liquidada'` dos
  [Seguros](#seguros-bmg-med--vida-familiar) **não contamina** esta
  contagem: essas linhas têm `TIPO OPER. ∈ {BMG MED, Seguro}` e nunca
  passam por `CONTRATO NOVO` (além de chegarem com `DATA` nula).
- **`HELP` fica de fora** — divergência deliberada em relação à flag
  "Somente BMG/Help": aqui o critério de negócio é BMG. Sem efeito prático
  hoje (`HELP` nunca ocorre como `BANCO` de consignado), mas o conjunto
  documentado é o que vale.
- `valor_bruto` (`VLR BRUTO`) é **coluna nova**. A view expõe
  `COALESCE(valor_bruto, valor)`: enquanto o ETL externo (`angry-man`) não
  persistir o campo, `valor_bruto = valor` ⇒ **Cobrança Consignável = 0**.
  Esse zero é o caso neutro documentado (mesmo espírito de
  `flag_elegibilidade` NULL ⇒ ELEGIVEL), **não** falha silenciosa: o dia
  em que o ETL mandar o valor real, o upsert por `contrato_id` corrige
  sozinho. Zero persistente após a carga do ETL é sinal de coluna não
  populada — investigar a origem, não a regra. O mesmo vale para o valor
  consolidado (abaixo): sem `valor_bruto`, `valor_consolidado = valor` e
  **nenhum número do dashboard muda**.

### Produção pelo VLR BRUTO (valor consolidado)

Consequência **financeira** da Cobrança Consignável, não apenas de
contagem: nessas operações o cliente usa parte do valor para quitar
débitos com o banco, então o `VLR BASE` não representa a venda. **A
produção considera o VLR BRUTO** — o valor cheio da operação.

`v_contratos_dashboard.valor_consolidado` (migration 067) é a coluna que
materializa isso:

```
valor_consolidado = GREATEST(valor_bruto, valor)  quando fn_eh_cobranca_consignavel_por_valor
                  = valor                          nos demais casos
```

**Só o sinal de valor move a produção para o VLR BRUTO** (130). Contrato
reconhecido apenas pela tabela dedicada produz no `VLR BASE`, em especial
o **REFIN**: nele o `VLR BRUTO` inclui o saldo quitado do contrato
anterior (ex.: 3011868, base 4.075,96 × bruto 47.130,79), assim como nos
refins BMG comuns. O REFIN conta no **contador**, não no valor. Nas
tabelas novas o NOVO chega com bruto = base, então não há uplift a perder.

| Aspecto | Regra |
|---|---|
| Coluna `VALOR` do dashboard | vem de `valor_consolidado`. **Todo** KPI de produção, ranking, ticket médio, meta e gráfico lê essa coluna — nenhum deles precisou mudar |
| Pontuação | `pontos = VALOR × PTS` segue inalterado, logo **pontua sobre o consolidado**. Metas em pontos, meta diária e projeção acompanham |
| `VALOR_BASE` | o `VLR BASE` **cru**, só para auditoria/exibição. **Nunca somar como produção**: não recebe os zeramentos de `conta_valor = False` nem de emissão que o `VALOR` recebe na consolidação (mesma relação de `PONTOS` cru × `pontos` calculado) |
| Escopo | **somente contratos pagos**. Pipeline em análise (`v_contratos_em_analise`), cancelados (`v_contratos_cancelados`) e digitação diária (RPCs `obter_digitacao_diaria*`) seguem em `VLR BASE` |

- **Nunca reduz.** Se o `VLR BRUTO` vier **menor** que o `VLR BASE` (dado
  sujo na origem), o `GREATEST` mantém o `VLR BASE` — produção não cai por
  erro de ETL. A linha **continua** contando no contador, cujo critério é
  `|bruto − base| > 0,005` em qualquer direção. Invariante permanente:
  `valor_consolidado >= valor`.
- **Divergência conhecida com o fallback de categoria.**
  `_preencher_categoria_fallback` mapeia `TIPO_PRODUTO ∈ {CONSIG,
  CONSIG BMG}` → `CONSIG_BMG` quando `produtos.categoria_id` é NULL
  (migration 061); o SQL usa `cp.codigo` cru e não enxerga esse fallback.
  Uma linha assim **não recebe o uplift** — subnotifica, nunca
  superestima. Já era o comportamento do contador antes da 067 (o frame
  da Cobrança Consignável nunca aplicou o fallback), então a contagem não
  mudou. Medido pela query 6 do bloco de validação da migration; se der
  > 0, corrigir a **origem** (ETL), não a regra.

### Supervisor — 70% do prêmio de cada consultor

O supervisor recebe **70% do prêmio/deflator de cada consultor da sua
equipe, individualmente** — nunca um valor agregado único sobre a soma da
equipe. Consequência direta para a apuração e para a UI: a visão do
supervisor lista **um rótulo de faixa por consultor**, não uma faixa única
"do supervisor" nem uma contagem somada da equipe.

| Aspecto | Regra |
|---|---|
| Equipe do supervisor | Consultores lotados na(s) loja(s) do supervisor |
| Vínculo no schema | **Não existe FK supervisor→consultor**: `supervisores → lojas` (`carregar_supervisores()`, [`src/dashboard/loaders.py:1492`](../../src/dashboard/loaders.py), devolve `SUPERVISOR`/`LOJA`/`REGIAO`) cruzado com `consultores.loja_id` (`database/schema.sql`) |
| Supervisor multi-loja | Soma os consultores de todas as suas lojas (cada um continua com sua faixa própria) |
| Valor do 70% | Nunca exibido — o dashboard mostra faixa; o 70% define **o que** o supervisor enxerga (faixa por consultor) e quantas linhas a visão tem |

Produção do próprio supervisor não vira linha de consultor nesta visão
(vale a regra geral de [Exclusão de supervisores](#exclusão-de-supervisores)).

**A chave de junção das duas parcelas é o nome do consultor**, não um id:
EFETIVADA vem de `v_reconquista.consultor` (`COALESCE(consultores.nome,
reconquista.consultor_nome, '(Sem Consultor)')`, migration 030) e a
Cobrança Consignável vem de `CONSULTOR` no frame de contratos. Cliente
reconquistado sem consultor resolvido cai no bucket `(Sem Consultor)` —
que não premia ninguém e não deve ser redistribuído.

### Cards do bloco Reconquista (UI)

`render_cards_reconquista`
([`src/dashboard/ui/kpi_cards_reforma.py`](../../src/dashboard/ui/kpi_cards_reforma.py))
passa de 4 para 3 cards:

| Antes | Depois |
|---|---|
| 📋 Elegíveis do mês | *removido* |
| ✅ Efetivadas | ✅ Efetivadas |
| ⏳ Promessas | ⏳ Promessas |
| 🎯 Sem reconquista | **Cobrança Consignável** (contagem do período) |

Elegíveis e "sem reconquista" **continuam existindo no cálculo** (base da
conversão e fila a trabalhar) — saíram apenas do bloco de cards. O bloco de
prévia (`_render_previa_reconquista`, mesmo módulo, rótulo "Clientes na
esteira") **não** muda.

**Card ⏳ Promessas por regime** (`promessa_status`):

| Regime | Valor | Subtexto |
|---|---|---|
| Antes de 09/2026 (`PROMESSA_FORA`) | Promessas do export (`dt_fim` em M-1) | % da base e variação vs período anterior; "Se efetivadas" só fora da liga |
| `PROMESSA_OK` (≥ 09/2026) | Elegíveis da Promessa Diária do período (mês até 10/2026; maciça M+1 a partir de 11/2026) | `_sub_promessas_v3`: retorno INSS, já efetivadas (liga), não elegíveis; a partir de 11/2026, última linha "Maciça AAAAMM (dd/mm a dd/mm)". **Sem** variação vs mês anterior |
| `PROMESSA_NAO_IMPORTADA` / `PROMESSA_ERRO` | "—" | "Promessa Diária não importada" / "Falha ao carregar a Promessa Diária", mais aviso acima do bloco |
| `PROMESSA_REIMPORTAR` (≥ 11/2026) | "—" | "Promessa Diária na regra antiga — reimportar" + "Maciça AAAAMM"; aviso "Promessa Diária de MM/AAAA está na regra antiga (data da promessa). Reimporte o arquivo no angry-man para contar pela Maciça AAAAMM." |

O caption do bloco passa a dizer "**Promessas** = promessas feitas em
<mês> (Promessa Diária)" na V3 até 10/2026, e "**Promessas** = promessas
da Maciça AAAAMM (dd/mm a dd/mm) (Promessa Diária)" a partir de 11/2026
(`rotulo_promessa_macica`). O percentual do subtexto usa ponto
(`:.1f`), como o resto do módulo: `_card_contexto` troca "," por "." no
card inteiro. Regras completas em
[Promessa Diária](#promessa-diária--promessas-a-partir-de-092026-v3).

> **LGPD:** `nu_matricula` **não** é armazenada. `co_adesao` identifica o
> contrato, não a pessoa.
