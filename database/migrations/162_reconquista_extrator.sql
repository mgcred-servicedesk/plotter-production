-- =====================================================
-- Migracao 162: Reconquista — Extrator de Reconquistas (KPI >= 11/2026)
--
-- Adiciona:
--   - reconquista_extrator                   (tabela, por periodo)
--   - v_reconquista_extrator                 (view de leitura)
--   - fn_importar_reconquista_extrator()     (RPC de import)
--
-- MOTIVACAO (decisao do usuario em 2026-12-08)
-- A partir da apuracao de 11/2026 as Efetivadas da Reconquista deixam
-- de ser a contagem da liga (`qtde = 1`, migration 127) e passam a ser
-- os clientes ELEGIVEIS do "Extrator - Reconquistas" do BI: uma linha
-- por cliente reconquistado, com "Mes da reconquista" = AAAAMM da
-- macica em que a reconquista caiu (202611 = Macica 05/10 a 04/11 =
-- apuracao 11/2026). A liga continua sendo importada, como metrica
-- propria e secundaria; as duas nao se somam.
--
-- Primeiro arquivo (11/2026): 261 linhas, 260 ELEGIVEL, 1 NAO ELEGIVEL.
-- A liga de 11/2026 conta 190; 188 delas estao no extrator.
--
-- CHAVE = ADE, NUNCA A MATRICULA (LGPD)
-- O extrator do BI so traz `Matricula` como chave do cliente. O
-- importador (angry-man) traduz matricula -> co_adesao em memoria
-- com o "Extrator - Geral" do mesmo mes (nu_matricula + co_adesao; no
-- arquivo de 11/2026 a cobertura foi 261/261, ADE unica por matricula)
-- e envia SO a ADE. A lista fechada de chaves abaixo recusa
-- `nu_matricula`/`matricula`: um importador que vaze a matricula
-- falha alto, nada e gravado.
--
-- POR PERIODO, COMO A LIGA
-- O periodo e escolhido no importador e precisa bater com o "Mes da
-- reconquista" de TODAS as linhas (a RPC recusa o lote inteiro se nao
-- bater). Reimportar substitui so o periodo.
--
-- NAO ELEGIVEL E GUARDADO
-- A conta e `elegivel = true` (dashboard); a linha NAO ELEGIVEL fica
-- no analitico. Flag vazia ou desconhecida recusa o lote (como na
-- Promessa Diaria, 137): aqui a flag e a conta, ausencia e erro.
--
-- ATRIBUICAO
-- Loja por cod_bmg (prefixo de `Loja`) com sucessora aplicada (053/127);
-- consultor por nome igual SEM diferenca de caixa + loja (criterio da
-- 143, nao ILIKE: `%`/`_` no nome nao viram curinga). O texto do
-- arquivo fica guardado e a view cai nele quando a FK nao resolve.
-- `Nivel de atribuicao` (N1..N4) e so informativo (decisao do usuario):
-- nao muda a conta nem a atribuicao.
--
-- RLS — mesmo tratamento de reconquista_liga (127): deny explicito
-- para anon/authenticated + REVOKE; leitura por service_role e recorte
-- client-side (_filtro_rls_reconquista) sobre loja/regiao/consultor.
--
-- Depende de: periodos, lojas, regioes, consultores (schema base).
-- =====================================================


-- ===========================================
-- 1. Tabela
-- ===========================================

CREATE TABLE IF NOT EXISTS public.reconquista_extrator (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    periodo_id          UUID NOT NULL
                            REFERENCES public.periodos (id)
                            ON DELETE CASCADE,
    co_adesao           BIGINT  NOT NULL,
    mes_reconquista     INTEGER NOT NULL,
    dt_promessa         DATE,
    origem              TEXT,
    janela_promessa     TEXT,
    macica_promessa     INTEGER,
    canal_promessa      TEXT,
    nivel_atribuicao    TEXT,
    flag_elegibilidade  TEXT    NOT NULL,
    elegivel            BOOLEAN NOT NULL,

    -- Origem (texto bruto do arquivo + FK resolvida no import)
    no_franquia         TEXT,
    cod_bmg             INTEGER,
    loja_id             UUID REFERENCES public.lojas (id)       ON DELETE SET NULL,
    consultor_nome      TEXT,
    consultor_id        UUID REFERENCES public.consultores (id) ON DELETE SET NULL,

    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_reconquista_extrator_periodo_adesao
        UNIQUE (periodo_id, co_adesao)
);

COMMENT ON TABLE public.reconquista_extrator IS
    'Extrator de Reconquistas do BI: um cliente reconquistado por linha, '
    'por periodo (= "Mes da reconquista"). Fonte das Efetivadas da '
    'Reconquista a partir de 11/2026: count(elegivel) do periodo. Chave '
    '= ADE, traduzida da matricula pelo importador (a matricula nunca e '
    'gravada). Reimport substitui so o periodo '
    '(fn_importar_reconquista_extrator). Migration 162.';

COMMENT ON COLUMN public.reconquista_extrator.mes_reconquista IS
    '"Mes da reconquista" do arquivo (AAAAMM). Igual ao periodo em todas '
    'as linhas (a RPC recusa o lote se nao for).';

COMMENT ON COLUMN public.reconquista_extrator.macica_promessa IS
    'Macica AAAAMM extraida de "Janela da promessa" ("Macica 202611 | '
    '05/10 a 04/11"). Informativa: e a janela da PROMESSA, que pode ser '
    'anterior a da reconquista.';

COMMENT ON COLUMN public.reconquista_extrator.nivel_atribuicao IS
    '"Nivel de atribuicao" do BI (N1 ATENDEU E DIGITOU .. N4 SEM '
    'ATENDIMENTO). So informativo: nao altera conta nem atribuicao.';

CREATE INDEX IF NOT EXISTS idx_reconquista_extrator_periodo
    ON public.reconquista_extrator (periodo_id);


-- ===========================================
-- 2. RLS — deny explicito (mesmo racional da 093/127)
-- ===========================================

ALTER TABLE public.reconquista_extrator ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS pol_reconquista_extrator_deny ON public.reconquista_extrator;

CREATE POLICY pol_reconquista_extrator_deny
    ON public.reconquista_extrator
    FOR ALL
    TO anon, authenticated
    USING (false)
    WITH CHECK (false);

COMMENT ON POLICY pol_reconquista_extrator_deny ON public.reconquista_extrator IS
    'Deny explicito. Carteira de cliente (co_adesao) — mesmo tratamento '
    'de pol_reconquista_liga_deny (127). Todo acesso e por service_role; '
    'o recorte por perfil e client-side (_filtro_rls_reconquista).';

REVOKE ALL ON public.reconquista_extrator FROM anon, authenticated;


-- ===========================================
-- 3. View de leitura
--
-- loja/regiao/consultor com os MESMOS nomes de v_reconquista_liga: o
-- recorte client-side por perfil e o mesmo.
-- ===========================================

CREATE OR REPLACE VIEW public.v_reconquista_extrator
    WITH (security_invoker = on)
AS
SELECT
    re.co_adesao,
    p.ano                                                     AS ano,
    p.mes                                                     AS mes,
    re.mes_reconquista,
    re.dt_promessa,
    re.origem,
    re.janela_promessa,
    re.macica_promessa,
    re.canal_promessa,
    re.nivel_atribuicao,
    re.flag_elegibilidade,
    re.elegivel,
    COALESCE(l.nome, re.no_franquia, '(Nao Identificado)')    AS loja,
    reg.nome                                                  AS regiao,
    COALESCE(con.nome, re.consultor_nome, '(Sem Consultor)')  AS consultor,
    re.no_franquia,
    re.cod_bmg,
    re.consultor_nome,
    (re.consultor_id IS NOT NULL)                             AS consultor_identificado
FROM public.reconquista_extrator re
JOIN public.periodos p           ON p.id   = re.periodo_id
LEFT JOIN public.lojas l         ON l.id   = re.loja_id
LEFT JOIN public.regioes reg     ON reg.id = l.regiao_id
LEFT JOIN public.consultores con ON con.id = re.consultor_id;

COMMENT ON VIEW public.v_reconquista_extrator IS
    'Extrator de Reconquistas com loja/regiao/consultor rotulados e '
    'ano/mes do periodo. Fonte das Efetivadas a partir de 11/2026 '
    '(count elegivel) e do analitico "Reconquistas". '
    'consultor_identificado = false: o consultor do arquivo nao foi '
    'resolvido no cadastro da loja. Migration 162.';

REVOKE ALL ON public.v_reconquista_extrator FROM anon, authenticated;


-- ===========================================
-- 4. RPC de import — valida o lote inteiro, depois substitui o periodo
--
-- Payload: lista de objetos com a lista FECHADA de chaves:
--   co_adesao (int), mes_reconquista (int AAAAMM),
--   dt_promessa ('YYYY-MM-DD' | '' | null), origem, janela_promessa,
--   macica_promessa (int AAAAMM | null), canal_promessa,
--   nivel_atribuicao, flag_elegibilidade, no_franquia, cod_bmg,
--   consultor_nome.
-- Ordem: periodo -> forma -> chaves -> co_adesao ausente -> duplicata ->
-- mes_reconquista -> macica_promessa (formato) -> flag -> DELETE ->
-- INSERT, tudo na mesma transacao. Qualquer recusa aborta o lote; o
-- que estava gravado fica.
-- ===========================================

CREATE OR REPLACE FUNCTION public.fn_importar_reconquista_extrator(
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
    v_ano        INTEGER;
    v_mes        INTEGER;
    v_ref        TEXT;
    v_anomes     INTEGER;
    v_removidos  INTEGER := 0;
    v_qtd        INTEGER;
    v_lista      TEXT;
    v_valores    TEXT;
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

    v_ref    := lpad(v_mes::TEXT, 2, '0') || '/' || v_ano;
    v_anomes := v_ano * 100 + v_mes;

    -- ---------------------------------------
    -- Forma do payload
    -- ---------------------------------------
    IF p_rows IS NULL OR jsonb_typeof(p_rows) <> 'array' THEN
        RAISE EXCEPTION '%', 'Payload invalido: esperado um array JSON de '
            || 'linhas. Nada foi gravado.';
    END IF;

    IF jsonb_array_length(p_rows) = 0 THEN
        RAISE EXCEPTION '%', format(
            'Nenhuma reconquista para %s no lote. Nada foi gravado nem '
            || 'removido (confira o periodo escolhido e o arquivo).', v_ref);
    END IF;

    IF EXISTS (
        SELECT 1 FROM jsonb_array_elements(p_rows) e
        WHERE jsonb_typeof(e) <> 'object'
    ) THEN
        RAISE EXCEPTION '%', 'Payload invalido: toda linha deve ser um '
            || 'objeto JSON. Nada foi gravado.';
    END IF;

    -- Lista FECHADA de chaves: barra matricula, franqueado e afins
    SELECT string_agg(DISTINCT k, ', ' ORDER BY k) INTO v_lista
    FROM jsonb_array_elements(p_rows) e,
         LATERAL jsonb_object_keys(e) k
    WHERE k <> ALL (ARRAY[
        'co_adesao', 'mes_reconquista', 'dt_promessa', 'origem',
        'janela_promessa', 'macica_promessa', 'canal_promessa',
        'nivel_atribuicao', 'flag_elegibilidade', 'no_franquia',
        'cod_bmg', 'consultor_nome'
    ]);

    IF v_lista IS NOT NULL THEN
        RAISE EXCEPTION '%', format(
            'Payload com chave(s) nao permitida(s): %s. O Extrator de '
            || 'Reconquistas nao aceita matricula nem franqueado. Nada foi '
            || 'gravado.', v_lista);
    END IF;

    -- ---------------------------------------
    -- co_adesao ausente ou nao numerico
    -- ---------------------------------------
    SELECT count(*) INTO v_qtd
    FROM jsonb_array_elements(p_rows) e
    WHERE NULLIF(TRIM(e->>'co_adesao'), '') IS NULL
       OR TRIM(e->>'co_adesao') !~ '^[0-9]+$';

    IF v_qtd > 0 THEN
        RAISE EXCEPTION '%', format(
            'Import bloqueado: %s linha(s) sem co_adesao (ADE) valido. Nada '
            || 'foi gravado.', v_qtd);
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
            SELECT TRIM(e->>'co_adesao')::BIGINT AS ade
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
    -- mes_reconquista ausente ou diferente do periodo (lista ate 20 ADEs
    -- com o valor encontrado). O CASE evita cast de valor nao numerico.
    -- ---------------------------------------
    SELECT count(*),
           string_agg(
               f.ade::TEXT || ' (' || COALESCE(f.raw, 'sem mes') || ')',
               ', ' ORDER BY f.ade
           ) FILTER (WHERE f.rn <= 20)
      INTO v_qtd, v_lista
    FROM (
        SELECT x.ade, x.raw, row_number() OVER (ORDER BY x.ade) AS rn
        FROM (
            SELECT TRIM(e->>'co_adesao')::BIGINT AS ade,
                   NULLIF(TRIM(e->>'mes_reconquista'), '') AS raw
            FROM jsonb_array_elements(p_rows) e
        ) x
        WHERE CASE
                  WHEN x.raw ~ '^[0-9]{6}$' THEN x.raw::INTEGER <> v_anomes
                  ELSE true
              END
    ) f;

    IF v_qtd > 0 THEN
        RAISE EXCEPTION '%', format(
            'Import bloqueado: %s linha(s) com "Mes da reconquista" ausente ou '
            || 'diferente do periodo %s (esperado %s). ADEs (valor '
            || 'encontrado): %s%s. Nada foi gravado.',
            v_qtd, v_ref, v_anomes, v_lista,
            CASE WHEN v_qtd > 20 THEN format(' (e mais %s)', v_qtd - 20) ELSE '' END);
    END IF;

    -- ---------------------------------------
    -- macica_promessa: opcional; se vier, so o formato AAAAMM
    -- ---------------------------------------
    SELECT count(*),
           string_agg(f.ade::TEXT || ' (' || f.raw || ')', ', ' ORDER BY f.ade)
               FILTER (WHERE f.rn <= 20)
      INTO v_qtd, v_lista
    FROM (
        SELECT x.ade, x.raw, row_number() OVER (ORDER BY x.ade) AS rn
        FROM (
            SELECT TRIM(e->>'co_adesao')::BIGINT AS ade,
                   NULLIF(TRIM(e->>'macica_promessa'), '') AS raw
            FROM jsonb_array_elements(p_rows) e
        ) x
        WHERE x.raw IS NOT NULL
          AND CASE
                  WHEN x.raw ~ '^[0-9]{6}$' THEN
                      NOT (x.raw::INTEGER BETWEEN 200001 AND 299912
                           AND x.raw::INTEGER % 100 BETWEEN 1 AND 12)
                  ELSE true
              END
    ) f;

    IF v_qtd > 0 THEN
        RAISE EXCEPTION '%', format(
            'Import bloqueado: %s linha(s) com macica da promessa em formato '
            || 'invalido (esperado AAAAMM). ADEs (valor encontrado): %s%s. '
            || 'Nada foi gravado.',
            v_qtd, v_lista,
            CASE WHEN v_qtd > 20 THEN format(' (e mais %s)', v_qtd - 20) ELSE '' END);
    END IF;

    -- ---------------------------------------
    -- Flag vazia/desconhecida (lista ate 20 ADEs + valores vistos).
    -- Normalizacao IDENTICA a do INSERT abaixo (e a da 137).
    -- ---------------------------------------
    SELECT count(*),
           string_agg(f.ade::TEXT, ', ' ORDER BY f.ade) FILTER (WHERE f.rn <= 20),
           string_agg(DISTINCT COALESCE('"' || f.flag || '"', 'nula'), ', ')
      INTO v_qtd, v_lista, v_valores
    FROM (
        SELECT x.ade, x.flag, row_number() OVER (ORDER BY x.ade) AS rn
        FROM (
            SELECT TRIM(e->>'co_adesao')::BIGINT AS ade,
                   e->>'flag_elegibilidade' AS flag
            FROM jsonb_array_elements(p_rows) e
        ) x
        WHERE translate(upper(trim(x.flag)), 'ÍÃ', 'IA') IS NULL
           OR translate(upper(trim(x.flag)), 'ÍÃ', 'IA')
                  NOT IN ('ELEGIVEL', 'NAO ELEGIVEL')
    ) f;

    IF v_qtd > 0 THEN
        RAISE EXCEPTION '%', format(
            'Import bloqueado: %s linha(s) com elegibilidade vazia ou '
            || 'desconhecida (valores: %s). ADEs: %s%s. Esperado ELEGIVEL ou '
            || 'NAO ELEGIVEL. Nada foi gravado.',
            v_qtd, v_valores, v_lista,
            CASE WHEN v_qtd > 20 THEN format(' (e mais %s)', v_qtd - 20) ELSE '' END);
    END IF;

    -- ---------------------------------------
    -- Lote valido: substitui o periodo
    -- ---------------------------------------
    DELETE FROM public.reconquista_extrator WHERE periodo_id = p_periodo_id;
    GET DIAGNOSTICS v_removidos = ROW_COUNT;

    RETURN QUERY
    WITH src AS (
        SELECT
            TRIM(r.co_adesao)::BIGINT                                AS co_adesao,
            TRIM(r.mes_reconquista)::INTEGER                         AS mes_reconquista,
            (NULLIF(TRIM(r.dt_promessa), ''))::DATE                  AS dt_promessa,
            NULLIF(TRIM(r.origem), '')                               AS origem,
            NULLIF(TRIM(r.janela_promessa), '')                      AS janela_promessa,
            (NULLIF(TRIM(r.macica_promessa), ''))::INTEGER           AS macica_promessa,
            NULLIF(TRIM(r.canal_promessa), '')                       AS canal_promessa,
            NULLIF(TRIM(r.nivel_atribuicao), '')                     AS nivel_atribuicao,
            TRIM(r.flag_elegibilidade)                               AS flag_elegibilidade,
            translate(upper(trim(r.flag_elegibilidade)), 'ÍÃ', 'IA') AS flag_norm,
            NULLIF(TRIM(r.no_franquia), '')                          AS no_franquia,
            (NULLIF(TRIM(r.cod_bmg), ''))::INTEGER                   AS cod_bmg,
            NULLIF(TRIM(r.consultor_nome), '')                       AS consultor_nome
        FROM jsonb_to_recordset(p_rows) AS r (
            co_adesao           TEXT,  -- formato ja validado acima
            mes_reconquista     TEXT,  -- idem
            dt_promessa         TEXT,  -- '' tolerado -> NULL
            origem              TEXT,
            janela_promessa     TEXT,
            macica_promessa     TEXT,  -- formato ja validado acima
            canal_promessa      TEXT,
            nivel_atribuicao    TEXT,
            flag_elegibilidade  TEXT,
            no_franquia         TEXT,
            cod_bmg             TEXT,
            consultor_nome      TEXT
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
        -- Consultor: nome igual sem diferenca de caixa + loja (criterio
        -- da 143 — nao ILIKE, para `%`/`_` nao virarem curinga)
        LEFT JOIN LATERAL (
            SELECT c.id AS consultor_id
            FROM public.consultores c
            WHERE s.consultor_nome IS NOT NULL
              AND lower(c.nome) = lower(s.consultor_nome)
              AND (c.loja_id = lj.loja_id OR c.loja_id IS NULL)
            ORDER BY CASE WHEN c.loja_id = lj.loja_id THEN 0 ELSE 1 END, c.nome
            LIMIT 1
        ) cs ON true
    ),
    ins AS (
        INSERT INTO public.reconquista_extrator (
            periodo_id, co_adesao, mes_reconquista, dt_promessa, origem,
            janela_promessa, macica_promessa, canal_promessa,
            nivel_atribuicao, flag_elegibilidade, elegivel,
            no_franquia, cod_bmg, loja_id, consultor_nome, consultor_id
        )
        SELECT
            p_periodo_id, r.co_adesao, r.mes_reconquista, r.dt_promessa,
            r.origem, r.janela_promessa, r.macica_promessa,
            r.canal_promessa, r.nivel_atribuicao,
            r.flag_elegibilidade, (r.flag_norm = 'ELEGIVEL'),
            r.no_franquia, r.cod_bmg, r.loja_id,
            r.consultor_nome, r.consultor_id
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

COMMENT ON FUNCTION public.fn_importar_reconquista_extrator(UUID, JSONB) IS
    'Extrator de Reconquistas: valida o lote inteiro (chaves permitidas, '
    'ADE unica, "Mes da reconquista" = periodo, macica da promessa em '
    'AAAAMM, flag ELEGIVEL/NAO ELEGIVEL) e so entao faz DELETE do periodo '
    '+ INSERT, na mesma transacao. Deriva `elegivel` da flag; resolve '
    'loja_id (cod_bmg + sucessora) e consultor_id (nome sem diferenca de '
    'caixa + loja). Retorna (removidos, inseridos, elegiveis, sem_loja, '
    'sem_consultor) para o log do importador. Migration 162.';

-- Mesmo fechamento da 127/137: so service_role (angry-man via Edge
-- Function reconquista-rpc).
REVOKE EXECUTE ON FUNCTION public.fn_importar_reconquista_extrator(UUID, JSONB)
    FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.fn_importar_reconquista_extrator(UUID, JSONB)
    TO service_role;

NOTIFY pgrst, 'reload schema';


-- =====================================================
-- VALIDACAO — rodar apos aplicar
--
-- 1) Corpo da funcao igual ao arquivo (SQL Editor grava CRLF):
--
--    SELECT md5(replace(prosrc, E'\r', ''))
--    FROM pg_proc
--    WHERE oid = 'public.fn_importar_reconquista_extrator(uuid, jsonb)'::regprocedure;
--
-- 2) Privilegios (esperado: false / false / true) e deny na tabela
--    (esperado: nenhuma linha):
--
--    SELECT has_function_privilege('anon',
--               'public.fn_importar_reconquista_extrator(uuid, jsonb)', 'EXECUTE') AS anon_exec,
--           has_function_privilege('authenticated',
--               'public.fn_importar_reconquista_extrator(uuid, jsonb)', 'EXECUTE') AS auth_exec,
--           has_function_privilege('service_role',
--               'public.fn_importar_reconquista_extrator(uuid, jsonb)', 'EXECUTE') AS sr_exec;
--
--    SELECT table_name, grantee, privilege_type
--    FROM information_schema.role_table_grants
--    WHERE table_name IN ('reconquista_extrator', 'v_reconquista_extrator')
--      AND grantee IN ('anon', 'authenticated');
--
-- 3) Apos importar 11/2026 pelo angry-man (esperado: 261 linhas,
--    260 elegiveis, mes_reconquista unico 202611):
--
--    SELECT ano, mes, mes_reconquista, count(*) AS linhas,
--           count(*) FILTER (WHERE elegivel) AS elegiveis,
--           count(*) FILTER (WHERE NOT consultor_identificado) AS sem_consultor
--    FROM public.v_reconquista_extrator
--    GROUP BY ano, mes, mes_reconquista ORDER BY ano, mes;
--
-- 4) Recusas (smoke test, NAO grava — tudo em ROLLBACK). Cada bloco roda
--    isolado; "recusa" = SELECT falha com a mensagem indicada.
--
--    -- 4a) mes_reconquista diferente do periodo -> recusa "... diferente
--    --     do periodo 11/2026 (esperado 202611) ... 1 (202610)"
--    BEGIN;
--    SELECT * FROM public.fn_importar_reconquista_extrator(
--        (SELECT id FROM public.periodos WHERE ano = 2026 AND mes = 11),
--        '[{"co_adesao":1,"mes_reconquista":202610,"flag_elegibilidade":"ELEGÍVEL"}]');
--    ROLLBACK;
--
--    -- 4b) matricula no payload -> "chave(s) nao permitida(s): nu_matricula"
--    BEGIN;
--    SELECT * FROM public.fn_importar_reconquista_extrator(
--        (SELECT id FROM public.periodos WHERE ano = 2026 AND mes = 11),
--        '[{"co_adesao":1,"mes_reconquista":202611,"flag_elegibilidade":"ELEGÍVEL",
--           "nu_matricula":"123"}]');
--    ROLLBACK;
--
--    -- 4c) ADE duplicada -> "1 ADE(s) duplicada(s) ... 1"
--    BEGIN;
--    SELECT * FROM public.fn_importar_reconquista_extrator(
--        (SELECT id FROM public.periodos WHERE ano = 2026 AND mes = 11),
--        '[{"co_adesao":1,"mes_reconquista":202611,"flag_elegibilidade":"ELEGÍVEL"},
--          {"co_adesao":1,"mes_reconquista":202611,"flag_elegibilidade":"ELEGÍVEL"}]');
--    ROLLBACK;
--
--    -- 4d) flag vazia -> "elegibilidade vazia ou desconhecida (valores: nula)"
--    BEGIN;
--    SELECT * FROM public.fn_importar_reconquista_extrator(
--        (SELECT id FROM public.periodos WHERE ano = 2026 AND mes = 11),
--        '[{"co_adesao":1,"mes_reconquista":202611}]');
--    ROLLBACK;
--
--    -- 4e) lote valido -> ACEITA (inseridos 1, elegiveis 0)
--    BEGIN;
--    SELECT * FROM public.fn_importar_reconquista_extrator(
--        (SELECT id FROM public.periodos WHERE ano = 2026 AND mes = 11),
--        '[{"co_adesao":1,"mes_reconquista":202611,"dt_promessa":"",
--           "flag_elegibilidade":"NÃO ELEGÍVEL","macica_promessa":202611}]');
--    ROLLBACK;
-- =====================================================
