"""
Testes dos calculadores puros de ``src/dashboard/ui/prioridades_acao.py``
(``calcular_aceleradores_consultor``, ``calcular_prioridades_consultor``,
``calcular_prioridades_loja``).

Streamlit importa em modo bare (sem servidor); as funções de cálculo são
puras e não chamam ``st.*``.
"""
import pandas as pd
import pytest

from src.dashboard.ui.prioridades_acao import (
    calcular_aceleradores_consultor,
    calcular_prioridades_consultor,
    calcular_prioridades_loja,
)

# Caso real 11/2026: o contrato grafa a supervisora em caixa mista
# (cadastro de HELP BONSUCESSO) e o ledger em caixa alta.
DJANE_CONTRATO = "Djane Maria Pereira dos Santos"
SUP_DJANE = pd.DataFrame({"SUPERVISOR": ["DJANE MARIA PEREIRA DOS SANTOS"]})


@pytest.fixture
def df_loja_com_supervisora():
    """Loja A, 3 dias de venda cada: Ana 900, Bia 300, Djane 30.

    Sem a supervisora, a média é 600 e só Bia fica abaixo. Com ela
    vazando como consultora, a média cai e Djane vira a pior da loja.
    """
    nomes = ["Ana"] * 3 + ["Bia"] * 3 + [DJANE_CONTRATO] * 3
    return pd.DataFrame({
        "LOJA": ["A"] * 9,
        "CONSULTOR": nomes,
        "VALOR": [300.0] * 3 + [100.0] * 3 + [10.0] * 3,
        "DATA": pd.to_datetime(
            ["2026-11-02", "2026-11-03", "2026-11-04"] * 3
        ),
    })


@pytest.fixture
def df_aceleradores():
    """João vendeu BMG Med; Maria zerada no acelerador; Amos é Vai e Vem."""
    return pd.DataFrame({
        "LOJA": ["A", "B", "VAI E VEM"],
        "CONSULTOR": ["João", "Maria", "Amos"],
        "VALOR": [1000.0, 500.0, 800.0],
        "is_bmg_med": [True, False, False],
    })


@pytest.mark.unit
class TestCalcularAceleradoresConsultor:
    def test_zerados_priorizados(self, df_aceleradores):
        r = calcular_aceleradores_consultor(df_aceleradores, pd.DataFrame())
        bmg = next(a for a in r if a["produto"] == "BMG_MED")
        assert bmg["tem_zeros"]
        zerados = [c["consultor"] for c in bmg["todos_zeros"]]
        assert "Maria" in zerados

    def test_exclui_supervisores(self, df_aceleradores):
        sup = pd.DataFrame({"SUPERVISOR": ["Maria"]})
        r = calcular_aceleradores_consultor(df_aceleradores, sup)
        bmg = next(a for a in r if a["produto"] == "BMG_MED")
        nomes = [c["consultor"] for c in bmg["consultores"]]
        assert "Maria" not in nomes

    def test_exclui_loja_backoffice(self, df_aceleradores):
        # Amos (Vai e Vem) não aparece zerado nem entra na média da
        # organização: média BMG Med = 1/2 consultores (não 1/3).
        r = calcular_aceleradores_consultor(df_aceleradores, pd.DataFrame())
        bmg = next(a for a in r if a["produto"] == "BMG_MED")
        todos = [c["consultor"] for c in bmg["todos_zeros"] + bmg["consultores"]]
        assert "Amos" not in todos
        assert bmg["consultores"][0]["media_org"] == pytest.approx(0.5)

    def test_df_vazio(self):
        assert calcular_aceleradores_consultor(pd.DataFrame(), None) == []

    def test_exclui_supervisor_com_grafia_diferente(self):
        df = pd.DataFrame({
            "LOJA": ["A", "A", "A"],
            "CONSULTOR": ["João", "Ana", DJANE_CONTRATO],
            "VALOR": [1000.0, 500.0, 800.0],
            "is_bmg_med": [True, False, False],
        })
        r = calcular_aceleradores_consultor(df, SUP_DJANE)
        bmg = next(a for a in r if a["produto"] == "BMG_MED")
        todos = [c["consultor"] for c in bmg["todos_zeros"] + bmg["consultores"]]
        assert DJANE_CONTRATO not in todos
        assert "Ana" in todos


@pytest.mark.unit
class TestPrioridadesConsultorSupervisor:
    def test_exclui_supervisor_com_grafia_diferente(
        self, df_loja_com_supervisora
    ):
        r = calcular_prioridades_consultor(
            df_loja_com_supervisora, SUP_DJANE, du_decorridos=4
        )
        assert [p["consultor"] for p in r] == ["Bia"]


@pytest.mark.unit
class TestPrioridadesLojaSupervisor:
    def test_exclui_supervisor_com_grafia_diferente(
        self, df_loja_com_supervisora
    ):
        metas = pd.DataFrame({"LOJA": ["A"], "MIX": [10000.0]})
        r = calcular_prioridades_loja(
            df_loja_com_supervisora, metas, df_sup=SUP_DJANE
        )
        baixa = [c["consultor"] for c in r[0]["consultores_baixa_perf"]]
        assert baixa == ["Bia"]


@pytest.fixture
def df_tres_lojas():
    """A abaixo da meta, B batida, C sem meta, D abaixo e pior que A.

    Grupos: CNC (meta na coluna CNC), PACK (meta na coluna FGTS via
    ``grupo_meta``) e SAQUE (meta zero: fica fora dos produtos). A loja
    D nao vendeu PACK: o grupo entra com 0%. A ultima linha tem LOJA
    nula e nao pode virar loja.
    """
    return pd.DataFrame({
        "LOJA": ["A", "A", "A", "A", "B", "C", "D", "D", "D", None],
        "REGIAO": ["R1", "R1", "R1", "R1", "R1", "R2", "R2", "R2", "R2", "R2"],
        "CONSULTOR": [
            "Ana", "Bia", "Bia", "Caio", "Davi", "Eva", "Fabio", "Gil",
            "Supervisor Hugo", "Ana",
        ],
        "grupo_dashboard": [
            "CNC", "PACK", "CNC", "SAQUE", "CNC", "CNC", "CNC", "CNC",
            "CNC", "CNC",
        ],
        "VALOR": [
            400.0, 100.0, 50.0, 30.0, 5000.0, 100.0, 90.0, 10.0, 999.0,
            123.0,
        ],
    })


@pytest.fixture
def metas_tres_lojas():
    return pd.DataFrame({
        "LOJA": ["A", "B", "C", "D"],
        "MIX": [1000.0, 1000.0, 0.0, 2000.0],
        "CNC": [800.0, 800.0, 0.0, 1000.0],
        "FGTS": [200.0, 200.0, 0.0, 500.0],
        "SAQUE": [0.0, 0.0, 0.0, 0.0],
    })


@pytest.fixture
def categorias_tres_grupos():
    return pd.DataFrame({
        "grupo_dashboard": ["CNC", "PACK", "SAQUE", None],
        "grupo_meta": ["CNC", "FGTS", "SAQUE", "OUTRO"],
    })


@pytest.mark.unit
class TestCalcularPrioridadesLoja:
    """Contrato de saida, fixado antes da troca do laco por loja por
    particoes calculadas uma vez (progress 2026-12-02)."""

    def test_saida_completa(
        self, df_tres_lojas, metas_tres_lojas, categorias_tres_grupos
    ):
        sup = pd.DataFrame({"SUPERVISOR": ["SUPERVISOR HUGO"]})
        r = calcular_prioridades_loja(
            df_tres_lojas, metas_tres_lojas, top_n=50, df_sup=sup,
            categorias=categorias_tres_grupos,
        )
        # B bateu a meta e C nao tem meta: ficam de fora. D (54,95%)
        # vem antes de A (58%) porque o score e 100 - %.
        assert [p["loja"] for p in r] == ["D", "A"]
        d, a = r
        assert d["regiao"] == "R2"
        assert d["valor"] == pytest.approx(1099.0)
        assert d["meta"] == pytest.approx(2000.0)
        assert d["perc_ating"] == pytest.approx(54.95)
        assert d["score"] == pytest.approx(45.05)
        # Supervisor excluido: sobram Fabio e Gil, media 50, Gil abaixo.
        assert d["consultores_baixa_perf"] == [
            {"consultor": "Gil", "perc_media": 20.0}
        ]
        # PACK sem venda em D entra com 0%; SAQUE tem meta 0 e sai.
        assert d["produtos_baixa_perf"] == [
            {"produto": "PACK", "perc": 0.0},
            {"produto": "CNC", "perc": 109.9},
        ]
        assert a["valor"] == pytest.approx(580.0)
        assert a["perc_ating"] == pytest.approx(58.0)
        # Ana 400, Bia 150, Caio 30: media 193,33; Caio e Bia abaixo,
        # do pior para o melhor.
        assert a["consultores_baixa_perf"] == [
            {"consultor": "Caio", "perc_media": 15.5},
            {"consultor": "Bia", "perc_media": 77.6},
        ]
        assert a["produtos_baixa_perf"] == [
            {"produto": "PACK", "perc": 50.0},
            {"produto": "CNC", "perc": 56.2},
        ]

    def test_top_n_corta_depois_de_ordenar(
        self, df_tres_lojas, metas_tres_lojas, categorias_tres_grupos
    ):
        r = calcular_prioridades_loja(
            df_tres_lojas, metas_tres_lojas, top_n=1,
            categorias=categorias_tres_grupos,
        )
        assert [p["loja"] for p in r] == ["D"]

    def test_sem_categorias_nao_lista_produtos(
        self, df_tres_lojas, metas_tres_lojas
    ):
        r = calcular_prioridades_loja(df_tres_lojas, metas_tres_lojas)
        assert all(p["produtos_baixa_perf"] == [] for p in r)

    def test_loja_com_um_consultor_nao_lista_consultores(
        self, df_tres_lojas, metas_tres_lojas
    ):
        sup = pd.DataFrame({"SUPERVISOR": ["Fabio", "Gil"]})
        r = calcular_prioridades_loja(
            df_tres_lojas, metas_tres_lojas, df_sup=sup
        )
        d = next(p for p in r if p["loja"] == "D")
        assert d["consultores_baixa_perf"] == []

    def test_supervisor_de_outra_loja_sai_em_todas(self, metas_tres_lojas):
        # A exclusao e pela lista global de supervisores, nao pela loja
        # do cadastro: quem supervisiona B e vende em A sai de A.
        df = pd.DataFrame({
            "LOJA": ["A", "A", "A"],
            "CONSULTOR": ["Ana", "Bia", "ZECA"],
            "VALOR": [100.0, 50.0, 1.0],
        })
        sup = pd.DataFrame({"SUPERVISOR": ["Zeca"], "LOJA": ["B"]})
        r = calcular_prioridades_loja(df, metas_tres_lojas, df_sup=sup)
        assert r[0]["consultores_baixa_perf"] == [
            {"consultor": "Bia", "perc_media": 66.7}
        ]

    def test_df_vazio_ou_sem_loja(self, metas_tres_lojas):
        assert calcular_prioridades_loja(pd.DataFrame(), metas_tres_lojas) == []
        assert calcular_prioridades_loja(
            pd.DataFrame({"VALOR": [1.0]}), metas_tres_lojas
        ) == []


@pytest.mark.unit
class TestRenderCalculaSoOQueExibe:
    """O bloco roda em todo rerun, em qualquer aba: calcular regioes ou
    lojas que o perfil nao exibe e custo puro (progress 2026-11-27c)."""

    @pytest.fixture
    def chamadas(self, monkeypatch):
        import src.dashboard.ui.prioridades_acao as mod

        feitas = []
        for nome in ("calcular_prioridades_regiao", "calcular_prioridades_loja"):
            def espiao(*a, _nome=nome, **k):
                feitas.append(_nome)
                return []
            monkeypatch.setattr(mod, nome, espiao)
        return feitas

    @pytest.mark.parametrize(
        "perfil, esperadas",
        [
            ("admin", ["calcular_prioridades_regiao", "calcular_prioridades_loja"]),
            ("gestor", ["calcular_prioridades_regiao", "calcular_prioridades_loja"]),
            ("gerente_comercial", ["calcular_prioridades_loja"]),
            ("supervisor", []),
            ("consultor", []),
        ],
    )
    def test_so_o_que_o_perfil_exibe(
        self, chamadas, df_tres_lojas, metas_tres_lojas, perfil, esperadas
    ):
        from src.dashboard.ui.prioridades_acao import render_prioridades_acao

        kpis = {"total_vendas": 0.0, "meta_prata": 0.0, "du_total": 20,
                "du_decorridos": 10, "du_restantes": 10}
        render_prioridades_acao(
            metas_produto=[], df=df_tres_lojas,
            df_metas_produto=metas_tres_lojas, kpis=kpis, perfil=perfil,
            df_sup=pd.DataFrame(), du_decorridos=10,
            df_analise=pd.DataFrame(),
        )
        assert chamadas == esperadas
