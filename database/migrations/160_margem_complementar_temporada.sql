-- =====================================================
-- Migracao 160: obter_margem_complementar_temporada (+ _json)
--
-- Cria:
--   - obter_margem_complementar_temporada(p_ano_macica INTEGER)
--   - obter_margem_complementar_temporada_json(p_ano_macica INTEGER)
--
-- MOTIVACAO
-- Margem Complementar (MC = produtos.subtipo = 'MARGEM COMPLEMENTAR') e
-- sazonal: digitada de out a jan, espera a macica (jan/fev) e paga em
-- jan/fev, com cauda ate abril. As janelas mensais do dashboard (30 dias
-- do pipeline, mes de pagamento) nao enxergam a temporada inteira; o
-- bloco "temporada" do app precisa de todos os contratos MC dela.
--
-- SEMANTICA (decisoes do usuario)
--   * Temporada Y = data_cadastro de 01/10/(Y-1) a 30/04/Y, identificada
--     pelo ano Y da macica (2027 = temporada 2026/27).
--   * status_mc, mutuamente exclusivo e exaustivo:
--       'PAGO'      = mesmo criterio de pago de v_contratos_dashboard:
--                     status_pagamento_cliente = 'PAGO AO CLIENTE', ou
--                     sub_status_banco = 'Liquidada' em BMG MED/Seguro.
--       'CANCELADO' = upper(btrim(status_banco)) = 'CANCELADO' e nao pago.
--       'LIQUIDADA' = sub_status_banco = 'Liquidada' fora de BMG MED/
--                     Seguro, nao pago nem cancelado. O pipeline Em
--                     Analise exclui essas linhas e o de pagos tambem;
--                     chamar de ABERTO contrariaria o pipeline. Zero
--                     linhas MC hoje — o valor existe para o app falhar
--                     alto se aparecer, em vez de contar errado.
--       'ABERTO'    = o resto.
--   * Temporada fechada (data de referencia > 30/04/Y => ABERTO sem
--     pagamento conta como cancelado) NAO e aplicada aqui: a RPC devolve
--     o estado observado no banco, e a derivacao fica no app. Motivos:
--     a data de referencia e do dashboard (periodo selecionado), nao
--     current_date; a regra fica testavel no pytest; e o fechamento muda
--     em 1 linha de Python, sem migration.
--   * Seguro Prestamista fica FORA (decisao do usuario, 07/12/2026): 36
--     linhas MC com tipo_operacao 'Seguro Prestamista' em 10/2025 (35
--     canceladas, 1 paga) inflavam o funil e se marcavam com o contrato
--     do mesmo dia na Regra C. Filtro na CTE, antes da janela.
--   * redigitada_temporada (Regra C): existe OUTRA proposta MC do mesmo
--     cliente, na mesma temporada, POSTERIOR a esta na ordem
--     (data_cadastro, cancelado antes de vivo, contrato_id, id) —
--     qualquer status. Desempate no mesmo dia pelo contrato_id (decisao
--     do usuario, 07/12/2026): entre dois cancelados so o de menor id e
--     marcado; o ultimo do dia continua contando. Sem o desempate, dois
--     cancelados do mesmo dia se marcavam um ao outro e o cliente saia
--     inteiro do cancelado liquido (39 linhas em 2027). O cancelado vem
--     antes da proposta viva (ABERTO/PAGO) do mesmo dia mesmo que tenha
--     contrato_id maior: a viva o substituiu (8 linhas em 2027).
--     Temporada 2027 em 07/12/2026: 182 dos 413 cancelados marcados.
--     Calculada para TODAS as linhas — o app usa nos cancelados,
--     inclusive nos ABERTO que virarem cancelados no fechamento.
--     Matching pelo mesmo nome normalizado de obter_cancelados_
--     classificados (contratos.cliente_norm), com a mesma guarda de nome
--     vazio. Implementada por janela (count sobre a particao do cliente,
--     ROWS da linha atual ate o fim): uma ordenacao das linhas MC, sem
--     self-join O(n^2). count > 1 = ha outra linha depois desta.
--   * regiao = regiao vigente na data_cadastro (loja_regiao_vigencia,
--     mesmo LATERAL de obter_digitacao_diaria_detalhe); regiao_atual =
--     lojas.regiao_id (recorte do gerente em aplicar_rls). A temporada
--     atravessa meses; point-in-time evita trocar a regiao de contratos
--     antigos quando a loja e remanejada. Na temporada 2026, 1.201 dos
--     2.772 contratos tem regiao <> regiao_atual (remanejamentos de
--     2026); na 2027, nenhum. Comparar temporadas por regiao: usar
--     regiao_atual (mesma regua nas duas).
--
-- PRIVACIDADE
-- O nome do cliente NUNCA sai da funcao: cliente_norm so e usado dentro
-- da janela; o retorno traz apenas a flag. Colunas de escopo (loja,
-- regiao, regiao_atual, consultor) com os mesmos nomes de
-- obter_contratos_em_analise, para o aplicar_rls client-side recortar
-- por perfil. SECURITY INVOKER: herda pol_contratos_select (011) quando
-- chamada com JWT de usuario; com a chave service_role do app, o recorte
-- e so o client-side.
--
-- DESEMPENHO (medido em 07/12/2026, Nano, so leitura)
-- Filtro por produto_id = ANY(ARRAY(produtos MC)) em vez de JOIN: o
-- planner combina idx_contratos_produto_id e idx_contratos_cadastro_status
-- num BitmapAnd. Com JOIN, na temporada 2027 ele varria a faixa de datas
-- inteira (25.868 contratos, 13.817 buffers, 1,3 s). Corpo final, tudo
-- shared hit, 0 leitura de disco, sorts em memoria (< 700 kB):
--   2027: 1.421 linhas, 1.694 buffers, 0,38 s
--   2026: 2.772 linhas, 3.806 buffers, 0,55 s
-- (tempo dominado por CPU estrangulada do Nano: a mesma varredura de
-- contratos mediu 15 ms isolada). Sem indice novo. Sem statement_timeout proprio (SET de
-- funcao nao estende o teto do statement; a defesa e o retry de 57014 do
-- loader). Sem keyset: o _json devolve ~1,5-3 mil linhas numa chamada.
--
-- Executar no Supabase SQL Editor. Nao e chamada pelo angry-man (sem
-- Edge Function). Ordem de deploy: aplicar ANTES do app que a consome.
-- =====================================================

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
    redigitada_temporada  BOOLEAN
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
        -- ANY(ARRAY(...)) e nao JOIN: ver DESEMPENHO no cabecalho.
        WHERE c.produto_id = ANY (ARRAY(
                  SELECT p.id
                  FROM public.produtos p
                  WHERE p.subtipo = 'MARGEM COMPLEMENTAR'
              ))
          AND c.data_cadastro >= v_inicio
          AND c.data_cadastro <= v_fim
          -- Seguro Prestamista fora do universo MC (ver cabecalho).
          AND c.tipo_operacao IS DISTINCT FROM 'Seguro Prestamista'
    ),
    mc AS (
        SELECT
            b.*,
            -- Regra C: outra proposta MC do mesmo cliente na temporada,
            -- posterior na ordem (data_cadastro, cancelado antes de vivo,
            -- contrato_id, id), qualquer status. ROWS conta a propria
            -- linha: > 1 = ha outra depois.
            (b.cliente_norm <> ''
             AND count(*) OVER (
                    PARTITION BY b.cliente_norm
                    ORDER BY b.data_cadastro,
                             (b.st = 'CANCELADO') DESC,
                             b.contrato_id, b.id
                    ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING
                 ) > 1) AS redig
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
        m.redig            AS redigitada_temporada
    FROM mc m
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
    'status). Sem Seguro Prestamista. Sem nome de '
    'cliente. regiao point-in-time, regiao_atual = regiao corrente da '
    'loja. SECURITY INVOKER; recorte client-side (aplicar_rls). '
    'Migration 160.';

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
    'uma execucao, resultado inteiro num JSON. Migration 160.';

GRANT EXECUTE ON FUNCTION
    public.obter_margem_complementar_temporada_json(INTEGER)
    TO anon, authenticated, service_role;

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
--   -- esperado: temporada      = 1fbd76102eaf30a2d5425dbbe1c5a1dd
--   --           temporada_json = 91f5e026a62ad3cc70bb853e2d4c8cfb
--
-- 2. Contagens por status:
--   SELECT status_mc, count(*),
--          count(*) FILTER (WHERE redigitada_temporada) AS redig
--   FROM obter_margem_complementar_temporada(2027) GROUP BY 1 ORDER BY 1;
--   -- 2027: ABERTO 1.008, CANCELADO 413 (redig 182); total 1.421
--   SELECT status_mc, count(*)
--   FROM obter_margem_complementar_temporada(2026) GROUP BY 1 ORDER BY 1;
--   -- 2026: ABERTO 309, CANCELADO 1.503, PAGO 924; total 2.736 (sem Seguro Prestamista)
--
-- 3. Nenhum nome de cliente no retorno:
--   SELECT json_object_keys(
--            (obter_margem_complementar_temporada_json(2027) -> 0));
--   -- 15 chaves; nenhuma e cliente/cliente_norm.
--
-- 4. Ano nulo falha alto:
--   SELECT * FROM obter_margem_complementar_temporada(NULL);
--   -- ERROR: p_ano_macica e obrigatorio ...
-- ===========================================
