# 2026-12-03 — SDK da Anthropic 0.121.0 → 2.16.0

**Agente:** Claude Code
**Tipo:** manutenção / dependências
**Arquivos tocados:** `requirements.txt`, `requirements-security.txt`,
`README.md`
**Commit(s):** (não commitado)

## Objetivo

Levar o SDK da Anthropic à versão mais recente, separado do restante das
dependências ([2026-12-03](2026-12-03-atualizacao-dependencias.md)).

## O que foi feito

- `anthropic` 2.16.0 e um pacote novo, `opentelemetry-api` 1.45.3, que o
  SDK exige.
- Nenhuma linha do Assistente IA mudou.

## Decisões não óbvias

- **A 2.x troca a versão da API** de `2023-06-01` para `2026-10-21`. Nela,
  `temperature`, `top_p` e `top_k` devolvem erro 400. O projeto não envia
  nenhum dos três; não os acrescente à chamada da Anthropic.
- **A chave agora vai em `Authorization: Bearer`**, não em `X-Api-Key`. Só
  importa se um proxy for posto entre o app e a API.
- **O SDK usa `httpx2`.** O `httpx` continua no projeto por causa do
  Supabase e do `openrouter_client.py`. Objetos de um não servem no outro.
- A licença do SDK passou de MIT para Apache 2.0.

## Verificação

- Busca no projeto pelos itens do guia de migração: nada a alterar.
- `_chamar_provider_anthropic` exercitado com o SDK real e servidor
  simulado, em duas rodadas com ferramenta.
- Suíte: 1.995 testes passam. Ruff limpo.
- **Não verificado:** chamada real. O `.env` local não tem
  `ANTHROPIC_API_KEY`.

## Pendências / follow-ups

- [ ] Fazer uma pergunta no Assistente IA com o provider Anthropic depois
      do deploy.

## Patterns criados ou atualizados

Nenhum.

## Referências

- [Guia de migração 2026-10-21](https://platform.claude.com/docs/en/api/migration-2026-10-21)
- [MIGRATION.md do SDK](https://github.com/anthropics/anthropic-sdk-python/blob/main/MIGRATION.md)
