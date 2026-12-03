"""
Botão "Atualizar Dados": só admin, e limpeza seletiva.

## O que estava errado

O botão ficava na sidebar de todos os perfis e chamava
`st.cache_data.clear()`. O cache do Streamlit é do PROCESSO: um clique
de qualquer usuário derrubava os caches de todo mundo, inclusive os
meses fechados (24h de TTL). A próxima tela de cada usuário pagava a
carga fria inteira, medida em 42-74 s (progress 2026-11-27c).

## O que vale agora

- Só o perfil logado `admin` vê o botão (`permissions.MATRIZ`).
- O botão limpa `loaders.CACHES_ATUALIZAR_DADOS` (mês corrente, fotos
  vivas, cadastros, catálogos) e os feriados, e preserva
  `loaders.CACHES_PRESERVADOS_NO_REFRESH` (meses fechados).
- `TestCatracaClassificacao` obriga todo cache novo de `loaders` a ser
  classificado, para não escapar do refresh em silêncio.
"""
import ast
import inspect
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from src.dashboard import loaders

_APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture(autouse=True)
def _cache_limpo():
    st.cache_data.clear()
    yield
    st.cache_data.clear()


def _caches_definidos_em_loaders() -> set[str]:
    arvore = ast.parse(inspect.getsource(loaders))
    return {
        n.name for n in arvore.body
        if isinstance(n, ast.FunctionDef)
        and any("cache_data" in ast.unparse(d) for d in n.decorator_list)
    }


@pytest.mark.unit
class TestCatracaClassificacao:
    def test_detector_acha_os_caches(self):
        """Sanidade do próprio detector: vazio faria a catraca passar."""
        assert "_contratos_pagos_atual" in _caches_definidos_em_loaders()

    def test_todo_cache_esta_em_exatamente_uma_lista(self):
        limpos = [f.__name__ for f in loaders.CACHES_ATUALIZAR_DADOS]
        preservados = [
            f.__name__ for f in loaders.CACHES_PRESERVADOS_NO_REFRESH
        ]
        assert len(set(limpos)) == len(limpos), "duplicado em limpos"
        assert not set(limpos) & set(preservados)
        assert set(limpos) | set(preservados) == _caches_definidos_em_loaders()

    def test_preserva_exatamente_os_meses_fechados(self):
        preservados = {
            f.__name__ for f in loaders.CACHES_PRESERVADOS_NO_REFRESH
        }
        historicos = {
            n for n in _caches_definidos_em_loaders()
            if n.endswith("_historico")
        }
        assert preservados == historicos


@pytest.mark.unit
class TestLimpezaSeletiva:
    def test_recarrega_o_mes_corrente_e_preserva_o_fechado(self, monkeypatch):
        fetches = []
        monkeypatch.setattr(
            loaders, "_fetch_contratos_pagos",
            lambda mes, ano: fetches.append((mes, ano)) or pd.DataFrame(),
        )

        def carregar_os_dois():
            loaders._contratos_pagos_atual(12, 2026)
            loaders._contratos_pagos_historico(11, 2026)

        carregar_os_dois()
        carregar_os_dois()
        assert fetches == [(12, 2026), (11, 2026)], "segunda rodada = cache"

        loaders.limpar_caches_atualizar_dados()
        carregar_os_dois()
        assert fetches == [(12, 2026), (11, 2026), (12, 2026)]

    def test_nao_usa_o_clear_global(self, monkeypatch):
        chamadas = []
        monkeypatch.setattr(
            st.cache_data, "clear", lambda: chamadas.append("GLOBAL")
        )
        loaders.limpar_caches_atualizar_dados()
        assert chamadas == []


@pytest.mark.unit
class TestLimparCachesPeriodoDoApp:
    def test_compoe_a_limpeza_sem_clear_global(self, monkeypatch):
        import app

        chamadas = []
        for nome in (
            "limpar_caches_atualizar_dados",
            "limpar_cache_feriados",
            "limpar_cache_comparativos",
            "limpar_cache_chat_ia",
        ):
            monkeypatch.setattr(
                app, nome, lambda _n=nome: chamadas.append(_n)
            )
        monkeypatch.setattr(
            app, "limpar_cache_kpis",
            lambda _ss: chamadas.append("limpar_cache_kpis"),
        )
        monkeypatch.setattr(
            st.cache_data, "clear", lambda: chamadas.append("GLOBAL")
        )

        app._limpar_caches_periodo()

        assert "GLOBAL" not in chamadas
        assert chamadas[:2] == [
            "limpar_caches_atualizar_dados", "limpar_cache_feriados",
        ]


@pytest.mark.unit
class TestBotaoNoApp:
    """O ``app.py`` de verdade decide quem recebe o callback.

    A sidebar do período é desenhada ANTES da carga do período; a carga é
    forçada a falhar (sem banco no teste) e cai no ``except`` do
    ``main()``, que mostra o erro — o botão já existe ou não a essa
    altura.
    """

    @pytest.fixture(autouse=True)
    def _sem_banco(self, monkeypatch):
        def _falha(*a, **k):
            raise RuntimeError("sem banco no teste")

        monkeypatch.setattr(loaders, "carregar_periodo_dashboard", _falha)

    def _botoes_da_sidebar(self, perfil, visualizar_como=None):
        at = AppTest.from_file(_APP, default_timeout=60)
        at.session_state["usuario_logado"] = {
            "nome": "Teste", "perfil": perfil, "escopo": ["HELP TESTE"],
        }
        at.session_state["periodo_padrao_carregado"] = True
        at.session_state["theme_mode"] = "light"
        if visualizar_como:
            at.session_state["visualizar_como"] = visualizar_como
        at.run()
        assert at.error, "a carga deveria ter falhado e caido no except"
        return [b.key for b in at.sidebar.button]

    def test_admin_ve(self):
        assert "btn_refresh_cache" in self._botoes_da_sidebar("admin")

    @pytest.mark.parametrize(
        "perfil", ["gestor", "gerente_comercial", "supervisor", "consultor"]
    )
    def test_outros_perfis_nao_veem(self, perfil):
        assert "btn_refresh_cache" not in self._botoes_da_sidebar(perfil)


def _script_periodo(com_refresh: bool) -> None:
    import streamlit as st

    from src.dashboard.ui.sidebar import render_periodo

    # Evita a consulta do ultimo periodo com dado (default da sessao).
    st.session_state["periodo_padrao_carregado"] = True
    st.session_state.setdefault("refreshes", 0)

    def _on_refresh():
        st.session_state["refreshes"] += 1

    render_periodo(on_refresh=_on_refresh if com_refresh else None)


@pytest.mark.unit
class TestBotaoNoPeriodo:
    def test_sem_callback_nao_ha_botao(self):
        at = AppTest.from_function(_script_periodo, args=(False,))
        at.run()
        assert not at.exception
        assert "btn_refresh_cache" not in [b.key for b in at.button]

    def test_com_callback_o_botao_limpa(self):
        at = AppTest.from_function(_script_periodo, args=(True,))
        at.run()
        at.button(key="btn_refresh_cache").click().run()
        assert not at.exception
        assert at.session_state["refreshes"] == 1
