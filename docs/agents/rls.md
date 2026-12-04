# Row-Level Security (RLS)

## Ordem obrigatória

Aplicar imediatamente após o carregamento de dados e **antes** de qualquer
filtro, cálculo ou render:

```python
from src.dashboard.rls import (
    aplicar_rls,
    aplicar_rls_metas,
    aplicar_rls_supervisores,
)

df       = aplicar_rls(df)
df_metas = aplicar_rls_metas(df_metas, df)
df_sup   = aplicar_rls_supervisores(df_sup, df)
```

- Nunca renderizar dados que não passaram por RLS.
- Nunca aplicar RLS após filtros de UI.
- A ordem importa: `aplicar_rls_metas` e `aplicar_rls_supervisores`
  dependem do `df` já filtrado.

### Exceção: agregados cross-região pré-RLS (`df_full`)

Painéis que comparam **regiões entre si** (ex.: heatmap comparativo,
"Evolução Média DU por Região") precisam ver todas as regiões
independente do perfil, senão a comparação fica sem sentido para
`gerente_comercial`/`supervisor` (só a própria região apareceria, as
demais ficariam zeradas). `app.py` guarda um alias **pré-RLS** do
DataFrame (`df_full = df`, antes de `aplicar_rls` — ver
`app.py:391-399`) e repassa esse alias, junto do pós-RLS, para as abas
que precisam desse painel.

Regra de segurança do padrão: **só pode sair agregado por região desse
frame — nunca linha crua** (`groupby("REGIAO")`, nunca um `df_full` cru
renderizado em tabela/detalhe). `calcular_evolucao_media_du`
(`src/dashboard/kpis/regioes.py:283`) segue essa regra: devolve só
`Região`/`Mês Anterior`/`Mês Atual`/`% Evolução` por região + linha
`TOTAL`, nunca contrato/consultor individual.

O mesmo alias existe para o **mês comparativo** em
`src/dashboard/tabs/produtos.py` (`_carregar_mes_comparativo` cacheia
`<prefixo>_cache_full` ao lado do `<prefixo>_cache` pós-RLS;
`_mes_comparativo_full` lê esse cache). Antes de existir esse segundo
alias, o comparativo ficava assimétrico: "Mês Atual" já usava `df_full`
(todas as regiões) mas "Mês Anterior" usava o pós-RLS — para
`gerente_comercial`, toda região que não fosse a sua aparecia com "Mês
Anterior" zerado, distorcendo o `% Evolução`. Contexto completo:
[progress/2026-08-consolidado.md#2026-08-10-fix-evolucao-du-regiao-mes-comparativo](progress/2026-08-consolidado.md#2026-08-10-fix-evolucao-du-regiao-mes-comparativo).

## Hierarquia de perfis (do mais alto ao mais baixo)

| Perfil | Escopo | Acesso |
|---|---|---|
| `admin` | global | tudo + "Visualizar Como" qualquer perfil + gestão de usuários |
| `gestor` | global | visão consolidada das operações (read-only) |
| `gerente_comercial` | regiões (`escopo = [regiao, …]`) | dados das regiões atribuídas |
| `supervisor` | lojas (`escopo = [loja, …]`) | dados das lojas atribuídas |
| `consultor` | próprio usuário | apenas contratos do próprio `CONSULTOR` |

**Fail-closed:** `gerente_comercial`, `supervisor` e `consultor` **sempre**
exigem escopo (garantido no cadastro — `auth.criar_usuario` /
`auth.editar_usuario`). Em defesa em profundidade, `aplicar_rls` (e
`aplicar_rls_metas` / `aplicar_rls_supervisores`) retornam **DataFrame vazio**
quando o perfil não-global está com escopo vazio, com a coluna de escopo
ausente, ou com perfil desconhecido — nunca a base completa. A ausência
de perfil autenticado também retorna vazio, e `obter_regioes_permitidas`
devolve `[]` (antes devolvia a lista completa de regiões). Só `admin` e
`gestor` veem tudo sem escopo. Para o `consultor`, o escopo (o próprio nome) é
exatamente o que o restringe; sem ele, não veria nada (não a base inteira).

### Onde a decisão de autorização mora (`decidir_rls`)

`rls.decidir_rls(colunas_por_perfil)` é o **único** lugar que decide
quem vê o que. Devolve uma `DecisaoRls` com três estados, e só três:

| Estado | Quando | O adaptador faz |
|---|---|---|
| `global_=True` | `admin` / `gestor` | entrega o frame sem recorte |
| `coluna` preenchida | perfil não-global **com** escopo | `df[df[coluna].isin(escopo)]` |
| ambos vazios | sem perfil, sem escopo, ou role desconhecido | **nega** (frame vazio, schema preservado) |

O mapa `role → coluna` vem do **chamador** porque o nome da coluna muda
com o dataset: `REGIAO`/`LOJA`/`CONSULTOR` nos frames do dashboard,
`regiao`/`loja`/`consultor` minúsculos na view de Reconquista. A regra
de autorização, essa, é a mesma para todos.

**Responsabilidade do adaptador:** negar quando a coluna de escopo não
existe *naquele frame* — a decisão central não tem como saber isso por
ele.

Existe porque a decisão estava escrita duas vezes e as duas
divergiram: `aplicar_rls` negava sem escopo enquanto
`loaders._filtro_rls_reconquista` devolvia a base inteira (perfil
ausente, escopo vazio, role desconhecido **e** coluna ausente no
frame). Cobertura em `tests/test_rls_reconquista.py`. Contexto:
[progress/2026-09-consolidado.md#2026-09-14-etapa1-rls-e-caches](progress/2026-09-consolidado.md#2026-09-14-etapa1-rls-e-caches).

## "Visualizar Como"

`admin` pode simular qualquer combinação perfil × escopo via seletor na
sidebar. Útil para validar UX e RLS sem trocar de usuário.

## Contrato do `usuario_logado()`

```python
from src.dashboard.auth import tela_login, usuario_logado, fazer_logout, PERFIS

if not tela_login():
    return  # interrompe execução se não autenticado

user = usuario_logado()
# user = {"nome": str, "perfil": str, "escopo": list | None}

PERFIS  # dict: perfil_key → label legível
```

## Credenciais e armazenamento

- Default: `admin` / `admin123` — **obrigatório** trocar após primeiro login.
- Senhas: bcrypt.
- Usuários: tabela `usuarios` no Supabase.

## Estado atual da implementação

Os cinco perfis estão implementados no código em
[src/dashboard/auth.py](../../src/dashboard/auth.py) e
[src/dashboard/rls.py](../../src/dashboard/rls.py).

### Perfil `consultor`

Adicionado pela migration `006_perfil_consultor.sql`:

- Coluna `consultor_id` em `usuario_escopos` (FK → `consultores.id`).
- `CHECK` de exclusividade: cada escopo referencia exatamente **um** de
  `regiao_id` / `loja_id` / `consultor_id`.
- Policies RLS no Postgres: `pol_contratos_consultor` e
  `pol_metas_consultor` restringem o consultor aos próprios contratos e
  às metas da sua loja.

Na aplicação:

- `aplicar_rls(df, coluna_consultor="CONSULTOR")` filtra
  `df[df["CONSULTOR"].isin(escopo)]`.
- `aplicar_rls_supervisores` filtra supervisores pelas lojas onde o
  consultor tem contratos (derivado de `df[coluna_loja].unique()`).
- `obter_regioes_permitidas` retorna `[]` para `consultor` (sem filtro
  de região na sidebar).
- `carregar_metas_consultor(mes, ano, loja)` em `loaders.py` (com split
  `_atual`/`_historico`) carrega metas `CONSULTOR-sc` da loja.

> **Nota de design (nome × id).** A aplicação agrega/filtra consultor por
> **nome** (`CONSULTOR`), não por `consultor_id` — **intencional e correto**
> neste domínio: (1) **não há consultores homônimos**, logo o nome identifica a
> pessoa; (2) consultores **transferidos de loja** no mês ganham nova linha em
> `consultores` (novo `consultor_id` por loja, mesmo `nome`), então agregar por
> nome **soma a produção da pessoa** — por `id` fragmentaria o transferido.
> Produção de **loja** é por `contratos.loja_id` (por contrato), independente.
> Supervisores que vendem contam **só para a loja** (`excluir_supervisores` os
> remove dos rankings de consultor). Contexto:
> [progress/2026-04-a-07-consolidado.md#2026-06-18-consultor-id-vs-nome-riscos](progress/2026-04-a-07-consolidado.md#2026-06-18-consultor-id-vs-nome-riscos).

### Matriz de permissões de UI

A decisão de **quais abas e cards renderizar** por perfil vive em
[src/dashboard/permissions.py](../../src/dashboard/permissions.py) via
`pode_ver(chave, role)`. Consultor, por exemplo, não vê
`cards_gerenciais` nem a maioria das abas — apenas `tab_consultor`
(Meu Dashboard) com os cards pessoais.
