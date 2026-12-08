# 2026-12-08 — Margem Complementar: tom não afirmativo e sem fila

**Agente:** Claude Code
**Tipo:** feature (texto de UI)
**Arquivos tocados:** `src/dashboard/pages/margem_complementar.py`, `src/dashboard/kpis/margem_complementar.py`, `tests/test_pages_margem_complementar.py`, `tests/test_kpis_margem_complementar_duplicidade.py`, `docs/agents/business-rules.md`
**Commit(s):** (não commitado)

## Objetivo

Na página de Acompanhamento MC (de 07/12), parar de afirmar duplicidade
e falar em **possível** duplicidade; remover a coluna "Fila (posição
indicativa)" da aba Propostas; revisar os demais dizeres no mesmo tom.

## O que foi feito

- Rótulos: "Clientes em duplicidade" → "Clientes com possível duplicidade"
  (página) / "Possível duplicidade" (resumo, valor "N clientes");
  "Em disputa ativa" → "Possível disputa"; colunas das quebras
  "Em duplicidade"/"Abertas em disputa" → "Possível duplicidade"/"Possível
  disputa"; coluna da lista → "⚠ Possível duplicidade"; toggle → "Só
  possíveis duplicidades"; divisor → "Possível duplicidade entre
  consultores/lojas".
- Textos de ajuda e legendas: sem "competem na fila"/"não há mais fila";
  ressalva única `_RESSALVA_DUP` (casamento por nome → homônimos ou mais de
  um benefício podem explicar; sinal para conferência, não confirmação) nos
  helps dos cards, na legenda das quebras e na aba Propostas (também quando
  não há linha destacada).
- Coluna de posição removida da tabela e do CSV exportado.
- Testes: `TestPosicaoNaFila` substituída por `TestTomNaoAfirmativo`
  (sem coluna/valores "1º", frases afirmativas ausentes em tudo que é
  renderizado, ressalva presente). Sabotagem conferida: recolocar a coluna
  ou um rótulo afirmativo derruba os testes.

## Decisões não óbvias

- **Só a UI mudou.** Nomes do KPI/RPC (`DUPLICIDADE_CLIENTE`,
  `DISPUTA_ATIVA`, `POSICAO_FILA`, `totais_duplicidade`…) e as migrations
  ficaram iguais — renomear seria churn sem ganho para o usuário final.
- **Chave de sessão `mc_so_duplicidade` mantida** (é identificador, não
  texto visível).

## Pendências / follow-ups

- [ ] `POSICAO_FILA_EXIBIDA`/`FILA_SO_EM_DISPUTA` em `kpis/margem_complementar.py`
  ficaram sem consumidor na UI. Não removidos (aguarda decisão do usuário).
- [x] Validação "proposta viva no banco sem `POSICAO_FILA` → `ValueError`"
  afrouxada (decisão do usuário, 08/12): virou `logger.warning` em
  `_preparar_duplicidade` e a posição fica `NA`. Primeiro uso de `logging`
  num módulo de `kpis/` — idioma padrão, já usado nas páginas. Colunas da
  161 ausentes continuam levantando.

## Referências

- Docs consultados: [business-rules.md](../business-rules.md) § "Duplicidade entre consultores/lojas e fila de averbação"
