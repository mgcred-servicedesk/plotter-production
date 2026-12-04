# Histórico de outubro de 2026

Outubro reuniu 32 registros sobre fechamento, fontes da Reconquista, metas e infraestrutura dos importadores.

## Decisões e resultados a conservar

- Correções do fechamento usam a data de origem e as lojas canônicas. Foto cadastral e ledger concordarem não prova que ambos representam o fato correto.
- A liga do banco passou a definir a apuração oficial da Reconquista sem defasagem. Liga não importada é ausência de carga, não zero nem fallback silencioso.
- Promessa Diária conta o fluxo elegível no mês de `dt_promessa`. Retorno INSS é informação adicional; flags desconhecidas rejeitam a carga.
- A Carteira Elegível substitui a base anterior a partir da vigência definida. Leads sem consultor resolvido ou em nome de supervisor continuam disponíveis para distribuição.
- Promessa já realizada e carteira a trabalhar têm atribuições diferentes. Não aplicar automaticamente a exclusão de supervisor de uma à outra.
- O filtro de estorno pós-pagamento foi descartado. Casos CANCELADO entre pagos permanecem para investigação humana.
- Cobrança Consignável tem corte temporal e regra de origem do valor; REFIN usa VLR BASE, sem incluir saldo quitado como nova produção.
- Portabilidade usa taxa própria desde 10/2026 quando cadastrada; ausência mantém o alias e gera diagnóstico, não zera produção.
- Modalidade NORMAL/FLEX é versionada pelo mês do cadastro, com fallback apenas para versões anteriores e depois para o cadastro disponível.
- A regra adicional de CONSIG NOVO com prazo menor que 96 é uma decisão de negócio distinta da modalidade versionada.
- IPV do Prestamista usa razão de somas por competência e a fonte específica; não presumir que Adesão corresponde ao id de contratos.
- MIX exige atender o total e cada produto. A loja principal evita somar metas de várias lojas para uma pessoa.
- A meta mensal individual permanece integral em admissão/desligamento; isso não define sozinho o denominador do ritmo.
- Headcount e vínculo devem participar mesmo sem venda. Mês globalmente sem dado é lacuna; recorte vazio em base presente pode representar zero.
- O desktop Angry-man passou pelo mesmo backend da web; retirar a chave do aplicativo e rotacionar uma chave exposta são ações diferentes.
- Nome normalizado foi unificado entre SQL e Python, incluindo acento, pontas e espaços internos. CNC 13º deve ficar separado do CNC.
- Backups exigem responsável, retenção e teste de restauração; chave de API não substitui credencial PostgreSQL.

## Encadeamentos encerrados ou substituídos

- A proposta de excluir estornos e sua migration nunca aplicada foram revogadas; a numeração 130 foi reutilizada para Cobrança Consignável.
- FDR Liga tem registro posterior de validação em produção em 21/10, após banco e dashboard.
- A importação da Carteira Elegível de outubro tem confirmação posterior em 26/10.
- A primeira e a segunda etapas de Performance possuem registros próprios de implementação; as etapas seguintes não devem ser presumidas concluídas.
- Aplicação no banco, distribuição do instalador e publicação do dashboard são estados separados.

## Registros compactos e rastreabilidade

Cada seção corresponde a um original guardado no [backup integral](../../archives/progress-originais-2026-12-04.zip). Resultados são históricos; conferir aplicação, deploy e pendências no ambiente responsável. As regras operacionais estão nos [documentos de domínio](../README.md).

<a id="2026-10-01-previsao-de-transferencia-bloqueia-setembro"></a>

### 2026-10-01 — A previsão de transferência da 087 bloqueou o fechamento de setembro

**Resultado registrado:** Guarda da 105 reproduzida fora do banco e conferida contra `fn_contar_pagamentos_sem_vinculo_origem(9, 2026)`: **164, bate exato**. São **R$ 347.089,55** (2,6% do `monthlyPaidTotal`) em 8 pessoas e 4 causas. `overlappingEligibleDays` está em 0 — o bloqueio é inteiro da origem.

- **A 116 não vê esse erro, e não é falha dela.** Para CAMILLY e ANA CLARA foto e ledger *concordam* — o ledger copiou a foto. O detector compara os dois e não vê nada; quem viu foi a guarda da 105, que compara o ledger com a **produção**. As duas superfícies não são redundantes, e este caso é a prova. Fica o follow-up de uma sexta checagem na 116.
- **Depois da 124 o detector passa de 3 para 4 divergências, e isso é ganho.** GISELLE sai (foto e ledger passam a concordar), CAMILLY e ANA CLARA entram. O erro sai do ledger, onde falsificava o denominador em silêncio, e vai para o detector, que é onde pergunta aberta deve morar.
- **`DELETE` na janela prevista, não fechamento** — mesmo argumento da 121. Fechar afirmaria "esteve nesta loja de 01/09 até X", o oposto do medido, e manteria peso no denominador da loja errada; `chk_cv_vigencia_ordem` nem admite duração zero.
- **`MANUAL` na janela reaberta** — a 087 apaga `origem LIKE 'BACKFILL%'` e preserva ETL/MANUAL (razão da 118). Reaberta como `BACKFILL_PRODUCAO`, um rebuild futuro com a foto ainda velha recriaria exatamente a previsão que a 124 desfaz.
- **A 124 não toca em `consultores`.** A foto é produto da carga de HC (094/095): corrigir `loja_id` ali seria desfeito na carga seguinte. O conserto durável é no `HC_Colaboradores`.
- **A 124 não decide o destino de VICTOR.** O cadastro dele em HELP SÃO JOÃO DE MERITI (criado 23/09, zero produção lá) pode ser transferência real sem produção ainda, ou ADE errada como na 121. A migration afirma só o que a produção prova: em 03 e 04/09 ele estava em COPACABANA NOVA. A 116 segue reportando-o.
- **A 124 + a 106 não desbloqueiam setembro.** Levam de 164 para **3**, e os três restantes dependem de veredito da operação, não dos dados. Agosto, sim, fica em 0 só com a 106.
- **Agosto também estava bloqueado** (17, todos de Iluara) e os snapshots publicados são de **02/09**, anteriores às 8 janelas fechadas retroativamente na carga de HC de 23/09. As duas competências voltam juntas — é o follow-up aberto no registro de 2026-09-23f.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-02-reconquista-liga-apuracao-oficial"></a>

### 2026-10-02 — Reconquista: liga do banco vira a apuração oficial

**Resultado registrado:** **Migration 127**: tabela `reconquista_liga`, por `periodo_id`, guardando `qtde` 1 e 0; bloqueio explícito de acesso direto, igual à 093;

- **Sem defasagem na liga.** O banco conta pelo mês da reconquista (maciça). Das 118 contabilizadas em 09/2026:
- 36 não existem no export;
- as 82 restantes têm `dt_fim` entre 03 e 08/2026.
- Aplicar a defasagem do export à liga deslocaria o prêmio de mês.
- **Sem conversão no card de liga** (decisão do usuário). A liga não traz a base total. Dividir pelos elegíveis do export misturaria duas bases diferentes.
- **Liga ausente vira `LIGA_NAO_IMPORTADA`, não zero, e não volta à regra antiga.** A faixa do acelerador não é calculada nesse caso, porque sairia "0 a 2" com cara de certa. Falha de leitura vira `LIGA_ERRO`, pelo mesmo motivo.
- **"Não importada" é decidido antes do RLS.** Liga importada que o recorte esvazia é zero legítimo (`LIGA_OK`).
- **Atribuição pelo arquivo da liga**, não pelo export: há propostas que só existem na liga, e em divergência o prêmio segue o que o banco contabilizou.
- **`qtde = 0` é guardado.** O analítico lista essas propostas para conferência com o banco (decisão do usuário).
- **`montar_acelerador_por_consultor` ganhou um parâmetro opcional** em vez de uma função paralela. A regra de universo e supervisor continua num lugar só.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-02b-angry-man-sem-service-role"></a>

### 2026-10-02 — angry-man: desktop sem a chave service_role (Fase A)

**Resultado registrado:** O desktop passou a usar **o mesmo caminho de dados da web**: login pela Edge Function `auth-login`, que barra quem não é admin/gestor no servidor; leitura com a chave anon + RLS;

- **Por que não um backend próprio para o desktop?** A web já roda em produção com as Edge Functions e a lista fechada de RPCs. Reaproveitar o caminho elimina a diferença que escondia bugs: RPC nova sem registro no mapa só falhava na web.
- **Metas:** a `fn_admin_import` faz DELETE + INSERT na mesma transação. O "apagar o mês e falhar o insert" do desktop deixa de existir para o primeiro lote. Os lotes seguintes (acima de 1000 metas no mês) ainda são chamadas separadas; follow-up no item 3 da revisão.
- **Regras de escrita conferidas:** a anon tem GRANT de UPDATE em `usuarios`, `contratos` e `metas`, mas as policies exigem `obter_perfil_atual()`, que vem de uma variável de sessão (`app.current_user_perfil`). Nenhuma função exposta a define, então a anon não escreve nessas tabelas.
- **Mudança de comportamento no desktop:**
- a sessão expira em 8h;
- o desktop depende das Edge Functions;
- supervisor/gerente não entram mais (antes era bloqueio só na tela).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-05-carga-retroativa-setembro-2025-bloqueia-produtividade"></a>

### 2026-10-05 — A carga retroativa de 09/2025 bloqueou a produtividade individual

**Resultado registrado:** **129 aplicada.** 25 janelas ajustadas e 3 criadas, com as regras de fronteira da 087 (entrada/transferência no 1º contrato, saída no fim do mês do último). A guarda de origem compara a loja canônica (`coalesce(sucessora_id, id)`) dos dois lados.

- **Guarda por loja canônica, não ledger em PDV/HELP sobreposto.** O rótulo alterna por lote; sobrepor janelas acenderia `overlappingEligibleDays` e contaria o dia duas vezes.
- **Origem das linhas ajustadas preservada; criadas como `BACKFILL_PRODUCAO`.** São inferência de produção — um rebuild hoje as recriaria idênticas. `MANUAL` mudaria o peso no `fn_headcount_ponderado` (sem piso de 50%).
- **O Caderno de 10/2025 foi republicado** (o de 2026-08-31 foi sobrescrito): o headcount ponderado de outubro muda com as fronteiras corrigidas.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-06-estorno-pos-pagamento-fora-da-producao"></a>

### 2026-10-06 — Estorno pós-pagamento fora da produção

Proposta revogada pelo registro posterior de 06/10: estorno CANCELADO entre os pagos continua contando e exige investigação humana. A migration de estorno não foi aplicada; a numeração 130 passou à Cobrança Consignável. As tarefas de aplicar o filtro de estorno foram canceladas.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-10-06b-cobranca-consignavel-tabelas-e-corte"></a>

### 2026-10-06 — Cobrança Consignável: tabelas do banco + corte em 08/2026

**Resultado registrado:** Migration 130 (não aplicada; base = view da 067): `fn_eh_cobranca_consignavel_por_valor`: sinal de valor da 067 + corte de pagamento a partir de 01/08/2026; `fn_eh_tabela_cobranca_consignavel`: reconhece as tabelas pelo nome;

- **Critério misto (decisão do usuário).** Antes de 05/10 houve propostas da modalidade em tabelas normais, que só o sinal de valor reconhece.
- **REFIN produz no VLR BASE (decisão do usuário).** O VLR BRUTO do refin inclui o saldo quitado do contrato anterior.
- **Reconhecimento pelo nome da tabela, não por coluna nova em `produtos`.** O usuário não escolheu. Evitei criar estrutura; o custo é que uma tabela com outro nome exige `CREATE OR REPLACE` da função.
- **09/2025 muda (mês fechado), por exceção.** A inflação nasceu da carga retroativa de 05/10/2026; a correção devolve o mês ao valor de antes da carga. O usuário pediu a correção explicitamente.
- `fn_eh_cobranca_consignavel` (067) foi mantida e virou o núcleo do sinal de valor, então não sobra função morta.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-06c-estorno-conta-de-proposito"></a>

### 2026-10-06 — Estorno pós-pagamento: filtro descartado, conta de propósito

**Resultado registrado:** Apagado o arquivo da migration 130 de estorno (`130_estorno_pos_pagamento_fora_da_producao.sql`). Ela nunca foi aplicada, e `fn_eh_estorno_pos_pagamento` não existe no banco.

- **Por que não filtrar:** a linha contando como pago é sinal de que a proposta saiu da ordem natural. O usuário prefere que uma pessoa investigue a deixar uma regra esconder o caso.
- Consequência aceita: a apuração manual por `status_banco = 'EM ANÁLISE'` fica abaixo do dashboard pelo valor desses casos. Em out/2026 é o contrato 3011756, R$ 771,01.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-07-retry-57014-rpcs-json"></a>

### 2026-10-07 — Retry de statement_timeout nas RPCs *_json

**Resultado registrado:** `_executar_rpc(nome, params)` em `loaders.py`: mesmo contrato de `_executar_pagina`. Só retenta 57014, usa as esperas de `_TENTATIVAS_PAGINA` (0 / 1,5 / 4 s), não reduz lote e deixa o último erro subir.

- **Retry em vez de otimizar SQL:** a reexecução cai num backend já aquecido (~100 ms). Isso resolve a causa provável sem migration.
- **Pior caso de latência:** 3 × 8 s + 5,5 s de espera ≈ 30 s antes do erro subir. Aceito pelo mesmo critério da paginação: timeout persistente é banco degradado e tem que aparecer.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-08-digitacao-ultimo-dia-outros-portabilidade"></a>

### 2026-10-08 — Digitação do Último Dia: fim do OUTROS e Portabilidade separada

**Resultado registrado:** Diagnóstico: OUTROS = CLT (BMG/C6, R$ 74.622,75) + ANT. DE BENEF. (HELP, R$ 18.061,25). O `TIPO_TO_CATEGORIA` de `angry-man/src/services/import-produtos.ts` não conhece os nomes novos e grava `categoria_id = NULL` a cada import (última: 07/10), desfazendo a 061. Pagos/análise/cancelados se recuperam pelo fallback do app; a RPC da digitação não trazia o tipo.

- **Opção 2 (contorno no dashboard) por decisão do usuário**; corrigir o angry-man fica para depois. Enquanto não for corrigido, qualquer RPC SQL que agrupe por `categorias_produto` sem fallback por tipo repete o problema.
- **`tipo_produto` só sem categoria** — não aumenta a granularidade da RPC e não aciona `eh_emissao` (lê `TIPO_PRODUTO`) em linhas já categorizadas.
- **Separação só neste quadro** (escopo pedido); rótulos `CONSIGNADO` e `PORTABILIDADE`, em maiúsculas como as demais colunas do pivot.
- Ordem de deploy livre: app novo tolera a RPC antiga e vice-versa.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-08-import-contratos-timeout"></a>

### 2026-10-08 — Import de contratos estourando statement_timeout

**Resultado registrado:** Diagnóstico: upsert de 1000 contratos via `fn_admin_import` custava ~1,6s sozinho (UPDATE non-HOT mantendo os 14 índices de `contratos`, mesmo para linhas idênticas); 4 lotes em paralelo na CPU Nano → 4-8s, acima do teto de 8s do `authenticator`. pg_stat_statements já mostrava máx. 7,5s antes do incidente.

- **Filtro só em contratos** — as outras 7 tabelas da whitelist têm trigger `atualizar_updated_at`; pular o UPDATE deixaria de bumpar `updated_at`, que `loaders.py` usa como desempate.
- **`count` continua sendo o tamanho do lote** (o app soma `data.length` como processados); a chave nova `alterados` traz o que foi de fato gravado. A Edge Function hoje a ignora.
- **30s vale para o dashboard também** — ele usa a mesma chave `service_role`. Aceito para destravar; revisitar depois da 133 e do lote menor (talvez voltar a 8s).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-08-portabilidade-taxa-propria"></a>

### 2026-10-08 — Portabilidade pontua pela taxa própria (≥ 10/2026)

**Resultado registrado:** Python: a partir de `DATA >= 2026-10-01`, Portabilidade usa a linha `PORTABILIDADE` do período; sem a linha, mantém o alias por banco e denuncia em `portabilidade_sem_pontuacao` (aviso no expander de admin).

- **Trava de vigência além do EXISTS** — 03/2026 e 04/2026 têm linha `PORTABILIDADE = 1,0` (importada, nunca consumida). Só o EXISTS reescreveria esses meses (hoje iguais porque CONSIG_BMG/C6 também eram 1,0 — coincidência, não garantia).
- **Sem linha → alias, não zero** — espelha o saque Gov.
- **Banco não mapeado também pega 0,5** — "qualquer banco" (antes ficava com 0).
- **`PRODUTO PTS` da planilha de Tabelas não foi tocado** — o importador ignora a coluna desde 2026-09-09.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-08-prestamista-cnc"></a>

### 2026-10-08 — Seguro Prestamista CNC (IPV)

**Resultado registrado:** Migration 134: `prestamista_cnc` (por período, deny para anon/authenticated), `v_prestamista_cnc`, `fn_importar_prestamista_cnc` (set-based, apaga e recarrega o período), `prestamista_cnc_meta` + `obter_meta_prestamista_cnc` (fallback temporal), seed 10/2026 = 80% / 60%.

- **Por período, não foto única** (usuário) — arquivo é acumulado do mês; histórico dos meses fechados fica.
- **Consultor vê o próprio IPV** (usuário), sem tabela.
- **Meta em tabela por período** (usuário), com `faixa_alerta` junto: o amarelo (60%) acompanha a meta se ela mudar.
- **IPV = soma/soma, igual ao BI** — seguro em proposta não elegível (não ocorre em 10/2026) entraria no numerador; não filtramos para bater com a fonte.
- **Não cruza com `contratos`** — Adesão = num_proposta, mas loja/consultor vêm do arquivo (mesmo racional da Liga).
- **Import set-based** (jsonb_to_recordset + LATERAL) em vez do loop da 127: ~1000 linhas no Nano.
- **IPV indefinido é None, não NaN** — NaN caía no vermelho do semáforo (pego por teste antes do commit).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-09-produtos-modalidade-periodo"></a>

### 2026-10-09 — Modalidade NORMAL/FLEX versionada por tabela e mês

**Resultado registrado:** 135: tabela `produtos_modalidade_periodo` (PK `(produto_id, periodo_id)`, CHECK NORMAL/FLEX, `competencia` por trigger, índice `(produto_id, competencia DESC) INCLUDE (modalidade)`, RLS leitura ampla + GRANT SELECT anon/authenticated); funções `fn_modalidade_tabela` e `fn_modalidade_tabela_fallback`; `v_contratos_dashboard` + `modalidade`, `modalidade_fallback` no fim; wrappers `obter_contratos_em_analise_json` / `obter_cancelados_classificados_json` com as duas chaves; `fn_admin_import` com a tabela no `v_allowed` (resto byte a byte igual à 133 — md5 conferido contra produção).

- **Coluna extra `competencia` (fora do contrato inicial, aditiva).** `periodo_id` é uuid e não ordena; "última versão até o mês X" via join com `periodos` custaria O(meses importados) por contrato. Com a coluna, é uma sonda no índice. O trigger a preenche sempre (o importador não envia; valor enviado é sobrescrito) e falha com mensagem explícita se o `periodo_id` não existir.
- **View inline, não chamada de função.** Função SQL com subquery nunca é inlinada (com ou sem `SET search_path`). Medido em ~99k contratos: chamada de função SQL com SET ≈ 825 ms; subquery escalar ≈ 27 ms. A view replica a regra; as funções continuam canônicas (wrappers JSON, uso avulso). Paridade é o item 3 da validação da 135.
- **Caderno lê `v.modalidade`**, não `fn_modalidade_tabela(prod.id, …)` como pedia o enunciado: valor idêntico (`prod.tabela = v.produto`, chave única), custo ~30x menor sobre ~69k linhas/ano.
- **Wrappers JSON sem mexer no RETURNS TABLE.** `produto_id` vem por `LEFT JOIN LATERAL (… WHERE c.id = t.id OFFSET 0)` — nested loop pela PK, na ordem da função (EXPLAIN ANALYZE: 3.395 sondas, sem seq scan). `json_agg(record)` preserva a ordem das colunas; chaves novas no fim.
- **`modalidade_fallback` = TRUE também para `SEM TABELA`** e para `data_cadastro` nula (não veio do mês exato). Nunca NULL.
- **RLS de leitura ampla, não deny** (pedido do coordenador / angry-man): o importador lê a tabela com a chave anon para achar o último mês importado; deny silencioso faria todo mês parecer o mais recente.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-16-meta-mix-consultor-loja-principal"></a>

### 2026-10-16 — Meta MIX do consultor usa só a loja principal

**Resultado registrado:** Novo helper `metas_produto_loja_principal` (`kpis/gerais.py`), irmão de `metas_pontos_consultor`: recorta o pivot CONSULTOR para a linha da loja principal. `app.py` passa a usá-lo no recorte de um consultor, no lugar do pivot inteiro.

- **Bug tinha duas portas.** (1) Consultor com produção em duas lojas: `filtrar_metas_ui` deixa as duas linhas e `calcular_kpis_gerais` soma os componentes do MIX → meta dobrada; cards por produto também dobravam. (2) Gerente marca N lojas e depois o consultor: `filtrar_metas_ui` prioriza `ui_filtro_lojas`, então o MIX somava N lojas. Aqui os cards por produto estavam certos (filtram pelas lojas da produção) e contradiziam o card MIX.
- **Recorte no app, não em `filtrar_metas_ui`** — o filtro de sidebar serve também ao escopo LOJA, onde somar lojas é o correto.
- **Sem fallback** — loja principal indeterminada ⇒ frame vazio (meta 0), mesmo contrato de `metas_pontos_consultor`; os avisos existentes cobrem.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-16b-regra-mix-meta-por-produto"></a>

### 2026-10-16 — Regra do MIX: "meta atingida" exige cada produto

**Resultado registrado:** `avaliar_regra_mix` (`kpis/gerais.py`): função pura, fonte única da regra (atingida / parcial / pendentes / falta).

- **Respostas do usuário:** mínimo = 100% da meta do produto; atingida = total MIX **e** cada produto; os três quadros.
- **"Card Mix Geral" da pergunta era código morto.** `criar_cards_metas_produto` (`ui/kpi_cards.py`) só é reexportado pelo `app.py`, não é chamado. O quadro visível que dizia "✓ Meta Atingida" é o hero "Falta para Meta" — foi nele que a regra entrou. O código morto não foi tocado nem removido (sinalizado ao usuário).
- **Falta = max(falta no total, soma das faltas por produto)** — o excedente de um produto não cobre a falta de outro. Muda o valor do "Falta para Meta" e o "Necessário/dia" mesmo antes de algum produto bater, sempre que um produto passa da meta e outro não.
- **`kpis["gap_valor"]` não mudou** (Resumo Executivo segue no total); a regra é aplicada na renderização dos três quadros pedidos.
- **"+X acima"** do card atingido passou a usar `total - meta_mix`: o `gap_valor` é `max(0, …)`, então o texto antigo mostrava sempre +R$ 0.
- **`$` vira `&#36;`** no texto das faltas: duas moedas na mesma linha viram LaTeX no markdown do Streamlit.
- Usuário escolheu o card **📊 % Meta Atingida** e o percentual **pela regra** (excedente não compensa): `avaliar_regra_mix` ganhou `perc` = `(meta_mix − falta) / meta_mix`; atingida, o % real do total.
- Rodapé do card mostra "Total vendido: X% da meta MIX" enquanto a regra não fecha, para o número antigo não sumir sem explicação.
- **Decisão minha, a validar:** atingida, o card mostra o % do total (pode passar de 100%) em vez de travar em 100% — não há falta a compensar e o excedente fica visível.
- Dados 10/2026: empresa 45,0% (igual nos dois cálculos); Stella 100,8% → 79,4%; Rosiane 103,1% → 76,1%.
- +5 testes (20 em `test_regra_mix.py`); sabotagem (card voltando ao `perc_ating_valor`) derruba o teste do card.
- Resumo Executivo ("✅ Meta MIX atingida" pelo total) **não** foi alterado — usuário escolheu só o card.
- Caso que motivou: Bruna Moulaz (HELP ABOLICAO) — Consignado 161% fazia o total ler 106% e a projeção 202–247%, com CNC/CLT/FGTS abaixo.
- Usuário aprovou projetar **cada produto** com a mesma regra: `projetar_regra_mix` (`kpis/gerais.py`) = `avaliar_regra_mix` sobre a `projecao` de cada produto (a mesma dos cards por produto).
- Aplicado em: "Projeção:" (card % Meta Atingida), "Projeção Fim" e "Fecharemos…" (Para Onde), "Proj. MIX" (Resumo).
- **Ritmo:** produto projetado abaixo da meta ⇔ ritmo abaixo da meta diária restante. A frase "X% acima do necessário" (Para Onde) e a pill 🔥 (Resumo) passam a listar esses produtos quando existem — o ritmo total escondia o produto atrasado.
- **Decisão:** valor em R$ da projeção (card Pagos, "Projeção Fim") segue sendo a venda total prevista; só o % e as frases seguem a regra.
- Dados 10/2026 (Bruna): projeção 202,3% → 87,1%; ritmo abaixo em CLT e FGTS/Ant./13º (CNC projeta R$ 41,5K ≥ R$ 35K).
- +5 testes (27 em `test_regra_mix.py`); sabotagem (projeção só pelo total) derruba 4. Pendência "Fecharemos X% acima" **resolvida**.
- Observação: o Streamlit local (PID 8179, iniciado 10:18) não recarregou `resumo_executivo.py` — usuário viu o Resumo antigo; reiniciar o app.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-16c-reconquista-v3-promessa-diaria"></a>

### 2026-10-16 — Reconquista V3: Promessas saem da Promessa Diária do banco

**Resultado registrado:** **Migration 137**: tabela `reconquista_promessa`, por `periodo_id`, ADE única por período; deny explícito para anon/authenticated + REVOKE, igual à 127;

- **Contagem = `elegivel = true`, fluxo.** `PROMESSA` e `FDR E PROMESSA` contam (FDR = Fim De Relacionamento). Entram todas as promessas feitas no mês, inclusive as que depois efetivaram. `retorno_inss` não filtra: só vira insight.
- **Período = mês de `dt_promessa`, sem defasagem.** Mesmo racional da liga: a defasagem do export deslocaria a promessa de mês.
- **Flag desconhecida rejeita, não vira ELEGIVEL.** No export, NULL = ELEGIVEL era um interim. Aqui a flag é a própria conta, então um default inventaria promessas.
- **Duplicata bloqueia o import inteiro, sem `ON CONFLICT DO NOTHING`.** "Ficar a primeira" esconderia um arquivo inconsistente. Lote vazio também é recusado: com DELETE + INSERT ele apagaria o período em silêncio, e "não importada" já é um estado explícito do dashboard.
- **RPC recusa chave fora da lista fechada.** É a barreira de LGPD: um importador que passe a enviar `nu_matricula` falha alto, em vez de a coluna ser descartada em silêncio.
- **RPC set-based**, como a 134, e `elegivel` derivado na RPC (não no importador), para a regra ter uma fonte só.
- **Supervisor pelo cadastro, não pela coluna do arquivo.** Caso real: ERICA CRISTINA MARINS DA SILVA ROSA vem como supervisora no arquivo, mas não está no cadastro, então conta como consultora. Supervisor fica fora só da visão por consultor; na loja conta e é listado. Sem cadastro, a quebra por consultor é `None` (aviso), nunca montada com supervisores.
- **Badge pela liga GLOBAL, antes do RLS.** A liga pode atribuir a efetivação a outra loja. Cruzar com a liga já recortada daria falso "não efetivada" para o gerente. O cruzamento só expõe booleano + mês.
- **Falha da liga ⇒ badge "indisponível", nunca "não efetivada".** `promessas_efetivadas = None`, filtro "Efetivada" desabilitado.
- **`_liga_desde` lê período a período.** Em `v_reconquista_liga` o `co_adesao` é único só por período. Um keyset multi-período pularia linhas na virada de página, justamente o período mais antigo da ADE, que define `efetivada_ref`. Cada período reaproveita o cache de `_liga_periodo`, então o mês selecionado não custa request novo.
- **`efetivadas` → `promessas_efetivadas`** (`_totais_promessa_no_card`). Sem o rename, o `totais.update` sobrescreveria `totais["efetivadas"]`, a contagem da liga que alimenta o card de Efetivadas, o acelerador e a faixa agregada.
- **% com ponto no card** (`:.1f`), seguindo o padrão do módulo: `_card_contexto` troca "," por "." no card inteiro.
- **Constante própria `_PROMESSA_V3_INICIO`**, separada de `_LIGA_INICIO`, embora hoje coincidam: são regras diferentes e podem se separar. O card tem um ramo defensivo para esse caso.
- **"Clientes na esteira" e a coluna Promessas de Por Loja seguem do export neste ciclo.** Decisão do usuário: escopo fechado no card e na sub-aba nova.
- **Números de referência** (arquivo lido em 16/10/2026, antes do import):
- `descartadas` esperadas: 55 no import de 09/2026, 161 no de 10/2026.
- 50 das 216 ADEs não existem no export; 0 cruzam com a liga de 09/2026.
- O dashboard antigo mostrava 49 (set) e 86 (out) pelo export.
- `sem_consultor`: LETICIA VIEIRA GOMES @50151 (sem cadastro), LETICIA GONCALVES DA COSTA @49889 (2 ADEs; cadastrada em 49886) e ERICA @49820 (sem cadastro).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-16d-promessa-lead-sem-consultor-supervisor"></a>

### 2026-10-16 — Promessa Diária: lead sem consultor vai para o supervisor da loja

**Resultado registrado:** Migration 138 (`CREATE OR REPLACE VIEW`, coluna nova no fim): `v_reconquista_promessa.consultor_identificado = consultor_id IS NOT NULL`. **Não aplicada** — o usuário aplica pelo SQL Editor.

- **Por que coluna nova na view e não comparar `consultor` com `consultor_nome`?** — a view faz `COALESCE(con.nome, consultor_nome)` e o match é ILIKE: resolvido e não resolvido têm o mesmo texto. Sem o booleano não há como distinguir.
- **Classificar antes de excluir supervisor** — nome não resolvido na loja da promessa é lead da loja, mesmo que seja o nome de um supervisor de outra loja (caso LETICIA GONCALVES DA COSTA, supervisora de Mesquita, com promessas em 49889).
- **Supervisor = cadastro** (escolha do usuário), não a coluna do arquivo. Consequência: enquanto o cadastro de HELP ALCANTARA / CARREFOUR estiver invertido (ver business-rules § Promessa Diária), o lead sem consultor de 49820 vai para MARIANA DE OLIVEIRA RODRIGUES.
- **"Não identificado" = só sem cadastro na loja** — o usuário não marcou "consultor de outra loja/supervisor" como critério extra.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-16e-troca-supervisao-alcantara-carrefour"></a>

### 2026-10-16 — Troca de supervisão HELP ALCANTARA ↔ CARREFOUR (01/09/2026)

**Resultado registrado:** Migration 139 (não aplicada): dois `fn_aplicar_mudanca_supervisor(..., DATE '2026-09-01', 'REMANEJAMENTO')` + `origem = 'MANUAL'` nas janelas novas, numa transação. Bloco de validação no fim.

- **Corrige [2026-10-16d](2026-10-consolidado.md#2026-10-16d-promessa-lead-sem-consultor-supervisor):** lá ficou pendente "nome com ROSA em supervisores e consultores" — isso contraria a decisão do usuário de 18/08/2026 (migration 081: nome oficial SEM "ROSA", porque é o dos contratos/consultores). Fica sem "ROSA".
- **Migration e não planilha:** `fn_supervisores_replace` data o evento em `current_date`; setembro ficaria invertido.
- **MANUAL:** doutrina 113/117 — a planilha não desfaz correção humana. Custo: encerrar essas janelas depois exige REBAIXAMENTO/FIM explícito.
- **Sem efeito em ranking/média de consultor:** as duas são supervisoras antes e depois e a exclusão é por nome. Muda o mapa supervisor→loja a partir de 09/2026.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-16f-reconquista-carteira-elegivel"></a>

### 2026-10-16 — Reconquista: Carteira Elegível substitui o export (≥ 10/2026)

**Resultado registrado:** Migration 140 (não aplicada): `reconquista_elegivel`, a view com `consultor_identificado` e a RPC por período. As validações bloqueiam antes do DELETE (anomes ≠ período, ADE duplicada, flags desconhecidas, chave fora da lista). Deny + REVOKE na tabela e na view.

- **Carteira em nome de supervisor vai para "· a distribuir"**, não é excluída (escolha do usuário). Isso diverge de propósito da Promessa Diária: lá a promessa é fato consumado; aqui é lead a trabalhar, e excluir esconderia 152 leads (5%). O sufixo é diferente de "· sem consultor identificado" porque a linha cobre os dois casos.
- **Corte por data (`carteira_elegivel_vigente`) decide a sub-nav, não o status do import.** Assim 10/2026 sem arquivo mostra "não importada" em vez de ressuscitar as sub-abas do export congelado.
- **Loader fora de `carregar_reconquista`**: o card roda em todo rerun; a carteira tem cerca de 3 mil linhas e só a sub-aba precisa dela.
- **"Prometido" vale para qualquer linha da Promessa Diária** (elegível ou não): é ação feita sobre o cliente, não a conta do card.
- **Linha sem ADE fora do rodapé recusa o arquivo** (não só a linha). O usuário aprovou "recusar"; a lista de trabalho incompleta passaria despercebida.
- **Link só `https://`** vira link clicável (defesa contra `javascript:`).
- **Nada foi apagado.** O export, `carregar_reconquista` (parte export) e os renders de Por Loja/Detalhamento seguem, porque os meses ≤ 09/2026 usam. O card "Reconquista MG CRED" do angry-man fica sem uso; a remoção é decisão do usuário.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-21-fdr-liga-banco"></a>

### 2026-10-21 — Banco de Fim de relacionamento Liga

**Resultado registrado:** Migration nova com tabela propria, view `security_invoker`, RPC transacional e grants exclusivos de service_role.

- Competencia guarda a foto inteira, mesmo com datas de saida em meses diferentes. Os 90 dias sao o recorte da fonte, nao filtro dinamico.
- `qtde = 0` tambem fica no analitico; soma de `qtde` representa a conta do banco. Isso nao transforma FDR em Reconquista efetivada.
- Toda ADE repetida bloqueia o arquivo, inclusive linhas identicas; nenhuma primeira ocorrencia e escolhida silenciosamente.
- Nome de consultor usa igualdade sem diferenca de caixa em vez de `ILIKE` para nomes com `%`/`_` nao funcionarem como curingas.
- `franqueado` e opcional e preservado quando fornecido pelo importador.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-21-fdr-liga-dashboard"></a>

### 2026-10-21 — Analítico Fim de relacionamento Liga

**Resultado registrado:** Sub-aba própria com carregamento somente quando selecionada.

- O detalhe abre em Todas, preservando a conferência integral da foto (inclusive quantidade zero). O filtro permite ver cada situação.
- A competência pertence à foto. Datas de saída de meses anteriores permanecem no detalhe e não recebem novo recorte de 90 dias.
- As métricas representam o escopo completo do perfil; os filtros recortam o detalhe e o CSV. Não se alteram KPIs nem aceleradores.
- Não há corte artificial de vigência da sub-aba. Um mês sem carga recebe mensagem explícita, sem virar um zero de negócio.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-21-fdr-liga-validacao-producao"></a>

### 2026-10-21 — Validacao em producao de Fim de relacionamento Liga

**Resultado registrado:** Resultados remotos conferidos pelo orquestrador apos os testes locais: Migration `143_fim_relacionamento_liga.sql` aplicada com sucesso no projeto Supabase utilizado pelos dois repositorios. Edge Function `reconquista-rpc` versao 14 ativa com a RPC FDR na whitelist.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-21-supabase-grants-e-backup"></a>

### 2026-10-21 — Supabase: grants e planejamento de backup

**Projeto:** yesmihaeaqodtzqgjipv, compartilhado por Numeros_venda, angry-man e consumidores como bereshit.
**Estado:** pesquisa concluída; mudanças de permissões e implantação de backup pendentes. Nenhum grant, policy, dado ou configuração remota foi alterado nesta auditoria.

#### Mudança de 30/10/2026

O Supabase deixará de conceder automaticamente os privilégios usados pela Data API às novas tabelas public nos projetos existentes. Tabelas existentes preservam seus grants. Novos projetos, branches e reconstruções precisam de permissões explícitas. Grants controlam acesso ao objeto; RLS controla as linhas. service_role também precisa de privilégios SQL.

Fontes oficiais consultadas em 21/10/2026:
- https://github.com/orgs/supabase/discussions/45329
- https://supabase.com/docs/guides/api/securing-your-api

#### Evidências do banco em 21/10/2026

- 30 tabelas public, todas com RLS; 12 views, todas security_invoker=on.
- service_role tem SELECT/INSERT/UPDATE/DELETE efetivos nas tabelas e views; USAGE no schema e na sequência feriados_id_seq.
- anon tem SELECT efetivo em 22 tabelas e 10 views. Policies e tabelas subjacentes ainda condicionam acesso.
- 16 tabelas têm policy SELECT USING (true), incluindo consultores, lojas, periodos e caderno_fechamento_snapshot. Revisar necessidade por consumidor antes de restringir.
- Defaults de postgres em public ainda concedem privilégios amplos a anon/authenticated/service_role em tabelas, sequências e funções. Defaults são específicos do criador.
- Migration 143 FDR Liga declara grants para service_role e bloqueia anon/authenticated na tabela, view e RPC. A view também depende dos privilégios das tabelas consultadas.
- Advisor: search_path mutável em fn_eh_tabela_cobranca_consignavel e fn_eh_cobranca_consignavel_por_valor, ambas SECURITY INVOKER.
- PostgreSQL 17.6; tamanho do banco: 129 MB, não equivalente ao tamanho do dump.
- Storage: zero buckets e objetos no catálogo consultado; revalidar antes da implantação.
- Configuração visual de schemas expostos na Data API não foi inspecionada.

#### Riscos e critérios para mudanças

1. Migrations 127 (Liga), 137 (Promessa) e 140 (Elegível) concedem execução das RPCs, mas dependem dos defaults para acesso de service_role às tabelas/views. schema.sql base também não declara grants. Produção atual possui acesso; risco é reconstrução sem defaults.
2. database/INTEGRACAO.md recomenda GRANT ALL em todas as tabelas/sequências e EXECUTE em todas as funções para anon/authenticated/service_role, além de defaults amplos. Reexecutar após migrations restritivas pode reabrir RPCs. Corrigir o guia; não usar o bloco como solução genérica.
3. angry-man consulta lojas, consultores, produtos e periodos via anon + RLS. Revogação indiscriminada pode interrompê-lo.
4. Definir matriz objeto × consumidor × papel × operação, preservar analíticos acessíveis apenas pelo servidor e manter service_role fora de Electron/web.
5. Usar nova migration numerada; migrations aplicadas são imutáveis. Novos objetos precisam declarar grants/revokes e RLS na própria migration.
6. Avaliar ordem completa de bootstrap: correção no final não resolve necessariamente consultas de migrations anteriores. Testar reconstrução sem defaults e acessos permitidos/negados.
7. Fazer backup verificável e ensaio de restauração antes das alterações relevantes.

#### Backup proposto, ainda não operacional

Plano Free/Nano consta do histórico; faturamento e backups disponíveis precisam de confirmação. A documentação recomenda exportações via CLI e cópias externas para Free. Pro oferece backups diários com sete dias acessíveis; PITR é adicional pago com compute elegível. Plano pago não substitui cópia independente.

Fontes:
- https://supabase.com/docs/guides/platform/backups
- https://supabase.com/docs/guides/platform/migrating-within-supabase/backup-restore

Proposta para decisão:
- Dump lógico diário e antes de migrations, alterações de permissões ou cargas de alto impacto.
- Incluir dados, schema, funções, triggers, policies, ACLs, sequências, papéis necessários e histórico de migrations; validar cobertura real da ferramenta. CSV não é backup completo.
- Garantir consistência dos dados. Dumps separados de roles/schema/data não formam automaticamente um único snapshot; evitar DDL durante coleta e avaliar janela/snapshot compartilhado.
- Preservar versões de código, Edge Functions e inventário de configurações separadamente. Guardar segredos/chaves de forma segura, sem Git/logs; avaliar material criptográfico necessário à recuperação.
- Criptografar antes de enviar para destino externo controlado pela organização, com acesso restrito e proteção contra exclusão/sobrescrita. Não guardar dumps no Git.
- Retenção inicial sugerida: sete diários, quatro semanais e três mensais; ajustar após medir volume/custo.
- Meta proposta de perda máxima: 24 horas mais duração da coleta. Prazo de recuperação depende de ensaio medido; não há SLA validado.
- Manifesto com projeto, data, versão PostgreSQL, escopo, resultado e SHA-256 dos arquivos finais. Hash garante detecção de alteração, não restauração.
- Testar restauração isolada inicialmente e periodicamente, com contagens, constraints, grants/RLS e fluxos de leitura/importação de teste; desativar efeitos externos nesse ambiente.
- Monitorar falhas e idade do último backup. Preferir executor estável; máquina local precisa estar ligada.
- Storage exige cópia separada dos arquivos quando usado: dump do banco contém metadados, não objetos.
- Procedimento precisa cobrir Auth/Storage, extensões, roles e configurações necessárias conforme o guia oficial.

#### Próximas decisões e limitações

Confirmar plano/backups no Dashboard; escolher destino, executor, responsável, retenção e metas; validar credencial PostgreSQL segura e ferramenta compatível com PostgreSQL 17; executar primeiro backup e restauração isolada; então fechar plano de grants.
Chave service_role da API não é senha PostgreSQL. Não inserir credenciais em documentação.
Neste host, command -v encontrou docker no WSL, mas não pg_dump, psql ou supabase no PATH; daemon não verificado. Nenhuma ferramenta instalada.
Registro local ainda sem commit/push. Nenhum backup novo, restore ou agendamento foi executado. Não tratar a proposta como proteção operacional.

- Confirmar plano/backups no Dashboard; escolher destino, executor, responsável, retenção e metas; validar credencial PostgreSQL segura e ferramenta compatível com PostgreSQL 17; executar primeiro backup e restauração isolada; então fechar plano de grants. Chave service_role da API não é senha PostgreSQL. Não inserir credenciais em documentação. Neste host, command -v encontrou docker no WSL, mas não pg_dump, psql ou supabase no PATH; daemon não verificado. Nenhuma ferramenta instalada. Registro local ainda sem commit/push. Nenhum backup novo, restore ou agendamento foi executado. Não tratar a proposta como proteção operacional.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-26-import-carteira-elegivel-outubro"></a>

### 2026-10-26 — Atualizacao da Carteira Elegivel de outubro

- A loja manual do arquivo e a atribuicao da carteira. Resolucao da RPC por nome completo (ILIKE) + loja, admitindo cadastro sem loja, conforme a implementacao vigente. Nome original preservado quando nao resolvido.
- Consultor nao identificado ou carteira em nome de supervisor vai para `<SUPERVISOR VIGENTE DA LOJA> · a distribuir` no dashboard, sem perder clientes. Nao se transferiu carteira para a loja atual do consultor.
- Reconciliacao real com `carteira_por_consultor` e supervisores de outubro: 2.332 clientes a distribuir (inclui os 2.045 nao identificados); 19 sem supervisor vigente, com o rotulo de pendencia existente.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-10-26-prestamista-ipv-consultores"></a>

### 2026-10-26 — IPV do Prestamista por consultor para admin e gestor

**Resultado registrado:** Acrescentada a aba Por consultor ao mapa compartilhado de quebras por perfil. O Dashboard e Analíticos > Prestamista reutilizam esse mapa; os Analíticos também oferecem a exportação CSV da nova tabela.

- Atribuição por região + loja + consultor evita juntar nomes iguais em unidades diferentes e preserva a origem das propostas.
- A consulta somente de leitura de outubro/2026 durante a investigação retornou 3.361 propostas, 1.015 elegíveis e 745 seguros (73,40%). Os 147 grupos região/loja/consultor reconciliaram com o total. São uma fotografia da consulta, não valores fixos ou expectativa dos testes.
- Duas propostas elegíveis tinham consultor_id nulo, mas nome preservado; continuam no cálculo pelo nome do arquivo. Nenhum cadastro foi alterado.

**Continuidade:** Sem pendência explícita adicional neste registro.

<a id="2026-10-27-handoff-performance-conversao"></a>

### 2026-10-27 — Handoff da refatoração de Performance

**Resultado registrado:** Inspecionadas as alterações locais em `kpis/gestao.py`, `kpis/produtividade.py`, `tabs/gestao_consultores.py`, `ui/charts.py` e três arquivos de testes; nenhuma delas foi sobrescrita.

- O usuário confirmou que os cinco grupos das alterações locais são o escopo da primeira etapa; não há outra lista.
- A meta mensal individual permanece integral mesmo em mês de admissão ou desligamento. Isso não decide automaticamente como calcular dias futuros elegíveis para o ritmo necessário.
- Para a quarta etapa, o usuário escolheu (1) envelhecimento da fila atual de contratos em análise e (2) conversão por coorte de cadastro. A taxa consolidada deve usar uma janela de observação de **30 dias corridos**, apenas para coortes com 30 dias completos.
- Não usar `pagos no mês / em análise hoje`: pagamento e cadastro pertencem a coortes diferentes. O pipeline atual expõe a fila remanescente e a base de pagos por mês de pagamento; a fonte da coorte completa de cadastros exige trabalho na camada de dados. Envelhecimento da fila atual não equivale ao histórico de transições entre estados (não há série de snapshots desse status na aba).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-27b-performance-etapa1-e-suite-verde"></a>

### 2026-10-27 — Performance do time: Etapa 1 fechada e suíte verde

**Resultado registrado:** **Revisão dos cinco grupos** (alterações locais herdadas, preservadas): agregação em R$/dia sem vínculo, meta do Total, variação por mês-calendário e lacunas no gráfico estavam corretos. Bloqueios na UI de critérios tinham bug (F3, abaixo).

- **Mês globalmente vazio é lacuna, não zero** (D1, usuário). O handoff sugeria carregar o ledger nesse caso; isso desenharia R$ 0/dia para todo mundo num mês sem dado. Escopo filtrado vazio com base presente segue R$ 0/dia.
- **`valor` do `sem_vinculo` é o MIX inteiro**, independente de `produtos_total` — é o que saiu da razão. Com filtro de produto, está em base diferente do Total visível (a legenda diz isso). Recorte vazio volta sem attrs.
- **Sabotagem obrigatória**: cada correção foi desfeita à mão e derrubou ao menos um teste novo (ST-03: 15 sabotagens; ST-05: 7), com sha256 conferido na restauração. O `test_intervalo_personalizado_...` antigo passava por acaso (MagicMock) — substituído por AppTest que prova a preservação de estado pelos dois caminhos de saída do bloqueio.
- **Comportamentos fixados em teste** (confirmar se são de produto): limiar não é convertido ao trocar R$/dia ↔ valor (Streamlit 1.61.1 mantém o estado do `number_input` com `key`); preset salvo no bloqueio grava o recorte inteiro e sempre cai no bloqueio ao reaplicar; um só dos frames `None` já conta como indisponível; sub-aba FDR aparece em qualquer mês com período de apuração, inclusive antes de 10/2026.
- **Premissa:** o callback aninhado de `app.py` não é executado por teste; só o contrato da aba está coberto.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-28-performance-etapa2-metas-mix-ritmo"></a>

### 2026-10-28 — Performance do time: Etapa 2 (metas individuais, MIX e ritmo)

**Resultado registrado:** **Ponto de partida:** o commit `0d73059` trouxe, junto com a Etapa 1, um trabalho paralelo que já implementava a Etapa 2 em `enriquecer_performance`. A rodada revisou essa implementação, corrigiu as bordas e documentou as regras (o trabalho não tinha progress nem regra no `business-rules.md`).

- **Divergência intencional com o dashboard principal (E2).** `calcular_metas_produto_diarias` trata coluna ausente como meta 0; a Performance diz `SEM META`.
- O pivô CONSULTOR usa `fill_value=0`, então loja sem linha de um produto já chega como 0. O motivo "não cadastrada" só aparece quando nenhuma loja do mês tem o produto.
- De 06 a 10/2026 os 5 componentes existem nas 47 lojas, e o SAQUE tem 0.
- **`VINCULO FUTURO` é relativo à referência** `min(última venda, hoje)`. Quem entrou entre a última venda e hoje também cai nele. Por isso o rótulo diz "admissão após a data de referência", não "admissão futura".
- **Sabotagem:** 11 mecanismos no KPI, incluindo os 7 que já existiam em `enriquecer_performance`, e 11 no `app.py` e na aba. Todos derrubaram teste. O único que não derrubava (contexto de metas sem os vínculos do mês) ganhou teste.
- **Comportamentos fixados em teste** (confirmar se são de produto):
- `VINCULO FUTURO` em loja sem meta mantém a situação, com motivo.
- Os dias restantes dele são o mês inteiro.
- Com produção, ele usa a loja de maior pontuação.
- O CSV exporta a tabela do corte e não inclui `VINCULO FUTURO`.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-28b-desligamentos-outubro-guarda-manual"></a>

### 2026-10-28 — Desligamentos de 28/10 travados pela guarda MANUAL

**Resultado registrado:** Diagnóstico: a pessoa da linha 4 tinha janela MANUAL aberta (admissão declarada em setembro) na loja de origem, mas produzia em outra loja desde o início de outubro — transferência nunca registrada no ledger.

- **Sem migration versionada, por privacidade.** Migration com a lista de desligados deixa nomes no histórico do git. A RPC de RH já foi desenhada para não devolver nome; o repositório passa a seguir a mesma regra para correções pontuais. O fato fica no banco (origem MANUAL); o porquê fica aqui, sem nomes. Migrations anteriores (126, 142, 109–118) seguem com nomes no histórico — reescrever o histórico não foi feito.
- **`execute_sql`/SQL Editor, não `apply_migration`:** o `apply_migration` grava o texto do SQL em `supabase_migrations`, com os nomes.
- **Transferência pela porta 117, desligamento fora dela.** A janela nova nasce MANUAL e a guarda da 114 recusa qualquer janela MANUAL aberta — nenhuma porta do angry-man fecha MANUAL por desligamento.
- **Risco aceito no terceiro desligamento:** pela RPC 114 o fim gravado será a data do arquivo (28/10), perdendo o último dia trabalhado, a menos que haja produção em 28/10 (aí fecha em último contrato + 1).

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-29-nome-unico-e-cnc13-no-caderno"></a>

### 2026-10-29 — Regra única de nome de pessoa e CNC 13º fora do CNC no Caderno

**Resultado registrado:** `normalizar_nome` passou a colapsar espaço interno (tabulação e espaço não separável incluídos) além de dobrar acento.

- **Unir as duas regras, não escolher um lado** (decisão do usuário): o SQL colapsava espaço e não dobrava acento; o Python fazia o contrário. Os dois passam a fazer as duas coisas.
- **Sem `unaccent`**: a extensão não está instalada. `normalize(…, NFKD)` é `IMMUTABLE` no PG 17 e o banco é UTF8, então a função serve para coluna gerada sem extensão nova.
- **Corpos copiados das migrations vigentes, conferidos por md5** contra o `prosrc` em produção (o banco guarda CRLF na maioria). Cabeçalhos conferidos contra `pg_proc`, porque `CREATE OR REPLACE` redefine `SECURITY DEFINER` e `SET`. Gerador validado em Postgres 17 local: plpgsql compila, colunas geradas recalculam.
- **Impacto zero hoje**: nenhum nome com acento ou espaço repetido em ledgers, cadastro, supervisores ou contratos pagos desde 2025. Nas fontes externas que o Python também cruza (Reconquista, Liga, Promessa, Elegíveis, Prestamista, Fim de Relacionamento), nenhum espaço interno repetido; os três nomes acentuados da Reconquista já eram dobrados antes. A troca é preventiva.
- **`TestNormTexto.test_NAO_colapsa_espaco_interno` virou `test_colapsa_espaco_interno`**: era teste de caracterização do alias, e a regra antiga vinha só de convenção (progress/2026-09-15f). Suíte inteira verde depois da troca (1915 testes).
- **CNC 13º como grupo próprio, não PACK**: o MIX do Caderno não compara com meta, e onde não há meta o dashboard mostra cada produto do PACK separado. FGTS e Antecipação já eram grupos próprios no Caderno. O 13º não tem meta própria — por isso integra o PACK aqui.
- **`contractVersion` no payload**: snapshots antigos continuam congelados com o 13º dentro do CNC; sem o marcador, o leitor não distinguiria "CNC 13º = 0" de "CNC 13º somado ao CNC".

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-29b-separar-cnc13-cadernos-publicados"></a>

### 2026-10-29 — CNC 13º separado nos Cadernos já publicados (migration 146)

**Resultado registrado:** `fn_separar_cnc13_snapshot(mes, ano)`: troca só o grupo CNC de `mix` e `productRanking` pelo CNC e CNC_13 do cálculo atual, depois de provar que os dois somados dão o CNC publicado — no total e loja a loja (pago, produção válida, pontos e gerente). Se não der, `RAISE` e nada muda.

- **Separar no snapshot, não republicar.** `fn_materializar_caderno` recalcula tudo: moveria a produtividade por loja congelada, a produção válida do Consignado em 06, 07 e 09/2026 (tabelas reclassificadas depois da publicação — 1, 2 e 11 lojas) e recusaria 03 e 04/2026 pelos pagamentos sem vínculo (10 e 16). A separação toca só o que a decisão pede.
- **Conferido antes, de novo dentro da função.** Em 2026-10-29, nos 17 meses, CNC + CNC_13 atuais = CNC publicado no MIX e em todas as lojas do ranking. A função repete a conferência na hora de aplicar, porque os contratos podem mudar entre a medição e a aplicação.
- **Primeiro histórico de revisões do Caderno.** A tabela nova cobre esta revisão; `fn_materializar_caderno` ainda sobrescreve sem arquivar.
- **Testada em Postgres 17 local** com Caderno sintético: separa, recusa divergência no total e por loja, é idempotente e não toca no resto.

**Continuidade:** Ver os pontos de continuidade ao final.

<a id="2026-10-30-dependency-security-validation"></a>

### 2026-10-30 — Atualização e validação de dependências de segurança

**Resultado registrado:** Atualizado o ambiente canônico `.venv` e adicionadas constraints das versões instaladas e testadas.

- Streamlit foi atualizado porque a versão 1.61.1 impedia instalar o Pillow 13 corrigido.
- Constraints cobrem também os pacotes opcionais presentes no ambiente; não os instalam. Isso mantém versões testadas quando esses pacotes forem selecionados.
- Ambientes legados alternativos não foram modificados. Alterações prévias de regras e documentação foram preservadas.

**Continuidade:** Ver os pontos de continuidade ao final.

## Continuidade a revalidar

Os itens abaixo ficaram sem encerramento explícito nas fontes lidas. Não são tarefas automaticamente autorizadas: conferir código, registros posteriores, aplicação e deploy antes de executá-los. Itens expressamente encerrados ou revogados foram retirados desta lista e indicados na síntese.

- **Rematerializar:** `fn_materializar_caderno(8, 2026)` e `(9, 2026)`. A guarda de origem está em **0 nas duas competências** e `overlappingEligibleDays` em 0, mas resta o terceiro portão da 101: a conciliação por loja (R$ 0,01) entre `consultantProductivity.paidEffective` e `productivity.paidByConsultants`. Só a execução diz. — Origem: [2026-10-01](#2026-10-01-previsao-de-transferencia-bloqueia-setembro).
- **A 125 fica no repo como registro, marcada `NAO APLICAR`.** Decidir se vale manter ou remover — remover é chamada do usuário, não minha. — Origem: [2026-10-01](#2026-10-01-previsao-de-transferencia-bloqueia-setembro).
- **Corrigir a foto na origem** para CAMILLY, ANA CLARA e VICTOR. Enquanto o `HC_Colaboradores` trouxer a loja antiga, o dashboard mostra a pessoa na loja errada e qualquer rebuild do backfill recria a previsão — agora colidindo com `uq_cv_consultor_loja_aberta`, porque a janela certa passou a ser MANUAL. Confirmado: a planilha do repo (25/03) já lista CAMILLY em HELP COPACABANA e ANA CLARA em HELP SÃO JOÃO DE MERITI. — Origem: [2026-10-01](#2026-10-01-previsao-de-transferencia-bloqueia-setembro).
- **A planilha de HC não tem coluna de data de admissão.** Só FILIAL, VENDEDOR, STATUS e Obs. É por isso que `acao_adm = 'criar_janela'` da 095 nunca pôde ser usada e toda admissão aparece primeiro como bloqueio — a 119 (cinco pessoas) e a 126 (Cassiane) fizeram à mão o serviço daquela porta. — Origem: [2026-10-01](#2026-10-01-previsao-de-transferencia-bloqueia-setembro).
- **Avaliar a CTE `transferidos` da 087.** Ela escreve inferência com cara de fato e errou 3 de 7. O lugar dela talvez seja o detector da 116, não o ledger. — Origem: [2026-10-01](#2026-10-01-previsao-de-transferencia-bloqueia-setembro).
- **Sexta checagem na 116:** janela aberta cuja loja não tem produção da pessoa na competência corrente, havendo produção em outra loja. Era o único sinal que teria pegado CAMILLY e ANA CLARA antes do bloqueio. — Origem: [2026-10-01](#2026-10-01-previsao-de-transferencia-bloqueia-setembro).
- **Medir pares de nomes a um caractere de distância** em `consultores`. MARCELA/MARCELLA não deve ser o único par, e o próximo erro desses só aparece no próximo bloqueio. — Origem: [2026-10-01](#2026-10-01-previsao-de-transferencia-bloqueia-setembro).
- **Usuário:** aplicar a migration 127 no Supabase. — Origem: [2026-10-02](#2026-10-02-reconquista-liga-apuracao-oficial).
- **Usuário:** republicar a Edge Function `reconquista-rpc`. Sem isso, o import da liga falha no modo web (no Electron funciona). — Origem: [2026-10-02](#2026-10-02-reconquista-liga-apuracao-oficial).
- **Usuário:** importar `Reconquista_Setembro_Liga.xlsx` no angry-man com o período Set/26 e rodar as validações do rodapé da 127. — Origem: [2026-10-02](#2026-10-02-reconquista-liga-apuracao-oficial).
- Sinalizado, não removido: - `_marcar_vigencia_reconquista` ainda gera `apuracao_*` e `vigencia`, e as constantes `VIGENCIA_*` só são lidas por testes; - `por_loja` (apuração defasada) não é lido pela UI. — Origem: [2026-10-02](#2026-10-02-reconquista-liga-apuracao-oficial).
- O card de Promessas continua no `dt_fim` de M-1 (premissa adotada). Revisar se o negócio quiser outro recorte. — Origem: [2026-10-02](#2026-10-02-reconquista-liga-apuracao-oficial).
- **Usuário:** aplicar a migration 128. — Origem: [2026-10-02](#2026-10-02b-angry-man-sem-service-role).
- **Usuário:** republicar a Edge Function `reconquista-rpc`. — Origem: [2026-10-02](#2026-10-02b-angry-man-sem-service-role).
- **Usuário:** subir a versão, gerar o instalador e reinstalar. — Origem: [2026-10-02](#2026-10-02b-angry-man-sem-service-role).
- **Fase B — trocar a chave.** A chave vazada continua válida até as chaves legadas serem desativadas, e está em todo instalador ≤ 1.4.2. Consumidores encontrados (só caminhos, nenhum no Git): - `angry-man/.env` - `Numeros_venda/.env` - `Numeros_venda/.env.toml` - `bereshit/.env.local` - deploy do dashboard e Edge Functions (`SUPABASE_SERVICE_ROLE_KEY`) — Origem: [2026-10-02](#2026-10-02b-angry-man-sem-service-role).
- Sinalizado, não removido: a dependência `bcryptjs` do angry-man ficou sem nenhum uso (nem em scripts ou testes). Removível do `package.json` com confirmação. — Origem: [2026-10-02](#2026-10-02b-angry-man-sem-service-role).
- Resíduo da guarda em 06, 07 e 08/2025 (6 / 12 / 10) — bloqueará a produtividade individual dessas competências quando materializada. — Origem: [2026-10-05](#2026-10-05-carga-retroativa-setembro-2025-bloqueia-produtividade).
- `obter_produtividade_individual` filtra loja `ativo`; janelas PDV de 08/2025 somam zero dias. Loja canônica resolveria também ali. — Origem: [2026-10-05](#2026-10-05-carga-retroativa-setembro-2025-bloqueia-produtividade).
- Alerta para carga retroativa posterior ao backfill: período com contratos e nenhuma abertura/fechamento de janela no dia 1. — Origem: [2026-10-05](#2026-10-05-carga-retroativa-setembro-2025-bloqueia-produtividade).
- Aplicar a 130 e rodar as validações (seção 4). — Origem: [2026-10-06](#2026-10-06b-cobranca-consignavel-tabelas-e-corte).
- 09/2025 já tinha caderno e produtividade materializados em 05/10 com o valor inflado (`fn_materializar_caderno(9, 2025)`). Rematerializar depois da 130 se esses números usam produção em valor. — Origem: [2026-10-06](#2026-10-06b-cobranca-consignavel-tabelas-e-corte).
- Avaliar um aviso no dashboard para os pagos com `CANCELADO` do mês (não pedido ainda). — Origem: [2026-10-06](#2026-10-06c-estorno-conta-de-proposito).
- Migration (adiada pelo usuário): reescrever `obter_cancelados_classificados` lendo `contratos` direto, sem o self-join view→`contratos` só para `cliente_norm`. Resultado idêntico (hash das 3.062 linhas de out/2026) e −27% no tempo aquecido (70 → 51 ms). Na mesma migration, remover o `SET statement_timeout` ineficaz. — Origem: [2026-10-07](#2026-10-07-retry-57014-rpcs-json).
- Tabela vazia `extensions.contratos` (com índices) no banco, que parece ter sido criada por engano. Não foi tocada. — Origem: [2026-10-07](#2026-10-07-retry-57014-rpcs-json).
- Corrigir `TIPO_TO_CATEGORIA` no angry-man (`CLT`, `ANT. DE BENEF.`) + backfill — aí o fallback vira rede de segurança. — Origem: [2026-10-08](#2026-10-08-digitacao-ultimo-dia-outros-portabilidade).
- Distribuir o 1.4.4 e commitar o angry-man. — Origem: [2026-10-08](#2026-10-08-import-contratos-timeout).
- Depois de ambos, decidir se o `service_role` volta para 8s (`ALTER ROLE service_role RESET statement_timeout`). — Origem: [2026-10-08](#2026-10-08-import-contratos-timeout).
- Usuário aplicar a 131 no Supabase e rodar a verificação do rodapé. — Origem: [2026-10-08](#2026-10-08-portabilidade-taxa-propria).
- Rematerializar 10/2026 do Caderno após a 131. — Origem: [2026-10-08](#2026-10-08-portabilidade-taxa-propria).
- Até a 131 ser aplicada, dashboard e Caderno divergem em 10/2026. — Origem: [2026-10-08](#2026-10-08-portabilidade-taxa-propria).
- Distribuir o 1.4.5, importar o arquivo de 10/2026 e rodar a validação da 134 (esperado 950 / 231 / 93, 0 sem loja, 3 sem consultor). — Origem: [2026-10-08](#2026-10-08-prestamista-cnc).
- `tests/test_kpis_gerais.py::TestObterMediasPeriodo::test_cache_e_dict_com_as_chaves_de_medias_du_por_nivel` já falhava antes desta tarefa (não relacionado). — Origem: [2026-10-08](#2026-10-08-prestamista-cnc).
- Usuário aprovar e aplicar 135, depois 136 (rodar a validação no fim de cada arquivo). — Origem: [2026-10-09](#2026-10-09-produtos-modalidade-periodo).
- angry-man: enviar `produto_id` (uuid, resolvido após o upsert de `produtos`); com delete+insert, `deleteWhere` só no **primeiro** lote do mês. — Origem: [2026-10-09](#2026-10-09-produtos-modalidade-periodo).
- Dashboard Python: incluir `modalidade`/`modalidade_fallback` em `_COLS_CONTRATOS_PAGOS` quando alguma tela usar (domínio data-layer). — Origem: [2026-10-09](#2026-10-09-produtos-modalidade-periodo).
- Decisão de negócio: manter, trocar ou remover o critério "CONSIG NOVO com prazo < 96 = FLEX" do Caderno. — Origem: [2026-10-09](#2026-10-09-produtos-modalidade-periodo).
- **Portabilidade fora do realizado de Consignado.** No banco, `categorias_produto.PORTABILIDADE` tem `grupo_dashboard`/`grupo_meta` = `CONSIGNADO` (usuário confirmou: no MIX, Portabilidade está junto de Consignado), mas `PRODUTOS_DASHBOARD["CONSIGNADO"]` (hardcoded) lista só `CONSIG_BMG/ITAU/C6`. Card de Consignado 10/2026: 39% (2,62 mi / 6,67 mi) contra 57% com Portabilidade (+1,21 mi). Afeta cards por produto, Gestão, `kpis/pontuacao.py` e prioridades — aguardando decisão do usuário. — Origem: [2026-10-16](#2026-10-16-meta-mix-consultor-loja-principal).
- Aba Gestão resolve a loja do consultor pelo cadastro do RH (hoje), não pela loja principal; sem impacto em 10/2026 (único caso diverge dentro do mesmo patamar), risco em histórico. — Origem: [2026-10-16](#2026-10-16-meta-mix-consultor-loja-principal).
- `TestObterMediasPeriodo::test_cache_e_dict_com_as_chaves_de_medias_du_por_nivel` já falhava antes desta mudança (chaves `producao_lojas` e `num_lojas_digitais` não previstas no teste). — Origem: [2026-10-16](#2026-10-16-meta-mix-consultor-loja-principal).
- `criar_cards_metas_produto` / `_card_meta_produto` / `_calcular_mix` (`ui/kpi_cards.py`) parecem não usados — confirmar com o usuário antes de remover. — Origem: [2026-10-16](#2026-10-16b-regra-mix-meta-por-produto).
- "Fecharemos X% acima da meta" (bloco Para Onde) segue a projeção do total; com produto pendente pode soar contraditório. — Origem: [2026-10-16](#2026-10-16b-regra-mix-meta-por-produto).
- Redeploy da Edge Function `reconquista-rpc` (angry-man) com a nova RPC na lista de permitidas. — Origem: [2026-10-16](#2026-10-16c-reconquista-v3-promessa-diaria).
- Release do angry-man com o card "Reconquista — Promessa Diária". — Origem: [2026-10-16](#2026-10-16c-reconquista-v3-promessa-diaria).
- Importar 09/2026 e 10/2026. — Origem: [2026-10-16](#2026-10-16c-reconquista-v3-promessa-diaria).
- Validação pós-import contra a tabela acima (inseridos, elegíveis, descartadas, sem_loja = 0, sem_consultor) e conferência do card. — Origem: [2026-10-16](#2026-10-16c-reconquista-v3-promessa-diaria).
- Hardening: `REVOKE` dos grants padrão do Supabase para anon/authenticated nas views `v_reconquista_liga` (desde a 127) e `v_reconquista_promessa`. Hoje é inócuo (`security_invoker` + tabela com deny/REVOKE). Exige migration nova. — Origem: [2026-10-16](#2026-10-16c-reconquista-v3-promessa-diaria).
- Rotular "(export)" o bloco "Clientes na esteira" e a coluna Promessas de Por Loja. — Origem: [2026-10-16](#2026-10-16c-reconquista-v3-promessa-diaria).
- Pré-existente: o acelerador ainda derruba o bloco Reconquista se `carregar_supervisores` falhar (a Promessa V3 já trata a falha à parte). — Origem: [2026-10-16](#2026-10-16c-reconquista-v3-promessa-diaria).
- Pré-existente: falha de `tests/test_kpis_gerais.py::TestObterMediasPeriodo::test_cache_e_dict_com_as_chaves_de_medias_du_por_nivel`, sem relação com esta entrega. — Origem: [2026-10-16](#2026-10-16c-reconquista-v3-promessa-diaria).
- Doc fora de escopo corrigido de passagem: `ui-components.md` ainda citava o escopo "Fim de relacionamento · mês" do Detalhamento, removido em 02/10/2026. — Origem: [2026-10-16](#2026-10-16c-reconquista-v3-promessa-diaria).
- Usuário aplica a 138 no SQL Editor; validar com o bloco VALIDACAO. — Origem: [2026-10-16](#2026-10-16d-promessa-lead-sem-consultor-supervisor).
- Usuário corrige o cadastro (ERICA → HELP ALCANTARA, MARIANA → HELP ALCANTARA CARREFOUR, nome com "ROSA" em supervisores e consultores) e reimporta 09 e 10/2026. — Origem: [2026-10-16](#2026-10-16d-promessa-lead-sem-consultor-supervisor).
- Usuário instala a 1.4.7 e importa 09 e 10/2026; conferir contra os números esperados de 2026-10-16c. — Origem: [2026-10-16](#2026-10-16d-promessa-lead-sem-consultor-supervisor).
- Commit nos dois repos (Numeros_venda e angry-man, incluindo o `chore(release): 1.4.7`). — Origem: [2026-10-16](#2026-10-16d-promessa-lead-sem-consultor-supervisor).
- Usuário aplica a 139 (SQL Editor) e roda a validação. — Origem: [2026-10-16](#2026-10-16e-troca-supervisao-alcantara-carrefour).
- Usuário atualiza `configuracao/Supervisores.xlsx` no angry-man (ERICA em HELP ALCANTARA, MARIANA em CARREFOUR, ERICA sem "ROSA") antes do próximo import da planilha. — Origem: [2026-10-16](#2026-10-16e-troca-supervisao-alcantara-carrefour).
- Conferir o Caderno 09/2026 (validação 3) antes de decidir rematerializar. — Origem: [2026-10-16](#2026-10-16e-troca-supervisao-alcantara-carrefour).
- **Bug no 1º import** (`column reference "baixa_prioridade" is ambiguous`, 42702): a coluna de saída `baixa_prioridade` do RETURNS TABLE colide com a coluna da tabela no `RETURNING` sem qualificar. Nada foi gravado. Fix na **migration 141** (alias `t` + RETURNING qualificado) — usuário aplica. *Lição:* o smoke test da 140 só cobriu recusas, que abortam antes do INSERT. Smoke test de RPC tem que incluir o **caminho de sucesso** (em transação revertida), e coluna de RETURNS TABLE não deve repetir nome de coluna da tabela tocada. — Origem: [2026-10-16](#2026-10-16f-reconquista-carteira-elegivel).
- Cadastro: TAMIRES (nome curto), HELOINA, CLAUDIA CRISTINA (VIEIRA RODRIGUES × CORREA VIEIRA) e as lojas sem supervisor (MADUREIRA, LARGO DA SEGUNDA FEIRA, DIGITAL). O usuário vai corrigir. — Origem: [2026-10-16](#2026-10-16f-reconquista-carteira-elegivel).
- Decidir se o card "Reconquista MG CRED" sai do angry-man. — Origem: [2026-10-16](#2026-10-16f-reconquista-carteira-elegivel).
- Publicação e validação integrada da migration, Edge Function e carga ficam com o orquestrador. Esta etapa não publicou nem importou dados. — Origem: [2026-10-21](#2026-10-21-fdr-liga-dashboard).
- Os resultados acima confirmam migration, Edge Function e carga no banco; os frontends Angry-man/dashboard continuam com alteracoes locais, ainda sem commit, push ou deploy. A validacao local nao afirma publicacao da UI. — Origem: [2026-10-21](#2026-10-21-fdr-liga-validacao-producao).
- Corrigir o cadastro de consultor pendente apenas quando houver identificacao confirmada; nao criar vinculo arbitrario. — Origem: [2026-10-21](#2026-10-21-fdr-liga-validacao-producao).
- Quando os frontends forem publicados, conferir o novo card de importacao e a sub-aba em Analiticos > Reconquista no ambiente publicado. — Origem: [2026-10-21](#2026-10-21-fdr-liga-validacao-producao).
- Confirmar plano/backups no Dashboard; escolher destino, executor, responsável, retenção e metas; validar credencial PostgreSQL segura e ferramenta compatível com PostgreSQL 17; executar primeiro backup e restauração isolada; então fechar plano de grants. Chave service_role da API não é senha PostgreSQL. Não inserir credenciais em documentação. Neste host, command -v encontrou docker no WSL, mas não pg_dump, psql ou supabase no PATH; daemon não verificado. Nenhuma ferramenta instalada. Registro local ainda sem commit/push. Nenhum backup novo, restore ou agendamento foi executado. Não tratar a proposta como proteção operacional. — Origem: [2026-10-21](#2026-10-21-supabase-grants-e-backup).
- Claude deve orquestrar separadamente dados/regras, testes e UI, sem dois agentes editarem os mesmos arquivos. Entrada sugerida: `app.py`, `src/dashboard/loaders.py`, `src/dashboard/kpis/gerais.py`, `src/dashboard/kpis/produtividade.py`, `src/dashboard/kpis/prestamista.py`, `src/dashboard/tabs/gestao_consultores.py` e testes correspondentes. Revisão Codex das decisões cross-domínio. — Origem: [2026-10-27](#2026-10-27-handoff-performance-conversao).
- Etapa 1: revisar os cinco grupos das alterações locais e corrigir o callback de competência sem pagamentos antes de validar a série. — Origem: [2026-10-27](#2026-10-27-handoff-performance-conversao).
- Etapa 2: usar metas CONSULTOR e loja principal; ausência de meta explícita; `avaliar_regra_mix` para pendências e falta; definir os dias futuros elegíveis quando o vínculo não tem término conhecido. — Origem: [2026-10-27](#2026-10-27-handoff-performance-conversao).
- Etapa 3: reconciliar vínculo e meta por mês; incluir elegíveis sem produção na amplitude; reutilizar contagens e razão do IPV sem converter ausência de elegíveis em zero. — Origem: [2026-10-27](#2026-10-27-handoff-performance-conversao).
- Etapa 4: definir a base completa de cadastrados e data de corte observável para a coorte madura; distinguir pagas em até 30 dias, pendentes e canceladas. Medir idade da fila atual desde `DATA_CADASTRO`, com data de referência e faixas explícitas. — Origem: [2026-10-27](#2026-10-27-handoff-performance-conversao).
- Rodar regressões (sem vínculo, mês sem venda, transferência, ausência de meta, mês parcial e limite de 30 dias), Ruff e type checker se configurado; realizar QA desktop/mobile e registrar o resultado. — Origem: [2026-10-27](#2026-10-27-handoff-performance-conversao).
- Tratar as cinco falhas da suíte completa e o whitespace em frente própria ou no encerramento, sem associá-los indevidamente à etapa 1. — Origem: [2026-10-27](#2026-10-27-handoff-performance-conversao).
- Mesma perda de estado em outros `return` antecipados de `_render_criterios` (data final ainda não escolhida, intervalo sem contrato, `tabela.empty`) — 27b. — Origem: [2026-10-27](#2026-10-27-handoff-performance-conversao).
- Último mês da janela da série indisponível: a variação compara os dois últimos presentes; falta definir a regra — 27b. — Origem: [2026-10-27](#2026-10-27-handoff-performance-conversao).
- CSV da Performance não exporta `VINCULO FUTURO`; com todo o escopo em `VINCULO FUTURO`, a aba diz "Nenhum colaborador dentro do corte" — 28. — Origem: [2026-10-27](#2026-10-27-handoff-performance-conversao).
- Pivô CONSULTOR com `fill_value=0` esconde a ausência de meta por loja (camada de dados) — 28. — Origem: [2026-10-27](#2026-10-27-handoff-performance-conversao).
- `tests/test_loader_fim_relacionamento_liga.py` é o único arquivo CRLF do repositório — 27b. — Origem: [2026-10-27](#2026-10-27-handoff-performance-conversao).
- Revisão do Codex: D1 e o bloqueio duro de meta incompatível (`st.error` + `return` em `incompativeis`). — Origem: [2026-10-27](#2026-10-27b-performance-etapa1-e-suite-verde).
- QA visual desktop/mobile da aba Gestão (não feito nesta rodada). — Origem: [2026-10-27](#2026-10-27b-performance-etapa1-e-suite-verde).
- Mesma perda de estado em outros `return` antecipados de `_render_criterios`: data final ainda não escolhida, intervalo sem contrato, `tabela.empty`; e `gestao_minimo`/`gestao_incluir_zerados` condicionais. — Origem: [2026-10-27](#2026-10-27b-performance-etapa1-e-suite-verde).
- Último mês da janela indisponível: a variação compara os dois últimos meses presentes e a legenda diz "duas últimas competências fechadas" — sem spec; decidir. — Origem: [2026-10-27](#2026-10-27b-performance-etapa1-e-suite-verde).
- Erro de carga em `consolidar_dados` dentro da série ainda derruba a sub-visão inteira (já era assim). — Origem: [2026-10-27](#2026-10-27b-performance-etapa1-e-suite-verde).
- `tests/test_loader_fim_relacionamento_liga.py` é o único arquivo CRLF do repo (veio assim em 11469a9); normalizar = diff de ~165 linhas. — Origem: [2026-10-27](#2026-10-27b-performance-etapa1-e-suite-verde).
- `_fim_relacionamento_liga_historico` nunca roda via dispatcher nos testes (autouse força mês atual); `producao_lojas`/`num_lojas_digitais` só têm a chave testada, não o valor; docstring de `test_dispatcher_passa_a_versao_explicitamente` diz que default sozinho não muda a chave — no 1.61.1 o código-fonte entra na chave. — Origem: [2026-10-27](#2026-10-27b-performance-etapa1-e-suite-verde).
- Etapas 2–4 do handoff, cada uma com RPI próprio. — Origem: [2026-10-27](#2026-10-27b-performance-etapa1-e-suite-verde).
- Revisão do Codex de E1/E2 (e, da rodada anterior, D1 e o bloqueio de meta incompatível). — Origem: [2026-10-28](#2026-10-28-performance-etapa2-metas-mix-ritmo).
- QA visual desktop/mobile da aba Gestão. — Origem: [2026-10-28](#2026-10-28-performance-etapa2-metas-mix-ritmo).
- Etapa 3. Já existem, com teste: - IPV por colaborador na Performance; - `resumo_performance_time`, `consistencia_performance` e `comparar_historico_proprio`, ainda não ligados na aba; o parâmetro `carregar_metas_competencia` de `_render_performance` está sem uso. — Origem: [2026-10-28](#2026-10-28-performance-etapa2-metas-mix-ritmo).
- `VINCULO FUTURO` com venda paga também aparece em "Produção sem vínculo no ledger" (aceito; rever se incomodar). — Origem: [2026-10-28](#2026-10-28-performance-etapa2-metas-mix-ritmo).
- CSV da Performance sem `VINCULO FUTURO`: incluir ou exportar o bloco à parte, se o usuário quiser. — Origem: [2026-10-28](#2026-10-28-performance-etapa2-metas-mix-ritmo).
- Se todo o escopo for `VINCULO FUTURO`, a aba diz "Nenhum colaborador dentro do corte escolhido" sem haver corte. — Origem: [2026-10-28](#2026-10-28-performance-etapa2-metas-mix-ritmo).
- Data-layer: o `fill_value=0` do pivô CONSULTOR esconde a ausência de meta por loja. — Origem: [2026-10-28](#2026-10-28-performance-etapa2-metas-mix-ritmo).
- `produtividade_por_consultor` quebra (`IntCastingNaNError` em `_posicao_na_loja`) se `LOJA` vier `NaN` do ledger; hoje o loader não manda (inner join com lojas ativas). — Origem: [2026-10-28](#2026-10-28-performance-etapa2-metas-mix-ritmo).
- `fn_movimentacoes_rh_import` gravar desligamento + 1 — terceira correção fora da porta (setembro, 142, esta). — Origem: [2026-10-28](#2026-10-28b-desligamentos-outubro-guarda-manual).
- Desligar quem tem janela MANUAL aberta pela porta: angry-man lista as linhas bloqueadas e o operador confirma explicitamente. Muda o contrato da RPC (whitelist + redeploy da Edge Function + UI). Todo transferido pela 117 nasce MANUAL e cai neste bloqueio. — Origem: [2026-10-28](#2026-10-28b-desligamentos-outubro-guarda-manual).
- Publicar o Bereshit com suporte a `CNC_13` (commit `5d4ed88`, branch `feat/alinhamento-dashboard`, ainda sem push em 2026-10-29). — Origem: [2026-10-29](#2026-10-29-nome-unico-e-cnc13-no-caderno).
- Republicar 02–04/2026 (e 05/2025, se desejado) para separar o 13º nos meses em que houve produção; junto da republicação de 01–07/2026 do relatório anual. Só depois do deploy do Bereshit. — Origem: [2026-10-29](#2026-10-29-nome-unico-e-cnc13-no-caderno).
- Publicar o Bereshit com suporte a `CNC_13` (branch `feat/alinhamento-dashboard`; `origin/main` ainda em `5f9e16b`). Até lá, a versão em produção descarta o CNC 13º de 05/2025 e 02–04/2026. — Origem: [2026-10-29](#2026-10-29b-separar-cnc13-cadernos-publicados).
- Opcional: fazer `fn_materializar_caderno` arquivar o payload anterior em `caderno_fechamento_snapshot_revisao` antes de sobrescrever. — Origem: [2026-10-29](#2026-10-29b-separar-cnc13-cadernos-publicados).
- Validar login real, permissões e fluxos com dados em homologação antes de produção. — Origem: [2026-10-30](#2026-10-30-dependency-security-validation).
- Confirmar runtime Python e configuração do provedor de deploy; patch do sistema operacional não foi alterado. — Origem: [2026-10-30](#2026-10-30-dependency-security-validation).
- Revisar separadamente os ambientes legados apontados pelo monitor. — Origem: [2026-10-30](#2026-10-30-dependency-security-validation).
