"""
Testes da duplicidade entre consultores/lojas e da fila de averbacao —
Margem Complementar (``src/dashboard/kpis/margem_complementar.py``).

Cobre ``totais_duplicidade``, ``quebra_duplicidade`` e
``lista_propostas_temporada`` (migration 161). Regras em
``docs/agents/business-rules.md`` § "Duplicidade entre consultores/lojas e
fila de averbacao".

Foco nos mecanismos: clientes distintos (nao propostas) em ``clientes_dup``
e ``clientes_disputa``; posicao da fila exibida so para proposta VIVA em
disputa com a temporada ABERTA (Decisao A, ``FILA_SO_EM_DISPUTA``);
temporada fechada sem disputa/posicao (``None``/``NA``, nunca 0) mas com
duplicidade; "viva" pelo ``STATUS_FINAL`` (o ABERTO cancelado no
fechamento sai da fila); privacidade (nunca ``CHAVE_CLIENTE``/``ID``/
``CONTRATO_ID`` em retorno de tela); recorte por RLS (a flag do banco
segue True mesmo com a outra digitacao fora do frame); e "falhar alto".
"""
from datetime import date

import pandas as pd
import pytest

from src.dashboard.kpis import margem_complementar as mc
from src.dashboard.kpis.margem_complementar import (
    COL_STATUS_FINAL,
    COLS_LISTA_PROPOSTAS,
    COLS_QUEBRA_DUPLICIDADE,
    NAO_IDENTIFICADO,
    aplicar_fechamento_temporada,
    lista_propostas_temporada,
    quebra_duplicidade,
    quebra_temporada,
    totais_duplicidade,
)
from tests.conftest import MC_Y_ATUAL as Y_ATUAL
from tests.conftest import fechar_mc as _fechar
from tests.conftest import linhas_mc as _linhas

# Temporada 2026/27 fechada na data de observacao.
HOJE_FECHADA = date(2027, 5, 1)

CHAVES_TOTAIS = [
    "clientes_dup",
    "propostas_dup",
    "valor_propostas_dup",
    "clientes_disputa",
    "abertas_disputa",
    "valor_abertas_disputa",
]
COLS_161 = ["DUPLICIDADE_CLIENTE", "DISPUTA_ATIVA", "POSICAO_FILA",
            "CHAVE_CLIENTE"]

# Valores "secretos": nunca podem aparecer em retorno destinado a tela.
CHAVE_SECRETA = 987654
ID_SECRETO = "id-secreto"
CONTRATO_SECRETO = 424200


# ── Helpers ────────────────────────────────────────────────────────────

def _r(cli, cons="C1", loja="L1", status="ABERTO", dup=False, disp=False,
       pos="auto", cad="2026-11-15", valor=100.0, num=None):
    """Uma proposta (dict). ``pos="auto"``: 1 se viva, NA se CANCELADO."""
    if pos == "auto":
        pos = None if status == "CANCELADO" else 1
    return {"cli": cli, "cons": cons, "loja": loja, "status": status,
            "dup": dup, "disp": disp, "pos": pos, "cad": cad,
            "valor": valor, "num": num}


def _pre(rows):
    """Frame no contrato do loader (19 colunas), PRE-fechamento."""
    n = len(rows)
    df = _linhas(n)
    df["ID"] = [f"{ID_SECRETO}-{i}" for i in range(n)]
    df["CONTRATO_ID"] = [CONTRATO_SECRETO + i for i in range(n)]
    df["NUM_PROPOSTA"] = [r["num"] or f"p{i:05d}" for i, r in enumerate(rows)]
    df["DATA_CADASTRO"] = pd.to_datetime([r["cad"] for r in rows])
    df["LOJA"] = [r["loja"] for r in rows]
    df["CONSULTOR"] = [r["cons"] for r in rows]
    df["VALOR"] = [r["valor"] for r in rows]
    df["STATUS_MC"] = [r["status"] for r in rows]
    df["DUPLICIDADE_CLIENTE"] = pd.Series([r["dup"] for r in rows], dtype=bool)
    df["DISPUTA_ATIVA"] = pd.Series([r["disp"] for r in rows], dtype=bool)
    df["POSICAO_FILA"] = pd.array([r["pos"] for r in rows], dtype="Int64")
    df["CHAVE_CLIENTE"] = pd.array([r["cli"] for r in rows], dtype="Int64")
    return df


def _aberta(rows):
    """Temporada em curso (07/12/2026): ABERTO continua ABERTO."""
    return _fechar(_pre(rows))


def _fechada(rows):
    """Temporada fechada: ABERTO vira CANCELADO em STATUS_FINAL."""
    return aplicar_fechamento_temporada(_pre(rows), Y_ATUAL, HOJE_FECHADA)


def _referencia_rows():
    """Retrato 07/12/2026 sintetico: 1.421 propostas, 413 canceladas,
    57 propostas de 22 clientes em duplicidade e 20 ABERTAS de 10 clientes
    em disputa ativa.

    - 10 clientes em disputa: 2 ABERTAS cada (consultores distintos, pos 1
      e 2, R$ 200) -> 20 propostas.
    - 12 clientes duplicados sem disputa (1 viva + canceladas de outros
      consultores): 11 clientes x 3 propostas + 1 x 4 = 37 propostas, 25
      canceladas.
    - Demais (sem duplicidade): 976 ABERTAS + 388 canceladas = 1.364.
    """
    rows = []
    for i in range(10):
        cli = 1000 + i
        for k, pos in enumerate((1, 2)):
            rows.append(_r(
                cli, cons=f"C{(i + k) % 5 + 1}", loja=f"L{(i + k) % 3 + 1}",
                dup=True, disp=True, pos=pos, valor=200.0,
                cad="2026-11-15" if k == 0 else "2026-12-03",
            ))
    for i in range(12):
        cli = 1100 + i
        rows.append(_r(cli, cons="C1", dup=True, disp=False, pos=1))
        for k in range(3 if i == 0 else 2):
            rows.append(_r(
                cli, cons=f"C{k + 2}", status="CANCELADO", dup=True,
                disp=False,
            ))
    for i in range(976):
        rows.append(_r(
            2000 + i, cons=f"C{i % 5 + 1}", loja=f"L{i % 3 + 1}",
            cad="2026-11-15" if i % 4 else "2026-12-03",
        ))
    for i in range(388):
        rows.append(_r(
            3000 + i, cons=f"C{i % 5 + 1}", loja=f"L{i % 3 + 1}",
            status="CANCELADO",
        ))
    return rows


def _referencia():
    return _aberta(_referencia_rows())


def _cenario_regra_a():
    """Cenario pequeno para a Decisao A (temporada aberta).

    num  | situacao
    -----|-------------------------------------------------------------
    d1   | cliente 1, C1, ABERTO, disputa (pos 1)
    d2   | cliente 1, C2, ABERTO, disputa (pos 2)
    u1   | cliente 2, C1, ABERTO, duplicado sem disputa (pos 1)
    u2   | cliente 2, C2, CANCELADO, duplicado (pos NA)
    s1   | cliente 3, C3, ABERTO, sem duplicidade (pos 1)
    pg   | cliente 4, C1, PAGO, sem duplicidade (pos 1)
    m1   | cliente 5, C1, ABERTO, multi-beneficio mesmo consultor (pos 1)
    m2   | cliente 5, C1, ABERTO, multi-beneficio mesmo consultor (pos 2)
    """
    return _aberta([
        _r(1, "C1", "L1", dup=True, disp=True, pos=1, num="d1"),
        _r(1, "C2", "L2", dup=True, disp=True, pos=2, num="d2"),
        _r(2, "C1", "L1", dup=True, pos=1, num="u1"),
        _r(2, "C2", "L2", status="CANCELADO", dup=True, num="u2"),
        _r(3, "C3", "L1", pos=1, num="s1"),
        _r(4, "C1", "L1", status="PAGO", pos=1, num="pg"),
        _r(5, "C1", "L1", pos=1, num="m1"),
        _r(5, "C1", "L1", pos=2, num="m2"),
    ])


def _por_num(lista):
    return lista.set_index("NUM_PROPOSTA")


# ── Constantes ─────────────────────────────────────────────────────────

@pytest.mark.unit
class TestConstantes:
    def test_decisao_a_vigente(self):
        assert mc.FILA_SO_EM_DISPUTA is True

    def test_colunas_da_lista_sao_as_documentadas(self):
        assert COLS_LISTA_PROPOSTAS == [
            "DATA_CADASTRO", "NUM_PROPOSTA", "LOJA", "CONSULTOR", "VALOR",
            "STATUS_FINAL", "DUPLICIDADE_CLIENTE", "DISPUTA_ATIVA",
            "POSICAO_FILA_EXIBIDA",
        ]

    def test_colunas_da_quebra(self):
        assert COLS_QUEBRA_DUPLICIDADE == [
            "propostas_dup_qtd", "abertas_disputa_qtd",
        ]


# ── Cenario de referencia ──────────────────────────────────────────────

@pytest.mark.unit
class TestCenarioReferencia:
    def test_o_cenario_tem_as_contagens_do_retrato(self):
        df = _referencia()
        assert len(df) == 1421
        assert (df["STATUS_MC"] == "CANCELADO").sum() == 413
        assert df.loc[df["STATUS_MC"] == "CANCELADO", "POSICAO_FILA"] \
            .isna().all()
        assert (df["STATUS_FINAL"] == "ABERTO").sum() == 1008
        assert df.loc[df["DUPLICIDADE_CLIENTE"], "CHAVE_CLIENTE"] \
            .nunique() == 22
        assert df["DUPLICIDADE_CLIENTE"].sum() == 57

    def test_totais_22_57_10_20(self):
        t = totais_duplicidade(_referencia(), fechada=False)
        assert t["clientes_dup"] == 22
        assert t["propostas_dup"] == 57
        assert t["clientes_disputa"] == 10
        assert t["abertas_disputa"] == 20

    def test_totais_valores(self):
        # 20 em disputa x R$ 200 + 37 x R$ 100.
        t = totais_duplicidade(_referencia(), fechada=False)
        assert t["valor_propostas_dup"] == pytest.approx(7700.0)
        assert t["valor_abertas_disputa"] == pytest.approx(4000.0)

    def test_totais_tem_exatamente_as_chaves_documentadas(self):
        t = totais_duplicidade(_referencia(), fechada=False)
        assert sorted(t) == sorted(CHAVES_TOTAIS)

    def test_totais_tipos(self):
        t = totais_duplicidade(_referencia(), fechada=False)
        for k in ("clientes_dup", "propostas_dup", "clientes_disputa",
                  "abertas_disputa"):
            assert type(t[k]) is int, k
        for k in ("valor_propostas_dup", "valor_abertas_disputa"):
            assert type(t[k]) is float, k

    def test_posicao_exibida_exatamente_nas_vivas_em_disputa(self):
        df = _referencia()
        lista = lista_propostas_temporada(df, fechada=False)
        exibe = lista["POSICAO_FILA_EXIBIDA"].notna()
        assert exibe.sum() == 20
        assert (lista.loc[exibe, "DISPUTA_ATIVA"] == True).all()  # noqa: E712
        assert (lista.loc[exibe, COL_STATUS_FINAL] != "CANCELADO").all()
        assert set(lista.loc[exibe, "POSICAO_FILA_EXIBIDA"]) == {1, 2}

    def test_lista_contagens(self):
        lista = lista_propostas_temporada(_referencia(), fechada=False)
        assert len(lista) == 1421
        assert lista["DUPLICIDADE_CLIENTE"].sum() == 57
        assert lista["DISPUTA_ATIVA"].sum() == 20

    def test_quebra_por_consultor_fecha_com_os_totais(self):
        df = _referencia()
        q = quebra_duplicidade(df, ["CONSULTOR"], fechada=False)
        t = totais_duplicidade(df, fechada=False)
        # propostas e abertas sao aditivas entre grupos (clientes nao sao).
        assert q["propostas_dup_qtd"].sum() == t["propostas_dup"] == 57
        assert q["abertas_disputa_qtd"].sum() == t["abertas_disputa"] == 20

    def test_quebra_por_loja_fecha_com_os_totais(self):
        df = _referencia()
        q = quebra_duplicidade(df, ["LOJA"], fechada=False)
        assert q["propostas_dup_qtd"].sum() == 57
        assert q["abertas_disputa_qtd"].sum() == 20


# ── totais_duplicidade ─────────────────────────────────────────────────

@pytest.mark.unit
class TestTotaisDuplicidade:
    def test_clientes_distintos_e_nao_propostas(self):
        # 1 cliente com 3 propostas de 3 consultores: 1 cliente, 3 propostas.
        df = _aberta([
            _r(1, "C1", dup=True, disp=True, pos=1),
            _r(1, "C2", dup=True, disp=True, pos=2),
            _r(1, "C3", dup=True, disp=True, pos=3),
        ])
        t = totais_duplicidade(df, fechada=False)
        assert t["clientes_dup"] == 1
        assert t["propostas_dup"] == 3
        assert t["clientes_disputa"] == 1
        assert t["abertas_disputa"] == 3

    def test_duplicidade_conta_todas_inclusive_canceladas(self):
        df = _aberta([
            _r(1, "C1", dup=True, pos=1),
            _r(1, "C2", status="CANCELADO", dup=True),
            _r(2, "C1"),
        ])
        t = totais_duplicidade(df, fechada=False)
        assert t["propostas_dup"] == 2
        assert t["valor_propostas_dup"] == pytest.approx(200.0)

    def test_disputa_so_conta_abertas(self):
        # PAGO e CANCELADO do cliente em disputa nao entram em abertas.
        df = _aberta([
            _r(1, "C1", dup=True, disp=True, pos=1),
            _r(1, "C2", status="PAGO", dup=True, disp=True, pos=2,
               valor=50.0),
            _r(1, "C3", status="CANCELADO", dup=True, disp=True),
        ])
        t = totais_duplicidade(df, fechada=False)
        assert t["abertas_disputa"] == 1
        assert t["valor_abertas_disputa"] == pytest.approx(100.0)
        assert t["clientes_disputa"] == 1
        assert t["propostas_dup"] == 3
        assert t["valor_propostas_dup"] == pytest.approx(250.0)

    def test_clientes_disputa_conta_so_clientes_das_abertas(self):
        # Cliente 2 esta em disputa so pela PAGA: nao tem aberta.
        df = _aberta([
            _r(1, "C1", dup=True, disp=True, pos=1),
            _r(2, "C1", status="PAGO", dup=True, disp=True, pos=1),
        ])
        t = totais_duplicidade(df, fechada=False)
        assert t["clientes_dup"] == 2
        assert t["clientes_disputa"] == 1

    def test_sem_duplicidade_zera_sem_none(self):
        t = totais_duplicidade(_aberta([_r(1), _r(2)]), fechada=False)
        assert t == {
            "clientes_dup": 0, "propostas_dup": 0, "valor_propostas_dup": 0.0,
            "clientes_disputa": 0, "abertas_disputa": 0,
            "valor_abertas_disputa": 0.0,
        }

    def test_valor_nulo_vira_zero(self):
        df = _pre([_r(1, "C1", dup=True, disp=True, pos=1, valor=None),
                   _r(1, "C2", dup=True, disp=True, pos=2, valor=30.0)])
        t = totais_duplicidade(_fechar(df), fechada=False)
        assert t["valor_propostas_dup"] == pytest.approx(30.0)


# ── Regra A (Decisao A) ────────────────────────────────────────────────

@pytest.mark.unit
class TestRegraAFilaSoEmDisputa:
    def test_posicao_so_para_viva_em_disputa(self):
        lista = _por_num(lista_propostas_temporada(
            _cenario_regra_a(), fechada=False
        ))
        assert lista.loc["d1", "POSICAO_FILA_EXIBIDA"] == 1
        assert lista.loc["d2", "POSICAO_FILA_EXIBIDA"] == 2
        for num in ("u1", "u2", "s1", "pg", "m1", "m2"):
            assert pd.isna(lista.loc[num, "POSICAO_FILA_EXIBIDA"]), num

    def test_duplicada_sem_disputa_nao_exibe_posicao(self):
        # u1: viva, duplicada, mas a outra digitacao esta cancelada.
        lista = _por_num(lista_propostas_temporada(
            _cenario_regra_a(), fechada=False
        ))
        assert lista.loc["u1", "DUPLICIDADE_CLIENTE"]
        assert not lista.loc["u1", "DISPUTA_ATIVA"]
        assert pd.isna(lista.loc["u1", "POSICAO_FILA_EXIBIDA"])

    def test_constante_false_exibe_toda_viva(self, monkeypatch):
        monkeypatch.setattr(mc, "FILA_SO_EM_DISPUTA", False)
        lista = _por_num(lista_propostas_temporada(
            _cenario_regra_a(), fechada=False
        ))
        assert lista.loc["d1", "POSICAO_FILA_EXIBIDA"] == 1
        assert lista.loc["d2", "POSICAO_FILA_EXIBIDA"] == 2
        assert lista.loc["u1", "POSICAO_FILA_EXIBIDA"] == 1
        assert lista.loc["s1", "POSICAO_FILA_EXIBIDA"] == 1
        assert lista.loc["pg", "POSICAO_FILA_EXIBIDA"] == 1
        assert lista.loc["m1", "POSICAO_FILA_EXIBIDA"] == 1
        assert lista.loc["m2", "POSICAO_FILA_EXIBIDA"] == 2

    def test_constante_false_cancelada_continua_sem_posicao(self, monkeypatch):
        monkeypatch.setattr(mc, "FILA_SO_EM_DISPUTA", False)
        lista = _por_num(lista_propostas_temporada(
            _cenario_regra_a(), fechada=False
        ))
        assert pd.isna(lista.loc["u2", "POSICAO_FILA_EXIBIDA"])

    def test_constante_false_nao_muda_disputa_nem_totais(self, monkeypatch):
        df = _cenario_regra_a()
        antes = totais_duplicidade(df, fechada=False)
        lista_antes = lista_propostas_temporada(df, fechada=False)
        monkeypatch.setattr(mc, "FILA_SO_EM_DISPUTA", False)
        assert totais_duplicidade(df, fechada=False) == antes
        lista_dep = lista_propostas_temporada(df, fechada=False)
        pd.testing.assert_series_equal(
            lista_dep["DISPUTA_ATIVA"], lista_antes["DISPUTA_ATIVA"]
        )

    def test_constante_false_com_temporada_fechada_segue_sem_posicao(
        self, monkeypatch
    ):
        monkeypatch.setattr(mc, "FILA_SO_EM_DISPUTA", False)
        lista = lista_propostas_temporada(
            _fechada([_r(1, "C1", status="PAGO", pos=1)]), fechada=True
        )
        assert lista["POSICAO_FILA_EXIBIDA"].isna().all()


# ── Temporada fechada ──────────────────────────────────────────────────

def _rows_fechada():
    """Cliente 1 em disputa (2 ABERTAS) no banco; cliente 2 duplicado com
    PAGO + CANCELADO; cliente 3 sem duplicidade."""
    return [
        _r(1, "C1", "L1", dup=True, disp=True, pos=1, num="a1"),
        _r(1, "C2", "L2", dup=True, disp=True, pos=2, num="a2"),
        _r(2, "C1", "L1", status="PAGO", dup=True, pos=1, num="pg"),
        _r(2, "C2", "L2", status="CANCELADO", dup=True, num="cx"),
        _r(3, "C3", "L1", num="s1"),
    ]


@pytest.mark.unit
class TestTemporadaFechada:
    def test_totais_chaves_de_disputa_none_nunca_zero(self):
        t = totais_duplicidade(_fechada(_rows_fechada()), fechada=True)
        assert t["clientes_disputa"] is None
        assert t["abertas_disputa"] is None
        assert t["valor_abertas_disputa"] is None

    def test_totais_duplicidade_mantida(self):
        t = totais_duplicidade(_fechada(_rows_fechada()), fechada=True)
        # Historico: clientes 1 e 2, todas as 4 propostas dup, canceladas
        # (e as abertas cancel. no fechamento) inclusive.
        assert t["clientes_dup"] == 2
        assert t["propostas_dup"] == 4
        assert t["valor_propostas_dup"] == pytest.approx(400.0)

    def test_quebra_abertas_disputa_toda_na_e_duplicidade_mantida(self):
        q = quebra_duplicidade(
            _fechada(_rows_fechada()), ["CONSULTOR"], fechada=True
        )
        assert q["abertas_disputa_qtd"].isna().all()
        assert str(q["abertas_disputa_qtd"].dtype) == "Int64"
        por = q.set_index("CONSULTOR")["propostas_dup_qtd"]
        assert por.to_dict() == {"C1": 2, "C2": 2, "C3": 0}

    def test_lista_disputa_e_posicao_toda_na_duplicidade_mantida(self):
        lista = lista_propostas_temporada(
            _fechada(_rows_fechada()), fechada=True
        )
        assert lista["DISPUTA_ATIVA"].isna().all()
        assert str(lista["DISPUTA_ATIVA"].dtype) == "boolean"
        assert lista["POSICAO_FILA_EXIBIDA"].isna().all()
        assert lista["DUPLICIDADE_CLIENTE"].sum() == 4

    def test_pago_nao_tem_posicao_com_temporada_fechada(self):
        # Viva (PAGO) e duplicada: ainda assim, sem fila apos o fechamento.
        lista = _por_num(lista_propostas_temporada(
            _fechada(_rows_fechada()), fechada=True
        ))
        assert lista.loc["pg", COL_STATUS_FINAL] == "PAGO"
        assert pd.isna(lista.loc["pg", "POSICAO_FILA_EXIBIDA"])

    def test_ordenacao_ignora_disputa_do_banco_quando_fechada(self):
        # r_disp: disputa no banco (ABERTO cancelado no fechamento), mais
        # antiga; r_dup: duplicada, mais nova; r_sem: sem duplicidade.
        df = _fechada([
            _r(1, "C1", dup=True, disp=True, pos=1, cad="2026-11-10",
               num="r_disp"),
            _r(1, "C2", dup=True, disp=True, pos=2, cad="2026-11-11",
               num="r_disp2"),
            _r(2, "C1", status="PAGO", dup=True, pos=1, cad="2026-11-20",
               num="r_dup"),
            _r(3, "C1", cad="2026-12-05", num="r_sem"),
            # PAGO viva com disputa no banco, a mais antiga: sem fila
            # (temporada fechada) nao pode subir para o topo.
            _r(4, "C1", status="PAGO", dup=True, disp=True, pos=1,
               cad="2026-11-05", num="r_pg_disp"),
            _r(4, "C2", status="PAGO", dup=True, disp=True, pos=2,
               cad="2026-11-06", num="r_pg_disp2"),
        ])
        lista = lista_propostas_temporada(df, fechada=True)
        # duplicidade primeiro (data desc entre elas), depois o resto.
        assert list(lista["NUM_PROPOSTA"]) == [
            "r_dup", "r_disp2", "r_disp", "r_pg_disp2", "r_pg_disp",
            "r_sem",
        ]

    def test_aberto_cancelado_no_fechamento_sai_da_fila(self):
        rows = [
            _r(1, "C1", dup=True, disp=True, pos=1, num="a1"),
            _r(1, "C2", dup=True, disp=True, pos=2, num="a2"),
        ]
        aberta = _por_num(lista_propostas_temporada(
            _aberta(rows), fechada=False
        ))
        fechada = _por_num(lista_propostas_temporada(
            _fechada(rows), fechada=True
        ))
        assert aberta["POSICAO_FILA_EXIBIDA"].notna().all()
        assert aberta["DISPUTA_ATIVA"].all()
        assert (fechada[COL_STATUS_FINAL] == "CANCELADO").all()
        assert fechada["POSICAO_FILA_EXIBIDA"].isna().all()
        assert fechada["DISPUTA_ATIVA"].isna().all()

    def test_aberto_cancelado_no_fechamento_com_status_final_na_lista(self):
        lista = lista_propostas_temporada(
            _fechada([_r(1, "C1", pos=1, num="x")]), fechada=True
        )
        assert list(lista[COL_STATUS_FINAL]) == ["CANCELADO"]

    def test_totais_aberta_vs_fechada_mesmo_frame_de_banco(self):
        rows = _rows_fechada()
        aberta = totais_duplicidade(_aberta(rows), fechada=False)
        fechada = totais_duplicidade(_fechada(rows), fechada=True)
        assert aberta["abertas_disputa"] == 2
        assert fechada["abertas_disputa"] is None
        assert aberta["clientes_dup"] == fechada["clientes_dup"] == 2


# ── quebra_duplicidade ─────────────────────────────────────────────────

def _rows_quebra():
    return [
        _r(1, "C1", "L1", dup=True, disp=True, pos=1),
        _r(1, "C2", "L2", dup=True, disp=True, pos=2),
        _r(2, "C1", "L1", dup=True, pos=1),
        _r(2, "C3", "L2", status="CANCELADO", dup=True),
        _r(3, "C4", "L3"),
        _r(4, "C4", None, status="CANCELADO"),
        _r(5, "C5", None, dup=True, disp=True, pos=1),
        _r(5, "C6", "L1", dup=True, disp=True, pos=2),
    ]


@pytest.mark.unit
class TestQuebraDuplicidade:
    def test_colunas_niveis_mais_metricas(self):
        q = quebra_duplicidade(_aberta(_rows_quebra()), ["LOJA"], False)
        assert list(q.columns) == ["LOJA", *COLS_QUEBRA_DUPLICIDADE]

    def test_dois_niveis_colunas(self):
        q = quebra_duplicidade(
            _aberta(_rows_quebra()), ["LOJA", "CONSULTOR"], False
        )
        assert list(q.columns) == [
            "LOJA", "CONSULTOR", *COLS_QUEBRA_DUPLICIDADE,
        ]

    def test_nulo_vira_nao_identificado(self):
        q = quebra_duplicidade(_aberta(_rows_quebra()), ["LOJA"], False)
        assert NAO_IDENTIFICADO in set(q["LOJA"])
        assert q["LOJA"].notna().all()
        por = q.set_index("LOJA")
        # C5 (sem loja) esta em disputa; a cancelada C4 sem loja, nao.
        assert por.loc[NAO_IDENTIFICADO, "propostas_dup_qtd"] == 1
        assert por.loc[NAO_IDENTIFICADO, "abertas_disputa_qtd"] == 1

    def test_merge_com_quebra_temporada_nao_perde_nem_duplica(self):
        df = _aberta(_rows_quebra())
        for niveis in (["LOJA"], ["CONSULTOR"], ["LOJA", "CONSULTOR"]):
            base = quebra_temporada(df, niveis)
            dup = quebra_duplicidade(df, niveis, fechada=False)
            assert len(dup) == len(base), niveis
            assert not dup.duplicated(niveis).any(), niveis
            junto = base.merge(dup, on=niveis, how="outer", validate="1:1",
                               indicator=True)
            assert (junto["_merge"] == "both").all(), niveis
            assert len(junto) == len(base), niveis

    def test_soma_por_grupo_igual_aos_totais(self):
        df = _aberta(_rows_quebra())
        t = totais_duplicidade(df, fechada=False)
        for niveis in (["LOJA"], ["CONSULTOR"], ["LOJA", "CONSULTOR"]):
            q = quebra_duplicidade(df, niveis, fechada=False)
            assert q["propostas_dup_qtd"].sum() == t["propostas_dup"], niveis
            assert q["abertas_disputa_qtd"].sum() == t["abertas_disputa"], \
                niveis

    def test_grupos_com_zero_estao_presentes(self):
        q = quebra_duplicidade(
            _aberta(_rows_quebra()), ["CONSULTOR"], False
        ).set_index("CONSULTOR")
        assert q.loc["C4", "propostas_dup_qtd"] == 0
        assert q.loc["C4", "abertas_disputa_qtd"] == 0
        assert set(q.index) == {"C1", "C2", "C3", "C4", "C5", "C6"}

    def test_valores_por_consultor(self):
        q = quebra_duplicidade(
            _aberta(_rows_quebra()), ["CONSULTOR"], False
        ).set_index("CONSULTOR")
        assert q["propostas_dup_qtd"].to_dict() == {
            "C1": 2, "C2": 1, "C3": 1, "C4": 0, "C5": 1, "C6": 1,
        }
        assert q["abertas_disputa_qtd"].to_dict() == {
            "C1": 1, "C2": 1, "C3": 0, "C4": 0, "C5": 1, "C6": 1,
        }

    def test_ordem_niveis_asc(self):
        q = quebra_duplicidade(_aberta(_rows_quebra()), ["CONSULTOR"], False)
        assert list(q["CONSULTOR"]) == sorted(q["CONSULTOR"])

    def test_dtypes(self):
        q = quebra_duplicidade(_aberta(_rows_quebra()), ["LOJA"], False)
        assert str(q["propostas_dup_qtd"].dtype) == "int64"
        assert str(q["abertas_disputa_qtd"].dtype) == "Int64"
        assert q["abertas_disputa_qtd"].notna().all()

    def test_cancelada_de_cliente_em_disputa_nao_conta_como_aberta(self):
        # flag do banco por cliente: a cancelada vem com disputa True.
        df = _aberta([
            _r(1, "C1", dup=True, disp=True, pos=1),
            _r(1, "C2", dup=True, disp=True, pos=2),
            _r(1, "C3", status="CANCELADO", dup=True, disp=True),
        ])
        q = quebra_duplicidade(df, ["CONSULTOR"], False).set_index("CONSULTOR")
        assert q.loc["C3", "abertas_disputa_qtd"] == 0
        assert q.loc["C3", "propostas_dup_qtd"] == 1

    @pytest.mark.parametrize("vazio", [None, pd.DataFrame()])
    def test_vazio_e_none_devolvem_colunas(self, vazio):
        q = quebra_duplicidade(vazio, ["LOJA"], fechada=False)
        assert q.empty
        assert list(q.columns) == ["LOJA", *COLS_QUEBRA_DUPLICIDADE]

    def test_nivel_ausente_devolve_colunas(self):
        q = quebra_duplicidade(
            _aberta(_rows_quebra()), ["NAO_EXISTE"], fechada=False
        )
        assert q.empty
        assert list(q.columns) == ["NAO_EXISTE", *COLS_QUEBRA_DUPLICIDADE]


# ── lista_propostas_temporada ──────────────────────────────────────────

@pytest.mark.unit
class TestListaPropostas:
    def test_colunas_exatamente_as_documentadas(self):
        lista = lista_propostas_temporada(_cenario_regra_a(), fechada=False)
        assert list(lista.columns) == COLS_LISTA_PROPOSTAS

    def test_uma_linha_por_proposta(self):
        df = _cenario_regra_a()
        lista = lista_propostas_temporada(df, fechada=False)
        assert len(lista) == len(df)
        assert sorted(lista["NUM_PROPOSTA"]) == sorted(df["NUM_PROPOSTA"])

    @pytest.mark.parametrize("fechada", [False, True])
    def test_nunca_contem_chave_cliente_id_contrato_id(self, fechada):
        df = _fechada(_rows_fechada()) if fechada else _aberta(_rows_fechada())
        # nao-vacuidade: o frame de entrada TEM as tres colunas e valores.
        for c in ("CHAVE_CLIENTE", "ID", "CONTRATO_ID"):
            assert c in df.columns
        lista = lista_propostas_temporada(df, fechada=fechada)
        for c in ("CHAVE_CLIENTE", "ID", "CONTRATO_ID"):
            assert c not in lista.columns, c

    @pytest.mark.parametrize("fechada", [False, True])
    def test_valores_secretos_nao_vazam_em_nenhum_retorno(self, fechada):
        rows = [
            _r(CHAVE_SECRETA, "C1", dup=True, disp=True, pos=1, num="a"),
            _r(CHAVE_SECRETA, "C2", dup=True, disp=True, pos=2, num="b"),
        ]
        df = _fechada(rows) if fechada else _aberta(rows)
        saidas = [
            lista_propostas_temporada(df, fechada=fechada),
            quebra_duplicidade(df, ["LOJA", "CONSULTOR"], fechada=fechada),
            pd.DataFrame([totais_duplicidade(df, fechada=fechada)]),
        ]
        for s in saidas:
            texto = s.astype(str).to_csv() + " ".join(map(str, s.columns))
            assert str(CHAVE_SECRETA) not in texto
            assert ID_SECRETO not in texto
            assert str(CONTRATO_SECRETO) not in texto
            assert "CHAVE_CLIENTE" not in texto

    def test_ordenacao_disputa_dup_data_desc_num_asc(self):
        # Dois clientes em disputa com propostas INTERCALADAS no tempo:
        # a lista nao agrupa por cliente.
        df = _aberta([
            _r(1, "C1", dup=True, disp=True, pos=1, cad="2026-11-10",
               num="x_a"),
            _r(2, "C1", dup=True, disp=True, pos=1, cad="2026-11-15",
               num="y_a"),
            _r(1, "C2", dup=True, disp=True, pos=2, cad="2026-11-20",
               num="x_b"),
            _r(2, "C2", dup=True, disp=True, pos=2, cad="2026-11-25",
               num="y_b"),
            _r(3, "C1", dup=True, pos=1, cad="2026-11-30", num="dup_1"),
            _r(3, "C2", status="CANCELADO", dup=True, cad="2026-12-01",
               num="dup_2"),
            _r(4, "C1", cad="2026-12-05", num="z2"),
            _r(5, "C1", cad="2026-12-05", num="z1"),
            _r(6, "C1", cad="2026-11-01", num="z0"),
        ])
        lista = lista_propostas_temporada(df, fechada=False)
        assert list(lista["NUM_PROPOSTA"]) == [
            # disputa ativa (data desc, intercalando os clientes 1 e 2)
            "y_b", "x_b", "y_a", "x_a",
            # duplicidade sem disputa (data desc)
            "dup_2", "dup_1",
            # demais (data desc; empate -> NUM_PROPOSTA asc)
            "z1", "z2", "z0",
        ]

    def test_disputa_ativa_por_proposta_cancelada_e_false(self):
        # Flag do banco e por cliente (True tambem na cancelada); na lista
        # e por proposta: viva E cliente em disputa.
        df = _aberta([
            _r(1, "C1", dup=True, disp=True, pos=1, num="v1"),
            _r(1, "C2", dup=True, disp=True, pos=2, num="v2"),
            _r(1, "C3", status="CANCELADO", dup=True, disp=True, num="cx"),
        ])
        lista = _por_num(lista_propostas_temporada(df, fechada=False))
        assert bool(lista.loc["v1", "DISPUTA_ATIVA"]) is True
        assert bool(lista.loc["v2", "DISPUTA_ATIVA"]) is True
        assert bool(lista.loc["cx", "DISPUTA_ATIVA"]) is False
        assert pd.isna(lista.loc["cx", "POSICAO_FILA_EXIBIDA"])
        assert lista.loc["cx", "DUPLICIDADE_CLIENTE"]

    def test_somente_duplicidade_filtra(self):
        df = _cenario_regra_a()
        lista = lista_propostas_temporada(
            df, fechada=False, somente_duplicidade=True
        )
        assert sorted(lista["NUM_PROPOSTA"]) == ["d1", "d2", "u1", "u2"]
        assert lista["DUPLICIDADE_CLIENTE"].all()

    def test_somente_duplicidade_false_e_o_padrao(self):
        df = _cenario_regra_a()
        pd.testing.assert_frame_equal(
            lista_propostas_temporada(df, fechada=False),
            lista_propostas_temporada(
                df, fechada=False, somente_duplicidade=False
            ),
        )

    def test_somente_duplicidade_mantem_ordenacao_e_indice_limpo(self):
        df = _cenario_regra_a()
        lista = lista_propostas_temporada(
            df, fechada=False, somente_duplicidade=True
        )
        assert list(lista.index) == list(range(len(lista)))
        # disputa (d1, d2) antes da duplicada sem disputa (u1, u2).
        assert set(lista["NUM_PROPOSTA"].iloc[:2]) == {"d1", "d2"}

    def test_somente_duplicidade_sem_nenhuma_devolve_colunas(self):
        lista = lista_propostas_temporada(
            _aberta([_r(1), _r(2)]), fechada=False, somente_duplicidade=True
        )
        assert lista.empty
        assert list(lista.columns) == COLS_LISTA_PROPOSTAS

    def test_dtypes(self):
        lista = lista_propostas_temporada(_cenario_regra_a(), fechada=False)
        assert pd.api.types.is_datetime64_any_dtype(lista["DATA_CADASTRO"])
        assert str(lista["VALOR"].dtype) == "float64"
        assert lista["DUPLICIDADE_CLIENTE"].dtype == bool
        assert str(lista["DISPUTA_ATIVA"].dtype) == "boolean"
        assert str(lista["POSICAO_FILA_EXIBIDA"].dtype) == "Int64"

    def test_valor_nulo_vira_zero(self):
        pre = _pre([_r(1, valor=None)])
        lista = lista_propostas_temporada(_fechar(pre), fechada=False)
        assert lista["VALOR"].iloc[0] == 0.0

    def test_coluna_da_lista_ausente_levanta(self):
        df = _cenario_regra_a().drop(columns=["NUM_PROPOSTA"])
        with pytest.raises(ValueError, match="NUM_PROPOSTA"):
            lista_propostas_temporada(df, fechada=False)

    @pytest.mark.parametrize("vazio", [None, pd.DataFrame()])
    def test_vazio_e_none_devolvem_colunas(self, vazio):
        lista = lista_propostas_temporada(vazio, fechada=False)
        assert lista.empty
        assert list(lista.columns) == COLS_LISTA_PROPOSTAS


# ── Recorte por RLS (frame recortado a um consultor) ──────────────────

@pytest.mark.unit
class TestRecortePorRls:
    """O banco calcula as flags sobre a organizacao; no recorte do
    consultor a flag segue True apontando digitacao FORA do frame."""

    def _org(self):
        return _aberta([
            _r(1, "C1", "L1", dup=True, disp=True, pos=2, num="c1_prop"),
            _r(1, "C2", "L2", dup=True, disp=True, pos=1, num="c2_prop"),
            _r(2, "C1", "L1", num="c1_solo"),
        ])

    def _recorte(self):
        df = self._org()
        return df[df["CONSULTOR"] == "C1"].reset_index(drop=True)

    def test_recorte_aceita_flag_de_duplicidade_sem_a_outra_digitacao(self):
        rec = self._recorte()
        assert len(rec) == 2
        t = totais_duplicidade(rec, fechada=False)
        assert t["clientes_dup"] == 1
        assert t["propostas_dup"] == 1
        assert t["abertas_disputa"] == 1
        assert t["clientes_disputa"] == 1

    def test_flag_segue_true_e_posicao_do_proprio_consultor(self):
        lista = _por_num(lista_propostas_temporada(
            self._recorte(), fechada=False
        ))
        assert bool(lista.loc["c1_prop", "DUPLICIDADE_CLIENTE"]) is True
        assert bool(lista.loc["c1_prop", "DISPUTA_ATIVA"]) is True
        # Segunda na fila: o C2 digitou antes (fora do recorte).
        assert lista.loc["c1_prop", "POSICAO_FILA_EXIBIDA"] == 2
        assert bool(lista.loc["c1_solo", "DUPLICIDADE_CLIENTE"]) is False

    def test_lista_nao_expoe_a_outra_digitacao(self):
        lista = lista_propostas_temporada(self._recorte(), fechada=False)
        assert "c2_prop" not in set(lista["NUM_PROPOSTA"])
        assert set(lista["CONSULTOR"]) == {"C1"}
        assert "L2" not in set(lista["LOJA"])
        texto = lista.astype(str).to_csv()
        assert "C2" not in texto and "L2" not in texto

    def test_quebra_do_recorte_so_tem_o_consultor_do_recorte(self):
        q = quebra_duplicidade(self._recorte(), ["CONSULTOR"], fechada=False)
        assert list(q["CONSULTOR"]) == ["C1"]
        assert list(q["propostas_dup_qtd"]) == [1]
        assert list(q["abertas_disputa_qtd"]) == [1]

    def test_recorte_unico_registro_com_flag_true_e_valido(self):
        rec = self._recorte().iloc[[0]]
        assert len(rec) == 1
        assert totais_duplicidade(rec, fechada=False)["propostas_dup"] == 1

    def test_flags_nao_sao_recalculadas_a_partir_do_frame(self):
        # Se o app recalculasse pelo frame recortado, a flag cairia para
        # False (so ha 1 consultor/loja no recorte).
        lista = lista_propostas_temporada(self._recorte(), fechada=False)
        assert lista["DUPLICIDADE_CLIENTE"].sum() == 1


# ── Falhar alto ────────────────────────────────────────────────────────

def _chamar(nome, df, fechada=False):
    if nome == "totais":
        return totais_duplicidade(df, fechada)
    if nome == "quebra":
        return quebra_duplicidade(df, ["LOJA"], fechada)
    return lista_propostas_temporada(df, fechada)


FUNCOES = pytest.mark.parametrize("nome", ["totais", "quebra", "lista"])


def _base_ok():
    return _aberta([
        _r(1, "C1", dup=True, disp=True, pos=1),
        _r(1, "C2", "L2", dup=True, disp=True, pos=2),
        _r(2, "C1", status="CANCELADO"),
    ])


@pytest.mark.unit
class TestFalharAlto:
    @FUNCOES
    def test_frame_valido_nao_levanta(self, nome):
        _chamar(nome, _base_ok())

    @FUNCOES
    @pytest.mark.parametrize("coluna", COLS_161)
    def test_coluna_da_161_ausente_levanta(self, nome, coluna):
        df = _base_ok().drop(columns=[coluna])
        with pytest.raises(ValueError, match="colunas ausentes") as exc:
            _chamar(nome, df)
        assert coluna in str(exc.value)

    @FUNCOES
    def test_status_mc_ausente_levanta(self, nome):
        df = _base_ok().drop(columns=["STATUS_MC"])
        with pytest.raises(ValueError, match="colunas ausentes"):
            _chamar(nome, df)

    @FUNCOES
    @pytest.mark.parametrize("coluna", ["DUPLICIDADE_CLIENTE",
                                        "DISPUTA_ATIVA"])
    def test_flag_nula_levanta(self, nome, coluna):
        df = _base_ok()
        df[coluna] = df[coluna].astype(object)
        df.loc[0, coluna] = None
        with pytest.raises(ValueError, match=f"{coluna} nula"):
            _chamar(nome, df)

    @FUNCOES
    def test_disputa_sem_duplicidade_levanta(self, nome):
        df = _base_ok()
        df.loc[df["NUM_PROPOSTA"] == df["NUM_PROPOSTA"].iloc[0],
               "DUPLICIDADE_CLIENTE"] = False
        with pytest.raises(ValueError, match="sem DUPLICIDADE_CLIENTE"):
            _chamar(nome, df)

    @FUNCOES
    def test_duplicidade_com_chave_nula_levanta(self, nome):
        df = _base_ok()
        df.loc[0, "CHAVE_CLIENTE"] = pd.NA
        with pytest.raises(ValueError, match="CHAVE_CLIENTE nula"):
            _chamar(nome, df)

    @FUNCOES
    def test_chave_nula_sem_duplicidade_e_valida(self, nome):
        # Nome vazio nunca casa: chave NA e valida fora da duplicidade.
        df = _aberta([_r(None, "C1"), _r(None, "C2", "L2")])
        _chamar(nome, df)

    # Desde 08/12/2026 a posicao nao e exibida: viva sem POSICAO_FILA nao
    # derruba mais a pagina — so avisa no log e a posicao fica NA.
    @FUNCOES
    def test_viva_sem_posicao_avisa_e_nao_levanta(self, nome, caplog):
        df = _base_ok()
        df.loc[0, "POSICAO_FILA"] = pd.NA
        with caplog.at_level("WARNING"):
            _chamar(nome, df)
        assert "sem POSICAO_FILA" in caplog.text

    @FUNCOES
    def test_pago_sem_posicao_avisa_e_nao_levanta(self, nome, caplog):
        df = _aberta([_r(1, status="PAGO", pos=None)])
        with caplog.at_level("WARNING"):
            _chamar(nome, df)
        assert "sem POSICAO_FILA" in caplog.text

    @FUNCOES
    def test_aberto_cancelado_no_fechamento_sem_posicao_avisa(
        self, nome, caplog
    ):
        df = _fechada([_r(1, "C1", pos=None)])
        with caplog.at_level("WARNING"):
            _chamar(nome, df, fechada=True)
        assert "sem POSICAO_FILA" in caplog.text

    def test_viva_sem_posicao_fica_na_e_numeros_iguais(self):
        df = _base_ok()
        ref = mc.totais_duplicidade(df, False)
        df.loc[0, "POSICAO_FILA"] = pd.NA
        assert mc.totais_duplicidade(df, False) == ref
        lista = mc.lista_propostas_temporada(df, False)
        num = df.loc[0, "NUM_PROPOSTA"]
        assert pd.isna(
            lista.set_index("NUM_PROPOSTA").loc[num, "POSICAO_FILA_EXIBIDA"]
        )

    @FUNCOES
    def test_cancelada_sem_posicao_nao_avisa(self, nome, caplog):
        with caplog.at_level("WARNING"):
            _chamar(nome, _aberta([_r(1, status="CANCELADO")]))
        assert "POSICAO_FILA" not in caplog.text

    @FUNCOES
    def test_cancelada_sem_posicao_e_valida(self, nome):
        _chamar(nome, _aberta([_r(1, status="CANCELADO")]))

    @FUNCOES
    def test_fechada_true_com_aberto_levanta(self, nome):
        with pytest.raises(ValueError, match="fechada=True"):
            _chamar(nome, _base_ok(), fechada=True)

    @FUNCOES
    def test_fechada_false_com_cancelado_por_fechamento_levanta(self, nome):
        df = _fechada([_r(1, "C1", pos=1), _r(2, "C1", status="PAGO")])
        assert df["CANCELADO_POR_FECHAMENTO"].any()
        with pytest.raises(ValueError, match="fechada=False"):
            _chamar(nome, df, fechada=False)

    @FUNCOES
    def test_fechada_true_com_frame_fechado_nao_levanta(self, nome):
        _chamar(nome, _fechada([_r(1, "C1", pos=1)]), fechada=True)

    @FUNCOES
    def test_sem_status_final_levanta(self, nome):
        with pytest.raises(ValueError, match="STATUS_FINAL"):
            _chamar(nome, _pre([_r(1, "C1", pos=1)]))


# ── Entrada nao mutada / vazios ────────────────────────────────────────

@pytest.mark.unit
class TestNaoMutacaoEVazios:
    @FUNCOES
    @pytest.mark.parametrize("fechada", [False, True])
    def test_nao_muta_a_entrada(self, nome, fechada):
        df = _fechada(_rows_fechada()) if fechada else _aberta(_rows_fechada())
        antes = df.copy(deep=True)
        _chamar(nome, df, fechada=fechada)
        pd.testing.assert_frame_equal(df, antes)
        assert list(df.columns) == list(antes.columns)
        assert "POSICAO_FILA_EXIBIDA" not in df.columns

    def test_lista_nao_muta_com_somente_duplicidade(self):
        df = _cenario_regra_a()
        antes = df.copy(deep=True)
        lista_propostas_temporada(df, fechada=False, somente_duplicidade=True)
        pd.testing.assert_frame_equal(df, antes)

    @pytest.mark.parametrize("fechada", [False, True])
    @pytest.mark.parametrize("vazio", [None, pd.DataFrame()])
    def test_totais_vazio_zera_e_disputa_none_se_fechada(self, vazio, fechada):
        t = totais_duplicidade(vazio, fechada)
        assert sorted(t) == sorted(CHAVES_TOTAIS)
        assert (t["clientes_dup"], t["propostas_dup"]) == (0, 0)
        assert t["valor_propostas_dup"] == 0.0
        for k in ("clientes_disputa", "abertas_disputa",
                  "valor_abertas_disputa"):
            if fechada:
                assert t[k] is None
            else:
                assert t[k] == 0

    def test_frame_pos_fechamento_vazio_devolve_estruturas_com_colunas(self):
        vazio = _fechar(_pre([_r(1)]).iloc[0:0])
        assert totais_duplicidade(vazio, False)["propostas_dup"] == 0
        assert list(quebra_duplicidade(vazio, ["LOJA"], False).columns) == [
            "LOJA", *COLS_QUEBRA_DUPLICIDADE,
        ]
        assert list(
            lista_propostas_temporada(vazio, False).columns
        ) == COLS_LISTA_PROPOSTAS
