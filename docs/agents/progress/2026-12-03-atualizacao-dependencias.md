# 2026-12-03 — Atualização de dependências (Streamlit 1.68, pandas 3.1, Plotly 7, Supabase 2.34)

**Agente:** Claude Code
**Tipo:** manutenção / dependências
**Arquivos tocados:** `requirements.txt`, `requirements-security.txt`,
`README.md`, `.streamlit/config.toml`, `src/dashboard/kpis/reconquista.py`,
`tests/test_kpis_gerais.py`, `tests/test_tabs_analiticos.py`
**Commit(s):** (não commitado)

## Objetivo

Verificar as dependências e aplicar as atualizações que valem a pena. O
SDK da Anthropic foi tratado à parte, em
[2026-12-03b](2026-12-03b-anthropic-sdk-2.md).

## O que foi feito

- 52 pacotes atualizados no `.venv`. Diretos: streamlit 1.66.1 → 1.68.0,
  pandas 3.0.5 → 3.1.2, numpy 2.5.1 → 2.5.5, plotly 6.9.0 → 7.2.0,
  supabase 2.31.0 → 2.34.1, openai 3.19.0 → 3.63.0, python-dotenv e
  bcrypt.
- `config.toml`: `showWidgetBorder` e `showSidebarBorder` em `false`.
- `_rotulo_sem_acento`: `astype(object)` antes do `fillna("")`.
- `test_limpar_cache_kpis_forca_recalculo` compara o objeto, não o `id()`.

## Decisões não óbvias

- **Bordas desligadas no tema.** A 1.67 passou a desenhar borda em campos
  e sidebar quando a opção não é definida.
- **O teste de cache estava errado, não o cache.** Ele guardava só o
  `id()` do valor antigo. Liberado o objeto, o endereço pode ser reusado
  pelo valor novo.
- **`fillna("")` em coluna toda vazia** (float64) está depreciado no
  pandas 3.1 e vai virar erro. Só foi corrigido o ponto que a suíte
  acusou. Há dezenas de `fillna("")` em `kpis/` com o mesmo formato.
- **httpx continua em 0.28.1:** o supabase exige `<0.29`.
- **postgrest 2.34** repete GET quando a conexão cai (a 2.31 só repetia
  em 503/520) e envia `eq.true` no lugar de `eq.True`.

## Verificação

- Suíte: 1.995 testes passam, também com `DeprecationWarning` e
  `FutureWarning` como erro. Ruff limpo.
- `requirements.txt` resolve do zero para as versões instaladas. O app
  responde HTTP 200. O PyPI não lista avisos de segurança.
- Comparação com o app real: as respostas do Supabase de 11/2026 foram
  gravadas uma vez e reproduzidas offline nas duas versões, perfil admin,
  10 abas. Dos 1.348 elementos, só diferiram 7 ids aleatórios de botão de
  download, que também variam entre duas execuções da mesma versão.
- Processamento da carga do período, sem rede: 4,0 s → 2,8 s. Reexecução
  com cache quente: cerca de 5 a 10% mais rápida.
- **Não verificado:** navegador, Pontuação, Campanhas e outros perfis.

## Pendências / follow-ups

- [ ] Conferir no navegador antes do deploy, em modo claro e escuro.
- [ ] `[data-baseweb=…]` em `assets/dashboard_style.css` (18 linhas) não
      casa com nada. O atributo já não existia no bundle da 1.66.1. Afeta
      parte do estilo de menus e popovers. `test_css_seletores.py` só
      cobre `data-testid`.
- [ ] `st.cache_data(refresh_mode="background")`: evitaria a espera
      quando o cache do mês vence, ao custo de dado mais antigo. Depende
      de decisão do usuário.
- [ ] AG Grid em `components/tables.py`: nenhum chamador o ativa, e
      `streamlit-aggrid` não está no `requirements.txt`.
- [ ] O ambiente legado `venv/` não foi atualizado.

## Patterns criados ou atualizados

Nenhum.

## Referências

- [Notas do Streamlit](https://github.com/streamlit/streamlit/releases)
- [pandas 3.1](https://pandas.pydata.org/docs/whatsnew/v3.1.0.html)
- [patterns/validar-refactor-de-ui-com-apptest.md](../patterns/validar-refactor-de-ui-com-apptest.md)

## Status dos follow-ups (2026-12-03)

> Seção anexada ao fim (append-only).

- **`refresh_mode="background"`:** recusado pelo usuário. A defasagem dos
  dados é pior do que a espera na recarga. O cache fica como está.
