-- Migration 156: supervisor desligado conserva o papel no ultimo dia de vinculo.
-- Preparada em 2026-12-04. REVISAR ANTES DE EXECUTAR.
-- Viviane: ultimo dia 03/11/2026; nao e consultora em novembro.
-- Emerson: consultor ate outubro; supervisor em novembro em qualquer loja.
-- Mariana: supervisora; producao em Ramos nao vira producao de consultora.
-- A exclusao continua GLOBAL por nome normalizado, sem depender da loja da venda.
-- Usa somente ledgers historicos; nao usa status atual para reescrever o passado.
-- Se houve retorno real ao cargo de consultor, o vinculo posterior preserva esse papel.
-- Nao altera contratos, vinculos ou snapshots. Nao chama materializadores.
-- Dashboard: revisar tambem o patch complementar em docs/agents/progress/.
BEGIN;

CREATE OR REPLACE FUNCTION public.fn_supervisores_indicadores(p_mes integer,p_ano integer)
RETURNS TABLE(nome text,nome_normalizado text,loja_id uuid,loja text,regiao text,ancora date)
LANGUAGE sql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path = ''
AS $regra$
WITH periodo AS (
    SELECT make_date(p_ano,p_mes,1) AS inicio,
           (make_date(p_ano,p_mes,1)+interval '1 month')::date AS fim
),
vinculos AS (
    SELECT cv.nome_normalizado,cv.vigencia_inicio,cv.vigencia_fim
    FROM public.consultor_vigencia cv
    UNION ALL
    SELECT sv.nome_normalizado,sv.vigencia_inicio,sv.vigencia_fim
    FROM public.supervisor_vigencia sv
),
referencias AS (
    SELECT v.nome_normalizado,
           max(least(coalesce(v.vigencia_fim-1,p.fim-1),p.fim-1)) AS dia
    FROM vinculos v CROSS JOIN periodo p
    WHERE v.vigencia_inicio < p.fim
      AND (v.vigencia_fim IS NULL OR v.vigencia_fim > p.inicio)
    GROUP BY v.nome_normalizado
)
SELECT DISTINCT sv.nome,sv.nome_normalizado,sv.loja_id,
       coalesce(l.nome,'') AS loja,
       coalesce(r.nome,'') AS regiao,
       ref.dia AS ancora
FROM referencias ref
JOIN public.supervisor_vigencia sv
  ON sv.nome_normalizado=ref.nome_normalizado
 AND sv.vigencia_inicio<=ref.dia
 AND (sv.vigencia_fim IS NULL OR sv.vigencia_fim>ref.dia)
LEFT JOIN public.lojas l ON l.id=sv.loja_id
LEFT JOIN public.regioes r ON r.id=l.regiao_id
$regra$;
REVOKE ALL ON FUNCTION public.fn_supervisores_indicadores(integer,integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.fn_supervisores_indicadores(integer,integer)
TO anon,authenticated,service_role;

-- Somente a CTE de exclusao muda; atributos e permissoes sao preservados.
DO $atualizar$
DECLARE
    definicao text;
    antigo text := $antigo$supervisores AS (
    SELECT DISTINCT sv.nome_normalizado AS consultant_id
    FROM public.supervisor_vigencia sv
    CROSS JOIN parametros p
    WHERE sv.vigencia_inicio <= p.ancora
      AND (sv.vigencia_fim IS NULL OR sv.vigencia_fim > p.ancora)
),$antigo$;
    novo text := $novo$supervisores AS (
    SELECT DISTINCT nome_normalizado AS consultant_id
    FROM public.fn_supervisores_indicadores(p_mes,p_ano)
),$novo$;
BEGIN
    SELECT pg_get_functiondef(oid) INTO STRICT definicao
    FROM pg_proc
    WHERE pronamespace='public'::regnamespace AND proname='fn_contar_pagamentos_sem_vinculo_origem';
    IF md5(definicao) <> 'd447b06660569ec027246f9f0c9a9fac' THEN
        RAISE EXCEPTION 'fn_contar_pagamentos_sem_vinculo_origem divergiu da versao revisada; reavaliar migration';
    END IF;
    definicao := replace(definicao,chr(13),'');
    antigo := replace(antigo,chr(13),'');
    novo := replace(novo,chr(13),'');
    IF position(antigo IN definicao)=0 THEN
        RAISE EXCEPTION 'CTE esperada ausente em fn_contar_pagamentos_sem_vinculo_origem';
    END IF;
    EXECUTE replace(definicao,antigo,novo);
END $atualizar$;

-- Somente a CTE de exclusao muda; atributos e permissoes sao preservados.
DO $atualizar$
DECLARE
    definicao text;
    antigo text := $antigo$sup AS (
    -- ANCORA DE COMPETENCIA (096), nao mais por DIA.
    --
    -- Ate a 095 esta CTE devolvia (pessoa, dia) e o papel reduzia o peso
    -- proporcionalmente. Isso discordava da 085, que ancora o papel no
    -- ULTIMO DIA da competencia e vale o mes inteiro: quem virou
    -- supervisor no meio do mes tinha a producao removida INTEIRA das
    -- visoes consultor-level e mesmo assim contribuia com peso parcial
    -- no denominador. Numerador e denominador contavam populacoes
    -- diferentes.
    --
    -- Predicado IDENTICO ao de `supervisores_normalizados` na
    -- obter_caderno_fechamento (085/092) — e o mesmo `carregar_supervisores`
    -- do dashboard. Uma regra so, tres superficies.
    --
    -- Janela meio-aberta [inicio, fim): quem encerra exatamente no ultimo
    -- dia NAO o cobre, e a competencia fica com o sucessor.
    SELECT DISTINCT s.nome_normalizado AS nn
    FROM public.supervisor_vigencia s
    CROSS JOIN per
    WHERE s.vigencia_inicio <= (per.fim - 1)
      AND (s.vigencia_fim IS NULL OR s.vigencia_fim > (per.fim - 1))
),$antigo$;
    novo text := $novo$sup AS (
    SELECT DISTINCT nome_normalizado AS nn
    FROM public.fn_supervisores_indicadores(p_mes,p_ano)
),$novo$;
BEGIN
    SELECT pg_get_functiondef(oid) INTO STRICT definicao
    FROM pg_proc
    WHERE pronamespace='public'::regnamespace AND proname='fn_headcount_ponderado';
    IF md5(definicao) <> '5481d634ae090ca3b9a99eaad6b66b15' THEN
        RAISE EXCEPTION 'fn_headcount_ponderado divergiu da versao revisada; reavaliar migration';
    END IF;
    definicao := replace(definicao,chr(13),'');
    antigo := replace(antigo,chr(13),'');
    novo := replace(novo,chr(13),'');
    IF position(antigo IN definicao)=0 THEN
        RAISE EXCEPTION 'CTE esperada ausente em fn_headcount_ponderado';
    END IF;
    EXECUTE replace(definicao,antigo,novo);
END $atualizar$;

-- Somente a CTE de exclusao muda; atributos e permissoes sao preservados.
DO $atualizar$
DECLARE
    definicao text;
    antigo text := $antigo$supervisores_normalizados AS (
    -- POINT-IN-TIME (076/077/078/084): quem era supervisor NA COMPETENCIA,
    -- nao quem e supervisor hoje. Antes desta versao a foto do presente
    -- filtrava toda a historia, entao uma promocao apagava
    -- retroativamente os meses em que a pessoa vendia como consultora e
    -- uma saida da supervisao devolvia os meses em que ela supervisionava.
    SELECT DISTINCT v.nome_normalizado
    FROM public.supervisor_vigencia v
    CROSS JOIN competencia_ancora a
    WHERE v.vigencia_inicio <= a.dia
      AND (v.vigencia_fim IS NULL OR v.vigencia_fim > a.dia)
),$antigo$;
    novo text := $novo$supervisores_normalizados AS (
    SELECT DISTINCT nome_normalizado
    FROM public.fn_supervisores_indicadores(p_mes,p_ano)
),$novo$;
BEGIN
    SELECT pg_get_functiondef(oid) INTO STRICT definicao
    FROM pg_proc
    WHERE pronamespace='public'::regnamespace AND proname='obter_caderno_fechamento';
    IF md5(definicao) <> 'db591e7cad59b58b361e642a7981c9c3' THEN
        RAISE EXCEPTION 'obter_caderno_fechamento divergiu da versao revisada; reavaliar migration';
    END IF;
    definicao := replace(definicao,chr(13),'');
    antigo := replace(antigo,chr(13),'');
    novo := replace(novo,chr(13),'');
    IF position(antigo IN definicao)=0 THEN
        RAISE EXCEPTION 'CTE esperada ausente em obter_caderno_fechamento';
    END IF;
    EXECUTE replace(definicao,antigo,novo);
END $atualizar$;

-- Somente a CTE de exclusao muda; atributos e permissoes sao preservados.
DO $atualizar$
DECLARE
    definicao text;
    antigo text := $antigo$supervisores AS (
    -- Mesma ancora de competencia da 085/096: quem era supervisor no
    -- ultimo dia do mes fica fora do numerador e do denominador inteiro.
    SELECT DISTINCT sv.nome_normalizado AS consultant_id
    FROM public.supervisor_vigencia sv
    CROSS JOIN parametros p
    WHERE sv.vigencia_inicio <= p.ancora
      AND (sv.vigencia_fim IS NULL OR sv.vigencia_fim > p.ancora)
),$antigo$;
    novo text := $novo$supervisores AS (
    SELECT DISTINCT nome_normalizado AS consultant_id
    FROM public.fn_supervisores_indicadores(p_mes,p_ano)
),$novo$;
BEGIN
    SELECT pg_get_functiondef(oid) INTO STRICT definicao
    FROM pg_proc
    WHERE pronamespace='public'::regnamespace AND proname='obter_produtividade_individual';
    IF md5(definicao) <> 'ee06075204f769529535ffb6f22b3027' THEN
        RAISE EXCEPTION 'obter_produtividade_individual divergiu da versao revisada; reavaliar migration';
    END IF;
    definicao := replace(definicao,chr(13),'');
    antigo := replace(antigo,chr(13),'');
    novo := replace(novo,chr(13),'');
    IF position(antigo IN definicao)=0 THEN
        RAISE EXCEPTION 'CTE esperada ausente em obter_produtividade_individual';
    END IF;
    EXECUTE replace(definicao,antigo,novo);
END $atualizar$;

-- Testes na mesma transacao: falha aborta a migration inteira.
DO $verificar$
DECLARE
    individual jsonb;
    agregado jsonb;
    divergencias integer;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM public.fn_supervisores_indicadores(11,2026)
                   WHERE nome_normalizado='VIVIANE VIEIRA BARBOSA ARAUJO'
                     AND ancora=DATE '2026-11-03') THEN
        RAISE EXCEPTION 'Viviane perdeu o papel de supervisora ao ser desligada';
    END IF;
    IF EXISTS (SELECT 1 FROM public.fn_supervisores_indicadores(10,2026)
               WHERE nome_normalizado='EMERSON JORGE GONCALVES DOS SANTOS') THEN
        RAISE EXCEPTION 'Historico de Emerson como consultor foi afetado';
    END IF;
    IF (SELECT count(DISTINCT nome_normalizado)
        FROM public.fn_supervisores_indicadores(11,2026)
        WHERE nome_normalizado IN ('EMERSON JORGE GONCALVES DOS SANTOS',
                                    'MARIANA CARLA LAMIN DA SILVA'))<>2 THEN
        RAISE EXCEPTION 'Emerson/Mariana nao estao excluidos em novembro';
    END IF;
    individual := public.obter_produtividade_individual(11,2026);
    IF EXISTS (
        SELECT 1 FROM jsonb_array_elements(
          (individual->'consultantProductivity') ||
          (individual->'consultantWeeklyProductivity')) x
        WHERE x->>'consultantId' IN ('VIVIANE VIEIRA BARBOSA ARAUJO',
          'EMERSON JORGE GONCALVES DOS SANTOS','MARIANA CARLA LAMIN DA SILVA')
    ) THEN RAISE EXCEPTION 'Supervisor presente na produtividade individual'; END IF;
    IF coalesce((individual#>>'{diagnostics,overlappingEligibleDays}')::int,0)<>0
       OR public.fn_contar_pagamentos_sem_vinculo_origem(11,2026)<>0 THEN
        RAISE EXCEPTION 'Novembro apresenta bloqueios de vinculo';
    END IF;
    agregado := public.obter_caderno_fechamento(11,2026);
    WITH a AS (
      SELECT x.store,coalesce(x."paidByConsultants",x."paidEffective",0) AS pago
      FROM jsonb_to_recordset(agregado->'productivity')
        x(store text,"paidByConsultants" numeric,"paidEffective" numeric)
    ), i AS (
      SELECT x->>'store' AS store,sum((x->>'paidEffective')::numeric) AS pago
      FROM jsonb_array_elements(individual->'consultantProductivity') x GROUP BY 1
    )
    SELECT count(*) INTO divergencias FROM a FULL JOIN i USING(store)
    WHERE abs(coalesce(a.pago,0)-coalesce(i.pago,0))>0.01;
    IF divergencias<>0 THEN RAISE EXCEPTION 'Conciliacao falhou em % lojas',divergencias; END IF;
END $verificar$;
COMMIT;
