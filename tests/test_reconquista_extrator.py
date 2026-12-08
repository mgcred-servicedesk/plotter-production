"""
Extrator de Reconquistas — Efetivadas a partir de 11/2026 (migration 162).

Cobre as quatro camadas da troca de fonte:
- regra pura (`kpis/reconquista.py`): vigencia, contagem de elegiveis,
  quebra por consultor e por loja;
- orquestracao (`carregar_reconquista`): o extrator vira
  `totais["efetivadas"]`, a liga vira `liga_efetivadas`, estados de
  falha nunca viram zero nem o numero da liga, e o acelerador por
  consultor passa a usar o extrator;
- card principal: "—" sem extrator, linha "Liga do banco";
- sub-aba "Reconquistas" do analitico.
"""
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.dashboard import loaders
from src.dashboard.kpis.reconquista import (
    EXTRATOR_ERRO,
    EXTRATOR_FORA,
    EXTRATOR_NAO_IMPORTADA,
    EXTRATOR_OK,
    LIGA_NAO_IMPORTADA,
    LIGA_OK,
    efetivadas_por_consultor_extrator,
    extrator_vigente,
    reconquistas_por_loja,
    totais_extrator,
)


def _extrator() -> pd.DataFrame:
    """5 linhas: ANA 2 elegiveis, BRUNO 1 elegivel + 1 nao elegivel,
    CARLA 1 elegivel (em L2)."""
    return pd.DataFrame({
        "co_adesao": [10, 11, 12, 13, 14],
        "ano": [2026] * 5,
        "mes": [11] * 5,
        "mes_reconquista": [202611] * 5,
        "elegivel": [True, True, True, False, True],
        "flag_elegibilidade": ["ELEGÍVEL"] * 3 + ["NÃO ELEGÍVEL", "ELEGÍVEL"],
        "loja": ["L1", "L1", "L1", "L1", "L2"],
        "regiao": ["R1", "R1", "R1", "R1", "R2"],
        "consultor": ["ANA", "ANA", "BRUNO", "BRUNO", "CARLA"],
        "consultor_identificado": [True, True, True, True, False],
        "dt_promessa": ["2026-10-15"] * 5,
        "origem": ["Promessa do mês anterior"] * 5,
        "janela_promessa": ["Maciça 202611 | 05/10 a 04/11"] * 5,
        "canal_promessa": ["SITE"] * 5,
        "nivel_atribuicao": ["N1 ATENDEU E DIGITOU"] * 4 + ["N4 SEM ATENDIMENTO"],
    })


def _liga() -> pd.DataFrame:
    """Liga de 11/2026: 2 contabilizadas (ANA), 1 nao."""
    return pd.DataFrame({
        "co_adesao": [10, 20, 21],
        "qtde": [1, 1, 0],
        "loja": ["L1"] * 3,
        "regiao": ["R1"] * 3,
        "consultor": ["ANA"] * 3,
        "ano": [2026] * 3,
        "mes": [11] * 3,
    })


# ── Regra pura ──────────────────────────────────────────────────────


@pytest.mark.unit
class TestRegraExtrator:
    def test_vigencia_comeca_em_novembro_de_2026(self):
        assert not extrator_vigente(10, 2026)
        assert extrator_vigente(11, 2026)
        assert extrator_vigente(1, 2027)

    def test_conta_so_elegiveis(self):
        t = totais_extrator(_extrator())
        assert t == {
            "efetivadas": 4, "extrator_listadas": 5,
            "extrator_nao_elegiveis": 1,
        }

    def test_nulo_nao_conta(self):
        df = _extrator()
        df["elegivel"] = df["elegivel"].astype(object)
        df.loc[0, "elegivel"] = None
        assert totais_extrator(df)["efetivadas"] == 3

    def test_vazio_e_zero(self):
        assert totais_extrator(pd.DataFrame())["efetivadas"] == 0

    def test_por_consultor_so_elegiveis(self):
        pc = efetivadas_por_consultor_extrator(_extrator()).set_index("consultor")
        assert pc.loc["ANA", "efetivadas"] == 2
        assert pc.loc["BRUNO", "efetivadas"] == 1
        assert pc.loc["CARLA", "efetivadas"] == 1

    def test_por_loja(self):
        pl = reconquistas_por_loja(_extrator())
        assert list(pl.columns) == ["regiao", "loja", "reconquistas", "nao_elegiveis"]
        l1 = pl.set_index("loja").loc["L1"]
        assert (l1["reconquistas"], l1["nao_elegiveis"]) == (3, 1)
        assert pl.iloc[0]["loja"] == "L1"  # mais reconquistas primeiro


# ── Orquestracao ────────────────────────────────────────────────────


@pytest.fixture
def ambiente(monkeypatch):
    """Substitui toda carga de `carregar_reconquista` (mesmo desenho de
    test_loader_reconquista_liga.py). `estado["extrator"]` e
    `estado["liga"]`: DataFrame ou Exception."""
    estado = {
        "extrator": _extrator(),
        "liga": _liga(),
        "perfil": {"perfil": "consultor"},
        "filtro": None,
    }

    def _cache(mes, ano):
        ref_mes, ref_ano = loaders._mes_apuracao_anterior(mes, ano)
        return {
            "ref_mes": ref_mes, "ref_ano": ref_ano,
            "clientes": pd.DataFrame(),
            "clientes_ant": pd.DataFrame(),
            "clientes_prox": pd.DataFrame(),
        }

    def _fonte(chave):
        def _ler(mes, ano):
            valor = estado[chave]
            if isinstance(valor, Exception):
                raise valor
            return valor
        return _ler

    monkeypatch.setattr(loaders, "_reconquista_cache", _cache)
    monkeypatch.setattr(
        loaders, "_reconquista_todos",
        lambda: pd.DataFrame(columns=["consultor", "loja", "regiao"]),
    )
    monkeypatch.setattr(loaders, "_liga_periodo", _fonte("liga"))
    monkeypatch.setattr(loaders, "_extrator_periodo", _fonte("extrator"))
    monkeypatch.setattr(
        loaders, "_promessa_periodo", lambda mes, ano: pd.DataFrame()
    )
    monkeypatch.setattr(
        loaders, "_liga_desde",
        lambda mes, ano: pd.DataFrame(columns=["co_adesao", "ano", "mes", "qtde"]),
    )
    monkeypatch.setattr(
        loaders, "_filtro_rls_reconquista", lambda: estado["filtro"]
    )
    monkeypatch.setattr(loaders, "_filtrar_rls_reconquista", lambda dados: dados)
    monkeypatch.setattr(loaders, "_obter_perfil_efetivo", lambda: estado["perfil"])
    monkeypatch.setattr(loaders, "aplicar_rls", lambda df: df)
    monkeypatch.setattr(
        loaders, "carregar_cobranca_consignavel",
        lambda mes, ano: pd.DataFrame({"CONSULTOR": ["ANA"]}),
    )
    monkeypatch.setattr(
        loaders, "carregar_supervisores",
        lambda mes, ano: pd.DataFrame(columns=["SUPERVISOR"]),
    )
    monkeypatch.setattr(
        loaders, "carregar_consultores_ativos",
        lambda: pd.DataFrame({"CONSULTOR": ["ANA", "BRUNO", "CARLA"]}),
    )
    monkeypatch.setattr(
        loaders, "carregar_faixa_acelerador",
        lambda qtd, mes, ano: {
            "rotulo": f"faixa-{qtd}", "is_fallback": False,
            "is_deflator": False,
        },
    )
    return estado


@pytest.mark.unit
class TestCarregarReconquistaExtrator:
    def test_novembro_conta_pelo_extrator(self, ambiente):
        out = loaders.carregar_reconquista(11, 2026)
        t = out["totais"]
        assert t["extrator_status"] == EXTRATOR_OK
        assert t["efetivadas"] == 4            # extrator, NAO os 2 da liga
        assert t["extrator_nao_elegiveis"] == 1
        # Liga segue lida, como metrica secundaria.
        assert t["liga_status"] == LIGA_OK
        assert t["liga_efetivadas"] == 2
        assert len(out["extrator"]) == 5
        assert out["extrator_por_loja"]["reconquistas"].sum() == 4

    def test_acelerador_usa_o_extrator(self, ambiente):
        out = loaders.carregar_reconquista(11, 2026)
        pc = out["por_consultor"].set_index("consultor")
        assert pc.loc["ANA", "efetivadas"] == 2
        assert pc.loc["BRUNO", "efetivadas"] == 1
        assert pc.loc["CARLA", "efetivadas"] == 1
        # faixa agregada = 4 do extrator + 1 de consignavel
        assert out["totais"]["faixa_agregada"]["rotulo"] == "faixa-5"

    def test_outubro_segue_a_liga_sem_ler_o_extrator(self, ambiente):
        ambiente["extrator"] = AssertionError("outubro nao le o extrator")
        out = loaders.carregar_reconquista(10, 2026)
        t = out["totais"]
        assert t["extrator_status"] == EXTRATOR_FORA
        assert t["efetivadas"] == 2  # liga
        assert "liga_efetivadas" not in t
        assert out["extrator"].empty

    def test_extrator_nao_importado_nao_vira_zero_nem_liga(self, ambiente):
        ambiente["extrator"] = pd.DataFrame()
        out = loaders.carregar_reconquista(11, 2026)
        t = out["totais"]
        assert t["extrator_status"] == EXTRATOR_NAO_IMPORTADA
        assert t["faixa_agregada"] is None
        assert out["por_consultor"].empty
        # a liga NAO entra no lugar
        assert t["liga_efetivadas"] == 2

    def test_falha_de_leitura_vira_erro(self, ambiente):
        ambiente["extrator"] = RuntimeError("view ausente")
        out = loaders.carregar_reconquista(11, 2026)
        t = out["totais"]
        assert t["extrator_status"] == EXTRATOR_ERRO
        assert t["faixa_agregada"] is None
        assert out["por_consultor"].empty

    def test_liga_ausente_nao_bloqueia_mais_o_acelerador(self, ambiente):
        ambiente["liga"] = pd.DataFrame()
        out = loaders.carregar_reconquista(11, 2026)
        t = out["totais"]
        assert t["liga_status"] == LIGA_NAO_IMPORTADA
        assert t["liga_efetivadas"] is None
        assert t["efetivadas"] == 4
        assert t["faixa_agregada"]["rotulo"] == "faixa-5"
        assert not out["por_consultor"].empty

    def test_rls_recorta_o_extrator(self, ambiente):
        ambiente["filtro"] = lambda df: df[df["consultor"] == "BRUNO"]
        out = loaders.carregar_reconquista(11, 2026)
        assert out["totais"]["efetivadas"] == 1
        assert set(out["extrator"]["consultor"]) == {"BRUNO"}

    def test_rls_que_esvazia_e_zero_legitimo(self, ambiente):
        ambiente["filtro"] = lambda df: df.iloc[0:0]
        out = loaders.carregar_reconquista(11, 2026)
        assert out["totais"]["extrator_status"] == EXTRATOR_OK
        assert out["totais"]["efetivadas"] == 0

    def test_cache_do_extrator_entra_no_atualizar_dados(self):
        assert loaders._extrator_periodo in loaders.CACHES_ATUALIZAR_DADOS


# ── Card principal ──────────────────────────────────────────────────


def _script_cards(dados, mes, ano):
    import streamlit as st  # noqa: F401  (necessario no script isolado)

    from src.dashboard.ui.kpi_cards_reforma import render_cards_reconquista

    render_cards_reconquista(dados, mes, ano)


def _dados_card(extrator_status, liga_status="ok", perfil="gestor", efetivadas=260):
    return {
        "ref_mes": 10, "ref_ano": 2026,
        "totais": {
            "total": 0, "total_geral": 0,
            "efetivadas": efetivadas, "promessas": 3,
            "sem_reconquista": 0, "conversao": 0.0,
            "faixa": {"rotulo": "—", "cor": "#999"},
            "cobranca_consignavel": 2,
            "acelerador_perfil": perfil,
            "faixa_agregada": None,
            "liga_status": liga_status,
            "liga_nao_contabilizadas": 43,
            "liga_efetivadas": 190 if liga_status == "ok" else None,
            "extrator_status": extrator_status,
            "extrator_nao_elegiveis": 1,
        },
        "por_consultor": None,
        "prox": None,
    }


def _html_card(dados, mes=11, ano=2026) -> tuple[AppTest, str]:
    at = AppTest.from_function(
        _script_cards, kwargs=dict(dados=dados, mes=mes, ano=ano),
    )
    at.run()
    assert not at.exception
    return at, " ".join(m.value for m in at.markdown)


@pytest.mark.unit
class TestCardExtrator:
    def test_mostra_extrator_e_a_liga_como_linha_secundaria(self):
        at, html = _html_card(_dados_card("ok"))
        assert "Reconquistas elegíveis" in html
        assert ">260<" in html
        assert "Liga do banco: 190 contabilizadas" in html
        assert "<strong>262</strong> com Efetivadas" in html
        assert "Contabilizadas pela liga" not in html
        assert not at.warning

    def test_liga_nao_importada_so_muda_a_linha_secundaria(self):
        at, html = _html_card(_dados_card("ok", liga_status="nao_importada"))
        assert "Liga do banco: não importada" in html
        assert ">260<" in html
        # liga ausente nao gera aviso nem bloqueia o acelerador
        assert not at.warning
        assert "<strong>262</strong> com Efetivadas" in html

    def test_extrator_nao_importado_mostra_traco_e_avisa(self):
        at, html = _html_card(_dados_card("nao_importada", efetivadas=0))
        assert "Extrator de Reconquistas não importado" in html
        assert "<strong>—</strong> com Efetivadas" in html
        assert "ainda não importado" in " ".join(w.value for w in at.warning)

    def test_extrator_com_erro(self):
        at, html = _html_card(_dados_card("erro", efetivadas=0))
        assert "Falha ao carregar o Extrator de Reconquistas" in html
        assert "Extrator de Reconquistas" in " ".join(e.value for e in at.error)

    def test_outubro_segue_a_liga(self):
        dados = _dados_card("fora")
        _, html = _html_card(dados, mes=10, ano=2026)
        assert "Contabilizadas pela liga" in html
        assert "Liga do banco" not in html


# ── Sub-aba "Reconquistas" ──────────────────────────────────────────


def _script_render_reconquista(reconquista):
    import streamlit as st  # noqa: F401  (necessario no script isolado)

    from src.dashboard.tabs.analiticos import _render_reconquista

    _render_reconquista(reconquista)


def _dict_analitico(status="ok") -> dict:
    ok = status == "ok"
    ext = _extrator() if ok else pd.DataFrame()
    return {
        "ref_mes": 10, "ref_ano": 2026,
        "apuracao_mes": 11, "apuracao_ano": 2026,
        "totais": {
            "liga_status": "ok", "liga_efetivadas": 2,
            "extrator_status": status,
            "efetivadas": 4 if ok else 0,
            "promessa_status": "nao_importada",
            "promessa_macica": 202612,
        },
        "liga": _liga(),
        "extrator": ext,
        "extrator_por_loja": reconquistas_por_loja(ext),
        "clientes_todos": pd.DataFrame(),
        "por_loja_mes": pd.DataFrame(),
        "promessas": pd.DataFrame(),
    }


def _rodar(dados) -> AppTest:
    at = AppTest.from_function(
        _script_render_reconquista, kwargs=dict(reconquista=dados),
    )
    at.run()
    assert not at.exception
    return at


@pytest.mark.unit
class TestSubabaReconquistas:
    def test_abre_em_reconquistas_com_as_metricas(self):
        at = _rodar(_dict_analitico())
        assert at.button_group[0].value == "Reconquistas"
        metricas = {m.label: m.value for m in at.metric}
        assert metricas["Reconquistas elegíveis"] == "4"
        assert metricas["Não elegíveis"] == "1"
        assert metricas["Sem consultor identificado"] == "1"
        # detalhe abre em Elegíveis: 4 linhas
        detalhe = at.dataframe[-1].value
        assert len(detalhe) == 4
        assert "Nível de Atribuição" in detalhe.columns

    def test_caption_do_topo_fala_do_extrator(self):
        at = _rodar(_dict_analitico())
        texto = " ".join(c.value for c in at.caption)
        assert "4 reconquistas elegíveis (Extrator)" in texto

    def test_nao_importado_avisa(self):
        at = _rodar(_dict_analitico("nao_importada"))
        assert "ainda não importado" in " ".join(w.value for w in at.warning)

    def test_outubro_nao_tem_a_subaba(self):
        dados = _dict_analitico()
        dados["totais"]["extrator_status"] = "fora"
        dados["apuracao_mes"] = 10
        at = _rodar(dados)
        assert "Reconquistas" not in at.button_group[0].options
