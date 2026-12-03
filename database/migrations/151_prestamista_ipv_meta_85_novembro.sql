-- =====================================================
-- Migracao 151: meta do IPV do Prestamista CNC sobe para 85% em 11/2026
-- Data: 2026-11-27
-- Depende de: 134 (prestamista_cnc_meta + obter_meta_prestamista_cnc)
--
-- Pedido do negocio (2026-11-27): a meta do IPV passa de 80% para
-- 85% a partir de novembro/2026.
--
--
-- O QUE ESTA MIGRATION ESCREVE
-- ----------------------------
--   * Uma linha em `prestamista_cnc_meta` para o periodo 11/2026 com
--     `meta_ipv = 0.85`. Pelo fallback temporal de
--     `obter_meta_prestamista_cnc`, ela vale para 11/2026 em diante,
--     ate que um periodo mais novo seja cadastrado — nao precisa
--     semear os meses seguintes.
--   * 10/2026 NAO muda: mantem a meta propria de 80% semeada na 134.
--     O semaforo de outubro (ja exibido/publicado) nao e reescrito.
--   * `faixa_alerta` MANTIDA em 0.60 — sobe a meta do verde; o limiar
--     do amarelo segue 60%. Se a faixa tambem subir, ajustar aqui
--     antes de aplicar.
--
-- Idempotente: o ON CONFLICT abaixo ATUALIZA meta_ipv/faixa_alerta
-- (diferente do seed da 134, que usava DO NOTHING). Intencional: a
-- migration precisa garantir 85% mesmo se alguem ja cadastrou outro
-- valor para 11/2026.
--
-- OBS: o loader cacheia a meta por 6h (_meta_prestamista, TTL 21600).
-- Apos aplicar, o card pode levar ate 6h para refletir — ou ate o
-- restart do app.
-- =====================================================

INSERT INTO public.periodos (mes, ano, referencia)
VALUES (11, 2026, '11/2026')
ON CONFLICT (mes, ano) DO NOTHING;

INSERT INTO public.prestamista_cnc_meta (periodo_id, meta_ipv, faixa_alerta)
SELECT p.id, 0.85, 0.60
FROM public.periodos p
WHERE p.mes = 11 AND p.ano = 2026
ON CONFLICT ON CONSTRAINT uq_prestamista_cnc_meta_periodo
DO UPDATE SET
    meta_ipv     = EXCLUDED.meta_ipv,
    faixa_alerta = EXCLUDED.faixa_alerta;


-- =====================================================
-- Verificacao pos-aplicacao
-- =====================================================
-- 1) A meta de 11/2026 (esperado: 0.85 / 0.60, is_fallback = false):
--
--    SELECT * FROM public.obter_meta_prestamista_cnc(11, 2026);
--
-- 2) Herdada pelos meses seguintes (esperado: 0.85, is_fallback = true
--    enquanto nao houver cadastro proprio):
--
--    SELECT * FROM public.obter_meta_prestamista_cnc(12, 2026);
--
-- 3) Outubro preservado (esperado: 0.80 / 0.60):
--
--    SELECT * FROM public.obter_meta_prestamista_cnc(10, 2026);
-- =====================================================
