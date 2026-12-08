-- =====================================================
-- Migracao 159: obter_digitacao_diaria_detalhe devolve
--               eh_margem_complementar
--
-- Altera:
--   - obter_digitacao_diaria_detalhe(INTEGER, INTEGER, INTEGER)
--     (DROP + CREATE: o RETURNS TABLE ganha uma coluna)
--   - obter_digitacao_diaria_detalhe_json(...) (recriado identico a 132)
--
-- MOTIVACAO
-- Margem Complementar (produtos.subtipo = 'MARGEM COMPLEMENTAR') e
-- sazonal: digitada de out a jan, espera a macica e so paga em jan/fev.
-- No quadro de digitacao da pagina Em Analise ela infla o Consignado de
-- nov/dez com volume que nao vira producao no mes. O app precisa
-- separar essas linhas, e a RPC hoje nao traz o subtipo.
--
-- O QUE MUDA
--   * Coluna nova eh_margem_complementar BOOLEAN, depois de tipo_produto
--     (dimensoes antes das medidas, como na 132):
--         COALESCE(p.subtipo = 'MARGEM COMPLEMENTAR', false)
--     O COALESCE cobre contrato sem produto (LEFT JOIN): vira false, nunca
--     NULL, para o app nao precisar tratar tres estados.
--   * A mesma expressao entra no GROUP BY. Uma linha da 132 se divide em
--     no maximo duas (MC e nao MC) — nada se multiplica: o join com
--     produtos e por PK (1:1 com o contrato).
--
-- O QUE NAO MUDA (verificado em 2026-12-07, so leitura)
--   * Corpo conferido contra pg_get_functiondef em producao: identico a
--     132 (md5 sem \r = 37de21ed1fd4d74946b65b25e26b15a2).
--   * Soma de qtd_digitada e valor_digitado por dia: identica. Simulacao
--     do novo agrupamento x funcao atual em 11 e 12/2026 (ate 07/12):
--     30 dias, 0 dias divergentes; reagrupando o novo pela chave da 132,
--     4.167 chaves e 0 divergentes. Linhas: 4.167 -> 4.508 (+8%).
--     Linhas com eh_margem_complementar: 1.421 contratos (= temporada
--     2026/27 inteira, toda digitada a partir de 12/11).
--   * ORDER BY, janela de datas, regiao point-in-time, SECURITY INVOKER,
--     SET search_path = '' — identicos a 132. Sem statement_timeout
--     proprio (a 132 tambem nao tinha; SET de funcao nao estende o teto).
--
-- Decisoes (precedente da 132):
--   * DROP + CREATE numa transacao: nao ha janela sem a funcao.
--   * O wrapper _json (057/132) e LANGUAGE sql sem BEGIN ATOMIC, nao
--     registra dependencia (pg_depend vazio) e repassa as colunas via
--     json_agg(t); e recriado identico so para deixar o par no arquivo.
--     E o unico objeto que referencia a funcao (prosrc conferido).
--   * GRANTs reaplicados (o DROP os descarta).
--   * Ordem de deploy livre: o app antigo ignora a coluna nova; o app
--     novo sem a coluna trata tudo como nao MC (comportamento de hoje).
--
-- Executar no Supabase SQL Editor.
-- =====================================================

BEGIN;

DROP FUNCTION IF EXISTS public.obter_digitacao_diaria_detalhe(INTEGER, INTEGER, INTEGER);

CREATE OR REPLACE FUNCTION public.obter_digitacao_diaria_detalhe(
    p_mes INTEGER,
    p_ano INTEGER,
    p_dias_recentes INTEGER DEFAULT NULL
)
RETURNS TABLE (
    data_cadastro          DATE,
    regiao                 TEXT,
    regiao_atual           TEXT,
    loja                   TEXT,
    grupo_dashboard        TEXT,
    categoria_codigo       TEXT,
    tipo_produto           TEXT,
    eh_margem_complementar BOOLEAN,
    qtd_digitada           BIGINT,
    valor_digitado         NUMERIC(15,2)
)
LANGUAGE plpgsql
STABLE
SET search_path = ''
AS $$
DECLARE
    v_data_ref    DATE;
    v_data_inicio DATE;
    v_hoje        DATE := current_date;
BEGIN
    -- Primeiro dia do mes selecionado
    v_data_inicio := make_date(p_ano, p_mes, 1);

    -- Data de referencia: hoje se mes vigente (acumula ate hoje),
    -- senao ultimo dia do mes selecionado (mes inteiro). Identico
    -- ao agregado da migration 035.
    IF p_mes = EXTRACT(MONTH FROM v_hoje)::INTEGER
       AND p_ano = EXTRACT(YEAR FROM v_hoje)::INTEGER
    THEN
        v_data_ref := v_hoje;
    ELSE
        v_data_ref := (v_data_inicio
                       + INTERVAL '1 month'
                       - INTERVAL '1 day')::DATE;
    END IF;

    -- Janela recente opcional: nunca recua antes do 1o dia do mes.
    IF p_dias_recentes IS NOT NULL AND p_dias_recentes > 0 THEN
        v_data_inicio := GREATEST(
            v_data_inicio,
            (v_data_ref - make_interval(days => p_dias_recentes - 1))::DATE
        );
    END IF;

    RETURN QUERY
    SELECT
        c.data_cadastro                          AS data_cadastro,
        r.nome::TEXT                             AS regiao,
        r_atual.nome::TEXT                       AS regiao_atual,
        l.nome::TEXT                             AS loja,
        cp.grupo_dashboard::TEXT                 AS grupo_dashboard,
        cp.codigo::TEXT                          AS categoria_codigo,
        -- So para linhas sem categoria: alimenta o fallback do app.
        (CASE WHEN cp.id IS NULL THEN p.tipo END)::TEXT AS tipo_produto,
        -- 159: Margem Complementar (sazonal) separada do resto.
        COALESCE(p.subtipo = 'MARGEM COMPLEMENTAR', false)
                                                 AS eh_margem_complementar,
        COUNT(*)                                 AS qtd_digitada,
        COALESCE(SUM(c.valor), 0)::NUMERIC(15,2) AS valor_digitado
    FROM public.contratos c
    LEFT JOIN public.lojas l                ON l.id  = c.loja_id
    LEFT JOIN LATERAL (
        SELECT vig.regiao_id
        FROM public.loja_regiao_vigencia vig
        WHERE vig.loja_id = c.loja_id
          AND c.data_cadastro >= vig.vigencia_inicio
          AND (vig.vigencia_fim IS NULL
               OR c.data_cadastro < vig.vigencia_fim)
        ORDER BY vig.vigencia_inicio DESC
        LIMIT 1
    ) rv ON true
    LEFT JOIN public.regioes r       ON r.id = COALESCE(rv.regiao_id, l.regiao_id)
    LEFT JOIN public.regioes r_atual ON r_atual.id = l.regiao_id
    LEFT JOIN public.produtos p             ON p.id  = c.produto_id
    LEFT JOIN public.categorias_produto cp  ON cp.id = p.categoria_id
    WHERE c.data_cadastro >= v_data_inicio
      AND c.data_cadastro <= v_data_ref
    GROUP BY c.data_cadastro, r.nome, r_atual.nome, l.nome,
             cp.grupo_dashboard, cp.codigo,
             (CASE WHEN cp.id IS NULL THEN p.tipo END),
             COALESCE(p.subtipo = 'MARGEM COMPLEMENTAR', false)
    ORDER BY c.data_cadastro, r.nome, r_atual.nome, l.nome,
             cp.grupo_dashboard, cp.codigo;
END;
$$;

COMMENT ON FUNCTION public.obter_digitacao_diaria_detalhe(INTEGER, INTEGER, INTEGER) IS
    'Digitacao diaria por regiao x loja x grupo_dashboard x '
    'categoria_codigo x eh_margem_complementar. regiao = vigente na venda '
    '(point-in-time via loja_regiao_vigencia); regiao_atual = regiao '
    'corrente da loja (RLS client-side). tipo_produto so vem preenchido '
    'quando o produto esta sem categoria (fallback do app). '
    'eh_margem_complementar = produtos.subtipo = MARGEM COMPLEMENTAR '
    '(false sem produto). p_dias_recentes NULL = mes inteiro; = N limita '
    'aos ultimos N dias (clamp no 1o dia do mes). SECURITY INVOKER; '
    'recorte client-side. Migration 159 (base 132 + '
    'eh_margem_complementar).';

GRANT EXECUTE ON FUNCTION
    public.obter_digitacao_diaria_detalhe(INTEGER, INTEGER, INTEGER)
    TO anon, authenticated, service_role;

CREATE OR REPLACE FUNCTION public.obter_digitacao_diaria_detalhe_json(
    p_mes INTEGER,
    p_ano INTEGER,
    p_dias_recentes INTEGER DEFAULT NULL
)
RETURNS JSON
LANGUAGE sql
STABLE
SET search_path = ''
AS $$
    SELECT COALESCE(json_agg(t), '[]'::json)
    FROM public.obter_digitacao_diaria_detalhe(
        p_mes, p_ano, p_dias_recentes
    ) t;
$$;

COMMIT;

NOTIFY pgrst, 'reload schema';


-- ===========================================
-- Verificacao (rodar apos aplicar):
--
-- 1. Corpo aplicado = arquivo (o SQL Editor grava CRLF):
--   SELECT p.proname, md5(replace(p.prosrc, E'\r', ''))
--   FROM pg_proc p
--   WHERE p.pronamespace = 'public'::regnamespace
--     AND p.proname LIKE 'obter_digitacao_diaria_detalhe%';
--   -- esperado: detalhe      = 65e15551cc2dbc470c531d857999f55d
--   --           detalhe_json = b3ad48c586fe84316c4de85718eb3f6a (inalterado)
--
-- 2. Totais por dia inalterados (paridade com o agregado):
--   SELECT data_cadastro, SUM(qtd_digitada), SUM(valor_digitado)
--   FROM obter_digitacao_diaria_detalhe(11, 2026)
--   GROUP BY 1 ORDER BY 1;
--   SELECT data_cadastro, qtd_digitada, valor_digitado
--   FROM obter_digitacao_diaria(11, 2026) ORDER BY 1;
--
-- 3. Margem Complementar de 11+12/2026 = 1.421 contratos em 07/12/2026
--    (cresce com novos imports):
--   SELECT SUM(qtd_digitada) FILTER (WHERE eh_margem_complementar)
--   FROM (SELECT * FROM obter_digitacao_diaria_detalhe(11, 2026)
--         UNION ALL
--         SELECT * FROM obter_digitacao_diaria_detalhe(12, 2026)) t;
--
-- 4. O wrapper carrega a coluna nova:
--   SELECT obter_digitacao_diaria_detalhe_json(12, 2026, 7)::jsonb -> 0;
--
-- 5. GRANTs repostos:
--   SELECT grantee FROM information_schema.routine_privileges
--   WHERE routine_name = 'obter_digitacao_diaria_detalhe'
--   ORDER BY 1;  -- anon, authenticated, postgres, PUBLIC, service_role
-- ===========================================
