"""
Testes do bloco "Aguardando macica" — Margem Complementar, fase 2
(``src/dashboard/kpis/margem_complementar.py``).

Cobre temporada (janela/fechamento), ``aplicar_fechamento_temporada``
(validacao "falhar alto"), funil (``totais_funil`` / ``funil_por_safra`` /
``quebra_temporada``), ``comparativo_temporadas`` e ``prever_pagamentos``.
Regras em ``docs/agents/business-rules.md`` § "Margem Complementar
(temporada)" / "Formulas do bloco".

Foco nos mecanismos: fechamento pela data de OBSERVACAO (``>``, nunca o
mes selecionado), Regra C (redigitado fora do liquido, tambem para o aberto
que o fechamento cancelou), clamp da previsao aos abertos, fallback de
safra pequena e curva condicional ao calendario.
"""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from src.dashboard.kpis.margem_complementar import (
    BALDE_FEV,
    BALDE_JAN,
    BALDE_MAR_ABR,
    COL_CANCELADO_FECHAMENTO,
    COL_STATUS_FINAL,
    COLS_COMPARATIVO_SAFRA,
    COLS_DISTRIBUICAO,
    COLS_FUNIL,
    COLS_METRICAS,
    COLS_METRICAS_SOMA,
    NAO_IDENTIFICADO,
    aplicar_fechamento_temporada,
    comparativo_temporadas,
    funil_por_safra,
    janela_temporada,
    prever_pagamentos,
    quebra_temporada,
    rotulo_temporada,
    temporada_do_periodo,
    temporada_fechada,
    totais_funil,
)
from tests.conftest import MC_HOJE as HOJE
from tests.conftest import MC_Y_ATUAL as Y_ATUAL
from tests.conftest import fechar_mc as _fechar
from tests.conftest import linhas_mc as _linhas

# Observacao de referencia dos testes (07/12/2026): temporada 2026/27 em
# curso (Y=2027), 2025/26 fechada (Y=2026).
Y_ANT = 2026


# ── Helpers ────────────────────────────────────────────────────────────

def _juntar(*frames):
    return pd.concat(frames, ignore_index=True)


def _safra_ant(cad, n, pagos, pgtos, valor=1000.0):
    """Safra da temporada anterior: ``pagos`` PAGO (datas de pagamento em
    ``pgtos``, ciclando) e o resto CANCELADO nao redigitado."""
    pgtos = list(pgtos)
    pago = _linhas(pagos, cad=cad, status="PAGO", valor=valor)
    pago["DATA_STATUS_PAGAMENTO"] = pd.to_datetime(
        [pgtos[i % len(pgtos)] for i in range(pagos)]
    )
    canc = _linhas(n - pagos, cad=cad, status="CANCELADO", valor=valor)
    return _juntar(pago, canc)


def _pgtos_curva(n):
    """41% jan/2026, 55% fev/2026, 4% mar/2026 (retrato 07/12/2026)."""
    nj, nf = round(0.41 * n), round(0.55 * n)
    return (
        ["2026-01-20"] * nj + ["2026-02-10"] * nf + ["2026-03-10"] * (n - nj - nf)
    )


def _anterior_referencia():
    """Temporada 2025/26 da organizacao: 10/2025 46 (1 pago), 11/2025 346
    (127), 12/2025 792 (276), 01/2026 1.552 (520) — total 2.736/924."""
    safras = [
        ("2025-10-15", 46, 1),
        ("2025-11-15", 346, 127),
        ("2025-12-15", 792, 276),
        ("2026-01-15", 1552, 520),
    ]
    frames = [
        _safra_ant(cad, n, p, _pgtos_curva(p) if p > 1 else ["2026-01-20"])
        for cad, n, p in safras
    ]
    return _fechar(_juntar(*frames), y=Y_ANT)


def _atual_referencia():
    """Temporada 2026/27 em 07/12/2026: 1.421 digitados (nov 1.139 / dez
    282), 0 pagos, 413 cancelados, 1.008 abertos."""
    nov = _juntar(
        _linhas(800, cad="2026-11-15", status="ABERTO", valor=1000.0),
        _linhas(339, cad="2026-11-15", status="CANCELADO", valor=1000.0),
    )
    dez = _juntar(
        _linhas(208, cad="2026-12-03", status="ABERTO", valor=1000.0),
        _linhas(74, cad="2026-12-03", status="CANCELADO", valor=1000.0),
    )
    return _fechar(_juntar(nov, dez))


# ── Temporada ──────────────────────────────────────────────────────────

@pytest.mark.unit
class TestTemporadaDoPeriodo:
    @pytest.mark.parametrize(
        "mes,ano,esperado",
        [
            (10, 2026, 2027), (11, 2026, 2027), (12, 2026, 2027),
            (1, 2027, 2027), (2, 2027, 2027), (4, 2027, 2027),
            (5, 2027, None), (6, 2027, None), (9, 2027, None),
        ],
    )
    def test_mapeia_mes_para_ano_da_macica(self, mes, ano, esperado):
        assert temporada_do_periodo(mes, ano) == esperado

    def test_fronteira_set_out(self):
        assert temporada_do_periodo(9, 2026) is None
        assert temporada_do_periodo(10, 2026) == 2027

    def test_fronteira_abr_mai(self):
        assert temporada_do_periodo(4, 2027) == 2027
        assert temporada_do_periodo(5, 2027) is None


@pytest.mark.unit
class TestRotuloEJanela:
    def test_rotulo_temporada(self):
        assert rotulo_temporada(2027) == "Temporada 2026/27"
        assert rotulo_temporada(2026) == "Temporada 2025/26"

    def test_rotulo_virada_de_seculo_zero_a_esquerda(self):
        assert rotulo_temporada(2101) == "Temporada 2100/01"

    def test_janela_inclusiva(self):
        assert janela_temporada(2027) == (date(2026, 10, 1), date(2027, 4, 30))


@pytest.mark.unit
class TestTemporadaFechada:
    def test_30_abril_ainda_em_curso(self):
        assert temporada_fechada(2027, date(2027, 4, 30)) is False

    def test_1_maio_fechada(self):
        assert temporada_fechada(2027, date(2027, 5, 1)) is True

    def test_hoje_dentro_da_temporada(self):
        assert temporada_fechada(2027, HOJE) is False

    def test_temporada_anterior_fechada(self):
        assert temporada_fechada(2026, HOJE) is True


# ── Fechamento e validacao ─────────────────────────────────────────────

@pytest.mark.unit
class TestAplicarFechamentoTemporada:
    def test_aberto_vira_cancelado_so_com_temporada_fechada(self):
        df = _linhas(2, cad="2026-11-15", status="ABERTO")
        fechada = aplicar_fechamento_temporada(df, 2027, date(2027, 5, 1))
        assert set(fechada[COL_STATUS_FINAL]) == {"CANCELADO"}
        assert fechada[COL_CANCELADO_FECHAMENTO].all()

    def test_30_abril_nao_fecha(self):
        # Fronteira: `>` e nao `>=`.
        df = _linhas(2, status="ABERTO")
        out = aplicar_fechamento_temporada(df, 2027, date(2027, 4, 30))
        assert set(out[COL_STATUS_FINAL]) == {"ABERTO"}
        assert not out[COL_CANCELADO_FECHAMENTO].any()

    def test_em_curso_mantem_aberto(self):
        out = _fechar(_linhas(3, status="ABERTO"))
        assert set(out[COL_STATUS_FINAL]) == {"ABERTO"}

    def test_pago_e_cancelado_nao_mudam_e_nao_marcam_fechamento(self):
        df = _juntar(
            _linhas(1, status="PAGO", pgto="2027-01-20"),
            _linhas(1, status="CANCELADO"),
        )
        out = aplicar_fechamento_temporada(df, 2027, date(2027, 6, 1))
        assert list(out[COL_STATUS_FINAL]) == ["PAGO", "CANCELADO"]
        assert not out[COL_CANCELADO_FECHAMENTO].any()

    def test_marca_apenas_quem_virou(self):
        df = _juntar(
            _linhas(2, status="ABERTO"), _linhas(1, status="CANCELADO"),
        )
        out = aplicar_fechamento_temporada(df, 2027, date(2027, 6, 1))
        assert list(out[COL_CANCELADO_FECHAMENTO]) == [True, True, False]

    def test_status_mc_preservado(self):
        df = _linhas(2, status="ABERTO")
        out = aplicar_fechamento_temporada(df, 2027, date(2027, 6, 1))
        assert set(out["STATUS_MC"]) == {"ABERTO"}
        assert set(out[COL_STATUS_FINAL]) == {"CANCELADO"}

    def test_nao_muta_a_entrada(self):
        df = _linhas(3, status="ABERTO", valor=None)
        antes = df.copy(deep=True)
        aplicar_fechamento_temporada(df, 2027, date(2027, 6, 1))
        pd.testing.assert_frame_equal(df, antes)
        assert COL_STATUS_FINAL not in df.columns

    def test_valor_nulo_vira_zero_e_redigitada_bool(self):
        df = _linhas(1, status="ABERTO", valor=None)
        df["REDIGITADA_TEMPORADA"] = df["REDIGITADA_TEMPORADA"].astype(object)
        out = _fechar(df)
        assert out["VALOR"].iloc[0] == 0.0
        assert out["REDIGITADA_TEMPORADA"].dtype == bool

    @pytest.mark.parametrize("status", ["LIQUIDADA", "XPTO", None])
    def test_status_invalido_levanta(self, status):
        df = _juntar(_linhas(1, status="ABERTO"), _linhas(1, status=status))
        with pytest.raises(ValueError, match="STATUS_MC"):
            _fechar(df)

    def test_liquidada_nao_vira_aberto_nem_cancelado(self):
        # Mesmo com a temporada fechada (onde ABERTO viraria CANCELADO).
        with pytest.raises(ValueError, match="LIQUIDADA"):
            aplicar_fechamento_temporada(
                _linhas(1, status="LIQUIDADA"), 2027, date(2027, 6, 1)
            )

    def test_redigitada_nula_levanta(self):
        df = _linhas(2, status="ABERTO")
        df["REDIGITADA_TEMPORADA"] = pd.Series([True, None], dtype=object)
        with pytest.raises(ValueError, match="REDIGITADA_TEMPORADA"):
            _fechar(df)

    def test_data_cadastro_nula_levanta(self):
        df = _linhas(2, status="ABERTO")
        df.loc[1, "DATA_CADASTRO"] = pd.NaT
        with pytest.raises(ValueError, match="DATA_CADASTRO nula"):
            _fechar(df)

    @pytest.mark.parametrize(
        "cad", ["2026-09-30", "2027-05-01"],
    )
    def test_data_cadastro_fora_da_janela_levanta(self, cad):
        with pytest.raises(ValueError, match="fora da Temporada 2026/27"):
            _fechar(_linhas(1, cad=cad, status="ABERTO"))

    @pytest.mark.parametrize("cad", ["2026-10-01", "2027-04-30"])
    def test_bordas_da_janela_sao_validas(self, cad):
        out = _fechar(_linhas(1, cad=cad, status="ABERTO"))
        assert len(out) == 1

    @pytest.mark.parametrize(
        "coluna", ["STATUS_MC", "REDIGITADA_TEMPORADA", "DATA_CADASTRO", "VALOR"]
    )
    def test_coluna_faltando_levanta(self, coluna):
        # Direto no fechamento: `_fechar` marcaria antes, e a marca tambem
        # exige STATUS_MC/DATA_CADASTRO (o teste passaria pela marca).
        df = _linhas(1, status="ABERTO").drop(columns=[coluna])
        with pytest.raises(
            ValueError, match="Margem Complementar: colunas ausentes"
        ):
            aplicar_fechamento_temporada(df, Y_ATUAL, HOJE)

    def test_vazio_e_none_devolvem_colunas(self):
        vazio = _linhas(1).iloc[0:0]
        out = _fechar(vazio)
        assert out.empty
        assert COL_STATUS_FINAL in out.columns
        assert COL_CANCELADO_FECHAMENTO in out.columns
        out_none = _fechar(None)
        assert out_none.empty
        assert COL_STATUS_FINAL in out_none.columns


# ── Funil ──────────────────────────────────────────────────────────────

@pytest.mark.unit
class TestRegraCCanceladoLiquido:
    """Liquido = CANCELADO final e nao REDIGITADA_TEMPORADA."""

    def test_cancelado_redigitado_fora_do_liquido(self):
        df = _fechar(_juntar(
            _linhas(2, status="CANCELADO", redig=False, valor=10.0),
            _linhas(3, status="CANCELADO", redig=True, valor=10.0),
        ))
        t = totais_funil(df)
        assert t["cancelados_liq_qtd"] == 2
        assert t["cancelados_liq_valor"] == pytest.approx(20.0)
        assert t["cancelados_redig_qtd"] == 3
        assert t["cancelados_redig_valor"] == pytest.approx(30.0)

    def test_aberto_cancelado_no_fechamento_redigitado_nao_e_liquido(self):
        # Temporada fechada: o ABERTO redigitado vira CANCELADO final, mas
        # a Regra C o mantem fora do liquido (e dentro do redigitado).
        df = _fechar(
            _juntar(
                _linhas(4, status="ABERTO", redig=True, valor=10.0),
                _linhas(1, status="ABERTO", redig=False, valor=10.0),
            ),
            hoje=date(2027, 6, 1),
        )
        t = totais_funil(df)
        assert t["cancelados_liq_qtd"] == 1
        assert t["cancelados_redig_qtd"] == 4
        assert t["cancelados_fechamento_qtd"] == 5
        assert t["abertos_qtd"] == 0

    def test_redigitado_pago_ou_aberto_nao_vira_cancelado_redig(self):
        df = _fechar(_juntar(
            _linhas(1, status="PAGO", redig=True, pgto="2027-01-20"),
            _linhas(1, status="ABERTO", redig=True),
        ))
        t = totais_funil(df)
        assert t["cancelados_redig_qtd"] == 0
        assert t["cancelados_liq_qtd"] == 0
        assert t["pagos_qtd"] == 1
        assert t["abertos_qtd"] == 1


def _funil_misto():
    return _fechar(_juntar(
        _linhas(2, cad="2026-11-10", status="PAGO", valor=100.0,
                pgto="2027-01-20"),
        _linhas(1, cad="2026-11-11", status="CANCELADO", valor=50.0),
        _linhas(1, cad="2026-11-12", status="CANCELADO", valor=30.0,
                redig=True),
        _linhas(3, cad="2026-12-05", status="ABERTO", valor=10.0),
        _linhas(1, cad="2026-12-06", status="PAGO", valor=200.0,
                pgto="2027-02-10"),
    ))


@pytest.mark.unit
class TestTotaisFunil:
    def test_contagens_e_valores(self):
        t = totais_funil(_funil_misto())
        assert t["digitados_qtd"] == 8
        assert t["digitados_valor"] == pytest.approx(200 + 50 + 30 + 30 + 200)
        assert t["pagos_qtd"] == 3
        assert t["pagos_valor"] == pytest.approx(400.0)
        assert t["cancelados_liq_qtd"] == 1
        assert t["cancelados_liq_valor"] == pytest.approx(50.0)
        assert t["cancelados_redig_qtd"] == 1
        assert t["cancelados_redig_valor"] == pytest.approx(30.0)
        assert t["abertos_qtd"] == 3
        assert t["abertos_valor"] == pytest.approx(30.0)
        assert t["cancelados_fechamento_qtd"] == 0

    def test_invariante_digitados_e_soma_dos_estados(self):
        t = totais_funil(_funil_misto())
        assert t["digitados_qtd"] == (
            t["pagos_qtd"] + t["cancelados_liq_qtd"]
            + t["cancelados_redig_qtd"] + t["abertos_qtd"]
        )

    @pytest.mark.parametrize(
        "hoje", [HOJE, date(2027, 6, 1)], ids=["aberta", "fechada"]
    )
    def test_invariante_em_valor_fecha_com_os_digitados(self, hoje):
        """digitados_valor = pagos + canc. liquidos + redigitados + abertos
        (10/12/2026). Com a temporada fechada, o ABERTO redigitado vira
        cancelado redigitado e o valor dele continua na conta."""
        df = _fechar(
            _juntar(
                _linhas(2, status="PAGO", valor=100.0, pgto="2027-01-20"),
                _linhas(1, status="CANCELADO", valor=50.0),
                _linhas(2, status="CANCELADO", valor=30.0, redig=True),
                _linhas(3, status="ABERTO", valor=7.0),
                _linhas(1, status="ABERTO", valor=11.0, redig=True),
            ),
            hoje=hoje,
        )
        t = totais_funil(df)
        assert t["digitados_valor"] == pytest.approx(
            t["pagos_valor"] + t["cancelados_liq_valor"]
            + t["cancelados_redig_valor"] + t["abertos_valor"]
        )
        assert t["digitados_valor"] == pytest.approx(342.0)
        fechada = hoje > date(2027, 4, 30)
        assert t["cancelados_redig_valor"] == pytest.approx(
            60.0 + (11.0 if fechada else 0.0)
        )

    def test_conversao_por_proposta_qtd_e_valor(self):
        t = totais_funil(_funil_misto())
        assert t["conversao_qtd"] == pytest.approx(3 / 8)
        assert t["conversao_valor"] == pytest.approx(400 / 510)

    def test_chaves_sao_as_metricas(self):
        assert list(totais_funil(_funil_misto())) == COLS_METRICAS

    @pytest.mark.parametrize("vazio", [None, pd.DataFrame()])
    def test_vazio_zera_e_conversao_none(self, vazio):
        t = totais_funil(vazio)
        assert t["digitados_qtd"] == 0
        assert t["conversao_qtd"] is None
        assert t["conversao_valor"] is None

    def test_valor_zero_deixa_conversao_valor_none_e_qtd_definida(self):
        df = _fechar(_juntar(
            _linhas(1, status="PAGO", valor=0.0, pgto="2027-01-20"),
            _linhas(1, status="ABERTO", valor=0.0),
        ))
        t = totais_funil(df)
        assert t["conversao_qtd"] == pytest.approx(0.5)
        assert t["conversao_valor"] is None

    def test_sem_status_final_levanta(self):
        with pytest.raises(ValueError, match="STATUS_FINAL"):
            totais_funil(_linhas(2))


@pytest.mark.unit
class TestFunilPorSafra:
    def test_ordem_cronologica_atravessando_o_ano(self):
        df = _fechar(_juntar(
            _linhas(1, cad="2027-01-10", status="ABERTO"),
            _linhas(1, cad="2026-12-10", status="ABERTO"),
            _linhas(1, cad="2026-10-10", status="ABERTO"),
            _linhas(1, cad="2027-02-10", status="ABERTO"),
        ))
        f = funil_por_safra(df)
        assert list(f["rotulo_safra"]) == [
            "10/2026", "12/2026", "01/2027", "02/2027",
        ]
        assert f["safra"].is_monotonic_increasing

    def test_colunas_e_rotulo(self):
        f = funil_por_safra(_funil_misto())
        assert list(f.columns) == COLS_FUNIL
        assert list(f["rotulo_safra"]) == ["11/2026", "12/2026"]
        assert f["safra"].iloc[0] == pd.Timestamp("2026-11-01")

    def test_contagens_por_safra(self):
        f = funil_por_safra(_funil_misto()).set_index("rotulo_safra")
        nov, dez = f.loc["11/2026"], f.loc["12/2026"]
        assert (nov["digitados_qtd"], nov["pagos_qtd"]) == (4, 2)
        assert nov["cancelados_liq_qtd"] == 1
        assert nov["cancelados_redig_qtd"] == 1
        assert (dez["digitados_qtd"], dez["abertos_qtd"], dez["pagos_qtd"]) == (
            4, 3, 1,
        )
        assert nov["conversao_qtd"] == pytest.approx(2 / 4)
        assert dez["conversao_qtd"] == pytest.approx(1 / 4)

    def test_soma_das_safras_igual_ao_total(self):
        df = _funil_misto()
        f, t = funil_por_safra(df), totais_funil(df)
        for c in COLS_METRICAS_SOMA:
            assert f[c].sum() == pytest.approx(t[c]), c

    def test_invariante_em_valor_por_safra(self):
        f = funil_por_safra(_funil_misto())
        soma = (
            f["pagos_valor"] + f["cancelados_liq_valor"]
            + f["cancelados_redig_valor"] + f["abertos_valor"]
        )
        assert np.allclose(f["digitados_valor"], soma)
        nov = f.set_index("rotulo_safra").loc["11/2026"]
        assert nov["cancelados_redig_valor"] == pytest.approx(30.0)

    def test_conversao_nan_sem_base_nunca_zero(self):
        df = _fechar(_juntar(
            _linhas(1, cad="2026-11-10", status="ABERTO", valor=0.0),
            _linhas(1, cad="2026-12-10", status="PAGO", valor=10.0,
                    pgto="2027-01-20"),
        ))
        f = funil_por_safra(df).set_index("rotulo_safra")
        assert np.isnan(f.loc["11/2026", "conversao_valor"])
        assert f.loc["11/2026", "conversao_qtd"] == pytest.approx(0.0)
        assert f.loc["12/2026", "conversao_valor"] == pytest.approx(1.0)

    @pytest.mark.parametrize("vazio", [None, pd.DataFrame()])
    def test_vazio_devolve_colunas(self, vazio):
        f = funil_por_safra(vazio)
        assert f.empty
        assert list(f.columns) == COLS_FUNIL

    def test_sem_status_final_levanta(self):
        with pytest.raises(ValueError, match="STATUS_FINAL"):
            funil_por_safra(_linhas(2))


@pytest.mark.unit
class TestQuebraTemporada:
    def _df(self):
        return _fechar(_juntar(
            _linhas(2, status="ABERTO", valor=100.0, LOJA="L1"),
            _linhas(1, status="PAGO", valor=100.0, LOJA="L1",
                    pgto="2027-01-20"),
            _linhas(5, status="ABERTO", valor=100.0, LOJA="L2"),
            _linhas(1, status="CANCELADO", valor=10.0, LOJA=None),
        ))

    def test_nulo_vira_nao_identificado_e_nao_exclui_ninguem(self):
        q = quebra_temporada(self._df(), ["LOJA"])
        assert NAO_IDENTIFICADO in set(q["LOJA"])
        assert len(q) == 3

    def test_soma_igual_ao_total(self):
        df = self._df()
        q, t = quebra_temporada(df, ["LOJA"]), totais_funil(df)
        for c in COLS_METRICAS_SOMA:
            assert q[c].sum() == pytest.approx(t[c]), c

    def test_invariante_em_valor_por_grupo(self):
        df = _fechar(_juntar(
            _linhas(1, status="CANCELADO", valor=40.0, redig=True,
                    LOJA="L1"),
            _linhas(1, status="CANCELADO", valor=5.0, LOJA="L1"),
            _linhas(2, status="ABERTO", valor=3.0, LOJA="L2"),
        ))
        q = quebra_temporada(df, ["LOJA"]).set_index("LOJA")
        soma = (
            q["pagos_valor"] + q["cancelados_liq_valor"]
            + q["cancelados_redig_valor"] + q["abertos_valor"]
        )
        assert np.allclose(q["digitados_valor"], soma)
        assert q.loc["L1", "cancelados_redig_valor"] == pytest.approx(40.0)

    def test_ordenacao_abertos_valor_desc(self):
        q = quebra_temporada(self._df(), ["LOJA"])
        assert list(q["LOJA"]) == ["L2", "L1", NAO_IDENTIFICADO]

    def test_desempate_por_digitados_e_nome(self):
        df = _fechar(_juntar(
            _linhas(1, status="PAGO", LOJA="B", pgto="2027-01-20"),
            _linhas(2, status="PAGO", LOJA="C", pgto="2027-01-20"),
            _linhas(1, status="PAGO", LOJA="A", pgto="2027-01-20"),
        ))
        q = quebra_temporada(df, ["LOJA"])
        # abertos_valor igual (0): mais digitados primeiro, depois nome.
        assert list(q["LOJA"]) == ["C", "A", "B"]

    def test_dois_niveis_colunas_e_conversao(self):
        df = _fechar(_juntar(
            _linhas(1, status="PAGO", LOJA="L1", CONSULTOR="X",
                    pgto="2027-01-20"),
            _linhas(1, status="ABERTO", LOJA="L1", CONSULTOR="X"),
            _linhas(1, status="ABERTO", LOJA="L1", CONSULTOR="Y"),
        ))
        q = quebra_temporada(df, ["LOJA", "CONSULTOR"])
        assert list(q.columns) == ["LOJA", "CONSULTOR", *COLS_METRICAS]
        linha_x = q[q["CONSULTOR"] == "X"].iloc[0]
        assert linha_x["conversao_qtd"] == pytest.approx(0.5)
        assert len(q) == 2

    def test_nivel_ausente_ou_vazio_devolve_colunas(self):
        q = quebra_temporada(self._df(), ["NAO_EXISTE"])
        assert q.empty
        assert list(q.columns) == ["NAO_EXISTE", *COLS_METRICAS]
        assert quebra_temporada(None, ["LOJA"]).empty

    def test_sem_status_final_levanta(self):
        with pytest.raises(ValueError, match="STATUS_FINAL"):
            quebra_temporada(_linhas(2), ["LOJA"])


# ── Comparativo ────────────────────────────────────────────────────────

def _ant_comparativo():
    """Anterior (Y=2026), fechada: digitacao antes e depois de 07/12/2025."""
    return _fechar(_juntar(
        _linhas(3, cad="2025-10-20", status="CANCELADO", valor=10.0),
        _linhas(2, cad="2025-12-07", status="PAGO", valor=10.0,
                pgto="2026-01-20"),
        _linhas(4, cad="2025-12-08", status="CANCELADO", valor=10.0),
        _linhas(5, cad="2026-01-15", status="PAGO", valor=10.0,
                pgto="2026-02-10"),
    ), y=Y_ANT)


@pytest.mark.unit
class TestComparativoTemporadas:
    def _atual(self):
        return _fechar(_juntar(
            _linhas(4, cad="2026-10-25", status="ABERTO", valor=20.0),
            _linhas(6, cad="2026-12-07", status="ABERTO", valor=20.0),
        ))

    def test_corte_e_digitacao_ate_a_mesma_data(self):
        c = comparativo_temporadas(
            self._atual(), _ant_comparativo(), Y_ATUAL, HOJE
        )
        assert c["corte_atual"] == date(2026, 12, 7)
        assert c["corte_anterior"] == date(2025, 12, 7)
        assert c["digitados_atual_qtd"] == 10
        assert c["digitados_atual_valor"] == pytest.approx(200.0)
        # 3 (out) + 2 (07/12 inclusivo); 08/12 e jan ficam de fora.
        assert c["digitados_anterior_qtd"] == 5
        assert c["digitados_anterior_valor"] == pytest.approx(50.0)
        assert c["variacao_qtd"] == pytest.approx(10 / 5 - 1)
        assert c["variacao_valor"] == pytest.approx(200 / 50 - 1)

    def test_conversao_anterior_e_a_final_da_temporada_inteira(self):
        c = comparativo_temporadas(
            self._atual(), _ant_comparativo(), Y_ATUAL, HOJE
        )
        assert c["conversao_anterior_qtd"] == pytest.approx(7 / 14)

    def test_corte_limitado_ao_fim_da_temporada(self):
        c = comparativo_temporadas(
            self._atual(), _ant_comparativo(), Y_ATUAL, date(2027, 6, 15)
        )
        assert c["corte_atual"] == date(2027, 4, 30)
        assert c["corte_anterior"] == date(2026, 4, 30)
        assert c["digitados_anterior_qtd"] == 14

    def test_29_fevereiro_vira_28(self):
        c = comparativo_temporadas(
            None, None, 2028, date(2028, 2, 29)
        )
        assert c["corte_atual"] == date(2028, 2, 29)
        assert c["corte_anterior"] == date(2027, 2, 28)

    def test_variacao_none_com_anterior_zero(self):
        c = comparativo_temporadas(self._atual(), None, Y_ATUAL, HOJE)
        assert c["digitados_anterior_qtd"] == 0
        assert c["variacao_qtd"] is None
        assert c["variacao_valor"] is None
        assert c["conversao_anterior_qtd"] is None
        assert c["digitados_atual_qtd"] == 10

    def test_variacao_none_quando_anterior_sem_digitacao_ate_o_corte(self):
        ant = _fechar(
            _linhas(3, cad="2026-01-15", status="CANCELADO"), y=Y_ANT
        )
        c = comparativo_temporadas(self._atual(), ant, Y_ATUAL, HOJE)
        assert c["digitados_anterior_qtd"] == 0
        assert c["variacao_qtd"] is None

    def test_anterior_com_aberto_levanta(self):
        # Fechamento com hoje DENTRO da janela: ABERTO sobrevive.
        ant = aplicar_fechamento_temporada(
            _linhas(2, cad="2025-11-10", status="ABERTO"),
            Y_ANT, date(2026, 3, 1),
        )
        with pytest.raises(ValueError, match="ainda tem ABERTO"):
            comparativo_temporadas(self._atual(), ant, Y_ATUAL, HOJE)

    def test_anterior_sem_status_final_levanta(self):
        with pytest.raises(ValueError, match="STATUS_FINAL"):
            comparativo_temporadas(
                self._atual(), _linhas(2, cad="2025-11-10"), Y_ATUAL, HOJE
            )

    def test_por_safra_ordem_out_abr_e_rotulos(self):
        c = comparativo_temporadas(
            self._atual(), _ant_comparativo(), Y_ATUAL, HOJE
        )
        ps = c["por_safra"]
        assert list(ps.columns) == COLS_COMPARATIVO_SAFRA
        assert list(ps["mes_safra"]) == [10, 12]
        assert list(ps["rotulo_safra_atual"]) == ["10/2026", "12/2026"]
        assert list(ps["rotulo_safra_anterior"]) == ["10/2025", "12/2025"]
        assert list(ps["digitados_atual_qtd"]) == [4, 6]
        assert list(ps["digitados_anterior_qtd"]) == [3, 2]

    def test_por_safra_conversao_final_da_safra_inteira(self):
        c = comparativo_temporadas(
            self._atual(), _ant_comparativo(), Y_ATUAL, HOJE
        )
        ps = c["por_safra"].set_index("mes_safra")
        # 12/2025: 2 pagos em 6 digitados (a safra inteira, nao so ate o corte).
        assert ps.loc[12, "conversao_anterior_qtd"] == pytest.approx(2 / 6)
        assert ps.loc[10, "conversao_anterior_qtd"] == pytest.approx(0.0)

    def test_mes_so_na_anterior_aparece_com_atual_zero(self):
        ant = _fechar(
            _linhas(2, cad="2025-11-10", status="CANCELADO"), y=Y_ANT
        )
        atual = _fechar(_linhas(3, cad="2026-10-10", status="ABERTO"))
        ps = comparativo_temporadas(atual, ant, Y_ATUAL, HOJE)["por_safra"]
        assert list(ps["mes_safra"]) == [10, 11]
        assert list(ps["digitados_atual_qtd"]) == [3, 0]
        assert list(ps["digitados_anterior_qtd"]) == [0, 2]

    def test_ordem_atravessa_o_ano_jan_depois_de_dez(self):
        atual = _fechar(_juntar(
            _linhas(1, cad="2027-02-10", status="ABERTO"),
            _linhas(1, cad="2026-12-10", status="ABERTO"),
            _linhas(1, cad="2027-01-10", status="ABERTO"),
        ))
        ps = comparativo_temporadas(
            atual, None, Y_ATUAL, date(2027, 3, 1)
        )["por_safra"]
        assert list(ps["mes_safra"]) == [12, 1, 2]
        assert list(ps["rotulo_safra_atual"]) == [
            "12/2026", "01/2027", "02/2027",
        ]

    def test_atual_vazio_e_anterior_vazio(self):
        c = comparativo_temporadas(None, None, Y_ATUAL, HOJE)
        assert c["digitados_atual_qtd"] == 0
        assert c["variacao_qtd"] is None
        assert c["por_safra"].empty
        assert list(c["por_safra"].columns) == COLS_COMPARATIVO_SAFRA


# ── Previsao ───────────────────────────────────────────────────────────

def _ant_basica(pgtos=("2026-01-20", "2026-02-10")):
    """Anterior org: 11/2025 200 dig/80 pagos (40%), 12/2025 200/60 (30%)."""
    return _fechar(_juntar(
        _safra_ant("2025-11-15", 200, 80, pgtos),
        _safra_ant("2025-12-15", 200, 60, pgtos),
    ), y=Y_ANT)


@pytest.mark.unit
class TestPreverPagamentosSemBase:
    @pytest.mark.parametrize("vazio", [None, pd.DataFrame()])
    def test_anterior_vazia_devolve_none(self, vazio):
        assert prever_pagamentos(_atual_referencia(), vazio, Y_ATUAL, HOJE) \
            is None

    def test_menos_de_duas_safras_relevantes_devolve_none(self):
        ant = _fechar(_juntar(
            _safra_ant("2025-11-15", 100, 40, ["2026-01-20"]),
            _safra_ant("2025-12-15", 99, 30, ["2026-01-20"]),
        ), y=Y_ANT)
        assert prever_pagamentos(_atual_referencia(), ant, Y_ATUAL, HOJE) \
            is None

    def test_exatamente_100_digitados_e_relevante(self):
        ant = _fechar(_juntar(
            _safra_ant("2025-11-15", 100, 40, ["2026-01-20"]),
            _safra_ant("2025-12-15", 100, 30, ["2026-01-20"]),
        ), y=Y_ANT)
        p = prever_pagamentos(_atual_referencia(), ant, Y_ATUAL, HOJE)
        assert p is not None
        assert p["safras_base"] == ["11/2025", "12/2025"]


@pytest.mark.unit
class TestPreverPagamentosFormula:
    def test_central_usa_conversao_da_safra_de_mesmo_mes(self):
        atual = _fechar(_juntar(
            _linhas(100, cad="2026-11-15", status="ABERTO", valor=1000.0),
            _linhas(100, cad="2026-12-03", status="ABERTO", valor=1000.0),
        ))
        p = prever_pagamentos(atual, _ant_basica(), Y_ATUAL, HOJE)
        # nov 100*0,40 + dez 100*0,30 = 70; min 200*0,30; max 200*0,40.
        assert p["restante_qtd_central"] == pytest.approx(70.0)
        assert p["restante_qtd_min"] == pytest.approx(60.0)
        assert p["restante_qtd_max"] == pytest.approx(80.0)
        assert p["conversao_ref_qtd_min"] == pytest.approx(0.30)
        assert p["conversao_ref_qtd_max"] == pytest.approx(0.40)

    def test_valor_identico_com_valores_constantes(self):
        atual = _fechar(_juntar(
            _linhas(100, cad="2026-11-15", status="ABERTO", valor=1000.0),
            _linhas(100, cad="2026-12-03", status="ABERTO", valor=1000.0),
        ))
        p = prever_pagamentos(atual, _ant_basica(), Y_ATUAL, HOJE)
        for nivel in ("min", "central", "max"):
            assert p[f"restante_valor_{nivel}"] == pytest.approx(
                p[f"restante_qtd_{nivel}"] * 1000.0
            )

    def test_min_central_max_ordenados(self):
        atual = _fechar(_linhas(
            50, cad="2026-12-03", status="ABERTO", valor=1000.0
        ))
        p = prever_pagamentos(atual, _ant_basica(), Y_ATUAL, HOJE)
        for pre in ("restante", "final"):
            assert (
                p[f"{pre}_qtd_min"]
                <= p[f"{pre}_qtd_central"]
                <= p[f"{pre}_qtd_max"]
            )
            assert (
                p[f"{pre}_valor_min"]
                <= p[f"{pre}_valor_central"]
                <= p[f"{pre}_valor_max"]
            )

    def test_central_fora_da_faixa_simples_e_incluido_na_faixa(self):
        # Atual so em nov (c=0,40 = c_max): central = max; min < central.
        atual = _fechar(_linhas(
            100, cad="2026-11-15", status="ABERTO", valor=1000.0
        ))
        p = prever_pagamentos(atual, _ant_basica(), Y_ATUAL, HOJE)
        assert p["restante_qtd_central"] == pytest.approx(40.0)
        assert p["restante_qtd_max"] == pytest.approx(40.0)
        assert p["restante_qtd_min"] == pytest.approx(30.0)

    def test_final_e_pagos_mais_restante(self):
        atual = _fechar(_juntar(
            _linhas(10, cad="2026-11-15", status="PAGO", valor=1000.0,
                    pgto="2026-12-01"),
            _linhas(190, cad="2026-11-16", status="ABERTO", valor=1000.0),
        ))
        p = prever_pagamentos(atual, _ant_basica(), Y_ATUAL, HOJE)
        assert p["pagos_qtd"] == 10
        for nivel in ("min", "central", "max"):
            assert p[f"final_qtd_{nivel}"] == pytest.approx(
                10 + p[f"restante_qtd_{nivel}"]
            )
            assert p[f"final_valor_{nivel}"] == pytest.approx(
                10_000.0 + p[f"restante_valor_{nivel}"]
            )

    def test_restante_limitado_aos_abertos(self):
        # 100 digitados, so 10 abertos: esperado ~35 > 10 abertos.
        atual = _fechar(_juntar(
            _linhas(10, cad="2026-11-15", status="ABERTO", valor=1000.0),
            _linhas(90, cad="2026-11-15", status="CANCELADO", valor=1000.0),
        ))
        p = prever_pagamentos(atual, _ant_basica(), Y_ATUAL, HOJE)
        assert p["abertos_qtd"] == 10
        assert p["restante_qtd_max"] == pytest.approx(10.0)
        assert p["restante_qtd_central"] == pytest.approx(10.0)
        assert p["restante_valor_max"] == pytest.approx(10_000.0)
        assert p["final_qtd_max"] == pytest.approx(10.0)

    def test_restante_nunca_negativo_e_final_igual_aos_pagos(self):
        # Pagos ja acima do esperado: restante 0, final = pagos.
        atual = _fechar(_juntar(
            _linhas(90, cad="2026-11-15", status="PAGO", valor=1000.0,
                    pgto="2026-12-01"),
            _linhas(10, cad="2026-11-15", status="ABERTO", valor=1000.0),
        ))
        p = prever_pagamentos(atual, _ant_basica(), Y_ATUAL, HOJE)
        for nivel in ("min", "central", "max"):
            assert p[f"restante_qtd_{nivel}"] == 0.0
            assert p[f"final_qtd_{nivel}"] == pytest.approx(90.0)
        assert p["por_mes_pagamento"].empty

    def test_atual_vazio_zera_sem_none(self):
        p = prever_pagamentos(None, _ant_basica(), Y_ATUAL, HOJE)
        assert p is not None
        assert p["restante_qtd_max"] == 0.0
        assert p["final_qtd_central"] == 0.0
        assert p["por_mes_pagamento"].empty

    def test_safra_pequena_usa_conversao_total_e_fica_fora_da_faixa(self):
        # out/2025-like: 46 digitados, 1 pago (2%). Nao e relevante: a
        # safra de mesmo mes (out/2026) usa a conversao TOTAL da anterior
        # e os 2% nao entram em c_min.
        ant = _juntar(
            _safra_ant("2025-10-15", 46, 1, ["2026-01-20"]),
            _safra_ant("2025-11-15", 200, 80, ["2026-01-20"]),
            _safra_ant("2025-12-15", 200, 60, ["2026-01-20"]),
        )
        ant = _fechar(ant, y=Y_ANT)
        conv_total = 141 / 446
        atual = _fechar(_linhas(
            100, cad="2026-10-15", status="ABERTO", valor=1000.0
        ))
        p = prever_pagamentos(atual, ant, Y_ATUAL, HOJE)
        assert p["safras_base"] == ["11/2025", "12/2025"]
        assert p["conversao_ref_qtd_min"] == pytest.approx(0.30)
        assert p["conversao_ref_qtd_total"] == pytest.approx(conv_total)
        assert p["restante_qtd_central"] == pytest.approx(100 * conv_total)
        # 2% nao pode puxar a faixa para baixo.
        assert p["restante_qtd_min"] >= 100 * 0.30 - 1e-9

    def test_safra_atual_sem_par_na_anterior_usa_conversao_total(self):
        atual = _fechar(_linhas(
            100, cad="2027-02-10", status="ABERTO", valor=1000.0
        ))
        p = prever_pagamentos(atual, _ant_basica(), Y_ATUAL, date(2027, 3, 1))
        assert p["restante_qtd_central"] == pytest.approx(
            100 * 140 / 400
        )

    def test_anterior_com_aberto_levanta(self):
        ant = aplicar_fechamento_temporada(
            _juntar(
                _safra_ant("2025-11-15", 200, 80, ["2026-01-20"]),
                _linhas(1, cad="2025-12-15", status="ABERTO"),
            ),
            Y_ANT, date(2026, 3, 1),
        )
        with pytest.raises(ValueError, match="ainda tem ABERTO"):
            prever_pagamentos(_atual_referencia(), ant, Y_ATUAL, HOJE)

    def test_pago_sem_data_de_pagamento_na_anterior_levanta(self):
        ant = _juntar(
            _safra_ant("2025-11-15", 200, 80, ["2026-01-20"]),
            _safra_ant("2025-12-15", 200, 60, ["2026-01-20"]),
        )
        ant.loc[ant["STATUS_MC"] == "PAGO", "DATA_STATUS_PAGAMENTO"] = pd.NaT
        ant = _fechar(ant, y=Y_ANT)
        with pytest.raises(ValueError, match="DATA_STATUS_PAGAMENTO"):
            prever_pagamentos(_atual_referencia(), ant, Y_ATUAL, HOJE)

    def test_atual_sem_status_final_levanta(self):
        with pytest.raises(ValueError, match="STATUS_FINAL"):
            prever_pagamentos(
                _linhas(3, cad="2026-11-15"), _ant_basica(), Y_ATUAL, HOJE
            )


@pytest.mark.unit
class TestPreverPagamentosCurvaCondicional:
    """A curva so distribui o que a anterior pagou APOS a mesma data."""

    def _ant(self):
        pgtos = (
            ["2026-01-20"] * 6      # jan: antes do corte (10/02/2026)
            + ["2026-02-10"] * 4    # exatamente no corte: nao conta (> corte)
            + ["2026-02-20"] * 6    # fev apos o corte
            + ["2026-03-15"] * 2    # mar-abr
        )
        n = len(pgtos)
        return _fechar(_juntar(
            _safra_ant("2025-11-15", 200, n, pgtos),
            _safra_ant("2025-12-15", 200, n, pgtos),
        ), y=Y_ANT)

    def _prever(self, hoje):
        atual = _fechar(_linhas(
            100, cad="2027-01-05", status="ABERTO", valor=1000.0
        ), hoje=hoje)
        return prever_pagamentos(atual, self._ant(), Y_ATUAL, hoje)

    def test_pagos_ja_ocorridos_nao_recebem_fracao(self):
        p = self._prever(date(2027, 2, 10))
        dist = p["por_mes_pagamento"].set_index("balde")
        assert BALDE_JAN not in dist.index
        assert dist.loc[BALDE_FEV, "fracao_qtd"] == pytest.approx(6 / 8)
        assert dist.loc[BALDE_MAR_ABR, "fracao_qtd"] == pytest.approx(2 / 8)

    def test_em_dezembro_a_curva_inclui_janeiro(self):
        p = self._prever(HOJE)
        dist = p["por_mes_pagamento"].set_index("balde")
        assert dist.loc[BALDE_JAN, "fracao_qtd"] == pytest.approx(6 / 18)
        assert dist.loc[BALDE_FEV, "fracao_qtd"] == pytest.approx(10 / 18)

    def test_fracoes_somam_um_e_distribuicao_fecha_com_o_restante(self):
        p = self._prever(date(2027, 2, 10))
        dist = p["por_mes_pagamento"]
        assert list(dist.columns) == COLS_DISTRIBUICAO
        assert dist["fracao_qtd"].sum() == pytest.approx(1.0)
        assert dist["fracao_valor"].sum() == pytest.approx(1.0)
        assert dist["qtd_central"].sum() == pytest.approx(
            p["restante_qtd_central"]
        )
        assert dist["qtd_min"].sum() == pytest.approx(p["restante_qtd_min"])
        assert dist["qtd_max"].sum() == pytest.approx(p["restante_qtd_max"])
        assert dist["valor_max"].sum() == pytest.approx(
            p["restante_valor_max"]
        )

    def test_rotulos_dos_baldes(self):
        p = self._prever(HOJE)
        rot = dict(zip(p["por_mes_pagamento"]["balde"],
                       p["por_mes_pagamento"]["rotulo"]))
        assert rot[BALDE_JAN] == "01/2027"
        assert rot[BALDE_FEV] == "02/2027"
        assert rot[BALDE_MAR_ABR] == "03–04/2027"

    def test_sem_pago_apos_o_corte_distribuicao_vazia(self):
        # Hoje em maio: corte 30/04; todos os pagos da anterior sao antes.
        atual = _fechar(_linhas(
            100, cad="2027-01-05", status="ABERTO", valor=1000.0
        ), hoje=date(2027, 4, 30))
        p = prever_pagamentos(atual, self._ant(), Y_ATUAL, date(2027, 4, 30))
        assert p["por_mes_pagamento"].empty
        assert p["restante_qtd_max"] > 0

    def test_pagos_sem_valor_caem_na_curva_de_quantidade(self):
        # Pagos com R$ 0 (curva de valor indefinida) e cancelados com
        # valor: conversao em R$ = 0, definida; a curva de valor usa a de qtd.
        def safra(cad):
            s = _safra_ant(cad, 200, 40, _pgtos_curva(40), valor=1000.0)
            s.loc[s["STATUS_MC"] == "PAGO", "VALOR"] = 0.0
            return s

        ant = _fechar(
            _juntar(safra("2025-11-15"), safra("2025-12-15")), y=Y_ANT
        )
        atual = _fechar(_linhas(
            50, cad="2026-11-20", status="ABERTO", valor=10.0
        ))
        p = prever_pagamentos(atual, ant, Y_ATUAL, HOJE)
        dist = p["por_mes_pagamento"]
        assert dist["fracao_valor"].sum() == pytest.approx(1.0)
        pd.testing.assert_series_equal(
            dist["fracao_valor"], dist["fracao_qtd"], check_names=False
        )

    def test_anterior_inteira_sem_valor_usa_fallback_de_qtd(self):
        # Regressao (07/12/2026): safra relevante sem valor deixava
        # conversao_valor NaN e caia em None -> TypeError. Agora cai em
        # cv_tot, que sem valor nenhum na base e a conversao total de
        # qtd: (80 + 60) / 400 = 35%.
        ant = _fechar(_juntar(
            _safra_ant("2025-11-15", 200, 80, ["2026-01-20"], valor=0.0),
            _safra_ant("2025-12-15", 200, 60, ["2026-01-20"], valor=0.0),
        ), y=Y_ANT)
        atual = _fechar(_linhas(
            50, cad="2026-11-20", status="ABERTO", valor=10.0
        ))
        p = prever_pagamentos(atual, ant, Y_ATUAL, HOJE)
        # 50 abertos x R$ 10 = R$ 500 digitados; 500 x 35% = R$ 175.
        assert p["restante_valor_central"] == pytest.approx(175.0)
        assert p["restante_valor_min"] == pytest.approx(175.0)
        assert p["restante_valor_max"] == pytest.approx(175.0)


@pytest.mark.unit
class TestPreverPagamentosCenarioReferencia:
    """Retrato real de 07/12/2026 montado sinteticamente.

    Derivacao (qtd): conversoes das safras relevantes 11/2025 = 127/346 =
    36,71%, 12/2025 = 276/792 = 34,85%, 01/2026 = 520/1.552 = 33,51%
    (10/2025 = 46 digitados e 1 pago fica de fora). Digitados do escopo:
    nov 1.139, dez 282 (total 1.421).
      min     = 1.421 * 33,51% = 476,1
      central = 1.139 * 36,71% + 282 * 34,85% = 516,3
      max     = 1.421 * 36,71% = 521,6
    Pagos atuais = 0 e abertos = 1.008 (clamp nao atua) -> restante =
    final = 476–522. VALOR constante (R$ 1.000), entao as conversoes em R$
    coincidem com as de qtd; a distribuicao de valores real nao e testada.
    """

    def test_o_cenario_tem_as_contagens_do_retrato(self):
        t_ant = totais_funil(_anterior_referencia())
        assert (t_ant["digitados_qtd"], t_ant["pagos_qtd"]) == (2736, 924)
        t_at = totais_funil(_atual_referencia())
        assert t_at["digitados_qtd"] == 1421
        assert t_at["pagos_qtd"] == 0
        assert t_at["abertos_qtd"] == 1008
        f = funil_por_safra(_atual_referencia()).set_index("rotulo_safra")
        assert (f.loc["11/2026", "digitados_qtd"],
                f.loc["12/2026", "digitados_qtd"]) == (1139, 282)

    def test_faixa_476_a_522(self):
        p = prever_pagamentos(
            _atual_referencia(), _anterior_referencia(), Y_ATUAL, HOJE
        )
        assert p["safras_base"] == ["11/2025", "12/2025", "01/2026"]
        assert p["restante_qtd_min"] == pytest.approx(476.1, abs=0.5)
        assert p["restante_qtd_central"] == pytest.approx(516.3, abs=0.5)
        assert p["restante_qtd_max"] == pytest.approx(521.6, abs=0.5)
        assert 476 <= p["final_qtd_min"] < p["final_qtd_max"] <= 522
        assert p["pagos_qtd"] == 0
        assert p["abertos_qtd"] == 1008

    def test_faixa_em_valor_acompanha_a_de_qtd_com_valor_constante(self):
        p = prever_pagamentos(
            _atual_referencia(), _anterior_referencia(), Y_ATUAL, HOJE
        )
        assert p["restante_valor_min"] == pytest.approx(
            p["restante_qtd_min"] * 1000.0, rel=1e-6
        )
        assert p["restante_valor_max"] == pytest.approx(
            p["restante_qtd_max"] * 1000.0, rel=1e-6
        )

    def test_curva_41_jan_55_fev(self):
        p = prever_pagamentos(
            _atual_referencia(), _anterior_referencia(), Y_ATUAL, HOJE
        )
        dist = p["por_mes_pagamento"].set_index("balde")
        assert dist["fracao_qtd"].sum() == pytest.approx(1.0)
        assert dist.loc[BALDE_JAN, "fracao_qtd"] == pytest.approx(0.41, abs=0.01)
        assert dist.loc[BALDE_FEV, "fracao_qtd"] == pytest.approx(0.55, abs=0.01)
        assert dist.loc[BALDE_MAR_ABR, "fracao_qtd"] == pytest.approx(
            0.04, abs=0.01
        )

    def test_conversoes_de_referencia(self):
        p = prever_pagamentos(
            _atual_referencia(), _anterior_referencia(), Y_ATUAL, HOJE
        )
        assert p["conversao_ref_qtd_min"] == pytest.approx(520 / 1552)
        assert p["conversao_ref_qtd_max"] == pytest.approx(127 / 346)
        assert p["conversao_ref_qtd_total"] == pytest.approx(924 / 2736)

    def test_outubro_pequeno_na_atual_usa_conversao_total(self):
        # Safra 10/2026 do escopo casa com 10/2025 (46 digitados): nao
        # emprestaria 1/46 = 2%; usa a total (33,8%).
        atual = _fechar(_juntar(
            _atual_referencia(),
            _fechar(
                _linhas(100, cad="2026-10-20", status="ABERTO", valor=1000.0)
            ),
        ))
        p = prever_pagamentos(
            atual, _anterior_referencia(), Y_ATUAL, HOJE
        )
        esperado = 516.3 + 100 * 924 / 2736
        assert p["restante_qtd_central"] == pytest.approx(esperado, abs=0.5)
        assert p["conversao_ref_qtd_min"] == pytest.approx(520 / 1552)
