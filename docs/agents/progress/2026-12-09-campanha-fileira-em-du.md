# 2026-12-09 — Campanha: fileira de dias toda em DU

**Agente:** Claude Code
**Tipo:** feature (UI)
**Arquivos tocados:** `src/dashboard/kpis/campanha.py`, `src/dashboard/pages/campanhas.py`, `tests/test_kpis_campanha.py`
**Commit(s):** —

## Objetivo

O quadro da Campanha Semestral mostrava "Dias restantes 22 (↑ 13 DU)" ao
lado de Média/DU e Necessário/DU. O usuário leu como conta confusa: os
dias úteis devem seguir os meses da campanha.

## O que foi feito

- Card "Dias restantes" (dias corridos) virou **"DU restantes"**: o resto
  de `dias_uteis_campanha` (soma mês a mês), com o mês corrente como
  contexto ("dez: 13 de 20 DU").
- Nova `du_mes_corrente(camp, hoje)`: `(du_mes, du_restantes_mes)` do mês
  de hoje dentro da janela; `None` fora dela.
- Deltas de contexto da fileira sem seta (`delta_arrow="off"`); a seta
  segue só no Necessário/DU, que é comparação de verdade.

## Decisões não óbvias

- **Ritmo continua em dias corridos** (barra "x% do tempo", Atingimento
  vs ritmo, Projeção) — escolha do usuário entre as opções: a campanha é
  declarada por datas e vai até 31/12. Só a fileira de dias passou a DU.
- **DU decorridos até o último dia com pagamento, não até hoje** —
  `ultimo_dia_apurado(df, hoje)` = `max(DATA)` limitado a hoje, a mesma
  referência do dashboard de vendas (`app.py`). O consolidado fecha no dia
  anterior; contar hoje dividia 6 dias de produção de dez por 7 DU (Média/DU
  baixa) e deixava 13 restantes em vez de 14 (Necessário/DU alto).
- **Pontos facultativos contam como não úteis** em todo o projeto: o
  cálculo desconta qualquer linha de `feriados`, sem olhar `tipo`
  (24/12 e 31/12/2026 cadastrados em 09/12 → dez/2026 = 20 DU, campanha
  = 124 DU).

## Pendências / follow-ups

- [ ] Nenhuma.
