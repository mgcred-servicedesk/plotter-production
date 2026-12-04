# Histórico de abril a julho de 2026

A base de documentação, os controles de acesso e as primeiras revisões dos indicadores foram organizados neste período. Este histórico reúne 58 registros; as regras operacionais estão nos documentos de domínio.

## Decisões e resultados a conservar

- A documentação canônica vive em `docs/agents/`, com roteadores próprios para cada ferramenta. A repetição dos cinco princípios críticos nos pontos de entrada foi intencional e permanece.
- Migrations aplicadas são imutáveis. A sequência de Pagamentos Online 014 → 016 mostrou por que corrigir o arquivo local não corrige uma view já publicada.
- Pagamentos Online conserva os campos da fonte; a view define o filtro e a deduplicação. A 016 foi registrada como aplicada e validada em 22/05.
- O alias de pontuação permite linha direta por competência antes do alias estrutural. O indicador `conta_pontuacao` continua pertencendo à categoria do contrato.
- A regra antiga de Portabilidade deve ser lida junto da alteração de outubro: não aplicar o alias histórico como regra universal.
- Metas de loja e região não dependem da existência de contratos. Ausência de venda não elimina a meta cadastrada.
- Consultor, loja e região têm universos próprios. Cadastros repetidos por loja não são identidades distintas; preservar a distinção entre nome e id.
- Supervisores são excluídos globalmente das análises de consultores; produção em outra loja não muda o cargo. A implementação temporal evolui em agosto e nas correções seguintes.
- A Gestão inclui consultores sem produção, aceita limiares inclusivos e critérios combinados; `Total` acompanha os produtos selecionados. Critério sem base não equivale a ninguém atender.
- No intervalo por cadastro, pagamentos futuros ainda não estão disponíveis. O limite de meses protege o banco; não confundir essa restrição com uma garantia de completude.
- `st.pills` preserva navegação lazy. O overflow de componentes em iframe não é corrigido pelo CSS do documento pai.
- Alertas de índices sem uso exigem contexto de escrita e janela de observação; não justificam remoção automática.

## Encadeamentos encerrados ou substituídos

- A pendência de aplicar a 016 foi encerrada pelo registro de validação de 22/05; não reenviar como tarefa aberta.
- Ondas 2 e 3 da Gestão têm implementação registrada em 30/07, posterior ao plano da Onda 1.
- O próprio registro de upgrade de 31/07 informa que a fase 2 foi executada, apesar de manter uma caixa antiga dizendo o contrário.
- A antiga ausência do perfil consultor é histórica: o código posterior passou a tratá-lo.
- Referências a versões de dependências e contagens de testes descrevem verificações daquele momento.

## Registros compactos e rastreabilidade

Cada seção corresponde a um original guardado no [backup integral](../../archives/progress-originais-2026-12-04.zip). Resultados são históricos; conferir aplicação, deploy e pendências no ambiente responsável. As regras operacionais estão nos [documentos de domínio](../README.md).

<a id="2026-04-20-reorganizacao-docs-agentes"></a>

### 2026-04-20 — Reorganização da documentação para agentes de IA

**Resultado registrado:** Criada pasta canônica `docs/agents/` com 6 documentos temáticos: `architecture.md`, `business-rules.md`, `data-layer.md`, `rls.md`, `conventions.md`, `ui-components.md`, além do `README.md` (índice + princípios inegociáveis).

- **`docs/agents/` em vez de `.agents/`** — convenção tool-neutral, visível em navegação de arquivos, sem associação com uma ferramenta específica. Segue o padrão emergente de `AGENTS.md` no root.
- **Idioma híbrido**: PT para regras de negócio e descrições; EN para exemplos de código. Consistente com o restante do código do projeto (código EN, comentários PT-BR).
- **5 SKILL.md mantidos separados** (não consolidados): Windsurf dispara skills contextualmente por descrição; agrupar perderia o trigger granular. Cada um virou um router curto que redireciona ao doc autoritativo.
- **Princípios inegociáveis repetidos** em 3 pontos (`AGENTS.md`, `docs/agents/README.md`, `mgcred-dashboard/SKILL.md`). Duplicação intencional: são 5 itens curtos e críticos; queremos que o agente veja **antes** de qualquer mudança independente de qual entry point abriu.
- **Proteção do histórico:** a regra original era append-only. A consolidação autorizada em 04/12 permite substituir registros antigos por sínteses com backup verificável e referências preservadas.
- **Situação histórica em abril, posteriormente superada — perfil consultor:** o perfil está em [docs/agents/rls.md](../rls.md) como parte da hierarquia esperada, com nota explícita de que não há código ainda em `auth.py`/`rls.py`. Fica como follow-up.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-05-11-revoke-fn-admin-import"></a>

### 2026-05-11 — Restringir EXECUTE em `fn_admin_import`

**Resultado registrado:** Migration 009 revoga `EXECUTE` de `PUBLIC`, `anon` e `authenticated`.

- **Por que não trocar para `SECURITY INVOKER`?** — A função é chamada pelo backend de importação com `service_role`, que bypassa RLS de qualquer modo; trocar para `INVOKER` não muda nada na prática mas perde a semântica explícita "essa função roda elevada".
- **Por que não mover para schema fora do `public`?** — Seria a alternativa mais robusta (PostgREST não expõe schemas não listados em `db.schemas`), mas exigiria refatorar o projeto de importação que vive fora deste repo. Revogar `EXECUTE` resolve o alerta com superfície mínima.
- **A função vive em outro projeto** — Não há código dela neste repo (`grep` confirmou). Migration documenta a assinatura esperada (`text, jsonb, text, jsonb`) com base no alerta do Supabase.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-05-11-revoke-fn-web-login"></a>

### 2026-05-11 — Restringir EXECUTE em `fn_web_login`

**Resultado registrado:** Migration 010 (rascunho): `REVOKE EXECUTE FROM PUBLIC, authenticated`. `GRANT EXECUTE TO anon` (idempotente, garante login funcionando).

- **Por que manter `anon`?** — Login por definição é chamado por usuário não autenticado. Revogar quebra o `angry-man`.
- **Por que revogar `authenticated`?** — Usuário com JWT válido não precisa fazer login de novo. Reduz superfície de ataque (ex.: token comprometido sendo usado para descobrir credenciais de outros).
- **`GRANT EXECUTE TO anon` no fim** — Defensivo. Caso o `REVOKE FROM PUBLIC` tenha removido o grant herdado por anon em alguma versão do Postgres, o `GRANT` explícito garante operação.
- **Marcar warning 3 como "intentional" no Supabase Advisor** — Após aplicar a migration, o warning 3 (anon) deve permanecer. Recomenda-se dismiss/acknowledge no painel.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-05-11-rls-feriados"></a>

### 2026-05-11 — RLS na tabela `feriados`

**Resultado registrado:** Criada migration `008_rls_feriados.sql` que: Habilita RLS em `feriados`. Cria `pol_feriados_leitura` (`SELECT USING (true)`) — leitura pública.

- **Leitura pública (`USING true`) em vez de restringir por perfil** — `_carregar_feriados_cached` em `src/shared/dias_uteis.py` é usado por todos os perfis para calcular dias úteis (dashboard + relatórios). Restringir leitura quebraria o cálculo para gestor/gerente/supervisor/ consultor. Espelha o padrão de `regioes`, `lojas`, `produtos`, `pontuacao` em `schema.sql:1044-1075`.
- **Escrita só para admin** — A UI `src/dashboard/feriados_mgmt.py` é ferramenta de gestão; gestor não foi incluído (escolha do usuário, mais restritivo, alinhado a `usuarios`/`usuario_escopos`).
- **Não alterei `005_tabela_feriados.sql`** — migrations são append-only; fix vai em nova migration numerada.
- **`WITH CHECK` no policy `FOR ALL`** — evita que admin consiga inserir/atualizar linha que ele mesmo não conseguiria ler depois (não aplicável aqui porque `USING` é igual, mas é boa prática explícita).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-05-11-supabase-performance-warnings"></a>

### 2026-05-11 — Warnings de Performance e Info do Supabase

**Resultado registrado:** Para cada tabela com `pol_X_admin FOR ALL` + outras policies SELECT: Substituir `FOR ALL` por 3 policies separadas: `INSERT`, `UPDATE`, `DELETE` (admin only) com `WITH CHECK` quando aplicável. Consolidar todas as condições de SELECT em uma **única** policy com OR (admin OR gestor OR gerente AND escopo OR ...).

- **Por que não dropar índices unused (Grupo C)?** — Métricas do Supabase só capturam desde a última instalação/restart. Vários dos índices flagados são recentes (006, 005). Reavaliar em 1-2 meses.
- **Por que `(SELECT obter_perfil_atual())` em vez de chamada direta?** — Postgres trata subquery escalar como initplan: avalia 1× e reutiliza. Chamada direta é avaliada por linha, mesmo com função STABLE. Padrão recomendado pelo Supabase (lint `auth_rls_initplan`).
- **Por que separar admin em 3 policies (INSERT/UPDATE/DELETE)?** — Se mantivéssemos `FOR ALL`, o overlap com a policy SELECT consolidada reapareceria em SELECTs. Separar elimina sobreposição e mantém o controle granular.
- **`feriados` e `usuarios`/`usuario_escopos`** — São casos mais simples (só admin + leitura/proprio). Mesmo padrão aplicado por consistência.
- **Comportamento RLS preservado** — Mudança é refactor de **forma**. Mesma lógica, só consolidada. Mas é sensível: testar cada perfil pós-aplicação é obrigatório.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-05-12-categoria-pts-alias"></a>

### 2026-05-12 — Alias de pontuação por categoria (migração 013)

**Resultado registrado:** Nova coluna `categorias_produto.categoria_pts_id` (FK opcional para si mesma) — declara "use a pontuação da categoria X".

- **PORTABILIDADE não recebe alias.** Em `Tabelas.xlsx` ela aponta para 4 alvos com PTS diferentes (CONSIG / CONSIG BMG / CONSIG C6 = 1,0; CONSIG Itau = 0,5). A granularidade real é por `Tabela`, não por categoria — o alias por categoria não representa isso fielmente. Mantemos lookup direto; o operacional continua inserindo a linha por mês. Se virar problema recorrente, reabrir.
- **Linha direta tem prioridade sobre alias.** Isso é intencional: permite cadastrar uma linha em `pontuacao` para SAQUE num mês específico com PTS diferente de CARTAO sem precisar remover o alias.
- **`is_fallback` mantém semântica estrita.** Não usamos esse flag para sinalizar uso de alias — alias é estrutural, não fallback. Se quisermos expor "esta linha veio do alias" em algum futuro, deveria ser um campo separado (`via_alias`, `categoria_origem`).
- **`conta_pontuacao` continua sendo o da categoria do contrato**, não do alias. Importante: CARTAO tem `conta_pontuacao=false`, mas SAQUE tem `conta_pontuacao=true`. O contrato SAQUE apenas **lê o PTS** de CARTAO via alias; a regra "zerar pontos quando `conta_pontuacao=false`" continua olhando o flag do contrato (SAQUE → não zera). Comportamento preservado.
- **Não tocamos `consolidar_dados`/`carregar_pontuacao_efetiva`.** A migração é transparente para o cliente: o `df_pontos` agora vem com as linhas adicionais (SAQUE, SAQUE_BENEFICIO, SUPER_CONTA) com `pontos` herdadas — sem nenhuma mudança de código Python.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-05-12-dashboard-pontuacao"></a>

### 2026-05-12 — Dashboard de Pontuação (página dedicada)

**Resultado registrado:** Novo módulo `src/dashboard/kpis/pontuacao.py` com: `calcular_pontos_em_analise` — soma `VALOR × PTS` em contratos em análise. `calcular_pontos_cancelados` — total de pts cancelados + % perda (a UI exibe só % perda por escolha de produto).

- **Peso é realizado no mês corrente** (não histórico/ideal). Validação: o usuário confirmou que cada período tem apuração de pesos própria. Consequência: a meta diária por produto MIX flutua à medida que a composição do mês muda.
- **% atingimento por produto MIX = pontos_produto / (Meta_Prata × peso) × 100**. Não criamos meta de pontos por produto na tabela `metas_produto`; a fatia da Prata é particionada dinamicamente pelo peso realizado.
- **Cancelados em pontos não aparecem na UI** — exibimos apenas `% perda` (mesma quantidade do dashboard de vendas). O total em pts é calculado e fica disponível no dict caso seja útil depois.
- **Aceleradores continuam visíveis** na seção de prioridades (reuso de `render_prioridades_aceleradores` de `prioridades_acao`), porém em **quantidade**. Eles têm `conta_pontuacao = False` por categoria → não somam em `total_pontos`, `Meta Prata/Ouro`, projeções nem na Meta diária do MIX. Decisão consciente do usuário: manter contexto operacional sem interferir nas métricas de pontuação.
- **Tabs internas não vêm para a pontuação** nesta fase. A página de Pontuação é só Home (cards principais + contexto + MIX + Para Onde Estamos Indo + Prioridades). Possível fase 2.
- **Refatoração minimalista no `app.py`**: optei por *não* extrair o miolo de `main()` para `pages/dashboard_vendas.py`. Em vez disso, o dispatch para pontuação acontece via `if ... return` logo antes do bloco de cards de vendas — princípio "mudar só o que a tarefa pede". Reaproveita 100% do pipeline de loaders/RLS/cache existente.
- **Cache de KPIs em `session_state`** já existente é compartilhado pelas duas views: como `kpis_gerais` já calcula `total_pontos`, `meta_prata`, `meta_ouro`, `projecao_pontos`, `perc_proj`, etc, a página de Pontuação só precisa derivar KPIs adicionais (em análise e cancelados em pts, médias e MIX/prioridades), que são leves.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-05-15-plano-meta-capped-realizado-elegivel"></a>

### 2026-05-15 — Plano: Meta Capped (Realizado Elegível) nos cards principais

**Resultado registrado:** Trocar o cálculo dos KPIs **% Meta Atingida**, **% Projeção** e **Falta para Meta** (cards principais do dashboard) de uma comparação "soma de realizado ÷ soma de metas" para uma comparação **Realizado Elegível ÷ Meta Total**, onde o realizado de cada produto é **limitado (capped) à própria meta** antes de somar.

- **Card de Pagos (R$):** continua mostrando faturamento **bruto** (com superávit) e projeção bruta. O capping só alimenta os cards de **% Meta** e **Falta**.
- **SAQUE / produto sem meta:** fora do cálculo de % Meta e Falta. No card de Pagos, soma normalmente.
- **Projeção do % Meta:** capping aplicado por produto **antes** de somar a projeção, espelhando a regra do realizado.
- **Produto novo sem meta cadastrada:** segue a mesma regra do SAQUE (excluído do % Meta e Falta) até que receba meta.
- **"Quanto falta":** mantém um único valor agregado no card. A responsabilidade de "onde focar" continua nos cards por produto/mix existentes (não duplicar detalhamento aqui).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-05-20-plano-rls-anon-jwt"></a>

### 2026-05-20 — Plano: migrar app de `service_role` para `anon` + JWT/GUC

**Resultado registrado:** Sair do modelo atual (cliente Supabase singleton com `service_role` bypassando RLS, autorização aplicada apenas em pandas via `src/dashboard/rls.py`) para um modelo onde: O app usa apenas a chave `anon`. Cada requisição carrega contexto do usuário logado, lido pelas policies RLS já existentes em `database/schema.sql`.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-05-21-pagamentos-online"></a>

### 2026-05-21 — Pagamentos Online (extrator DNA)

**Resultado registrado:** Migration `014` cria: `lojas.codigo_dna TEXT UNIQUE` — chave de ligação 1:1 com a coluna `Loja` do extrator (mesmo valor de `CÓDIGO` no `Codigo Lojas Help.xlsx`). Coluna aditiva, não toca consumo existente. Tabela `pagamentos_online` com 14 colunas funcionais + PK `proposta` + `imported_at`. Apenas leitura RLS para `admin`/`gestor` (demais perfis fail-closed por ausência de policy).

- **Coluna em `lojas` em vez de tabela bridge separada.** Os códigos batem 1:1 com o cadastro existente — bridge seria cerimônia sem ganho. Antecipa futuro acesso à API DNA online (terá o mesmo identificador). Risco mitigado: coluna é estritamente aditiva, `UNIQUE` permite `NULL` em lojas sem contraparte DNA.
- **Status/Situação/Agrupamento ficam na tabela, não só na ingestão.** O usuário pediu "aplique o filtro" mas também "inclua essas colunas". Mantê-las na tabela permite evoluir a regra de "pago online" sem mexer no angry-man, e abre espaço para futuras visões (pendentes/em análise) com o mesmo backing store.
- **Regra de "pago" + dedup vivem na view, não no Python.** Evita lógica espalhada entre Python e SQL. Trocar `'PAGO AO CLIENTE'` ou ajustar o triplo filtro é uma migração SQL focada.
- **DELETE+INSERT atômico por upload (em vez de upsert por `proposta`).** Propostas que **saem** do extrator (cancelamentos retroativos) precisam sumir; upsert as deixaria presas. O CSV é cumulativo, então substituir tudo não perde dado da fonte. Usamos `DELETE` em vez de `TRUNCATE` porque o lock é por linha (não bloqueia leitores do dashboard) — a diferença de performance é desprezível para o volume da tabela (~500-700 linhas). Tudo dentro de `BEGIN; DELETE; INSERT; COMMIT;` para garantir all-or-nothing.
- **Limpeza de fim de dia separada do consolidado.** Na versão anterior eu vinculei o TRUNCATE de fim-de-ciclo ao momento em que o consolidado D+1 entra em `contratos`, mas isso introduz race condition se a ordem inverter (consolidado atrasa, primeiro upload de D+1 entra antes, e aí o "TRUNCATE pós-consolidado" wipea o que acabou de ser inserido). Decisão revisada: a limpeza vira uma operação **diária** (manual ou cron 23:59), independente do consolidado. Garante que o dashboard de manhã não mostre os pagamentos de ontem com aparência de hoje.
- **Fase inicial 100% manual.** Operador sobe os CSVs no angry-man várias vezes ao dia e clica em "Limpar" ao fim do expediente. Automação (cron horário + cron diário) vira fase 2 depois que o fluxo manual estiver estável.
- **Pré-validação de linhas mínimas no angry-man.** Sem isso, um CSV corrompido/vazio dispararia DELETE+INSERT com 0 linhas — wipe silencioso. Threshold inicial: 50 linhas (ajustar conforme baseline observado).
- **Advisory lock no upload** (`pg_advisory_xact_lock`). Dois operadores clicando "Upload" simultaneamente não causam corrida — o segundo espera o primeiro.
- **TTL do loader: 5min.** Ciclo de ingestão é horário; 5min garante que o dashboard reflita a importação mais recente rapidamente sem hammering no Supabase.
- **RLS na tabela apesar de gating estar na UI.** A UI já esconde a aba para perfis sem permissão, mas a tabela precisa de RLS para fechar a porta caso alguém consulte via Supabase REST diretamente. Padrão idêntico ao usado em `contratos`.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-05-22-migration-016-aplicada"></a>

### 2026-05-22 — Migration 016 aplicada e validada

**Resultado registrado:** Migration `016_pagamentos_online_filtro_simples.sql` aplicada no Supabase de produção. Smoke test bateu com o esperado: 65 propostas, R$ 80.934,66 (17 Antecipação em Conta + 48 Crédito na Conta).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-05-22-migrations-014-015-aplicadas"></a>

### 2026-05-22 — Migrations 014 e 015 aplicadas em produção

**Resultado registrado:** As migrations da feature de Pagamentos Online foram aplicadas no Supabase de produção: `database/migrations/014_pagamentos_online.sql` — coluna `lojas.codigo_dna`, tabela `pagamentos_online`, view `v_pagamentos_online_efetivo` (já com o filtro simplificado `Agrupamento='Paga'` da entrada [2026-05-22-pagamentos-online-filtro-simples](2026-04-a-07-consolidado.md#2026-05-22-pagamentos-online-filtro-simples)). `database/migrations/015_fn_pagamentos_online.sql` — RPCs `fn_pagamentos_online_replace` e `fn_pagamentos_online_clear`.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-05-22-pagamentos-online-filtro-simples"></a>

### 2026-05-22 — Pagamentos Online: simplificação do filtro

**Resultado registrado:** View `v_pagamentos_online_efetivo`: removidas as condições `status='Concluída'` e `situacao='Concluída'` do `WHERE`. Resta `agrupamento='Paga'` + dedup vs consolidado.

- **Editei a migration 014 in-place em vez de criar nova.** A migration está untracked e o progress de 2026-05-21 marca "[ ] Aplicar a migration 014 no Supabase" como pendente — ela ainda não foi aplicada em produção. Editar in-place evita poluir o histórico com uma migration corretiva já no commit inicial. Se já tivesse rodado em prod, o caminho seria migration 016 com `CREATE OR REPLACE VIEW`.
- **Colunas `status` e `situacao` permanecem na tabela.** Mesma justificativa do progress anterior: preservam espaço para visões futuras (pendentes, em análise) sem exigir mudança no ingestor.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-05-22-pagamentos-online-migration-016"></a>

### 2026-05-22 — Pagamentos Online: migration 016 (correção do caminho)

A 014 aplicada não devia ser editada in-place. A simplificação foi feita na 016; o registro posterior de 22/05 confirmou aplicação e smoke test: 65 propostas e R$ 80.934,66. As duas pendências desta etapa foram encerradas.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-06-01-portabilidade-alias-banco-e-meta-encerrada"></a>

### 2026-06-01 — Portabilidade herda pts do CONSIG por banco + fix mensagem "Meta atingida" no período encerrado

**Resultado registrado:** **kpi_cards_reforma.py**: refatorada a derivação das mensagens. `meta_atingida = total_vendas >= meta_mix` virou a fonte da verdade, e `periodo_encerrado = du_restantes <= 0` passou a ser estado explícito. Quatro ramos: sem meta / meta atingida / período encerrado sem atingir / em curso com gap. `msg_fechamento` flexiona "Fechamos" (passado) vs "Fecharemos" (futuro) conforme o período.

- **Resolver Portabilidade em código, não via tabela `pontuacao`** — a migration 013 (alias categoria→categoria) explicitamente deixou Portabilidade fora porque o diferencial é `BANCO` (granularidade maior que categoria). Estender a migration 013 exigiria suporte a alias bank-conditional. Override em loaders é o mais leve e funciona retroativamente para todos os meses históricos sem depender de inserção manual em `pontuacao`.
- **`CONSIG_PRIV` excluído do mapping** — usuário confirmou que Privado é produto distinto e não se aplica a portabilidade; só BMG/C6/Itaú entram.
- **Bancos não mapeados ficam com 0** — preferi falhar visível (diagnóstico mostra) em vez de adotar fallback silencioso para qualquer CONSIG default. Se surgir banco novo, alguém vai notar.
- **`categoria_codigo` mantida como `'PORTABILIDADE'`** — identidade do produto não muda; só a pontuação herda. Isso preserva o comportamento dos relatórios que agrupam por categoria.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-09-bump-deps-shimmer"></a>

### 2026-06-09 — Bump de dependências (streamlit/supabase/numpy) + `:shimmer[]` nos loadings

**Resultado registrado:** `requirements.txt`: `numpy` `2.4.4` → `2.4.6` (só bugfix, sem features) `streamlit` `1.56.0` → `1.58.0`

- **Streamlit 1.57 troca o servidor Tornado → Starlette/Uvicorn.** É a única mudança estrutural do salto. Verificado que o código **não** usa `_get_websocket_headers` (removido) e que os `st.plotly_chart` já usam a API nova `width="stretch"` (params deprecados foram removidos). Por isso o upgrade foi transparente. Novas deps transitivas: `starlette`, `uvicorn`, `httptools`, `python-multipart`, `itsdangerous`.
- **Retry automático de erros CloudFlare no PostgREST (supabase-py 2.29).** Ganho de confiabilidade nas leituras do Supabase — **ativo sem mudança de código**.
- **`.select()` chaining em writes (supabase-py 2.30) NÃO adotado** — não há padrão write-then-read no código (o único insert ativo, `feriados_mgmt._adicionar_feriado`, é fire-and-forget).
- **`:shimmer[]` aplicado dentro do helper `_upd_status`**, não em cada call site — mantém os call sites limpos e garante consistência. `st.status`/`st.spinner` suportam as diretivas do `st.markdown` (confirmado nos docstrings da lib instalada).
- **`matplotlib` só é usado nos relatórios PDF** (`src/reports/pdf_charts.py`), não no dashboard ao vivo. Features da 3.10 (paleta `petroff10`, colormaps `berlin/managua/ vanimo`) ficam como melhoria cosmética opcional dos PDFs — não adotadas.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-12-reconquista-v2"></a>

### 2026-06-12 — Reconquista v2 (novo layout + regras por status)

**Resultado registrado:** **Tabela nova `reconquista`** (migration 028), 1 linha por `co_adesao`, com `status`, datas (dt_fim_relacionamento, dt_macica, dt_dna, dt_producao), origem/hierarquia e `link_aceite`. `nu_matricula` **não** é armazenada (LGPD).

- **EFETIVADA** ⟺ `dt_macica > dt_fim_relacionamento`.
- **PROMESSA** ⟺ (`dt_dna > dt_fim_relacionamento` **ou** `dt_producao > dt_fim_relacionamento`, exceto antecipação) e não-efetivada.
- **SEM RECONQUISTA** ⟺ caso contrário.
- **Apuração mensal por `dt_fim_relacionamento`** com **defasagem de 1 mês**: o mês de apuração M exibe os contratos com `dt_fim` em M-1. Ex.: apuração Jun/2026 → dt_fim Mai/2026 (0/33/288). Apuração Mai → Abr (36/23/249).
- **Meta = 30%** (taxa = EFETIVADA / total).
- **Confiar em `de_status_reconquista` do arquivo** em vez de recalcular no banco — as regras de data reproduzem a coluna com 100% de match; o banco é a fonte. As datas ficam guardadas para auditoria/recálculo.
- **Tabela nova em vez de truncar `reconquista_snapshot`** — o modelo v1 (snapshots por envio + flags + maciças) não mapeia no novo (1 linha, 3 estados). Tabela limpa evita ALTER/mistura de modelos.
- **Defasagem aplicada no loader** (não na view) — a view expõe o mês real de `dt_fim`; o loader mapeia mês de apuração → mês anterior. Mantém a view reutilizável.
- **KPIs/por_loja derivados em pandas** (≤1621 linhas) a partir de `v_reconquista` — cards e tabela vêm da mesma fonte (consistência) e evita uma 2ª view agregada.
- **EFETIVADA "zerada" em Mai (apuração Jun) é esperado** — depende de `dt_macica > dt_fim`; quando a maciça desses contratos virar (novo `dt_macica` no próximo export), eles migram para EFETIVADA.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-16-metas-rls-desacoplado-de-contratos"></a>

### 2026-06-16 — Total de metas desacoplado da presença de contratos

**Resultado registrado:** `aplicar_rls_metas` agora é **ciente do perfil** (espelha `aplicar_rls`): `admin`/`gestor` → metas sem filtro; `gerente_comercial` → filtra por `REGIAO`;

- **Filtro `ativo` só no mês corrente** — filtrar pelo `ativo` atual no histórico apagaria retroativamente metas de lojas que fecharam depois. Decisão explícita do usuário: histórico mantém todas; mês corrente só ativas.
- **RLS de metas via escopo de perfil, não via contratos** — usar "lojas com contrato" como proxy do escopo era a origem do bug. Loja ativa no escopo deve contar a meta mesmo sem vendas (ex.: loja inaugurada ontem).
- **Coluna `REGIAO` nas metas é segura para os totais** — os KPIs globais somam colunas nomeadas (`META_PRATA`, `CNC`, ...) em `kpis/gerais.py`, não somam o DataFrame inteiro; a coluna string não entra em nenhuma soma.
- Caso inverso confirmado: **DIGITAL** é ativa, tem contratos e **nenhuma meta** → continua na produção com meta 0 (não é afetada; metas só listam lojas com meta cadastrada).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-17-reconquista-previa-proxima-apuracao"></a>

### 2026-06-17 — Reconquista: bloco-prévia da próxima apuração

**Resultado registrado:** `loaders.py`: novo helper `_mes_apuracao_seguinte` (rollover dez→jan).

- **`ref` da prévia = o próprio mês selecionado.** A apuração `M` exibe `dt_fim` de `M-1` (defasagem); logo a apuração `M+1` exibe `dt_fim` de `M`. Portanto a prévia busca o mês selecionado como `ref` direto, sem reusar `_mes_apuracao_anterior`.
- **Visibilidade = "sempre que houver dados"** (escolha do usuário): a prévia só renderiza se `total > 0` na esteira. Trade-off aceito: em meses históricos a "prévia" pode coincidir com uma apuração já fechada.
- **Card de Efetivadas adaptativo.** Como `EFETIVADA` depende de `dt_macica > dt_fim`, na esteira ela tende a 0. O card mostra "consolida após a virada da maciça" quando `efet == 0` e o percentual normal quando já há valor (caso histórico).
- **Sem variação "vs período anterior" na prévia** — comparar mês parcial (acumulando) com mês fechado seria enganoso. (Os cards principais mantêm essa variação via `promessas_anterior`.)
- E501 (line-too-long) não é enforced pelo ruff do projeto; mantido o padrão de linhas longas em HTML inline já presente no arquivo.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-18-consultor-id-vs-nome-riscos"></a>

### 2026-06-18 — Consultores: gap id × nome e riscos de consistência

**Resultado registrado:** Verificar como o projeto trata consultores, dado que a informação fica em uma **tabela separada** (`consultores`). Levantar riscos de consistência.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-06-18-design-patterns-reuso-manutencao"></a>

### 2026-06-18 — Design patterns: reuso e manutenção

**Resultado registrado:** **#3 Dirs legados removidos:** `data_processing`, `reports`, `analysis` — tinham 0 `.py` (só `__pycache__` órfão do pipeline de relatórios já removido); zero imports.

- **Builders de ranking preservam diferenças por função.** Não unifiquei tudo num único `_ranking_base` com flags porque cada ranking difere em colunas (REGIAO sim/não, drop de Qtd/Meta, coluna de ordenação). Helpers pequenos + composição mantêm a saída idêntica sem regressão (travada pelos 19 testes).
- **`_card_contexto` só cobre os cards do Reconquista.** Os outros sites `mg-kpi-context` **não** são duplicatas: `render_kpis_contexto` não aplica `.replace(",",".")` (mesclar mudaria formatação numérica); `render_cards_produto_mix`/`render_cards_aceleradores` usam `style` de container customizado. Forçá-los no helper mudaria saída ou super-generalizaria.
- **Verificação sem runtime.** `app.py` e os cards UI não têm teste de runtime (precisam de Streamlit+Supabase). Mitigação: extrações puras verificadas por equivalência byte-a-byte (cards) + `import`/AST smoke (app.py) + suíte (75 testes). Mudanças foram conservadoras por isso.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-18-metas-regionais-desacopladas-de-contratos"></a>

### 2026-06-18 — Metas regionais desacopladas da presença de contratos

**Resultado registrado:** `kpis/regioes.py`: novo helper `_metas_da_regiao(df_metas, regiao, lojas_regiao)`. Quando o DataFrame de metas traz a coluna `REGIAO` (caso de produção, após `_fetch_metas`/`_fetch_metas_produto`), recorta por `REGIAO == regiao` (desacoplado de contratos). Quando **não** traz `REGIAO`, cai para o proxy antigo `LOJA.isin(lojas_com_contrato)`. Aplicado em 3 pontos: `calcular_kpis_por_regiao`, `calcular_heatmap_regiao_produto` e `calcular_kpis_por_produto_regiao`.

- **Fallback por contratos preservado.** O helper só usa `REGIAO` quando ela existe. As fixtures de teste (`df_metas_lojas`, `df_metas_produto_lojas`) **não** têm `REGIAO`, então os testes existentes seguem pelo caminho antigo e continuam verdes — a mudança é retrocompatível e só altera o comportamento em produção, onde as metas carregam `REGIAO`.
- **Código morto removido (com confirmação do usuário).** `regioes.py` tinha duas funções públicas sem nenhum caller na app — só referenciadas por testes: `calcular_ranking_regioes` (rankings regionais por **pontos**) e `calcular_media_producao_regiao`. Git confirma que ambos os callers foram apagados no commit `a049c17` ("replace points-based rankings with value/quantity metrics"); a aba regional viva usa `calcular_kpis_por_regiao` / `calcular_kpis_por_produto_regiao` (baseadas em valor/%). Removidas as duas funções + suas classes de teste (`TestCalcularRankingRegioes`, `TestCalcularMediaProducaoRegiao`) + o import `excluir_supervisores` (que ficara órfão). Suíte caiu de 79 → 75 testes, ruff limpo.
- **Achados do review refutados pelo schema (não tocados):**
- *Inner join derrubaria metas órfãs no histórico* — `metas.loja_id` é `NOT NULL REFERENCES lojas(id) ON DELETE CASCADE`; `lojas!inner` nunca derruba linha que o left join manteria (no histórico, sem filtro `ativo`).
- *Meta por consultor seria soma de todos os consultores da loja* — a tabela `metas` não tem coluna de consultor; a UNIQUE `(periodo_id, loja_id, produto, escopo, nivel)` garante 1 linha CONSULTOR por (loja, produto). O pivot por LOJA é identidade.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-23-filtro-gestao-consultores"></a>

### 2026-06-23 — Filtro de Gestão (consultores por faixa de valor pago)

**Resultado registrado:** **Camada de KPI** (`src/dashboard/kpis/gestao.py`): `PRODUTOS_GESTAO` — mapa produto → `categoria_codigo` derivado de `PRODUTOS_DASHBOARD` (MIX global), com duas diferenças: FGTS e Ant.Ben. ficam **separados** (não agregados) e o 13º (`CNC_13`) fica **de fora** desta visão. `vendas_mix_por_consultor(df, df_sup)` — tabela por consultor com o VALOR pago em cada produto + `Total`. Considera apenas `VALOR > 0`, exclui supervisores (via `excluir_supervisores`) e mantém `Regiao`/ `Loja` quando presentes. Espera `df` **já filtrado por RLS** (não faz query nem RLS aqui).

- **FGTS e Ant.Ben. separados (vs. agregados no MIX global)** — a gestão precisa medir cada um isoladamente; por isso `PRODUTOS_GESTAO` desmembra o grupo "FGTS/Ant.Ben./13º" do `PRODUTOS_DASHBOARD`. Os demais produtos continuam **derivados** de `PRODUTOS_DASHBOARD` para não divergir da taxonomia global.
- **13º (`CNC_13`) fora da visão** — decisão de escopo: não entra em nenhuma coluna nem no `Total` por enquanto (ver follow-up).
- **RLS aplicado fora da camada de KPI** — `vendas_mix_por_consultor` recebe o `df` já filtrado por RLS em `app.py` (`df_f`/`df_sup_f`), seguindo a separação de responsabilidades do projeto: o `gerente_comercial` vê apenas as próprias regiões sem lógica de RLS acoplada à aba.
- **Filtro combinado por E (não OU)** — critérios de produtos distintos são interseção: um consultor só aparece se atender a **todos**. Modo "menor" usa `<` (exclusivo) e "entre" usa `between` (inclusivo) — assimetria intencional para o caso de uso "abaixo de X".
- **Foco por produto na UI** — ao selecionar produtos, a tabela esconde as colunas dos demais produtos e o `Total`, reduzindo ruído; sem seleção, mostra a visão geral completa.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-25-cancelados-contencao-redigitacao"></a>

### 2026-06-25 — Contenção de cancelados redigitados + assertividade

**Resultado registrado:** Nova RPC `obter_cancelados_classificados` (migration 032) classifica cada cancelado em `redigitada` / `recuperada` / `liquido` via matching por nome + `categoria_codigo` em janela de 7 dias. Retorna as colunas da RPC antiga + `classificacao`.

- **Modelo de acesso (corrigido):** o dashboard lê em **escopo completo** (cliente Supabase único, sem GUC por usuário) e filtra por perfil **client-side** via `aplicar_rls(df)`. Logo a classificação SQL é **global** (cross-consultor detectado) e **não** precisa de `SECURITY DEFINER` — a RPC `SECURITY INVOKER` basta. (Caveat anterior, de que consultor só via os próprios, estava incorreto.)
- **Oportunidades perdidas:** coluna `recuperada_outro` na mesma RPC marca cancelados cuja venda foi capturada por outro consultor. Seção "Oportunidades perdidas" (qtd + valor, anônima) só no escopo consultor; não altera líquidos.
- **Matching no SQL, não no Python** — o nome do cliente (PII; CPF não é armazenado por segurança) **nunca sai do banco**; só a `classificacao`/flag.
- **`obter_contratos_cancelados` (RPC antiga) ficou intocada** e agora está **sem uso** — sinalizada para o usuário decidir remover (não removida unilateralmente).
- **Fórmula de assertividade** (`1 − redigitadas/total_propostas`) **confirmada pelo usuário** — retorna o percentual de assertividade. Denominador é aproximado por janelas de carga distintas (pagos por período de pagamento × cancelados por `data_cadastro`).
- Anchor da janela = `data_cadastro` (digitação), conforme alinhado.
- `obter_contratos_cancelados` (RPC antiga) **mantida por ora e documentada para remoção futura** em [data-layer.md](../data-layer.md).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-25-detalhes-cards-kpi"></a>

### 2026-06-25 — Funções puras de detalhamento (drill-down) dos cards de KPI

**Resultado registrado:** Novo módulo `src/dashboard/kpis/detalhes_cards.py` com funções puras: `_projetar(valor, du_decorridos, du_totais)` — projeção linear; `du_decorridos<=0 → 0.0`. `_aplicar_conta_valor(df)` — zera VALOR de linhas `conta_valor=False` sem alterar a contagem (`None`/ausente → trata como True).

- **Médias padronizadas com base única** — `Média = total_do_grupo / qtd_distinta_no_grupo` e `Média DU = Média / du_decorridos`, sempre com a MESMA base. NÃO replica a divergência de `render_kpis_contexto` (`src/dashboard/ui/kpi_cards_reforma.py:213-219`), que usa `num_lojas` com fallback default `1` (mascara zero) misturando bases. Aqui `Qtd Base` é a contagem distinta real e `du_decorridos<=0 → Média DU = 0` (sem fallback).
- **Variação da digitação na QUANTIDADE** — qtd é a métrica central. `Var. %` trata 1ª linha (sem anterior) e divisão por zero (anterior=0) como `0.0` (replace inf→0, fillna 0). `valor_digitado` é informativo, sem variação própria.
- **Digitação diária usa valor BRUTO do RPC** — NÃO aplica `conta_valor` (a regra de `conta_valor` vale só para breakdowns de análise/cancelados/médias, que vêm dos dfs de contratos).
- **Quantidade conta só `VALOR > 0`** — espelha `calcular_kpis_por_produto`; assumido como a definição canônica de "quantidade" também nos breakdowns de detalhe.
- **Reaproveitamento sem projeção** — é composição de quantidades/valores (semântica migrations 032/033), não série temporal projetável.
- **`fillna("OUTROS")` na dimensão** — agrupamentos por `grupo_dashboard`/`REGIAO` com nulos não somem; viram bucket "OUTROS".

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-25-rls-server-side-contratos-divergencia"></a>

### 2026-06-25 — RPC obter_digitacao_diaria + divergência doc×código sobre RLS de `contratos`

**Resultado registrado:** Migration **035** com `obter_digitacao_diaria(INTEGER, INTEGER)`: Lê `public.contratos` **direto** (não as views): a visão precisa de toda linha do mês em qualquer status; `v_contratos_dashboard` é pagos-only e as demais views excluem linhas. Janela = **mês-calendário** (mês vigente → dia a dia até `current_date`; histórico → mês inteiro até o último dia). NÃO usa a janela móvel de 30 dias da migration 003.

- **Por que ler `contratos` direto e não criar view?** Criar uma view nova seria objeto estrutural adicional para uma agregação trivial; as views existentes filtram por status e perderiam linhas. Ler a tabela direto + `GROUP BY` é o caminho mínimo.
- **Por que sem vazamento mesmo sem dimensão de perfil no retorno?** A RPC é `SECURITY INVOKER`, então ao ler `public.contratos` **herda** a policy `pol_contratos_select` (migration 011, baseada em `obter_perfil_atual()` / `obter_usuario_atual_id()`). O agregado já sai filtrado pelo perfil do chamador no servidor — o `COUNT`/`SUM` só enxerga as linhas que a policy libera.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-26-cancelados-cards-pivots"></a>

### 2026-06-26 — Página "Cancelados": cards por Região + pivots (mesma lógica do Em Análise)

**Resultado registrado:** `detalhe_cancelados_pivot(df, linha, coluna)` (kpis): filtra líquidos via `separar_cancelados_liquidos` e reusa o pivot genérico `detalhe_analise_pivot`.

- **Farol INVERTIDO em cancelados** (`maior_e_melhor=False`): ficar ACIMA da média de cancelamento é RUIM. `_farol_html` troca só emoji/cor verde↔vermelho (#10A37F ↔ #EF4444); a descrição "Acima/Abaixo da média" permanece factual e o 🟡 "Na média" não muda.
- **Sem "Último Dia Apurado" nem "Últimos 7 Dias" em cancelados:** não há série diária de cancelados (o RPC de digitação cobre todos os status, não cancelamento), e a `DATA_CADASTRO` do cancelado é o cadastro original (≠ data do cancelamento) — filtrar por ela seria ruído.
- **Pivots de cancelados são só LÍQUIDOS** (redigitadas/recuperadas saem), coerente com `detalhe_cancelados_por_produto/_regiao`. O Reaproveitamento é quem expõe redigitadas/recuperadas e oportunidades perdidas.
- **`detalhe_analise_pivot` é genérico** (pivot de VALOR); o nome mantém o prefixo "analise" por histórico, mas `detalhe_cancelados_pivot` o reusa após filtrar líquidos — não foi renomeado para evitar churn.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-26-cancelados-redig-setbased-036"></a>

### 2026-06-26 — Cancelados: redig set-based (migration 036)

**Resultado registrado:** Nova migration 036 (CREATE OR REPLACE; 034 imutavel, intocada).

- **Por que LEFT JOIN e nao INNER + recompor?** — o final faz `JOIN redig rd ON rd.id = f.id`, exigindo UMA linha por cancelado (inclusive nome vazio). INNER dropparia cancelados sem match e quebraria o join 1:1. LEFT JOIN preserva todos, espelhando o `FROM canc a` da 034.
- **Guarda `nome_norm <> ''` na clausula ON + repetida em `is_redig`** — na ON garante que linhas de nome vazio nao casam nenhum `b` (`bool_or = false`); repetida no `is_redig` para paridade literal com a
- Ambas as rotas dao `false`, sem divergencia.
- **`GROUP BY a.id, a.nome_norm`** — `id` (UUID PK) e unico e determina `nome_norm`; o segundo termo so satisfaz a regra de SELECT fora de agregado. Nao altera cardinalidade (1:1 com canc).
- **Desigualdade ESTRITA `>` em `data_cadastro`** preservada (nao `>=`): um cancelado nunca redigita a si mesmo nem casa empate de data.
- **statement_timeout local de 15s** em vez de afrouxar o global — isola o risco a esta funcao de custo conhecido.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-26-digitacao-detalhe-paginacao"></a>

### 2026-06-26 — "Digitação do Último Dia" parava em 15/06 (truncamento PostgREST)

**Resultado registrado:** `_fetch_digitacao_diaria_detalhe` passou a **paginar** a RPC `obter_digitacao_diaria_detalhe` com `.range(offset, offset+_PAGE_SIZE-1)`, mesmo padrão de `_fetch_contratos_cancelados`.

- **Causa raiz = limite default de 1000 linhas do PostgREST**, não a migração. O agregado diário (035) tem ≤31 linhas e nunca é cortado; o detalhe (037/038) na granularidade dia × região × loja × produto passa de 1000 linhas no mês. Como a RPC ordena por `data_cadastro` ASC, o corte caía exatamente em 15/06 e os dias/regiões posteriores sumiam silenciosamente.
- Por isso o sintoma enganava: parecia problema de migração/RLS, mas migração e RLS estavam corretas. A correção é só no loader (paginação), seguindo convenção já existente — sem tocar SQL nem UI.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-26-digitacao-ultimo-dia-detalhe"></a>

### 2026-06-26 — "Último Dia Apurado" passa a ser DIGITAÇÃO (e bate com o total do dia)

- **Célula do pivot = Valor digitado (R$)** (consistente com os outros pivots; o Total bate com `valor_digitado` do dia).
- **Migração 037** (RPC novo) — o usuário aplica no Supabase.
- Mesma base/janela/segurança do 035 (contratos direto, todos os status, janela mês-calendário, valor bruto, SECURITY INVOKER → herda `pol_contratos_select`), só que agrupando por `(data_cadastro, regiao, grupo_dashboard)`. Dimensões via os mesmos LEFT JOINs de `v_contratos_dashboard` (lojas→regioes, produtos→categorias_produto). LEFT JOIN garante que **a soma do detalhe == agregado** (contratos sem loja/produto caem em NULL → "OUTROS" na UI).
- `carregar_digitacao_diaria_detalhe(mes, ano)` (TTL 15min corrente / 6h histórico) mapeia a saída para o **mesmo formato** que o pivot já consome: `DATA_CADASTRO, REGIAO, grupo_dashboard, VALOR (bruto), qtd_digitada`. **Sem `conta_valor`** (digitação é volume bruto — o pivot não zera nada).
- `render_detalhe_em_analise` ganhou o parâmetro `df_digitacao_detalhe`. O quadro agora faz `filtrar_ultimo_dia(df_digitacao_detalhe)` + `detalhe_analise_pivot(..., "REGIAO", "grupo_dashboard")` (reuso total das funções puras). Renomeado para "Digitação do Último Dia — dd/mm/aaaa".
- **Reuso sem código novo de pivot:** o loader entrega `VALOR`/`REGIAO`/ `grupo_dashboard`/`DATA_CADASTRO`, então `filtrar_ultimo_dia` e `detalhe_analise_pivot` (já testados) servem sem alteração. A ausência de `conta_valor` no df faz `_aplicar_conta_valor` devolver tudo bruto.
- **Último dia vem da digitação, não da análise:** o filtro usa o df de digitação detalhada (mesma base do agregado dos 7 dias), então o dia do pivot == dia mais recente da série.
- **Os demais quadros seguem sobre EM ANÁLISE** — só o "Último Dia" virou digitação (escopo exato do pedido).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-26-drilldown-cards-rls-supervisor-consultor"></a>

### 2026-06-26 — Drill-down dos cards oculto para supervisor/consultor + ajustes na série diária

**Resultado registrado:** **Nova chave de permissão `cards_drilldown`** em `permissions.py` (admin/gestor/gerente_comercial = `True`; supervisor/consultor = `False`).

- **Chave nova `cards_drilldown` em vez de reaproveitar `cards_gerenciais`** — `cards_gerenciais` é intencionalmente `True` para supervisor/consultor (eles veem os cards-resumo) e também porteia a página de Pontuação; repurposá-la teria efeitos colaterais indesejados. Só os **botões** e o **roteamento do drill-down** migraram para a chave nova.
- **Gate em duas camadas (UI + roteamento)** — ocultar o botão não basta: o código já tratava `?card=` forjado como fail-closed, então o gate do query param também foi movido para `cards_drilldown`.
- **Inversão da série é só de exibição** — o `Var. %` continua calculado vs. o dia anterior (ascendente) antes do `iloc[::-1]`, então os percentuais permanecem corretos com o dia mais recente no topo.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-26-em-analise-cards-pivots"></a>

### 2026-06-26 — Página "Em Análise": cards por Região + resumos em pivot

**Resultado registrado:** `detalhe_analise_pivot(df, linha, coluna)` — pivot de VALOR (`pivot_table` sum) com coluna `Total` (soma da linha) e linha `Total` (soma da coluna). Aplica `conta_valor`, nulos viram `OUTROS`, colunas/linhas ordenadas alfabeticamente com `Total` por último.

- **Formato das tabelas-resumo:** pivot/matriz (Região nas linhas × produto ou banco nas colunas, com coluna e linha de Total) — não lista longa.
- **Dimensão das linhas:** por **Região** (coerente com os cards do topo e seguro em qualquer perfil; consultor-level fica para depois).
- **"Resumo do último dia apurado" (DIGITAÇÃO d-1):** usa **contratos em análise** filtrados pelo último `DATA_CADASTRO` — não digitação total (o RPC de digitação só entrega agregado diário, sem quebra por dimensão).
- **Pivot é padrão novo de renderização** (matriz com Totais), sinalizado e centralizado em `detalhe_analise_pivot` — `exibir_tabela` já aceita qualquer df, então o pivot só precisa marcar as colunas de moeda.
- **Farol da Região compara VALOR vs. a MÉDIA de Valor entre as regiões** (não Média DU), porque o KPI principal do card é o Valor e "a média" = média dos valores exibidos. Reusa `_calcular_indicador_media` (`ui/kpi_cards_reforma.py`, banda de ±10%) para manter o mesmo critério de farol dos cards de produto.
- **`ultimos_dias` corta só a EXIBIÇÃO**: a `Var. %`/`Var. Qtd` continua calculada sobre a série completa e a "Projeção do mês" usa o acumulado do **mês inteiro** (computado antes do `tail`), não a janela de 7 dias.
- **`detalhe_analise_por_produto` continua existindo** (e testada) no módulo de KPIs; apenas saiu do import da página, pois a tabela longa "Por Produto" foi substituída pelo pivot. Não foi removida.
- **"Último dia apurado" e "Análise por Produto" são o MESMO pivot** (Região × produto), diferindo só pelo filtro de data — espelha a imagem (DIGITAÇÃO d-1 e ANALISE têm produtos nas colunas).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-26-medias-cards-fechamento"></a>

### 2026-06-26 — Páginas de Média (Consultor/Loja): cards por Região + fechamento das 4 telas

**Resultado registrado:** Aplicar o padrão cards-por-Região às duas páginas restantes de drill-down (Média por Consultor / Média por Loja), fechando as 4 telas. Continuação de [2026-04-a-07-consolidado.md#2026-06-26-cancelados-cards-pivots](2026-04-a-07-consolidado.md#2026-06-26-cancelados-cards-pivots).

- **KPI principal do card = Média (não Valor):** a página é sobre médias, então o headline é a Média por consultor/loja. O Total da região vai no sub. Por isso foi criado `_render_cards_regiao_medias` (estrutura de colunas difere de `_render_cards_regiao`: tem `Qtd Base`/`Média`, não tem `Quantidade`/`Projeção`).
- **Sem pivot nas médias:** o pivot existente é soma de VALOR (Região × dim); não representa "média" (exigiria contagem distinta por célula). O resumo por produto fica como **tabela** — coerente com "cards + algumas tabelas".
- **`base_plural` derivado de `base`** dentro de `_render_detalhe_medias` ("consultores"/"lojas") — sem mudar a assinatura das funções públicas.
- **Refactor de DRY:** extraídos `_card_regiao` (skeleton do card) e `_fileira_cards` (container flex com `margin-bottom`), reusados pelos dois renderizadores de cards.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-26-padronizacao-datas-ddmmaaaa"></a>

### 2026-06-26 — Padronização de datas para dd/mm/aaaa

**Resultado registrado:** A camada de exibição já estava **quase toda** em dd/mm/aaaa: toda coluna de data exibida em tabela passa por `exibir_tabela` → `_exibir_dataframe` → `_formatar_dataframe_br`, que formatava colunas `datetime64` (inclusive tz-aware) para dd/mm/aaaa. Demais pontos (header, cards de pagamentos online) formatam à mão.

- `ui/charts.py`: hovertemplates usam `%{x|%d/%m}` (sem ano).
- `tabs/evolucao.py:40`: `strftime("%d/%m")` (anotação, sem ano).
- `feriados_mgmt.py`: `strftime("%A")` → dia da semana em inglês (locale), não é formato de data mas é inconsistente.
- Caminho AG Grid (`_build_aggrid_options`) não formata datas; hoje **inerte** (nenhum caller usa `usar_aggrid=True`).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-29-cancelados-cliente-norm-039"></a>

### 2026-06-29 — Cancelados: coluna gerada cliente_norm (migration 039)

**Resultado registrado:** Nova migration 039 (CREATE OR REPLACE da RPC; 034/036 imutaveis, intocadas).

- **Por que coluna gerada STORED e NAO indice funcional?** — a normalizacao aparece na SELECT-list dos CTEs e o matching e hash-join CTE<->CTE. O planner do PostgreSQL nao usa indice de expressao para evitar recomputar uma expressao da SELECT-list nem para joins entre CTEs. Indice funcional daria ganho ~zero; a coluna materializada elimina o regexp por linha em runtime.
- **Trade-off aceito (lock):** adicionar coluna gerada STORED reescreve a tabela `contratos` (lock ACCESS EXCLUSIVE, escritas bloqueadas durante a operacao). Confirmado com o usuario; aplicar em janela de baixo movimento / fora do ETL. `IF NOT EXISTS` torna idempotente.
- **`v_pontuacao_efetiva` (CROSS JOIN) NAO foi tocada** — auditoria mostrou que o app usa a RPC `obter_pontuacao_periodo`, nao a view; a mencao no `app.py` e docstring desatualizada. Possivel objeto morto (ver follow-ups).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-29-digitacao-detalhe-rls-e-janela"></a>

### 2026-06-29 — Digitação detalhe: fix de escopo RLS na série 7 dias + janela recente

**Resultado registrado:** **R1 (RLS):** a série "Últimos 7 Dias" passa a derivar de `_agregar_digitacao_diaria(df_digitacao_detalhe)` — o detalhe JÁ recortado por `aplicar_rls` em `app.py`. Mesmo escopo do pivot "Último Dia" ao lado. Removido o param `df_digitacao` de `render_detalhe_em_analise` e o uso de `carregar_digitacao_diaria` (import órfão removido de `app.py`).

- **Janela = 14 dias** cobre com folga os 7 dias-com-dado exibidos + 1 dia-base da Var. % incluindo fins de semana. Tunável (constante no loader). Ressalva: escopo dormente há >14 dias mostraria Último Dia / 7 Dias vazios — consistente entre si.
- **`p_dias_recentes` omitido do payload quando `None`** para usar o DEFAULT NULL da função (não enviar `null` explícito).
- **Não removido unilateralmente** (sinalizado p/ confirmação): `carregar_digitacao_diaria` + wrappers `_digitacao_diaria_atual/historico` + `_fetch_digitacao_diaria` ficaram **sem caller de produção** após R1. Candidatos a remoção em follow-up.
- Migration 042 **pendente de aplicação manual no Supabase** (DROP+CREATE; a assinatura ganhou um argumento). Até aplicar: o loader chama com `p_dias_recentes` → erro se a função antiga (2 args) ainda estiver no banco. **Aplicar antes de abrir o drill-down Em Análise.**

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-29-perf-loader-pagos-e-indices"></a>

### 2026-06-29 — Perf: loader de pagos + indices compostos RLS

**Resultado registrado:** **`_fetch_contratos_pagos`**: `select("*")` -> select explicito das 23 colunas consumidas (+ `id` so para o order estavel). DataFrame montado direto de `pd.DataFrame(all_data).reindex(...).rename(...)` em vez do loop linha-a-linha de dicts. Conversoes numericas/datas vetorizadas.

- **Equivalencia semantica preservada no loader** — `None` de LEFT JOIN (loja/regiao/grupos), `valor_parcela` nulo -> 0 e `conta_valor` None passam exatamente como antes. Verificado com simulacao lado-a-lado (`assert_frame_equal`) cobrindo os casos-limite; a mascara downstream `conta_valor == False` mantem o mesmo resultado. NAO se fez `fillna("")` nas strings nem `fillna(True)` nas flags de proposito (mudaria None->X).
- **Indices 040 sao HIPOTESE a validar** — o app filtra loja/regiao/ consultor client-side; o unico filtro de loja no SQL vem da RLS server-side para perfis nao-admin. Logo o ganho depende da seletividade do escopo e do plano. EXPLAIN deve rodar AUTENTICADO como nao-admin; como admin/gestor a policy nao filtra por loja e os indices nao sao exercitados. Comandos de DROP incluidos caso o planner os ignore.
- **`CONCURRENTLY`** para nao bloquear escritas na `contratos` (logo apos a reescrita da 039); exige rodar cada statement FORA de transacao.
- **`v_pontuacao_efetiva` NAO foi dropada** — apenas sinalizada. Regra do projeto: nao deprecar/remover objeto unilateralmente (ver follow-up).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-06-29-split-pack-detalhe-cards"></a>

### 2026-06-29 — Desmembrar PACK em colunas nos detalhes (Em Análise + Cancelados)

**Resultado registrado:** Nas páginas de detalhe (cards de contexto), o grupo `grupo_dashboard='PACK'` aparecia como uma única coluna. Na "Digitação do Último Dia" mostrava o termo cru `PACK`; nas demais tabelas, o label amigável `FGTS/Ant. Ben./CNC 13o` (via `NOMES_DISPLAY_PRODUTO`). Pedido: separar o pack em colunas por produto (FGTS / Antecipação / 13o) para melhor leitura de volume, nas 3 tabelas ("Digitação do Último Dia", "Análise por Produto", "Cancelados por Produto").

- **Escopo:** split nas 3 tabelas (escolha do usuário), incluindo a migration de banco.
- **Rótulos:** `FGTS | Antecipação | 13o` (escolha do usuário; chaveados por `categoria_codigo`).
- **Estratégia:** dimensão derivada `PRODUTO_DETALHADO` (helper puro `adicionar_produto_detalhado` em `src/dashboard/kpis/detalhes_cards.py`). Linhas do pack viram o rótulo granular; o resto mantém `grupo_dashboard` (com `NOMES_DISPLAY_PRODUTO` como rede de segurança p/ `PACK` residual). Os pivots continuam genéricos — a página passa a coluna derivada.
- **Backward-safe:** enquanto a migration 041 não rodar no Supabase, `categoria_codigo` chega `None` na digitação detalhe e o helper cai no fallback `grupo_dashboard` (label amigável) — sem quebra. Após aplicar, a digitação também desmembra.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-07-03-reconquista-elegibilidade-e-faixa-premio"></a>

### 2026-07-03 — Reconquista: elegibilidade + faixa de prêmio (sem meta)

**Resultado registrado:** **053** — `ALTER TABLE reconquista ADD COLUMN flag_elegibilidade` (CHECK ELEGIVEL/NAO ELEGIVEL, nullable); `CREATE OR REPLACE VIEW v_reconquista` expõe a coluna (ao final); `CREATE OR REPLACE fn_importar_reconquista` persiste a flag (opcional → NULL).

- **NULL / sem flag ⇒ ELEGIVEL** (decisão do usuário) — interim até o arquivo com a flag ser importado; antes disso `v_reconquista` nem tem a coluna e `_mask_elegivel` retorna tudo-True (no-op, backward-compat).
- **Prêmio CNC = indicador, não R$** (decisão do usuário) — mostra só a faixa/ajuste (ex.: "+10% sobre prêmio CNC"); o valor monetário é apurado fora (folha/comissão).
- **Fronteiras contínuas** resolvem os micro-gaps da tabela (29,99/30 e 39,99/40); limite superior inclusivo nas faixas negativas (20% ⇒ −10%).
- **Conversão restrita a elegíveis** nos dois lados (num. e den.); um EFETIVADA que seja NAO ELEGIVEL não entra.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-07-03-regiao-ancora-por-eixo-da-view"></a>

### 2026-07-03 — Região: âncora temporal por eixo de cada view

**Resultado registrado:** Diagnóstico read-only provou: banco correto (ledger e `lojas.regiao_id` batem com a 050). A causa era **descasamento de eixo temporal**: a 044 resolvia `regiao` point-in-time **sempre por `data_cadastro`** (venda), mas cada view é consumida por um eixo diferente.

- **Por que competência (pagamento) e não `data_cadastro` para os pagos?** — O dashboard mede produção por **período de pagamento** e as metas (045) já resolvem região por competência. Ancorar o realizado por venda fazia um contrato vendido em junho / pago em julho cair na região antiga dentro da visão de julho → loja partida e realizado ≠ meta. Só há **um** alinhamento coerente: realizado no mesmo eixo da meta. Decisão de negócio confirmada com o usuário (2026-07-03): produção do período credita o **dono no pagamento**.
- **Por que em análise / cancelados por região ATUAL?** — Pipeline não tem período de pagamento ainda; credita o dono atual (onde pagará). Cancelado credita o dono atual (onde a recuperação seria feita). Confirmado pelo usuário.
- **Ajuste da 044 (data_cadastro) não foi "errado", foi incompleto** — servia como no-op antes do remanejamento; o descasamento só aparece na fronteira de período. A 051 refina o eixo por tipo de view.
- **Histórico permanece point-in-time** — para períodos ≤ jun/2026 a competência resolve para a região da época; só no período corrente `regiao` coincide com `regiao_atual`.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-07-07-fix-theme-dark-nativo-vs-css-custom"></a>

### 2026-07-07 — Fix: [theme.dark] nativo conflitava com o dark mode do CSS custom

**Resultado registrado:** Removida a seção `[theme.dark]` de `.streamlit/config.toml` (adicionada no bloco 1 de `2026-04-a-07-consolidado.md#2026-07-07-ui-ux-streamlit-158-bloco1-2` sob a premissa de que ficaria "registrada para futura migração").

- **`[theme.dark]` não é inerte no Streamlit ≥1.46** — a premissa do bloco 1 estava errada. Verificado no bundle do frontend (`static/js/index.*.js`): quando existe variante dark configurada, o tema ativo default é resolvido por `window.matchMedia('(prefers-color-scheme: dark)')` e há listener de `change` — ou seja, a mera presença da seção ativa o tema dual nativo seguindo o SO. Widgets nativos (emotion/CSS-in-JS com cores concretas) e componentes custom (que recebem o tema via protocolo de components) escurecem sem que o CSS `--mg-*` acompanhe, pois este resolve o tema por `st.session_state` (default light).
- **Remover a seção em vez de sincronizar os dois sistemas** — a sincronização (tema nativo dual + CSS custom seguindo o mesmo estado) é a "migração futura" já prevista; fora de escopo para um bugfix. A paleta dark nativa continua preservada em `src/dashboard/ui/theme.py` (`_NATIVE_THEME["dark"]`).
- **`_NATIVE_THEME` em `theme.py` está sem uso** (nenhuma referência fora da definição). Mantido como registro da paleta para a migração futura; remoção exigiria decisão explícita do usuário.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-07-07-higienizar-fgts-ant-ben-cnc13-insights"></a>

### 2026-07-07 — Higienizar FGTS_ANT_BEN_CNC13 nos insights de ação

**Resultado registrado:** `prioridades_acao.py` ganhou `_NOMES_MIX` + helper `_nome_produto` (mesma convenção de `prioridades_pontuacao._NOMES_MIX`, `kpi_cards_pontuacao`, `kpi_cards_reforma`), aplicados em 4 pontos de renderização: título do card de produto (`_html_card_produto`), card "Pipeline em Análise" do consultor, e as duas ações recomendadas ("Focar em …" e "Acionar pipeline de …").

- **Duas taxonomias de código convivem no app**: as chaves de `PRODUTOS_DASHBOARD` (`produto_display`: CNC, CLT, SAQUE, CONSIGNADO, FGTS_ANT_BEN_CNC13) e o `grupo_dashboard` do banco (que usa `PACK` para o mesmo mix — já humanizado em `app.py` via `NOMES_DISPLAY_PRODUTO` de `settings.py`, para "FGTS/Ant. Ben./CNC 13o"). O vazamento era só do primeiro grupo.
- **Mapeamento aplicado somente na renderização**: os dicts de prioridades/pipeline mantêm a chave canônica porque `calcular_prioridades_produto` casa `analise_map` por essa chave.
- **Efeito colateral aceito**: SAQUE/CONSIGNADO nos mesmos pontos passam a exibir "Saque"/"Consignado" (alinhado ao resto do dashboard).
- **Follow-up opcional (não feito)**: existem duas variantes do rótulo no app — "FGTS/Ant.Ben./13º" (pontuação + agora insights) e "FGTS/Ant. Ben./CNC 13o" (`settings.NOMES_DISPLAY_PRODUTO`, usado em produtos_baixa_perf/regioes). Unificar exigiria mudar o valor em `settings.py`, propagando para outras telas — decisão do usuário.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-07-07-rankings-export-csv-e-flag-somente-regiao"></a>

### 2026-07-07 — Rankings: export CSV por tabela e flag "Somente dados da regiao"

**Resultado registrado:** **Export CSV**: `_exibir_ranking`/`_exibir_ranking_pinned` ganharam params opcionais `nome`/`key`; `_render_par` ganhou `export_prefix` e gera um botão por tabela (padrão Analíticos, escolhido pelo usuário). Helper `_slug` normaliza região/produto/acelerador para keys e nomes de arquivo. Nomes: `ranking_<contexto>_<sufixo>.csv` (ex.: `ranking_lojas_atingimento`, `ranking_produto_loja_fgts`, `ranking_regiao_norte_consultores_pontos`).

- **Semântica do flag por perfil** (aprovado pelo usuário): admin/gestor têm escopo global, então ligar o flag exibe um `selectbox` para escolher a região; demais perfis (gerente_comercial/supervisor/consultor) usam a(s) região(ões) derivadas do `df_scope` (pós-RLS), **fail-closed** — escopo vazio ou sem coluna `REGIAO` ⇒ DataFrame vazio, nunca fallback para org-wide.
- **Export × RLS**: os rankings são org-wide (pré-RLS) **por design** (comparativo justo — docstring do módulo). O contrato de `botao_exportar_csv` exige df já recortado; aqui o CSV espelha exatamente o que está renderizado na tela, então não amplia exposição. Documentado na docstring de `_exibir_ranking`.
- **Export espelha a tela**: em `_exibir_ranking_pinned` o CSV contém Top N + linhas pinadas do escopo (o que o usuário vê), não o ranking completo.
- Keys de export colidiriam entre sub-abas apenas se renderizassem juntas; como `sac.tabs` renderiza um branch por vez, prefixos distintos (`exp_rk_*`, `exp_rk_prod_*`, `exp_rk_acel_*`) bastam.
- **Encoding do CSV (follow-up na mesma sessão)**: o Streamlit codifica `str` com `.encode()` (UTF-8 **sem** BOM) e o Excel pt-BR sem BOM assume cp1252 — acentos corrompidos justamente no consumidor-alvo do helper (`sep=";"`, `decimal=","`). Fix em `botao_exportar_csv`: o callable passou a devolver `bytes` em `utf-8-sig` (BOM) — vale para todos os botões de export do app. Teste `TestBotaoExportarCsv` cobre BOM + round-trip de acentos.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-07-07-rankings-sem-producao"></a>

### 2026-07-07 — Rankings: lojas e consultores sem produção (visão de controle)

**Resultado registrado:** **Universos** (loaders): `carregar_universo_lojas(mes, ano)` — mês corrente usa lojas ATIVAS (`REGIAO := REGIAO_ATUAL`); histórico usa lojas com meta no período (proxy point-in-time já aceito em `_fetch_metas`). `carregar_consultores_ativos()` — cadastro ativo com loja-base ativa, `[CONSULTOR, LOJA, REGIAO, REGIAO_ATUAL]`, TTL 24h, global (recorte client-side via `aplicar_rls`).

- **"Sem produção" = ausente do ranking (nenhum contrato `VALOR > 0`)** — espelha o critério dos rankings; quem só emitiu (valor zerado na consolidação) conta como sem produção. Evita zona cega: toda entidade ativa está ou no ranking ou na lista. Decisão validada com o usuário.
- **Bloco separado no Top N, inline nas listas completas** — zerados dentro do Top N ficariam cortados (ficam no fim); decisão validada com o usuário, junto com visibilidade e escopo de sub-abas.
- **Por Produto entrou; Por Aceleradores segue fora** — a decisão inicial deixava ambos fora, mas o usuário reverteu para Por Produto no follow-up ("zerados em produção de determinados produtos"). Aceleradores continuam sem lista de zerados: o critério lá é por flag booleana (`is_bmg_med` etc.), não `VALOR > 0` — se for desejado, precisa de critério próprio por máscara, não do `listar_sem_producao` atual.
- **Matching por nome é confiável**: validado com dados reais (jul/2026) — 110/110 consultores da produção têm match exato no cadastro (nomes vêm da mesma FK). Normalização trim+upper é cinto de segurança.
- **Consultores sem vigência temporal**: o cadastro não tem ledger (diferente de `loja_regiao_vigencia`) — em meses históricos o universo de consultores reflete o organograma de HOJE. Limitação aceita e documentada na docstring do loader.
- **Status do cadastro**: valores reais são `Ativo (a)`, `Desligado (a)`, `Licença Maternidade`, `Licenciado (a)`; o filtro `"ativo" in status.lower()` (mesmo de `carregar_consultores_cadastro`) mantém só `Ativo (a)` — licenças NÃO aparecem como "sem produção".
- **Supervisores excluídos do universo consultor** (regra de negócio "supervisores não aparecem em análises consultor-level"), aplicado via `excluir_supervisores` tanto no ranking quanto na lista.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-07-07-ui-ux-streamlit-158-bloco1-2"></a>

### 2026-07-07 — Melhorias UI/UX Streamlit 1.58 (blocos 1 e 2 da revisão)

**Resultado registrado:** **Config**: `config.toml` da raiz era **ignorado** pelo Streamlit (só `.streamlit/config.toml` vale). Paleta light mesclada em `.streamlit/config.toml` (widgets nativos ganham cores da marca); `[theme.dark]` registrado para migração futura; arquivo morto da raiz removido (aprovado pelo usuário).

- **Styler.format em vez de `NumberColumn(format=...)`** — os formatos nativos não produzem pt-BR exato (`R$ %,.2f` daria separadores US; `"localized"` não tem símbolo R$). O Styler mantém o visual BR idêntico ao anterior e o dado bruto numérico por baixo.
- **Assumimos** que a ordenação client-side do `st.dataframe` usa o valor bruto (não o texto do Styler) — comportamento documentado para column_config e observado para Styler; validar visualmente.
- **Paginação renderizada abaixo da tabela** via dois `st.container` pré-criados (widget precisa rodar antes do slice, mas aparece no rodapé).
- **`key` obrigatório com `paginacao`** — `ValueError` explícito para evitar colisão silenciosa de widget ids.
- Esta entrada **substitui** a referência a `_formatar_dataframe_br` em `2026-04-a-07-consolidado.md#2026-06-26-padronizacao-datas-ddmmaaaa` (append-only; a detecção de datas ISO por valor continua igual, só muda a saída: datetime + column_config em vez de string dd/mm/aaaa).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-07-08-disk-io-budget-diagnostico-work-mem"></a>

### 2026-07-08 — Disk IO Budget (Supabase): diagnóstico e work_mem

**Resultado registrado:** Diagnóstico completo via `pg_stat_statements`, `pg_stat_database` e `pg_stat_user_tables` (resultados colados pelo usuário do SQL Editor).

- **work_mem no role `authenticator`, não `ALTER DATABASE`** — escopa o aumento às queries da API (dashboard + ETL); SQL Editor/autovacuum seguem no default. Em Nano (0,5 GB RAM) RAM é o recurso escasso.
- **12MB e não 16/32** — compute Nano; work_mem é por nó de sort por query concorrente. Subir junto com eventual upgrade de compute.
- **Correção do churn fica no repo do ETL** — guarda `IS DISTINCT FROM` no `ON CONFLICT DO UPDATE` e `TRUNCATE` em vez de DELETE em `pagamentos_online`. Fora do escopo deste repo; spec entregue ao usuário na conversa.
- **Recomendado upgrade Free/Nano → Pro/Micro** — produção da MGCred em free tier é subdimensionada; correções valem de qualquer forma.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-07-08-universo-consultores-dedup-e-vai-e-vem"></a>

### 2026-07-08 — Universo de consultores: dedup por updated_at + exclusão Vai e Vem

**Resultado registrado:** Loaders de consultores: colapso de nomes duplicados no registro de `updated_at` mais recente (desligamento novo vence `Ativo (a)` antigo) e filtro de status por **prefixo** `ativo` (substring aceitaria `Inativo (a)`).

- **Exclusão por LOJA, não por região** — região `ALEXANDRE` = DIGITAL + VAI E VEM, e DIGITAL conta nas métricas (confirmado pelo usuário).
- **Loja VAI E VEM segue no ranking/zerados de lojas** — usuário só pediu o eixo consultor; comportamento documentado em teste.
- **Filtro no nível dos KPIs, não no loader** — `carregar_consultores_ativos` continua global (Amos/Carla seguem em selects de cadastro/Visualizar Como).
- **Status vazio conta como ativo** — preserva linhas legadas sem status (comportamento anterior mantido).
- **112 vs 105 do usuário**: no df pago de julho, 112 = produtores distintos incluindo supervisores; 105 = sem os 7 supervisores que produziram. A diferença de 7 não eram zerados.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-07-09-keyset-pagination-rpcs-json"></a>

### 2026-07-09 — Disk IO Budget (parte 2): keyset pagination + RPCs _json

**Resultado registrado:** **Keyset pagination** (`_paginar_keyset`, loaders.py) substituiu OFFSET nos 3 fetchers de views: `v_contratos_dashboard` (cursor `id`), `v_pagamentos_online_efetivo` (cursor `proposta`, PK) e `v_reconquista` (cursor `co_adesao`, UNIQUE). Com OFFSET cada página reordenava o resultset inteiro (sort → spill p/ temp files); com cursor todo request é top-N ≤ 1000 linhas — nunca spilla, independente de work_mem.

- **Ordem de pagamentos_online mudou** (era `data_status desc`, virou `proposta asc`): cursor composto via `.or_()` seria complexidade sem consumidor — a aba só agrega (max/sum/len). Efeito cosmético possível apenas na ordem de grupos não mapeados em `GRUPO_DISPLAY`.
- **Wrappers `_json` aditivos, não CREATE OR REPLACE das originais**: mudar tipo de retorno exigiria DROP (quebra atômica entre migration e deploy); originais ficam para debug no SQL Editor.
- **`_fetch_reconquista` tinha bug latente**: OFFSET sem ORDER BY — ordem instável podia repetir/perder linhas entre páginas. O keyset corrige de graça.
- **Sequência de deploy importa**: rodar a 057 no SQL Editor ANTES de deployar o app (loaders chamam `*_json`; sem a migration → APIError 404 nos quadros de em análise/cancelados/digitação detalhe).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-07-09-linter-security-performance-058-060"></a>

### 2026-07-09 — Linter Supabase: segurança (058) e performance (059/060)

**Resultado registrado:** **058**: REVOKE explícito de anon/authenticated (+ GRANT service_role) em fn_importar_reconquista, fn_lojas_sucessao_apply e fn_web_login; zumbis v1 (fn_upsert_macica, fn_importar_reconquista_snapshot) revogados condicionalmente via `to_regprocedure` (a 031, que os dropa, nunca foi aplicada).

- **Por que os REVOKEs antigos não funcionavam**: 020/023/029/053 revogavam só de PUBLIC; no Supabase, anon/authenticated recebem EXECUTE **direto** via `ALTER DEFAULT PRIVILEGES` do schema — o REVOKE FROM PUBLIC não remove grants diretos. Toda migration futura que criar função de escrita deve revogar explicitamente de anon E authenticated (RPCs de leitura do dashboard continuam com GRANT explícito a anon/authenticated, como 052/056/057).
- **fn_web_login perdeu o grant a anon** (a 010 o preservava): todo login hoje passa pela Edge Function auth-login com service_role (web) ou IPC service_role (Electron) — verificado no repo angry-man; o dashboard Streamlit nem usa a função (auth.py lê `usuarios` + bcrypt no Python). Nenhum caminho anon restava.
- **Índices dropados na 060 vs mantidos**: só os 3 de tabelas reescritas por inteiro a cada import (ganho real de Disk IO, critério do usuário). Os 9 de tabelas pequenas foram MANTIDOS: ganho ~zero e 6 cobrem FKs (dropar trocaria o INFO unused_index pelo INFO unindexed_foreign_keys). O unindexed FK de loja_regiao_vigencia.regiao_id foi aceito sem índice novo (tabela minúscula; índice novo viraria unused_index no próximo lint).
- **idx_produtos_categoria_id nasce no schema.sql do angry-man**, não em migration deste repo — precisa ser removido lá também ou um rebuild do schema o recria.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-07-09-rename-tipos-clt-ant-benef"></a>

### 2026-07-09 — Rename de tipos: CONSIG PRIV → CLT, CNC ANT → ANT. DE BENEF.

**Resultado registrado:** Diagnóstico no Supabase: o upsert do ETL de 09/07 sobrescreveu `produtos.tipo` com os nomes novos e gravou `categoria_id = NULL` (19 produtos `CLT`, 1 `ANT. DE BENEF.`). **12.818 contratos** ficaram sem `categoria_codigo` no dashboard.

- **Nomes antigos mantidos nos mapeamentos** — histórico pode conter os tipos legados; o mapeamento aceita ambos.
- **Categoria `CONSIG_PRIV` não renomeada** — o `codigo` é chave estável usada em todo o código (`PRODUTOS_DASHBOARD`, alias de pts); só o `tipo` da origem mudou. `grupo_dashboard` já era `CLT`.
- **Tabela de pontuação (INTEGRACAO.md §4) não alterada** — a planilha `pontos_{mes}.xlsx` é outra origem; não confirmado se o rename também se aplica lá.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-07-09-supervisor-como-consultor-exclusao-global"></a>

### 2026-07-09 — Supervisor aparecendo como consultor (exclusão global)

**Resultado registrado:** `app.py`: o frame de supervisores **não é mais recortado** por escopo (removidas as 2 chamadas de `aplicar_rls_supervisores` e o import). A lista serve exclusivamente para EXCLUSÃO — nenhum consumidor a exibe (auditados: sidebar subselect, kpis gerais, médias por nível, pontuação, detalhes de cards, prioridades de ação, produtos, regiões, analíticos, em análise, gestão) — logo a lista global é a correta em qualquer visão.

- **`aplicar_rls_supervisores` (rls.py) ficou sem chamador** — NÃO removida (regra do projeto: nunca apagar unilateralmente). Se a decisão for manter exclusão sempre global, pode ser dropada em follow-up.
- Exclusão por lista global não vaza dados: os nomes de supervisores nunca são renderizados; só filtram linhas para fora.
- A correção de código torna o dashboard robusto a cadastro desatualizado, mas **não substitui** a correção do dado na origem.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-07-29-nomenclatura-pack-produtos"></a>

### 2026-07-29 — Nomenclatura de produto: desmembramento do PACK e rótulos canônicos

**Resultado registrado:** **Fonte única dos rótulos em `src/config/settings.py`**: `PACK_SPLIT_LABELS` (chaveado por `categoria_codigo`) e `PACK_LABEL_AGREGADO = " / ".join(...)`. `NOMES_DISPLAY_PRODUTO['PACK']` passou a derivar da constante. `kpis/produtos.py` importa e reexporta `PACK_SPLIT_LABELS` (imports existentes seguem funcionando).

- **Onde desmembrar:** tudo que agrupa PACK.
- **Superfícies com meta** (aba Produtos, heatmap região×produto, KPIs por região, cards MIX): manter a linha agregada do pack — a meta `FGTS_ANT_BENEF_13` é conjunta, não existe alvo por categoria.
- **Rótulos:** padronizar tudo pelos nomes da planilha; o agregado passa a ser a junção dos três (`FGTS / ANT. DE BENEF. / CNC 13º`).
- **Aba Gestão:** incluir o 13º (antes fora da visão), mesmo alterando o Total exibido.
- **Rótulos moram em `settings.py`, não em `kpis/produtos.py`** — a UI (`ui/kpi_cards*`, `ui/prioridades*`) precisa do rótulo agregado, e `settings` é a camada mais baixa (sem imports internos). Manter a constante em `kpis/` obrigaria módulos de UI a importar de `kpis/` só por causa de uma string.
- **O agregado deriva do split (`" / ".join`)** — impossível os dois vocabulários divergirem de novo; renomear um tipo do pack atualiza as duas leituras.
- **Coluna-dimensão dos quadros por produto virou `Produto`** — a tabela das páginas de Média exibia o cabeçalho cru `grupo_dashboard`. Como a dimensão passou a ser `PRODUTO_DETALHADO`, renomear na saída era necessário de todo jeito; `Produto` é o mesmo termo das demais tabelas.
- **Aba Gestão: `Total` mudou de valor** — antes somava 6 colunas (13º fora), agora soma 7. Números da aba sobem para consultores com produção de CNC 13º; foi escolha explícita do usuário.
- **Card de meta pode quebrar em 2 linhas** — `.mg-prod-name` (0.72rem, uppercase, sem `nowrap`) com um rótulo ~2× mais longo. Sem `truncate` no CSS, o texto envolve em vez de cortar; se incomodar, a correção é local (uma variante curta só para o card, alimentada pela mesma constante).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-07-29-subproduto-analiticos"></a>

### 2026-07-29 — Subproduto (SUBTIPO) nas tabelas analíticas

**Resultado registrado:** **Nenhuma mudança de banco/RPC foi necessária**: `produtos.subtipo` já é exposto por `v_contratos_dashboard`, `v_contratos_em_analise` e pelas RPCs de cancelados, e os três loaders já mapeavam a coluna `SUBTIPO`. Só faltava exibi-la.

- **"Subproduto" = `SUBTIPO` (`produtos.subtipo`), não `PRODUTO` (`produtos.tabela`)** — `subtipo` traz a classificação comercial (`NOVO`, `REFIN`, `MARGEM COMPLEMENTAR`, `SUPER CONTA`, `13º`); `tabela` é o nome da variante/tabela (ex: "HELP CNC NOVO"), granular demais para leitura. `PRODUTO` continua carregado e não exibido.
- **Coluna "Grupo" adicionada junto** (escolha do usuário) — o filtro "Produto" sempre filtrou por `grupo_dashboard` (CNC/PACK/CONSIGNADO) enquanto a coluna exibida era `TIPO_PRODUTO`; filtrar "PACK" e ver "FGTS" na tabela confundia. Agora as duas dimensões aparecem.
- **Valor bruto do `SUBTIPO`, sem esconder redundância** — em FGTS, SAQUE e PORTABILIDADE o subtipo repete o tipo. Blanquear traria perda de fidelidade no CSV; mantido cru.
- **`Grupo` vazio nos aceleradores é correto** — BMG MED, Seguro e Emissão têm `grupo_dashboard NULL` em `categorias_produto` por design (não entram no MIX). O fallback não inventa grupo para eles.
- **Cascata reseta o `session_state` antes de instanciar o widget** — ao trocar o Produto, o Subproduto selecionado pode não existir mais nas opções; depois da instanciação o `session_state` é imutável no rerun.
- **Fallback só preenche colunas existentes** (`campo in df.columns`) — em análise/cancelados não expõem `grupo_meta`/`conta_pontuacao`; sem a guarda, o `df.loc` criaria colunas novas quase todas NaN.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-07-30-gestao-criterios-onda-1"></a>

### 2026-07-30 — Gestão: universo do RH, limiares inclusivos e novos operadores (Onda 1)

**Resultado registrado:** **Universo do RH.** `vendas_mix_por_consultor` aceita `df_universo` (de `carregar_consultores_ativos`). Consultor ativo sem nenhum pagamento no período entra zerado. Toggle na UI, ligado por padrão.

- **`REGIAO_ATUAL` manda, não a região da venda.** Decisão do usuário: a aba lista *pessoas* (a quem o consultor responde hoje), não contratos. Diverge da leitura point-in-time de [`loja_regiao_vigencia`](../data-layer.md) usada nas somas por região — divergência intencional e restrita a esta aba.
- **Quem produziu mas não está no cadastro é mantido** (desligado que vendeu no mês), com Loja/Região vindas do contrato. Apuração de produção não pode perder valor pago.
- **`_norm_nome` importado de `kpis/rankings.py`** em vez de reescrito. É um `_private` cruzando módulos — aceito de propósito: se as duas superfícies divergirem no que consideram "o mesmo consultor", Gestão e Rankings passam a discordar sobre quem é zerado. Se um terceiro consumidor aparecer, promover para `src/shared/`.
- **Universo passa por `_aplicar_filtros_ui`** em `app.py`, ao contrário do que Rankings faz. Gestão é uma listagem que precisa respeitar a seleção de loja da sidebar, senão traria consultor de loja que o usuário filtrou.
- **Modo `zero` não gera lacuna.** "Sair de sem venda" não tem alvo em R$ — qualquer valor positivo serve.
- **Alias `menor` preservado** em `filtrar_por_criterios` (agora inclusivo), para não quebrar chamadas existentes.
- **Universo excluindo Vai e Vem** espelha `listar_sem_producao`. Sem isso, ao ligar o universo, os consultores de backoffice entrariam todos zerados e poluiriam qualquer critério de baixa produção.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-07-30-gestao-intervalo-de-datas"></a>

### 2026-07-30 — Gestão: período personalizado (intervalo livre de datas)

**Resultado registrado:** **`carregar_contratos_pagos_intervalo(ini, fim, campo)`**: compõe os períodos mensais **já cacheados** por `carregar_contratos_pagos` e filtra pelo intervalo. Sem query nova, sem cache próprio (não manter segunda cópia dos mesmos contratos — Supabase em Nano).

- **A composição por período é exata para PAGAMENTO — e só para ele.** `contratos.periodo_id` é derivado de `data_status_pagamento` (`schema.sql:364`), então nenhum contrato pago dentro da faixa mora fora dos meses da faixa. É o que permite compor meses cacheados em vez de criar uma query por data.
- **Por CADASTRO a garantia não vale, e o código compensa.** Contrato digitado em maio e pago em julho vive no período de julho. Por isso `meses_do_intervalo(..., CAMPO_CADASTRO)` varre de `data_ini` até o **mês corrente**, não até `data_fim`. Ainda assim não alcança o que for pago depois de hoje — a aba diz isso explicitamente.
- **Teto de 12 meses (`MAX_MESES_INTERVALO`).** O Supabase está em compute Nano; varrer ano e meio de contratos derruba a instância antes de responder. Preferimos recusar com mensagem a entregar timeout.
- **RLS fica em `app.py`, não na aba.** A aba só escolhe datas; o callback injetado aplica `aplicar_rls` + filtros da sidebar sobre o resultado. Um intervalo personalizado não pode virar porta para ver o que o mês selecionado não mostraria.
- **`% da meta` indisponível no intervalo.** Meta é mensal e não descreve faixa livre. Zerar `df_metas` faz a base cair no contrato de segurança que já existia (critério ignorado + aviso), sem código novo.
- **`_motivo_meta_indisponivel`** passou a explicar a razão real, na ordem em que ela cai (período > nível > pack). Antes o aviso dava sempre a razão do pack — mandar o gestor investigar a coisa errada é pior do que não avisar.
- **Preset guarda datas absolutas.** Reaplicado noutro mês, volta com as mesmas datas — previsível. Faixa móvel ("últimos 30 dias") ficou como evolução; seria o análogo temporal das bases relativas de critério.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-07-30-gestao-ondas-2-e-3"></a>

### 2026-07-30 — Gestão: eixos de leitura, critérios relativos e presets (Ondas 2 e 3)

**Resultado registrado:** **Item 4 — `Total` segue o critério.** `construir_tabela` recebe `produtos_total`; a aba passa a seleção do multiselect. `Total` responde "quanto no que estou olhando". Caption sob o multiselect mostra a composição (`Total = CLT + CNC`). Sem seleção, volta ao MIX.

- **Critério irresolúvel é IGNORADO, nunca "ninguém atende".** Um filtro `% da meta` sobre produto sem meta zeraria a lista sem explicação. `diagnosticar_criterios` devolve os rótulos ignorados e a aba avisa. Este é o comportamento de segurança do módulo — qualquer base nova deve seguir o mesmo contrato (`_resolver_limiar` → `None`).
- **`% da meta` só existe no nível Consultor e fora do pack.** A meta de escopo CONSULTOR é gravada por LOJA (alvo individual de quem trabalha ali), então o casamento exige uma loja por linha. E a meta `FGTS_ANT_BENEF_13` é **conjunta**: rachá-la em três seria inventar número. Os três rótulos do pack ficam sem meta de propósito.
- **Bases relativas leem PERCENTUAL, não valor.** "50% da média", "percentil 20", "80% da meta". Um teto fixo em R$ envelhece a cada mês; um relativo não — é o que dá vida longa a um preset.
- **Share usa o mesmo escopo do `Total` exibido.** As fatias somam o Total que está na tela; se o share olhasse o MIX inteiro enquanto o Total olha a seleção, os números da mesma linha não fechariam.
- **Preset é aplicado no run seguinte** (`_gestao_preset_pendente`). Streamlit proíbe escrever em `session_state[k]` depois que o widget de chave `k` foi instanciado, e o botão "Aplicar" só é clicado depois que a aba inteira renderizou. Escrever direto levantava `StreamlitAPIException`.
- **`config` em jsonb, sem colunas por eixo.** Os eixos da aba ainda estão crescendo; preset antigo sem uma chave cai no default do widget em vez de quebrar.
- **RLS da 064 não protege nada hoje — e está documentado assim.** O dashboard conecta com service_role (BYPASSRLS), então o recorte "cada um vê os seus" é client-side (`carregar_presets_gestao` filtra por `usuario_id`; `excluir_preset_gestao` filtra no DELETE). As policies são fail-closed e valem para acesso futuro com chave anon. Um preset guarda limiares e nomes de produto — nenhum dado pessoal.
- **`usuario_id` validado como UUID** antes de entrar no filtro `or_` do PostgREST, que é montado por interpolação de string.
- **Nível Supervisor usa o cadastro de supervisores para AGRUPAR**, uso novo: até aqui `df_sup` só servia para excluir. Loja sem supervisor cadastrado cai em `(sem supervisor)` em vez de sumir.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-07-31-responsividade-nav-e-cards"></a>

### 2026-07-31 — Responsividade: navegação principal e cards

**Resultado registrado:** **Navegação principal migrada de `sac.tabs` para `st.pills`** (`app.py`). Ícones passaram de Bootstrap para Material Symbols (`:material/<nome>:`), validados contra `streamlit.material_icon_names.ALL_MATERIAL_ICONS`.

- **Por que abandonar `sac.tabs` na nav primária?** O `sac` é um componente custom, roda em iframe, e o CSS empacotado na própria lib contém `.ant-tabs-nav-more{display:none}` — o botão de overflow do antd está escondido. Com 9 abas, as que não cabiam ficavam **inacessíveis**, não apenas cortadas. Não há como corrigir do lado do app: CSS do documento pai não atravessa o iframe.
- **Por que `st.pills` e não `st.tabs` nativo?** `st.tabs` renderiza o conteúdo de **todas** as abas no mesmo rerun (o próprio código já registrava isso em `user_mgmt.py:319`). Com 9 renderers e o Supabase em plano Nano, seria regressão séria de performance. `st.pills` retorna o rótulo selecionado, preservando o render lazy do `sac.tabs`, e seu button group nativo já tem `flex-wrap: wrap` — as abas quebram em linhas em vez de sumirem.
- **Por que `cqi` em vez de `vw` nos cards?** `st.columns` só empilha abaixo de **640px de viewport** (`breakpoints.columns` no bundle do Streamlit 1.58) — e é media query de viewport, não de container. Entre 640px e ~1200px as colunas apenas encolhem. Como `.mg-prod-value` tinha `font-size` fixo mais `white-space:nowrap` + `text-overflow: ellipsis`, valores longos eram truncados. `cqi` resolve pela largura real do card, cobrindo também o carrossel `#mg-mix-scroll`, onde `vw` superdimensionava.
- **CSS escopado por `.st-key-nav_principal`** — classe que o Streamlit gera para widgets com `key`. Evita que o estilo da nav vaze para outros button groups no futuro.
- **O flex das pills não é o `[data-testid="stButtonGroup"]`.** Esse é só o wrapper (label + grupo); o flex container é o `> div` filho (Root do baseweb), que o Streamlit estiliza com `width:auto` e `max-width:fit-content`. Centralizar exige `justify-content:center` + `margin-inline:auto` **nesse filho**. E **não** use `width="stretch"` no `st.pills` para centralizar: o wrapper de cada botão vira `width:100%` e cada pill cai numa linha.
- **Coeficientes `cqi` calibrados por largura de card real, não por chute.** A conversão ingênua de `vw` para `cqi` *encolheu* a tipografia em telas grandes (ex.: `.mg-kpi-valor` caiu de 52px, o teto de `3vw` a 1904px, para ~28px num card de 510px). A régua adotada: reproduzir o valor antigo na largura de card de uma tela grande (~510px para 3 cards hero, ~395px para 4 cards de contexto, em ~1620px de conteúdo) e deixar o teto acima disso, para o texto crescer junto com o card em monitores maiores.
- **`.mg-kpi-context` serve três regimes de largura — coeficiente `cqi` puro não cobre os três.** Linha `flex:1` (Aceleradores / contexto, ~390–530px), carrossel Produtos MIX (travado em 260px) e cards de dimensão em `detalhes` (`max-width:300px`). O `7.1cqi` calibrado para o primeiro regime jogava os outros dois contra o `min` do `clamp` (valor caía de 28px para 18px). Passou a `calc(fixo + Ncqi)`: a parcela fixa é o piso legível, o `cqi` é o crescimento. Detalhe que invalidava a conta: **`cqi` mede o content box**, não o border box.
- **Media query de viewport anulava a container query.** O `@media (max-width:1024px){ .mg-kpi-ctx-sub{font-size:12px} }` era inócuo quando a regra base era `vw` (o clamp já batia no piso), mas com `cqi` passou a travar o sub em 12px em qualquer card de tablet. Reescrito com a mesma fórmula fluida, um degrau abaixo do desktop.
- **Carrossel MIX preso em 260px.** Os cards usavam `min-width:clamp(180px,20%,260px); flex-shrink:0` — em 1620px de conteúdo sobravam ~240px vazios e a tipografia ficava espremida. Trocado por `flex:1 0 clamp(180px,20%,260px); max-width:340px`: grow preenche a linha em tela larga, shrink 0 preserva o scroll horizontal em tela estreita, `max-width` evita card gigante com poucos produtos.
- **Altura de gráfico é por conteúdo, não por breakpoint de viewport.** O Plotly não lê media query: a altura vem do `layout.height` definido no servidor, e o servidor não conhece a largura do viewport. A altura passou a escalar pelo número de categorias/séries, que é o que de fato exige espaço vertical.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-07-31-upgrade-streamlit-160"></a>

### 2026-07-31 — Upgrade Streamlit 1.58.0 → 1.60.0 (fase 1)

**Resultado registrado:** `requirements.txt`: `streamlit==1.58.0` → `streamlit==1.60.0`.

- **Nada a migrar nas remoções da 1.59.** Saíram `st.bokeh_chart` e `SnowparkConnection`; nenhum dos dois aparece no código.
- **`pyarrow` e `websockets` ficam onde estão.** A 1.60 pina `pyarrow<25` e `websockets<17`, e traz um fix explícito de "PyArrow 25 threading crashes". As versões novas desses dois (25.0.0 e 17.0.1) estão **bloqueadas pelo Streamlit**, não por nós — não tratar como dívida.
- **`client.disableDataExport` (1.60) NÃO afeta as exportações do projeto.** Ele desliga só o botão CSV nativo da toolbar do `st.dataframe`/`st.data_editor` e o copiar-para-clipboard. As exportações reais são `st.download_button` (`botao_exportar_csv` em `components/tables.py` + o export de `gestao_consultores.py`) e seguem intactas. O botão da toolbar **não fura RLS** — baixa o DataFrame já filtrado antes do render. Ligar o config é decisão de governança (padronizar no nosso CSV pt-BR com BOM), não de segurança, e ficou para a fase 3.
- **Os três acoplamentos com DOM interno foram verificados no bundle da 1.60, não presumidos:**
- `stBaseButton-pills` / `-pillsActive` continuam existindo — são montados em runtime como `` `stBaseButton-${kind}` ``, por isso não aparecem em busca literal no bundle. Verificar o prefixo, não a string completa.
- O sandbox dos iframes de componente ainda inclui `allow-same-origin` **e** `allow-scripts` — é disso que dependem os três `st.iframe` que fazem `window.parent.document` (`theme.py`, `kpi_cards_reforma.py`, `kpi_cards_pontuacao.py`).
- A breaking change "reject spoofed host messages from child frames and scripts" mira o protocolo `postMessage` host↔app (CWE-346), que é canal diferente do acesso direto ao DOM same-origin que usamos.

**Continuidade:** Ver os pontos de continuidade ao final.

## Continuidade a revalidar

Os itens abaixo ficaram sem encerramento explícito nas fontes lidas. Não são tarefas automaticamente autorizadas: conferir código, registros posteriores, aplicação e deploy antes de executá-los. Itens expressamente encerrados ou revogados foram retirados desta lista e indicados na síntese.

- Avaliar se `.windsurf/docs/novos_recursos_dashboard.md` deve migrar para `docs/agents/patterns/` ou permanecer como documento de features. — Origem: [2026-04-20](#2026-04-20-reorganizacao-docs-agentes).
- Primeiros patterns candidatos a extrair para `docs/agents/patterns/`: paginação Supabase com `offset`, formato de breakdown BMG Med/Vida Familiar, shortcut `_sb()`. — Origem: [2026-04-20](#2026-04-20-reorganizacao-docs-agentes).
- **Bloqueante**: migrar `angry-man` para chamar `fn_admin_import` a partir de um backend usando `service_role` (hoje usa `anon` direto do front-end). Alternativas: - Backend dedicado (Node/Python/Edge Function) que valida sessão de admin e repassa para a RPC com `service_role`. - Edge Function do próprio Supabase com `SUPABASE_SERVICE_ROLE_KEY`. — Origem: [2026-05-11](#2026-05-11-revoke-fn-admin-import).
- Após migração de `angry-man`, aplicar `009_revoke_fn_admin_import.sql`. — Origem: [2026-05-11](#2026-05-11-revoke-fn-admin-import).
- Validar com a query do bloco "Validacao manual" no fim do SQL — esperado: apenas `service_role` (e owner) com EXECUTE. — Origem: [2026-05-11](#2026-05-11-revoke-fn-admin-import).
- Testar o pipeline de import após o revoke. — Origem: [2026-05-11](#2026-05-11-revoke-fn-admin-import).
- Auditar outras funções `SECURITY DEFINER` em `public` com EXECUTE para `PUBLIC` — query sugerida: ```sql SELECT n.nspname, p.proname, p.prosecdef FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'public' AND p.prosecdef = true; ``` — Origem: [2026-05-11](#2026-05-11-revoke-fn-admin-import).
- **Bloqueante**: validar no `angry-man` que nenhum fluxo chama `fn_web_login` com JWT autenticado (refresh, troca de conta, re-login). Se houver, refatorar antes. — Origem: [2026-05-11](#2026-05-11-revoke-fn-web-login).
- Aplicar `010_revoke_fn_web_login_authenticated.sql`. — Origem: [2026-05-11](#2026-05-11-revoke-fn-web-login).
- Validar com a query de "Validacao manual" no fim do SQL — esperado: apenas `anon` (e owner) com EXECUTE. — Origem: [2026-05-11](#2026-05-11-revoke-fn-web-login).
- Marcar warning 3 (`fn_web_login` × anon) como intencional no Supabase Advisor. — Origem: [2026-05-11](#2026-05-11-revoke-fn-web-login).
- **No projeto `angry-man` (fora deste repo)**: - Confirmar que `fn_web_login` retorna mensagem genérica em falha. - Implementar rate limiting via Edge Function ou proxy. — Origem: [2026-05-11](#2026-05-11-revoke-fn-web-login).
- Aplicar a migration no Supabase SQL Editor (produção). — Origem: [2026-05-11](#2026-05-11-rls-feriados).
- Confirmar no painel **Authentication → Policies** que `feriados` mostra RLS habilitado + 2 policies. — Origem: [2026-05-11](#2026-05-11-rls-feriados).
- Auditar outras tabelas criadas em migrations (não no `schema.sql`) para garantir que todas têm RLS — varredura rápida sugerida nas migrations 001-007. — Origem: [2026-05-11](#2026-05-11-rls-feriados).
- Aplicar `011_consolidar_rls_policies.sql` no Supabase SQL Editor. — Origem: [2026-05-11](#2026-05-11-supabase-performance-warnings).
- Aplicar `012_indexes_foreign_keys.sql` no Supabase SQL Editor. — Origem: [2026-05-11](#2026-05-11-supabase-performance-warnings).
- **Teste funcional crítico após 011**: logar com cada perfil (admin, gestor, gerente_comercial, supervisor, consultor) e validar que cada um vê apenas os dados esperados em `contratos` e `metas`. Sem isso, pode haver vazamento ou bloqueio indevido. — Origem: [2026-05-11](#2026-05-11-supabase-performance-warnings).
- Validar com queries do bloco "Validacao manual" no fim de cada SQL. — Origem: [2026-05-11](#2026-05-11-supabase-performance-warnings).
- Rodar o linter do Supabase de novo para confirmar que os 29 alertas (5 + 24) sumiram. — Origem: [2026-05-11](#2026-05-11-supabase-performance-warnings).
- **Reavaliar Grupo C em ~1-2 meses**: se índices listados abaixo continuarem sem uso, considerar drop. - `idx_feriados_ano_mes` - `idx_usuario_escopos_consultor_id` - `idx_usuario_escopos_regiao_id` - `idx_usuario_escopos_loja_id` - `idx_produtos_categoria_id` - `idx_usuarios_perfil` — Origem: [2026-05-11](#2026-05-11-supabase-performance-warnings).
- Avaliar uma UI admin para gerenciar `categoria_pts_id` (hoje só via SQL direto). Não é bloqueante. — Origem: [2026-05-12](#2026-05-12-categoria-pts-alias).
- PORTABILIDADE precisa ainda de cadastro manual a cada mês até decidirmos um caminho granular (por `Tabela`, possivelmente via produtos.tabela → pts diretamente, ignorando a categoria — mudança maior). — Origem: [2026-05-12](#2026-05-12-categoria-pts-alias).
- (Fase 2) Tabs internas em modo pontuação — Produtos, Regiões, Rankings, Em Análise, Detalhes etc. — Origem: [2026-05-12](#2026-05-12-dashboard-pontuacao).
- (Fase 2) Validar comportamento com perfis Supervisor e Consultor após login real — testado apenas via smoke test de imports + DFs vazios. — Origem: [2026-05-12](#2026-05-12-dashboard-pontuacao).
- Avaliar se faz sentido um expander de "Cancelados em pontos" (hoje o total em pts é calculado mas não exposto na UI). — Origem: [2026-05-12](#2026-05-12-dashboard-pontuacao).
- Validar com o usuário se a granularidade do mapeamento produto-meta tem 1-pra-1 ou se precisa de tabela de aliasing (similar ao alias de categoria de pontos em [progress/2026-04-a-07-consolidado.md#2026-05-12-categoria-pts-alias](2026-04-a-07-consolidado.md#2026-05-12-categoria-pts-alias)). — Origem: [2026-05-15](#2026-05-15-plano-meta-capped-realizado-elegivel).
- Decidir copy do sub-rótulo do card de % Meta — manter "MIX: R$ X" ou trocar por "Meta elegível: R$ X" para deixar a regra explícita ao usuário final. — Origem: [2026-05-15](#2026-05-15-plano-meta-capped-realizado-elegivel).
- Confirmar se o cancelamento (`kpis_cancel`) deve impactar o realizado elegível (subtrair cancelados antes do cap?). Hoje `total_vendas` já vem líquido dos filtros aplicados — verificar. — Origem: [2026-05-15](#2026-05-15-plano-meta-capped-realizado-elegivel).
- Implementação propriamente dita, após aprovação. — Origem: [2026-05-15](#2026-05-15-plano-meta-capped-realizado-elegivel).
- Fase 0 — auditoria SQL (descritivo acima). — Origem: [2026-05-20](#2026-05-20-plano-rls-anon-jwt).
- Responder perguntas em aberto (próxima seção) com o usuário antes de codar. — Origem: [2026-05-20](#2026-05-20-plano-rls-anon-jwt).
- Estimar duração de cada fase com o time. — Origem: [2026-05-20](#2026-05-20-plano-rls-anon-jwt).
- Definir ambiente de staging (atualmente parece não existir um isolado — todas as keys hoje apontam para o mesmo projeto Supabase). — Origem: [2026-05-20](#2026-05-20-plano-rls-anon-jwt).
- No angry-man, **fase manual (inicial)**: — Origem: [2026-05-21](#2026-05-21-pagamentos-online).
- Botão "Upload Pagamentos Online": parse CSV + filtro Grupo Produto + pré-validação de linhas mínimas + DELETE+INSERT atômico com advisory lock. — Origem: [2026-05-21](#2026-05-21-pagamentos-online).
- Botão "Limpar Pagamentos Online": DELETE simples. — Origem: [2026-05-21](#2026-05-21-pagamentos-online).
- Fluxo separado para UPSERT de `lojas.codigo_dna` a partir do Excel. — Origem: [2026-05-21](#2026-05-21-pagamentos-online).
- No angry-man, **fase automação (futura)**: — Origem: [2026-05-21](#2026-05-21-pagamentos-online).
- Cron horário para upload automático. — Origem: [2026-05-21](#2026-05-21-pagamentos-online).
- Cron diário 23:59 para limpeza. — Origem: [2026-05-21](#2026-05-21-pagamentos-online).
- Alerta de queda anormal de count entre uploads. — Origem: [2026-05-21](#2026-05-21-pagamentos-online).
- Smoke test em produção com o primeiro upload real. — Origem: [2026-05-21](#2026-05-21-pagamentos-online).
- Considerar adicionar coluna `data_status` nos filtros da aba (hoje sempre traz tudo que está na view; quando o truncate funcionar bem, vai estar sempre limitado ao dia). — Origem: [2026-05-21](#2026-05-21-pagamentos-online).
- Acompanhar primeiros ciclos de upload reais para conferir que o número se mantém estável entre uploads do mesmo dia. — Origem: [2026-05-22](#2026-05-22-migration-016-aplicada).
- Smoke test do primeiro upload real via angry-man. — Origem: [2026-05-22](#2026-05-22-migrations-014-015-aplicadas).
- Acompanhar log de queda anormal (delta `count_anterior → count_novo`) nos primeiros ciclos. — Origem: [2026-05-22](#2026-05-22-migrations-014-015-aplicadas).
- Aplicar migration 014 (já com o filtro simplificado). — Origem: [2026-05-22](#2026-05-22-pagamentos-online-filtro-simples).
- Smoke test pós-aplicação com upload real. — Origem: [2026-05-22](#2026-05-22-pagamentos-online-filtro-simples).
- Confirmar com operação se há outros bancos de portabilidade (Bradesco, Pan, etc) que devem entrar no mapping. — Origem: [2026-06-01](#2026-06-01-portabilidade-alias-banco-e-meta-encerrada).
- Avaliar se faz sentido remover a flag `categoria_pts_id` da migration 013 para PORTABILIDADE (atualmente NULL, ok), ou explicitar via comentário que o alias por banco é resolvido em app-side. — Origem: [2026-06-01](#2026-06-01-portabilidade-alias-banco-e-meta-encerrada).
- Testes em `tests/test_kpi_produtos.py` estão obsoletos (esperam coluna `Pontos` que não existe mais) — não relacionado a esta task, mas vale atualizar. — Origem: [2026-06-01](#2026-06-01-portabilidade-alias-banco-e-meta-encerrada).
- **Suíte de testes desatualizada:** `pytest` = 24 passam / 7 falham. As 7 falhas estão em `tests/test_kpi_produtos.py`, que importa de `src/dashboard/kpi_dashboard.py` (módulo **obsoleto**) e espera a coluna `'Pontos Médio/Consultor'` que **não existe mais** em nenhum lugar do código. Falhas pré-existentes, não relacionadas ao bump. — Origem: [2026-06-09](#2026-06-09-bump-deps-shimmer).
- **Cobertura baseline = 3%** (`--cov=src`). Módulos KPI ativos (`src/dashboard/kpis/*`) estão em **0%**; o único testado é o obsoleto `kpi_dashboard.py` (49%). Redirecionar testes para os módulos ativos antes de expandir cobertura. — Origem: [2026-06-09](#2026-06-09-bump-deps-shimmer).
- `tests/test_kpi_dashboard.py` ainda testa o módulo **obsoleto** `kpi_dashboard.py` (10 testes verdes) — migrar/remover quando o módulo for descontinuado. — Origem: [2026-06-09](#2026-06-09-bump-deps-shimmer).
- Opcional: `title=` em alertas (`st.info/warning/error/success`, ~76 chamadas) e `st.bottom` para a barra "Atualizado em" — apresentados ao usuário, não adotados nesta sessão. — Origem: [2026-06-09](#2026-06-09-bump-deps-shimmer).
- Opcional: adotar paleta `petroff10`/novos colormaps nos relatórios PDF. — Origem: [2026-06-09](#2026-06-09-bump-deps-shimmer).
- **Aplicar `031_reconquista_drop_v1.sql`** (DESTRUTIVO — remove `macicas`, `reconquista_snapshot` ~6410 linhas, views/RPCs v1). Criada, **não aplicada**. `lojas.sucessora_id`/`ativo` mantidos (sucessora_id é usado pela RPC v2). — Origem: [2026-06-12](#2026-06-12-reconquista-v2).
- **sem_consultor (122 linhas / 67 nomes)**: 18 nomes casariam ignorando acento/caixa (arquivo sem acento vs cadastro com acento) — recuperáveis com `unaccent` no match (exige extensão + migration 032, a confirmar). 49 nomes são ausências reais do cadastro (conciliação operacional). `consultor_nome` bruto fica persistido. — Origem: [2026-06-12](#2026-06-12-reconquista-v2).
- ETL recorrente no `angry-man`: portar o contrato de `docs/RECONQUISTA_V2_ETL.md`. — Origem: [2026-06-12](#2026-06-12-reconquista-v2).
- `aplicar_rls_supervisores` continua sendo reutilizada no filtro de UI (`app.py` ~L980); para admin/gestor ela não estreita por loja selecionada. Não tocado (fora do escopo de metas) — avaliar se é o comportamento desejado. — Origem: [2026-06-16](#2026-06-16-metas-rls-desacoplado-de-contratos).
- Validação visual no dashboard rodando (Supabase) — não executado nesta sessão. — Origem: [2026-06-17](#2026-06-17-reconquista-previa-proxima-apuracao).
- **#4 profundo:** orquestração de KPIs (~120 linhas) e dispatch de abas (~250 linhas) em `main()` continuam inline. Decompor com segurança pede um **objeto de contexto/estado** (em vez de ~20 parâmetros) e, idealmente, um smoke test de runtime do dashboard antes. — Origem: [2026-06-18](#2026-06-18-design-patterns-reuso-manutencao).
- **#5 profundo:** separar compute × render nas funções `render_*` de `kpi_cards_reforma.py` (SRP). Vale criar cobertura de teste de UI primeiro. — Origem: [2026-06-18](#2026-06-18-design-patterns-reuso-manutencao).
- Validação visual no dashboard rodando (Supabase) — não executado. — Origem: [2026-06-18](#2026-06-18-metas-regionais-desacopladas-de-contratos).
- **Decisão do usuário** sobre achados adiados do review: #2 `_filtrar_metas_ui` (consultor sem contrato → metas zeram), #6 fetch ansioso do `clientes_prox` (prévia colapsada), #7 helper de card (refator de display, sem cobertura de teste), #5 nome de loja duplicado → REGIAO arbitrária, #9 refator do `aplicar_rls_metas`. — Origem: [2026-06-18](#2026-06-18-metas-regionais-desacopladas-de-contratos).
- Regiões com meta mas **zero** contrato no período não aparecem na aba (o loop itera `df["REGIAO"].unique()` dos contratos) — caso raro, não tratado. — Origem: [2026-06-18](#2026-06-18-metas-regionais-desacopladas-de-contratos).
- Decidir se o 13º (`CNC_13`) deve ganhar coluna própria nesta visão. — Origem: [2026-06-23](#2026-06-23-filtro-gestao-consultores).
- Sem teste de UI para `render_tab_gestao` (cobertura só na camada de KPI) — alinhar com o padrão do projeto para abas Streamlit. — Origem: [2026-06-23](#2026-06-23-filtro-gestao-consultores).
- Aplicar migration 032 no Supabase e validar por SQL manual (`SELECT classificacao, count(*) FROM obter_cancelados_classificados(...)`). — Origem: [2026-06-25](#2026-06-25-cancelados-contencao-redigitacao).
- Remover `obter_contratos_cancelados` em migration futura (`DROP FUNCTION`) quando confirmado que nada mais a consome. — Origem: [2026-06-25](#2026-06-25-cancelados-contencao-redigitacao).
- Avaliar índice funcional sobre o nome normalizado se a RPC ficar lenta. — Origem: [2026-06-25](#2026-06-25-cancelados-contencao-redigitacao).
- **Escopo consultor:** apontar oportunidades capturadas por outro consultor (perda de venda) — requer RPC `SECURITY DEFINER` restrita ao próprio consultor (RLS normal bloqueia ver a venda do outro). Em definição. — Origem: [2026-06-25](#2026-06-25-cancelados-contencao-redigitacao).
- UI (streamlit-ui-specialist): renderizar os DataFrames nos cards expansíveis, aplicando formatters de moeda/percentual de `conventions.md`. — Origem: [2026-06-25](#2026-06-25-detalhes-cards-kpi).
- Data layer (data-layer-supabase): confirmar que o loader do RPC `obter_digitacao_diaria` entrega `data_cadastro`/`qtd_digitada`/`valor_digitado` minúsculas sem renomear. — Origem: [2026-06-25](#2026-06-25-detalhes-cards-kpi).
- Validar com o usuário: definição de "quantidade" (VALOR>0) e a base default das médias na UI (consultor vs. loja por perfil). — Origem: [2026-06-25](#2026-06-25-detalhes-cards-kpi).
- Atualizar `docs/agents/rls.md`: substituir `pol_contratos_consultor` por `pol_contratos_select` (consolidada na 011) e esclarecer que a RLS de `contratos` é **server-side real**, sendo o `aplicar_rls` client-side uma camada adicional (defesa em profundidade), não a barreira primária. — Origem: [2026-06-25](#2026-06-25-rls-server-side-contratos-divergencia).
- Revisar a auto-memória "RLS fail-closed / RLS é client-side" à luz disso (a afirmação "RLS é client-side" vale para o filtro em `df`, mas há RLS server-side em `contratos`). — Origem: [2026-06-25](#2026-06-25-rls-server-side-contratos-divergencia).
- Aplicar a migration 035 no Supabase SQL Editor (ainda não aplicada). — Origem: [2026-06-25](#2026-06-25-rls-server-side-contratos-divergencia).
- Validação visual no app (`.venv/bin/streamlit run app.py`). — Origem: [2026-06-26](#2026-06-26-cancelados-cards-pivots).
- Replicar nas 2 páginas restantes: Média/Consultor e Média/Loja. — Origem: [2026-06-26](#2026-06-26-cancelados-cards-pivots).
- Aplicar a 036 no Supabase SQL Editor e confirmar tempo < 15s no periodo 6/2026 (sem psql/EXPLAIN no ambiente do agente). — Origem: [2026-06-26](#2026-06-26-cancelados-redig-setbased-036).
- Validar que a contagem de `redigitada` no dashboard bate com a 034 apos aplicar (deve ser identica — so o plano mudou). — Origem: [2026-06-26](#2026-06-26-cancelados-redig-setbased-036).
- Nenhuma. Demais loaders de nível-contrato já paginam. — Origem: [2026-06-26](#2026-06-26-digitacao-detalhe-paginacao).
- **Aplicar a migração 037 no Supabase SQL Editor.** Até lá, o loader chama um RPC inexistente e o quadro quebra. (Migração imutável: 037 é nova, não edita o 035.) — Origem: [2026-06-26](#2026-06-26-digitacao-ultimo-dia-detalhe).
- Conferir no app que o Total do pivot == "Digitados" do dia nos 7 dias. — Origem: [2026-06-26](#2026-06-26-digitacao-ultimo-dia-detalhe).
- Commit das mudanças (a pedido do usuário, ainda não feito). — Origem: [2026-06-26](#2026-06-26-drilldown-cards-rls-supervisor-consultor).
- Validação visual no app rodando (`.venv/bin/streamlit run app.py`): larguras dos cards/pivots e a coluna estreita (2/5) da digitação. — Origem: [2026-06-26](#2026-06-26-em-analise-cards-pivots).
- Replicar o padrão (cards + pivot) nas 3 páginas restantes: Cancelados, Média/Consultor, Média/Loja. — Origem: [2026-06-26](#2026-06-26-em-analise-cards-pivots).
- Avaliar dimensão das linhas por perfil (gerente→região, supervisor→loja, consultor→produto) quando formos além do nível gerencial. — Origem: [2026-06-26](#2026-06-26-em-analise-cards-pivots).
- Validação visual no app das 4 telas (`.venv/bin/streamlit run app.py`). — Origem: [2026-06-26](#2026-06-26-medias-cards-fechamento).
- Suíte: 184 passes; ruff limpo (sem testes novos — só UI nesta etapa). — Origem: [2026-06-26](#2026-06-26-medias-cards-fechamento).
- `ui/charts.py`: hovertemplates usam `%{x|%d/%m}` (sem ano). — Origem: [2026-06-26](#2026-06-26-padronizacao-datas-ddmmaaaa).
- `tabs/evolucao.py:40`: `strftime("%d/%m")` (anotação, sem ano). — Origem: [2026-06-26](#2026-06-26-padronizacao-datas-ddmmaaaa).
- `feriados_mgmt.py`: `strftime("%A")` → dia da semana em inglês (locale), não é formato de data mas é inconsistente. — Origem: [2026-06-26](#2026-06-26-padronizacao-datas-ddmmaaaa).
- Caminho AG Grid (`_build_aggrid_options`) não formata datas; hoje **inerte** (nenhum caller usa `usar_aggrid=True`). — Origem: [2026-06-26](#2026-06-26-padronizacao-datas-ddmmaaaa).
- Aplicar a 039 no Supabase SQL Editor (secao 1 reescreve `contratos` — janela de baixo movimento) e rodar os `EXPLAIN ANALYZE` antes/depois no periodo de maior volume (ex.: 6/2026) para quantificar o ganho. — Origem: [2026-06-29](#2026-06-29-cancelados-cliente-norm-039).
- Confirmar que a contagem por `classificacao` e identica antes x depois (so o plano deve mudar, nao o resultado). — Origem: [2026-06-29](#2026-06-29-cancelados-cliente-norm-039).
- Avaliar se `v_pontuacao_efetiva` e realmente objeto morto e, se sim, DROP em migration futura + corrigir docstring do `app.py`. — Origem: [2026-06-29](#2026-06-29-cancelados-cliente-norm-039).
- (Backlog perf, fora desta migration) loader de `v_contratos_dashboard`: trocar `select("*")` por colunas explicitas e montar o DataFrame sem o loop de dicts; indices compostos `(periodo_id, loja_id)`. — Origem: [2026-06-29](#2026-06-29-cancelados-cliente-norm-039).
- Aplicar migration 042 no Supabase. — Origem: [2026-06-29](#2026-06-29-digitacao-detalhe-rls-e-janela).
- Confirmar remoção de `carregar_digitacao_diaria` e wrappers órfãos. — Origem: [2026-06-29](#2026-06-29-digitacao-detalhe-rls-e-janela).
- Corrigir docstrings de loaders que afirmam "RLS server-side restringe" (o recorte é client-side neste runtime) — varrer `loaders.py`. — Origem: [2026-06-29](#2026-06-29-digitacao-detalhe-rls-e-janela).
- (Aberto da sessão anterior) validar índices 040 via EXPLAIN como não-admin; paralelizar reads independentes da primeira carga. — Origem: [2026-06-29](#2026-06-29-digitacao-detalhe-rls-e-janela).
- Rodar os EXPLAIN ANALYZE da 040 (perfil nao-admin) e manter so os indices efetivamente usados; derrubar o resto. — Origem: [2026-06-29](#2026-06-29-perf-loader-pagos-e-indices).
- Confirmar (DROP em migration futura) se `v_pontuacao_efetiva` e realmente objeto morto — grep nao achou consumo em runtime. — Origem: [2026-06-29](#2026-06-29-perf-loader-pagos-e-indices).
- (Opcional) vetorizar os `.apply(axis=1)` triviais em `tabs/em_analise.py`, `tabs/regioes.py` (ganho pequeno, dados ja agregados). — Origem: [2026-06-29](#2026-06-29-perf-loader-pagos-e-indices).
- Aplicar a migration 041 no Supabase SQL Editor (sem isso, a "Digitação do Último Dia" segue como 1 coluna com label amigável — as outras 2 já separam). — Origem: [2026-06-29](#2026-06-29-split-pack-detalhe-cards).
- Ordenação das colunas segue alfabética (convenção do pivot) → FGTS / Antecipação / 13o ficam intercalados com CLT/CNC/etc. Se quiser agrupá-los, é mudança de ordenação separada. — Origem: [2026-06-29](#2026-06-29-split-pack-detalhe-cards).
- Aplicar **053** no Supabase e importar o arquivo novo (com a flag). — Origem: [2026-07-03](#2026-07-03-reconquista-elegibilidade-e-faixa-premio).
- **angry-man** (ETL recorrente) precisa enviar `flag_elegibilidade` no import de reconquista — mesmo contrato do script local. Fica junto do trabalho pendente do angry-man. — Origem: [2026-07-03](#2026-07-03-reconquista-elegibilidade-e-faixa-premio).
- **Digitação detalhe (048)** — `obter_digitacao_diaria_detalhe` ainda resolve região por `data_cadastro`. Alimenta só a página de drill-down de digitação (não o "Onde Agir Agora"). Mesma classe de decisão — o usuário deve confirmar se alinha à região atual (digitação = atividade recente). — Origem: [2026-07-03](#2026-07-03-regiao-ancora-por-eixo-da-view).
- Aplicar **051 e 052** no Supabase SQL Editor (nesta ordem) e limpar cache do app ("Atualizar Dados"). — Origem: [2026-07-03](#2026-07-03-regiao-ancora-por-eixo-da-view).
- Validar perf da 052 com `EXPLAIN ANALYZE` (a RPC opera perto do `statement_timeout` de 15s; a 052 **remove** um LATERAL, então deve melhorar). — Origem: [2026-07-03](#2026-07-03-regiao-ancora-por-eixo-da-view).
- Validar visualmente com SO em dark: widgets nativos devem permanecer light até o usuário trocar o toggle custom. — Origem: [2026-07-07](#2026-07-07-fix-theme-dark-nativo-vs-css-custom).
- Migração ao tema nativo dual — requisito central: **colapsar as 3 fontes de estado de tema em 1** (hoje: tema nativo do config, `st.session_state["theme"]`/`--mg-*`, e `localStorage.mgcred_theme` + JS de detecção). Desenho validado contra a 1.58: 1. — Origem: [2026-07-07](#2026-07-07-fix-theme-dark-nativo-vs-css-custom).
- Validar visualmente com perfis reais (gerente comercial deve ver só sua região no bloco; supervisor/consultor não devem ver o bloco). — Origem: [2026-07-07](#2026-07-07-rankings-sem-producao).
- Avaliar vigência temporal para consultores (ledger análogo a `loja_regiao_vigencia`) se o histórico de "sem produção" por mês passado se mostrar relevante. — Origem: [2026-07-07](#2026-07-07-rankings-sem-producao).
- Blocos 3 e 4 da revisão: `bind` nos filtros (URLs compartilháveis), `sac.segmented` → `st.segmented_control`, `st.navigation`/`st.Page`, redução de CSS frágil (`data-testid`), avaliação de remoção de `streamlit-aggrid` (hoje desativado por padrão) e `streamlit-antd-components`. — Origem: [2026-07-07](#2026-07-07-ui-ux-streamlit-158-bloco1-2).
- Validar visualmente ordenação das colunas moeda/data nas tabelas em produção. — Origem: [2026-07-07](#2026-07-07-ui-ux-streamlit-158-bloco1-2).
- Acompanhar `temp_files`/`temp_bytes` por 48h (baseline anotado na conversa). — Origem: [2026-07-08](#2026-07-08-disk-io-budget-diagnostico-work-mem).
- Achado da auditoria: existe um clone VAZIO de `contratos` em outro schema (índices homônimos com 8KB/0 scans). Identificar schema e decidir limpeza. — Origem: [2026-07-08](#2026-07-08-disk-io-budget-diagnostico-work-mem).
- Aplicar spec do upsert no repo do ETL. — Origem: [2026-07-08](#2026-07-08-disk-io-budget-diagnostico-work-mem).
- `SELECT extensions.pg_stat_statements_reset();` para janela limpa de medição pós-correções. — Origem: [2026-07-08](#2026-07-08-disk-io-budget-diagnostico-work-mem).
- Decisão do upgrade de plano/compute. — Origem: [2026-07-08](#2026-07-08-disk-io-budget-diagnostico-work-mem).
- (Backlog, CPU/latência) reduzir reexecução das RPCs paginadas: RPC devolvendo JSON único (`json_agg`) e/ou keyset pagination em `v_contratos_dashboard`; índice em `contratos (cliente_norm)`. — Origem: [2026-07-08](#2026-07-08-disk-io-budget-diagnostico-work-mem).
- 2 órfãos `Ativo (a)` restantes (não tocados pela carga — corrigir status no cadastro): **TAIS DA SILVA BARRETO** (Caxias Centro, updated 04/2026) e **HELOISA HELENA MARIA CARLOS** (Caxias Guanabara, updated 03/2026). Varredura global (todas as regiões, universo de 161) confirmou que são os ÚNICOS casos. UPDATE bloqueado pelo classificador de permissões — SQL entregue ao usuário p/ rodar no SQL Editor (2 linhas, status='Desligado (a)' + updated_at=now()). — Origem: [2026-07-08](#2026-07-08-universo-consultores-dedup-e-vai-e-vem).
- Dashboard local rodando desde 12:47 (antes do fix e da carga) — reiniciar o `streamlit run` para servir código novo + dados frescos. — Origem: [2026-07-08](#2026-07-08-universo-consultores-dedup-e-vai-e-vem).
- `contar_consultores` e visões de prioridades/aceleradores por **loja** não filtram backoffice — só relevante no caso raro de contrato pago não remanejado; fora do escopo por decisão do usuário (eixo consultor apenas). — Origem: [2026-07-08](#2026-07-08-universo-consultores-dedup-e-vai-e-vem).
- Usuário: rodar 055 no SQL Editor + **restart do projeto** (ativa a 054 no pool) + baseline `temp_files`/`temp_bytes` + `pg_stat_statements_reset()`. — Origem: [2026-07-09](#2026-07-09-keyset-pagination-rpcs-json).
- Usuário: rodar 056 e conferir `work_mem=12MB` via REST (curl no corpo da migration). — Origem: [2026-07-09](#2026-07-09-keyset-pagination-rpcs-json).
- Usuário: rodar 057 (aditiva; não quebra o app em produção) e só então deployar este código. — Origem: [2026-07-09](#2026-07-09-keyset-pagination-rpcs-json).
- Medição 48h pós-deploy: `temp_files` ~parado; nenhum `temp_blks_written > 0` nas queries do dashboard; cancelados com 1 execução por cache-miss; gráfico do Disk IO Budget. — Origem: [2026-07-09](#2026-07-09-keyset-pagination-rpcs-json).
- Repo do ETL (externo): aplicar spec `IS DISTINCT FROM` + TRUNCATE — enquanto não aplicada, parte do consumo persiste (WAL + autovacuum). — Origem: [2026-07-09](#2026-07-09-keyset-pagination-rpcs-json).
- Decisão do upgrade Free/Nano → Pro/Micro. — Origem: [2026-07-09](#2026-07-09-keyset-pagination-rpcs-json).
- Clone vazio de `contratos` em outro schema (achado da auditoria de 08/jul) — identificar e limpar. — Origem: [2026-07-09](#2026-07-09-keyset-pagination-rpcs-json).
- Futuro: dropar `fn_diag_work_mem` e as RPCs paginadas originais quando a medição fechar (migration própria, com aprovação). — Origem: [2026-07-09](#2026-07-09-keyset-pagination-rpcs-json).
- Decisão migration 031 (destrutiva: dropa reconquista_snapshot ~6.410 linhas de histórico v1 + macicas + funções v1). Rodá-la elimina os 3 idx_rsnap_* e os zumbis revogados na 058. — Origem: [2026-07-09](#2026-07-09-linter-security-performance-058-060).
- angry-man: remover idx_produtos_categoria_id do database/schema.sql; aplicar spec IS DISTINCT FROM + TRUNCATE. — Origem: [2026-07-09](#2026-07-09-linter-security-performance-058-060).
- Opcional (decisão do usuário): `ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE EXECUTE ON FUNCTIONS FROM anon, authenticated` — novas funções nasceriam sem grant; exige GRANT explícito em toda RPC de leitura (padrão já seguido). — Origem: [2026-07-09](#2026-07-09-linter-security-performance-058-060).
- Re-rodar Security/Performance Advisor para confirmar que os 14 warnings sumiram. — Origem: [2026-07-09](#2026-07-09-linter-security-performance-058-060).
- Executar a migration 061 no Supabase SQL Editor. — Origem: [2026-07-09](#2026-07-09-rename-tipos-clt-ant-benef).
- **Corrigir o mapeamento tipo → categoria no ETL (repo angry-man)** — `produtos` sofre upsert integral a cada import; sem essa correção, cada import desfaz o backfill da 061 (o fallback do loaders.py mitiga no dashboard). — Origem: [2026-07-09](#2026-07-09-rename-tipos-clt-ant-benef).
- Confirmar se a planilha de pontuação também adotou os nomes novos e, se sim, atualizar o mapeamento correspondente. — Origem: [2026-07-09](#2026-07-09-rename-tipos-clt-ant-benef).
- Usuário: corrigir alocação dos supervisores na planilha/cadastro que alimenta o angry-man (lista acima) + remover a linha duplicada da MONICA. UPDATE manual no banco é revertido pelo upsert integral do ETL a cada import. — Origem: [2026-07-09](#2026-07-09-supervisor-como-consultor-exclusao-global).
- Decidir destino de `aplicar_rls_supervisores` (sem chamadores). — Origem: [2026-07-09](#2026-07-09-supervisor-como-consultor-exclusao-global).
- Possível melhoria: normalizar comparação em `excluir_supervisores` (strip/upper) como produtos.py faz — hoje o match é exato e funciona porque ETL uniformiza. — Origem: [2026-07-09](#2026-07-09-supervisor-como-consultor-exclusao-global).
- Usuário: corrigir as 5 lojas em `configuracao/Supervisores.xlsx` (angry-man) ANTES do próximo import — senão os pares antigos são re-inseridos. — Origem: [2026-07-09](#2026-07-09-supervisor-como-consultor-exclusao-global).
- Usuário: rodar 062 e 063 no SQL Editor. — Origem: [2026-07-09](#2026-07-09-supervisor-como-consultor-exclusao-global).
- Usuário: redeploy da Edge Function `reconquista-rpc` (`supabase functions deploy reconquista-rpc`) — sem isso o import de supervisores em modo web falha com "RPC sem endpoint web mapeado"/"Funcao nao permitida". Electron funciona só com a 063 aplicada. — Origem: [2026-07-09](#2026-07-09-supervisor-como-consultor-exclusao-global).
- Usuário: corrigir as 5 lojas na planilha; a partir daí um import concilia tudo sozinho (a 062 corrige a produção já, antes do ciclo de deploy do angry-man). — Origem: [2026-07-09](#2026-07-09-supervisor-como-consultor-exclusao-global).
- **`detalhe_analise_por_produto` e `detalhe_cancelados_por_produto` não são chamados por nenhuma tela** (só por testes) — as páginas de detalhe usam os *pivots* (`detalhe_*_pivot`). Ficaram consistentes com as irmãs, mas são candidatas a remoção. **Não apagadas** — decisão do usuário. — Origem: [2026-07-29](#2026-07-29-nomenclatura-pack-produtos).
- Validar visualmente o card de meta do pack e o eixo do gráfico de produtos com o rótulo longo (não roda headless). — Origem: [2026-07-29](#2026-07-29-nomenclatura-pack-produtos).
- Segue valendo o follow-up do ETL (repo angry-man): tipos renomeados voltam com `categoria_id NULL`; o fallback client-side é mitigação. Ver [2026-04-a-07-consolidado.md#2026-07-09-rename-tipos-clt-ant-benef](2026-04-a-07-consolidado.md#2026-07-09-rename-tipos-clt-ant-benef). — Origem: [2026-07-29](#2026-07-29-nomenclatura-pack-produtos).
- `obter_digitacao_diaria_detalhe` pré-agrega no banco e não expõe `tipo_produto` — linhas sem categoria seguem fora do desmembramento naquele pivot. — Origem: [2026-07-29](#2026-07-29-nomenclatura-pack-produtos).
- **Corrigir o mapeamento tipo → categoria no ETL (repo angry-man)** — segue valendo o follow-up de `2026-04-a-07-consolidado.md#2026-07-09-rename-tipos-clt-ant-benef`; o fallback client-side é mitigação, não correção. — Origem: [2026-07-29](#2026-07-29-subproduto-analiticos).
- **Digitação detalhe segue sem grupo** — a RPC `obter_digitacao_diaria_detalhe` pré-agrega por `grupo_dashboard`/`categoria_codigo` no banco e não expõe `tipo_produto`, então o fallback client-side **não** alcança esses pivots: em jul/2026, 533 das 2.974 linhas voltam com grupo e categoria NULL (CLT / Ant. de Benef. / Conta Simples). Correção exige o fix no ETL ou uma migration que devolva `tipo_produto`. — Origem: [2026-07-29](#2026-07-29-subproduto-analiticos).
- Quadro de MIX por subproduto (% REFIN vs NOVO vs MARGEM COMPLEMENTAR por loja/consultor) — usuário adiou para tarefa separada. Dado já disponível no DF; em jul/2026 o CNC é 84% REFIN, informação hoje invisível nos KPIs. — Origem: [2026-07-29](#2026-07-29-subproduto-analiticos).
- **Faixa móvel no preset** ("últimos N dias", "mês anterior fechado"): datas absolutas envelhecem, e presets de período são justamente os que o gestor quer reusar todo mês. — Origem: [2026-07-30](#2026-07-30-gestao-intervalo-de-datas).
- Medir o custo real de um intervalo de 6–12 meses no Nano antes de divulgar a função para todos os gestores. O teto de 12 é um chute conservador, não uma medição. — Origem: [2026-07-30](#2026-07-30-gestao-intervalo-de-datas).
- O modo cadastro não alcança contrato pago no futuro. Se isso incomodar na prática, a saída é uma query por `data_cadastro` direto na view (aí sim sem passar por `periodo_id`). — Origem: [2026-07-30](#2026-07-30-gestao-intervalo-de-datas).
- Sem `st.form`, mudar uma data recarrega a aba inteira — agora com custo de N meses. Candidato natural a `st.form` na próxima rodada. — Origem: [2026-07-30](#2026-07-30-gestao-intervalo-de-datas).
- Migrar `_MESES_PT` de `src/dashboard/ui/header.py` e o dict inline de `app.py:714` para `MESES_PT` em settings (3 cópias hoje). — Origem: [2026-07-30](#2026-07-30-gestao-intervalo-de-datas).
- Se o Streamlit passar a aceitar locale no `date_input`, remover os atalhos é opcional — eles ganharam valor próprio, independente do idioma. — Origem: [2026-07-30](#2026-07-30-gestao-intervalo-de-datas).
- Aceleradores não respeitam `conta_pontuacao`/pontuação — são contagem pura, como nos rankings. Se a gestão pedir "peso" por acelerador, aí sim entra a tabela de pontuação. — Origem: [2026-07-30](#2026-07-30-gestao-intervalo-de-datas).
- O universo do RH continua governando só o nível consultor; nos demais níveis, entidade sem nenhum contrato no período não aparece. Vale decidir se loja/região zeradas devem entrar. — Origem: [2026-07-30](#2026-07-30-gestao-intervalo-de-datas).
- **Aplicar a migration 064 no Supabase.** Até lá a barra de presets mostra "Presets indisponiveis" e o resto da aba funciona normalmente. — Origem: [2026-07-30](#2026-07-30-gestao-ondas-2-e-3).
- Validar com um gestor se `Total` seguindo o critério é a leitura esperada em todas as telas da aba (mudança de semântica em relação à onda 1, onde `Total` era sempre o MIX). — Origem: [2026-07-30](#2026-07-30-gestao-ondas-2-e-3).
- Sem `st.form`, cada `number_input` refaz a agregação inteira. Agora há mais eixos e a matriz por consultor é maior (valor + qtd por produto); medir com ~112 consultores antes de decidir. — Origem: [2026-07-30](#2026-07-30-gestao-ondas-2-e-3).
- `_norm_nome` segue importado de `kpis/rankings.py`. Com o nível Supervisor, o módulo ganhou um terceiro uso do normalizador — candidato a promoção para `src/shared/`. — Origem: [2026-07-30](#2026-07-30-gestao-ondas-2-e-3).
- Validar visualmente pós-login em 768px / 1024px / 1366px — a verificação feita foi boot do app (HTTP 200, sem exceção), suíte (372 passed) e `ruff check`; a nav só renderiza autenticada. — Origem: [2026-07-31](#2026-07-31-responsividade-nav-e-cards).
- **Código morto a remover (aguarda autorização):** regras `.ant-tabs*` em `assets/dashboard_style.css` (seção "Ant Design: tabs" e o `:focus-visible` correspondente) nunca se aplicaram — o `sac` vive em iframe. Não foram removidas nesta sessão. — Origem: [2026-07-31](#2026-07-31-responsividade-nav-e-cards).
- **Mesmo padrão de linha rígida em outras fileiras de card** (`kpi_cards_reforma.py:172` e `:309`, `kpi_cards_pontuacao.py:116` e `:204`): `display:flex` sem `flex-wrap` e cards `flex:1`. Abaixo de ~1000px os cards espremem em vez de quebrar. Só a fileira de Aceleradores foi ajustada nesta sessão (era a pedida). Fix é uma linha por fileira: `flex-wrap:wrap` no container e `flex:1 1 220px; min-width:0` no card. Aguarda autorização. — Origem: [2026-07-31](#2026-07-31-responsividade-nav-e-cards).
- `sac.tabs` continua em uso em sub-navegações (`rankings.py`, `analiticos.py`), com poucos itens. Mesmo risco de overflow, menor probabilidade. Avaliar migração se crescerem. — Origem: [2026-07-31](#2026-07-31-responsividade-nav-e-cards).
- Alturas de gráfico realmente por breakpoint de viewport exigiriam sondar a largura no cliente (dependência nova) — não instalado. — Origem: [2026-07-31](#2026-07-31-responsividade-nav-e-cards).
- **Validação manual pós-login ainda pendente:** CSS de tema injetado dentro dos iframes do `sac` (divisores e sub-abas de rankings/analíticos **no modo dark** — é onde a falha apareceria); pills da nav principal e cards recalibrados. — Origem: [2026-07-31](#2026-07-31-upgrade-streamlit-160).
- Modernização de anotações de tipo (UP006/UP045, ~470 ocorrências, auto-fixáveis) + BLE001/DTZ005 (exigem julgamento) — tarefa própria, se e quando for decidido alargar o `select`. — Origem: [2026-07-31](#2026-07-31-upgrade-streamlit-160).
- `st.metric` com delta zero passou a renderizar cinza neutro em vez de colorido — mudança cosmética que atinge os ~20 `st.metric` de `analiticos.py` / `detalhes.py`. Confirmar se é aceitável. — Origem: [2026-07-31](#2026-07-31-upgrade-streamlit-160).
- `streamlit-antd-components` continua em 0.3.2, última release em **janeiro/2024**. Não há versão nova — a saída real é migrar as sub-navegações para componentes nativos. — Origem: [2026-07-31](#2026-07-31-upgrade-streamlit-160).
- Pacotes instalados e não importados por nenhum arquivo (`matplotlib`, `openpyxl`, `pyiceberg`, `strictyaml`, `flake8`, `autopep8`, `isort`) — resíduo do pipeline de relatórios removido. Nada foi desinstalado; aguarda autorização. — Origem: [2026-07-31](#2026-07-31-upgrade-streamlit-160).
- Feita em dois passos, para poder atribuir regressão: — Origem: [2026-07-31](#2026-07-31-upgrade-streamlit-160).
- **Passo A:** pandas `3.0.2 → 3.0.5`, plotly `6.7.0 → 6.9.0`, pytest `9.0.3 → 9.1.1`, ruff `0.15.7 → 0.16.1`. — Origem: [2026-07-31](#2026-07-31-upgrade-streamlit-160).
- **Passo B (isolado):** numpy `2.4.6 → 2.5.1` — separado por ser o único capaz de mexer em resultado numérico. — Origem: [2026-07-31](#2026-07-31-upgrade-streamlit-160).
- Ambos: 372 passed, `pip check` limpo, boot HTTP 200. A suíte foi rodada também com `-W error::DeprecationWarning` (deprecation vira falha) e passou igual — nenhum caminho nosso encosta em API depreciada do pandas 3.0.5 / numpy 2.5.1. — Origem: [2026-07-31](#2026-07-31-upgrade-streamlit-160).
- `requirements.txt` atualizado. Validação manual do usuário: os botões ‹ › dos carrosséis MIX seguem funcionando na 1.60 — confirma que o acesso `window.parent.document` a partir do `st.iframe` sobreviveu. — Origem: [2026-07-31](#2026-07-31-upgrade-streamlit-160).
- O ruff `0.16` **ampliou o conjunto default de regras**. Sem nenhuma alteração de código, `ruff check src/ app.py` — o gate documentado no `CLAUDE.md` — saiu de "All checks passed" para **635 erros**. O projeto não tinha config de ruff, então herdava o default da ferramenta. — Origem: [2026-07-31](#2026-07-31-upgrade-streamlit-160).
- Diagnóstico (não presumido): rodando o próprio 0.16.1 restrito ao escopo antigo, `ruff check --select E4,E7,E9,F src/ app.py` volta a "All checks passed" — ou seja, **zero problema real**. Distribuição dos 635: UP006 266, UP045 204 (juntas 74%, só modernização de anotação de tipo), C408 43, UP035 39, I001 16, BLE001 11, DTZ005 9, resto ~47. — Origem: [2026-07-31](#2026-07-31-upgrade-streamlit-160).
- Criado `ruff.toml` com `[lint] select = ["E4","E7","E9","F"]`. Justificativa: **desacopla o gate de lint da versão da ferramenta**. Sem `select` explícito, subir o ruff é mudança de escopo disfarçada — o comando passa a significar outra coisa. Todo o resto (line-length, target-version, excludes) ficou no default de propósito: o objetivo é congelar o comportamento que o projeto já tinha, não introduzir convenção nova. — Origem: [2026-07-31](#2026-07-31-upgrade-streamlit-160).
- Efeito colateral bom: com `select` explícito, o piso `ruff>=0.15.0` do `requirements-dev.txt` deixa de ser um problema para quem monta o ambiente do zero — não foi preciso pinar a versão. — Origem: [2026-07-31](#2026-07-31-upgrade-streamlit-160).
- Alternativas descartadas: (a) voltar para o ruff 0.15.7 — só adia, e o piso `>=0.15.0` continuaria entregando 0.16 em instalação nova, exigindo pin; (b) adotar as 635 — os 470 de UP006/UP045 são auto-fixáveis, mas BLE001 (`except Exception` genérico) e DTZ005 (`datetime.now()` sem tz, potencialmente relevante num dashboard com corte por período) exigem julgamento e mereceriam tarefa própria. — Origem: [2026-07-31](#2026-07-31-upgrade-streamlit-160).
