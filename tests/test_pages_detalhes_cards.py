"""
Páginas de detalhe dos cards (``pages/detalhes_cards.py``) x Margem
Complementar (decisão de 10/12/2026).

``render_drilldown_card`` recebe os frames COM a MC (é com eles que os
KPIs do card calculam a parte excluída para a nota "Não inclui Margem
Complementar"), mas os quadros das páginas Em Análise e Cancelados — cards
por dimensão, pivots por produto/banco, Reaproveitamento e a digitação
detalhada (Último Dia e Últimos 7 Dias) — são SEM MC.

Sem rede: ``carregar_digitacao_diaria_detalhe`` é trocado por um fake no
módulo da página (``AppTest.from_function`` roda no mesmo processo).
"""
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.dashboard.pages import detalhes_cards

MC = "MARGEM COMPLEMENTAR"
ADMIN = {"nome": "Adm", "perfil": "admin", "escopo": []}


def _pipeline(linhas, classificacao=False) -> pd.DataFrame:
    """linhas: (num, regiao, subtipo, valor[, classificacao])."""
    n = len(linhas)
    df = pd.DataFrame({
        "CONTRATO_ID": list(range(n)),
        "NUM_PROPOSTA": [ln[0] for ln in linhas],
        "DATA_CADASTRO": pd.to_datetime(["2026-12-04"] * n),
        "LOJA": [f"LOJA {ln[1]}" for ln in linhas],
        "REGIAO": [ln[1] for ln in linhas],
        "REGIAO_ATUAL": [ln[1] for ln in linhas],
        "CONSULTOR": ["ANA"] * n,
        "grupo_dashboard": ["CONSIGNADO"] * n,
        "categoria_codigo": ["CONSIG_BMG"] * n,
        "TIPO_PRODUTO": ["CONSIGNADO BMG"] * n,
        "SUBTIPO": [ln[2] for ln in linhas],
        "VALOR": [float(ln[3]) for ln in linhas],
        "BANCO": ["BMG"] * n,
    })
    if classificacao:
        df["CLASSIFICACAO"] = [ln[4] for ln in linhas]
    return df


ANALISE = _pipeline([
    ("AN-1", "SUL", "NOVO", 100),
    ("AN-2", "NORTE", "REFIN", 200),
    ("AN-MC", "SUL", MC, 7000),
])
CANCELADOS = _pipeline(
    [
        ("CA-1", "SUL", "NOVO", 300, "liquido"),
        ("CA-MC", "SUL", MC, 9000, "liquido"),
        ("CA-MCR", "SUL", MC, 8000, "redigitada"),
    ],
    classificacao=True,
)
PAGOS = _pipeline([("PG-1", "SUL", "NOVO", 1000)]).rename(
    columns={"DATA_CADASTRO": "DATA"}
)


def _digitacao(linhas) -> pd.DataFrame:
    """Frame do loader da digitacao detalhada: (dia, regiao, eh_mc, valor)."""
    return pd.DataFrame({
        "DATA_CADASTRO": pd.to_datetime([ln[0] for ln in linhas]),
        "REGIAO": [ln[1] for ln in linhas],
        "REGIAO_ATUAL": [ln[1] for ln in linhas],
        "LOJA": [f"LOJA {ln[1]}" for ln in linhas],
        "grupo_dashboard": ["CONSIGNADO"] * len(linhas),
        "categoria_codigo": ["CONSIG_BMG"] * len(linhas),
        "TIPO_PRODUTO": [None] * len(linhas),
        "eh_margem_complementar": [ln[2] for ln in linhas],
        "VALOR": [float(ln[3]) for ln in linhas],
        "qtd_digitada": [1] * len(linhas),
    })


# 08/12: 500 nao-MC. 09/12: 400 nao-MC + 6000 MC. 10/12: so MC (fica fora:
# o "ultimo dia" sem MC e 09/12).
DIGITACAO = _digitacao([
    ("2026-12-08", "SUL", False, 500),
    ("2026-12-09", "SUL", False, 400),
    ("2026-12-09", "SUL", True, 6000),
    ("2026-12-10", "NORTE", True, 4000),
])


def _script(card_page, df, df_analise, df_cancelados):
    import streamlit as st  # noqa: F401  (necessario no script isolado)

    from src.dashboard.pages import detalhes_cards

    detalhes_cards.render_drilldown_card(
        card_page,
        df=df,
        df_analise=df_analise,
        df_cancelados=df_cancelados,
        df_sup=None,
        du_decorridos=5,
        du_total=20,
        mes=12,
        ano=2026,
        perfil="admin",
    )


@pytest.fixture
def rodar(monkeypatch):
    def _rodar(card_page, digitacao=DIGITACAO):
        monkeypatch.setattr(
            detalhes_cards,
            "carregar_digitacao_diaria_detalhe",
            lambda mes, ano: digitacao.copy(),
        )
        at = AppTest.from_function(
            _script,
            kwargs={
                "card_page": card_page,
                "df": PAGOS,
                "df_analise": ANALISE,
                "df_cancelados": CANCELADOS,
            },
            default_timeout=30,
        )
        at.session_state["usuario_logado"] = ADMIN
        at.run()
        assert not at.exception, [e.message for e in at.exception]
        return at

    return _rodar


def _tabelas(at):
    return [d.value for d in at.dataframe]


def _html(at) -> str:
    return "\n".join(m.value for m in at.markdown)


def _varrer(no):
    filhos = getattr(no, "children", None)
    if not filhos:
        return
    for c in filhos.values():
        yield c
        yield from _varrer(c)


def _protos(at) -> str:
    """Protos de tudo que foi renderizado (inclui o rotulo dos divisores
    ``sac``, que ficam dentro de colunas)."""
    return "\n".join(str(getattr(el, "proto", "")) for el in _varrer(at.main))


def _total(pivot: pd.DataFrame, coluna: str = "Total") -> float:
    linha = pivot[pivot.iloc[:, 0] == "Total"]
    return float(linha[coluna].iloc[0])


@pytest.mark.unit
class TestDetalheEmAnaliseSemMc:
    def test_nota_nao_inclui_com_a_mc_excluida(self, rodar):
        at = rodar("em_analise")
        notas = [c.value for c in at.caption if "Não inclui" in c.value]
        assert len(notas) == 1
        assert notas[0].startswith(
            "Não inclui Margem Complementar (1 · R&#36; 7,0K)."
        )

    def test_quadros_e_pivots_sem_mc(self, rodar):
        at = rodar("em_analise")
        tabelas = _tabelas(at)
        assert all(
            "MARGEM COMPL." not in t.columns for t in tabelas
        )
        # Cards por regiao: SUL so com a AN-1 (100), sem os 7.000 da MC.
        html = _html(at)
        assert "7.000" not in html and "7,0K" not in html
        # Analise por Produto e por Banco: total = 300 (sem MC).
        pivots_analise = [
            t for t in tabelas
            if "REGIAO" in t.columns and "BMG" in t.columns
        ]
        assert pivots_analise
        assert _total(pivots_analise[0]) == pytest.approx(300.0)

    def test_digitacao_ultimo_dia_e_7_dias_sem_mc(self, rodar):
        at = rodar("em_analise")
        # O 10/12 so tinha MC: o ultimo dia sem MC e 09/12.
        protos = _protos(at)
        assert "Digitação do Último Dia — 09/12/2026" in protos
        assert "10/12/2026" not in protos
        serie = next(
            t for t in _tabelas(at) if "valor_digitado" in t.columns
        )
        assert list(serie["data_cadastro"]) == ["09/12/2026", "08/12/2026"]
        assert list(serie["valor_digitado"]) == [400.0, 500.0]
        ultimo = next(
            t for t in _tabelas(at)
            if "REGIAO" in t.columns and "CONSIGNADO" in t.columns
        )
        assert _total(ultimo) == pytest.approx(400.0)


@pytest.mark.unit
class TestDetalheCanceladosSemMc:
    def test_nota_com_mc_liquida(self, rodar):
        at = rodar("cancelados")
        notas = [c.value for c in at.caption if "Não inclui" in c.value]
        assert len(notas) == 1
        # So a MC LIQUIDA (9.000); a redigitada (8.000) nao entra.
        assert notas[0].startswith(
            "Não inclui Margem Complementar (1 · R&#36; 9,0K)."
        )

    def test_quadros_sem_mc(self, rodar):
        at = rodar("cancelados")
        tabelas = _tabelas(at)
        assert all("MARGEM COMPL." not in t.columns for t in tabelas)
        pivot_banco = next(
            t for t in tabelas if "REGIAO" in t.columns and "BMG" in t.columns
        )
        assert _total(pivot_banco) == pytest.approx(300.0)
        # Reaproveitamento: a redigitada MC nao aparece.
        reap = next(t for t in tabelas if "Categoria" in t.columns)
        assert float(reap["Valor"].sum()) < 8000
        html = _html(at)
        assert "9.000" not in html and "9,0K" not in html
