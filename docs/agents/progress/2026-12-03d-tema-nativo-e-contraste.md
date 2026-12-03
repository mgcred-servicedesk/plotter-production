# 2026-12-03 — Tema nativo claro/escuro e contraste dos textos

**Agente:** Claude Code (orquestrador + ui-dash)
**Tipo:** feature
**Arquivos tocados:** `.streamlit/config.toml`, `app.py`, `assets/dashboard_style.css`,
`src/dashboard/ui/` (tema, cores, cards, prioridades, resumo, sidebar),
`src/dashboard/auth.py`, `components/tables.py`, `pages/detalhes_cards.py`,
`tests/`, `docs/agents/ui-components.md`
**Commit(s):** (não commitado)

## Objetivo

Itens 1 e 2 da [revisão de estilo](2026-12-03c-revisao-de-estilo.md): refazer
o modo escuro e corrigir o tema claro.

## O que foi feito

- O tema passou a ser o nativo do Streamlit (`[theme.light]` e
  `[theme.dark]`). Os três botões da sidebar continuam e o comandam.
- Textos de status usam tokens por tema (`--mg-*-text`). A regra global que
  pintava todo `span` saiu.
- Cards de prioridade voltaram a mostrar a cor de status no claro.
- No celular, a sidebar não espreme mais o conteúdo (de 92 para 390 px).

## Decisões não óbvias

- **Os botões acionam o item do menu nativo por script.** O Streamlit não
  tem API para trocar o tema. A catraca em `tests/test_css_seletores.py`
  avisa se um upgrade renomear os testids.
- **Um botão oculto dispara um rerun** quando o tema muda fora dos botões
  (menu, sistema operacional), para gráficos e logo acompanharem. Há trava
  contra laço.
- **`get_status_color` é para borda e fundo;** texto usa
  `get_status_text_color`. O mesmo hex nos dois papéis era a causa do baixo
  contraste.
- **Mudar `config.toml` exige reiniciar o servidor**, também no deploy.

## Verificação

- Suíte: 2.008 testes passam. Ruff limpo.
- Navegador, admin, 10 abas: escuro de 154 para 0 textos abaixo de 2:1 e de
  178 para 0 abaixo de 4,5:1; claro de 298 para 10 abaixo de 4,5:1. Os 10 são
  textos de gráfico e de `st.json`/`st.code`.
- Botões, F5 e troca de tema do sistema testados com perfil supervisor.
- **Não verificado:** Streamlit Cloud, Firefox e Safari.

## Pendências / follow-ups

- [ ] "Período encerrado — meta não atingida" aparece em verde.
- [ ] Linha destacada nas tabelas escuras: legível, mas o fundo creme chama
      atenção demais.
- [ ] Constantes `*_LIGHT` e `*_DARK` de `colors.py` sem uso.
- [ ] Resumo, posição das abas e gráficos sobrepostos: próxima conversa.

## Patterns criados ou atualizados

Nenhum.

## Referências

- [ui-components.md](../ui-components.md), seção de tema

## Status dos follow-ups (2026-12-03)

> Seção anexada ao fim (append-only).

- **"Período encerrado — … não atingida":** agora em vermelho, em Vendas e
  Pontuação. Sem dia útil restante a média necessária é 0, e o desvio 0 era
  lido como "na média". A "Média Atual" usa a mesma cor e acompanha.
- **Linha destacada das tabelas:** âmbar translúcido, que serve aos dois
  temas. Conferido no navegador.
