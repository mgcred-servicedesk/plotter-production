# 2026-11-27 — O cargo acompanha a transferência, e o nome nasce canônico

**Agente:** Claude Code
**Tipo:** bugfix (cross-repo: Numeros_venda + angry-man)
**Arquivos tocados:** `database/migrations/153_cargo_acompanha_transferencia.sql`, `database/migrations/154_headcount_cadastro_por_nome_normalizado.sql`; no angry-man: `src/lib/xlsx-parser.ts`, `src/services/import-contratos.ts`, `src/services/import-movimentacoes-vinculo.ts`, `src/services/import-cadastros.ts`, `scripts/generate-templates.ts`, `public/templates/Movimentacoes_Vinculo.xlsx`, `docs/importacao.md`, `docs/headcount.md` e 4 arquivos de teste
**Commit(s):** —

## Objetivo

Depois da 152 (troca de supervisão RAMOS ↔ BONSUCESSO feita à mão), o usuário
pediu para corrigir na origem as duas falhas do caso DJANE/MARYANE: transferir
supervisor não leva o cargo, e o cadastro nasce com a grafia crua do arquivo.

## O que foi feito

- **Diagnóstico — cargo.**
  - `fn_movimentacoes_replace` (117/144) ignorava `sv_id` em `TRANSFERENCIA`.
    A carga de 27/11 moveu DJANE e MARYANE só como consultoras, e o resumo
    mostrou "supervisão — 0 encerrada(s)". O angry-man aplica direto quando o
    dry-run não traz pendência, então ninguém revisa antes.
  - `fn_supervisores_replace` (113) protegia o fechamento de `MANUAL`, mas não
    a abertura. A planilha defasada reabriria os pares velhos ao lado das
    janelas da 152.
- **Diagnóstico — nome.** Duas portas gravam `consultores` comparando nome
  exato contra `uq_consultores_nome_loja (nome, loja_id)`, que diferencia
  caixa:
  - o auto-cadastro do angry-man (grafia crua do arquivo);
  - a `fn_headcount_replace`, com `c.nome = pl.nome` e
    `ON CONFLICT (nome, loja_id)`.
  - Medido: 3 de 479 cadastros fora do padrão e 2 grupos duplicados. Um deles
    tem o status "Desligado" na linha vazia e "Ativo" na linha com os
    contratos.
- **Migration 153** (escrita, **não aplicada**):
  - `TRANSFERENCIA` de supervisor leva a supervisão em duas fases (fecha no
    laço, abre depois). Uma troca no mesmo lote funciona em qualquer ordem.
  - Pendências novas `DESTINO_COM_SUPERVISOR` e
    `DESTINO_RECEBE_DOIS_SUPERVISORES`.
  - Aviso `SUPERVISAO_ACOMPANHA` e contador `levadas_na_transferencia` no
    envelope.
  - `fn_supervisores_replace` recusa a carga inteira com `conflitos_manual`
    (`PESSOA_COM_SUPERVISAO_MANUAL`, `LOJA_COM_SUPERVISAO_MANUAL`).
- **Migration 154** (escrita, **não aplicada**):
  - A carga de HC acha o cadastro pelo nome normalizado na mesma loja. Grava
    com UPDATE por id + INSERT só para quem não tem cadastro, e o cadastro
    novo nasce em caixa alta.
  - Renomeia o cadastro `Djane…` de HELP BONSUCESSO, que não colide com
    nenhuma linha.
- Os corpos novos das três funções foram gerados por script a partir dos
  corpos da 144, conferidos por md5 contra o `prosrc` de produção. O script
  aborta se alguma âncora não casar exatamente uma vez. O `diff` contra a 144
  mostra só as mudanças pretendidas.
- **angry-man:**
  - `canonicalizarNomePessoa` no auto-cadastro;
  - mensagens das pendências novas, do aviso e dos conflitos da planilha;
  - resumo com as supervisões levadas;
  - instruções do template `Movimentacoes_Vinculo` regeneradas;
  - docs atualizados.
  - 9 testes novos; sem a correção, os 8 que testam comportamento novo falham.
    Suíte completa: 296 passando. Typecheck limpo.

## Decisões não óbvias

- **Decisões do usuário (2026-11-27):**
  - o cargo acompanha a transferência (contra bloquear e exigir um tipo novo);
  - recusar a planilha inteira (contra pular o par e avisar);
  - corrigir as duas cargas (contra trigger ou índice único normalizado);
  - renomear só o cadastro seguro (contra fundir os duplicados).
- **Sem sucessão implícita na transferência.** A `PROMOCAO` encerra o
  antecessor porque declara isso. Uma transferência não declara nada sobre quem
  estava no destino, então destino ocupado vira pendência, não fechamento
  silencioso.
- **`LOJA_COM_SUPERVISAO_MANUAL` também recusa.** A decisão falava da mesma
  pessoa em outra loja. O caso simétrico (outra pessoa `MANUAL` na loja,
  ausente da planilha ali) produz o mesmo estrago, duas cadeiras ocupadas, e
  entrou junto. Custo: uma planilha que coloca supervisor novo numa loja cujo
  `MANUAL` não foi encerrado passa a ser recusada até o encerramento explícito.
- **Duplicatas existentes não mudam de linha na 154.** Entre duas linhas que
  casam pelo nome normalizado, a de grafia idêntica ao HC vence, e é a que a
  144 já atualizava.
- **Grafia canônica preserva acento.** É nome exibido. A chave de busca
  continua sendo `fn_normalizar_nome`/`normalizeHeader`.

## Pendências / follow-ups

- [ ] **Validar as funções da 153 antes de aplicar.** A execução do teste via
      MCP (transação com ROLLBACK) foi recusada pelo usuário. O script de
      teste fica no scratchpad da sessão, para rodar no SQL Editor.
- [ ] Aplicar 153 e 154 (precisa do OK do usuário para cada uma). Mesmas
      assinaturas, sem redeploy da Edge Function.
- [ ] Release do angry-man com as mensagens novas. Sem ela, a tela mostra o
      texto genérico, mas o banco já recusa/aplica certo.
- [ ] Atualizar `configuracao/Supervisores.xlsx` (MARYANE em RAMOS, DJANE em
      BONSUCESSO). Depois da 153, a planilha antiga é recusada.
- [ ] Gerador × template publicado do `pontos_modelo`: o gerador tem a linha
      `CARTAO GOV`, que o arquivo publicado não tem. Deriva anterior, deixada
      de fora deste trabalho.

## Referências

- Migrations: 113, 117, 144, 152.
- [progress/2026-11-27](2026-11-27-supervisor-nome-cru-fora-do-excluir.md)
  (mesma investigação, lado do dashboard).

## Atualização — 153 e 154 aplicadas (2026-11-27)

- O MCP recusou a aplicação, e o usuário aplicou as duas pelo SQL Editor.
- **Conferência do texto aplicado.**
  - O `prosrc` das três funções em produção, sem `\r`, tem md5 idêntico ao
    corpo dos arquivos: `fn_movimentacoes_replace` 5b11ed64…,
    `fn_supervisores_replace` 946f2e8d…, `fn_headcount_replace` 09c10fa3….
  - O SQL Editor grava as quebras de linha como CRLF. Conferir
    `md5(replace(prosrc, E'\r', ''))`, nunca `md5(prosrc)`, contra o md5 LF
    do arquivo.
- **Validação em produção:**
  - dry-run de DJANE para RAMOS devolveu `DESTINO_COM_SUPERVISOR`;
  - 47 supervisões abertas, nenhuma loja com duas, nenhuma pessoa com duas;
  - o cadastro de HELP BONSUCESSO está em caixa alta. Restam fora do padrão
    só as 2 linhas dos grupos duplicados mantidos.
- **Testes com ROLLBACK, rodados pelo usuário antes de aplicar:** todos os
  cenários deram o esperado.
  - O md5 dos corpos criados naqueles testes não bateu nem com LF nem com
    CRLF, e a causa não foi encontrada.
  - Isso deixou de importar, porque o texto aplicado foi conferido
    diretamente.
- **HUGO SANTOS BENTO DA SILVA, conferido com o usuário:**
  - consultor em HELP BANGU até 31/08 e supervisor em HELP MADUREIRA desde
    01/09. O ledger está certo.
  - Restam duas fragilidades: a janela é `LEGADO` (carimbo da 113 sobre o
    que a 110 escreveu à mão) e ele é a única supervisão aberta fora da foto
    `supervisores`.
  - Uma `Supervisores.xlsx` sem ele fecha a supervisão na data do import.
    Marcar a janela como `MANUAL` (migration 155, só dado) aguarda decisão
    do usuário.
