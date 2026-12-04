# Medir o custo do rerun (servidor e navegador) antes de otimizar

> **Resumo em uma linha.** "Está lento" se responde com o tempo do script
> por perfil, o tempo de cada bloco e o trabalho do navegador por
> interação. Tudo medido sobre os mesmos dados congelados, alternando a
> versão anterior e a nova.

## Contexto

O Streamlit reexecuta o `app.py` inteiro a cada clique. O que roda antes
do despacho da aba (cards, resumo, prioridades) é pago em toda tela. A
suíte não mede tempo, e o profiler engana: o `cProfile` infla o código
pandas por volta de 2×. No caso do `sac`, ele mostrou 50 ms por
`inspect.stack()`, e a medição direta deu 2 ms.

Sinais de que o padrão se aplica:

- interação lenta só para alguns perfis (escopo maior = frame maior);
- otimização proposta sem número de antes e depois;
- dúvida se o custo está no Python, na rede ou no navegador.

## Decisão

**Fazer:**

- **Tempo do script sem profiler.** Um wrapper que o `AppTest` executa
  (`runpy.run_path(app.py, run_name="__main__")`) e que mede o
  `perf_counter` em volta. Use o `cProfile` no mesmo wrapper só para
  saber *onde* olhar, nunca para dar o número.
- **Tempo de um bloco.** Envolva a função no módulo dono antes do
  primeiro run (`P.render_prioridades_acao = wrap`). No mesmo wrapper,
  dê `pickle` nos kwargs da 1ª chamada: são as entradas reais para o
  teste de paridade antiga × nova fora do app.
- **Dados congelados (VCR)**, como em
  [validar-refactor-de-ui-com-apptest.md](validar-refactor-de-ui-com-apptest.md):
  grava uma vez e reproduz nas duas versões. Assim o banco não entra na
  medição, e a instância Nano não paga cada rodada.
- **Período fechado.** Fixe o período com
  `session_state["periodo_padrao_carregado"/"ano_padrao"/"mes_padrao"]`:
  o mês aberto muda debaixo da medição.
- **Versão anterior = o que está no stage**, quando há trabalho sem
  commit: `git worktree add <tmp> HEAD --detach` e depois
  `git diff --cached --binary | git apply` dentro dela. Wrapper e harness
  recebem a raiz por variável de ambiente.
- **Rodadas alternadas** (anterior, nova, anterior, nova, anterior,
  nova), 3 reruns quentes por perfil em cada. Uma rodada isolada da nova
  versão já mostrou o supervisor 30% *mais lento*. Era ruído, e só a
  alternância desfez.
- **Paridade do render** com inventário de elementos, com duas
  normalizações a mais além das do padrão do `AppTest`:
  - dataframe pelo **conteúdo decodificado** (`node.value.to_csv()`): os
    bytes Arrow do proto mudam entre processos;
  - `deferred_file_id` do `download_button` é aleatório.

  Rode a versão anterior duas vezes. O que diverge ali é ruído.
- **Navegador:** sirva o app em `127.0.0.1` com um wrapper que injeta o
  login e instala o VCR. Meça com Playwright.
  - Ocioso = `[data-testid=stApp][data-test-script-state=notRunning]`
    e nenhum `[data-stale=true]`.
  - Use `Performance.getMetrics` via CDP antes e depois do clique
    (`TaskDuration`, `ScriptDuration`, `LayoutDuration`,
    `RecalcStyleDuration`), mais `PerformanceObserver('longtask')`.
  - Para atribuir o custo, use `Profiler.start/stop` e agrupe o tempo
    próprio por URL de script (streamlit, `sac`, plotly).
- **Custo de um componente:** repro isolado (6 instâncias × nenhuma ×
  alternativa) ligando e desligando um `st.toggle`. A tela real mistura
  tabelas, gráficos e iframes.

**Não fazer:**

- Não reporte o tempo com `cProfile` como tempo real.
- Não compare uma rodada da versão nova com o número de outro dia: o
  dado e a carga da máquina mudam.
- Não meça carga fria contra produção repetidas vezes: cada uma são
  cerca de 60 requisições ao Nano. Grave o VCR uma vez.
- Não deixe o servidor de medição no ar depois: ele serve dado real sem
  login (só `127.0.0.1`, e `pkill` ao fim).

## Exemplo

```python
# perf_wrapper.py — o AppTest roda ESTE arquivo
prof = cProfile.Profile() if _perfsink.profile else None
t0 = time.perf_counter()
prof and prof.enable()
try:
    runpy.run_path(os.path.join(ROOT, "app.py"), run_name="__main__")
finally:
    prof and prof.disable()
    _perfsink.runs.append((time.perf_counter() - t0, prof))
```

```python
# navegador: trabalho do main thread numa troca de aba
m0 = metricas(cdp)
page.locator(".st-key-nav_principal button", has_text="Rankings").first.click()
esperar_rerun_comecar(page); esperar_ocioso(page)
delta_ms = (metricas(cdp)["TaskDuration"] - m0["TaskDuration"]) * 1000
```

## Quando NÃO usar

- Mudança que não toca código executado a cada rerun.
- Pergunta de geometria/CSS: use
  [medir-css-com-repro-isolado.md](medir-css-com-repro-isolado.md).
- Lentidão do banco: comece por `pg_stat_statements` e EXPLAIN (ver
  [data-layer.md](../data-layer.md)).

## Referências

- Aplicado em: `ui/prioridades_acao.py::calcular_prioridades_loja`,
  `kpis/gerais.py::excluir_supervisores` (progress 2026-12-02)
- Diagnóstico de origem: [progress/2026-11-27c](../progress/2026-11-consolidado.md#2026-11-27c-diagnostico-renderizacao)
- Doc complementar: [validar-refactor-de-ui-com-apptest.md](validar-refactor-de-ui-com-apptest.md)

> **Dependência:** `playwright` está no `.venv`, mas não no
> `requirements.txt`. O Chromium headless foi baixado em 2026-12-02 com
> `.venv/bin/python -m playwright install chromium` (vai para
> `~/.cache/ms-playwright`).

---

**Autor (agente):** Claude Code
**Criado em:** 2026-12-02
**Última revisão:** 2026-12-02 por Claude Code
