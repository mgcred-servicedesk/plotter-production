"""
Catraca estrutural: todo wrapper ``@st.cache_data`` de
``src/dashboard/loaders.py`` que DELEGA por uma linha
(``return _fetch_algo(...)`` / ``return _executar_algo(...)``) precisa
aceitar ``cache_version``.

## Por que isso existe

Incidente de 09/2026: o ranking de consultores por atingimento veio
0,0% para TODOS, e o Dashboard de Pontuação da consultora PAULA
VIRGINIA GUIMARAES GONCALVES mostrou "% META PRATA 0.0%" com o aviso
"Loja HELP PENHA sem meta individual (escopo CONSULTOR)" — mesmo a
loja tendo meta individual de R$ 360.000 cadastrada (chamar o código
puro fora do Streamlit dava o número certo: 205.761 / 360.000 = 57,2%).

Causa raiz: ``_metas_produto_consultor_atual``/``_historico`` eram
wrappers de UMA linha decorados com ``@st.cache_data`` que só delegam
para ``_fetch_metas_produto_consultor``. ``st.cache_data`` versiona a
função DECORADA (assinatura + código-fonte dela), não as funções que
ela chama por dentro. Quando ``_fetch_metas_produto_consultor`` ganhou
colunas novas (``META_PRATA``, ``META_OURO``, aceleradores), a chave de
cache do wrapper não mudou — sessões já abertas continuaram servindo o
DataFrame do formato ANTIGO (7 colunas, sem ``META_PRATA``) por até 6h
(24h no histórico). Todo consumidor lia "sem meta" e caía no caminho de
meta 0. A suíte de testes (que chama o código puro, sem
``st.cache_data`` no meio) nunca teria pego isso — daí o teste-catraca
aqui: ele audita a ASSINATURA dos wrappers. Os testes comportamentais
também verificam que a mudança de versão realmente executa novo fetch.

A correção pontual (`_metas_produto_consultor_atual`/`_historico` com
`cache_version: int = 1`) já foi aplicada em ``src/`` fora desta
tarefa — mesmo padrão que ``_consolidar_atual``/``_historico`` já
usavam (``cache_version=4``). O argumento deve ser ``cache_version``,
sem underscore inicial: a Streamlit exclui argumentos prefixados por
underscore do hash, mesmo quando passados explicitamente pelo chamador.

## O tamanho real do problema — e por que a maioria fica de fora

Auditoria via AST (2026-09-11): dos wrappers cacheados que delegam por
uma linha, **25** ainda NÃO têm ``cache_version`` — a mesma bomba-relógio
esperando o próximo `_fetch_*` mudar de formato. Corrigi-los AGORA
invalidaria o cache de produção para todo mundo de uma vez (o mesmo
efeito colateral, só que espalhado por 25 fontes de dado ao mesmo
tempo) — fora do escopo desta tarefa, que é fechar a lacuna de
cobertura, não pagar a dívida. Por isso ``ALLOWLIST_DIVIDA_CONHECIDA``
existe: um wrapper nela é dívida DOCUMENTADA e aceita; um wrapper NOVO
fora dela quebra o teste. A lista só pode ENCOLHER — quando alguém
adiciona ``cache_version`` de verdade a um desses (pagando a dívida),
``test_allowlist_fica_honesta_quando_a_divida_e_paga`` força a remoção
do nome da lista, para ela nunca virar papel.

## O par FDR da Liga (2026-10-27)

``_fim_relacionamento_liga_atual``/``_historico`` (11469a9, 2026-10-21)
nasceram sem ``cache_version`` e esta catraca os pegou como wrappers
novos fora da allowlist. Em vez de entrarem na lista, foram versionados
na origem (``cache_version: int = 1``, passado explicitamente por
``carregar_fim_relacionamento_liga``) e passaram a constar nos três
testes de proteção abaixo: assinatura, dispatcher e invalidação real do
cache.
"""
import ast
import inspect
import pathlib

import pandas as pd
import pytest

from src.dashboard import loaders

# Divida PRE-EXISTENTE (auditoria de 2026-09-11, ver docstring do
# módulo): wrappers @st.cache_data de uma linha que delegam para um
# `_fetch_*`/executor sem `cache_version`. NAO adicionar nomes aqui
# para "abafar" um wrapper novo que devia ter sido versionado desde o
# início — isso é o próprio bug do incidente se repetindo. Só encolhe.
ALLOWLIST_DIVIDA_CONHECIDA = frozenset({
    "_contratos_pagos_atual", "_contratos_pagos_historico",
    "_contratos_em_analise_atual", "_contratos_em_analise_historico",
    "_digitacao_diaria_atual", "_digitacao_diaria_historico",
    "_digitacao_detalhe_atual", "_digitacao_detalhe_historico",
    "_contratos_cancelados_atual", "_contratos_cancelados_historico",
    "_pontuacao_atual", "_pontuacao_historico",
    "_metas_atual", "_metas_historico",
    "_metas_produto_atual", "_metas_produto_historico",
    "_metas_consultor_atual", "_metas_consultor_historico",
    "_vinculos_consultores_atual", "_vinculos_consultores_historico",
    "_pagamentos_online_cache",
    "_cobranca_consignavel_atual", "_cobranca_consignavel_historico",
    "_faixa_acelerador_atual", "_faixa_acelerador_historico",
})


def _e_decorator_cache_data(deco: ast.expr) -> bool:
    alvo = deco.func if isinstance(deco, ast.Call) else deco
    if isinstance(alvo, ast.Attribute):
        return alvo.attr == "cache_data"
    if isinstance(alvo, ast.Name):
        return alvo.id == "cache_data"
    return False


def _e_delegacao_de_uma_linha(corpo: list[ast.stmt]) -> bool:
    """``corpo`` (já sem docstring) é exatamente ``return outra_fn(...)``.

    Só essa forma tem o problema: qualquer lógica própria no wrapper
    (filtro, merge, cast) já faria o código-fonte da própria função
    mudar quando o formato mudasse — o que ``st.cache_data`` PEGA.
    """
    return (
        len(corpo) == 1
        and isinstance(corpo[0], ast.Return)
        and isinstance(corpo[0].value, ast.Call)
        and isinstance(corpo[0].value.func, ast.Name)
    )


def _wrappers_cache_data_que_delegam() -> dict[str, bool]:
    """Nome -> True se a assinatura tem ``cache_version``, para toda
    função de ``loaders.py`` decorada com ``@st.cache_data`` cujo corpo
    é uma delegação de uma linha (ver ``_e_delegacao_de_uma_linha``).

    AST sobre o ARQUIVO fonte, não ``inspect.signature`` sobre o
    objeto: o decorator do Streamlit não garante preservar a assinatura
    original via ``functools.wraps``, então o texto-fonte é a fonte
    estável de verdade — e é exatamente o que ``st.cache_data`` olha
    para montar a chave de cache.
    """
    caminho = inspect.getsourcefile(loaders)
    assert caminho is not None
    arvore = ast.parse(pathlib.Path(caminho).read_text(encoding="utf-8"))

    resultado: dict[str, bool] = {}
    for node in ast.iter_child_nodes(arvore):
        if not isinstance(node, ast.FunctionDef):
            continue
        if not any(_e_decorator_cache_data(d) for d in node.decorator_list):
            continue

        corpo = node.body
        if (
            corpo
            and isinstance(corpo[0], ast.Expr)
            and isinstance(corpo[0].value, ast.Constant)
        ):
            corpo = corpo[1:]  # pula a docstring

        if not _e_delegacao_de_uma_linha(corpo):
            continue

        nomes_arg = {a.arg for a in node.args.args} | {
            a.arg for a in node.args.kwonlyargs
        }
        resultado[node.name] = "cache_version" in nomes_arg

    return resultado


@pytest.mark.unit
class TestCatracaCacheVersionEmWrappersQueDelegam:
    """Ver docstring do módulo para o incidente que motiva este teste."""

    def test_wrapper_fora_da_allowlist_precisa_de_cache_version(self):
        wrappers = _wrappers_cache_data_que_delegam()
        sem_versao = {nome for nome, tem in wrappers.items() if not tem}
        novos = sem_versao - ALLOWLIST_DIVIDA_CONHECIDA
        assert not novos, (
            f"Wrapper(s) {sorted(novos)} decorado(s) com @st.cache_data "
            "delegam por uma linha para um _fetch_*/executor SEM "
            "`cache_version` — mesmo bug do incidente de 09/2026 (ranking "
            "de consultores 0% para todo mundo; HELP PENHA com meta "
            "individual real de 360.000 mas o app lendo formato antigo "
            "do cache por até 6h). Adicione `cache_version: int = 1` à "
            "assinatura (ver `_metas_produto_consultor_atual` como "
            "referência) e passe-o explicitamente no dispatcher "
            "`carregar_*`. Se for dívida conhecida e deliberada (não "
            "corrigir agora, fora do escopo da tarefa atual), adicione o "
            "nome à ALLOWLIST_DIVIDA_CONHECIDA — mas isso NÃO resolve o "
            "risco de produção, só documenta."
        )

    def test_allowlist_fica_honesta_quando_a_divida_e_paga(self):
        """Nome na allowlist que já tem `cache_version` (ou deixou de
        delegar por uma linha) precisa SAIR da lista — senão ela vira
        papel e ninguém percebe quando a dívida real encolheu."""
        wrappers = _wrappers_cache_data_que_delegam()
        sem_versao = {nome for nome, tem in wrappers.items() if not tem}
        resolvidos = ALLOWLIST_DIVIDA_CONHECIDA - sem_versao
        assert not resolvidos, (
            f"{sorted(resolvidos)} não está mais na situação de risco "
            "(já tem `cache_version` ou não delega mais por uma linha) "
            "mas ainda consta em ALLOWLIST_DIVIDA_CONHECIDA — remova o(s) "
            "nome(s) da lista."
        )

    def test_wrappers_ja_protegidos_nao_regridem(self):
        """Os wrappers já versionados — os 4 do incidente de 09/2026 e o
        par FDR da Liga — continuam com `cache_version`: trava contra
        alguém remover o parâmetro num refactor futuro sem perceber o
        motivo dele existir."""
        wrappers = _wrappers_cache_data_que_delegam()
        protegidos = {
            "_metas_produto_consultor_atual",
            "_metas_produto_consultor_historico",
            "_consolidar_atual",
            "_consolidar_historico",
            "_fim_relacionamento_liga_atual",
            "_fim_relacionamento_liga_historico",
            "_margem_complementar_temporada_atual",
            "_margem_complementar_temporada_historico",
        }
        for nome in protegidos:
            assert wrappers.get(nome) is True, (
                f"{nome} deveria ter `cache_version` na assinatura"
            )

    @pytest.mark.parametrize(
        "nome_dispatcher,nomes_wrappers",
        [
            (
                "carregar_metas_produto_consultor",
                ("_metas_produto_consultor_atual",
                 "_metas_produto_consultor_historico"),
            ),
            (
                "consolidar_dados",
                ("_consolidar_atual", "_consolidar_historico"),
            ),
            (
                "carregar_fim_relacionamento_liga",
                ("_fim_relacionamento_liga_atual",
                 "_fim_relacionamento_liga_historico"),
            ),
            (
                "carregar_margem_complementar_temporada",
                ("_margem_complementar_temporada_atual",
                 "_margem_complementar_temporada_historico"),
            ),
        ],
    )
    def test_dispatcher_passa_a_versao_explicitamente(
        self, nome_dispatcher, nomes_wrappers,
    ):
        """`cache_version` só protege se o CHAMADOR passar o valor —
        um default sozinho na assinatura do wrapper não muda a chave do
        cache dele até alguém de fato invocar com outro valor. O
        dispatcher precisa passar
        `cache_version=` explicitamente nas duas chamadas."""
        caminho = inspect.getsourcefile(loaders)
        arvore = ast.parse(pathlib.Path(caminho).read_text(encoding="utf-8"))

        dispatcher = next(
            node
            for node in ast.walk(arvore)
            if isinstance(node, ast.FunctionDef)
            and node.name == nome_dispatcher
        )
        chamadas_versionadas = [
            call
            for call in ast.walk(dispatcher)
            if isinstance(call, ast.Call)
            and isinstance(call.func, ast.Name)
            and call.func.id in nomes_wrappers
            and any(kw.arg == "cache_version" for kw in call.keywords)
        ]
        assert len(chamadas_versionadas) == 2


@pytest.mark.unit
@pytest.mark.parametrize(
    "nome_wrapper,nome_fetch,versao",
    [
        ("_metas_produto_consultor_atual", "_fetch_metas_produto_consultor", 1),
        ("_metas_produto_consultor_historico", "_fetch_metas_produto_consultor", 1),
        ("_consolidar_atual", "_executar_consolidacao", 4),
        ("_consolidar_historico", "_executar_consolidacao", 4),
        ("_fim_relacionamento_liga_atual", "_fetch_fim_relacionamento_liga", 1),
        ("_fim_relacionamento_liga_historico", "_fetch_fim_relacionamento_liga", 1),
    ],
)
def test_versao_invalida_cache_real(
    monkeypatch, nome_wrapper, nome_fetch, versao,
):
    """Mesma versao reutiliza o fetch; outra versao recalcula o frame."""
    chamadas = []

    def fetch_fake(mes, ano):
        chamadas.append((mes, ano))
        frame = pd.DataFrame({"VALOR": [len(chamadas)]})
        if nome_fetch == "_executar_consolidacao":
            return frame, pd.DataFrame(), pd.DataFrame(), None
        return frame

    monkeypatch.setattr(loaders, nome_fetch, fetch_fake)
    wrapper = getattr(loaders, nome_wrapper)
    wrapper.clear()
    try:
        primeiro = wrapper(9, 2026, versao)
        repetido = wrapper(9, 2026, versao)
        assert chamadas == [(9, 2026)]
        atualizado = wrapper(9, 2026, versao + 1)
        assert chamadas == [(9, 2026), (9, 2026)]
        if nome_fetch == "_executar_consolidacao":
            primeiro, repetido, atualizado = (
                primeiro[0], repetido[0], atualizado[0]
            )
        pd.testing.assert_frame_equal(primeiro, repetido)
        assert atualizado["VALOR"].tolist() == [2]
    finally:
        wrapper.clear()


@pytest.mark.unit
@pytest.mark.parametrize(
    "nome_wrapper",
    [
        "_margem_complementar_temporada_atual",
        "_margem_complementar_temporada_historico",
    ],
)
def test_versao_invalida_cache_real_margem_complementar(
    monkeypatch, nome_wrapper,
):
    """Variante do teste acima: o fetch da temporada MC recebe so
    ``ano_macica`` (sem mes/ano)."""
    chamadas = []

    def fetch_fake(ano_macica):
        chamadas.append(ano_macica)
        return pd.DataFrame({"VALOR": [len(chamadas)]})

    monkeypatch.setattr(
        loaders, "_fetch_margem_complementar_temporada", fetch_fake
    )
    wrapper = getattr(loaders, nome_wrapper)
    wrapper.clear()
    try:
        primeiro = wrapper(2027, 1)
        repetido = wrapper(2027, 1)
        assert chamadas == [2027]
        atualizado = wrapper(2027, 2)
        assert chamadas == [2027, 2027]
        pd.testing.assert_frame_equal(primeiro, repetido)
        assert atualizado["VALOR"].tolist() == [2]
    finally:
        wrapper.clear()
