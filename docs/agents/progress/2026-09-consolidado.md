# Histórico de setembro de 2026

Setembro reuniu 45 registros sobre produtividade individual, consistência de vínculos, campanhas e revisão de dados e caches.

## Decisões e resultados a conservar

- O snapshot individual é privado; a publicação junto do Caderno exige conciliação monetária por loja e diagnóstico de vínculos e sobreposições.
- A guarda do pagamento verifica a vigência na origem do contrato. Pagamento depois de uma transferência não exige prolongar artificialmente o vínculo na loja anterior.
- Admissões e coberturas temporárias usam datas confirmadas. Contratos atribuídos à pessoa errada não justificam antecipar admissão.
- A reatribuição de Iluara para Patricia preserva valores e datas; a produção de uma supervisora permanece no total da loja e sai do numerador dos consultores.
- Dias elegíveis no mês aberto são cortados pela última data com dado, não pelo relógio ou por uma proporção do mês.
- Média por colaborador usa a razão das somas. Na revisão de percentuais, loja e região passaram a fatias da taxa de produtividade; rede manteve o índice comparativo.
- Meta individual é a do escopo CONSULTOR e da loja principal. Meta ausente é indisponível, não zero nem meta atingida.
- Cache deve incorporar revisão do dado e do calendário. Falha de leitura não vira sucesso vazio cacheado; invalidação precisa alcançar dependências e memos de sessão.
- Critério único de Emissão foi confirmado por `TIPO_PRODUTO`, substituindo a alternativa por operação.
- Campanhas têm janela própria. Rankings são globais por decisão do usuário; RLS atua nos analíticos, e o destaque visual indica o escopo.
- Desligados saem dos rankings da campanha e as posições são recalculadas. Licença não equivale a desligamento. A regra interna não deve ser anunciada na tela.
- O assistente deve informar truncamento e backoffice no payload das ferramentas, sem inventar cobertura nem mascarar o erro do provider principal.
- No saque Gov, convênio distingue a regra de pontos; mudar a categoria de um produto compartilhado também alteraria saques INSS.
- Cadastro que nunca correspondeu a um vínculo real não deve ser mantido com uma janela fictícia apenas para evitar sua remoção.

## Encadeamentos encerrados ou substituídos

- A escolha de índice versus fatia em 03/09 foi revisada no segundo registro do dia: prevalece a fatia da taxa na loja/região.
- O critério de Emissão pendente em 15/09 foi decidido no registro seguinte.
- A legenda de desligados proposta na campanha foi removida por decisão explícita em 17/09.
- A ausência de colapso de espaços na normalização foi superada pela regra única Python/SQL de outubro.
- Planos de correção de vínculos e contagens históricas de bloqueios precisam ser lidos com os registros de outubro e com o estado atual.

## Registros compactos e rastreabilidade

Cada seção corresponde a um original guardado no [backup integral](../../archives/progress-originais-2026-12-04.zip). Resultados são históricos; conferir aplicação, deploy e pendências no ambiente responsável. As regras operacionais estão nos [documentos de domínio](../README.md).

<a id="2026-09-01-mizael-cobertura-temporaria"></a>

### 2026-09-01 — Cobertura temporária de Mizael em Rio Comprido

**Resultado registrado:** A migration 103 representa o período com três janelas consecutivas e sem sobreposição: Laranjeiras até 10/08; Rio Comprido de 11/08 a 24/08;

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-01-produtividade-individual-v2-implementacao"></a>

### 2026-09-01 — Implementação do snapshot privado de produtividade v2

**Resultado registrado:** snapshot privado `produtividade_individual_snapshot`, com RLS e grants exclusivos da `service_role`;

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-01-timeout-keyset-contratos"></a>

### 2026-09-01 — Timeout 57014 na paginação keyset de contratos pagos

**Resultado registrado:** **Diagnóstico:** não é regressão. `v_contratos_dashboard` não muda desde a migration 067; as 095/096/097 não a redefinem (a 096 só lê dela). O 57014 é cancelamento server-side, não bug de Python.

- **O keyset não tinha eliminado o sort.** Nenhum índice liderava por `(periodo_id, id)`: a 055 dropou `idx_contratos_periodo_id` e `idx_contratos_periodo_loja`, e o sobrevivente `idx_contratos_periodo_status_pag` tem `status_pagamento_cliente` na 2ª posição — não serve para ordenar por `id`. O planner lia o período inteiro e ordenava a cada página. **O custo decrescente medido (2,32 → 1,13s) é a impressão digital disso**: cada página reordenava o conjunto restante. A 054 já nomeava essa paginação como spiller de temp files; `work_mem=12MB` fez o sort caber em RAM, a 098 remove o sort.
- **Índice novo contraria a direção da 055** (que dropou 5 índices porque `contratos` tem 1,39M updates para 200k inserts e cada índice amplifica escrita). Aceito porque não é índice especulativo: casa exatamente com o único padrão de acesso do loader mais quente, e o que economiza (sort + temp files = **escrita**) é da mesma moeda que custa. Se `pg_stat_user_indexes` mostrar `idx_scan` baixo em algumas semanas, dropar como a 055 fez.
- **`montar_query` agora recebe o limite** (4 call sites atualizados), em vez de fechar sobre `_PAGE_SIZE`. Sem isso o retry não conseguiria reduzir o lote.
- **`_executar_pagina` devolve `(linhas, limite_usado)`** — armadilha real: com lote reduzido, comparar `len(batch) < _PAGE_SIZE` daria "página parcial" numa página de 250/250 e **truncaria o resultset em silêncio**. Coberto por `test_pagina_reduzida_cheia_nao_encerra_a_paginacao`, verificado por mutação (trocar `limite_usado` por `_PAGE_SIZE` faz o teste falhar, devolvendo 250 de 300 linhas sem erro).
- **Só o 57014 é retentado.** Qualquer outro código (permissão, coluna inexistente, sintaxe) é determinístico e sobe intacto — retentar só atrasaria o erro. Timeout persistente também sobe: banco degradado é para aparecer, não para virar resultado parcial silencioso.
- **Premissa:** o teto de 15s por statement vem do comentário da migration 052 (`statement_timeout de 15s`), não de leitura direta de `pg_settings` — a chave do `.env` é `service_role` e não há RPC para inspecionar GUC. Vale confirmar no SQL Editor.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-01-vigencias-admissoes-piloto-produtividade"></a>

### 2026-09-01 — Vigências de admissão do piloto de produtividade

**Resultado registrado:** A migration 102 registra as duas admissões como vigências `MANUAL`, sem usar a primeira produção paga como aproximação. A aplicação é idempotente, resolve cada loja por nome único e aborta diante de uma vigência conflitante.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-02-admissao-iluara-e-contratos-inconsistentes"></a>

### 2026-09-02 — Admissão de Iluara e contratos inconsistentes

**Arquivo desta frente:** `database/migrations/104_vigencia_admissao_iluara.sql`

#### Fato confirmado

Iluara Borges Cabral foi admitida na Help Cascadura em 25/08/2026. A migration
104 registra essa vigência como correção `MANUAL`, sem antecipá-la a partir de
produção.

#### Divergência encontrada

A operação informou que Iluara digitou somente um contrato, em 31/08/2026. A
tabela bruta confirma esse registro (`contrato_id = 2999022`), ainda não pago.
Entretanto, 17 contratos cadastrados e pagos em 18/08/2026 apontam para o UUID
do cadastro de Iluara e somam R$ 14.221,48.

O cadastro de Iluara foi criado em 01/09, enquanto as 17 linhas de contratos
foram inseridas em 19/08. Isso é compatível com reimportação posterior dos
mesmos `contrato_id`, que preservou `created_at` mas atualizou `consultor_id`
segundo a planilha mais recente. `contratos_pagos` não preserva uma identidade
anterior: contém o mesmo UUID atual.

#### Decisão segura

A vigência não será antecipada para encobrir os 17 contratos. Antes de
rematerializar, eles precisam ser reimportados com o vendedor correto ou
corrigidos por uma relação explícita `contrato_id -> consultor`. O responsável
não será inferido apenas por pertencer à loja.

- A vigência não será antecipada para encobrir os 17 contratos. Antes de rematerializar, eles precisam ser reimportados com o vendedor correto ou corrigidos por uma relação explícita `contrato_id -> consultor`. O responsável não será inferido apenas por pertencer à loja.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-09-02-caderno-pontos-backoffice-rede"></a>

### 2026-09-02 — Pontos do backoffice no resultado geral do Caderno

**Resultado registrado:** Criada a migration 108, sem alterar a 096 já aplicada.

- **Por que não retirar os pontos do resumo?** — A operação confirmou que a produção e os pontos de Vai e Vem pertencem ao resultado geral; somente a comparação territorial é proibida.
- **Por que não tolerar simplesmente a diferença no frontend?** — Isso faria Meta Prata e ritmo continuarem usando um subtotal, apenas escondendo a inconsistência.
- **Compatibilidade histórica** — snapshots sem `comparisonScope` são lidos como `STORE_REGION`; nenhum snapshot antigo precisa ser republicado para continuar abrindo.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-02-card-dias-elegiveis-media-por-colaborador"></a>

### 2026-09-02 — Card "Dias elegíveis" vira média por colaborador

**Resultado registrado:** Diagnóstico: o card exibia `sum(Dias elegiveis)` de todo o escopo — **dias-colaborador** (~112 pessoas × ~21 DU ≈ 2.352) sob o rótulo "Dias elegíveis", num mês que tem 21 dias úteis. Era o denominador do card vizinho (R$/dia elegível) posando de indicador, sem referência para dizer se o número era alto ou baixo.

- **Por que média por pessoa e não cobertura em %?** — a média fica na mesma unidade do que a sub-visão promete corrigir ("quem entrou dia 20 teve menos dias"): 20,4 de 21 DU se lê direto. O percentual exigiria o teto mentalmente. Opção oferecida ao usuário e descartada por ele.
- **O total não foi apagado, foi rebaixado** — sai do card, fica no `help`. Ele é o denominador do R$/dia ao lado; sumir com ele quebraria a auditoria da razão das somas.
- **DU vem de `df_vinculos`, não recalculado na UI** — `DU_COMPETENCIA` já é constante por linha vinda de `_fetch_vinculos_consultores`. Recalcular na aba criaria uma segunda fonte para "quantos DU tem o mês", que o projeto mantém única (`src/shared/dias_uteis.py` e 091).
- **Sem DU, o card não some** — `_du_competencia` devolve `None` e o delta cai para "media do escopo". A média não depende da referência.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-09-02-correcao-tipo-semana-migration-101"></a>

### 2026-09-02 — Correção de tipo na semana da migration 101

**Arquivo desta frente:** `database/migrations/101_produtividade_individual_v2.sql`

#### Falha observada

A primeira tentativa de executar a migration 101 falhou antes do `COMMIT` com
o erro PostgreSQL `42883`: o alias de
`generate_series(date, date, interval)` é um timestamp com fuso e a expressão
semanal tentava somar o inteiro `6`.

#### Correção

A expressão passou de `(s + 6)::date` para
`(s + interval '6 days')::date`. As demais somas inteiras encontradas na
migration têm operando explicitamente convertido para `date` e, portanto,
usam o operador válido `date + integer`.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-09-02-denominador-parcial-r-por-dia-elegivel"></a>

### 2026-09-02 — R$/dia elegível dividia pelo mês inteiro no mês em curso

**Resultado registrado:** `carregar_vinculos_consultores(mes, ano, ate=None)`: `ate` é a data de referência da apuração; dias úteis posteriores não entram em `DIAS_ELEGIVEIS`. Nova coluna `DU_DECORRIDOS` ao lado de `DU_COMPETENCIA` (o mês inteiro), para a UI dizer "2 de 21".

- **Última data com dado, não `today`** — validou-se sozinho: em 02/09/2026 o ETL só tinha trazido 01/09. Com `today` o denominador teria 2 DU contra produção de 1, subestimando pela metade (R$ 1.346,91 em vez de R$ 2.693,82).
- **Corte por DIA, nunca proporcional** — quem foi admitido depois da referência fica com zero dias, não com fração. Se tiver produção paga (pagamento tardio de contrato de outra loja, casos Victor/Iluara), cai no diagnóstico de *produção sem vínculo*, que é onde esse caso deve aparecer.
- **`DU_COMPETENCIA` manteve o significado** (DU do mês) e o decorrido entrou como coluna nova. Mudar o sentido da coluna existente quebraria a leitura de quem já a consome.
- **`ate` entra na chave de cache** — avançar o dia recarrega em vez de servir o denominador de ontem.
- **Competência fechada não muda nada**: `ate` posterior ao fim do mês não trunca. A série de tendência (só competências fechadas) segue chamando o loader sem `ate`.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-02-reatribuicao-producao-iluara-patricia"></a>

### 2026-09-02 — Reatribuição da produção indicada para Iluara

**Arquivo desta frente:**
`database/migrations/106_produtividade_reatribui_iluara_para_patricia.sql`

#### Fato confirmado

A operação confirmou que as 17 propostas de 18/08/2026 foram digitadas por
Patricia Pereira Lopes e posteriormente indicadas para Iluara Borges Cabral.
Como Iluara foi admitida apenas em 25/08/2026, manter as propostas no nome dela
criaria uma atribuição anterior ao vínculo real.

#### Decisão

As 17 propostas voltam para Patricia em Help Cascadura. A loja, as ADEs, os
valores e as datas não mudam. Patricia possui vigência de supervisão cobrindo
31/08/2026; portanto, pelas regras vigentes, essa produção permanece no total
da loja e fica fora do numerador e dos rankings de consultores.

#### Implementação e guardas

A migration 106 relaciona explicitamente os 17 pares `contrato_id`/ADE,
confere a data de cadastro, a loja, os cadastros de origem e destino e a
vigência de supervisão antes de alterar somente `consultor_id`. Depois da
alteração, exige as 17 propostas em Patricia/Cascadura e confirma que o total
financeiro permaneceu idêntico.

Após a aplicação, `fn_contar_pagamentos_sem_vinculo_origem(8, 2026)` deve cair
de 18 para 1. O caso restante é o contrato `2987344`, hoje associado a
Victor/Copacabana Nova apesar de ter sido cadastrado antes dessa vigência.

- As 17 propostas voltam para Patricia em Help Cascadura. A loja, as ADEs, os valores e as datas não mudam. Patricia possui vigência de supervisão cobrindo 31/08/2026; portanto, pelas regras vigentes, essa produção permanece no total da loja e fica fora do numerador e dos rankings de consultores.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-09-02-validacao-origem-pagamento-produtividade"></a>

### 2026-09-02 — Validação da origem do pagamento na produtividade

**Arquivo desta frente:**
`database/migrations/105_produtividade_validacao_origem_pagamento.sql`

#### Problema observado

O piloto de 08/2026 encontrou cinco segmentos semanais com pagamento positivo
e zero dias na loja do contrato. Quatro eram pagamentos tardios legítimos:
Ana Leticia, Renan, Mizael e Victor cadastraram os contratos quando ainda
tinham vínculo na loja de origem e receberam o pagamento depois da mudança.

O quinto caso era diferente: 17 contratos de 18/08 apontavam para Iluara,
admitida somente em 25/08. A operação confirmou que o único contrato digitado
por ela foi em 31/08 e não estava pago.

#### Correção

A migration 105 mantém o numerador no eixo de `data_status_pagamento`, mas
passa a validar a atribuição do contrato contra a vigência na
`data_cadastro`. Os contadores de segmento mensal/semanal sem dias continuam
no diagnóstico, mas o bloqueio usa `unlinkedPaidOriginEvents` e sobreposição.

Assim, atraso de pagamento após transferência não falsifica o ledger, enquanto
os 17 contratos indevidos de Iluara continuam bloqueando até serem reimportados
com o vendedor correto.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-09-02-victor-pagamento-pos-transferencia"></a>

### 2026-09-02 — Pagamento de Victor posterior à transferência

**Arquivo desta frente:**
`database/migrations/107_produtividade_corrige_origem_victor_laranjeiras.sql`

#### Fato confirmado

Victor Felipe Trajano Costa permaneceu em Help Laranjeiras até 03/08/2026 e
passou para Help Copacabana Nova em 04/08/2026. A ADE `978537400`, contrato
`2987344`, foi cadastrada em 20/07/2026 e paga em 04/08/2026.

O contrato hoje aponta para o cadastro de Victor em Copacabana Nova, embora
tenha sido originado durante sua vigência em Laranjeiras. O pagamento no dia
da transferência não altera a origem da produção.

#### Implementação e guardas

A migration 107 valida as duas lojas, os dois cadastros de Victor, as janelas
de vigência, a ADE e as datas antes de restaurar `loja_id` e `consultor_id`
para Victor/Laranjeiras. O valor e as datas são conferidos novamente após a
alteração.

A 107 deve ser aplicada depois da 106, que ainda está pendente. Depois das
duas, `fn_contar_pagamentos_sem_vinculo_origem(8, 2026)` deve retornar zero;
só então `08/2026` pode ser rematerializado.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-09-03-semantica-dos-percentuais-performance-time"></a>

### 2026-09-03 — Semântica dos percentuais da Performance do time

**Resultado registrado:** **`% da carteira`** (nova coluna): a pessoa contra a razão das somas do escopo em tela — o **mesmo denominador do card "R$ por dia elegível"**. Único índice comparável entre lojas, e agora é o eixo do corte do slider.

- **Leave-one-out por loja foi medido e DESCARTADO.** É semanticamente exato ("100% = igual aos colegas") mas com o colega no denominador o índice explode: máximo de **30.690%** e desvio-padrão de **4.459** nas lojas de duas pessoas em 08/2026. Trocamos a escala quebrada por uma escala boa (`% da carteira`) mais uma leitura sem escala (`Na loja`).
- **`% da loja` NÃO foi removida.** O sinal dela é exato — estar acima do grupo com a pessoa dentro é algebricamente idêntico a estar acima dos colegas sem ela (0 de 122 trocam de lado no leave-one-out) — e ela carrega informação que os outros índices não têm (Spearman 0,80 contra R$/dia). O defeito era ler como escala de rede; a correção é declarar o teto, não apagar a coluna.
- **O corte migrou para `% da carteira`.** Um corte único sobre `% da loja` mede coisa diferente em cada loja. Efeito colateral bom: `% da carteira` não fica `NaN` quando a loja não vende (só se a rede inteira não vender), então as duas pessoas do achado 2 aparecem com **0,0%** no topo da lista em vez de sumirem.
- **Teto do slider virou 400 e é sentinela de "sem filtro".** Nenhum teto fixo cobre o mês em curso (máximo medido: 719% no 2º dia útil de 09/2026), então o topo desliga o filtro em vez de fingir que existe limite.
- **Ticket médio e share continuam na média simples.** São razões também, mas o projeto não publica em lugar nenhum uma média de grupo para elas — não há contradição declarada a corrigir, e mexer mudaria número já em uso nos Critérios. Ver follow-up 1.
- **Critérios e Performance não têm de bater em VALOR.** O `Total` dos Critérios soma só os produtos selecionados e a população depende de "incluir zerados". O que tinha de ser igual — e agora é — é a *definição* de média.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-03b-fatia-em-vez-de-indice-loja-regiao"></a>

### 2026-09-03 (b) — Fatia (0–100%) em vez de índice na loja e na região

**Resultado registrado:** `% da loja` e `% da regiao` passam a ser **fatia**: `taxa ÷ Σ taxas do grupo × 100`. Somam 100% no grupo, vivem em 0–100%.

- Duas escolhas feitas com os números na mão:
- **Base do share: a TAXA (R$/dia)**, não o dinheiro.
- **Loja e região viram fatia; a rede segue como comparação** (índice).
- **A fatia é da taxa porque a fatia do dinheiro reimportaria o viés que este módulo existe para remover.** As duas somam 100% e concordam quase sempre (1 loja de 48 muda de ordem interna; diferença mediana 0,0 p.p.), mas divergem até 34,2 p.p. exatamente sobre mês parcial. ILUARA BORGES CABRAL (HELP CASCADURA, 5 dias de 21, **melhor R$/dia da loja**): 63,2% pela taxa contra 29,0% pelo dinheiro.
- **O share resolve o teto mas move o problema para o ponto neutro**, que passa a ser `100 ÷ n` (50% numa loja de dois, 25% numa de quatro; 3,0% a 25,0% nas regiões). Por isso a fatia justa é impressa — sem ela o número não se interpreta sozinho. Foi o trade-off aceito conscientemente.
- **Fatia na rede foi medida e descartada:** justa 0,82%, máximo 2,76% em 122 pessoas. Some como leitura de destaque.
- **O corte do slider NÃO migrou para a fatia.** Continua em `vs. media da carteira`, a única coluna com o mesmo ponto neutro para todo mundo: "até 40%" seria severo numa loja de dois e generoso numa de quatro.
- **Fatia de grupo sem produção é ausente, nunca 0%.** HELP LARANJEIRAS em 09/2026 (2 pessoas, R$ 0) fica com `NaN` nas duas pessoas — e elas continuam sobrevivendo ao corte e abrindo a lista em "Menor fatia da loja", que era o fix do achado 2 da entrada anterior.
- **Quem está sozinho na loja marca 100% — e agora isso é verdade.** No índice antigo 100% significava "na média de si mesmo" e não dizia nada; na fatia, significa "sou toda a produtividade da minha loja".

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-08-cadastro-por-nome-loja-cria-pessoa-nova"></a>

### 2026-09-08 — Contrato com filial errada cria pessoa nova (caso JOYCE / HELP ALCANTARA)

**Resultado registrado:** Diagnóstico, sem alteração de dado. A cadeia medida no banco em 2026-09-08: **Origem** — 5 ADEs digitadas sob a filial HELP ALCANTARA para ela (2 em 02/09, 3 em 03/09), contra 163 contratos em HELP CASCADURA de 05 a 08/2026. **O ETL de contratos criou a pessoa.** `uq_consultores_nome_loja` é **(nome, loja_id)**, então o par inédito (JOYCE, ALCANTARA) **inseriu** uma linha nova em vez de reconhecer que JOYCE já existia em CASCADURA. Prova: cadastro criado 03/09 15:24:06, primeiro contrato ALCANTARA gravado 15:24:12 — 6 segundos depois, mesmo lote.

- **A proteção de "digitação avulsa" da 087 não alcança este caso.** A regra da loja dominante só discrimina quando há **duas lojas no mesmo mês**. Em 09/2026 os únicos contratos da JOYCE eram os 5 de ALCANTARA — `n_lojas = 1`, dominante por unanimidade. A regra não enxerga que o mês anterior inteiro foi CASCADURA, então um rebuild do backfill teria fechado CASCADURA e aberto ALCANTARA sozinho.
- **`origem = 'MANUAL'` nas duas janelas imuniza a correção**, porque o rebuild apaga só `origem LIKE 'BACKFILL%'`. Marcar só a janela nova apagaria o histórico anterior a 09/2026 num rebuild.
- **Fronteira em 01/09 (regra declarada), não 02/09 (primeiro contrato)** — mesmo critério das 106/107: declarado vence inferido. Usar 02/09 tiraria dela o 1º dia útil por inferência.
- **A migration corrige o ledger, não o cadastro.** O cadastro órfão (JOYCE, HELP ALCANTARA) ficou de fora de propósito: apagar exige instrução explícita e `usuario_escopos.consultor_id` é `ON DELETE CASCADE`.
- **Não há sinal nos dados que separe erro de transferência real.** JOYCE e HUGO SANTOS BENTO DA SILVA têm forma idêntica (parou de vender em A, começou em B no 1º dia útil do mês); CAROLINA PEREIRA CUSTODIO e THAIS EUFRASIO MARTINS têm mês partido entre duas lojas, que é transferência real. O único fato que condenou o caso da JOYCE veio da operação — e o do HUGO, que tinha a **mesma** assinatura, era legítimo: ele virou supervisor de MADUREIRA em 01/09. A assinatura não decide nada.
- **Supervisor NÃO perde a janela de consultor** (medido: as 47 janelas de supervisão abertas pertencem a 47 pessoas, e todas as 47 têm `consultor_vigencia` aberta na própria loja). A exclusão dos rankings é feita na LEITURA, por `_fetch_vinculos_consultores` filtrando `carregar_supervisores` — nunca pela ausência da janela. Por isso a 110 fecha BANGU **e abre** MADUREIRA para o HUGO, em vez de só fechar.
- **O ETL de contratos não é sempre culpado.** No caso do HUGO ele acertou a loja; o que faltou foi o **papel**, que nenhuma das duas tabelas de cadastro registra. É um terceiro modo de falha, além de "foto velha" (MIZAEL) e "ledger velho" (JOYCE).
- **A regra automática da 087 erraria o caso da CAROLINA** — motivo pelo qual a 112 é `MANUAL` e não espera o backfill. Dentro de 09/2026 as janelas de dias dela se sobrepõem (PAVUNA 01–03/09, MESQUITA 03/09), e mês com sobreposição cai na cláusula da "loja dominante": PAVUNA levaria o mês inteiro (8 contratos contra 6) e a transferência sumiria. A 087 documenta a sobreposição como discriminador de digitação avulsa quando a minoria é ínfima — mas ela não distingue isso de **um avulso caindo no próprio dia da virada**.
- **O corte de 03/09 é também o mais barato para o diagnóstico de origem.** Ele deixa 1 contrato da CAROLINA fora da vigência (PAVUNA em 03/09), mas esse contrato está `CANCELADO / NÃO PAGO`, logo `paid_effective = 0` e `fn_contar_pagamentos_sem_vinculo_origem` não o conta. Cortar em 04/09 deixaria os 6 de MESQUITA sem vínculo — seis em vez de zero.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-08b-producao-fantasma-alcantara-joyce"></a>

### 2026-09-08 — Produção fantasma em HELP ALCANTARA (Joyce) e revisão das migrations 109–112

**Resultado registrado:** Constatado que **nenhuma** das quatro (109–112) foi aplicada. O projeto não tem tabela de registro de migrations: a verificação é por efeito no dado.

- **A produção fantasma tem raiz no CONTRATO, não no cadastro.** O contrato 3000625 (04/09, R$ 346,26, PAGO AO CLIENTE) chegou em 08/09 às 14:32 com `loja_id = HELP ALCANTARA`. O cadastro órfão `(JOYCE, HELP ALCANTARA)` foi a causa da escolha da loja pelo ETL, mas em 08/09 ele já era só o ponto de ancoragem — apagá-lo sozinho não removeria a linha do dashboard.
- **A ordem "reatribuir, depois remover" é obrigatória.** `contratos.consultor_id` é `ON DELETE SET NULL`. Remover o cadastro com contrato pendurado não apagaria o contrato: deixaria `consultor_id` NULL, trocando produção na loja errada por produção sem consultor nenhum. A guarda original da 109 (exigir zero contratos) é o que impedia esse desfecho — foi mantida, agora como pós-verificação da etapa 5.
- **A reatribuição usa a fronteira do ledger, não uma lista de contratos.** Contratos do órfão com `data_cadastro >= 2026-09-01` vão para LARGO; anteriores vão para CASCADURA. Hoje só existe um (04/09), mas a origem já provou que grava mais sob a filial errada, e a regra precisa valer para o que chegar até a aplicação. Hardcodar 3000625 deixaria a migration errada no dia seguinte.
- **`loja_id` e `consultor_id` mudam juntos.** `v_contratos_dashboard` (migration 065) deriva `loja` de `contratos.loja_id` e `consultor` de `consultores.nome` via `consultor_id`. Mover só a loja deixaria o contrato preso ao órfão e bloquearia a remoção.
- **Duas telas mostravam duas lojas erradas, pela mesma raiz.** Nas telas que usam a loja do contrato, ela aparecia dentro de ALCANTARA com R$ 346,26. Na aba de gestão, `_esqueleto_vinculos` identifica a pessoa pela loja de maior permanência **no ledger** e `_producao_por_consultor` soma a produção por **nome** — então os R$ 10.631,16 inteiros apareciam creditados a CASCADURA. Nenhuma das duas mostrava LARGO, que é a loja certa.
- **Direção da transferência confirmada pelo usuário:** CASCADURA até 31/08/2026, LARGO DA SEGUNDA FEIRA a partir de 01/09/2026. A produção sustenta: 163 contratos em CASCADURA (04/05 a 31/08), 6 em LARGO (02/09 a 04/09), nenhum fora dessas faixas.
- **`origem = 'MANUAL'` continua sendo a blindagem do ledger de consultor.** `fn_headcount_replace` (095) classifica linha MANUAL como `divergencia_manual` e reporta em vez de aplicar; o rebuild do backfill apaga só `origem LIKE 'BACKFILL%'`. Verificado no código, não assumido.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-09-movimentacoes-procedencia-e-diagnostico"></a>

### 2026-09-09 — Movimentações: procedência no 3º ledger, doutrina única e detector

**Resultado registrado:** **Revisão.** Mapeadas as quatro portas de escrita (`fn_headcount_replace`, `fn_afastamentos_replace`, `fn_supervisores_replace`, `fn_movimentacoes_rh_import`) mais uma quinta não declarada: o ETL de contratos, que insere em `consultores` como efeito colateral. Seis lacunas levantadas, todas verificadas no código — ver seção seguinte.

- **`supervisor_vigencia` era o único ledger sem `origem`** (076), e por isso ficava fora das três guardas de "correção humana não se desfaz por carga de arquivo". O buraco é verificável na 100: a guarda `CORRECAO_MANUAL_EXISTENTE` consulta `consultor_vigencia` e `consultor_afastamento` e **não** consulta `supervisor_vigencia` — que a mesma função atualiza logo adiante sem condição nenhuma. A promoção do HUGO (110) era desfeita em silêncio pelo primeiro arquivo de RH que trouxesse o nome dele. **113** cria a coluna; **114** fecha a guarda.
- **Linhas antigas recebem `'LEGADO'`, não `'ETL'`** — decisão do usuário (sem backfill de procedência). 'LEGADO' afirma exatamente o que se sabe: procedência desconhecida. Marcar tudo como 'ETL' seria mais curto e diria uma inverdade sobre pelo menos cinco migrations conhecidas (078, 081, 084, 088, 110). As linhas LEGADO seguem **sem proteção** — o comportamento delas não muda; a guarda vale só para o que vier depois.
- **`'BACKFILL_PRODUCAO'` entrou no CHECK de `supervisor_vigencia`** porque a 114 precisa dele: quando o desligamento fecha pela produção, a janela de supervisor fecha na mesma data derivada e a procedência tem de dizer que a data veio da produção. `'BACKFILL_PISO'` ficou de fora — não há piso de supervisão, e valor que nunca pode ocorrer não pertence a um CHECK.
- **Duas portas resolviam o mesmo conflito em direções opostas.** Produção digitada em ou depois do desligamento declarado: a 095 classificava `divergencia_producao` e **não escrevia**; a 100 **escrevia** a data derivada (último contrato + 1) e reportava. Decisão do usuário: vale a da 100 — produção prova presença. **115** leva a 095 para lá.
- **Na 115, `divergencia_manual` subiu para antes das cláusulas de produção.** Enquanto as duas apenas reportavam, a ordem era indiferente; agora a de produção **escreve**, e sem a inversão ela passaria por cima de uma janela MANUAL.
- **`recusada_ordem` passou a ser avaliada contra a data efetiva** — fechar em `último + 1` também não pode preceder o início de uma janela aberta.
- **A 115 não muda número nenhum hoje**: o `HC_Colaboradores` nunca foi importado (`consultor_vigencia` tinha zero linhas `origem='ETL'` em 08/09, e essa é a única porta que as escreve). Mudar a função antes da primeira carga é o melhor momento possível.
- **O detector (116) diagnostica e não decide.** Em 08/09 a foto acertou 4 das 5 divergências e **nada nos dados separava os casos**: JOYCE (erro de filial) e HUGO (promoção legítima) tinham forma idêntica. Uma função que escolhesse um lado erraria ~20% das vezes, escrevendo.
- **A CTE `foto` da 116 copia literalmente `consultores_mais_recentes` (092).** Deduplicar por outro critério acusaria divergências que a tela não mostra e perderia as que mostra.
- **A porta nova (117) é função nova, não parâmetro na 100.** A 082 já documenta a armadilha: `CREATE OR REPLACE` casa por assinatura, então parâmetro novo com DEFAULT cria uma **segunda** função e a chamada de 3 argumentos do angry-man fica ambígua. Custo declarado: RPC nova = 2 registros na whitelist + redeploy da Edge Function.
- **A 117 escreve `origem = 'MANUAL'`, não `'ETL'`** — decisão de projeto, não descuido. Não é carga em massa: é a operação declarando um evento por vez, que é o que as 109–112 fazem. E `MANUAL` é o que **imuniza**: o rebuild do backfill (087) apaga só `BACKFILL%`, e `fn_supervisores_replace` fecha supervisão por **ausência** na planilha (082) — uma promoção gravada como ETL seria desfeita pelo primeiro import em que a Supervisores.xlsx ainda não listasse a pessoa. O custo do outro lado: supervisão MANUAL não fecha por planilha; encerrar passa a ser `REBAIXAMENTO` ou `fn_aplicar_mudanca_supervisor(..., 'FIM')`.
- **Produção do lado errado da fronteira reporta, não bloqueia (117).** A 109 exigia fronteira limpa e abortava; como regra geral isso teria recusado a transferência da CAROLINA por **1 contrato avulso** no dia da virada. Mesmo erro que a 100 corrigiu do outro lado (6 desligamentos bloqueando 25). Sai em `divergencias` com a contagem exata.
- **A 117 não mexe em `consultores`.** `uq_consultores_nome_loja` é (nome, loja_id): "mover" seria UPDATE que colide quando já existe linha no destino, ou INSERT que cria mais uma duplicata. A 109 mostrou o tamanho do problema (FK `ON DELETE SET NULL` em `contratos`, `ON DELETE CASCADE` em `usuario_escopos`). Foto e ledger têm portas separadas — e uma transferência declarada antes da primeira produção na loja nova vai aparecer no detector até o ETL criar o cadastro. Nesse caso o **ledger** é que está certo.
- **`PESSOA_DUPLICADA` na 117 recusa duas movimentações da mesma pessoa na mesma carga.** A temp `mv` resolve o estado de todos **antes** de escrever, então a segunda linha leria uma foto vencida. Duas movimentações exigem duas cargas em ordem cronológica. CAROLINA e THAIS (112) são duas *pessoas* numa carga, o que funciona.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-10-heatmap-criterio-meta-vs-volume"></a>

### 2026-09-10 — Heatmap regional: critério de ranking passa a olhar a meta, não o atingimento

**Resultado registrado:** `calcular_heatmap_regiao_produto` passou a decidir o critério pela **meta cadastrada** (`df_meta[col].sum() > 0`) em vez do atingimento realizado (`df_ating[col].sum() == 0`).

- **Por que `NaN` em vez de manter o último lugar?** Posição só existe onde houve disputa. Região sem meta não disputou o critério de atingimento; região sem produção não disputou o de volume. Dar-lhe um lugar é inventar informação — e era exatamente isso que fazia "0%" virar vice ou primeiro.
- **Por que o critério olha a meta e não o realizado?** O realizado é zero por dois motivos distintos (sem alvo / com alvo e sem venda) e o gatilho antigo não distinguia. A meta é a propriedade estável da coluna.
- **Por que não mudar a aridade do retorno da função?** O contrato `(df_ranking, df_ating)` foi preservado; o critério de cada célula é derivável do par (`ating` `NaN` → ranking veio de volume). Consequência: o hover da coluna por volume não mostra o R$ produzido — para isso a matriz de volume precisaria chegar ao gráfico.
- **Empate legítimo continua empatando** (`method="min"`): duas regiões com o mesmo atingimento dividem a posição.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-11-meta-individual-consultor-substitui-rateio"></a>

### 2026-09-11 — Meta individual do consultor substitui o rateio da meta da loja

**Resultado registrado:** `resolver_loja_principal` (`kpis/gerais.py`): loja do consultor no período = a de maior pontuação; empate → nome alfabético. Substitui `("LOJA", "first")` em `_agrupar` (escopo consultor).

- **Loja por maior pontuação, não por contagem de contratos** — a meta é em pontos, então o critério de "onde ele trabalha" acompanha a mesma unidade. 6 consultores com 2 lojas em 08/2026.
- **`df_metas_kpis` local em vez de reatribuir `df_metas_f`** — o `df_metas_f` também alimenta `render_tab_regioes`, o `ChatContext` e `obter_kpis_qtd_periodo`; trocá-lo globalmente entregaria um frame de uma linha para consumidores que esperam escopo LOJA. Só os KPIs gerais mudam de fonte. `_chave_kpis` **não** foi tocada (`ui_filtro_consultor` já é o componente 6 da chave).
- **Metas da aba Rankings vão org-wide (sem `aplicar_rls_metas`)** — espelha `df_metas_full`: a aba compara todo mundo. No chat IA, ao contrário, o frame passa por `aplicar_rls_metas` porque o `ChatContext` é pós-RLS por contrato.
- **`_mpc` vazio mantém o escopo LOJA nos cards, mas com aviso** — não é fallback silencioso: a caption diz que a comparação é com a meta da loja. Sem produção no período não há loja ⇒ meta 0 + aviso.
- **Premissa:** um único consultor no recorte. Com mais de um nome em `df_f`, `metas_pontos_consultor` devolve frame vazio (meta 0) + aviso, em vez de somar metas de pessoas diferentes.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-11-pontuacao-sem-meta-travessao"></a>

### 2026-09-11 — Pontuação: meta inexistente vira travessão, nunca "Atingida"

**Resultado registrado:** A loja DIGITAL não tem meta cadastrada em nenhum escopo (nem LOJA, nem CONSULTOR). É lacuna de cadastro conhecida e aceita. Depois que o dashboard passou a usar metas **individuais** de consultor, os consultores do DIGITAL passaram a cair legitimamente no caso `meta = 0`.

- **A distinção é por valor da meta, nunca por nome de loja.**
- `meta > 0 and gap <= 0` ⇒ meta batida ⇒ mantém o "✓ ... Atingida";
- `meta <= 0` ⇒ não há meta ⇒ travessão + "Sem meta definida".
- Nenhum `if loja == "DIGITAL"` em lugar nenhum: DIGITAL é só o caso que expôs o problema. Amanhã é qualquer loja/competência sem cadastro.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-09-11b-meta-acelerador-escopo-consultor"></a>

### 2026-09-11b — Meta de acelerador: escopo CONSULTOR, sem somar lojas

**Resultado registrado:** `calcular_kpis_qtd_produtos`: novo `lojas_meta`. Quando `df` tem UM único consultor, a meta vem só da **loja principal** (`resolver_loja_principal` — mesmo critério dos pontos e da coluna `Loja` dos rankings). Qualquer outro recorte segue somando as lojas ativas (0 no escopo LOJA, que é o certo). Sem parâmetro novo: a decisão nasce do próprio `df`, e quem decide a loja do consultor continua sendo um lugar só no código.

- **Detecção do recorte por `df["CONSULTOR"].nunique() == 1`**, não por parâmetro novo em `obter_kpis_qtd_periodo`. Evita plumbing pela função memoizada e cobre qualquer chamador. Risco residual aceito: uma loja onde só uma pessoa produziu é lida como recorte de consultor — e nesse caso `lojas_ativas` já é uma loja só, então o resultado não muda.
- **Não extrapolar meta de acelerador para a loja** (individual × headcount): a empresa define a meta GERAL da loja MENOR que esse produto (35,4M contra 57,5M), então extrapolar inventaria número.
- **`ACELERADORES_COL_META` em `gerais.py`, não em `gestao.py`** — os nomes de coluna já moram lá (`_PRODUTOS_QTD`), e a aba de Gestão não é a única superfície que pode precisar do mapa.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-14-etapa1-rls-e-caches"></a>

### 2026-09-14 — Etapa 1 da revisão: RLS divergente + os dois mecanismos de cache

**Resultado registrado:** `_chave_kpis` tinha seis componentes — período, perfil efetivo, escopo e os dois filtros de UI —, **todos controlados pelo usuário**. Dado novo chegando sozinho (fim do TTL de `consolidar_dados`: 30 min no mês corrente; upload do angry-man; correção do ETL) não mexia em nenhum deles, então as seis `obter_*_periodo` seguiam devolvendo o número da carga anterior até alguém tocar num filtro.

- **Por que impressão digital dos frames, e não um token de revisão vindo do loader?** O token seria exato e O(1), mas exigiria mudar `DadosPeriodo`, os seis call sites em `app.py`, e ainda assim deixaria de fora `carregar_metas_produto_consultor`, que entra pelo caminho do consultor **fora** do gateway `carregar_periodo_dashboard`. A impressão digital é local e cobre automaticamente o que cada função de fato consome. Decisão do usuário, entre três opções apresentadas.
- **Por que não `pd.util.hash_pandas_object`?** Medido: 7,8 ms por frame a 20 mil linhas — as seis funções juntas pagariam ~230 ms por rerun, mais caro que o cálculo que o cache existe para evitar. A versão adotada (linhas + colunas + somas numéricas) custa ~0,4 ms no mesmo frame. **Premissa a validar:** o preço é uma colisão teórica — uma recarga que preserve contagem de linhas, nomes de coluna E todas as somas passa despercebida. Não conhecemos cenário real assim.
- **`NaN` vira a string `"nan"` na revisão.** `float('nan') != float('nan')`: deixado cru, faria a chave nunca mais bater e o cache nunca mais acertar — o oposto do bug que estamos corrigindo. Tem teste próprio.
- **`revisao` é parâmetro obrigatório de `_chave_kpis`, sem default.** Uma `obter_*_periodo` nova que esqueça de passá-lo quebra na hora, em vez de nascer com cache silenciosamente velho.
- **O mapa `role → coluna` continua do chamador em `decidir_rls`.** O nome da coluna muda com o dataset (`LOJA` nos frames do dashboard, `loja` minúsculo na view de Reconquista); a regra de autorização não. Centralizar o mapa junto obrigaria a decisão central a conhecer o vocabulário de cada fonte.
- **Não mexemos na consultor→loja de `aplicar_rls_metas` / `aplicar_rls_supervisores`.** As duas derivam lojas de `df_dados`, regra genuinamente diferente das outras; usam a mesma disciplina fail-closed, mas não passam por `decidir_rls`. Unificá-las é assunto da Etapa 2.
- **Nenhuma mudança no tráfego com o Supabase** (pergunta do usuário, plano Nano). As `obter_*_periodo` não fazem query: operam sobre frames em memória. Uma invalidação a mais ali recalcula em pandas, não refaz fetch. O rename `cache_version` não muda a cardinalidade da chave (o dispatcher passa constante) — só um round de cache-miss no primeiro deploy, que um restart causaria de qualquer forma. O fail-closed filtra **depois** do fetch.
- **`test_chat_ia_tools::test_consultor_atingimento` quebrou pelo fail-closed** (o teste não loga perfil, e `aplicar_rls_metas` passou a devolver vazio). Neutralizado no namespace de `chat_ia.tools`, como manda o docstring daquele módulo — o teste mede o reshape do ranking, não o RLS, que tem cobertura própria.
- **O chat de IA passa a falhar alto quando o ranking de atingimento fica sem metas** (`tools._sem_metas`). Decisão do usuário.
- Contexto que sustenta a escolha: o chat é Beta e **admin-only** — `tabs/chat_ia.py` barra os outros quatro perfis com "Em breve", ainda que a matriz de `permissions.py` marque a aba como visível para os cinco. Enquanto o PO humano desenha a feature, número errado com cara de certo custa mais que um "não consegui".

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-14b-etapa2-separacao-por-dominio"></a>

### 2026-09-14 — Etapa 2 da revisão: separar consultas, transformações e apresentação

**Resultado registrado:** Cinco domínios, um commit cada (revisável e revertível sozinho): | # | Domínio | Saiu de | Foi para | |---|---|---|---| | 1 | Seguros (união/dedup/classificação) | `tabs/analiticos.py` | `kpis/seguros.py` | | 2 | Consolidação e pontuação | `loaders.py` | `kpis/consolidacao.py` | | 3 | Reconquista e acelerador | `loaders.py` | `kpis/reconquista.py` | | 4 | Presets (escrita) | `loaders.py` | `presets_gestao.py` | | 5 | RLS da Reconquista | `loaders.py` | `rls.py` | `loaders.py`: **3.583 → 2.755 linhas** (−828, já com as duas correções de SRP abaixo). O que sobrou é o que o nome promete: consultas, cache dual `_atual`/`_historico` e paginação.

- **A rede de segurança não podia ser a suíte.** Medido antes de começar: `loaders.py` com 45% de cobertura e `analiticos.py` com 18%. Testar depois não provaria que nada mudou. Por isso a técnica foi mover corpos **byte-idênticos** e provar isso mecanicamente: um script compara a AST normalizada (`ast.unparse`, sem docstring e sem decorators) de cada função entre o `HEAD` anterior e o destino. **23 funções provadas idênticas.** Só depois disso vieram os testes.
- **Onde a prova não bastava, a evidência foi statement a statement.** `_executar_consolidacao` não foi movida, foi **dividida**. A prova ali comparou as instruções: as 5 primeiras (carga) idênticas ao original, as 24 seguintes (transformação) idênticas, e `preencher_categoria_fallback` com os mesmos 11 statements.
- **`carregar_categorias` é injetado como callable, não como frame.** Importá-lo no módulo de domínio criaria ciclo. Carregá-lo ansiosamente na fachada acrescentaria **uma consulta ao Supabase por consolidação** no caso comum (nenhuma linha sem categoria) — o que importa no plano Nano. Callable preserva a laziness original, e o nome do parâmetro é igual ao da função que substituiu, o que manteve o corpo byte-idêntico de graça. Tem teste nos dois níveis.
- **Re-export em vez de atualizar call sites.** O critério da etapa é "interfaces públicas preservadas": `VIGENCIA_*`, as três funções de preset, as duas de RLS e `aplicar_nomes_display_produto` seguem importáveis de `loaders`. O `# noqa: F401` está acompanhado do motivo escrito ao lado — para o ruff é import sem uso; para quem importa `loaders`, é a fachada continuando a existir.
- **Presets foram junto com a escrita, não fatiados.** Nos outros domínios a fronteira é consulta × regra; nesse é **leitura × escrita**. Fatiar não faria sentido: são 3 funções de IO e 2 helpers, coesos. O módulo novo documenta o que sustenta a segurança (service_role tem BYPASSRLS, então o filtro por `usuario_id` dentro de cada query é o que impede mexer em preset alheio).
- **O que ficou para trás, e a correção do diagnóstico.** Classifiquei `_faixas_acelerador_por_qtd`, `_faixa_agregada_acelerador` e `_por_consultor_acelerador` como "orquestração, não regra pura" e as deixei em `loaders.py`. **A classificação estava errada** — corrigida no commit `bb6d398`, ver a seção de SRP abaixo. `_acelerador_no_escopo` esse sim ficou: depende do perfil logado e é gate de produto, não cálculo.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-14c-etapa3-criterios-paginacao-falhas"></a>

### 2026-09-14 — Etapa 3 da revisão: critérios, paginação e tratamento de falhas

**Resultado registrado:** `carregar_feriados_supabase` capturava qualquer exceção e devolvia `set()` — **de dentro da função cacheada**. Uma indisponibilidade de 1 segundo virava "nenhum feriado neste mês" pelo TTL inteiro, sem erro na tela: sem feriados o `total_du` infla, a meta diária cai e a projeção sobe.

- **Verifiquei a premissa do fix de feriados antes de escrevê-lo.** O plano inteiro depende de `st.cache_data` **não** guardar exceção. Testei: exceção não é cacheada, e o sucesso seguinte é cacheado normalmente. Então deixar o erro subir já resolve "impedir que a falha seja armazenada como sucesso" — o próximo rerun tenta de novo. Se a premissa fosse falsa, o desenho teria de ser outro.
- **Feriados falham "alto e macio".** `carregar_feriados` continua devolvendo `set()` — derrubar o dashboard por causa do calendário seria pior —, mas registra: log de erro + marca em `periodos_com_feriados_indisponiveis()`, e o `app.py` avisa explicando o efeito nos números. Mesma régua da decisão do chat IA: número errado sem sinal é pior que número com ressalva.
- **Sucesso posterior apaga a marca.** Sem isso o aviso ficaria na tela pelo resto da sessão depois de o Supabase voltar, e o usuário passaria a desconfiar de número que já está certo.
- **Paginar não custa request a mais no volume de hoje.** `_paginar_keyset` encerra quando a página volta incompleta, então com ~112 consultores e ~400 linhas no ledger é **uma** requisição, igual à leitura única de antes. O request extra só aparece com mais de uma página — o caso em que hoje se perdia dado. Dois testes **medem páginas servidas**, não só o resultado, porque é isso que importa no plano Nano.
- **Paginação por `id` (PK), nunca por `nome`.** O loader de consultores existe justamente porque a tabela TEM nomes duplicados (desligamento em linha nova). Chave repetida pula linhas na virada da página. A ordem do servidor deixou de ser por nome, o que não muda a saída: `_colapsar_cadastro_recente` reduz por nome normalizado (max `updated_at`, independente de ordem) e devolve ordenado. Tem teste com as duas linhas da mesma pessoa em páginas diferentes.
- **Super Conta: uma divergência real desapareceu na junção.** `mascaras_aceleradores` prefere a flag canônica `is_super_conta` (derivada em `kpis/consolidacao.py`) e só cai para o `SUBTIPO` quando o frame não a traz. Em `kpis/produtos.py` o `SUBTIPO` era a ÚNICA fonte — mesmo resultado hoje, porque a derivação é idêntica, mas deixaria de ser no dia em que a regra mudar na consolidação. Tem teste com flag e SUBTIPO em desacordo.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-15-limpeza-cache-calendario"></a>

### 2026-09-15 — Limpeza de cache do CRUD de feriados: cirúrgica, e provada

**Resultado registrado:** Follow-up da Etapa 3 ([2026-09-14c](2026-09-consolidado.md#2026-09-14c-etapa3-criterios-paginacao-falhas)): `limpar_cache_feriados` fazia `st.cache_data.clear()` — o CRUD de um feriado derrubava o cache de tudo.

- **Custo no Nano era menor do que eu disse.** Cadastro de feriado é raro; o clear global custava pouco no total. O ganho real da tarefa é correção (itens 1 e 3), não banda.
- **Calendário entra na revisão via `calcular_dias_uteis`, não via conjunto de feriados.** A chave passa a depender exatamente do que o cálculo consome. Só nas três funções que usam `du_total` interno (gerais, metas diárias, qtd); as outras três recebem `du_decorridos` pronto e já invalidam. Não custa request: feriados são cacheados.
- **Com a revisão, o CRUD não precisa limpar `session_state`.** Limpar pelo CRUD só alcançaria a sessão do admin; a revisão alcança todas.
- **Composição no CRUD, não em `dias_uteis`.** `src/shared` não importa `src/dashboard`. Cada módulo dono expõe a própria limpeza (`limpar_cache_feriados`, `limpar_caches_de_calendario`) e `feriados_mgmt` junta — o mesmo padrão do botão "Atualizar Dados".
- **Catraca derivada, não lista decorada.** Aceitar limpeza cirúrgica traz o risco de um cache novo dependente de feriado ficar fora. O teste deriva a dependência do código (grafo de chamadas de `loaders` até `carregar_feriados`) e das migrations (última definição de cada função SQL que lê `feriados`) e compara com `CACHES_DE_CALENDARIO`. Hoje acha exatamente os 3 mapeados à mão.
- **`limpar_cache_feriados` reaproveitada** (decisão do usuário), sem `try/except` e sem a linha morta `__wrapped__ = None`.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-15b-comparativo-revisao-do-dado"></a>

### 2026-09-15 — Mês comparativo congelado na sessão

**Resultado registrado:** A chave do memo em `session_state` tinha período, perfil, escopo e filtros, sem nada do dado. Enquanto esses componentes não mudavam, `consolidar_dados` não era chamada: o TTL do loader não tinha efeito e uma correção retroativa num mês passado (reativação de cancelado, ajuste de ETL) não chegava a quem já estava com a aba aberta.

- **Revisão em vez de expiração por tempo** (escolha do usuário). Custo medido de um cache hit do `st.cache_data`: 1,9 ms com 5 mil linhas, 2,9 ms com 8 mil e 10,8 ms com 15 mil, mais ~0,4 ms do fingerprint, vezes 2 comparativos por rerun da aba Produtos. Nenhum request. A alternativa (o memo expirar após o TTL do período) teria custo zero, mas atraso de até 2× o TTL.
- **`_revisao_frame` importada de `kpis/gerais.py`**, embora privada. Preferi isso a duplicar a função: é a mesma impressão digital, com os mesmos trade-offs documentados lá.
- **A falha deixou de ficar congelada.** Antes, o frame vazio da falha era memoizado sob a chave de escopo e a curva sumia até "Atualizar Dados". Agora o próximo rerun tenta de novo, como já acontece com o mês atual no `app.py`. Durante uma indisponibilidade prolongada, isso significa uma tentativa por rerun da aba — o mesmo que já ocorre com a carga principal. Na sabotagem, a revisão na chave sozinha já impede o congelamento; o `pop` da chave no `except` é redundância explícita.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-15c-analiticos-criterios-e-emissao"></a>

### 2026-09-15 — Analíticos: critério canônico nos Aceleradores e a divergência de Emissão

**Resultado registrado:** **Expanders de Emissão e Super Conta usam `mascaras_aceleradores`** via `_linhas_acelerador`. Eram uma quarta superfície para o critério, escrita inline. BMG Med e Vida Familiar continuam em `_pool_seguros`, que responde outra pergunta: a união das três fontes com deduplicação.

- **Prova de equivalência contra o código antigo, copiado no teste.** `_criterio_inline_*` guarda verbatim a máscara antiga e é comparada com a canônica em frames com casos de borda: pagos **com** a flag `is_super_conta`, em análise **sem** ela, maiúsculas e minúsculas, espaços, `""`, `None`, `NaN` e coluna toda nula. A troca só é válida porque as duas marcam as mesmas linhas.
- **Um teste de mecanismo além da equivalência:** com a máscara canônica substituída, o expander muda junto. Esse é o motivo da troca: quando a regra de Emissão for decidida, os Aceleradores seguem sem edição.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-15d-emissao-criterio-unico-por-produto"></a>

### 2026-09-15 — Emissão: critério único por `TIPO_PRODUTO`

**Resultado registrado:** `consolidacao.eh_emissao(df)`: o único critério. Normaliza texto, é segura para coluna toda nula e, sem a coluna, devolve tudo falso.

- **O usuário escolheu `TIPO_PRODUTO`**, e não a minha recomendação (`TIPO OPER.`). Antes de implementar, levantei o risco uma vez: a zeragem por operação veio do commit `292ab90`, feito para o caso "Pré-Adesão de produto CONSIG". A consulta 5 mostrou que esse caso não existe mais na base, e que as divergências restantes são saque, que é produção com valor. A escolha se sustenta, e o Caderno já usava o produto.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-09-15e-resumo-lojas-pontuacao"></a>

### 2026-09-15 — Resumo por loja no fim do Dashboard de Pontuação (+ região e exportação)

**Resultado registrado:** `calcular_resumo_lojas_pontuacao` (`kpis/pontuacao.py`), função pura. Colunas: Loja, Pontos, Projeção, Meta Prata, Ating. Prata %, Meta Ouro, Ating. Ouro %, Meta Diária Prata, Meta Diária Ouro. A última linha é `TOTAL` (`ROTULO_TOTAL_RESUMO_LOJAS`).

- **Fórmulas iguais às dos cards (`calcular_kpis_gerais`), por loja.** Projeção = pontos ÷ DU decorridos × DU total. Meta diária = max(0, meta − pontos) ÷ DU restantes, para Prata e para Ouro. A regra é a "Meta diária restante" do business-rules, escolhida pelo usuário.
- **A meta é a do escopo LOJA (`df_metas_f`), nunca `df_metas_kpis`.** Com um consultor selecionado, `df_metas_kpis` passa a ser a linha de escopo CONSULTOR. Por isso a página recebe um parâmetro separado.
- **O resumo some quando há um consultor selecionado.** A página mostra um aviso no lugar. Comparar a meta da loja com a produção de uma pessoa é justamente a distorção que já foi corrigida nos cards.
- **Universo: lojas com produção OU com meta > 0.** Uma loja com meta e sem ponto aparece zerada.
- **"Não se aplica" é NaN, não 0.** Isso vale para loja sem meta (atingimento e meta diária) e para meta não batida com o período encerrado (meta diária). `exibir_tabela` mostra NaN como célula vazia, e não travessão, e trocar isso mexeria no componente compartilhado. Por isso um caption nomeia as lojas sem meta, como a aba Rankings faz. A distinção continua por valor da meta, nunca por nome de loja (ver `2026-09-consolidado.md#2026-09-11-pontuacao-sem-meta-travessao`).
- **A meta diária do TOTAL usa o gap do agregado, e não a soma dos gaps das lojas.** Assim ela bate com o card "meta diária restante": loja acima da meta compensa loja abaixo. Por isso a soma das metas diárias das lojas pode ser maior que a do TOTAL. Isso é intencional e tem teste (`test_total_bate_com_cards_do_topo`).
- **A flag não aparece para o gerente comercial.** O recorte dele já é a própria região. A decisão é pelo perfil efetivo: um admin em "Visualizar Como gerente" também não vê a flag.
- **A região é a REGIAO do período (escolha do usuário), não a REGIAO_ATUAL.** É o mesmo eixo das metas, então meta e realizado ficam na mesma região, mesmo em mês passado com loja remanejada. A região vem primeiro da meta. Loja só com produção usa a REGIAO do `df`; se houver mais de uma, vale a de mais pontos, com desempate alfabético (critério de `resolver_loja_principal`). Loja sem região vai para o bloco "Sem região", o último.
- **Cada bloco de região é o mesmo `calcular_resumo_lojas_pontuacao` aplicado às lojas dela.** Não há segunda implementação de fórmula, universo ou ordenação. O Total geral é o TOTAL da tabela única e bate com os cards.
- **Exportação em CSV (padrão do projeto), sem pacote novo para XLSX.**
- Números continuam números: sem separador de milhar e sem "%", com `;`, decimal `,` e UTF-8 com BOM, então o Excel pt-BR soma e ordena.
- Arredondamento igual ao da tela: pontos com 2 casas, % com 1.
- Os captions não vão para o arquivo, por isso existe a coluna `Observação` ("Sem meta X cadastrada" / "Período encerrado — X não atingida"), que explica a célula em branco.
- Por região: coluna `Região` primeiro, linhas `TOTAL <região>` e `TOTAL GERAL`.
- O arquivo segue a flag: `resumo_lojas_pontuacao_AAAA_MM[_por_regiao].csv`.
- Ordenação: Ating. Prata % decrescente; lojas sem meta vão para o fim, ordenadas por pontos.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-15f-excluir-supervisores-normalizado"></a>

### 2026-09-15 — Supervisor vazando no ranking de consultores (grafia do nome)

**Resultado registrado:** Auditoria com dados reais (08/2026 e 09/2026): fórmula (pontos ÷ `META_PRATA` escopo CONSULTOR da loja principal) confere com `business-rules.md`; **zero divergência** entre o ranking e o card de cada consultor; 47/47 lojas com meta individual (só DIGITAL sem meta, com aviso); nenhum VALOR negativo; nenhum nome duplicado por caixa/acento.

- **`normalizar_nome` (dobra acento) em vez de só strip+upper** — é a chave canônica do projeto para comparar pessoas entre fontes. Não colapsa espaço duplo interno (só pontas); mantido por convenção.
- **Corrigido na origem, não nos rankings** — a função é usada em 16 pontos; 08/2026 (mês fechado) muda levemente em pontuação, produtividade, gestão, produtos, comparativos etc. Aprovado pelo usuário. A rede de segurança em `kpis/produtividade.py` (re-exclusão por `_norm_nome`) vira no-op, como a própria docstring previa.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-16-campanha-semestral-2026h2"></a>

### 2026-09-16 — Campanha Semestral 2026-H2 (aba própria)

**Resultado registrado:** Aba **Campanha** no `app.py` (entrypoint único preservado), com janela própria — não obedece ao seletor de mês da sidebar.

- **Streamlit, não Power BI — e o motivo inverte a intuição.** O acoplamento que importa não é código, é o Supabase Nano. A aba compõe os meses **já cacheados** por `consolidar_dados`, então carga marginal ≈ zero; o Power BI seria um leitor novo e independente varrendo `contratos` a cada refresh, disputando o Disk IO Budget que a migration 054 existe para proteger. Um projeto Streamlit separado era a pior opção: paga a carga dobrada *e* duplica loaders e RLS.
- **Power BI sobre as views produziria número errado.** Medido em 16/09/2026: 3.665 dos 13.566 pagos da janela (27%) chegam da view com `categoria_codigo` NULL — e são exatamente `ANT. DE BENEF.` (2.882) e `CLT` (783), **duas das cinco famílias elegíveis**, R$ 4,19 mi. Só `_preencher_categoria_fallback` (Python, migration 061) as recupera. Power BI lendo `v_contratos_dashboard` direto mostraria a campanha ~19% menor, sem erro na tela.
- **Consolidar mês a mês, não concatenar e pontuar de uma vez.** O multiplicador `PTS` vem de `obter_pontuacao_periodo(mes, ano)` e muda por competência; pontuar o semestre com a tabela de um mês só daria o número errado para os outros cinco.
- **Não usar o wrapper público `consolidar_dados`.** Ele escreve o diagnóstico de pontuação em `st.session_state`; chamar seis vezes sobrescreveria o diagnóstico do período selecionado pelo do último mês da campanha — a campanha mexendo no dashboard de vendas pela porta dos fundos. `carregar_consolidado_intervalo` chama os wrappers cacheados diretamente e descarta o `diag`.
- **Super Conta conta como CNC** (decisão do usuário) — na produção e no desempate. São R$ 3,73 mi / 1.586 contratos: a diferença entre 29,1% e 34,0% da meta.
- **Sem snapshot; a apuração sempre reflete a base atual** (decisão do usuário). Contrato pago e depois cancelado sai da base no próximo import e deixa a campanha sozinho — por isso **não há** regra de exclusão de cancelado no código. Custo aceito: ranking já divulgado pode mudar.
- **Ritmo em dias corridos, não dias úteis.** A campanha foi declarada por datas de calendário e a meta é um total do semestre, não uma média diária. `calcular_dias_uteis` continua sendo a regra do dashboard de vendas — outro número, outra pergunta.
- **Dois fail-open corrigidos durante os testes.** `filtrar_elegiveis` e `filtrar_janela` devolviam o frame inteiro quando faltava a coluna de recorte — somaria SAQUE e emissão na campanha. Agora negam.
- **Bug de pandas com coluna toda-NaT.** Em coluna 100% `NaT`, o `.dt.date` devolve `datetime64` em vez de `object` e a comparação com `date` levanta `TypeError` — a aba quebraria em vez de dizer "sem dados". `filtrar_janela` compara em `Timestamp`, e o limite superior virou `< fim + 1 dia` para não descartar pagamento de 31/12 com hora.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-16b-campanhas-terceira-secao"></a>

### 2026-09-16 — Campanhas vira a terceira seção (era aba)

**Resultado registrado:** Terceiro item no segmented (`dashboard_view = "campanhas"`).

- **Despacho ANTES de `carregar_periodo_dashboard`.** Campanha tem janela própria e não usa nada do mês da sidebar, então abrir a seção não paga a carga de Vendas (contratos do mês, metas, supervisores, análise, cancelados, reconquista e os seis grupos de KPI). Pontuação **não** pode fazer isso — depende de `kpis`, e por isso segue despachando lá embaixo. No compute Nano essa diferença é o que separa a seção de ser barata ou ser mais uma carga.
- **Supervisores passam a vir dos meses da campanha (união), não da sidebar.** Consequência direta do despacho antecipado: não há mais `df_sup_f`. É também mais correto — a campanha atravessa meses e há promoção de consultor a supervisor dentro da janela (migration 110). `carregar_consolidado_intervalo` passou a devolver `(df, df_supervisores, aviso)`.
- **Regra do promovido, confirmada com o usuário (16/09/2026):** a produção que ele fez como consultor **fica com a loja de origem** e como supervisor ele concorre **pela produção da loja que supervisiona**. O código já fazia isso sem querer, e agora está explícito: `excluir_supervisores` é aplicado **só** ao ranking de CONSULTOR; o ranking de LOJA usa o frame completo, e `contratos.loja_id` é por contrato — a produção dele nunca sai da loja onde foi feita.
- **Registro em vez de constantes de módulo.** Não sobrou nenhuma constante de campanha solta: `CAMPANHA_INICIO`, `META_VALOR` e afins viraram campos de `Campanha`. É o que faz a segunda campanha não precisar reabrir a primeira. `frozen=True` porque campanha em curso não muda de regra no meio.
- **`__post_init__` valida `familia_desempate` e a ordem das datas.** Desempate apontando para família inexistente daria ranking sem critério de desempate e ninguém perceberia — só os empates ficariam com a ordem arbitrária do sort.
- **Seletor de campanha só aparece com duas ou mais.** Um seletor de item único é ruído; a segunda entrada em `CAMPANHAS` o faz nascer.
- **Arte descoberta por prefixo, não configurada.** `hero.*`, `lateral*.*`, `rodape*.*` em `assets/campanhas/<slug>/`. Soltar o arquivo basta. `assets_da_campanha` engole `OSError` e pasta ausente: arte é ilustração, a ausência dela nunca pode derrubar a apuração.
- **`.gitkeep` na pasta da campanha.** Git não versiona diretório vazio; sem ele, um clone novo não teria `assets/campanhas/semestral-2026h2/` e `test_pasta_da_campanha_vigente_existe` falharia. Verificado com `git stash`.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-16c-campanha-condicoes-premiacao"></a>

### 2026-09-16 — Condições de premiação da Campanha Semestral

**Resultado registrado:** Modelar a premiação: quantos consultores e lojas são contemplados, conforme quais metas a campanha atinge.

- **Cumulativos e estritos.** Sem a global ninguém é contemplado, mesmo com CNC e CLT batidos. CLT sem CNC não passa de 8/4.
- **`atingida` e `liberada` são coisas diferentes, e as duas são expostas.** Um degrau pode estar batido e não valer, porque a cascata parou antes. É a informação mais fácil de interpretar errado na página inteira: quem vê "CNC 100%" sem o aviso conclui que ganhou. A tabela marca esse caso como "Atingida, mas travada".
- **`contemplacao` para no primeiro degrau que falha**, em vez de contar os atingidos. Sem isso, CNC+CLT sem global dariam 16/8.
- **Premiado é COLUNA, não destaque visual.** Ela viaja no CSV, e a lista de premiados é justamente o que sai da tela para virar pagamento. `highlight_mask` só funciona no caminho `st.dataframe` (`exibir_tabela` usa AG Grid por padrão) e não exporta.
- **O corte é pela POSIÇÃO densa, não pela linha.** Empate exato — mesmos pontos **e** mesma produção de desempate — na fronteira contempla os dois. Cortar por linha escolheria um vencedor pela ordem que o `sort` deixou por acaso, que é o que a posição densa existe para evitar. **Consequência aceita:** 9 contemplados para 8 vagas, num empate perfeito.
- **Valores de CNC e CLT vêm da arte oficial** (`rodape-2.png`), que quebra os R$ 75 mi em 44,5 + 23 + 7,5. Confirmados pelo usuário em 16/09/2026 e pinados em `TestContratoConfirmadoDaPremiacao` — decidem pagamento, então um ajuste silencioso não pode passar.
- **O bloco de R$ 44,5 mi (Consignado + Antecipação + FGTS) fica fora por ora** — decisão do usuário, palavra dele: "no momento". Existe na arte e pode virar a 4ª condição.
- **Incluir não é só acrescentar uma linha:** `Condicao.familia` aponta para UMA família, e o bloco abrange três (`Consignado`, `Ant. de Benef.`, `FGTS`). Exigiria agrupá-las numa família só — o que muda a tabela "Produção por família" — ou permitir várias famílias por condição. Não generalizei preventivamente: a condição está fora, e o custo de fazer depois está registrado aqui.
- **Duas guardas novas em `__post_init__`:** condição para família inexistente (mediria zero e nunca seria atingida, calada) e degrau que contemple menos que o anterior (a cascata só avança). A primeira já pegou uma inconsistência num teste existente que trocava as famílias e deixava as condições órfãs.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-17-campanhas-rls-so-no-analitico"></a>

### 2026-09-17 — Campanhas: RLS só no analítico

`tests/test_kpis_campanha.py`

> Continua [2026-09-16c](2026-09-consolidado.md#2026-09-16c-campanha-condicoes-premiacao).

#### Decisão (usuário, 17/09/2026)

> "no dashboard de campanha é importante manter os rankings e posições
> sem o filtro pelo RLS. O RLS deverá atuar apenas nos analíticos de
> produção da campanha."

#### O que mudou

- `_render_painel` **não** aplica mais `aplicar_rls`. Termômetro, cards,
  condições, famílias e rankings usam o frame da rede inteira para
  qualquer perfil.
- Nova `tabela_analitico(df)` aplica `aplicar_rls` **dentro dela** — o
  recorte fica junto do único bloco com linha crua, para nenhum caminho
  montar o analítico sem ele. Fail-closed herdado: sem perfil, vazio.

#### Por que o estado anterior estava errado além da preferência

Com o RLS antes de tudo, um supervisor via a **própria loja** contra a
meta de R$ 75 mi, e `contemplacao` apurava as condições com a produção
recortada — o degrau exibido nunca bateria para ele, mesmo com a rede
batendo. Um consultor se via em 1º de um ranking de uma linha. Meta,
cascata e posição só têm sentido na rede.

#### Premissa a validar

**Consultor também vê o ranking completo** (nomes, valor, pontos e
média/DU de todos). Segue a palavra da decisão ("rankings e posições
sem filtro"), sem exceção por perfil. Se consultor deveria ver só a
própria posição, é mudança pequena — mas é outra decisão.

#### Verificação

`TestRlsSoNoAnalitico` (7 testes): analítico recortado por supervisor,
gerente, sem perfil e admin; painel renderizado com perfil restrito
mostrando rankings e famílias da rede **e**, na mesma página, o
analítico recortado. Duas sabotagens pegas: RLS de volta no painel (3
falhas) e analítico sem RLS (5 falhas). Suíte: 1270 passam.

- > "no dashboard de campanha é importante manter os rankings e posições > sem o filtro pelo RLS. O RLS deverá atuar apenas nos analíticos de > produção da campanha."

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-09-17b-campanhas-destaque-do-escopo"></a>

### 2026-09-17 — Campanhas: destaque do escopo nos rankings

- **Reuso, não cópia.** `mascara_destaque` chama `tabs.rankings._make_highlight_fn` — mesma regra nas duas telas: gerente destaca as lojas da região, supervisor a própria loja, consultor o próprio nome, admin/gestor nada. Custo: importa um nome privado de outro módulo (o `app.py` já faz o mesmo com `rls._obter_perfil_efetivo`). Se a função mudar de assinatura, a suíte da campanha quebra.
- **Adaptação de colunas.** O ranking da campanha usa `LOJA`/`CONSULTOR` maiúsculas; a função de vendas espera `Loja`/`Consultor`. Renomeia numa cópia só para gerar a máscara — nada muda no CSV nem na tela.
- **Consultor pertence ao grupo da loja ATUAL.** A coluna `Loja` do ranking de consultores traz ` *` para quem produziu em mais de uma loja. A marca virou constante (`MARCA_MULTIPLAS_LOJAS`) e é removida antes de comparar; sem isso, quem foi transferido para a loja do supervisor sumiria do destaque, calado. A loja de origem **não** destaca essa pessoa, mesmo tendo produção dela — o destaque segue a loja que a coluna mostra.
- **Escopo vem de `aplicar_rls(df)`**, como em vendas: "visualizar como" e fail-closed valem igual.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-09-17c-campanhas-desligados-fora-do-ranking"></a>

### 2026-09-17 — Campanhas: desligados fora do ranking de consultores

- **Recorte por DESLIGADO, não por ATIVO.** `carregar_consultores_ativos` (o universo de vendas) exclui qualquer status que não comece com "Ativo" — inclusive `Licença Maternidade`, que existe no cadastro. Numa campanha com prêmio, tirar do ranking quem está de licença seria uma decisão de premiação (e trabalhista) que ninguém tomou. Loader novo, `carregar_consultores_desligados`, com o mesmo colapso de duplicados e paginação por `id`. Não filtra loja ativa.
- **Antes do ranking, não depois.** Posições recalculadas: desligado não ocupa vaga de premiação.
- **Ranking de lojas e totais intactos.** A produção foi feita na loja e continua dela; termômetro, famílias e condições seguem somando tudo.
- **A tela diz quantos saíram** ("N consultor(es) desligado(s) fora do ranking"), para o filtro não parecer bug.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-09-17d-campanhas-desligado-perde-posicao-confirmado"></a>

### 2026-09-17 — Campanhas: regra do desligado confirmada

- > "se houver mudança de status de Ativo para Desligado o vendedor é > removido da listagem e sua posição será ocupada pelo próximo vendedor > ativo"
- Vale também para quem foi desligado no meio da campanha, com produção anterior. É o comportamento implementado em `1626b3c`, travado por `test_posicoes_sao_recalculadas` e `test_desligamento_mais_recente_vence`.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-09-17e-campanhas-desligamento-fora-da-tela"></a>

### 2026-09-17 — Campanhas: desligamento não aparece na tela

- > "essa é uma regra interna, não deve aparecer em tela (menção a > desligamento)"
- O filtro de desligados continua igual; só a legenda "N consultor(es) desligado(s) fora do ranking" saiu. `excluir_desligados` ainda devolve a contagem (auditoria/teste), sem uso na página.
- `test_tela_nao_menciona_desligamento` varre caption/info/warning/ markdown/write do painel nos dois rankings; sabotagem (legenda de volta) pega. Suíte: 1306 passam.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-09-23-chat-ia-openrouter"></a>

### 2026-09-23 — Chat IA via OpenRouter (chave única + seletor de modelo)

**Resultado registrado:** **`openrouter_client.py`**: singleton do SDK `openai` com `base_url=https://openrouter.ai/api/v1`, no mesmo padrão de leitura de credenciais dos demais clients (`st.secrets` -> `.env`), mais `listar_modelos_com_tools()` (GET público em `/models`, filtro `supported_parameters=tools`, timeout de 10s).

- **OpenRouter reusa o adapter da OpenAI, não ganha um próprio** — o gateway fala Chat Completions. Zero linha nova de tool-use; o que muda é só `base_url` + modelo. Um adapter dedicado seria duplicação pura.
- **Override de modelo só vale para `PROVIDERS_COM_CATALOGO`** — um id de gateway (`qwen/qwen3.8-27b:free`) não existe na API direta da Anthropic nem da OpenAI; repassá-lo no fallback viraria 404 em vez de resposta. A constante é a fonte única lida pelo agent (aplica) e pela aba (mostra o seletor).
- **Catálogo filtrado por `supported_parameters=tools`** — não é filtro estético: o chat só responde pelo laço de tool-use, e um modelo sem tool calling produziria número inventado, exatamente o que o `SYSTEM_PROMPT` proíbe.
- **`CHAVE_MODELO` fora de `_chave_escopo` e de `limpar_cache_chat_ia`** — modelo é preferência de quem usa, não recorte de dados. Trocar de mês reinicia a conversa (fronteira de segurança), mas não desfaz a escolha de modelo.
- **Falha de catálogo avisa na tela e cai no modelo configurado** — `listar_modelos_com_tools` levanta em vez de devolver lista vazia; lista vazia apareceria como "nenhum modelo disponível", falha de rede disfarçada de resposta válida.
- **O flip binário antigo não estava incorreto** — com três providers ele só não conseguia *expressar* preferência. A troca por `_ORDEM_FALLBACK` é de expressividade, não correção de bug.
- **Premissa: `qwen/qwen3.8-27b:free` como padrão** — escolha do usuário, ciente de que o tier free da OpenRouter tem rate limit e fila.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-23b-chat-ia-429-mascarado-pelo-fallback"></a>

### 2026-09-23 — Erro do provider primário mascarado pelo fallback

**Resultado registrado:** **Diagnóstico**: a OpenRouter devolvia `429` — `qwen/qwen3.8-27b:free is temporarily rate-limited upstream`, `limit_source: upstream_provider_shared_pool`. A chave e a integração estavam corretas; o tier `:free` é que estava sem cota.

- **A mensagem do primário, não a do último** — o admin configurou UM provider; ser mandado configurar outro aponta a investigação para o lugar errado. O fallback continua sendo tentado e logado; ele só não fala pela falha alheia.
- **`getattr(exc, "status_code", None)` em vez de capturar `RateLimitError`** — o agent é agnóstico de SDK de propósito; importar o tipo de exceção da OpenAI reintroduziria o acoplamento que o histórico canônico eliminou. Anthropic e OpenAI expõem `status_code` do mesmo jeito.
- **Distinguir 429 não é cosmético** — "tente novamente em instantes" para um modelo cronicamente sem cota manda insistir num caminho que não vai abrir.
- **Premissa revista**: o `:free` foi escolhido em 23/09 ciente do risco de fila; o risco se materializou no primeiro uso. A alternativa BYOK (chave upstream própria em openrouter.ai/settings/integrations) ficou registrada mas não foi adotada.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-23c-chat-ia-ranking-truncado-em-silencio"></a>

### 2026-09-23 — Ranking truncava em silêncio e o modelo estimava a cobertura

**Resultado registrado:** `ranking_periodo` passa `_TOP_N_SEM_CORTE` às funções de `kpis/rankings.py`, lê `total_disponivel = len(ranking)` e **só então** corta com `.head(limite)`. Retorno ganhou `total_disponivel` e `truncado`.

- **Cortar em `tools.py`, não mexer em `kpis/rankings.py`** — `_rankear` ([rankings.py:125](../../../src/dashboard/kpis/rankings.py#L125)) já monta o ranking inteiro e só depois faz `.head(top_n)`. Pedir o ranking completo e cortar aqui **não custa query nem cálculo extra**, e não toca a camada de KPI usada por outras abas.
- **`_LIMITE_MAXIMO` não protege o banco** — rankings e comparativos são pandas puro sobre frames já carregados (`rankings.py` e `comparativos.py` não importam Supabase). O teto existe porque cada linha vira token e concorre com o `MAX_TOKENS` de saída do agent. Medido: 25 -> 50 linhas custa ~+625 tokens de entrada (~$0,0001 por chamada). Impacto no plano Nano do Supabase: **nenhum**.
- **50 e não 100** — 50 linhas em tabela markdown já consomem ~1.000 dos 2.048 tokens de saída; acima disso a resposta trunca no meio.
- **Corrigir isso tende a reduzir rodadas de tool-use**, não aumentar: o truncamento silencioso é que fazia o modelo encadear ranking atrás de ranking tentando cercar a cobertura.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-23d-chat-ia-marca-backoffice-vai-e-vem"></a>

### 2026-09-23 — Tools marcam o Vai e Vem como backoffice

**Resultado registrado:** `_eh_backoffice` (match normalizado, igual a `excluir_lojas_backoffice`) e `_nota_backoffice` em `tools.py`, sobre a constante `LOJAS_BACKOFFICE` de `kpis/gerais.py` — **fonte única**, sem redeclarar o literal.

- **Marca no payload, não no `SYSTEM_PROMPT`** — mesmo princípio do `truncado` (23/09c): a tool diz a verdade, o modelo não infere. Custa token só onde muda a leitura, e não some quando o prompt crescer. Colar `business-rules.md` no prompt custaria ~16k tokens × até 6 rodadas **por pergunta**.
- **Campo ausente quando não se aplica** — `natureza` só existe na linha marcada, e `nota_backoffice` só no resultado que a contém. Um campo `"natureza": "normal"` em toda linha seria ruído puro.
- **Escopo: só o Vai e Vem** — DIGITAL (sem meta em nenhum escopo, 0% de atingimento esperado) e os "números intencionais" (metas SAQUE/FGTS zeradas, emissão de cartão pausada) ficaram de fora até aparecerem no uso real.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-23e-reconquista-analitico-por-fim-de-relacionamento"></a>

### 2026-09-23 — Analítico de Reconquista passa a rodar no eixo do fim de relacionamento

**Resultado registrado:** `_marcar_vigencia_reconquista` passou a derivar também `ref_key` e `ref_label` (o mês de `dt_fim_relacionamento`), ao lado de `apuracao_key`/`apuracao_ref`. Helper vetorizado `_rotulo_mes` substitui a construção inline do rótulo (agora usada pelos dois eixos).

- **O analítico inteiro mudou de eixo; os KPIs não.** Cards, conversão, faixa de prêmio e acelerador seguem na apuração defasada — o número que define prêmio/deflator não podia se mexer. Efeito colateral aceito e documentado: com Setembro selecionado, Por Loja e Detalhamento mostram `dt_fim` 09/2026 e os cards acima, 08/2026; os captions declaram os dois eixos para ninguém ler como divergência.
- **`por_loja` (apuração) ficou sem consumidor na UI.** Mantido no dict de `carregar_reconquista` — remover é decisão do usuário (CLAUDE.md, exclusão de código). Custo: um groupby pequeno por render.
- **A faixa de prêmio continua na tabela do Por Loja**, mesmo sendo prévia. Tirar seria esconder informação; o caption diz que o prêmio sai da apuração. Se em produção a leitura confundir, a alternativa é renomear a coluna ou omiti-la só no mês corrente.
- **Colunas Apuração/Vigência ficaram nos dois escopos**, mesmo com "Vigência = Próxima" constante no escopo padrão (todo lead do mês selecionado é apurado no mês seguinte). Constante ali é informação, não ruído: é o que amarra a linha ao mês de prêmio dela.
- **`ref_*` derivado no domínio, não na UI** — a defasagem já é regra de negócio (`kpis/reconquista.py`); a tab só escolhe por qual eixo filtra.
- **Valor do pill mudou** (`"Vigente"` → `"Mês selecionado"`, `"Todas"` → `"Todos"`) junto com a semântica, para código e tela não divergirem; a key `rec_det_escopo` foi mantida. O multiselect trocou de key (`rec_det_apuracao` → `rec_det_ref_mes`) porque mudou de dimensão.
- **A palavra "vigente" saiu do escopo do Detalhamento.** O rótulo inicial era "Mês vigente", que contradizia a coluna `Vigência` — nela todo lead do mês selecionado aparece como `Próxima` (será apurado no mês seguinte). O escopo passou a nomear o eixo que filtra ("Fim de relacionamento"), igual ao multiselect. A coluna `Vigência` ficou: constante no recorte padrão, mas é ela que amarra o lead ao mês de prêmio.
- **Acentuação dos labels NÃO foi mexida.** "Regiao", "Ticket Medio", "Em Analise" e afins são convenção do dashboard inteiro (`app.py`, `tabs/em_analise.py`, tabelas de gestão — com testes assertando `tabela["Regiao"]`), não defeito do Analíticos. Corrigir só nesta aba deixaria a tela inconsistente com as vizinhas; é decisão global e cabe ao usuário.
- **Sabotagem antes de fechar**: trocando o recorte de volta para `apuracao_ref`, `test_escopo_vigente_lista_o_fim_de_relacionamento_do_mes` falha — o teste prova o mecanismo, não a aparência.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-23f-remocao-cadastro-indevido-matheus-phelipe"></a>

### 2026-09-23 — Remoção do cadastro indevido de MATHEUS PHELIPE BANDEIRA DA SILVA

**Resultado registrado:** Varredura por nome em `consultores`, `supervisores`, `consultor_vigencia`, `supervisor_vigencia`, `consultor_afastamento`, `usuarios`, `usuario_escopos`, `reconquista`, `contratos` (como consultor **e** como cliente) e nos dois snapshots JSON. Achado em 3 lugares: cadastro, janela de vigência e `produtividade_individual_snapshot` 08/2026.

- **Por que `DELETE` e não fechar a janela?** Fechar afirma "esteve na loja de 20/08 até X" e mantém peso no denominador de 08/2026 — o oposto do fato declarado. O `CHECK chk_cv_vigencia_ordem` (fim > início) nem permite janela de duração zero: para "nunca existiu", o caminho é remover a linha. Fechar continua sendo o certo para desligamento de verdade — a 100/115 já cobre esse caso.
- **Por que dois `DELETE` e o do ledger primeiro?** `consultor_vigencia` não tem FK para `consultores` (match por `nome_normalizado`), então **não cascateia**. Como `fn_headcount_ponderado` (091) lê só o ledger e nunca `consultores.status`, apagar só o cadastro tiraria o nome da tela e deixaria o peso intacto — o sintoma some, o número mente. Ledger primeiro faz uma interrupção no meio cair no lado seguro (cadastro sem janela é detectável pela 116 em `sem_janela_aberta`; janela sem cadastro não é).
- **Cascata de FK medida, não assumida:** as 4 FKs para `consultores(id)` somam **0 linhas** dele (`contratos` SET NULL, `reconquista` SET NULL, `usuario_escopos` CASCADE; `reconquista_snapshot` nem existe mais — 031). É o que torna o `DELETE` admissível: não há histórico a preservar.
- **Origem confirmada pela operação:** o extrator do banco mandou uma **ADE errada** na relação de produção, e veio junto um **contrato antigo**, da época em que a pessoa ainda era da rede. O ETL de contratos gravou a linha e, ao fazê-lo, criou o cadastro — `uq_consultores_nome_loja` é (nome, loja_id), então par inédito INSERE em vez de reconhecer quem já não está na rede. Mesma mecânica de 109 (JOYCE) e 118 (LIVIA); muda só o veredito.
- **A sequência está nos timestamps** e explica por que hoje não há contrato algum apontando para ele: `20/08 15:22` ETL grava a ADE errada → cadastro criado; depois a ADE é corrigida na origem e a linha sai de `contratos`; `20/08 20:42` a 086 roda o backfill e o cadastro, agora sem produção, recebe janela de **piso**. Medido: zero contratos gravados na janela 15:00–15:40 de 20/08 e zero contratos com `data_cadastro` < 01/08/2026 gravados naquele dia. **A correção do lado da produção já aconteceu** — ficou para trás o cadastro e o peso que a 086 lhe deu cinco horas depois.
- **Por isso ele é a única `BACKFILL_PISO` do ledger** (1 de 415 — 251 BACKFILL_PRODUCAO, 121 BACKFILL_CENSURADO, 37 MANUAL, 5 ETL): o piso só dá janela a cadastro **sem** produção, e ele era o único cadastro órfão existente no instante exato em que a 086 rodou.
- **Assumimos que a operação está certa sobre o vínculo.** A forma dos dados não distingue "importado por engano" de "admitido e ainda não vendeu" — igual ao par JOYCE (109) / LIVIA (118). Só a operação decide; por isso o veredito é declarado, e a migration aborta se aparecer qualquer vínculo.
- **Divergência de superfície é esperada até rematerializar.** Este repo recalcula `fn_headcount_ponderado` ao vivo (TTL 30min) inclusive para meses históricos, então 08/2026 muda sozinho. O Caderno (bereshit) serve JSONB congelado em 02/09 e **não** muda. Entre aplicar e rematerializar as duas superfícies discordam de agosto — o aviso da 080 valendo literalmente.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-09-25-saque-cartao-gov-alias-por-convenio"></a>

### 2026-09-25 — Saque no cartão Gov pontua por CARTAO_GOV

**Resultado registrado:** **Diagnóstico do gap de 45.247,86.** Dashboard e Caderno SQL concordavam à casa do centavo (22.179.388,86), então não era divergência de implementação. O gap decompõe em **42.411,65 de VAI E VEM** (4 portabilidades C6, que entram no total da rede por decisão de 02/09/2026, migration 108, mas ficam fora de lojas/regiões/ranking) + ~2.836 de um item pequeno. Os 13.622,70 do saque Gov **não** eram o gap.

- **Por que convênio e não produto/categoria?** `produtos.categoria_id` sai de `tipo`/`subtipo` (angry-man, `import-produtos.ts`), e Gov e INSS compartilham tipo **e** nome de tabela: `SAQUE COMPLEMENTAR - Digital Token - Não` tem 4.286 INSS contra 9 Gov. Remapear o produto arrastaria os 4.286. O convênio vive no contrato — granularidade maior que categoria, idêntico ao `BANCO` da Portabilidade, que a 013 deixou fora do alias estrutural pelo mesmo motivo.
- **Só `GOVERNO DO RJ`.** SIAPE (−1.493.874,44 no histórico), prefeituras, COMLURB e GOVERNO MG foram oferecidos com os números e recusados.
- **Não retroativo.** Corte em 09/2026; sem ele, 615.968,95 pontos se moveriam de 05/2025 a 08/2026 e todo caderno publicado passaria a divergir do comunicado. O gate é por `DATA` (não por parâmetro `mes`/`ano`) para não mudar a assinatura de `consolidar_pontuacao` — 22 call sites em testes — e porque `periodo_id` é derivado de `data_status_pagamento`, o que torna as duas formas equivalentes e faz a regra valer também na consolidação por intervalo. Medido: 0 de 17.304 saques com `DATA` nula.
- **Sem `CARTAO_GOV` no período, mantém a taxa antiga** em vez de cair para 0 (o `coalesce(pc.pontos, 0)` do SQL faria isso naturalmente — daí a guarda `EXISTS` na migration). Zerar apagaria produção paga em silêncio.
- **Assumimos que `SAQUE_BENEFICIO` entra junto** com `SAQUE`. Os dois aliasam para `CARTAO` e há produto Gov nos dois. Sem efeito em 09/2026.

**Continuidade:** Ver os pontos de continuidade ao final.

## Continuidade a revalidar

Os itens abaixo ficaram sem encerramento explícito nas fontes lidas. Não são tarefas automaticamente autorizadas: conferir código, registros posteriores, aplicação e deploy antes de executá-los. Itens expressamente encerrados ou revogados foram retirados desta lista e indicados na síntese.

- Aplicar as migrations 101, 102 e 103, materializar a competência 08/2026 e validar a conciliação nominal no Bereshit. — Origem: [2026-09-01](#2026-09-01-mizael-cobertura-temporaria).
- Aplicar a migration 101 no Supabase. — Origem: [2026-09-01](#2026-09-01-produtividade-individual-v2-implementacao).
- Corrigir os três vínculos com datas confirmadas. — Origem: [2026-09-01](#2026-09-01-produtividade-individual-v2-implementacao).
- Executar `fn_materializar_caderno(8, 2026)`. — Origem: [2026-09-01](#2026-09-01-produtividade-individual-v2-implementacao).
- Conferir os diagnósticos privados e abrir `/produtividade` no Bereshit. — Origem: [2026-09-01](#2026-09-01-produtividade-individual-v2-implementacao).
- Repetir para duas competências adicionais antes do backfill aprovado. — Origem: [2026-09-01](#2026-09-01-produtividade-individual-v2-implementacao).
- Rodar a verificação 1 da 098 (`EXPLAIN ANALYZE`) e confirmar que sumiu o nó `Sort`. **Ainda não confirmado diretamente**: não há como rodar EXPLAIN via PostgREST. O perfil plano acima é evidência indireta forte, mas só o SQL Editor fecha a questão. — Origem: [2026-09-01](#2026-09-01-timeout-keyset-contratos).
- Confirmar o valor real de `statement_timeout` do role da API. — Origem: [2026-09-01](#2026-09-01-timeout-keyset-contratos).
- A causa raiz da contenção segue de pé (Nano 0,5 GB + ETL concorrente). O retry trata o sintoma, a 098 alarga a margem — nenhum dos dois substitui janela de ETL ou upgrade de compute. — Origem: [2026-09-01](#2026-09-01-timeout-keyset-contratos).
- `app.py:1037` ainda mostra "Erro inesperado" genérico para o 57014 que escapar das 3 tentativas. Mensagem específica ("banco ocupado, tente novamente") ficou fora deste escopo. — Origem: [2026-09-01](#2026-09-01-timeout-keyset-contratos).
- Confirmar as datas exatas, inclusive quando não consecutivas, em que Mizael trabalhou na Help Rio Comprido durante agosto de 2026. — Origem: [2026-09-01](#2026-09-01-vigencias-admissoes-piloto-produtividade).
- Aplicar, nesta ordem, migrations 106, 107 e 108. — Origem: [2026-09-02](#2026-09-02-caderno-pontos-backoffice-rede).
- Validar `fn_contar_pagamentos_sem_vinculo_origem(8, 2026) = 0`. — Origem: [2026-09-02](#2026-09-02-caderno-pontos-backoffice-rede).
- Rematerializar 08/2026 e conferir a Leitura Executiva publicada. — Origem: [2026-09-02](#2026-09-02-caderno-pontos-backoffice-rede).
- A sub-visão **Critérios** com `METRICA_PROD_DIA` usa o mesmo `df_vinculos` e agora herda a truncagem — correto quando o período é a competência, mas com **atalho de período personalizado** o denominador continua sendo o da competência, não o do intervalo escolhido. Divergência anterior a esta mudança; decidir se o intervalo customizado deve calcular o próprio denominador. — Origem: [2026-09-02](#2026-09-02-denominador-parcial-r-por-dia-elegivel).
- O card "Produção paga" exclui produção órfã (`dias = 0`), então não bate com a produção das outras abas quando há órfã. Hoje são 0 pessoas em 08 e 09/2026 — sem efeito prático, mas estrutural. — Origem: [2026-09-02](#2026-09-02-denominador-parcial-r-por-dia-elegivel).
- Ticket médio e share nos Critérios seguem na média aritmética. Alinhar muda número publicado — decisão do usuário. — Origem: [2026-09-03](#2026-09-03-semantica-dos-percentuais-performance-time).
- `variacao_ultima_competencia` casa o mês anterior pelo nome de EXIBIÇÃO (`set_index(COL_CONSULTOR)`), não pela chave normalizada. Colisão de grafia levanta `InvalidIndexError` (falha alto, não silenciosa), mas destoa do resto do módulo. — Origem: [2026-09-03](#2026-09-03-semantica-dos-percentuais-performance-time).
- O numerador é R$ pago: `% da loja` mistura produtividade com mix de produto e ticket. Um segundo eixo em quantidade ou pontos mediria *throughput*, que é o que "produtividade" costuma significar. — Origem: [2026-09-03](#2026-09-03-semantica-dos-percentuais-performance-time).
- A base continua sendo **vínculo, não presença** (férias e afastamento não descem). É a maior distorção individual e segue avisada em `st.warning`. — Origem: [2026-09-03](#2026-09-03-semantica-dos-percentuais-performance-time).
- Ticket médio e share nos Critérios seguem na média aritmética. — Origem: [2026-09-03](#2026-09-03b-fatia-em-vez-de-indice-loja-regiao).
- `variacao_ultima_competencia` casa o mês anterior pelo nome de exibição. — Origem: [2026-09-03](#2026-09-03b-fatia-em-vez-de-indice-loja-regiao).
- O numerador é R$ pago — um segundo eixo em quantidade mediria *throughput*. — Origem: [2026-09-03](#2026-09-03b-fatia-em-vez-de-indice-loja-regiao).
- Base é **vínculo, não presença** (férias e afastamento não descem). — Origem: [2026-09-03](#2026-09-03b-fatia-em-vez-de-indice-loja-regiao).
- A métrica `prod_dia` na sub-visão **Critérios** continua com limiares relativos por média/percentil, sem noção de fatia. Se a leitura de fatia pegar, avaliar expor `BASE_FATIA` lá também. — Origem: [2026-09-03](#2026-09-03b-fatia-em-vez-de-indice-loja-regiao).
- Aplicar as migrations **109 → 110 → 111 → 112** no Supabase, nessa ordem (o usuário aplica; checklist no cabeçalho de cada arquivo). As quatro são independentes entre si — a ordem é só a numeração. — Origem: [2026-09-08](#2026-09-08-cadastro-por-nome-loja-cria-pessoa-nova).
- **BARBARA DE SOUZA PECANHA** entra no denominador de consultores de MADUREIRA a partir de 09/2026 (efeito da 110), com zero produção desde 08/2026. Se ela foi desligada e não apenas devolvida à consultoria, falta fechar a `consultor_vigencia` dela com a data real. — Origem: [2026-09-08](#2026-09-08-cadastro-por-nome-loja-cria-pessoa-nova).
- **Bug sistêmico** — contrato sozinho ainda cria pessoa em loja nova. Proposta: função de diagnóstico `foto × ledger` no espírito da 105/095 (faz o número aparecer; agir continua sendo ato explícito). **Não construída** — aguarda decisão. — Origem: [2026-09-08](#2026-09-08-cadastro-por-nome-loja-cria-pessoa-nova).
- `fn_contar_pagamentos_sem_vinculo_origem` marcava **35 em 09/2026** e **17 em 08/2026** (os 17 são o caso ILUARA, cuja migration 106 **não está aplicada** — ILUARA ainda tem os 17 contratos de 18/08). — Origem: [2026-09-08](#2026-09-08-cadastro-por-nome-loja-cria-pessoa-nova).
- **110 dessincroniza `supervisores` do ledger.** Hoje as duas fontes estão idênticas (47 = 47, zero divergência). A 110 escreve só em `supervisor_vigencia`. `fn_supervisores_replace` (082) reconcilia o ledger a partir da planilha: na próxima carga com a planilha antiga, BARBARA entra em `_sup_novos` (reabre janela) e HUGO em `_sup_saidas` (fecha por sucessão) — **a promoção é revertida**. `supervisor_vigencia` não tem coluna `origem`, então a proteção MANUAL não existe deste lado. Alternativa canônica: `fn_aplicar_mudanca_supervisor(..., 'FIM')` + `(..., 'INICIO')`, que mantém foto e ledger atômicos. — Origem: [2026-09-08](#2026-09-08b-producao-fantasma-alcantara-joyce).
- **O ETL de contratos continua criando pessoa nova por (nome, loja).** Terceira ocorrência registrada (Joyce, Hugo, Mizael). Ver [2026-09-consolidado.md#2026-09-08-cadastro-por-nome-loja-cria-pessoa-nova](2026-09-consolidado.md#2026-09-08-cadastro-por-nome-loja-cria-pessoa-nova). Enquanto a origem não for corrigida, cada carga pode produzir um novo caso destes. — Origem: [2026-09-08](#2026-09-08b-producao-fantasma-alcantara-joyce).
- Pós-condição da 111 exige exatamente 4 segmentos no ledger do Mizael. Passa hoje (são 3), mas é acoplamento a número absoluto. — Origem: [2026-09-08](#2026-09-08b-producao-fantasma-alcantara-joyce).
- 109 e 110 contam janelas na loja de destino sem filtrar `vigencia_fim IS NULL`; 111 e 112 filtram. Fail-closed nas quatro, mas vale unificar. — Origem: [2026-09-08](#2026-09-08b-producao-fantasma-alcantara-joyce).
- **Rematerializar o Caderno de 08/2026 e 09/2026** — o único passo que ficou. A 119 mexe em agosto, competência **já publicada**: o denominador de NOVA IGUAÇU, PRAÇA SECA e MADUREIRA cresce +0,3810 / +0,2381 / +0,2381 e a produtividade das três **cai**, porque as pessoas entram com peso e produção zero no mês. Está correto — elas estavam contratadas — mas é mudança visível em número publicado, e enquanto o Caderno não for rematerializado ele diverge do dashboard. — Origem: [2026-09-09](#2026-09-09-movimentacoes-procedencia-e-diagnostico).
- **Migration 106 continua NÃO aplicada** — ILUARA ainda tem os 17 contratos de 18/08, e `fn_contar_pagamentos_sem_vinculo_origem(8, 2026)` marca exatamente 17 por causa disso. A 107 não foi conferida. — Origem: [2026-09-09](#2026-09-09-movimentacoes-procedencia-e-diagnostico).
- **BARBARA DE SOUZA PECANHA** (follow-up da 110, ainda aberto): `consultor_vigencia` aberta em MADUREIRA desde 2025-10-06 (`BACKFILL_PRODUCAO`), produção zero desde 07/2026 (3 contratos em 06/2026, 1 em 07/2026). Entra no denominador de MADUREIRA em 09/2026 com peso 1,0. — Origem: [2026-09-09](#2026-09-09-movimentacoes-procedencia-e-diagnostico).
- **`docs/HEADCOUNT_ETL.md` precisa da §4.4 atualizada** quando a 115 for aplicada: a assimetria descrita ali ("datas de admissão/desligamento avisam e seguem") passa a valer só para admissão e para o caso acima de 30 dias. — Origem: [2026-09-09](#2026-09-09-movimentacoes-procedencia-e-diagnostico).
- **Espelho na admissão, não decidido.** A 095 ainda classifica contrato *antes* da admissão declarada como `divergencia_producao` sem escrever. Sob "produção prova presença" o simétrico seria puxar o início da janela para o primeiro contrato — mas isso muda número já publicado em outra direção, e não foi o que o usuário decidiu. — Origem: [2026-09-09](#2026-09-09-movimentacoes-procedencia-e-diagnostico).
- Descoberto rodando `fn_movimentacoes_replace` contra o banco real em dry-run, depois de aplicada. As duas portas de movimentação validavam data em três fases, e a terceira era um round-trip `to_char(to_date(t,'YYYY-MM-DD'),'YYYY-MM-DD') <> t`, escrito para pegar 31/02 supondo que `to_date` normalizaria para 03/03. — Origem: [2026-09-09](#2026-09-09-movimentacoes-procedencia-e-diagnostico).
- **Ele não normaliza.** Nesta versão do PostgreSQL `to_date` **lança** para valor fora de faixa, então a comparação nunca acontece e a exceção sobe. Medido: — Origem: [2026-09-09](#2026-09-09-movimentacoes-procedencia-e-diagnostico).
- | Chamada | Resultado | |---|---| | `fn_movimentacoes_rh_import` afastamento `2026-02-31` | `22008` | | `fn_movimentacoes_rh_import` desligamento `2026-04-31` | `22008` | | `fn_movimentacoes_rh_import` desligamento `2026-02-29` | `22008` | | `fn_movimentacoes_replace` transferência `2026-02-31` | `22008` | — Origem: [2026-09-09](#2026-09-09-movimentacoes-procedencia-e-diagnostico).
- O defeito é **pré-existente na 097** e foi herdado pela 117 ao copiar o desenho. Nada é escrito errado — a transação aborta — mas quebra o contrato "pendência por número de linha": quem importa recebe `date/time field value out of range` sem linha e sem causa. E o arquivo de RH é digitado à mão a partir de e-mails, onde 31/04 acontece. — Origem: [2026-09-09](#2026-09-09-movimentacoes-procedencia-e-diagnostico).
- **Migration 120** corrige as duas comparando o dia com o último dia real do mês via `make_date(ano, mes, 1) + interval '1 month' - interval '1 day'`, sem chamar `to_date` nenhuma vez. `pg_catalog.date_part('day', ...)` e não `extract(day FROM ...)`: `EXTRACT` é construção do parser e não aceita qualificação de schema, que é obrigatória sob `SET search_path = ''`. — Origem: [2026-09-09](#2026-09-09-movimentacoes-procedencia-e-diagnostico).
- **O caminho era alcançável pela UI.** `parseBRDate` recusa `31/04/2026` (caminho BR faz round-trip com `new Date`) mas deixava passar `2026-04-31` — o atalho ISO só conferia a faixa 1..31, e os templates aceitam as duas grafias explicitamente. Corrigido em `src/lib/xlsx-parser.ts` com o mesmo padrão de round-trip já usado na própria função, agora em UTC para não reintroduzir o shift de fuso que o atalho existia para evitar. — Origem: [2026-09-09](#2026-09-09-movimentacoes-procedencia-e-diagnostico).
- Metas por produto trazem `REGIAO` = região **atual** da loja (`_fetch_metas_produto`, via `lojas.regioes`), enquanto o realizado usa região point-in-time. `_fetch_metas` (META_PRATA) já faz point-in-time via `loja_regiao_vigencia`. Verificado 06–09/2026: nenhuma loja mudou de região, então hoje não diverge — na próxima transferência, numerador e denominador do heatmap caem em regiões diferentes. — Origem: [2026-09-10](#2026-09-10-heatmap-criterio-meta-vs-volume).
- Exclusão de ALEXANDRE do heatmap é uma constante hardcoded (`_REGIOES_EXCLUIR_HM`); com o `—` implementado, avaliar se a região ainda precisa ficar de fora. — Origem: [2026-09-10](#2026-09-10-heatmap-criterio-meta-vs-volume).
- Hover da coluna ranqueada por volume não mostra o R$ produzido. — Origem: [2026-09-10](#2026-09-10-heatmap-criterio-meta-vs-volume).
- **Testes (outro subagente):** `tests/test_kpis_rankings.py:: TestCalcularRankingConsultores::test_meta_rateada_por_consultores_da_loja` e `tests/test_chat_ia_tools.py::TestToolRankingPeriodo:: test_consultor_atingimento` codificam o rateio removido e falham. O teste do chat precisa de `monkeypatch` em `carregar_metas_produto_consultor` no namespace de `chat_ia.tools` (hoje a chamada vai à rede durante o teste). — Origem: [2026-09-11](#2026-09-11-meta-individual-consultor-substitui-rateio).
- **DIGITAL sem meta em nenhum escopo:** 3 consultores, 425.008 pontos em 08/2026, atingimento 0% (já era 0% antes — o rateio de uma meta inexistente também dava 0). O aviso novo passa a exibir isso na aba. Decidir: cadastrar meta para DIGITAL ou excluí-la do ranking de consultores como o VAI E VEM. — Origem: [2026-09-11](#2026-09-11-meta-individual-consultor-substitui-rateio).
- Aceleradores nos cards de quantidade (escopo CONSULTOR) — outro subagente. — Origem: [2026-09-11](#2026-09-11-meta-individual-consultor-substitui-rateio).
- **~linha 521-528:** `bases` remove `BASE_META` quando `acelerador` — a opção "% da meta" nem aparece no seletor. Remover o gate e o comentário "Acelerador nao tem meta individual". — Origem: [2026-09-11](#2026-09-11b-meta-acelerador-escopo-consultor).
- **~linha 1007:** `lacuna_acel = calcular_lacuna(resultado, criterios, None, apenas=acels_sel)` passa `metas=None`; com meta, o critério de acelerador em base "% da meta" continuaria contribuindo 0 para a lacuna. Passar `metas_res`. — Origem: [2026-09-11](#2026-09-11b-meta-acelerador-escopo-consultor).
- **~linha 682-687:** `_motivo_meta_indisponivel` responde "Acelerador nao tem meta individual" — texto agora falso. — Origem: [2026-09-11](#2026-09-11b-meta-acelerador-escopo-consultor).
- Formatação: a meta de acelerador é contagem de contratos (6), não R$. Conferir que o limiar exibido não seja formatado como moeda. — Origem: [2026-09-11](#2026-09-11b-meta-acelerador-escopo-consultor).
- **Mesmo bug de atualidade em `tabs/produtos.py::_carregar_mes_comparativo`** (não estava na revisão). O cache em `session_state` guarda o resultado de `consolidar_dados` sob uma chave sem revisão: enquanto ela não muda, o `consolidar_dados` nem chega a ser chamado de novo, então o fim do TTL do loader não tem efeito. Impacto baixo — os dois comparativos são meses **históricos** (TTL de 24h, dado praticamente estático); a exceção é o dia 1º, quando "mês anterior" ainda recebe pagamentos atrasados. Decidir se entra na Etapa 2. — Origem: [2026-09-14](#2026-09-14-etapa1-rls-e-caches).
- `ALLOWLIST_DIVIDA_CONHECIDA` segue com 25 wrappers sem `cache_version` (dívida documentada, fora do escopo desta etapa — pagá-la de uma vez invalidaria o cache de produção de 25 fontes simultaneamente). — Origem: [2026-09-14](#2026-09-14-etapa1-rls-e-caches).
- Varrer o resto do codebase atrás de outras comparações de nome de pessoa que ainda usem `strip + upper` inline. As 5 conhecidas foram tratadas; a busca foi por `CONSULTOR`/`SUPERVISOR` e pode ter deixado passar comparação com outro nome de coluna. — Origem: [2026-09-14](#2026-09-14b-etapa2-separacao-por-dominio).
- `tabs/analiticos.py` ainda tem 1.400 linhas e 19% de cobertura. A Etapa 2 tirou dali só o que a revisão nomeou (seguros); os `_render_*` restantes são UI de verdade, mas `_render_reconquista_detalhamento` tem 191 linhas e provavelmente esconde regra. — Origem: [2026-09-14](#2026-09-14b-etapa2-separacao-por-dominio).
- Da Etapa 1, ainda aberto: mesmo bug de atualidade em `tabs/produtos.py::_carregar_mes_comparativo`. — Origem: [2026-09-14](#2026-09-14b-etapa2-separacao-por-dominio).
- Os 5 loaders acima, se algum crescer. `_fetch_metas_consultor` é o mais provável (uma linha por consultor × competência). — Origem: [2026-09-14](#2026-09-14c-etapa3-criterios-paginacao-falhas).
- Terceira superfície de critérios: `_PRODUTOS_QTD` + `_mask_subtab` (`tabs/produtos.py`). É config declarativa com critérios mais granulares (digitação, subtipos, exclusões por tipo de operação) que alimentam as sub-abas — **não** são as mesmas 4 máscaras. Unificar seria redesenho, não consolidação. — Origem: [2026-09-14](#2026-09-14c-etapa3-criterios-paginacao-falhas).
- `limpar_cache_feriados` faz `st.cache_data.clear()`, que limpa **todos** os caches do app, e tem uma linha morta (`__wrapped__ = None`). Funciona, mas é bala de canhão: o CRUD de um feriado derruba o cache de contratos, metas e tudo mais. Encontrado ao mexer no módulo; fora do escopo da etapa. — Origem: [2026-09-14](#2026-09-14c-etapa3-criterios-paginacao-falhas).
- Da Etapa 1: mesmo bug de atualidade em `tabs/produtos.py::_carregar_mes_comparativo`. — Origem: [2026-09-14](#2026-09-14c-etapa3-criterios-paginacao-falhas).
- Da Etapa 2: varrer o resto do codebase atrás de comparações de nome de pessoa com `strip + upper` inline. — Origem: [2026-09-14](#2026-09-14c-etapa3-criterios-paginacao-falhas).
- `obter_produtividade_individual` também lê `feriados`, mas o dashboard não a chama; a versão publicada/caderno é materializada no servidor — limpar cache do cliente não a atualiza. — Origem: [2026-09-15](#2026-09-15-limpeza-cache-calendario).
- A catraca cobre só `loaders.py`. Cache dependente de feriado em outro módulo não seria detectado (hoje não há). — Origem: [2026-09-15](#2026-09-15-limpeza-cache-calendario).
- **Dia 1º (data-layer, decisão do usuário: só registrar).** No dia 1º, o mês recém-fechado passa de `_consolidar_atual` (TTL 30min) para `_consolidar_historico` (TTL 24h). Se for carregado antes de o ETL trazer os pagamentos do último dia (o consolidado fecha no dia anterior), fica sem eles por até 24h — em **qualquer** tela desse mês, não só no comparativo. Esta correção não resolve isso. Decidir com o horário real do ETL; tratar o mês anterior como "atual" nos primeiros dias custa mais requests no Nano. — Origem: [2026-09-15](#2026-09-15b-comparativo-revisao-do-dado).
- **`_diag_pontuacao` sobrescrito pelo comparativo.** `consolidar_dados` grava o diagnóstico na sessão como efeito colateral, então carregar o mês anterior sobrescreve o do mês atual. Hoje não aparece porque o `app.py` regrava antes de ler, mas só quando o diagnóstico do mês atual não é vazio; nesse caso, o admin veria o diagnóstico do mês anterior. — Origem: [2026-09-15](#2026-09-15b-comparativo-revisao-do-dado).
- Ticket médio: em Pagas divide pela contagem de contratos com `VALOR > 0`, igual a `calcular_kpis_gerais`; em Análise e Cancelados divide pela contagem total de linhas. Pode ser intencional, porque a consolidação só zera emissão nos pagos. Pergunta registrada, sem mudança. — Origem: [2026-09-15](#2026-09-15c-analiticos-criterios-e-emissao).
- Validar no app real com dados de 09/2026 (os testes usam frames sintéticos e a página renderizada via AppTest). — Origem: [2026-09-15](#2026-09-15e-resumo-lojas-pontuacao).
- Se o CSV não bastar (ex.: largura de coluna, formato de % no Excel), avaliar XLSX com openpyxl. Ele está instalado no .venv, mas não está declarado como dependência, então precisa de aprovação. — Origem: [2026-09-15](#2026-09-15e-resumo-lojas-pontuacao).
- Outros cortes de supervisor ainda por match exato (não tocados, fora do escopo aprovado): `contar_consultores` e o bloco em `kpis/gerais.py` (~linha 427), `tabs/em_analise.py:36`, `tabs/produtos.py:570`, `ui/prioridades_acao.py` (188/337/739, só strip), `ui/sidebar.py:289`. — Origem: [2026-09-15](#2026-09-15f-excluir-supervisores-normalizado).
- Rede em `kpis/produtividade.py` pode ser removida (decisão do usuário). — Origem: [2026-09-15](#2026-09-15f-excluir-supervisores-normalizado).
- **CNC_13 antes de novembro.** Está **fora** da campanha: o usuário nomeou cinco famílias e `CNC_13` é categoria própria (`grupo_meta = FGTS_ANT_BENEF_13`). Em 16/09/2026 não havia nenhum contrato CNC_13 na janela, **mas 13º é produto de nov/dez, dentro da campanha**. Confirmar e, se entrar, acrescentar `"CNC_13"` à família CNC em `kpis/campanha.py`. `test_cnc_13_nao_entra_sem_decisao` falha de propósito se alguém mudar sem registrar. — Origem: [2026-09-16](#2026-09-16-campanha-semestral-2026h2).
- **Cache global compartilhado.** O botão "Atualizar Dados" faz `st.cache_data.clear()` (`app.py`) e derruba também os seis meses da campanha, para todas as sessões. Com a campanha no ar isso ficou mais caro. O padrão de limpeza cirúrgica já existe (`loaders.CACHES_DE_CALENDARIO`, `feriados_mgmt`) — avaliar. — Origem: [2026-09-16](#2026-09-16-campanha-semestral-2026h2).
- **Power BI como fase 2**, se virar requisito organizacional: tabela-fato escrita por este mesmo `kpis/campanha.py`, lida pelo Power BI. Nunca Power BI recalculando sobre as views. — Origem: [2026-09-16](#2026-09-16-campanha-semestral-2026h2).
- `v_contratos_cancelados` estoura `statement_timeout` (57014) ao filtrar por `data_status_banco` — sem índice para esse filtro. Não bloqueia a campanha (que não consulta cancelados), mas é armadilha para quem tentar. — Origem: [2026-09-16](#2026-09-16-campanha-semestral-2026h2).
- **Arte da campanha ainda não existe.** A pasta está pronta e vazia; a página renderiza sem ela. Dimensões sugeridas em `assets/campanhas/README.md`. — Origem: [2026-09-16](#2026-09-16b-campanhas-terceira-secao).
- **Header da seção ainda recebe `mes`/`ano`** da sidebar, que a seção não usa. Não afeta número nenhum (é só o rótulo do período no topo), mas é incoerente — vale um header próprio de campanha. — Origem: [2026-09-16](#2026-09-16b-campanhas-terceira-secao).
- **Seletor de campanha persiste por rótulo**, não por slug (`st.selectbox` guarda o label). Renomear uma campanha reseta a seleção de quem estava com ela aberta. Irrelevante com uma campanha; revisar quando houver a segunda. — Origem: [2026-09-16](#2026-09-16b-campanhas-terceira-secao).
- **Empate na fronteira** — a regra "posição densa contempla os dois" é decisão de premiação, implementada como default defensável. Vale confirmar com quem paga. — Origem: [2026-09-16](#2026-09-16c-campanha-condicoes-premiacao).
- **4ª condição (R$ 44,5 mi)**, se voltar — ver a nota de modelagem acima. — Origem: [2026-09-16](#2026-09-16c-campanha-condicoes-premiacao).
- Os quatro follow-ups das entradas anteriores seguem abertos, com destaque para **CNC_13 antes de novembro**: o `grupo_meta` dele no banco é `FGTS_ANT_BENEF_13`, exatamente o bloco de R$ 44,5 mi. — Origem: [2026-09-16](#2026-09-16c-campanha-condicoes-premiacao).
- Configurar `OPENROUTER_API_KEY` no `.env` (e em `st.secrets` no Cloud). **Nenhuma chave de LLM existe hoje** em `.env`/`.env.toml`: até então a aba respondia "não está configurado" para todo mundo. — Origem: [2026-09-23](#2026-09-23-chat-ia-openrouter).
- Validar o fluxo E2E com chave real: tool calling do Qwen3.8 nas 4 tools e comportamento sob rate limit do tier `:free`. — Origem: [2026-09-23](#2026-09-23-chat-ia-openrouter).
- Rollout além de admin continua pendente (gate em `tabs/chat_ia.py` inalterado) — segue o follow-up de 2026-08-13. — Origem: [2026-09-23](#2026-09-23-chat-ia-openrouter).
- Configurar `st.secrets["openrouter"]` no Streamlit Cloud (o `.env` cobre só o local). — Origem: [2026-09-23](#2026-09-23b-chat-ia-429-mascarado-pelo-fallback).
- Rollout além de admin segue pendente desde 2026-08-13. — Origem: [2026-09-23](#2026-09-23b-chat-ia-429-mascarado-pelo-fallback).
- **Não há tool que filtre por faixa de valor.** "Todas as lojas abaixo de R$ 150 mil" continua sem resposta possível — não é questão de limite, e sim de tool inexistente. Se a pergunta for recorrente no uso real, criar a tool em vez de subir o teto de novo. — Origem: [2026-09-23](#2026-09-23c-chat-ia-ranking-truncado-em-silencio).
- Avaliar se `comparar_entidades` deveria expor faixas de valor pelo mesmo motivo. — Origem: [2026-09-23](#2026-09-23c-chat-ia-ranking-truncado-em-silencio).
- Se DIGITAL causar leitura errada no uso real (0% de atingimento por não ter meta em nenhum escopo), aplicar o mesmo mecanismo. — Origem: [2026-09-23](#2026-09-23d-chat-ia-marca-backoffice-vai-e-vem).
- Segue aberto de 23/09c: nenhuma tool filtra por faixa de valor. — Origem: [2026-09-23](#2026-09-23d-chat-ia-marca-backoffice-vai-e-vem).
- Decidir se `por_loja` (eixo de apuração) sai do dict do loader — hoje sem consumidor. — Origem: [2026-09-23](#2026-09-23e-reconquista-analitico-por-fim-de-relacionamento).
- **A seção 4 da 121 tem dois números falsificados pela aplicação** (`esperado: peso 2,0714` em 08/2026, e o peso de rede). A migration está aplicada e é imutável, então a correção mora aqui, não lá. Quem reler a 121 deve vir a este registro. — Origem: [2026-09-23](#2026-09-23f-remocao-cadastro-indevido-matheus-phelipe).
- Rematerializar: `fn_materializar_caderno(8, 2026)` e `(9, 2026)`. **Agora é bem maior do que só esta remoção**: com as 8 janelas fechadas retroativamente, agosto move ~7,9 de peso em várias lojas, não 0,5 numa. Conferir loja a loja antes de republicar o Caderno. — Origem: [2026-09-23](#2026-09-23f-remocao-cadastro-indevido-matheus-phelipe).
- Decidir explicitamente o que fazer com `produtividade_individual_snapshot` 08/2026, que carrega o nome dele em 6 lugares (1 mensal + 2 semanais, todos com `paidEffective` 0): regerar ou aceitar de forma declarada que é uma foto de 02/09. Não deixar por omissão. — Origem: [2026-09-23](#2026-09-23f-remocao-cadastro-indevido-matheus-phelipe).
- Risco de recriação: se o extrator repetir a ADE errada, o cadastro volta pelo mesmo caminho. Não requer guarda nova — a 116 passa a acusá-lo em `sem_janela_aberta` (cadastro novo, ainda sem janela). Vale olhar o detector depois da próxima carga. — Origem: [2026-09-23](#2026-09-23f-remocao-cadastro-indevido-matheus-phelipe).
- Confirmar a premissa de `SAQUE_BENEFICIO` (sem efeito até hoje). — Origem: [2026-09-25](#2026-09-25-saque-cartao-gov-alias-por-convenio).
