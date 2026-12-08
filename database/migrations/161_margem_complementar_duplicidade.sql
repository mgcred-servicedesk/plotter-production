-- =====================================================
-- Migracao 161: obter_margem_complementar_temporada ganha duplicidade
--               entre consultores/lojas e posicao na fila de averbacao
--
-- Altera:
--   - obter_margem_complementar_temporada(INTEGER)
--     (DROP + CREATE: o RETURNS TABLE ganha 4 colunas)
--   - obter_margem_complementar_temporada_json(INTEGER) (recriado igual
--     a 160)
--
-- MOTIVACAO (decisoes do usuario, 07/12/2026)
-- Na regra do banco, a proposta de Margem Complementar (MC) digitada
-- PRIMEIRO para o cliente tem o direito de averbar e pagar; so se ela
-- falhar a proxima digitada entra na fila de averbacao. Quando o mesmo
-- cliente e digitado por consultores e/ou lojas distintos, so uma
-- proposta paga. O dashboard aponta essa duplicidade SEM dizer qual e o
-- outro consultor/loja.
--
-- COLUNAS NOVAS (no fim, depois de redigitada_temporada)
--   * duplicidade_cliente BOOLEAN: o cliente tem, na temporada, MC
--     digitada por >= 2 consultores distintos OU >= 2 lojas distintas.
--     Conta TODAS as digitacoes (inclusive canceladas) — decisao do
--     usuario. Redigitacao do mesmo consultor na mesma loja NAO e
--     duplicidade (Regra C ja cobre).
--   * disputa_ativa BOOLEAN: entre as propostas VIVAS (status_mc <>
--     CANCELADO) do cliente ha >= 2 consultores OU >= 2 lojas — as que
--     competem agora na fila. Subconjunto de duplicidade_cliente.
--   * posicao_fila INTEGER: posicao desta proposta entre as VIVAS do
--     cliente na ordem (data_cadastro, contrato_id, id); 1 = tem a vez
--     de averbar. NULL quando a propria proposta esta CANCELADA (saiu da
--     fila; a seguinte sobe). Aproximacao: a base so tem a DATA da
--     digitacao, sem hora; no mesmo dia desempata pelo contrato_id.
--   * chave_cliente INTEGER: chave OPACA do cliente dentro DESTA
--     chamada, so para o app contar clientes distintos no recorte do
--     perfil (RLS client-side). dense_rank sobre md5(cliente_norm) —
--     ordem embaralhada, nunca alfabetica; muda conforme o conjunto da
--     temporada. NUNCA exibir na tela. NULL para nome vazio.
--
-- Sem nome de cliente no retorno (como na 160). Matching pelo nome
-- normalizado (contratos.cliente_norm), mesmo criterio de
-- obter_cancelados_classificados: a base NAO tem CPF, entao homonimos
-- podem gerar falsa duplicidade (risco aceito, como em cancelados).
-- Nome vazio nunca casa (duplicidade/disputa false, posicao propria).
--
-- O resto da semantica (temporada, status_mc, Seguro Prestamista fora,
-- Regra C, regiao point-in-time) e IDENTICO a 160.
--
-- Retrato esperado (07/12/2026, temporada 2027): 57 propostas de 22
-- clientes com duplicidade_cliente; 20 propostas abertas de 10 clientes
-- com disputa_ativa.
--
-- Executar no Supabase SQL Editor. Ordem de deploy: aplicar ANTES do
-- app que le as colunas novas (o app atual ignora colunas extras).
-- =====================================================

BEGIN;

DROP FUNCTION IF EXISTS public.obter_margem_complementar_temporada(INTEGER);

CREATE OR REPLACE FUNCTION public.obter_margem_complementar_temporada(
    p_ano_macica INTEGER
)
RETURNS TABLE (
    id                    UUID,
    contrato_id           BIGINT,
    num_proposta          TEXT,
    data_cadastro         DATE,
    loja                  TEXT,
    regiao                TEXT,
    regiao_atual          TEXT,
    consultor             TEXT,
    banco                 TEXT,
    tipo_operacao         TEXT,
    valor                 NUMERIC,
    status_mc             TEXT,
    data_status_banco     DATE,
    data_status_pagamento DATE,
    redigitada_temporada  BOOLEAN,
    duplicidade_cliente   BOOLEAN,
    disputa_ativa         BOOLEAN,
    posicao_fila          INTEGER,
    chave_cliente         INTEGER
)
LANGUAGE plpgsql
STABLE
SET search_path = ''
AS $$
DECLARE
    v_inicio DATE;
    v_fim    DATE;
BEGIN
    IF p_ano_macica IS NULL THEN
        RAISE EXCEPTION 'p_ano_macica e obrigatorio (ano da macica: 2027 = temporada 2026/27)';
    END IF;

    -- Temporada Y: 01/10/(Y-1) a 30/04/Y, por data_cadastro.
    v_inicio := make_date(p_ano_macica - 1, 10, 1);
    v_fim    := make_date(p_ano_macica, 4, 30);

    RETURN QUERY
    WITH base AS (
        SELECT
            c.id, c.contrato_id, c.num_proposta, c.data_cadastro,
            c.loja_id, c.consultor_id, c.banco, c.tipo_operacao, c.valor,
            c.data_status_banco, c.data_status_pagamento, c.cliente_norm,
            (CASE
                WHEN c.status_pagamento_cliente = 'PAGO AO CLIENTE'
                  OR (c.sub_status_banco = 'Liquidada'
                      AND c.tipo_operacao IN ('BMG MED', 'Seguro'))
                    THEN 'PAGO'
                WHEN upper(btrim(c.status_banco)) = 'CANCELADO'
                    THEN 'CANCELADO'
                WHEN c.sub_status_banco = 'Liquidada'
                    THEN 'LIQUIDADA'
                ELSE 'ABERTO'
            END)::TEXT AS st
        FROM public.contratos c
        -- ANY(ARRAY(...)) e nao JOIN: ver DESEMPENHO na migration 160.
        WHERE c.produto_id = ANY (ARRAY(
                  SELECT p.id
                  FROM public.produtos p
                  WHERE p.subtipo = 'MARGEM COMPLEMENTAR'
              ))
          AND c.data_cadastro >= v_inicio
          AND c.data_cadastro <= v_fim
          -- Seguro Prestamista fora do universo MC (migration 160).
          AND c.tipo_operacao IS DISTINCT FROM 'Seguro Prestamista'
    ),
    cli AS (
        -- Agregado por cliente (nome normalizado nao vazio). Nunca sai
        -- da funcao: so alimenta as flags.
        SELECT
            b.cliente_norm,
            (count(DISTINCT b.consultor_id) > 1
             OR count(DISTINCT b.loja_id) > 1)          AS dup,
            (count(DISTINCT b.consultor_id)
                 FILTER (WHERE b.st <> 'CANCELADO') > 1
             OR count(DISTINCT b.loja_id)
                 FILTER (WHERE b.st <> 'CANCELADO') > 1) AS disputa,
            dense_rank() OVER (ORDER BY md5(b.cliente_norm))::INTEGER
                                                        AS chave
        FROM base b
        WHERE b.cliente_norm <> ''
        GROUP BY b.cliente_norm
    ),
    mc AS (
        SELECT
            b.*,
            -- Regra C (identica a 160): outra proposta MC do mesmo
            -- cliente na temporada, posterior na ordem (data_cadastro,
            -- cancelado antes de vivo, contrato_id, id).
            (b.cliente_norm <> ''
             AND count(*) OVER (
                    PARTITION BY b.cliente_norm
                    ORDER BY b.data_cadastro,
                             (b.st = 'CANCELADO') DESC,
                             b.contrato_id, b.id
                    ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING
                 ) > 1) AS redig,
            -- Fila de averbacao: so entre as vivas do cliente. Nome
            -- vazio vira particao propria por id (posicao 1).
            (CASE WHEN b.st = 'CANCELADO' THEN NULL
                  ELSE row_number() OVER (
                      PARTITION BY (b.st = 'CANCELADO'),
                                   COALESCE(NULLIF(b.cliente_norm, ''),
                                            b.id::TEXT)
                      ORDER BY b.data_cadastro, b.contrato_id, b.id
                  )::INTEGER
             END) AS fila
        FROM base b
    )
    SELECT
        m.id,
        m.contrato_id,
        m.num_proposta,
        m.data_cadastro,
        l.nome::TEXT       AS loja,
        r.nome::TEXT       AS regiao,
        r_atual.nome::TEXT AS regiao_atual,
        con.nome::TEXT     AS consultor,
        m.banco,
        m.tipo_operacao,
        m.valor,
        m.st               AS status_mc,
        m.data_status_banco,
        m.data_status_pagamento,
        m.redig            AS redigitada_temporada,
        COALESCE(k.dup, false)     AS duplicidade_cliente,
        COALESCE(k.disputa, false) AS disputa_ativa,
        m.fila             AS posicao_fila,
        k.chave            AS chave_cliente
    FROM mc m
    LEFT JOIN cli k ON k.cliente_norm = m.cliente_norm
    LEFT JOIN public.lojas l ON l.id = m.loja_id
    LEFT JOIN LATERAL (
        SELECT vig.regiao_id
        FROM public.loja_regiao_vigencia vig
        WHERE vig.loja_id = m.loja_id
          AND m.data_cadastro >= vig.vigencia_inicio
          AND (vig.vigencia_fim IS NULL
               OR m.data_cadastro < vig.vigencia_fim)
        ORDER BY vig.vigencia_inicio DESC
        LIMIT 1
    ) rv ON true
    LEFT JOIN public.regioes r       ON r.id = COALESCE(rv.regiao_id, l.regiao_id)
    LEFT JOIN public.regioes r_atual ON r_atual.id = l.regiao_id
    LEFT JOIN public.consultores con ON con.id = m.consultor_id
    ORDER BY m.data_cadastro, m.contrato_id;
END;
$$;

COMMENT ON FUNCTION public.obter_margem_complementar_temporada(INTEGER) IS
    'Contratos de Margem Complementar (produtos.subtipo) da temporada da '
    'macica p_ano_macica: data_cadastro de 01/10/(Y-1) a 30/04/Y. Uma '
    'linha por contrato. status_mc = PAGO | CANCELADO | ABERTO | '
    'LIQUIDADA (estado observado; o fechamento da temporada fica no app). '
    'redigitada_temporada = ha outra proposta MC do mesmo cliente na '
    'temporada posterior em (data_cadastro, contrato_id) (qualquer '
    'status). duplicidade_cliente = cliente digitado por >= 2 consultores '
    'ou lojas na temporada (todas as digitacoes); disputa_ativa = idem '
    'entre as vivas; posicao_fila = ordem entre as vivas do cliente (1 = '
    'vez de averbar; NULL se cancelada); chave_cliente = chave opaca so '
    'para contagem, nunca exibir. Sem Seguro Prestamista. Sem nome de '
    'cliente. regiao point-in-time, regiao_atual = regiao corrente da '
    'loja. SECURITY INVOKER; recorte client-side (aplicar_rls). '
    'Migration 161 (base 160).';

GRANT EXECUTE ON FUNCTION
    public.obter_margem_complementar_temporada(INTEGER)
    TO anon, authenticated, service_role;

CREATE OR REPLACE FUNCTION public.obter_margem_complementar_temporada_json(
    p_ano_macica INTEGER
)
RETURNS JSON
LANGUAGE sql
STABLE
SET search_path = ''
AS $$
    SELECT COALESCE(json_agg(t), '[]'::json)
    FROM public.obter_margem_complementar_temporada(p_ano_macica) t;
$$;

COMMENT ON FUNCTION public.obter_margem_complementar_temporada_json(INTEGER) IS
    'Variante _json de obter_margem_complementar_temporada (padrao 057): '
    'uma execucao, resultado inteiro num JSON. Migration 160/161.';

GRANT EXECUTE ON FUNCTION
    public.obter_margem_complementar_temporada_json(INTEGER)
    TO anon, authenticated, service_role;

COMMIT;

NOTIFY pgrst, 'reload schema';


-- ===========================================
-- Verificacao (rodar apos aplicar; numeros de 07/12/2026 — os da
-- temporada 2027 crescem com novos imports):
--
-- 1. Corpos aplicados = arquivo (o SQL Editor grava CRLF):
--   SELECT p.proname, md5(replace(p.prosrc, E'\r', ''))
--   FROM pg_proc p
--   WHERE p.pronamespace = 'public'::regnamespace
--     AND p.proname LIKE 'obter_margem_complementar_temporada%';
--   -- esperado: temporada      = b3fc88a9ff72a40306b68cfb2370a283
--   --           temporada_json = 91f5e026a62ad3cc70bb853e2d4c8cfb (inalterado)
--
-- 2. Semantica da 160 inalterada:
--   SELECT status_mc, count(*),
--          count(*) FILTER (WHERE redigitada_temporada) AS redig
--   FROM obter_margem_complementar_temporada(2027) GROUP BY 1 ORDER BY 1;
--   -- 2027: ABERTO 1.008, CANCELADO 413 (redig 182); total 1.421
--
-- 3. Duplicidade e fila:
--   SELECT count(*) FILTER (WHERE duplicidade_cliente)            AS prop_dup,
--          count(DISTINCT chave_cliente)
--              FILTER (WHERE duplicidade_cliente)                 AS cli_dup,
--          count(*) FILTER (WHERE disputa_ativa
--                           AND status_mc = 'ABERTO')             AS abertas_disputa,
--          count(DISTINCT chave_cliente) FILTER (WHERE disputa_ativa) AS cli_disputa,
--          count(*) FILTER (WHERE posicao_fila IS NULL)           AS fora_fila
--   FROM obter_margem_complementar_temporada(2027);
--   -- 57 | 22 | 20 | 10 | 413
--
-- 4. Nenhum nome de cliente no retorno:
--   SELECT json_object_keys(
--            (obter_margem_complementar_temporada_json(2027) -> 0));
--   -- 19 chaves; nenhuma e cliente/cliente_norm.
-- ===========================================
