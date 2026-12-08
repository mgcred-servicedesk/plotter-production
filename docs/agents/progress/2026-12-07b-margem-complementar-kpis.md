# 2026-12-07 — Margem Complementar: camada de KPI (fase 1)

**Agente:** Claude Code (subagente `biz-rules`)
**Tipo:** feature
**Arquivos tocados:** `src/dashboard/kpis/gerais.py`, `src/dashboard/kpis/produtos.py`, `tests/test_kpis_gerais.py` (2 asserts de caso vazio), `docs/agents/business-rules.md`
**Commit(s):** — (não commitado)

## Objetivo

Separar a Margem Complementar (MC) nos quadros por produto e apontar a
parcela MC nos cards de Em Análise, Cancelados e na assertividade, sem
mexer em metas/pontuação. Regras de negócio aprovadas pelo usuário; UI,
migrations (159/160) e loaders ficam com outros subagentes.

## O que foi feito

- `kpis/gerais.py`: `SUBTIPO_MARGEM_COMPLEMENTAR`,
  `COL_FLAG_MARGEM_COMPLEMENTAR`, `mascara_margem_complementar(df)`
  (fonte única do critério).
- `calcular_kpis_analise`: `valor_analise_mc`, `qtd_analise_mc`.
- `calcular_kpis_cancelados`: `valor_cancelados_mc`, `qtd_cancelados_mc`
  (sobre os líquidos).
- `calcular_assertividade_consultores`: colunas `total_propostas_mc`,
  `redigitadas_mc`; chaves `total_propostas_mc`, `total_redigitadas_mc`.
- `kpis/produtos.py`: `ROTULO_MARGEM_COMPLEMENTAR = "MARGEM COMPL."` e
  `separar_margem_complementar(df)`.
- `business-rules.md`: seção "Margem Complementar (temporada)".

## Decisões não óbvias

- **Máscara mora em `gerais.py`, não em `produtos.py`** — `produtos.py`
  já importa de `gerais.py`. O inverso criaria import circular. Mesmo
  arranjo de `mascaras_aceleradores`.
- **`separar_margem_complementar` só move linhas que estão em
  `CONSIGNADO`.** Exclui `categoria_codigo = PORTABILIDADE` de forma
  explícita, para que a precedência valha em qualquer ordem de chamada.
- **Os KPIs usam a máscara pura (só subtipo).** Um contrato que fosse
  Portabilidade e MC ao mesmo tempo contaria na parcela MC do card e na
  coluna PORTABILIDADE do quadro. Hoje não existe nenhum (todos os 45
  produtos MC são `CONSIG_BMG`).
- **As chaves novas aparecem também no retorno vazio**, para que a UI não
  precise de `.get`. Por isso os dois testes `test_vazio` de igualdade
  exata ganharam as chaves novas (valor 0). Nenhum outro teste mudou.
- **Flag booleana lida com `fillna(False).astype(bool)`**, mesmo idioma de
  `mascaras_aceleradores._flag`.

## Pendências / follow-ups

- [ ] Testes dedicados para a máscara, a separação e as chaves novas
      (subagente `testing`).
- [ ] Migration 159 (flag `eh_margem_complementar` na RPC de digitação).
      Sem ela, a coluna MC não aparece no quadro Digitação do Último Dia:
      a função devolve o frame inalterado.
- [ ] UI: consumir as chaves e chamar `separar_margem_complementar` nos 3
      quadros.
- [ ] Fase 2: bloco "Aguardando maciça" (regras C/D/E/F já documentadas).

## Referências

- Docs: [business-rules.md § Margem Complementar](../business-rules.md#margem-complementar-temporada)
