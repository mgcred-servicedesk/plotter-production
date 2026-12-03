# 2026-11-27 — Supervisor por nome cru fora do `excluir_supervisores`

**Agente:** Claude Code
**Tipo:** bugfix
**Arquivos tocados:** `src/dashboard/kpis/gerais.py`, `src/dashboard/ui/prioridades_acao.py`, `src/dashboard/ui/sidebar.py`, `src/dashboard/tabs/em_analise.py`, `src/dashboard/loaders.py`, `tests/test_kpis_gerais.py`, `tests/test_app_helpers.py`, `tests/test_ui_sidebar.py`, `tests/test_ui_prioridades_acao.py`, `tests/test_loaders_vinculos.py`, `docs/agents/business-rules.md`; migration `152` aplicada
**Commit(s):** —

## Objetivo

O usuário notou que o nome de DJANE MARIA PEREIRA DOS SANTOS não estava
normalizado no banco e suspeitou que isso impedia de fixá-la como
supervisora de HELP BONSUCESSO, e não como consultora.

## O que foi feito

- **Diagnóstico.** Os ledgers e a foto `supervisores` grafam o nome em
  caixa alta. `consultores` tem 5 cadastros dela, um por loja. Dois estão
  em caixa mista (`Djane Maria…`), entre eles o de HELP BONSUCESSO, criado
  pela carga de contratos em 10/11/2026. Em 11/2026 os 27 contratos dela na
  `v_contratos_dashboard` vêm com essa grafia. De 06 a 11/2026 ela é a única
  supervisora com grafia de contrato diferente da do ledger.
- **A caixa não bloqueava a supervisão.** O SQL compara tudo por
  `fn_normalizar_nome` (144), inclusive a `fn_aplicar_mudanca_supervisor`.
  O que faltava era aplicar a migration 152. Ela foi aplicada via MCP com
  o OK do usuário. Ledger e foto bateram com o esperado: DJANE em
  BONSUCESSO e MARYANE em RAMOS a partir de 04/11/2026.
- **A caixa vazava em 7 pontos do Python** que montavam o set de
  supervisores fora do `excluir_supervisores`, comparando o nome cru (só
  `strip`, ou nem isso). Nesses pontos a DJANE contava como consultora em
  Bonsucesso. Todos passaram a usar `excluir_supervisores`, a
  `contar_consultores` (agora corrigida) ou `normalizar_nome`:
  - `contar_consultores` e a cópia dela dentro de `calcular_kpis_gerais`,
    que agora reaproveita a função;
  - `_ritmo_organizacao` (normalizador da média da organização no perfil
    consultor);
  - os três calculadores de `prioridades_acao.py` (prioridade por loja, por
    consultor e aceleradores);
  - `_opcoes_consultor` (filtro de consultor do sidebar);
  - o card "Consultores" da aba Em Análise.
- **Brecha latente em `_fetch_vinculos_consultores`.** Comparava
  `nome_normalizado`, que dobra acento desde a 144, com um set montado só
  com `upper` e colapso de espaço, sem dobrar acento. Não afeta a DJANE,
  mas um supervisor com acento ficaria no denominador de produtividade.
  Foi corrigida junto.
- **Testes.** Entraram 8 testes de regressão, um por ponto, com a grafia
  real. Revertendo `src/` para o `HEAD`, os 8 falham. Suíte completa:
  1933 passando.

## Decisões não óbvias

- **Corrigir o código, não o cadastro.** A chave única de `consultores` é
  `(nome, loja_id)` e diferencia caixa. A carga de contratos cria o
  cadastro com a grafia do arquivo, então renomear a linha de BONSUCESSO
  só faria a próxima carga criar outra linha `Djane…`, com os contratos
  divididos entre as duas. Em COPACABANA NOVA o rename colide com um
  cadastro em caixa alta que já existe, e resolver isso exige fundir os
  cadastros, o que apaga uma linha. A regra da 144 (comparar sempre por
  nome normalizado) é a defesa que dura.
- **Helper canônico em vez de normalização inline.** Onde o formato
  permitia, a troca foi por `excluir_supervisores` ou
  `contar_consultores`, e não por mais uma cópia de
  `set(normalizar_nome(...))`. Os sets locais nasceram justamente de
  cópias da regra que pararam no `strip`.
- **Contagem continua por grafia crua.** `contar_consultores` conta
  `CONSULTOR.unique()` sem normalizar. Uma mesma pessoa com duas grafias
  no mesmo recorte conta duas vezes. Esse comportamento já existia e ficou
  fora do escopo; está registrado como follow-up.

## Pendências / follow-ups

- [ ] Atualizar `configuracao/Supervisores.xlsx` (angry-man): MARYANE em
      HELP RAMOS e DJANE em HELP BONSUCESSO (pré-requisito declarado na
      152). Com a planilha antiga, o próximo import reabre os pares velhos
      em `current_date`.
- [ ] Validação 3 da 152 (universo de consultores do Caderno 11/2026) no
      fechamento. Mês em aberto não se rematerializa.
- [ ] angry-man: normalizar o nome do consultor na entrada da carga de
      contratos, para não criar cadastro duplicado só por caixa.
- [ ] Avaliar se `contar_consultores` deve deduplicar por nome
      normalizado (mesma pessoa com duas grafias no recorte).

## Referências

- Docs consultados: [business-rules.md](../business-rules.md#exclusão-de-supervisores),
  [progress/2026-10-29](2026-10-29-nome-unico-e-cnc13-no-caderno.md)
- Migrations: 117 (modelo: supervisor mantém janela de consultor), 144
  (`fn_normalizar_nome`), 152 (troca RAMOS ↔ BONSUCESSO)
