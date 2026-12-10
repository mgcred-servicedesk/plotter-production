"""
Corte único da Margem Complementar no ``app.py`` (decisão de 10/12/2026).

Digitação, em análise e cancelamento de MC saem do pipeline geral; pagos
não mudam. O ``app.py`` corta num ponto só, depois do RLS e dos filtros
da sidebar: o PADRÃO é SEM MC e só três consumidores recebem os frames
COM MC (``obter_kpis_pipeline_periodo``, ``render_drilldown_card`` e
``render_tab_analiticos``). O ramo "sem pagos" repete a regra: KPIs com
MC (para a nota "Não inclui"), aba Em Análise sem MC.

Técnica: ``app.py`` inteiro via ``AppTest.from_file``, SEM rede. A carga
do período e os loaders do fluxo principal são fakes; o cliente Supabase
é trocado por uma função que levanta (acesso não previsto derruba o
teste em vez de ir ao banco). Os consumidores viram espiões que gravam
as propostas recebidas — o ``app.py`` faz ``from X import Y`` a cada
execução do script, então o ``monkeypatch`` no módulo de origem pega.
Regras em ``docs/agents/business-rules.md`` § "Margem Complementar".
"""
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

# A aba real, capturada antes de o fixture trocá-la por espião.
from src.dashboard.tabs.analiticos import (
    render_tab_analiticos as _RENDER_ANALITICOS_REAL,
)
from tests.conftest import MC_HOJE, linhas_mc

_APP = str(Path(__file__).resolve().parents[1] / "app.py")

MC = "MARGEM COMPLEMENTAR"
ADMIN = {"nome": "Adm", "perfil": "admin", "escopo": []}
GERENTE_SUL = {"nome": "Ger", "perfil": "gerente_comercial", "escopo": ["SUL"]}


def _frame(linhas, data_col):
    return pd.DataFrame(
        {
            "CONTRATO_ID": list(range(len(linhas))),
            "NUM_PROPOSTA": [ln[0] for ln in linhas],
            data_col: pd.to_datetime([ln[3] for ln in linhas]),
            "LOJA": [ln[1] for ln in linhas],
            "REGIAO": [ln[2] for ln in linhas],
            "REGIAO_ATUAL": [ln[2] for ln in linhas],
            "CONSULTOR": ["ANA"] * len(linhas),
            "VALOR": [100.0] * len(linhas),
            "SUBTIPO": [ln[4] for ln in linhas],
            "grupo_dashboard": ["CONSIGNADO"] * len(linhas),
        }
    )


# Pagos: a MC paga FICA (producao/meta/pontuacao nao mudam).
PAGOS = _frame(
    [
        ("PG-1", "LOJA A", "SUL", "2026-12-02", "NOVO"),
        ("PG-MC", "LOJA A", "SUL", "2026-12-03", MC),
    ],
    "DATA",
).assign(
    CREATED_AT=pd.to_datetime(["2026-12-02", "2026-12-03"]).tz_localize(
        "UTC"
    )
)
# Em analise: 2 nao-MC (uma de outra regiao) + 1 MC.
ANALISE = _frame(
    [
        ("AN-1", "LOJA A", "SUL", "2026-12-04", "NOVO"),
        ("AN-2", "LOJA N", "NORTE", "2026-12-04", "REFIN"),
        ("AN-MC", "LOJA A", "SUL", "2026-12-05", MC),
    ],
    "DATA_CADASTRO",
)
# Cancelados: 1 nao-MC + 1 MC.
CANCELADOS = _frame(
    [
        ("CA-1", "LOJA A", "SUL", "2026-12-04", "NOVO"),
        ("CA-MC", "LOJA A", "SUL", "2026-12-05", MC),
    ],
    "DATA_CADASTRO",
).assign(CLASSIFICACAO="liquido")

SEM_MC_ANALISE = {"AN-1", "AN-2"}
COM_MC_ANALISE = {"AN-1", "AN-2", "AN-MC"}
SEM_MC_CANCEL = {"CA-1"}
COM_MC_CANCEL = {"CA-1", "CA-MC"}

# Espioes gravam aqui (o AppTest roda no mesmo processo).
REG: dict = {}


def _props(frame) -> set:
    return set(frame["NUM_PROPOSTA"]) if "NUM_PROPOSTA" in frame else set()


def _gravar(nome, **frames):
    REG[nome] = {k: _props(v) for k, v in frames.items()}


@pytest.fixture
def app_principal(monkeypatch):
    """``app.py`` no fluxo principal (com pagos), sem rede, com espioes."""
    import src.config.supabase_client as sc
    import src.shared.dias_uteis as du
    from src.dashboard import auth, feriados_mgmt, loaders, presets_gestao
    from src.dashboard.chat_ia import tools as chat_tools
    from src.dashboard.kpis import gerais
    from src.dashboard.pages import dashboard_pontuacao, detalhes_cards
    from src.dashboard.pages import margem_complementar as mc
    from src.dashboard.tabs import analiticos, em_analise, produtos
    from src.dashboard.ui import (
        header,
        kpi_cards_reforma,
        prioridades_acao,
        resumo_executivo,
        sidebar,
    )

    REG.clear()

    def _sem_rede():
        raise AssertionError("acesso ao Supabase nao previsto no teste")

    for mod in (sc, loaders, auth, presets_gestao, feriados_mgmt):
        monkeypatch.setattr(mod, "get_supabase_client", _sem_rede)
    monkeypatch.setattr(du, "carregar_feriados", lambda mes, ano: set())

    def _carga(analise, cancelados, pagos):
        sup = pd.DataFrame({"SUPERVISOR": pd.Series(dtype=str)})
        vazio = pd.DataFrame({"VALOR": pd.Series(dtype=float)})
        monkeypatch.setattr(
            loaders,
            "carregar_periodo_dashboard",
            lambda mes, ano, on_progress=None: (
                pagos.copy(), vazio, sup, pd.DataFrame(), vazio,
                analise.copy(), cancelados.copy(),
            ),
        )

    monkeypatch.setattr(
        loaders, "carregar_headcount_ponderado",
        lambda mes, ano: pd.DataFrame({"LOJA": pd.Series(dtype=str)}),
    )
    monkeypatch.setattr(
        loaders, "carregar_pontuacao_efetiva",
        lambda mes, ano: pd.DataFrame(
            columns=["categoria_codigo", "pontos", "is_fallback"]
        ),
    )
    monkeypatch.setattr(loaders, "carregar_reconquista", lambda m, a: None)
    # Filtros da sidebar do gerente/supervisor (universo de lojas e
    # consultores ativos; a sidebar importa os nomes).
    monkeypatch.setattr(
        sidebar, "carregar_lojas_ativas",
        lambda: pd.DataFrame({
            "LOJA": ["LOJA A", "LOJA N"],
            "REGIAO": ["SUL", "NORTE"],
            "REGIAO_ATUAL": ["SUL", "NORTE"],
        }),
    )
    monkeypatch.setattr(
        sidebar, "carregar_consultores_ativos",
        lambda: pd.DataFrame({"CONSULTOR": pd.Series(dtype=str)}),
    )
    monkeypatch.setattr(
        loaders, "carregar_prestamista_cnc", lambda m, a: {"status": "x"}
    )
    monkeypatch.setattr(
        mc, "carregar_margem_complementar_temporada",
        lambda ano: pd.DataFrame(),
    )

    # ── Espioes ─────────────────────────────────────────
    monkeypatch.setattr(
        header, "render_status_bar",
        lambda *a, **kw: REG.__setitem__("status_bar", kw),
    )
    monkeypatch.setattr(
        gerais, "obter_kpis_gerais_periodo", lambda **kw: {"du_total": 20}
    )

    def _pipeline(**kw):
        _gravar(
            "pipeline", df=kw["df"], df_analise=kw["df_analise"],
            df_cancelados=kw["df_cancelados"],
        )
        return {}, {}

    def _qtd(**kw):
        _gravar("kpis_qtd", df_analise=kw["df_analise"])
        return {}

    monkeypatch.setattr(gerais, "obter_kpis_pipeline_periodo", _pipeline)
    monkeypatch.setattr(gerais, "obter_kpis_qtd_periodo", _qtd)
    for nome in (
        "obter_medias_periodo",
        "obter_medias_organizacao_periodo",
        "obter_metas_prod_diarias_periodo",
    ):
        monkeypatch.setattr(gerais, nome, lambda **kw: {})
    monkeypatch.setattr(gerais, "serie_diaria_pago", lambda df: [])

    def _chat(**kw):
        _gravar(
            "chat", df_analise=kw["df_analise"],
            df_cancelados=kw["df_cancelados"],
        )
        return object()

    monkeypatch.setattr(chat_tools, "ChatContext", _chat)
    monkeypatch.setattr(
        kpi_cards_reforma, "render_kpis_reforma", lambda **kw: None
    )
    monkeypatch.setattr(
        resumo_executivo, "render_resumo_executivo", lambda **kw: None
    )
    monkeypatch.setattr(
        prioridades_acao, "render_prioridades_acao",
        lambda **kw: _gravar("prioridades", df_analise=kw["df_analise"]),
    )
    monkeypatch.setattr(
        produtos, "render_tab_produtos",
        lambda *a, **kw: _gravar("tab_produtos", df_analise=kw["df_analise"]),
    )
    monkeypatch.setattr(
        analiticos, "render_tab_analiticos",
        lambda df, df_sup, df_analise, df_cancelados, **kw: _gravar(
            "tab_analiticos", df=df, df_analise=df_analise,
            df_cancelados=df_cancelados,
        ),
    )
    monkeypatch.setattr(
        em_analise, "render_tab_em_analise",
        lambda df_analise, df_sup, **kw: _gravar(
            "tab_em_analise", df_analise=df_analise
        ),
    )
    monkeypatch.setattr(
        detalhes_cards, "render_drilldown_card",
        lambda card_page, **kw: _gravar(
            "drilldown", df=kw["df"], df_analise=kw["df_analise"],
            df_cancelados=kw["df_cancelados"],
        ),
    )
    monkeypatch.setattr(
        dashboard_pontuacao, "render_dashboard_pontuacao",
        lambda **kw: _gravar(
            "pontuacao", df_analise=kw["df_analise"],
            df_cancelados=kw["df_cancelados"],
        ),
    )

    def _montar(
        usuario=ADMIN, analise=ANALISE, cancelados=CANCELADOS, pagos=PAGOS,
        **estado,
    ):
        _carga(analise, cancelados, pagos)
        at = AppTest.from_file(_APP, default_timeout=120)
        at.session_state["usuario_logado"] = usuario
        # Periodo padrao ja resolvido: sem `carregar_ultimo_periodo`.
        at.session_state["periodo_padrao_carregado"] = True
        at.session_state["ano_padrao"] = 2026
        at.session_state["mes_padrao"] = 12
        for chave, valor in estado.items():
            at.session_state[chave] = valor
        return at

    return _montar


def _rodar(at):
    at.run()
    assert not at.exception, [e.message for e in at.exception]
    assert not at.error, [e.value for e in at.error]
    return at


@pytest.mark.slow
@pytest.mark.unit
class TestCorteUnicoFluxoPrincipal:
    def test_padrao_sem_mc_nos_consumidores_do_pipeline(self, app_principal):
        _rodar(app_principal())
        # Barra de status: em analise do escopo e cancelados do admin
        # (pre-RLS), os dois sem MC.
        assert REG["status_bar"]["num_em_analise"] == 2
        assert REG["status_bar"]["num_cancelados"] == 1
        assert REG["kpis_qtd"]["df_analise"] == SEM_MC_ANALISE
        assert REG["chat"] == {
            "df_analise": SEM_MC_ANALISE, "df_cancelados": SEM_MC_CANCEL,
        }
        assert REG["prioridades"]["df_analise"] == SEM_MC_ANALISE
        # Aba padrao (Produtos): digitados em analise sem MC.
        assert REG["tab_produtos"]["df_analise"] == SEM_MC_ANALISE

    def test_kpis_do_pipeline_recebem_com_mc(self, app_principal):
        """A exclusao e interna; com frames sem MC a nota sumiria."""
        _rodar(app_principal())
        assert REG["pipeline"] == {
            "df": {"PG-1", "PG-MC"},  # pagos inalterados
            "df_analise": COM_MC_ANALISE,
            "df_cancelados": COM_MC_CANCEL,
        }

    def test_aba_analiticos_recebe_com_mc(self, app_principal):
        at = _rodar(app_principal())
        at.button_group(key="nav_principal").set_value("Analiticos")
        _rodar(at)
        assert REG["tab_analiticos"] == {
            "df": {"PG-1", "PG-MC"},
            "df_analise": COM_MC_ANALISE,
            "df_cancelados": COM_MC_CANCEL,
        }

    def test_aba_em_analise_recebe_sem_mc(self, app_principal):
        at = _rodar(app_principal())
        at.button_group(key="nav_principal").set_value("Em Analise")
        _rodar(at)
        assert REG["tab_em_analise"]["df_analise"] == SEM_MC_ANALISE

    def test_drilldown_recebe_com_mc(self, app_principal):
        _rodar(app_principal(card_page="em_analise"))
        assert REG["drilldown"]["df_analise"] == COM_MC_ANALISE
        assert REG["drilldown"]["df_cancelados"] == COM_MC_CANCEL
        assert REG["drilldown"]["df"] == {"PG-1", "PG-MC"}

    def test_corte_depois_do_rls(self, app_principal):
        """Os dois pares descrevem o MESMO escopo: o gerente do SUL nao
        recebe a proposta do NORTE em nenhum deles."""
        _rodar(app_principal(GERENTE_SUL))
        assert REG["pipeline"]["df_analise"] == {"AN-1", "AN-MC"}
        assert REG["tab_produtos"]["df_analise"] == {"AN-1"}
        assert REG["status_bar"]["num_em_analise"] == 1


@pytest.mark.slow
@pytest.mark.unit
class TestRamoSemPagos:
    """Sem pagos: card de analise com a nota "Nao inclui" e aba sem MC."""

    def test_card_com_nota_e_aba_sem_mc(self, app_principal):
        sem_pagos = PAGOS.iloc[0:0]
        at = _rodar(app_principal(pagos=sem_pagos))
        assert any("Nenhum contrato pago" in i.value for i in at.info)
        html = " ".join(m.value for m in at.markdown)
        assert "Não inclui Margem Complementar (1 · R&#36; 100)" in html
        # Card principal sem MC: 2 propostas.
        assert "2 propostas" in html
        assert REG["tab_em_analise"]["df_analise"] == SEM_MC_ANALISE


@pytest.mark.slow
@pytest.mark.unit
class TestCorteViewPontuacao:
    def test_dashboard_de_pontuacao_recebe_sem_mc(self, app_principal):
        """Pontos em analise/cancelados do Dashboard de Pontuacao: sem MC."""
        _rodar(app_principal(dashboard_view="pontuacao"))
        assert REG["pontuacao"] == {
            "df_analise": SEM_MC_ANALISE, "df_cancelados": SEM_MC_CANCEL,
        }


class _HojeMc(date):
    @classmethod
    def today(cls):
        return MC_HOJE


def _temporada_mc_admin():
    """Temporada 2026/27 (pré-fechamento, colunas da 160 + 161)."""
    extra = dict(
        DUPLICIDADE_CLIENTE=False, DISPUTA_ATIVA=False, POSICAO_FILA=1,
        CHAVE_CLIENTE=1,
    )
    return pd.concat(
        [
            linhas_mc(2, cad="2026-11-15", valor=100.0, **extra),
            linhas_mc(
                1, cad="2026-11-20", status="PAGO", valor=250.0,
                pgto="2026-12-01", **extra,
            ),
        ],
        ignore_index=True,
    ).assign(NUM_PROPOSTA=["MC-1", "MC-2", "MC-3"])


@pytest.mark.slow
@pytest.mark.unit
class TestSubAbaMargemComplementarIndependeDoMes:
    """Analíticos › Margem Complementar: a temporada padrão pela data de
    hoje, a mesma em qualquer mês selecionado na sidebar."""

    def test_mesma_temporada_e_mesmos_cards_em_outro_mes(
        self, app_principal, monkeypatch
    ):
        from src.dashboard.pages import margem_complementar as mc
        from src.dashboard.tabs import analiticos

        anos = []

        def _loader(ano_macica):
            anos.append(ano_macica)
            return _temporada_mc_admin()

        monkeypatch.setattr(
            analiticos, "render_tab_analiticos", _RENDER_ANALITICOS_REAL
        )
        monkeypatch.setattr(
            mc, "carregar_margem_complementar_temporada", _loader
        )
        monkeypatch.setattr(mc, "date", _HojeMc)

        at = _rodar(app_principal())
        at.button_group(key="nav_principal").set_value("Analiticos")
        _rodar(at)
        at.button_group(key="nav_analiticos").set_value(
            "Margem Complementar"
        )
        _rodar(at)
        cards_dez = {m.label: m.value for m in at.metric}
        assert cards_dez == {
            "Digitados": "R$ 450,00",
            "Em análise": "R$ 200,00",
            "Pagos": "R$ 250,00",
            "Cancelados líquidos": "R$ 0,00",
        }

        mes = next(s for s in at.sidebar.selectbox if s.label == "Mes")
        mes.set_value(2)
        _rodar(at)
        assert next(
            s for s in at.sidebar.selectbox if s.label == "Mes"
        ).value == 2
        assert {m.label: m.value for m in at.metric} == cards_dez
        # 07/12/2026 -> Temporada 2026/27 (2027), em dezembro e em
        # fevereiro; nunca a temporada do mês selecionado (02 -> 2026).
        assert anos and set(anos) == {2027}
