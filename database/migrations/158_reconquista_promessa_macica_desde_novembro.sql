-- =====================================================
-- Migracao 158: Promessa Diaria — vigencia por macica DESDE 11/2026
--
-- Altera:
--   - fn_importar_reconquista_promessa()  (CREATE OR REPLACE a partir do
--                                          corpo da 157; so muda o inicio
--                                          da vigencia: 2026-12-01 ->
--                                          2026-11-01)
--   - COMMENT ON da tabela reconquista_promessa, das colunas macica e
--     dt_promessa, da view v_reconquista_promessa e da funcao.
--
-- MOTIVACAO (decisao do usuario em 2026-12-07, depois da 157)
-- A 157 (ja aplicada, imutavel) colocou o inicio da contagem por macica
-- em 12/2026. O usuario confirmou que as promessas da macica 202612
-- (janela 05/11 a 02/12) — inclusive as datadas em 01-02/12 — pertencem
-- a NOVEMBRO. Logo a vigencia por macica comeca em 11/2026, e a regra
-- M+1 continua: 11/2026 -> 202612; 12/2026 -> 202701; 01/2027 -> 202702.
--
-- CONSEQUENCIA ACEITA PELO USUARIO
--   - 11/2026 sera REIMPORTADO pela macica (202612).
--   - As 26 linhas com dt_promessa entre 01 e 04/11/2026 sao da macica
--     202611 e SAEM de novembro (o reimport de 11/2026 recusa macica
--     diferente de 202612; o importador as descarta).
--   - Ate 10/2026 nada muda: o periodo segue o mes de dt_promessa.
--
-- O QUE NAO MUDA
-- Assinatura, RETURNS TABLE, lista fechada de chaves, todas as
-- validacoes antes do DELETE e suas mensagens, resolucao de loja e de
-- consultor, INSERT, SECURITY DEFINER, SET search_path = '', REVOKE/GRANT
-- so service_role e NOTIFY pgrst — tudo identico a 157. Fora a data de
-- vigencia, o corpo so difere em comentarios internos (12/2026 ->
-- 11/2026). Tabela, colunas e view NAO sao recriadas (so COMMENT ON).
--
-- EDGE FUNCTION reconquista-rpc (angry-man): whitelist por nome da RPC;
-- nada muda — sem redeploy.
--
-- Depende de: 157_reconquista_promessa_macica.sql.
-- Executar no Supabase SQL Editor.
-- =====================================================


-- ===========================================
-- 1. Comentarios — ate 10/2026 pela data; a partir de 11/2026 pela
--    macica M+1
-- ===========================================

COMMENT ON TABLE public.reconquista_promessa IS
    'Promessa Diaria da Reconquista (arquivo do banco, aba Export), uma '
    'linha por proposta (co_adesao = ADE) por periodo. Periodo ate '
    '10/2026: mes de dt_promessa, sem defasagem. Periodo a partir de '
    '11/2026: macica vigente M+1 (coluna macica, migrations 157/158). '
    'Fonte do card Promessas a partir de 09/2026: count(elegivel) do '
    'periodo. Reimport substitui so o periodo '
    '(fn_importar_reconquista_promessa). Sem nu_matricula (LGPD), sem '
    'franqueado e sem cadeia de gerencia.';

COMMENT ON COLUMN public.reconquista_promessa.macica IS
    'Macica vigente (AAAAMM) que o periodo mede: periodo M -> macica M+1 '
    '(11/2026 -> 202612; 12/2026 -> 202701). Extraida pelo importador de '
    'de_janela_macica. Obrigatoria e igual a M+1 a partir do periodo '
    '11/2026 (a RPC recusa o lote); NULL nas linhas importadas antes da '
    'migration 157 e nos periodos ate 10/2026 quando o importador nao a '
    'envia.';

COMMENT ON COLUMN public.reconquista_promessa.dt_promessa IS
    'Data da promessa (vale para a reconquista), como no BI. Ate 10/2026 '
    'define o periodo (a RPC recusa linha fora do mes do periodo); a '
    'partir de 11/2026 o periodo e definido pela macica (M+1) e esta '
    'data so e obrigatoria.';

COMMENT ON VIEW public.v_reconquista_promessa IS
    'Promessa Diaria com loja/regiao/consultor rotulados e ano/mes do '
    'periodo. Fonte do card Promessas V3 (count elegivel, >= 09/2026) e '
    'do analitico "Promessa Diaria". consultor_identificado = false: o '
    'consultor do arquivo nao foi resolvido no cadastro (migration 138) '
    '— o lead vai para o supervisor vigente da loja na quebra por '
    'consultor. macica/janela_macica/dt_ultima_promessa (migration 157): '
    'ate 10/2026 o periodo segue o mes de dt_promessa; a partir de '
    '11/2026 o periodo M mede a macica M+1 (migration 158); macica NULL '
    'em periodo >= 11/2026 = importado pela regra antiga, pede reimport.';


-- ===========================================
-- 2. RPC de import — corpo da 157 com a vigencia em 2026-11-01
-- ===========================================

CREATE OR REPLACE FUNCTION public.fn_importar_reconquista_promessa(
    p_periodo_id UUID,
    p_rows       JSONB
)
RETURNS TABLE (
    removidos     INTEGER,
    inseridos     INTEGER,
    elegiveis     INTEGER,
    sem_loja      INTEGER,
    sem_consultor INTEGER
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_ano              INTEGER;
    v_mes              INTEGER;
    v_ref              TEXT;
    v_por_macica       BOOLEAN;
    v_macica_esperada  INTEGER;
    v_removidos        INTEGER := 0;
    v_qtd              INTEGER;
    v_lista            TEXT;
    v_valores          TEXT;
BEGIN
    -- ---------------------------------------
    -- Periodo
    -- ---------------------------------------
    SELECT p.ano, p.mes INTO v_ano, v_mes
    FROM public.periodos p
    WHERE p.id = p_periodo_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Periodo % inexistente.', p_periodo_id;
    END IF;

    v_ref := lpad(v_mes::TEXT, 2, '0') || '/' || v_ano;

    -- Vigencia por macica (157; desde 11/2026 pela 158): periodo M mede M+1
    v_por_macica      := make_date(v_ano, v_mes, 1) >= DATE '2026-11-01';
    v_macica_esperada := to_char(make_date(v_ano, v_mes, 1)
                                 + INTERVAL '1 month', 'YYYYMM')::INTEGER;

    -- ---------------------------------------
    -- Forma do payload
    -- ---------------------------------------
    IF p_rows IS NULL OR jsonb_typeof(p_rows) <> 'array' THEN
        RAISE EXCEPTION '%', 'Payload invalido: esperado um array JSON de '
            || 'linhas. Nada foi gravado.';
    END IF;

    IF jsonb_array_length(p_rows) = 0 THEN
        RAISE EXCEPTION '%', format(
            'Nenhuma promessa para %s no lote. Nada foi gravado nem removido '
            || '(confira o periodo escolhido e o arquivo).', v_ref);
    END IF;

    IF EXISTS (
        SELECT 1 FROM jsonb_array_elements(p_rows) e
        WHERE jsonb_typeof(e) <> 'object'
    ) THEN
        RAISE EXCEPTION '%', 'Payload invalido: toda linha deve ser um '
            || 'objeto JSON. Nada foi gravado.';
    END IF;

    -- Lista FECHADA de chaves: barra nu_matricula / franqueado / gerencia
    SELECT string_agg(DISTINCT k, ', ' ORDER BY k) INTO v_lista
    FROM jsonb_array_elements(p_rows) e,
         LATERAL jsonb_object_keys(e) k
    WHERE k <> ALL (ARRAY[
        'co_adesao', 'dt_promessa', 'dt_retorno', 'retorno_inss',
        'flag_elegibilidade', 'status_mes_anterior', 'status_cliente_atual',
        'no_franquia', 'cod_bmg', 'supervisor_nome', 'consultor_nome',
        'macica', 'janela_macica', 'dt_ultima_promessa'
    ]);

    IF v_lista IS NOT NULL THEN
        RAISE EXCEPTION '%', format(
            'Payload com chave(s) nao permitida(s): %s. A Promessa Diaria nao '
            || 'aceita nu_matricula, franqueado nem cadeia de gerencia. Nada '
            || 'foi gravado.', v_lista);
    END IF;

    -- ---------------------------------------
    -- co_adesao ausente
    -- ---------------------------------------
    SELECT count(*) INTO v_qtd
    FROM jsonb_array_elements(p_rows) e
    WHERE NULLIF(TRIM(e->>'co_adesao'), '') IS NULL;

    IF v_qtd > 0 THEN
        RAISE EXCEPTION '%', format(
            'Import bloqueado: %s linha(s) sem co_adesao (ADE). Nada foi '
            || 'gravado.', v_qtd);
    END IF;

    -- ---------------------------------------
    -- co_adesao duplicado (lista ate 20 ADEs)
    -- ---------------------------------------
    SELECT count(*),
           string_agg(d.ade::TEXT, ', ' ORDER BY d.ade) FILTER (WHERE d.rn <= 20)
      INTO v_qtd, v_lista
    FROM (
        SELECT x.ade, row_number() OVER (ORDER BY x.ade) AS rn
        FROM (
            SELECT (e->>'co_adesao')::BIGINT AS ade
            FROM jsonb_array_elements(p_rows) e
        ) x
        GROUP BY x.ade
        HAVING count(*) > 1
    ) d;

    IF v_qtd > 0 THEN
        RAISE EXCEPTION '%', format(
            'Import bloqueado: %s ADE(s) duplicada(s) no arquivo para %s: %s%s. '
            || 'Nada foi gravado.',
            v_qtd, v_ref, v_lista,
            CASE WHEN v_qtd > 20 THEN format(' (e mais %s)', v_qtd - 20) ELSE '' END);
    END IF;

    -- ---------------------------------------
    -- Macica (lista ate 20 ADEs com o valor encontrado)
    --   >= 11/2026: obrigatoria e igual a M+1;
    --   <  11/2026: opcional; se vier, so o formato AAAAMM.
    -- O CASE evita o cast de valor nao numerico (OR nao tem ordem
    -- garantida em SQL).
    -- ---------------------------------------
    SELECT count(*),
           string_agg(
               f.ade::TEXT || ' (' || COALESCE(f.raw, 'sem macica') || ')',
               ', ' ORDER BY f.ade
           ) FILTER (WHERE f.rn <= 20)
      INTO v_qtd, v_lista
    FROM (
        SELECT x.ade, x.raw, row_number() OVER (ORDER BY x.ade) AS rn
        FROM (
            SELECT (e->>'co_adesao')::BIGINT AS ade,
                   NULLIF(TRIM(e->>'macica'), '') AS raw
            FROM jsonb_array_elements(p_rows) e
        ) x
        WHERE CASE
                  WHEN v_por_macica THEN
                      CASE WHEN x.raw ~ '^[0-9]{6}$'
                           THEN x.raw::INTEGER <> v_macica_esperada
                           ELSE true
                      END
                  WHEN x.raw IS NULL THEN false
                  WHEN x.raw ~ '^[0-9]{6}$' THEN
                      NOT (x.raw::INTEGER BETWEEN 200001 AND 299912
                           AND x.raw::INTEGER % 100 BETWEEN 1 AND 12)
                  ELSE true
              END
    ) f;

    IF v_qtd > 0 AND v_por_macica THEN
        RAISE EXCEPTION '%', format(
            'Import bloqueado: %s linha(s) sem macica ou com macica diferente '
            || 'da esperada. O periodo %s mede a macica %s (regra M+1). ADEs '
            || '(macica encontrada): %s%s. Nada foi gravado.',
            v_qtd, v_ref, v_macica_esperada, v_lista,
            CASE WHEN v_qtd > 20 THEN format(' (e mais %s)', v_qtd - 20) ELSE '' END);
    ELSIF v_qtd > 0 THEN
        RAISE EXCEPTION '%', format(
            'Import bloqueado: %s linha(s) com macica em formato invalido '
            || '(esperado AAAAMM, ex.: 202612). ADEs (valor encontrado): '
            || '%s%s. Nada foi gravado.',
            v_qtd, v_lista,
            CASE WHEN v_qtd > 20 THEN format(' (e mais %s)', v_qtd - 20) ELSE '' END);
    END IF;

    -- ---------------------------------------
    -- dt_promessa ausente (sempre) ou fora do mes do periodo (so
    -- < 11/2026) — lista ate 20 ADEs
    -- ---------------------------------------
    SELECT count(*),
           string_agg(
               f.ade::TEXT || ' ('
               || COALESCE(to_char(f.dt, 'DD/MM/YYYY'), 'sem data') || ')',
               ', ' ORDER BY f.ade
           ) FILTER (WHERE f.rn <= 20)
      INTO v_qtd, v_lista
    FROM (
        SELECT x.ade, x.dt, row_number() OVER (ORDER BY x.ade) AS rn
        FROM (
            SELECT (e->>'co_adesao')::BIGINT AS ade,
                   (NULLIF(TRIM(e->>'dt_promessa'), ''))::DATE AS dt
            FROM jsonb_array_elements(p_rows) e
        ) x
        WHERE x.dt IS NULL
           OR (NOT v_por_macica
               AND date_trunc('month', x.dt)::DATE <> make_date(v_ano, v_mes, 1))
    ) f;

    IF v_qtd > 0 AND v_por_macica THEN
        RAISE EXCEPTION '%', format(
            'Import bloqueado: %s linha(s) sem dt_promessa: %s%s. Nada foi '
            || 'gravado.',
            v_qtd, v_lista,
            CASE WHEN v_qtd > 20 THEN format(' (e mais %s)', v_qtd - 20) ELSE '' END);
    ELSIF v_qtd > 0 THEN
        RAISE EXCEPTION '%', format(
            'Import bloqueado: %s linha(s) com dt_promessa ausente ou fora de '
            || '%s: %s%s. Nada foi gravado.',
            v_qtd, v_ref, v_lista,
            CASE WHEN v_qtd > 20 THEN format(' (e mais %s)', v_qtd - 20) ELSE '' END);
    END IF;

    -- ---------------------------------------
    -- Flag vazia/desconhecida (lista ate 20 ADEs + valores vistos)
    -- Normalizacao IDENTICA a do INSERT abaixo.
    -- ---------------------------------------
    SELECT count(*),
           string_agg(f.ade::TEXT, ', ' ORDER BY f.ade) FILTER (WHERE f.rn <= 20),
           string_agg(DISTINCT COALESCE('"' || f.flag || '"', 'nula'), ', ')
      INTO v_qtd, v_lista, v_valores
    FROM (
        SELECT x.ade, x.flag, row_number() OVER (ORDER BY x.ade) AS rn
        FROM (
            SELECT (e->>'co_adesao')::BIGINT AS ade,
                   e->>'flag_elegibilidade' AS flag
            FROM jsonb_array_elements(p_rows) e
        ) x
        WHERE translate(upper(trim(x.flag)), 'ÍÃ', 'IA') IS NULL
           OR translate(upper(trim(x.flag)), 'ÍÃ', 'IA')
                  NOT IN ('ELEGIVEL', 'NAO ELEGIVEL')
    ) f;

    IF v_qtd > 0 THEN
        RAISE EXCEPTION '%', format(
            'Import bloqueado: %s linha(s) com flag de elegibilidade vazia ou '
            || 'desconhecida (valores: %s). ADEs: %s%s. Esperado ELEGIVEL ou '
            || 'NAO ELEGIVEL. Nada foi gravado.',
            v_qtd, v_valores, v_lista,
            CASE WHEN v_qtd > 20 THEN format(' (e mais %s)', v_qtd - 20) ELSE '' END);
    END IF;

    -- ---------------------------------------
    -- Lote valido: substitui o periodo
    -- ---------------------------------------
    DELETE FROM public.reconquista_promessa WHERE periodo_id = p_periodo_id;
    GET DIAGNOSTICS v_removidos = ROW_COUNT;

    RETURN QUERY
    WITH src AS (
        SELECT
            r.co_adesao,
            r.dt_promessa,
            (NULLIF(TRIM(r.dt_retorno), ''))::DATE                  AS dt_retorno,
            NULLIF(TRIM(r.retorno_inss), '')                         AS retorno_inss,
            r.flag_elegibilidade,
            translate(upper(trim(r.flag_elegibilidade)), 'ÍÃ', 'IA') AS flag_norm,
            NULLIF(TRIM(r.status_mes_anterior), '')                  AS status_mes_anterior,
            NULLIF(TRIM(r.status_cliente_atual), '')                 AS status_cliente_atual,
            NULLIF(TRIM(r.no_franquia), '')                          AS no_franquia,
            r.cod_bmg,
            NULLIF(TRIM(r.supervisor_nome), '')                      AS supervisor_nome,
            NULLIF(TRIM(r.consultor_nome), '')                       AS consultor_nome,
            (NULLIF(TRIM(r.macica), ''))::INTEGER                    AS macica,
            NULLIF(TRIM(r.janela_macica), '')                        AS janela_macica,
            (NULLIF(TRIM(r.dt_ultima_promessa), ''))::DATE          AS dt_ultima_promessa
        FROM jsonb_to_recordset(p_rows) AS r (
            co_adesao             BIGINT,
            dt_promessa           DATE,
            dt_retorno            TEXT,  -- '' tolerado -> NULL
            retorno_inss          TEXT,
            flag_elegibilidade    TEXT,
            status_mes_anterior   TEXT,
            status_cliente_atual  TEXT,
            no_franquia           TEXT,
            cod_bmg               INTEGER,
            supervisor_nome       TEXT,
            consultor_nome        TEXT,
            macica                TEXT,  -- formato ja validado acima
            janela_macica         TEXT,
            dt_ultima_promessa    TEXT   -- '' tolerado -> NULL
        )
    ),
    resolvido AS (
        SELECT s.*, lj.loja_id, cs.consultor_id
        FROM src s
        -- Loja: cod_bmg ja com sucessora aplicada (criterio da 053/127)
        LEFT JOIN LATERAL (
            SELECT COALESCE(l.sucessora_id, l.id) AS loja_id
            FROM public.lojas l
            WHERE l.cod_bmg = s.cod_bmg
            LIMIT 1
        ) lj ON true
        -- Consultor: nome completo + loja (criterio da 053/127)
        LEFT JOIN LATERAL (
            SELECT c.id AS consultor_id
            FROM public.consultores c
            WHERE s.consultor_nome IS NOT NULL
              AND c.nome ILIKE s.consultor_nome
              AND (c.loja_id = lj.loja_id OR c.loja_id IS NULL)
            ORDER BY CASE WHEN c.loja_id = lj.loja_id THEN 0 ELSE 1 END, c.nome
            LIMIT 1
        ) cs ON true
    ),
    ins AS (
        INSERT INTO public.reconquista_promessa (
            periodo_id, co_adesao, dt_promessa, dt_retorno, retorno_inss,
            flag_elegibilidade, elegivel,
            status_mes_anterior, status_cliente_atual,
            no_franquia, cod_bmg, loja_id,
            supervisor_nome, consultor_nome, consultor_id,
            macica, janela_macica, dt_ultima_promessa
        )
        SELECT
            p_periodo_id, r.co_adesao, r.dt_promessa, r.dt_retorno,
            r.retorno_inss,
            r.flag_elegibilidade, (r.flag_norm = 'ELEGIVEL'),
            r.status_mes_anterior, r.status_cliente_atual,
            r.no_franquia, r.cod_bmg, r.loja_id,
            r.supervisor_nome, r.consultor_nome, r.consultor_id,
            r.macica, r.janela_macica, r.dt_ultima_promessa
        FROM resolvido r
        RETURNING elegivel, loja_id, consultor_id
    )
    SELECT
        v_removidos,
        count(*)::INTEGER,
        (count(*) FILTER (WHERE i.elegivel))::INTEGER,
        (count(*) FILTER (WHERE i.loja_id IS NULL))::INTEGER,
        (count(*) FILTER (WHERE i.consultor_id IS NULL))::INTEGER
    FROM ins i;
END;
$$;

COMMENT ON FUNCTION public.fn_importar_reconquista_promessa(UUID, JSONB) IS
    'Promessa Diaria da Reconquista: valida o lote inteiro (chaves '
    'permitidas, ADE unica, flag ELEGIVEL/NAO ELEGIVEL; periodo ate '
    '10/2026: dt_promessa no mes do periodo; periodo a partir de 11/2026: '
    'macica = M+1, migrations 157/158) e so entao faz DELETE do periodo + '
    'INSERT, na mesma transacao. Deriva `elegivel` da flag; resolve '
    'loja_id (cod_bmg + sucessora) e consultor_id (nome completo + loja). '
    'Retorna (removidos, inseridos, elegiveis, sem_loja, sem_consultor) '
    'para o log do importador.';

-- Mesmo fechamento da 137/157: so service_role (angry-man via Edge
-- Function reconquista-rpc no web, IPC service_role no Electron). CREATE
-- OR REPLACE preserva os privilegios; reaplicados por defesa.
REVOKE EXECUTE ON FUNCTION public.fn_importar_reconquista_promessa(UUID, JSONB)
    FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.fn_importar_reconquista_promessa(UUID, JSONB)
    TO service_role;

NOTIFY pgrst, 'reload schema';


-- =====================================================
-- VALIDACAO — rodar apos aplicar
--
-- 1) Corpo da funcao igual ao arquivo (SQL Editor grava CRLF). Esperado:
--    fd5462b046ead3fd625481c1944157f4
--
--    SELECT md5(replace(prosrc, E'\r', ''))
--    FROM pg_proc
--    WHERE oid = 'public.fn_importar_reconquista_promessa(uuid, jsonb)'::regprocedure;
--
-- 2) Privilegios (esperado: false / false / true):
--
--    SELECT has_function_privilege('anon',
--               'public.fn_importar_reconquista_promessa(uuid, jsonb)', 'EXECUTE') AS anon_exec,
--           has_function_privilege('authenticated',
--               'public.fn_importar_reconquista_promessa(uuid, jsonb)', 'EXECUTE') AS auth_exec,
--           has_function_privilege('service_role',
--               'public.fn_importar_reconquista_promessa(uuid, jsonb)', 'EXECUTE') AS sr_exec;
--
-- 3) Apos REIMPORTAR 11/2026 e 12/2026 pelo angry-man (esperado: 11 ->
--    uma unica linha macica = 202612; 12 -> uma unica linha macica =
--    202701; nenhuma linha com macica NULL nos dois meses; 11/2026 sem
--    as 26 promessas de 01-04/11, que sao da macica 202611):
--
--    SELECT ano, mes, macica, count(*) AS linhas,
--           count(*) FILTER (WHERE elegivel) AS elegiveis,
--           min(dt_promessa) AS dt_promessa_min,
--           max(dt_promessa) AS dt_promessa_max
--    FROM public.v_reconquista_promessa
--    WHERE ano = 2026 AND mes IN (11, 12)
--    GROUP BY ano, mes, macica ORDER BY ano, mes, macica;
--
-- 4) Ate 10/2026 intocado (esperado: mesmas contagens de antes da 158):
--
--    SELECT ano, mes, count(*) AS linhas,
--           count(*) FILTER (WHERE elegivel) AS elegiveis
--    FROM public.v_reconquista_promessa
--    WHERE (ano, mes) <= (2026, 10)
--    GROUP BY ano, mes ORDER BY ano, mes;
--
-- 5) Smoke tests (NAO gravam — tudo em ROLLBACK). Cada bloco roda
--    isolado; "recusa" = SELECT falha com a mensagem indicada, sem
--    apagar o periodo.
--
--    -- 5a) 11/2026 com macica 202611 -> recusa "O periodo 11/2026 mede
--    --     a macica 202612 (regra M+1) ... 1 (202611)"
--    BEGIN;
--    SELECT * FROM public.fn_importar_reconquista_promessa(
--        (SELECT id FROM public.periodos WHERE ano = 2026 AND mes = 11),
--        '[{"co_adesao":1,"dt_promessa":"2026-11-03","flag_elegibilidade":"ELEGÍVEL",
--           "macica":202611,"janela_macica":"Maciça 202611 | 03/10 a 04/11"}]');
--    ROLLBACK;
--
--    -- 5b) 11/2026 sem macica -> recusa "... 1 (sem macica)"
--    BEGIN;
--    SELECT * FROM public.fn_importar_reconquista_promessa(
--        (SELECT id FROM public.periodos WHERE ano = 2026 AND mes = 11),
--        '[{"co_adesao":1,"dt_promessa":"2026-11-10","flag_elegibilidade":"ELEGÍVEL"}]');
--    ROLLBACK;
--
--    -- 5c) 11/2026 com macica 202612 e dt_promessa em 02/12 -> ACEITA
--    --     (inseridos 1; a checagem de mes nao vale neste ramo)
--    BEGIN;
--    SELECT * FROM public.fn_importar_reconquista_promessa(
--        (SELECT id FROM public.periodos WHERE ano = 2026 AND mes = 11),
--        '[{"co_adesao":1,"dt_promessa":"2026-12-02","flag_elegibilidade":"ELEGÍVEL",
--           "macica":202612,"janela_macica":"Maciça 202612 | 05/11 a 02/12"}]');
--    ROLLBACK;
--
--    -- 5d) LEGADO 10/2026 sem macica -> ACEITA (inseridos 1, macica NULL)
--    BEGIN;
--    SELECT * FROM public.fn_importar_reconquista_promessa(
--        (SELECT id FROM public.periodos WHERE ano = 2026 AND mes = 10),
--        '[{"co_adesao":1,"dt_promessa":"2026-10-15","flag_elegibilidade":"ELEGÍVEL"}]');
--    ROLLBACK;
--
--    -- 5e) LEGADO 10/2026 com dt_promessa fora do mes -> recusa
--    --     "... dt_promessa ausente ou fora de 10/2026: 1 (30/09/2026)"
--    BEGIN;
--    SELECT * FROM public.fn_importar_reconquista_promessa(
--        (SELECT id FROM public.periodos WHERE ano = 2026 AND mes = 10),
--        '[{"co_adesao":1,"dt_promessa":"2026-09-30","flag_elegibilidade":"ELEGÍVEL"}]');
--    ROLLBACK;
-- =====================================================
