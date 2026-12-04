# Histórico de novembro de 2026

Novembro reúne dez registros sobre fechamento de outubro, semântica do MIX, segurança e correções de importação e desempenho.

## Decisões e resultados a conservar

- As correções de vínculos e de contratos anteriores à transferência foram preparadas com guardas específicas; preparação de SQL não comprova aplicação.
- O percentual do MIX usa total dividido pela meta. O selo de meta atingida continua exigindo os produtos individuais conforme a regra de outubro.
- Falha ao ler Cobrança Consignável não deve ser apresentada como contagem zero.
- A otimização de cancelados materializa a CTE de pagamentos; avaliar índices conforme uso e custo real de escrita.
- A exclusão de supervisores exige nome normalizado em todos os pontos, não apenas no helper principal. Renomear cadastro isolado não corrige a causa do ETL.
- A troca de supervisão Ramos/Bonsucesso tem data real de 04/11; a migration 152 foi registrada como aplicada no histórico de 27/11.
- Transferência e cargo devem acompanhar o mesmo evento. A correção de cadastro por nome normalizado evita duplicatas por caixa na mesma loja.
- Lentidão percebida precisa separar banco, cálculo, serialização, WebSocket e renderização; números de uma medição não são garantia permanente.
- Atualizar dependências localmente não comprova publicação. Versões e validações específicas devem ser lidas com os registros de dezembro.

## Continuidade

- A investigação de desligamento e papel de supervisor prossegue em dezembro nas migrations 155 e 156; esses documentos recentes permanecem separados.
- As pendências de release, deploy e QA devem ser revalidadas no repositório e no ambiente responsável antes de serem fechadas ou repetidas.

## Registros compactos e rastreabilidade

Cada seção corresponde a um original guardado no [backup integral](../../archives/progress-originais-2026-12-04.zip). Resultados são históricos; conferir aplicação, deploy e pendências no ambiente responsável. As regras operacionais estão nos [documentos de domínio](../README.md).

<a id="2026-11-03-python-security-environments"></a>

### 2026-11-03 — Correções de segurança nos ambientes Python

**Resultado registrado:** Python 3.12.16 e OpenSSL 3.5.9 em ambos os ambientes locais, com base isolada em `~/.local/share/mgcred-security-python/`; Python do sistema não alterado.

- `venv --upgrade` sozinho preservava aliases `python` e `python3` apontando ao binário Ubuntu antigo; os aliases foram corrigidos para a base 3.12.16, com validação real de `sys.version`, SSL e dependências.
- As três falhas iniciais da suíte antiga refletiam o Pandas 2 do ambiente, incompatível com os requisitos atuais já fixados em Pandas 3. O ambiente foi alinhado ao manifesto, sem modificar normalização de nulos ou regras de negócio.
- O runtime do sistema Ubuntu e o runtime empacotado do Codex foram preservados. Os ambientes dos projetos usam a distribuição corrigida isolada.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-11-04-digitacao-origem-anterior-transferencia"></a>

### 2026-11-04 — Loja de origem pela digitacao anterior a transferencia

Operacao esclareceu: contrato digitado antes da transferencia fica na loja
anterior. Transferencias de Alessandra e Vitoria permanecem em 01/10/2026.

Criada `database/migrations/148_contratos_origem_anterior_transferencia_outubro.sql`
para aplicacao pelo usuario, depois da 147. Nao aplicada remotamente.

- Alessandra: 3005011, 3005005, 3008434, 3008435, 3009606 e 3009607,
  digitados em setembro, de Mage para Santa Cruz da Serra: R$ 21.787,04.
- Vitoria: 3007254, digitado em 22/09, de Caxias Guanabara para Mage:
  R$ 4.910,06.
- Corrige loja_id e consultor_id para o cadastro da mesma pessoa na origem.
- Mantem a competencia de outubro, datas, valores e demais campos; compara
  toda a linha exceto loja_id, consultor_id e updated_at, e o valor da view.
- Guardas conferem contrato, ADE, digitacao, competencia, cadastro unico,
  vinculo na origem, transferencia em 01/10 e par coerente de loja/cadastro.
- Atomica e reaplicavel. Nao altera vinculos nem rematerializa snapshots.
- A apuracao anterior reproduziu 35 pendencias: 28 contempladas na 147 e 7
  nesta 148. Zero esperado somente depois de ambas, se nao houver novos dados.
- Corrigir tambem no extrator/origem; reimportacao pode desfazer o ajuste.

Validacao: leitura remota dos sete contratos confirmou a identificacao e
estado anterior. SQL e PL/pgSQL validados com pglast. Nao houve teste de
execucao contra PostgreSQL isolado; ambiente local indisponivel nesta sessao.
Nenhuma escrita em producao. Alteracoes locais preexistentes preservadas.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-11-04-vinculos-fechamento-outubro"></a>

### 2026-11-04 — Migration para vinculos do fechamento de outubro

- Operacao confirmou transferencia em 01/10/2026 de Alessandra para Mage, Vitoria para Caxias Guanabara e Roberta para Belford Roxo. Consulta atual encontrou as tres transferencias ja registradas como MANUAL. A migration aceita tanto o estado anterior quanto esse estado final, sem duplicar.
- Dalila: admissao em 22/09/2026, Campo Grande Nova. Leticia: admissao em 21/09/2026, Campo Grande Calcadao. Nao tinham janelas de vinculo na consulta.
- Heloina: corrigir o fim indevido em 01/05 para ultimo dia de vinculo 03/11/2026, inclusive; fim exclusivo 04/11 conforme a regra da migration 142.
- Inicio do afastamento declarado em 01/05/2026. Tipo LICENCA_MATERNIDADE sustentado pelo status do cadastro de Bonsucesso, nao inferido de saude. Regra vigente da 089 fecha pelo primeiro contrato posterior: confirmado em contratos (todos os status) em 20/10/2026. Guarda aborta se esse fato mudar.
- A migration atualiza todas as linhas de cadastro da Heloina para Desligado (a), conforme o padrao 142, preservando contratos e a janela anterior de Ramos.
- Nao antecipa as transferencias para absorver contratos de setembro. Esses contratos e o caso Victor Felipe continuam pendentes de decisao operacional.
- Nao exige guarda de origem zerada nem rematerializa automaticamente.
- Vinculo prolongado desde maio, afastamento e admissoes podem alterar os indicadores historicos; revisar competencias anteriores antes de republicar.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-11-06-mix-atingido-total-sobre-meta"></a>

### 2026-11-06 — "% Mix Atingido": total ÷ meta no card e no Resumo

**Resultado registrado:** Card (`render_kpis_principais`): % grande = `kpis["perc_ating_valor"]` (total ÷ meta MIX); "Projeção:" = `projecao ÷ meta_mix`; rótulo "📊 % Mix Atingido" (também no estado sem meta); saiu o rodapé "Total vendido: X% da meta MIX", que passaria a repetir o número grande.

- **Respostas do usuário (2026-11-06):** projeção do card volta a total ÷ meta; Resumo alinhado ao card mantendo o que falta por produto; "Falta para Meta" segue a regra — "atingimento em valor do total MIX não significa que atingiu a meta, e por isso criei essa ponderação".
- **A cor do % segue o total.** Consultor com o total a 114% e CLT pendente vê o % em verde ao lado de "Falta para Meta" pendente. É a leitura pedida: volume no card, veredito ao lado.
- **Texto do Resumo trocado de "da meta MIX atingida" para "do MIX atingido"**, alinhado ao nome do card: com o % do total, "114% da meta MIX atingida" ao lado de ⚠️ pendente se lia como contradição.
- `avaliar_regra_mix(...)["perc"]` continua calculado e exibido na coluna "Atingimento MIX %" da Performance do time (aba Gestão), que não fez parte do pedido.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-11-24-python-security-soupsieve-tornado"></a>

### Segurança Python — 24/11/2026

#### Escopo autorizado
Atualizar dependências vulneráveis, testar e avaliar a preparação para deploy. Não há alteração de regras de negócio, RLS, cache, dados ou entrypoint; nenhuma implantação foi feita.

#### Research e plano
Foram lidos AGENTS, índice, arquitetura, regras de negócio, convenções, RPI, colaboração e orquestração. A autorização explícita do usuário cobre as atualizações e a execução dos testes, preservando trabalho existente. Alterações limitadas às constraints e ambientes Python ativos: Soup Sieve3.0.4→4.1.3 no legado e Tornado6.6→6.6.1 nos dois ambientes.

#### Decisões
A constraint de Soup Sieve foi acrescentada ao requirements-security.txt para impedir a volta da versão afetada em instalações opcionais/legadas. Isso não instala Soup Sieve no .venv canônico, onde ele estava e continua ausente. Instalações com --no-deps evitaram movimentar pacotes não relacionados; pip check aprovou os ambientes. A existência do venv legado foi preservada, sem removê-lo ou desativá-lo unilateralmente.

#### Validação
- .venv:1918 testes passaram (rede bloqueada pelo runner externo), Ruff limpo e sintaxe de72 arquivos aprovada.
- .venv/venv:pip check passou e Tornado6.6.1 confirmado.
- venv:Soup Sieve4.1.3, BeautifulSoup4.14.3 e nbconvert7.17.2 validados; seletores respeitam limite de template, iframe é filho normal e notebook viraHTML sem executar células ou acessar rede.
- Não existe build/empacotamento Python configurado na raiz; sintaxe e testes não são descritos como build de distribuição.

#### Limitações e handoff
Sem commit/push/deploy ou confirmação em produção. Python Ubuntu, locks completos e ambientes aposentados permanecem frentes distintas. Evidências externas:work/remediation-2026-11-24/python/results.json no workspace da conversa. Atualizar o contexto do projeto com estes resultados ao integrar a mudança.

- A constraint de Soup Sieve foi acrescentada ao requirements-security.txt para impedir a volta da versão afetada em instalações opcionais/legadas. Isso não instala Soup Sieve no .venv canônico, onde ele estava e continua ausente. Instalações com --no-deps evitaram movimentar pacotes não relacionados; pip check aprovou os ambientes. A existência do venv legado foi preservada, sem removê-lo ou desativá-lo unilateralmente.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-11-26-cobranca-consignavel-erro-nao-vira-zero"></a>

### 2026-11-26 — Cobrança Consignável: erro de leitura não vira zero

**Resultado registrado:** `_fetch_cobranca_consignavel` não captura mais a exceção: a falha sobe (o `_paginar_keyset` já retenta o 57014) e o `st.cache_data` não a guarda.

- **Status em vez de deixar a exceção subir até o `app.py`.** Lá a exceção descarta a Reconquista inteira (`dados_reconquista = None`), e liga e promessas sumiriam junto (decisão do usuário, 26/11/2026).
- **`aplicar_rls` fica fora do `try`.** Uma falha do RLS não é "erro de leitura" e continua sendo tratada como antes.
- **Sem estado "não importada".** O frame sai de `v_contratos_dashboard`, então mês sem proposta é zero legítimo.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-11-26b-performance-cancelados-materialized"></a>

### 2026-11-26 — Performance do banco: cancelados com `paga` MATERIALIZED e índice sem uso

**Resultado registrado:** Diagnóstico pelo `pg_stat_statements` (desde 15/10/2026), por `pg_stat_user_tables` e `pg_stat_user_indexes`, por EXPLAIN ANALYZE e pelos advisors. Banco com 146 MB (era 68 MB em julho), cache hit de 100% e nenhum arquivo temporário gerado pelas queries do dashboard.

- **A causa da função de cancelados é o cache de plano do plpgsql, não só a estimativa errada.** Na mesma conexão, as 5 primeiras chamadas usam plano custom (cerca de 100 ms aquecido). A partir da 6ª, o plpgsql adota o plano genérico, que inlina o `paga` e faz nested loop com um range scan de pagos POR cancelado. A conexão fica presa nisso: 3,3–4,1 s por chamada. Como as conexões do PostgREST duram dias, quase toda chamada em produção cai no genérico. Com `MATERIALIZED`, o genérico fica estável em 50–80 ms.
- **O cruzamento de recuperação é a condição, não a causa.** O `redig` (redigitação, cancelado × cancelado) custa cerca de 5 ms. O `matches` (cancelado × pago) é onde o plano ruim se manifesta. A regra não mudou.
- **Índice novo não é a alavanca.** Os 13 avisos de FK sem índice estão em tabelas de importação que são apagadas e reinseridas: o índice só aumentaria a escrita. As milhões de leituras sequenciais em `consultores`/`lojas`/`regioes` são em tabelas com até 478 linhas, e ler tudo é o plano certo.
- **`v_contratos_dashboard` não tem problema de plano.** A página aquecida leva 30–46 ms. A média alta (175–539 ms) vem da conexão fria (cerca de 650 ms na 1ª query) e da disputa de CPU com a função de cancelados.
- **Descartado: modalidade inline nos wrappers `_json`.** Ganho medido de cerca de 45 ms aquecido e nenhum ganho com a conexão fria (o custo frio está na função interna). Não paga uma terceira cópia da regra de modalidade que a 135 evitou de propósito.
- **Adiado: filtro de linha inalterada no `fn_admin_import` para `produtos` / `produtos_modalidade_periodo`.** A importação de Tabelas roda cerca de 12 vezes em 42 dias, então a invalidação de planos é rara. Além disso, o angry-man confere `qtdGravadas !== versoes.length`, e pular linhas inalteradas faria essa conferência acusar erro.
- **`SET statement_timeout` mantido na 149**, embora seja ineficaz, para a migration mudar uma coisa só.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-11-27-supervisor-nome-cru-fora-do-excluir"></a>

### 2026-11-27 — Supervisor por nome cru fora do `excluir_supervisores`

**Resultado registrado:** **Diagnóstico.** Os ledgers e a foto `supervisores` grafam o nome em caixa alta. `consultores` tem 5 cadastros dela, um por loja. Dois estão em caixa mista (`Djane Maria…`), entre eles o de HELP BONSUCESSO, criado pela carga de contratos em 10/11/2026. Em 11/2026 os 27 contratos dela na `v_contratos_dashboard` vêm com essa grafia. De 06 a 11/2026 ela é a única supervisora com grafia de contrato diferente da do ledger.

- **Corrigir o código, não o cadastro.** A chave única de `consultores` é `(nome, loja_id)` e diferencia caixa. A carga de contratos cria o cadastro com a grafia do arquivo, então renomear a linha de BONSUCESSO só faria a próxima carga criar outra linha `Djane…`, com os contratos divididos entre as duas. Em COPACABANA NOVA o rename colide com um cadastro em caixa alta que já existe, e resolver isso exige fundir os cadastros, o que apaga uma linha. A regra da 144 (comparar sempre por nome normalizado) é a defesa que dura.
- **Helper canônico em vez de normalização inline.** Onde o formato permitia, a troca foi por `excluir_supervisores` ou `contar_consultores`, e não por mais uma cópia de `set(normalizar_nome(...))`. Os sets locais nasceram justamente de cópias da regra que pararam no `strip`.
- **Contagem continua por grafia crua.** `contar_consultores` conta `CONSULTOR.unique()` sem normalizar. Uma mesma pessoa com duas grafias no mesmo recorte conta duas vezes. Esse comportamento já existia e ficou fora do escopo; está registrado como follow-up.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-11-27b-cargo-acompanha-transferencia"></a>

### 2026-11-27 — O cargo acompanha a transferência, e o nome nasce canônico

**Resultado registrado:** **Diagnóstico — cargo.**

- **Decisões do usuário (2026-11-27):**
- o cargo acompanha a transferência (contra bloquear e exigir um tipo novo);
- recusar a planilha inteira (contra pular o par e avisar);
- corrigir as duas cargas (contra trigger ou índice único normalizado);
- renomear só o cadastro seguro (contra fundir os duplicados).
- **Sem sucessão implícita na transferência.** A `PROMOCAO` encerra o antecessor porque declara isso. Uma transferência não declara nada sobre quem estava no destino, então destino ocupado vira pendência, não fechamento silencioso.
- **`LOJA_COM_SUPERVISAO_MANUAL` também recusa.** A decisão falava da mesma pessoa em outra loja. O caso simétrico (outra pessoa `MANUAL` na loja, ausente da planilha ali) produz o mesmo estrago, duas cadeiras ocupadas, e entrou junto. Custo: uma planilha que coloca supervisor novo numa loja cujo `MANUAL` não foi encerrado passa a ser recusada até o encerramento explícito.
- **Duplicatas existentes não mudam de linha na 154.** Entre duas linhas que casam pelo nome normalizado, a de grafia idêntica ao HC vence, e é a que a 144 já atualizava.
- **Grafia canônica preserva acento.** É nome exibido. A chave de busca continua sendo `fn_normalizar_nome`/`normalizeHeader`.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-11-27c-diagnostico-renderizacao"></a>

### 2026-11-27 — Diagnóstico da renderização do dashboard (medido)

**Resultado registrado:** O app foi executado headless (`AppTest`), com o login injetado em `session_state` e `app.py` rodando dentro de um wrapper com `cProfile`.

- **O gargalo de interação é CPU pandas no servidor, não rede nem cache.** O Streamlit reexecuta o script inteiro a cada clique, e o bloco de prioridades roda antes do despacho da aba, então nenhuma aba escapa dele.
- **`_perf_view_label`**: no `AppTest` o `sac.segmented` devolve o default, então a view de Pontuação só foi alcançada com um patch do `sac.segmented` no wrapper do harness.
- **Provável código morto:** `aplicar_tema` usa `st.markdown("<script>…")` para setar `html[data-theme]`, e script em `st.markdown` não executa. A única regra que depende disso é `html[data-theme="dark"] .mg-badge-gestor`. Precisa ser confirmado no navegador.

**Continuidade:** Ver os pontos de continuidade ao final.

## Continuidade a revalidar

Os itens abaixo ficaram sem encerramento explícito nas fontes lidas. Não são tarefas automaticamente autorizadas: conferir código, registros posteriores, aplicação e deploy antes de executá-los. Itens expressamente encerrados ou revogados foram retirados desta lista e indicados na síntese.

- Publicar as correções somente pelo processo de deploy autorizado e validar fluxos autenticados no destino. — Origem: [2026-11-03](#2026-11-03-python-security-environments).
- Confirmar runtime efetivo do provedor; atualização local não comprova implantação em produção. — Origem: [2026-11-03](#2026-11-03-python-security-environments).
- Perguntar se a coluna "Atingimento MIX %" da Performance do time deve seguir o card (total ÷ meta) ou ficar ponderada. — Origem: [2026-11-06](#2026-11-06-mix-atingido-total-sobre-meta).
- `_fetch_faixa_acelerador` ainda captura a falha e devolve rótulo vazio, também cacheado (6h/24h). O efeito é "sem faixa", e não uma faixa errada, mas o motivo citado (migration 066 não aplicada) está obsoleto. — Origem: [2026-11-26](#2026-11-26-cobranca-consignavel-erro-nao-vira-zero).
- O subtítulo do card ("Contrato Novo · BMG · propostas pagas") não menciona o REFIN, que conta desde a migration 130. — Origem: [2026-11-26](#2026-11-26-cobranca-consignavel-erro-nao-vira-zero).
- Confirmar com o negócio: 3 contratos de `COBRANÇA CONSIGNAVEL - NOVO` em 10/2026 vieram com bruto ≠ base e entraram pelo VLR BRUTO (+R$ 13.302,26). A migration 130 supunha bruto = base nessas tabelas. — Origem: [2026-11-26](#2026-11-26-cobranca-consignavel-erro-nao-vira-zero).
- Confirmar com o negócio: 11/2026 tem só 1 contrato pago até 25/11. O último cadastro nas tabelas da modalidade foi em 09/11, e desde 15/10 não surgiu tabela com nome parecido. — Origem: [2026-11-26](#2026-11-26-cobranca-consignavel-erro-nao-vira-zero).
- Medir a média do wrapper de cancelados no `pg_stat_statements` alguns dias depois. — Origem: [2026-11-26](#2026-11-26b-performance-cancelados-materialized).
- Custo de conexão fria (cerca de 650 ms) e CPU instável são limites do Nano: o upgrade para Micro segue recomendado. — Origem: [2026-11-26](#2026-11-26b-performance-cancelados-materialized).
- Atualizar `configuracao/Supervisores.xlsx` (angry-man): MARYANE em HELP RAMOS e DJANE em HELP BONSUCESSO (pré-requisito declarado na 152). Com a planilha antiga, o próximo import reabre os pares velhos em `current_date`. — Origem: [2026-11-27](#2026-11-27-supervisor-nome-cru-fora-do-excluir).
- Validação 3 da 152 (universo de consultores do Caderno 11/2026) no fechamento. Mês em aberto não se rematerializa. — Origem: [2026-11-27](#2026-11-27-supervisor-nome-cru-fora-do-excluir).
- angry-man: normalizar o nome do consultor na entrada da carga de contratos, para não criar cadastro duplicado só por caixa. — Origem: [2026-11-27](#2026-11-27-supervisor-nome-cru-fora-do-excluir).
- Avaliar se `contar_consultores` deve deduplicar por nome normalizado (mesma pessoa com duas grafias no recorte). — Origem: [2026-11-27](#2026-11-27-supervisor-nome-cru-fora-do-excluir).
- **Validar as funções da 153 antes de aplicar.** A execução do teste via MCP (transação com ROLLBACK) foi recusada pelo usuário. O script de teste fica no scratchpad da sessão, para rodar no SQL Editor. — Origem: [2026-11-27](#2026-11-27b-cargo-acompanha-transferencia).
- Aplicar 153 e 154 (precisa do OK do usuário para cada uma). Mesmas assinaturas, sem redeploy da Edge Function. — Origem: [2026-11-27](#2026-11-27b-cargo-acompanha-transferencia).
- Release do angry-man com as mensagens novas. Sem ela, a tela mostra o texto genérico, mas o banco já recusa/aplica certo. — Origem: [2026-11-27](#2026-11-27b-cargo-acompanha-transferencia).
- Atualizar `configuracao/Supervisores.xlsx` (MARYANE em RAMOS, DJANE em BONSUCESSO). Depois da 153, a planilha antiga é recusada. — Origem: [2026-11-27](#2026-11-27b-cargo-acompanha-transferencia).
- Gerador × template publicado do `pontos_modelo`: o gerador tem a linha `CARTAO GOV`, que o arquivo publicado não tem. Deriva anterior, deixada de fora deste trabalho. — Origem: [2026-11-27](#2026-11-27b-cargo-acompanha-transferencia).
- Decisão do usuário sobre o que otimizar (lista priorizada na conversa de 27/11). — Origem: [2026-11-27](#2026-11-27c-diagnostico-renderizacao).
- Cancelados 4–9 s contra ~190 ms ontem: conferir `pg_stat_statements` (follow-up já aberto na [2026-11-26b](2026-11-consolidado.md#2026-11-26b-performance-cancelados-materialized)). — Origem: [2026-11-27](#2026-11-27c-diagnostico-renderizacao).
- Medição no navegador (Playwright) exige baixar o Chromium (~117 MB). Não feito, porque instalar depende de OK. — Origem: [2026-11-27](#2026-11-27c-diagnostico-renderizacao).
- > Seção anexada ao fim (append-only). Detalhes em > [2026-12-02](2026-12-02-rerun-prioridades-e-refresh-admin.md). — Origem: [2026-11-27](#2026-11-27c-diagnostico-renderizacao).
- **Decisão do usuário:** itens 1 e 2 (prioridades e `excluir_supervisores`) e o botão "Atualizar Dados" só para admin, com limpeza seletiva. Feitos. — Origem: [2026-11-27](#2026-11-27c-diagnostico-renderizacao).
- **Cancelados:** no banco, cerca de 205 ms. O excedente está entre o PostgREST e o cliente (Nano + região). Sem regressão da 149. — Origem: [2026-11-27](#2026-11-27c-diagnostico-renderizacao).
- **Medição no navegador:** feita, com o Chromium baixado. — Origem: [2026-11-27](#2026-11-27c-diagnostico-renderizacao).
- **`aplicar_tema` / `data-theme`:** segue pendente. — Origem: [2026-11-27](#2026-11-27c-diagnostico-renderizacao).
