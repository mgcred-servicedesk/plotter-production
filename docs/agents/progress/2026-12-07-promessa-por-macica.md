# 2026-12-07 — Promessa Diária: período pela maciça (≥ 11/2026)

**Agente:** Claude Code (subagente `biz-rules`)
**Tipo:** feature
**Arquivos tocados:** `src/dashboard/kpis/reconquista.py`, `src/dashboard/loaders.py`, `tests/test_kpis_reconquista_promessa.py`, `tests/test_loader_reconquista_promessa.py`, `tests/test_kpis_reconquista_carteira.py`, `tests/test_loader_reconquista_carteira.py`, `docs/agents/business-rules.md`
**Commit(s):** — (não commitado)

## Objetivo

Decisão do usuário de 07/12/2026: a partir do período 11/2026 as
Promessas da Reconquista deixam de ser contadas pelo mês de
`dt_promessa` e passam a ser contadas pela **maciça vigente**. A
vigência foi decidida primeiro em 12/2026 e antecipada no mesmo dia para
11/2026 (segunda decisão abaixo). Na mesma sessão, o badge "Prometido"
da Carteira Elegível passou a aceitar o período M-1.

## O que foi feito

- Regra fixa: período M mede a maciça M+1 (11/2026 → 202612; 12/2026 →
  202701; 01/2027 → 202702; 12/2027 → 202801). Vigência em
  `_PROMESSA_MACICA_INICIO = (2026, 11)`, separada de
  `_PROMESSA_V3_INICIO`. Helpers `promessa_por_macica` e
  `macica_do_periodo`.
- Novo status `PROMESSA_REIMPORTAR = "reimportar"`: período por maciça
  com view sem `macica`, ou com qualquer linha de `macica` nula ou
  diferente de M+1. Mesmo tratamento de `PROMESSA_NAO_IMPORTADA`
  (chaves `None`, frames vazios, `logger.warning`), decidido antes do
  RLS.
- `totais["promessa_macica"]` (int, em qualquer estado de um período por
  maciça) e `totais["promessa_janela"]` (texto de `janela_macica`, só em
  `PROMESSA_OK` por maciça).
- A contagem não muda: linhas `elegivel = true` do período.
- Badge "Prometido" da Carteira (`_marcar_prometido`, chamado por
  `marcar_trabalhado`): além de qualquer linha de período ≥ M, marca a
  linha do período M-1 cujo `status_cliente_atual` ainda é PROMESSA ou
  FDR E PROMESSA (sem acento/caixa). `_promessa_desde` passa a ler de
  M-1, com `status_cliente_atual` só nesse período
  (`_COLS_PROMESSA_BADGE_ANTERIOR`).

## Segunda decisão: vigência em 11/2026

O usuário confirmou que as promessas da maciça 202612 (janela 05/11 a
02/12), inclusive as datadas em 01–02/12, pertencem a novembro. A regra
M+1 não muda: novembro mede 202612, dezembro mede 202701. A migration
158 move o corte da RPC para `2026-11-01`.

Comparação banco × arquivo de 07/12/2026 para novembro: 376 linhas
gravadas, 391 na maciça 202612, 346 nos dois.
- **Entram 45:** 41 datadas em 01–02/12 (hoje gravadas em dezembro) e 4
  de novembro.
- **Saem 30:** 26 datadas de 01 a 04/11 (maciça 202611, que pela regra
  seria outubro; outubro segue pela data e não as recebe) e 4 que não
  constam mais no arquivo do BI. Perda aceita pelo usuário.

Até o reimport, novembro fica em `PROMESSA_REIMPORTAR` (não tem a
coluna `macica` preenchida). É esperado.

## Decisões não óbvias

- **Uma linha antiga basta para REIMPORTAR.** Contar só as linhas com a
  maciça certa esconderia que o período foi gravado (ou misturado) pela
  regra antiga. Falhar explícito é melhor que número errado.
- **Checagem antes do RLS.** Um perfil cujo recorte não tem a linha
  antiga veria um número "limpo" de um período inconsistente.
- **Janela pelo frame global.** A janela é da maciça, não do escopo; com
  RLS que esvazia o escopo o rótulo continua disponível. Mais de um
  valor: o mais frequente (empate: ordem alfabética) com warning.
- **`_promessa_periodo` sem `cache_version`.** A função não segue o
  padrão (o corpo é o próprio fetch, TTL de 10 min, está em
  `CACHES_ATUALIZAR_DADOS`). Um frame em cache anterior à migration 157
  num período por maciça cai em `REIMPORTAR`: falha explícita, não
  número. Introduzir o parâmetro só aqui seria padrão novo sem ganho.
- **09–10/2026 não foram recalculados.** Ficam como importados, pela
  data; nesses períodos `promessa_macica` é `None` e a coluna `macica`
  (NULL) não é checada. (Na primeira versão desta entrada, 11/2026
  também ficava pela data.)
- **`prometido_ref` aponta o período mais antigo.** Quando a ADE casa em
  M-1 e em ≥ M, mostra M-1, como sugeriu o coordenador. É coerente com o
  "primeiro período" do `efetivada_ref`, e é quando a promessa foi
  feita. O status só desqualifica a linha de M-1: se ela virou
  RECONQUISTA, o ref cai para o primeiro período ≥ M.
- **Status só lido em M-1.** Em ≥ M a regra original ignora o status;
  exigir a coluna ali derrubaria o badge sem motivo. Em M-1 a coluna é
  obrigatória: sem ela, `_promessa_desde` levanta (KeyError) e o badge
  fica "indisponível" em vez de "não prometido". `_marcar_prometido`
  levanta pelo mesmo motivo se receber M-1 sem a coluna.
- **M-1 vem do período como está gravado.** O badge usa
  `_promessa_periodo` cru: um M-1 ainda na regra antiga (ex. 11/2026
  antes do reimport) marca pelas linhas que tiver. Não aplicamos o
  `PROMESSA_REIMPORTAR` ao badge: ele é indicador de ação, não contagem.

## Dado real

Em 07/12/2026 o período 12/2026 tinha **66** linhas gravadas pela regra
antiga (sem maciça); pela maciça 202701 seriam **25**. Até a
reimportação pela maciça (importador angry-man + RPC da migration 157)
o período fica em `PROMESSA_REIMPORTAR`.

## Pendências / follow-ups

- [x] Migration 157 aplicada em 07/12/2026 (MCP, com OK do usuário):
  md5 do corpo `9d7a40661736b1ac9f639877445f90f7` conferido, colunas no
  fim da view, privilégios false/false/true, contagens 09–12/2026
  intactas. Smoke tests de recusa (bloco 6) não rodados pela sessão.
- [ ] Reimportar 12/2026 pela maciça 202701 com o angry-man ≥ 1.6.0
  (validar as 25 linhas; consulta 5 do bloco de validação da 157).
- [x] UI: mensagem de `PROMESSA_REIMPORTAR`, linha na tabela "Card
  Promessas por regime" e docstrings de `analiticos.py` atualizadas.
- [ ] Lacuna de transição: as linhas da maciça 202612 com data da
  promessa em dezembro (41 no arquivo de 07/12) não caem em nenhum
  período — 11/2026 segue pela data e 12/2026 mede 202701.
- [ ] `bi_reconquista.totais_campanha_2026*` (outro repositório) lê os
  períodos 11 e 12 por `dt_promessa` entre 05/11 e 02/12; o reimport de
  12/2026 muda o que essas funções enxergam.
- [ ] Badge "Prometido" da Carteira compara por período: uma promessa
  do período 12/2026 com `dt_promessa` em janeiro (janela 03/12 a 05/01)
  não marca a Carteira de 01/2027. Semântica mantida de propósito;
  confirmar com o usuário se é o desejado.
  - Atualização (07/12/2026, segunda decisão): passa a marcar quando a
    linha de 12/2026 (M-1) ainda está em PROMESSA / FDR E PROMESSA.
- [x] Migration 158 aplicada em 07/12/2026 (MCP, com OK do usuário):
  md5 do corpo `fd5462b046ead3fd625481c1944157f4` conferido,
  privilégios false/false/true. Smoke tests (bloco 5) não rodados.
- [x] Instalador angry-man 1.6.0 gerado em 07/12/2026
  (`release/win-x64/MGCred Análise de Vendas Setup 1.6.0.exe`, sha256
  `27eb836c…7c91c1`, sem assinatura Authenticode); build feita sobre o
  working tree que já continha o candidato 1.5.5 sem commit. Sem commit,
  sem push (deploy web no Cloudflare Pages pendente).
- [ ] Reimportar 11/2026 pela maciça 202612 após a migration 158
  (esperado: 391 linhas; +45/−30 contra as 376 de hoje).
- Nota sobre a "lacuna de transição" acima: com a vigência em 11/2026,
  as linhas da maciça 202612 datadas em dezembro passam a cair em
  11/2026 no reimport.

## Referências

- Docs: [business-rules.md § Período pela maciça](../business-rules.md#período-pela-maciça-a-partir-de-112026)
