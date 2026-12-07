# Monitoramento de performance

Roteiro para descobrir **onde** o dashboard perde tempo e comparar com a
linha de base. Use:

- uma vez por mês, depois do fechamento;
- depois de deploy ou migration que mexa em view, RPC ou loader;
- quando alguém disser que "está lento".

Antes de propor qualquer otimização, meça a camada certa. As decisões
já tomadas estão nos registros de
[progress/](progress/README.md) (07/2026 Disk IO, 26/11 cancelados,
27/11 e 02/12 renderização).

> **Leitura apenas.** Todas as consultas abaixo só leem. Resetar o
> `pg_stat_statements`, criar índice ou mudar configuração é decisão do
> usuário, com migration ou no SQL Editor.

---

## 1. Onde o tempo pode estar

O tempo de uma tela é a soma destas camadas. Cada uma tem a sua medida.

| Camada | O que mede | Como medir | Seção |
|---|---|---|---|
| Postgres | Execução da query ou RPC | `pg_stat_statements`, tempo em série na mesma sessão | 3.2, 3.3 |
| PostgREST + gateway (Nano) | Montar o JSON, filas, conexão fria | `edge_logs` (`response.origin_time`) | 3.1 |
| Rede até us-west-2 | Transferência | Script do cliente (seção 3.5) | 3.5 |
| Carga sequencial | Soma das buscas quando o cache vence | Edge logs + tempo do cliente | 3.1, 3.5 |
| Python (pandas) | Processamento depois do cache, a cada rerun | [patterns/medir-custo-do-rerun.md](patterns/medir-custo-do-rerun.md) | 3.7 |
| Navegador | Montagem de componentes, Plotly | Mesmo pattern (CDP) | 3.7 |

Regra prática: **se o banco responde rápido e o cliente demora, índice
não resolve.**

---

## 2. Linha de base (07/12/2026)

Compute Nano (plano Free), região us-west-2.

**Banco**

| Indicador | Valor |
|---|---|
| Tamanho do banco | 151 MB |
| Cache hit | 100% |
| `work_mem` do pool | 12 MB (migration 054; conferir pela RPC `fn_diag_work_mem`) |
| Temp de consultas do dashboard | 0 (só `fn_materializar_caderno` escreve temp, no fechamento) |
| Advisors de performance | Só INFO: 13 FKs sem índice e 19 índices sem uso, aceitos pela triagem de 08/2026 |

**RPCs dentro do banco** (8 chamadas seguidas na mesma sessão, seção 3.3)

| RPC | 1ª chamada | Aquecida |
|---|---|---|
| `obter_contratos_em_analise` (plpgsql interna) | 167 ms | 12 ms |
| `obter_contratos_em_analise_json` | 573 ms | ~125 ms |
| `obter_cancelados_classificados_json` | — | ~200 ms (após a migration 149) |

**Do cliente** (script da seção 3.5, 3 chamadas)

| Endpoint | Tempo | Payload |
|---|---|---|
| `rpc/obter_contratos_em_analise_json` (12/2026) | 0,9–3,1 s | 1,85 MB JSON, 2.262 linhas (~200 KB com gzip) |
| `rpc/obter_cancelados_classificados_json` (12/2026) | 1,4–3,0 s | 2,6 MB JSON, 2.813 linhas |
| `v_reconquista`, página de 1.000 | 0,4–0,9 s | 0,8 MB |

O gzip já está ativo: com `Accept-Encoding: gzip`, 1,7 MB viram 200 KB
na rede.

**Edge logs, últimas 24 h** (só o dashboard, `python-httpx`)

| Endpoint | Chamadas | p50 | p95 | Total |
|---|---|---|---|---|
| `v_contratos_dashboard` | 133 | 588 ms | 3,6 s | 137 s |
| `rpc/obter_contratos_em_analise_json` | 29 | 1,6 s | 5,5 s | 61 s |
| `v_reconquista` | 124 | 213 ms | 1,9 s | 59 s |
| `usuarios` | 69 | 632 ms | 3,0 s | 54 s |
| `rpc/obter_cancelados_classificados_json` | 29 | 667 ms | 7,1 s | 47 s |
| `feriados` | 68 | 336 ms | 1,3 s | 34 s |
| `v_prestamista_cnc` | 39 | 156 ms | 876 ms | 12 s |
| `v_reconquista_promessa` | 38 | 105 ms | 1,2 s | 12 s |

Leitura: no banco as RPCs levam centenas de milissegundos, mas do lado
do cliente levam segundos. O excedente está no PostgREST do Nano e na
rede, e a carga do período é **sequencial**, então quem pega o cache
vencido espera a soma.

---

## 3. Rotina de verificação

### 3.1 Latência por endpoint (edge logs)

Pelo MCP (`query_logs`) ou em *Logs → Logs Explorer*. A janela máxima é
de 24 h.

```sql
select log_attributes['request.path'] path,
  count() n,
  round(quantile(0.5)(toFloat64OrZero(log_attributes['response.origin_time']))) p50_ms,
  round(quantile(0.95)(toFloat64OrZero(log_attributes['response.origin_time']))) p95_ms,
  round(max(toFloat64OrZero(log_attributes['response.origin_time']))) max_ms,
  round(sum(toFloat64OrZero(log_attributes['response.origin_time']))/1000) total_s
from logs
where source = 'edge_logs'
  and log_attributes['request.headers.user_agent'] like 'python-httpx%'
group by path order by total_s desc limit 30
```

- O `python-httpx` também é o agente dos scripts locais (seção 3.5).
  Não meça numa janela em que você mesmo rodou scripts.
- O angry-man aparece com outro agente; tire o filtro para ver a carga
  de import.
- Compare `n` com o TTL do loader. Chamadas demais para um dado que não
  muda indicam cache curto ou busca desnecessária.

### 3.2 Consultas mais caras (`pg_stat_statements`)

```sql
SELECT (SELECT stats_reset FROM pg_stat_statements_info) reset,
       s.calls, round(s.total_exec_time::numeric/1000,1) total_s,
       round(s.mean_exec_time::numeric,1) mean_ms,
       round(s.max_exec_time::numeric,0) max_ms,
       (s.shared_blks_hit+s.shared_blks_read)/greatest(s.calls,1) bufs_call,
       s.temp_blks_written,
       substring(regexp_replace(s.query,'\s+',' ','g')
         from '"public"\."[a-z_0-9]+"\(|FROM "public"\."[a-z_0-9]+"') alvo
FROM pg_stat_statements s JOIN pg_roles r ON r.oid = s.userid
WHERE r.rolname = 'service_role'
ORDER BY s.total_exec_time DESC LIMIT 25;
```

- **As estatísticas acumulam desde o último reset** (15/10/2026 na data
  desta linha de base). A média mistura o antes e o depois de cada
  correção.
- Para uma janela limpa sem reset, salve a saída, espere um dia de uso
  e calcule a diferença de `calls` e `total_exec_time` por `alvo`.
- O reset fica a cargo do usuário.
- Muitos buffers por chamada indicam leitura excessiva: suspeite do
  plano. Tempo alto com poucos buffers indica CPU, plano genérico ou
  conexão fria.

### 3.3 Plano genérico em função plpgsql

O PL/pgSQL passa para o plano genérico a partir da **6ª execução na
mesma conexão**. Esse foi o problema dos cancelados (3,3–4 s fixos),
corrigido pela migration 149. Para testar qualquer RPC, troque o nome e
os parâmetros:

```sql
WITH RECURSIVE r(g, t, n, dt) AS (
  SELECT 0, clock_timestamp(), 0::bigint, 0::numeric
  UNION ALL
  SELECT r.g + 1, x.t1, x.n, round(extract(epoch FROM x.t1 - r.t)::numeric * 1000, 0)
  FROM r, LATERAL (
    SELECT (SELECT count(*) FROM public.obter_contratos_em_analise(12, 2026 + 0 * r.g)) n,
           clock_timestamp() t1
  ) x
  WHERE r.g < 8
)
SELECT g AS chamada, n AS linhas, dt AS ms FROM r WHERE g > 0;
```

O `0 * r.g` força a reexecução a cada volta. Para uma RPC `_json`, use
`json_array_length(public.<rpc>_json(...))` no lugar do `count(*)`.

- **Esperado:** a 1ª chamada mais lenta e as demais estáveis.
- **Problema:** um salto a partir da 6ª chamada. A correção é a
  usada na 149 (CTE `MATERIALIZED` ou SQL puro).

### 3.4 Saúde do banco

```sql
SELECT pg_size_pretty(pg_database_size(current_database())) db_size,
  round(100.0 * blks_hit / nullif(blks_hit + blks_read, 0), 2) cache_hit_pct,
  temp_files, pg_size_pretty(temp_bytes) temp_bytes
FROM pg_stat_database WHERE datname = current_database();
```

- `temp_files` e `temp_bytes` acumulam desde o início do banco. Olhe o
  crescimento entre duas medições, ou o `temp_blks_written` por consulta
  (seção 3.2).
- O `work_mem` mostrado numa sessão do SQL Editor não é o do pool. Use a
  RPC `fn_diag_work_mem` pela API (migration 056).
- Disk IO Budget: veja o gráfico em *Reports* no painel. O dreno
  conhecido é a escrita do ETL do angry-man (ver
  [progress/](progress/README.md), 07/2026).

### 3.5 Tempo do lado do cliente

Script para rodar **fora do repositório** (scratchpad), com o `.venv`.
Só faz leituras e imprime tempo, linhas e tamanho, sem nenhum dado de
cliente.

```python
import os, sys, time, json
from dotenv import load_dotenv
from supabase import create_client

load_dotenv(sys.argv[1])  # caminho do .env do projeto
sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])

def medir(rotulo, fn, n=3):
    tempos = []
    for _ in range(n):
        t0 = time.perf_counter(); r = fn()
        tempos.append(round((time.perf_counter() - t0) * 1000))
    tam = len(json.dumps(r.data, default=str)) / 1e6
    print(f"{rotulo:40s} ms={tempos} linhas={len(r.data)} json≈{tam:.2f}MB")

medir("em_analise_json", lambda: sb.rpc(
    "obter_contratos_em_analise_json", {"p_mes": 12, "p_ano": 2026}).execute())
medir("cancelados_json", lambda: sb.rpc(
    "obter_cancelados_classificados_json", {"p_mes": 12, "p_ano": 2026}).execute())
medir("v_reconquista (1000)", lambda: sb.from_("v_reconquista")
      .select("*").order("co_adesao").limit(1000).execute())
```

Rode com `.venv/bin/python -I script.py .env`. A 1ª chamada costuma
cair num backend frio. Compare as seguintes com a seção 2.

### 3.6 Advisors

Pelo MCP (`get_advisors`, tipo `performance`) ou no painel.

- **Critério da triagem de 08/2026:** com cache hit de 100%, leitura
  não custa IO. Índice só pesa em tabela que **recebe escrita**. Por
  isso FK sem índice e índice sem uso em tabela pequena ou estática
  ficam aceitos.
- Só investigue aviso novo de nível WARN, ou INFO numa tabela que passou
  a ser filtrada por aquela coluna.

### 3.7 Rerun e navegador

Siga [patterns/medir-custo-do-rerun.md](patterns/medir-custo-do-rerun.md):

- tempo do script por perfil, sem profiler;
- dados congelados (VCR);
- versões antiga e nova em rodadas alternadas;
- trabalho do navegador por troca de aba.

---

## 4. Sinais de alerta

| Sinal | Limite | O que fazer |
|---|---|---|
| Cache hit | < 99% | Banco cresceu além da RAM do Nano: veja o tamanho e as maiores tabelas |
| `temp_blks_written` em consulta do dashboard | > 0 | Sort ou hash estourando `work_mem`: veja o plano (houve OFFSET em 07/2026) |
| RPC na mesma sessão (seção 3.3) | Salto a partir da 6ª chamada | Plano genérico: corrija como na 149 |
| RPC aquecida no banco | > 500 ms | `EXPLAIN (ANALYZE, BUFFERS)` do corpo |
| p95 de um endpoint (seção 3.1) | > 2× a linha de base | Separe banco de cliente (seções 3.3 e 3.5) |
| `n` de um endpoint em 24 h | Muito acima do esperado pelo TTL | Cache curto, chave instável ou busca desnecessária |
| Tamanho do banco | > 2× a linha de base | Veja `contratos` e as tabelas de import |
| Advisor | Novo WARN | Triagem pela seção 3.6 |

---

## 5. Otimizações conhecidas (aguardando decisão)

Levantadas em 07/12/2026. **Nenhuma foi implementada.** Cada uma precisa
de aprovação.

| # | Otimização | Ganho esperado | Risco ou observação |
|---|---|---|---|
| 1 | Paralelizar as buscas independentes de `carregar_periodo_dashboard` (contratos, em análise, cancelados, metas, categorias) | Carga fria cai da soma (5–10 s) para o tempo da busca mais lenta | Padrão novo (threads com `st.cache_data`) |
| 2 | Só buscar o export `v_reconquista` nos períodos que o usam (≤ 09/2026). Está congelado desde 10/2026 (3.018 linhas) e é baixado inteiro a cada 10 min | ~124 requisições por dia a menos e ~59 s de servidor por dia | Conferir todos os consumidores em períodos ≥ 10/2026 |
| 3 | RPCs de cancelados e em análise devolverem só as colunas usadas | Moderado: menos JSON montado no PostgREST | Migration nova; medir antes e depois |
| 4 | Renderização: aba Produtos (`_render_produto_regional` ×6, ~25% do rerun do admin) e processamento pós-cache de Reconquista e Prestamista (~0,1 s cada por rerun) | Rerun mais curto | Pendente desde 02/12 |
| — | Upgrade de compute Nano → Micro | Menos disputa de CPU no PostgREST | Infra e custo, decisão do usuário |

Princípio que vale para todas: **não trocar velocidade por dado mais
velho.** Refresh em segundo plano já foi recusado. TTL maior só serve
para dado que de fato não muda.

---

## 6. Histórico de medições

Registro append-only: acrescente uma linha por medição e não edite as
anteriores.

| Data | Contexto | Destaques |
|---|---|---|
| 07/12/2026 | Linha de base deste documento (após migrations 149, 157 e 158) | Banco saudável. O tempo está no PostgREST, na rede e na carga sequencial. Export da Reconquista baixado à toa |
