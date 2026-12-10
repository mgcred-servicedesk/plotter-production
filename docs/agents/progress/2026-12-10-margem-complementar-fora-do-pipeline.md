# 2026-12-10 — Margem Complementar fora do pipeline geral

**Agente:** Claude Code (orquestração + subagentes `biz-rules`, `ui-dash`)
**Tipo:** feature (mudança de regra)
**Arquivos tocados:** `app.py`, `src/dashboard/kpis/gerais.py`, `src/dashboard/kpis/produtos.py`, `src/dashboard/pages/detalhes_cards.py`, `src/dashboard/pages/margem_complementar.py`, `src/dashboard/tabs/analiticos.py`, `src/dashboard/tabs/em_analise.py`, `src/dashboard/ui/kpi_cards.py`, `src/dashboard/ui/kpi_cards_reforma.py`, `docs/agents/business-rules.md`, testes (`test_kpis_*`, `test_ui_cards`, `test_pages_margem_complementar`, `test_tabs_analiticos`, `test_loaders`, novos `test_app_corte_margem_complementar` e `test_pages_detalhes_cards`)
**Commit(s):** — (não commitado)

## Objetivo

Os cards Em Análise e Cancelados estavam somando a Margem Complementar
(MC). O usuário decidiu que digitação, análise e cancelamento de MC, e
tudo o que deriva deles, saem do pipeline geral. Eles passam a ser
acompanhados só na página "Acompanhamento MC". Os pagos continuam
contando tudo, inclusive a MC paga. Essa decisão substitui a de
[07/12](2026-12-07b-margem-complementar-kpis.md), em que a MC ficava
dentro do total com um "dos quais MC".

## O que foi feito

- **Decisões do usuário (10/12):** a MC paga continua em produção, meta,
  pontuação e MIX. Ela sai do índice de perda, da variação da análise e
  da assertividade. Em Analíticos, as listas Em Análise e Cancelados e a
  busca por ADE mostram a MC; os cards dessas listas são sem MC e ganham
  um 4º card "Margem Compl.". Assertividade e oportunidades perdidas
  ficam sem MC. Os cards principais têm a nota discreta "Não inclui
  Margem Complementar (N · R$ X)", calculada na janela de 30 dias do
  card. A página MC ganha a aba "Digitação diária" (versão enxuta). O
  código do "dos quais MC" foi removido.
- **Camada de KPI:** novo `excluir_margem_complementar`. As funções do
  pipeline recebem os dados COM MC, tiram a MC por dentro e devolvem a
  parte excluída em `*_mc`. As chaves mantiveram o nome, mas o
  significado inverteu.
- **`app.py`:** a MC é cortada num ponto só, depois do RLS e dos filtros.
  Por padrão, todo consumidor recebe os dados sem MC. Só
  `obter_kpis_pipeline_periodo`, `render_drilldown_card` e
  `render_tab_analiticos` recebem com MC.
- **Removidos:** `separar_margem_complementar`,
  `ROTULO_MARGEM_COMPLEMENTAR` e `texto_dos_quais_mc` (substituído por
  `texto_nao_inclui_mc`), além das colunas e chaves `_mc` da
  assertividade.
- Suíte com 2586 testes passando e ruff limpo. As sabotagens foram
  pegas: 9 na camada de KPI e 19 na UI.

## Decisões não óbvias

- **A nota usa a janela de 30 dias, não a temporada.** Assim, card +
  nota = Valor Total + Margem Compl. das listas de Analíticos. Por isso
  ela não bate com a página MC, que mostra a temporada inteira (a
  legenda explica).
- **O índice de perda sobe sem a MC.** Em 10/12, foi de 32,2% para 34,0%.
  A MC fica semanas em análise e é pouco cancelada dentro da janela de
  30 dias, então ela vinha baixando o índice. O efeito é esperado.
- **Os KPIs recebem os dados COM MC.** Se receberem os dados já sem MC,
  os valores principais continuam certos, mas a nota some. O teste
  `test_app_corte_margem_complementar` (o `app.py` inteiro, sem acesso
  ao banco) cobre isso.
- **Dimensão da aba Digitação diária:** REGIAO para admin/gestor e LOJA
  para os demais. A página é vista pelos 5 perfis. No detalhe do card,
  supervisor e consultor caem em REGIAO, mas eles não veem o detalhe.
- **A digitação diária da página MC vem da RPC da temporada**
  (migration 160), não da RPC de digitação. Ela não inclui o Seguro
  Prestamista com subtipo MC.

## Pendências / follow-ups

- [ ] Commit e deploy.
- [ ] Os testes `TestRoteamentoAppSemDadoNoPeriodo` (anteriores a esta
      mudança) acessam o Supabase real via `carregar_ultimo_periodo` e os
      feriados. Torná-los herméticos é opcional.

## Referências

- Docs: [business-rules.md § Margem Complementar (temporada)](../business-rules.md#margem-complementar-temporada)
- Smoke real (admin, 10/12/2026). Card Em Análise sem MC: 1.447 ·
  R$ 6,89 mi; nota com 1.129 · R$ 2,2 mi. Card Cancelados: 1.755
  líquidos · R$ 5,80 mi, índice de perda de 33,89%; nota com 407 ·
  R$ 805,5 mil. Analíticos: 1.447 + 1.129 = 2.576, igual ao cabeçalho
  da lista.

## Ciclo do registro

Registre resultados e decisões, sem repetir logs ou comandos já versionados. Em consolidações autorizadas, preserve as decisões válidas, confirme a continuidade e remeta ao [índice do histórico](README.md). Não marque aplicação, deploy ou publicação como concluídos apenas por haver código local.
