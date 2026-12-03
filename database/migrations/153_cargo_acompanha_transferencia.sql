-- =====================================================
-- Migracao 153: o cargo acompanha a transferencia, e a planilha de
--               supervisores nao abre por cima de correcao MANUAL
-- Data: 2026-11-27
-- Depende de: 113 (supervisor_vigencia.origem), 117 (porta de
--             movimentacoes) e 144 (versoes vigentes das duas funcoes;
--             corpos conferidos por md5 contra o prosrc em producao em
--             2026-11-27)
--
-- O CASO
-- Em 04/11/2026 DJANE MARIA PEREIRA DOS SANTOS (HELP RAMOS) e MARYANE
-- BRAGA NOGUEIRA (HELP BONSUCESSO) trocaram de loja como supervisoras. A
-- carga de movimentacoes de 27/11 registrou as duas como TRANSFERENCIA:
-- o vinculo de consultor mudou, a supervisao ficou na loja antiga e o
-- envelope disse "supervisao — 0 encerrada(s)". A 152 corrigiu o ledger a
-- mao. Esta migration fecha as duas portas que deixaram isso passar em
-- silencio.
--
-- 1. fn_movimentacoes_replace — TRANSFERENCIA leva a supervisao
--    Decisao do usuario (2026-11-27): o cargo acompanha a pessoa.
--    Transferir quem supervisiona uma loja fecha a supervisao na loja
--    antiga e abre no destino, na mesma data e como MANUAL, como a
--    PROMOCAO ja fazia. Rebaixar continua sendo REBAIXAMENTO explicito.
--      * Duas fases: fecha no laco, abre depois dele. Numa troca entre
--        duas lojas a cadeira de destino so vaga quando a outra linha
--        fecha a dela; com duas fases a ordem das linhas nao decide.
--      * Uma cadeira por loja. Medido em 2026-11-27: 47 supervisoes
--        abertas, nenhuma loja com duas, nenhuma pessoa com duas.
--          DESTINO_COM_SUPERVISOR — o destino tem supervisor que nao sai
--            nesta carga em data igual ou anterior. Nao ha sucessao
--            implicita: a PROMOCAO encerra o antecessor porque declara
--            isso; uma transferencia nao declara nada sobre quem estava.
--          DESTINO_RECEBE_DOIS_SUPERVISORES — duas linhas levam
--            supervisao para a mesma loja (transferencia ou promocao).
--      * JANELA_INCOMPATIVEL e CORRECAO_MANUAL_EXISTENTE passam a olhar
--        tambem a janela de supervisao da transferencia que a leva.
--      * Aviso SUPERVISAO_ACOMPANHA em `divergencias` (dry-run e
--        aplicado), com loja de origem e de destino, e o contador
--        `supervisor_vigencia.levadas_na_transferencia` no envelope.
--    Com esta versao, a troca de 04/11 seria UMA carga com duas linhas
--    TRANSFERENCIA, e faria exatamente o que a 152 fez a mao.
--
-- 2. fn_supervisores_replace — recusa abrir por cima de MANUAL
--    A 113 protegeu o FECHAMENTO (ausencia na planilha nao encerra
--    MANUAL). A ABERTURA seguia livre: com a Supervisores.xlsx defasada, o
--    proximo import abriria MARYANE em HELP BONSUCESSO e DJANE em HELP
--    COPACABANA NOVA em current_date, ao lado das janelas MANUAL da 152.
--    Seriam duas supervisoes por pessoa, duas por loja, e a foto
--    reescrita com o estado velho.
--    Decisao do usuario (2026-11-27): recusar a carga INTEIRA, antes de
--    qualquer escrita, devolvendo a lista em `conflitos_manual`:
--      PESSOA_COM_SUPERVISAO_MANUAL — par novo de quem ja supervisiona
--        OUTRA loja por correcao MANUAL;
--      LOJA_COM_SUPERVISAO_MANUAL — par novo numa loja que tem OUTRA
--        pessoa por correcao MANUAL, e a planilha nao a lista ali.
--    Custo declarado: a planilha passa a ser recusada ate refletir as
--    movimentacoes MANUAL. Encerrar uma MANUAL continua sendo ato
--    explicito (REBAIXAMENTO na fn_movimentacoes_replace ou
--    fn_aplicar_mudanca_supervisor(..., 'FIM')).
--
-- CONTRATO COM O angry-man
-- Assinaturas inalteradas: sem sobrecarga, sem mudanca de whitelist e sem
-- redeploy da Edge Function. Os codigos novos (duas pendencias, o aviso e
-- `conflitos_manual`) ganham mensagem no angry-man; sem ela a tela mostra
-- o texto generico, mas a carga ja e recusada ou aplicada corretamente.
--
-- Executar no Supabase SQL Editor.
-- =====================================================

-- fn_movimentacoes_replace — vigente na 144
CREATE OR REPLACE FUNCTION public.fn_movimentacoes_replace(
    p_movimentos     jsonb,
    p_validar_apenas boolean DEFAULT true
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
SET statement_timeout = '120s'
AS $fn$
DECLARE
    v_len            integer;
    v_pendencias     jsonb;
    v_divergencias   jsonb;
    v_cv_fechadas    integer := 0;
    v_cv_abertas     integer := 0;
    v_sv_fechadas    integer := 0;
    v_sv_abertas     integer := 0;
    v_sv_sucessao    integer := 0;
    v_sv_levadas     integer := 0;
    v_foto_ins       integer := 0;
    v_foto_del       integer := 0;
    v_row            record;
    v_loja_atual     uuid;
    v_n              integer;
BEGIN
    IF p_movimentos IS NULL OR jsonb_typeof(p_movimentos) <> 'array' THEN
        RETURN jsonb_build_object(
            'aplicado', false, 'validar_apenas', p_validar_apenas,
            'error', 'O payload deve ser um array JSON.',
            'pendencias', jsonb_build_array(jsonb_build_object(
                'linha', 0, 'codigo', 'PAYLOAD_INVALIDO')));
    END IF;

    v_len := jsonb_array_length(p_movimentos);

    IF v_len = 0 THEN
        RETURN jsonb_build_object(
            'aplicado', false, 'validar_apenas', p_validar_apenas,
            'error', 'Nenhuma movimentacao recebida.',
            'pendencias', '[]'::jsonb);
    END IF;

    -- Serializa contra outra carga de movimentacao. Chave diferente da
    -- 097 (20260831) de proposito: as duas funcoes tocam os mesmos
    -- ledgers e nao podem correr juntas.
    PERFORM pg_catalog.pg_advisory_xact_lock(20260909);

    -- `ON COMMIT DROP` so libera o nome no COMMIT: duas chamadas na MESMA
    -- transacao (dry-run e aplicacao juntos, por exemplo) falhariam com
    -- "relation already exists" antes de validar nada. Guarda igual a da
    -- 095 para `hc_plan`.
    IF EXISTS (
        SELECT 1 FROM pg_catalog.pg_class c
        WHERE c.relname = 'mv_pendencias'
          AND c.relnamespace = pg_catalog.pg_my_temp_schema()
    ) THEN
        DROP TABLE pg_temp.mv_pendencias;
    END IF;
    IF EXISTS (
        SELECT 1 FROM pg_catalog.pg_class c
        WHERE c.relname = 'mv_raw'
          AND c.relnamespace = pg_catalog.pg_my_temp_schema()
    ) THEN
        DROP TABLE pg_temp.mv_raw;
    END IF;
    IF EXISTS (
        SELECT 1 FROM pg_catalog.pg_class c
        WHERE c.relname = 'mv'
          AND c.relnamespace = pg_catalog.pg_my_temp_schema()
    ) THEN
        DROP TABLE pg_temp.mv;
    END IF;

    CREATE TEMP TABLE mv_pendencias (
        linha  integer NOT NULL,
        codigo text    NOT NULL
    ) ON COMMIT DROP;

    CREATE TEMP TABLE mv_raw ON COMMIT DROP AS
    SELECT
        CASE WHEN coalesce(e.value->>'linha', '') ~ '^[0-9]+$'
             THEN (e.value->>'linha')::integer
             ELSE e.ordinality::integer + 1 END           AS linha,
        btrim(coalesce(e.value->>'nome', ''))             AS nome,
        public.fn_normalizar_nome(btrim(coalesce(e.value->>'nome', '')))   AS nn,
        upper(btrim(coalesce(e.value->>'tipo', '')))      AS tipo,
        btrim(coalesce(e.value->>'loja_destino', ''))     AS destino_txt,
        btrim(coalesce(e.value->>'data_efetiva', ''))     AS data_txt
    FROM jsonb_array_elements(p_movimentos)
         WITH ORDINALITY AS e(value, ordinality);

    -- ---- Fase 1: sintaxe ----
    -- Separada das demais para que NENHUMA expressao tente converter
    -- texto malformado, mesmo se o otimizador reordenar predicados.
    -- Mesmo cuidado (e mesmo motivo) da 097.
    INSERT INTO mv_pendencias
    SELECT linha,
           CASE
             WHEN nome = '' THEN 'NOME_AUSENTE'
             WHEN tipo NOT IN ('TRANSFERENCIA', 'PROMOCAO', 'REBAIXAMENTO')
               THEN 'TIPO_INVALIDO'
             WHEN data_txt !~ '^\d{4}-\d{2}-\d{2}$' THEN 'DATA_INVALIDA'
             ELSE 'LOJA_INVALIDA'
           END
    FROM mv_raw
    WHERE nome = ''
       OR tipo NOT IN ('TRANSFERENCIA', 'PROMOCAO', 'REBAIXAMENTO')
       OR data_txt !~ '^\d{4}-\d{2}-\d{2}$'
       -- destino e obrigatorio em TRANSFERENCIA e PROMOCAO; opcional em
       -- REBAIXAMENTO (vazio = mantem a loja de consultor onde esta).
       OR (tipo IN ('TRANSFERENCIA', 'PROMOCAO') AND destino_txt = '')
       OR (destino_txt <> '' AND destino_txt !~
           '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$');

    IF EXISTS (SELECT 1 FROM mv_pendencias) THEN
        SELECT jsonb_agg(jsonb_build_object('linha', linha, 'codigo', codigo)
                         ORDER BY linha)
          INTO v_pendencias FROM mv_pendencias;
        RETURN jsonb_build_object(
            'aplicado', false, 'validar_apenas', p_validar_apenas,
            'error', 'Pendencias impedem a importacao.',
            'pendencias', v_pendencias, 'recebidas', v_len);
    END IF;

    -- Componentes fora de faixa, ainda sem chamar to_date.
    INSERT INTO mv_pendencias
    SELECT linha, 'DATA_INVALIDA' FROM mv_raw
    WHERE substring(data_txt, 1, 4)::integer NOT BETWEEN 1900 AND 2100
       OR substring(data_txt, 6, 2)::integer NOT BETWEEN 1 AND 12
       OR substring(data_txt, 9, 2)::integer NOT BETWEEN 1 AND 31;

    IF EXISTS (SELECT 1 FROM mv_pendencias) THEN
        SELECT jsonb_agg(jsonb_build_object('linha', linha, 'codigo', codigo)
                         ORDER BY linha)
          INTO v_pendencias FROM mv_pendencias;
        RETURN jsonb_build_object(
            'aplicado', false, 'validar_apenas', p_validar_apenas,
            'error', 'Pendencias impedem a importacao.',
            'pendencias', v_pendencias, 'recebidas', v_len);
    END IF;

    -- MUDANCA 120 — o dia contra o ULTIMO DIA DO MES, sem to_date.
    -- Mesmo defeito e mesma correcao de fn_movimentacoes_rh_import: o
    -- round-trip que estava aqui herdou o desenho da 097 e herdou junto
    -- o furo. Nesta versao do PostgreSQL `to_date` LANCA em vez de
    -- normalizar, entao 2026-02-31 escapava como excecao 22008 em vez de
    -- virar pendencia DATA_INVALIDA. Medido em 2026-09-09.
    --
    -- `make_date(y, m, 1)` e seguro: ano e mes ja passaram pela faixa no
    -- bloco anterior, e o dia 1 existe em todo mes.
    INSERT INTO mv_pendencias
    SELECT linha, 'DATA_INVALIDA' FROM mv_raw
    WHERE substring(data_txt, 9, 2)::integer > pg_catalog.date_part('day',
              pg_catalog.make_date(
                  substring(data_txt, 1, 4)::integer,
                  substring(data_txt, 6, 2)::integer, 1)
                  + interval '1 month' - interval '1 day');

    IF EXISTS (SELECT 1 FROM mv_pendencias) THEN
        SELECT jsonb_agg(jsonb_build_object('linha', linha, 'codigo', codigo)
                         ORDER BY linha)
          INTO v_pendencias FROM mv_pendencias;
        RETURN jsonb_build_object(
            'aplicado', false, 'validar_apenas', p_validar_apenas,
            'error', 'Pendencias impedem a importacao.',
            'pendencias', v_pendencias, 'recebidas', v_len);
    END IF;

    -- ---- Fase 2: semantica ----
    -- `mv` ja tem os tipos convertidos e a loja atual de cada pessoa
    -- resolvida uma vez so, para as validacoes e a aplicacao usarem a
    -- MESMA leitura. Reconsultar na aplicacao abriria janela para o
    -- estado mudar entre validar e escrever.
    CREATE TEMP TABLE mv ON COMMIT DROP AS
    SELECT
        r.linha, r.nome, r.nn, r.tipo,
        nullif(r.destino_txt, '')::uuid AS loja_destino,
        r.data_txt::date                AS data_efetiva,
        cv.id       AS cv_id,
        cv.loja_id  AS cv_loja,
        cv.vigencia_inicio AS cv_inicio,
        cv.origem   AS cv_origem,
        cv.n_abertas,
        sv.id       AS sv_id,
        sv.loja_id  AS sv_loja,
        sv.vigencia_inicio AS sv_inicio,
        sv.origem   AS sv_origem,
        -- MUDANCA 153 — o cargo acompanha a transferencia. Quem
        -- supervisiona uma loja e e transferido leva a supervisao para o
        -- destino; quem ja supervisiona o destino so move o vinculo.
        (r.tipo = 'TRANSFERENCIA'
         AND sv.id IS NOT NULL
         AND sv.loja_id IS DISTINCT FROM nullif(r.destino_txt, '')::uuid)
                    AS leva_sv
    FROM mv_raw r
    LEFT JOIN LATERAL (
        -- A janela de consultor aberta mais recente. `n_abertas` conta
        -- todas: mais de uma e cobertura temporaria (103/111) e a funcao
        -- nao adivinha qual fechar.
        SELECT v.id, v.loja_id, v.vigencia_inicio, v.origem,
               count(*) OVER ()::integer AS n_abertas
        FROM public.consultor_vigencia v
        WHERE v.nome_normalizado = r.nn AND v.vigencia_fim IS NULL
        ORDER BY v.vigencia_inicio DESC, v.id DESC
        LIMIT 1
    ) cv ON true
    LEFT JOIN LATERAL (
        SELECT v.id, v.loja_id, v.vigencia_inicio, v.origem
        FROM public.supervisor_vigencia v
        WHERE v.nome_normalizado = r.nn AND v.vigencia_fim IS NULL
        ORDER BY v.vigencia_inicio DESC, v.id DESC
        LIMIT 1
    ) sv ON true;

    -- A mesma pessoa duas vezes na mesma carga: a segunda linha leria um
    -- estado que a primeira ja mudou, e `mv` foi resolvida ANTES de
    -- qualquer escrita. Duas movimentacoes da mesma pessoa exigem duas
    -- cargas, em ordem.
    INSERT INTO mv_pendencias
    SELECT min(linha), 'PESSOA_DUPLICADA'
    FROM mv GROUP BY nn HAVING count(*) > 1;

    INSERT INTO mv_pendencias
    SELECT m.linha, 'PESSOA_NAO_ENCONTRADA'
    FROM mv m
    WHERE NOT EXISTS (SELECT 1 FROM public.consultores c
                      WHERE public.fn_normalizar_nome(btrim(c.nome)) = m.nn)
      AND NOT EXISTS (SELECT 1 FROM public.supervisores s
                      WHERE public.fn_normalizar_nome(btrim(s.nome)) = m.nn)
      AND NOT EXISTS (SELECT 1 FROM public.consultor_vigencia v
                      WHERE v.nome_normalizado = m.nn)
      AND NOT EXISTS (SELECT 1 FROM public.supervisor_vigencia v
                      WHERE v.nome_normalizado = m.nn);

    INSERT INTO mv_pendencias
    SELECT m.linha, 'LOJA_NAO_ENCONTRADA'
    FROM mv m
    WHERE m.loja_destino IS NOT NULL
      AND NOT EXISTS (SELECT 1 FROM public.lojas l WHERE l.id = m.loja_destino);

    -- TRANSFERENCIA e PROMOCAO precisam de janela de consultor para
    -- fechar. Sem ela nao ha de onde transferir, e ABRIR sozinho
    -- inventaria um vinculo cuja data de inicio ninguem declarou.
    INSERT INTO mv_pendencias
    SELECT m.linha, 'SEM_JANELA_ABERTA'
    FROM mv m
    WHERE m.tipo IN ('TRANSFERENCIA', 'PROMOCAO') AND m.cv_id IS NULL;

    INSERT INTO mv_pendencias
    SELECT m.linha, 'SEM_SUPERVISAO_ABERTA'
    FROM mv m
    WHERE m.tipo = 'REBAIXAMENTO' AND m.sv_id IS NULL;

    -- Mais de uma janela aberta e cobertura temporaria. Qual fechar nao
    -- se deduz: para e pede decisao humana.
    INSERT INTO mv_pendencias
    SELECT m.linha, 'MULTIPLAS_JANELAS_ABERTAS'
    FROM mv m
    WHERE m.tipo IN ('TRANSFERENCIA', 'PROMOCAO')
      AND coalesce(m.n_abertas, 0) > 1;

    -- Transferir para a loja onde a pessoa ja esta e no-op disfarcado:
    -- fecharia e reabriria a mesma janela, quebrando o historico em duas
    -- sem que nada tenha mudado.
    INSERT INTO mv_pendencias
    SELECT m.linha, 'DESTINO_IGUAL_ORIGEM'
    FROM mv m
    WHERE m.tipo = 'TRANSFERENCIA' AND m.loja_destino = m.cv_loja;

    INSERT INTO mv_pendencias
    SELECT m.linha, 'JA_SUPERVISIONA_DESTINO'
    FROM mv m
    WHERE m.tipo = 'PROMOCAO' AND m.sv_id IS NOT NULL
      AND m.sv_loja = m.loja_destino;

    -- MUDANCA 153 — uma cadeira por loja. Supervisor transferido nao
    -- senta numa loja que ja tem supervisor, a menos que esse supervisor
    -- saia NESTA carga em data igual ou anterior (a troca entre duas
    -- lojas da 152). Sem sucessao implicita: a PROMOCAO encerra o
    -- antecessor porque e isso que ela declara; uma transferencia nao
    -- declara nada sobre quem ja estava no destino.
    INSERT INTO mv_pendencias
    SELECT m.linha, 'DESTINO_COM_SUPERVISOR'
    FROM mv m
    WHERE m.leva_sv
      AND EXISTS (
          SELECT 1 FROM public.supervisor_vigencia v
          WHERE v.loja_id = m.loja_destino
            AND v.vigencia_fim IS NULL
            AND v.nome_normalizado <> m.nn
            AND NOT EXISTS (
                SELECT 1 FROM mv s
                WHERE s.nn = v.nome_normalizado
                  AND s.sv_loja = m.loja_destino
                  AND s.data_efetiva <= m.data_efetiva
                  AND (s.leva_sv
                       OR s.tipo = 'REBAIXAMENTO'
                       OR (s.tipo = 'PROMOCAO'
                           AND s.loja_destino IS DISTINCT FROM s.sv_loja))));

    -- Duas supervisoes chegando a mesma loja na mesma carga: duas
    -- transferencias, ou transferencia e promocao.
    INSERT INTO mv_pendencias
    SELECT m.linha, 'DESTINO_RECEBE_DOIS_SUPERVISORES'
    FROM mv m
    WHERE m.leva_sv
      AND EXISTS (
          SELECT 1 FROM mv o
          WHERE o.linha <> m.linha
            AND o.loja_destino = m.loja_destino
            AND (o.leva_sv OR o.tipo = 'PROMOCAO'));

    -- Fechar em data <= inicio violaria chk_cv_vigencia_ordem /
    -- chk_sv_vigencia_ordem. Recusa antes de tentar.
    INSERT INTO mv_pendencias
    SELECT m.linha, 'JANELA_INCOMPATIVEL'
    FROM mv m
    WHERE (m.tipo IN ('TRANSFERENCIA', 'PROMOCAO')
           AND m.cv_inicio IS NOT NULL AND m.data_efetiva <= m.cv_inicio)
       OR ((m.tipo IN ('PROMOCAO', 'REBAIXAMENTO') OR m.leva_sv)
           AND m.sv_inicio IS NOT NULL AND m.data_efetiva <= m.sv_inicio);

    -- Correcao humana anterior nao se desfaz por carga. Vale tambem aqui:
    -- esta funcao escreve MANUAL, mas uma linha errada dela nao pode
    -- passar por cima de outra correcao MANUAL sem que alguem veja.
    -- Reaplicar de proposito exige corrigir a janela antes.
    INSERT INTO mv_pendencias
    SELECT m.linha, 'CORRECAO_MANUAL_EXISTENTE'
    FROM mv m
    WHERE (m.tipo IN ('TRANSFERENCIA', 'PROMOCAO') AND m.cv_origem = 'MANUAL'
           AND m.cv_inicio = m.data_efetiva)
       OR ((m.tipo IN ('PROMOCAO', 'REBAIXAMENTO') OR m.leva_sv)
           AND m.sv_origem = 'MANUAL'
           AND m.sv_inicio = m.data_efetiva);

    IF EXISTS (SELECT 1 FROM mv_pendencias) THEN
        SELECT jsonb_agg(jsonb_build_object('linha', linha, 'codigo', codigo)
                         ORDER BY linha)
          INTO v_pendencias
        FROM (SELECT DISTINCT linha, codigo FROM mv_pendencias) p;
        RETURN jsonb_build_object(
            'aplicado', false, 'validar_apenas', p_validar_apenas,
            'error', 'Pendencias impedem a importacao.',
            'pendencias', v_pendencias, 'recebidas', v_len);
    END IF;

    -- ---- Divergencias: producao do lado errado da fronteira ----
    -- REPORTA, nao bloqueia. Ver cabecalho: uma guarda estrita teria
    -- recusado a transferencia da CAROLINA por 1 contrato avulso.
    SELECT jsonb_agg(d ORDER BY linha, d->>'codigo') INTO v_divergencias
    FROM (
        SELECT m.linha,
               jsonb_build_object(
                   'linha', m.linha,
                   'codigo', 'PRODUCAO_NA_ORIGEM_APOS_CORTE',
                   'contratos', count(*)::integer,
                   'ultimo', max(ct.data_cadastro::date)) AS d
        FROM mv m
        JOIN public.consultores cs
          ON public.fn_normalizar_nome(btrim(cs.nome)) = m.nn
        JOIN public.contratos ct ON ct.consultor_id = cs.id
        WHERE m.tipo IN ('TRANSFERENCIA', 'PROMOCAO')
          AND ct.loja_id = m.cv_loja
          AND ct.data_cadastro >= m.data_efetiva
        GROUP BY m.linha

        UNION ALL

        SELECT m.linha,
               jsonb_build_object(
                   'linha', m.linha,
                   'codigo', 'PRODUCAO_NO_DESTINO_ANTES_DO_CORTE',
                   'contratos', count(*)::integer,
                   'primeiro', min(ct.data_cadastro::date)) AS d
        FROM mv m
        JOIN public.consultores cs
          ON public.fn_normalizar_nome(btrim(cs.nome)) = m.nn
        JOIN public.contratos ct ON ct.consultor_id = cs.id
        WHERE m.tipo IN ('TRANSFERENCIA', 'PROMOCAO')
          AND ct.loja_id = m.loja_destino
          AND ct.data_cadastro < m.data_efetiva
        GROUP BY m.linha

        UNION ALL

        -- MUDANCA 153 — aviso, nao producao: a linha leva a supervisao
        -- junto. Sai no dry-run e no envelope aplicado, para ninguem
        -- descobrir pelo dashboard que o cargo mudou de loja.
        SELECT m.linha,
               jsonb_build_object(
                   'linha', m.linha,
                   'codigo', 'SUPERVISAO_ACOMPANHA',
                   'loja_origem', lo.nome,
                   'loja_destino', ld.nome) AS d
        FROM mv m
        LEFT JOIN public.lojas lo ON lo.id = m.sv_loja
        LEFT JOIN public.lojas ld ON ld.id = m.loja_destino
        WHERE m.leva_sv
    ) t;

    IF p_validar_apenas THEN
        RETURN jsonb_build_object(
            'aplicado', false, 'validar_apenas', true, 'error', NULL,
            'pendencias', '[]'::jsonb,
            'divergencias', coalesce(v_divergencias, '[]'::jsonb),
            'recebidas', v_len);
    END IF;

    -- ---- Fase 3: aplicacao ----
    -- Linha a linha e em ordem, porque PROMOCAO faz quatro escritas
    -- interdependentes e a sucessao do antecessor depende da data desta
    -- pessoa. Volume esperado: unidades por carga.
    FOR v_row IN SELECT * FROM mv ORDER BY linha LOOP

        -- (1) Consultor: fecha a janela atual e abre na loja nova.
        --     REBAIXAMENTO so entra aqui se `loja_destino` vier e for
        --     diferente da atual — rebaixar nao move de loja por si.
        v_loja_atual := v_row.cv_loja;

        IF v_row.tipo IN ('TRANSFERENCIA', 'PROMOCAO')
           OR (v_row.tipo = 'REBAIXAMENTO'
               AND v_row.loja_destino IS NOT NULL
               AND v_row.loja_destino IS DISTINCT FROM v_loja_atual
               AND v_row.cv_id IS NOT NULL) THEN

            -- PROMOCAO para a loja onde a pessoa JA e consultora nao
            -- mexe no vinculo: so o papel muda.
            IF v_row.loja_destino IS DISTINCT FROM v_loja_atual THEN
                UPDATE public.consultor_vigencia
                   SET vigencia_fim = v_row.data_efetiva,
                       origem       = 'MANUAL'
                 WHERE id = v_row.cv_id;
                v_cv_fechadas := v_cv_fechadas + 1;

                -- `uq_cv_consultor_loja_aberta` impede duas abertas para
                -- a mesma (pessoa, loja). Se ja houver uma na loja de
                -- destino — retorno a uma loja anterior sem ter fechado
                -- la — o INSERT violaria o indice; o NOT EXISTS torna o
                -- caso um no-op em vez de abortar a carga inteira.
                INSERT INTO public.consultor_vigencia
                    (nome, loja_id, vigencia_inicio, vigencia_fim, origem)
                SELECT v_row.nome, v_row.loja_destino, v_row.data_efetiva,
                       NULL, 'MANUAL'
                WHERE NOT EXISTS (
                    SELECT 1 FROM public.consultor_vigencia w
                    WHERE w.nome_normalizado = v_row.nn
                      AND w.loja_id = v_row.loja_destino
                      AND w.vigencia_fim IS NULL);
                -- ROW_COUNT, nao `+ 1`: o NOT EXISTS acima pode nao ter
                -- inserido nada, e o envelope tem de dizer o que
                -- aconteceu, nao o que se pretendia.
                GET DIAGNOSTICS v_n = ROW_COUNT;
                v_cv_abertas := v_cv_abertas + v_n;
            END IF;
        END IF;

        -- (2) Supervisao.
        IF v_row.tipo = 'PROMOCAO' THEN
            -- Fecha a supervisao anterior DA PESSOA, se houver (mudanca
            -- de loja supervisionada).
            IF v_row.sv_id IS NOT NULL THEN
                UPDATE public.supervisor_vigencia
                   SET vigencia_fim = v_row.data_efetiva,
                       origem       = 'MANUAL'
                 WHERE id = v_row.sv_id;
                v_sv_fechadas := v_sv_fechadas + 1;
            END IF;

            -- Sucessao: o antecessor da loja de destino fecha na data do
            -- sucessor. A cadeira nao fica vaga nem com dois ocupantes —
            -- mesma regra da 082, e o que a 110 fez a mao para BARBARA.
            -- `vigencia_inicio < data` evita violar chk_sv_vigencia_ordem
            -- quando o antecessor comecou no mesmo dia ou depois.
            UPDATE public.supervisor_vigencia v
               SET vigencia_fim = v_row.data_efetiva,
                   origem       = 'MANUAL'
             WHERE v.loja_id = v_row.loja_destino
               AND v.vigencia_fim IS NULL
               AND v.nome_normalizado <> v_row.nn
               AND v.vigencia_inicio < v_row.data_efetiva;
            GET DIAGNOSTICS v_sv_sucessao = ROW_COUNT;
            v_sv_fechadas := v_sv_fechadas + v_sv_sucessao;

            DELETE FROM public.supervisores s
             WHERE s.loja_id = v_row.loja_destino
               AND public.fn_normalizar_nome(btrim(s.nome)) <> v_row.nn;
            -- Acumula: `GET DIAGNOSTICS` sobrescreve, e o loop passa por
            -- varias linhas. Somar e o que faz o envelope descrever a
            -- carga inteira em vez da ultima iteracao.
            GET DIAGNOSTICS v_n = ROW_COUNT;
            v_foto_del := v_foto_del + v_n;

            INSERT INTO public.supervisor_vigencia
                (nome, loja_id, vigencia_inicio, vigencia_fim, origem)
            SELECT v_row.nome, v_row.loja_destino, v_row.data_efetiva,
                   NULL, 'MANUAL'
            WHERE NOT EXISTS (
                SELECT 1 FROM public.supervisor_vigencia w
                WHERE w.nome_normalizado = v_row.nn
                  AND w.loja_id = v_row.loja_destino
                  AND w.vigencia_fim IS NULL);
            GET DIAGNOSTICS v_n = ROW_COUNT;
            v_sv_abertas := v_sv_abertas + v_n;

            INSERT INTO public.supervisores (nome, loja_id, regiao_id)
            SELECT v_row.nome, v_row.loja_destino, l.regiao_id
            FROM public.lojas l WHERE l.id = v_row.loja_destino
            ON CONFLICT (nome, loja_id) DO NOTHING;
            GET DIAGNOSTICS v_n = ROW_COUNT;
            v_foto_ins := v_foto_ins + v_n;

        ELSIF v_row.tipo = 'REBAIXAMENTO' THEN
            UPDATE public.supervisor_vigencia
               SET vigencia_fim = v_row.data_efetiva,
                   origem       = 'MANUAL'
             WHERE id = v_row.sv_id;
            v_sv_fechadas := v_sv_fechadas + 1;

            -- Sai da foto de supervisores. A janela de consultor
            -- permanece: a pessoa volta a ser contada no denominador da
            -- loja, que e justamente o efeito do rebaixamento.
            DELETE FROM public.supervisores s
             WHERE public.fn_normalizar_nome(btrim(s.nome)) = v_row.nn
               AND s.loja_id IS NOT DISTINCT FROM v_row.sv_loja;
            GET DIAGNOSTICS v_n = ROW_COUNT;
            v_foto_del := v_foto_del + v_n;

        ELSIF v_row.leva_sv THEN
            -- MUDANCA 153 — fecha a supervisao na loja antiga. Abrir no
            -- destino fica para depois do laco: numa troca entre duas
            -- lojas, a cadeira de destino so vaga quando a outra linha
            -- fecha a dela, e a ordem das linhas nao pode decidir isso.
            -- `vigencia_fim IS NULL`: uma PROMOCAO desta carga pode ter
            -- fechado a janela por sucessao — a primeira data vence.
            UPDATE public.supervisor_vigencia
               SET vigencia_fim = v_row.data_efetiva,
                   origem       = 'MANUAL'
             WHERE id = v_row.sv_id
               AND vigencia_fim IS NULL;
            GET DIAGNOSTICS v_n = ROW_COUNT;
            v_sv_fechadas := v_sv_fechadas + v_n;

            DELETE FROM public.supervisores s
             WHERE public.fn_normalizar_nome(btrim(s.nome)) = v_row.nn
               AND s.loja_id IS NOT DISTINCT FROM v_row.sv_loja;
            GET DIAGNOSTICS v_n = ROW_COUNT;
            v_foto_del := v_foto_del + v_n;
        END IF;
    END LOOP;

    -- MUDANCA 153 — abre no destino a supervisao de quem a levou, depois
    -- do laco: todas as cadeiras que vagam nesta carga ja vagaram.
    INSERT INTO public.supervisor_vigencia
        (nome, loja_id, vigencia_inicio, vigencia_fim, origem)
    SELECT m.nome, m.loja_destino, m.data_efetiva, NULL, 'MANUAL'
    FROM mv m
    WHERE m.leva_sv
      AND NOT EXISTS (
          SELECT 1 FROM public.supervisor_vigencia w
          WHERE w.nome_normalizado = m.nn
            AND w.loja_id = m.loja_destino
            AND w.vigencia_fim IS NULL);
    GET DIAGNOSTICS v_sv_levadas = ROW_COUNT;
    v_sv_abertas := v_sv_abertas + v_sv_levadas;

    INSERT INTO public.supervisores (nome, loja_id, regiao_id)
    SELECT m.nome, m.loja_destino, l.regiao_id
    FROM mv m
    JOIN public.lojas l ON l.id = m.loja_destino
    WHERE m.leva_sv
    ON CONFLICT (nome, loja_id) DO NOTHING;
    GET DIAGNOSTICS v_n = ROW_COUNT;
    v_foto_ins := v_foto_ins + v_n;

    RETURN jsonb_build_object(
        'aplicado', true, 'validar_apenas', false, 'error', NULL,
        'pendencias', '[]'::jsonb,
        'divergencias', coalesce(v_divergencias, '[]'::jsonb),
        'recebidas', v_len,
        'consultor_vigencia', jsonb_build_object(
            'fechadas', v_cv_fechadas, 'abertas', v_cv_abertas),
        'supervisor_vigencia', jsonb_build_object(
            'fechadas', v_sv_fechadas, 'abertas', v_sv_abertas,
            'levadas_na_transferencia', v_sv_levadas),
        'foto_supervisores', jsonb_build_object(
            'inseridos', v_foto_ins, 'removidos', v_foto_del));
END;
$fn$;


-- fn_supervisores_replace — vigente na 144
CREATE OR REPLACE FUNCTION public.fn_supervisores_replace(p_rows jsonb)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_min_linhas    integer := 30;
    v_sentinela     uuid := '00000000-0000-0000-0000-000000000000';
    v_payload_len   integer;
    v_count_before  integer := 0;
    v_count_after   integer := 0;
    v_sem_loja      integer := 0;
    v_abertas       integer := 0;
    v_fechadas      integer := 0;
    v_por_sucessao  integer := 0;
    v_sem_data      integer := 0;
    v_recusados     integer := 0;
    v_manuais       jsonb;
    v_divergencias  jsonb;
    v_conflitos     jsonb;
    v_hoje          date := current_date;
BEGIN
    IF p_rows IS NULL OR jsonb_typeof(p_rows) <> 'array' THEN
        RETURN jsonb_build_object(
            'count', 0,
            'error', 'Payload ausente ou nao e um array JSON.');
    END IF;

    v_payload_len := jsonb_array_length(p_rows);

    IF v_payload_len < v_min_linhas THEN
        RETURN jsonb_build_object(
            'count', 0,
            'error', format(
                'Planilha com %s linhas — abaixo do minimo esperado (%s). '
                'Substituicao abortada (base preservada).',
                v_payload_len, v_min_linhas));
    END IF;

    PERFORM pg_advisory_xact_lock(20260709);

    SELECT count(*) INTO v_count_before FROM supervisores;

    DROP TABLE IF EXISTS _sup_incoming;
    CREATE TEMP TABLE _sup_incoming ON COMMIT DROP AS
    SELECT DISTINCT ON (r.nome_norm, r.loja_key)
        r.nome,
        r.loja_id,
        COALESCE(l.regiao_id, r.regiao_id) AS regiao_id,
        r.nome_norm,
        r.loja_key,
        COALESCE(r.vigencia_inicio, v_hoje) AS inicio,
        r.vigencia_inicio                   AS inicio_informado
    FROM (
        SELECT
            j.nome,
            j.loja_id,
            j.regiao_id,
            j.vigencia_inicio,
            public.fn_normalizar_nome(btrim(j.nome))
                AS nome_norm,
            coalesce(j.loja_id, v_sentinela) AS loja_key
        FROM jsonb_to_recordset(p_rows)
             AS j(nome text, loja_id uuid, regiao_id uuid,
                  vigencia_inicio date)
        WHERE j.nome IS NOT NULL AND btrim(j.nome) <> ''
    ) r
    LEFT JOIN lojas l ON l.id = r.loja_id;

    -- (a) Pares novos — precisam ser conhecidos ANTES de abrir, porque a
    --     data deles e o que fecha o antecessor da mesma loja.
    DROP TABLE IF EXISTS _sup_novos;
    CREATE TEMP TABLE _sup_novos ON COMMIT DROP AS
    SELECT i.*
    FROM _sup_incoming i
    WHERE NOT EXISTS (
        SELECT 1 FROM supervisor_vigencia v
        WHERE v.nome_normalizado = i.nome_norm
          AND coalesce(v.loja_id, v_sentinela) = i.loja_key
          AND v.vigencia_fim IS NULL
    );

    -- MUDANCA 153 — a planilha nao abre supervisao por cima de correcao
    -- MANUAL. A 113 protegeu o FECHAMENTO; a ABERTURA seguia livre, e
    -- uma planilha defasada abria o par velho em current_date ao lado da
    -- janela MANUAL. Recusa a carga INTEIRA antes de qualquer escrita
    -- (decisao do usuario, 2026-11-27). Encerrar a MANUAL e ato
    -- explicito: fn_movimentacoes_replace ou fn_aplicar_mudanca_supervisor.
    SELECT jsonb_agg(t.c ORDER BY t.c->>'nome', t.c->>'codigo')
      INTO v_conflitos
    FROM (
        -- (1) a pessoa ja supervisiona OUTRA loja por correcao MANUAL
        SELECT jsonb_build_object(
                   'codigo',          'PESSOA_COM_SUPERVISAO_MANUAL',
                   'nome',            n.nome,
                   'loja_planilha',   ln.nome,
                   'loja_manual',     lv.nome,
                   'ocupante_manual', v.nome,
                   'desde',           v.vigencia_inicio) AS c
        FROM _sup_novos n
        JOIN supervisor_vigencia v
          ON v.nome_normalizado = n.nome_norm
         AND v.vigencia_fim IS NULL
         AND v.origem = 'MANUAL'
         AND coalesce(v.loja_id, v_sentinela) <> n.loja_key
        LEFT JOIN lojas ln ON ln.id = n.loja_id
        LEFT JOIN lojas lv ON lv.id = v.loja_id

        UNION ALL

        -- (2) a loja tem OUTRA pessoa por correcao MANUAL, que a planilha
        --     nao lista ali: a guarda da 113 preservaria a janela dela e
        --     a loja ficaria com dois supervisores.
        SELECT jsonb_build_object(
                   'codigo',          'LOJA_COM_SUPERVISAO_MANUAL',
                   'nome',            n.nome,
                   'loja_planilha',   ln.nome,
                   'loja_manual',     ln.nome,
                   'ocupante_manual', v.nome,
                   'desde',           v.vigencia_inicio)
        FROM _sup_novos n
        JOIN supervisor_vigencia v
          ON n.loja_id IS NOT NULL
         AND v.loja_id = n.loja_id
         AND v.vigencia_fim IS NULL
         AND v.origem = 'MANUAL'
         AND v.nome_normalizado <> n.nome_norm
        LEFT JOIN lojas ln ON ln.id = n.loja_id
        WHERE NOT EXISTS (
            SELECT 1 FROM _sup_incoming i
            WHERE i.nome_norm = v.nome_normalizado
              AND i.loja_key = v.loja_id)
    ) t;

    IF v_conflitos IS NOT NULL THEN
        RETURN jsonb_build_object(
            'count', 0,
            'error', format(
                'A planilha contradiz %s supervisao(oes) registrada(s) por '
                'correcao MANUAL. Nada foi gravado (base preservada): '
                'corrija a planilha ou encerre a supervisao antes.',
                jsonb_array_length(v_conflitos)),
            'conflitos_manual', v_conflitos);
    END IF;

    -- (b) Saidas, com a data resolvida por sucessao quando houver.
    --     `origem` entra aqui para o UPDATE poder preservar MANUAL.
    DROP TABLE IF EXISTS _sup_saidas;
    CREATE TEMP TABLE _sup_saidas ON COMMIT DROP AS
    SELECT
        v.id,
        v.nome,
        v.loja_id,
        v.vigencia_inicio,
        v.origem,
        suc.inicio IS NOT NULL AS por_sucessao,
        coalesce(suc.inicio, v_hoje) AS fim
    FROM supervisor_vigencia v
    LEFT JOIN LATERAL (
        -- Sucessor = supervisor novo da MESMA loja. Loja nula nao tem
        -- "mesma loja" que faca sentido, entao nao sucede.
        SELECT min(n.inicio) AS inicio
        FROM _sup_novos n
        WHERE v.loja_id IS NOT NULL
          AND n.loja_key = v.loja_id
    ) suc ON true
    WHERE v.vigencia_fim IS NULL
      AND NOT EXISTS (
          SELECT 1 FROM _sup_incoming i
          WHERE i.nome_norm = v.nome_normalizado
            AND i.loja_key = coalesce(v.loja_id, v_sentinela)
      );

    -- Fecha so as janelas validas. Uma data de fim <= inicio criaria
    -- janela invalida (chk_sv_vigencia_ordem) ou de duracao zero: nao
    -- fecha e reporta, em vez de abortar o import inteiro.
    --
    -- MUDANCA 113: `origem <> 'MANUAL'`. Correcao humana nao se desfaz
    -- por ausencia numa planilha; sai em `manuais_preservadas`.
    UPDATE supervisor_vigencia v
       SET vigencia_fim = s.fim
      FROM _sup_saidas s
     WHERE s.id = v.id
       AND s.fim > v.vigencia_inicio
       AND s.origem <> 'MANUAL';
    GET DIAGNOSTICS v_fechadas = ROW_COUNT;

    SELECT
        count(*) FILTER (WHERE origem <> 'MANUAL'
                           AND por_sucessao AND fim > vigencia_inicio),
        count(*) FILTER (WHERE origem <> 'MANUAL'
                           AND NOT por_sucessao AND fim > vigencia_inicio),
        count(*) FILTER (WHERE origem <> 'MANUAL' AND fim <= vigencia_inicio)
      INTO v_por_sucessao, v_sem_data, v_recusados
    FROM _sup_saidas;

    SELECT jsonb_agg(jsonb_build_object(
               'nome', s.nome,
               'loja', l.nome,
               'desde', s.vigencia_inicio,
               'fim_que_seria_aplicado', s.fim))
      INTO v_manuais
    FROM _sup_saidas s
    LEFT JOIN lojas l ON l.id = s.loja_id
    WHERE s.origem = 'MANUAL';

    -- (c) Abre os pares novos na data informada, marcando procedencia.
    INSERT INTO supervisor_vigencia (nome, loja_id, vigencia_inicio, origem)
    SELECT n.nome, n.loja_id, n.inicio, 'ETL' FROM _sup_novos n;
    GET DIAGNOSTICS v_abertas = ROW_COUNT;

    -- (d) Divergencias: planilha discorda de vigencia JA aberta.
    --     Decisao do usuario: apenas reportar. Corrigir e ato explicito,
    --     via fn_aplicar_mudanca_supervisor(..., 'CORRIGIR_INICIO').
    SELECT jsonb_agg(jsonb_build_object(
               'nome', i.nome,
               'loja', l.nome,
               'planilha', i.inicio_informado,
               'ledger', v.vigencia_inicio,
               'origem', v.origem))
      INTO v_divergencias
    FROM _sup_incoming i
    JOIN supervisor_vigencia v
      ON v.nome_normalizado = i.nome_norm
     AND coalesce(v.loja_id, v_sentinela) = i.loja_key
     AND v.vigencia_fim IS NULL
    LEFT JOIN lojas l ON l.id = i.loja_id
    WHERE i.inicio_informado IS NOT NULL
      AND i.inicio_informado <> v.vigencia_inicio;

    -- (e) `supervisores` segue sendo a foto: reescrita por inteiro.
    --     `WHERE true` requerido pela extensao safeupdate do Supabase.
    DELETE FROM supervisores WHERE true;

    INSERT INTO supervisores (nome, loja_id, regiao_id)
    SELECT i.nome, i.loja_id, i.regiao_id FROM _sup_incoming i;
    GET DIAGNOSTICS v_count_after = ROW_COUNT;

    SELECT count(*) INTO v_sem_loja FROM supervisores WHERE loja_id IS NULL;

    RETURN jsonb_build_object(
        'count',                 v_count_after,
        'count_before',          v_count_before,
        'sem_loja',              v_sem_loja,
        'vigencias_abertas',     v_abertas,
        'vigencias_fechadas',    v_fechadas,
        'fechadas_por_sucessao', v_por_sucessao,
        'fechadas_sem_data',     v_sem_data,
        'fechamentos_recusados', v_recusados,
        'manuais_preservadas',   coalesce(v_manuais, '[]'::jsonb),
        'divergencias',          coalesce(v_divergencias, '[]'::jsonb),
        'data_efetiva',          v_hoje,
        'error',                 NULL
    );

EXCEPTION WHEN OTHERS THEN
    -- Transacao implicita revertida: nem a foto nem o ledger persistem.
    RETURN jsonb_build_object('count', 0, 'error', SQLERRM);
END;
$$;
