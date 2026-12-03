-- =====================================================
-- Migracao 152: troca de supervisao HELP RAMOS <-> HELP BONSUCESSO
--               em 04/11/2026
--
-- Depende de 076/077 (ledger + fn_aplicar_mudanca_supervisor), 113
-- (supervisor_vigencia.origem) e 144 (versao vigente da fn — ja grava
-- origem 'MANUAL' na janela fechada e na aberta).
--
-- Caso reportado pelo usuario em 2026-11-27: em 04/11/2026 as duas
-- supervisoras TROCARAM de loja.
--
--   MARYANE BRAGA NOGUEIRA            HELP BONSUCESSO -> HELP RAMOS
--   DJANE MARIA PEREIRA DOS SANTOS    HELP RAMOS -> HELP BONSUCESSO
--
-- Estado medido em 2026-11-27 (supervisor_vigencia):
--   MARYANE  HELP BONSUCESSO        2020-01-01 -> aberta   LEGADO
--   DJANE    HELP COPACABANA NOVA   2020-01-01 -> 2026-08-04  LEGADO
--   DJANE    HELP RAMOS             2026-08-04 -> aberta   LEGADO
--   (HELP RAMOS antes da DJANE: MARIANA CARLA LAMIN DA SILVA,
--    2020-01-01 -> 2026-08-04 — cascata da 084.)
--
-- POR QUE MIGRATION E NAO A PLANILHA
-- A planilha (fn_supervisores_replace) data o evento em current_date:
-- a troca entraria em 27/11 e novembro ficaria com as lojas invertidas
-- do dia 4 ao 27. Correcao com data real e trabalho da
-- fn_aplicar_mudanca_supervisor (REMANEJAMENTO = fecha TODA vigencia
-- aberta da pessoa e abre a nova na mesma data; vigencia_fim
-- EXCLUSIVO — o ultimo dia na loja antiga e 03/11), como 078, 081 e
-- 139.
--
-- ORIGEM 'MANUAL' (doutrina da 113/117): a versao vigente da fn (144)
-- ja grava 'MANUAL' nas janelas fechada e aberta — correcao humana nao
-- se desfaz por carga. Custo declarado: encerrar essas supervisoes no
-- futuro e ato explicito (REBAIXAMENTO na fn_movimentacoes_replace ou
-- fn_aplicar_mudanca_supervisor(..., 'FIM')).
--
-- CORRECAO NA ORIGEM OBRIGATORIA: `configuracao/Supervisores.xlsx`
-- (angry-man) precisa listar MARYANE em HELP RAMOS e DJANE em HELP
-- BONSUCESSO. Hoje ela diz MARYANE -> HELP BONSUCESSO e DJANE -> HELP
-- COPACABANA NOVA (ja defasada: DJANE supervisiona HELP RAMOS desde
-- 04/08/2026). Com a planilha antiga, o proximo import reabre os
-- pares velhos em current_date.
--
-- Efeito no numero publicado: as duas continuam supervisoras antes e
-- depois (so muda a loja), e a exclusao de supervisor e por NOME —
-- rankings/medias de consultor nao mudam. Muda o mapa supervisor->loja
-- a partir de 04/11/2026 (quem supervisiona qual loja; destino dos
-- leads "sem consultor identificado" da Promessa Diaria). Validacao 3
-- confere o Caderno de 11/2026.
--
-- Executar no Supabase SQL Editor.
-- =====================================================

BEGIN;

SELECT public.fn_aplicar_mudanca_supervisor(
    'MARYANE BRAGA NOGUEIRA', 'HELP RAMOS',
    DATE '2026-11-04', 'REMANEJAMENTO');

SELECT public.fn_aplicar_mudanca_supervisor(
    'DJANE MARIA PEREIRA DOS SANTOS', 'HELP BONSUCESSO',
    DATE '2026-11-04', 'REMANEJAMENTO');

COMMIT;


-- =====================================================
-- VALIDACAO — rodar apos aplicar
--
-- 1) Ledger (esperado:
--    MARYANE  BONSUCESSO  2020-01-01 -> 2026-11-04  MANUAL
--    MARYANE  RAMOS       2026-11-04 -> aberta      MANUAL
--    DJANE    COPACABANA  2020-01-01 -> 2026-08-04  LEGADO
--    DJANE    RAMOS       2026-08-04 -> 2026-11-04  MANUAL
--    DJANE    BONSUCESSO  2026-11-04 -> aberta      MANUAL):
--
--    SELECT v.nome, l.nome AS loja, v.vigencia_inicio, v.vigencia_fim, v.origem
--    FROM public.supervisor_vigencia v
--    JOIN public.lojas l ON l.id = v.loja_id
--    WHERE v.nome_normalizado IN ('MARYANE BRAGA NOGUEIRA',
--                                 'DJANE MARIA PEREIRA DOS SANTOS')
--    ORDER BY v.nome, v.vigencia_inicio;
--
-- 2) Foto `supervisores` (esperado: MARYANE -> HELP RAMOS;
--    DJANE -> HELP BONSUCESSO; uma linha cada):
--
--    SELECT s.nome, l.nome AS loja
--    FROM public.supervisores s JOIN public.lojas l ON l.id = s.loja_id
--    WHERE s.nome IN ('MARYANE BRAGA NOGUEIRA',
--                     'DJANE MARIA PEREIRA DOS SANTOS');
--
-- 3) Caderno 11/2026: as duas continuam excluidas como supervisoras
--    (exclusao por nome) — conferir que o universo de consultores das
--    duas lojas nao mudou comparando com o snapshot publicado antes de
--    decidir rematerializar (fn_materializar_caderno(11, 2026)).
-- =====================================================
