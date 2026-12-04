# 2026-12-03 — Revisão de estilo no navegador (claro, escuro, celular)

**Agente:** Claude Code
**Tipo:** research
**Arquivos tocados:** apenas esta entrada de progresso
**Commit(s):** —

## Objetivo

Revisar o estilo inteiro do dashboard vendo as telas num navegador, com
atenção ao modo escuro, e propor melhorias. Nenhum código foi alterado.

## O que foi feito

- Chromium instalado via Playwright. O app rodou local, com login
  simulado, leituras do Supabase gravadas e escrita bloqueada (11/2026).
- Capturas das 10 abas nos dois temas, mais login, Pontuação, Campanhas,
  supervisor e celular. Contraste de todo texto visível medido no DOM.
- Comparação com a 1.66.1: cores medidas no escuro, gráficos e layout do
  celular iguais. Os defeitos abaixo são anteriores ao upgrade de hoje.

## Decisões não óbvias

- **Causa raiz do escuro:** o tema nativo é fixo em claro e o CSS pinta
  por cima. Tabela (canvas), botão, campo, alerta e `sac` seguem o tema
  nativo. Ligar só o tema nativo escuro, sem mudar código, resolve todos.
- **`p, span, … { color: var(--mg-text) !important }`**
  (`dashboard_style.css`, seção Text) anula a cor inline das etiquetas de
  prioridade. Não remova a regra sozinha: as cores de status têm pouco
  contraste no claro (1,9 a 3,1) e os textos ilegíveis sobem.
- **Tema nativo duplo testado na 1.68** (`[theme.light]` + `[theme.dark]`):
  - segue o sistema operacional, e `st.context.theme.type` vem certo já
    na primeira execução;
  - a escolha no menu sobrevive ao F5, mas não dispara rerun: o Python só
    fica sabendo na próxima interação;
  - `.stApp` recebe `color-scheme`, então `light-dark()` em CSS acompanha
    o tema sem Python. Testado com a variável declarada no próprio
    elemento; o `html` fica com `color-scheme: normal`.
- **`[data-testid="stAppViewContainer"] > * { position: relative }`**
  (`theme_claro_avancado.py`) faz a sidebar empurrar o conteúdo no
  celular. Só afeta o claro.
- **`border-left … !important`** no mesmo arquivo deixa todo card de
  prioridade azul no claro e apaga a cor de status.

## Pendências / follow-ups

- [ ] Usuário decidir quais propostas executar (lista na conversa).
- [ ] Abas a 5.707 px do topo no admin e 4.884 px no supervisor (1440 px
      de largura). O resumo executivo, que a convenção põe primeiro, está
      a 3.198 px.
- [ ] Gráficos de Produtos com títulos, legendas e rótulos sobrepostos.
- [ ] Seletores mortos: `data-baseweb` (18 linhas) e
      `[data-testid="column"]` (container queries). 10 de 102 classes do
      CSS não aparecem no Python.

## Patterns criados ou atualizados

Nenhum.

## Referências

- [Tema do Streamlit](https://docs.streamlit.io/develop/concepts/configuration/theming)
- [patterns/medir-css-com-repro-isolado.md](../patterns/medir-css-com-repro-isolado.md)
- [2026-07-07](2026-04-a-07-consolidado.md#2026-07-07-fix-theme-dark-nativo-vs-css-custom) — tentativa anterior de `[theme.dark]`
