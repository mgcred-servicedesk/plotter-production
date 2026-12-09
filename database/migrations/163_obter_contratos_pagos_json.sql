-- =====================================================
-- Migracao 163: obter_contratos_pagos_json — pagos do periodo numa
-- chamada so (fim da paginacao keyset de v_contratos_dashboard)
--
-- Adiciona:
--   - obter_contratos_pagos_json(p_mes, p_ano)   (RPC de leitura)
--
-- MOTIVACAO (medido em 2026-12-09)
-- `_fetch_contratos_pagos` paginava v_contratos_dashboard de 1000 em
-- 1000 por keyset. Cada pagina reexecuta a view inteira (joins de loja,
-- regiao vigente, consultor, produto, modalidade): ~0,6 s de banco por
-- pagina, 7 paginas por mes, mais 7 idas e voltas ate us-west-2 —
-- ~9 s por mes do lado do cliente. A Campanha Semestral consolida 6
-- meses em serie: ~55-70 s com cache frio. O mes inteiro numa consulta
-- so custa ~0,9 s no banco.
--
-- Mesmo padrao da 057 (variantes *_json): uma execucao por chamada, o
-- PostgREST devolve uma linha so. Payload: ~5,3 MB de JSON num mes de
-- 7,5 mil linhas — o mesmo volume que as 7 paginas ja somavam, e com
-- gzip (ativo no PostgREST) bem menos na rede.
--
-- DECISOES
--   * Wrapper SOBRE a view, nao copia dela: a regra de "pago" (status
--     PAGO AO CLIENTE ou Liquidada de BMG MED/Seguro), a regiao
--     point-in-time e a modalidade continuam num lugar so.
--   * Colunas = exatamente as que o loader pede hoje
--     (`_COLS_CONTRATOS_PAGOS` em loaders.py), nao `v.*` (7,3 MB). Se
--     o loader passar a pedir coluna nova, ele RECUSA a resposta que
--     nao a trouxer (erro alto, nada de coluna vazia com cara de dado)
--     — e entao uma migration nova faz CREATE OR REPLACE desta funcao.
--   * SECURITY INVOKER (padrao): a view e security_invoker e o RLS de
--     contratos vale igual. EXECUTE so para service_role (o dashboard
--     usa service_role; mesmo fechamento da 162), mais estreito que a
--     057.
--   * ORDER BY id: mesma ordem da paginacao keyset que substitui.
--   * COALESCE('[]'): mes sem pago devolve lista vazia, nao NULL.
--   * Nenhum consumidor no angry-man: nao precisa de RPC_ENDPOINT_MAP
--     nem da whitelist da Edge Function.
--
-- ORDEM: aplicar no SQL Editor ANTES do deploy do app que a consome.
-- Depende de: v_contratos_dashboard (130/135), periodos.
-- =====================================================

CREATE OR REPLACE FUNCTION public.obter_contratos_pagos_json(
    p_mes INTEGER,
    p_ano INTEGER
)
RETURNS JSON
LANGUAGE sql
STABLE
SET search_path = ''
AS $$
    SELECT COALESCE(json_agg(t), '[]'::json)
    FROM (
        SELECT
            v.contrato_id,
            v.num_proposta,
            v.data_status_pagamento,
            v.data_cadastro,
            v.loja,
            v.regiao,
            v.regiao_atual,
            v.consultor,
            v.produto,
            v.tipo_produto,
            v.subtipo,
            v.tipo_operacao,
            v.modalidade,
            v.modalidade_fallback,
            v.valor_consolidado,
            v.valor,
            v.prazo,
            v.valor_parcela,
            v.banco,
            v.convenio,
            v.sub_status_banco,
            v.categoria_codigo,
            v.grupo_dashboard,
            v.grupo_meta,
            v.conta_valor,
            v.conta_pontuacao,
            v.created_at
        FROM public.v_contratos_dashboard v
        WHERE v.periodo_id = (
            SELECT p.id
            FROM public.periodos p
            WHERE p.mes = p_mes AND p.ano = p_ano
        )
        ORDER BY v.id
    ) t;
$$;

COMMENT ON FUNCTION public.obter_contratos_pagos_json(INTEGER, INTEGER) IS
    'Contratos pagos do periodo (v_contratos_dashboard) agregados num '
    'JSON unico, com as colunas que o dashboard consome. Substitui a '
    'paginacao keyset da view em _fetch_contratos_pagos. Migration 163.';

REVOKE EXECUTE ON FUNCTION public.obter_contratos_pagos_json(INTEGER, INTEGER)
    FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.obter_contratos_pagos_json(INTEGER, INTEGER)
    TO service_role;

NOTIFY pgrst, 'reload schema';


-- =====================================================
-- VALIDACAO — rodar apos aplicar
--
-- 1) Corpo da funcao igual ao arquivo (SQL Editor grava CRLF):
--
--    SELECT md5(replace(prosrc, E'\r', ''))
--    FROM pg_proc
--    WHERE oid = 'public.obter_contratos_pagos_json(integer, integer)'::regprocedure;
--
-- 2) Privilegios (esperado: false / false / true):
--
--    SELECT has_function_privilege('anon',
--               'public.obter_contratos_pagos_json(integer, integer)', 'EXECUTE') AS anon_exec,
--           has_function_privilege('authenticated',
--               'public.obter_contratos_pagos_json(integer, integer)', 'EXECUTE') AS auth_exec,
--           has_function_privilege('service_role',
--               'public.obter_contratos_pagos_json(integer, integer)', 'EXECUTE') AS sr_exec;
--
-- 3) Paridade com a view, mes a mes da campanha (esperado: as duas
--    colunas iguais em todas as linhas):
--
--    SELECT m.mes,
--           json_array_length(public.obter_contratos_pagos_json(m.mes, 2026)) AS rpc,
--           (SELECT count(*) FROM public.v_contratos_dashboard v
--             JOIN public.periodos p ON p.id = v.periodo_id
--            WHERE p.mes = m.mes AND p.ano = 2026) AS view
--    FROM generate_series(7, 12) AS m(mes);
--
--    A paridade linha a linha (colunas, tipos, DataFrame final) e
--    conferida do lado do app, comparando o loader antigo com o novo.
--
-- 4) Mes inexistente devolve lista vazia (esperado: []):
--
--    SELECT public.obter_contratos_pagos_json(1, 1990);
--
-- Reversao:
--    DROP FUNCTION IF EXISTS public.obter_contratos_pagos_json(INTEGER, INTEGER);
--    (e reverter o loader para a paginacao keyset)
-- =====================================================
