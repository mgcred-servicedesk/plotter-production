"""
Testes da Margem Complementar (MC) — consignado BMG sazonal.

Cobre ``mascara_margem_complementar``, a parcela "dos quais MC" em
``calcular_kpis_analise`` / ``calcular_kpis_cancelados`` /
``calcular_assertividade_consultores`` (``kpis/gerais.py``) e
``separar_margem_complementar`` (``kpis/produtos.py``). Regras em
``docs/agents/business-rules.md`` § "Margem Complementar (temporada)".

Foco nos mecanismos: critério da máscara (SUBTIPO OU flag), exclusão de
não-líquidos, precedência da Portabilidade e inalterância dos totais.
"""
import numpy as np
import pandas as pd
import pytest

from src.config.settings import PACK_LABEL_AGREGADO, PACK_SPLIT_LABELS
from src.dashboard.kpis.gerais import (
    COL_FLAG_MARGEM_COMPLEMENTAR,
    SUBTIPO_MARGEM_COMPLEMENTAR,
    calcular_assertividade_consultores,
    calcular_kpis_analise,
    calcular_kpis_cancelados,
    mascara_margem_complementar,
)
from src.dashboard.kpis.produtos import (
    COL_PRODUTO_DETALHADO,
    ROTULO_MARGEM_COMPLEMENTAR,
    ROTULO_PORTABILIDADE,
    adicionar_produto_detalhado,
    separar_margem_complementar,
    separar_portabilidade,
)

MC = SUBTIPO_MARGEM_COMPLEMENTAR


@pytest.mark.unit
class TestMascaraMargemComplementar:
    def test_subtipo_exato(self):
        df = pd.DataFrame({"SUBTIPO": [MC, "NOVO", "REFIN"]})
        assert mascara_margem_complementar(df).tolist() == [
            True, False, False,
        ]

    def test_subtipo_com_espacos_e_minusculas(self):
        df = pd.DataFrame({
            "SUBTIPO": [
                "  margem complementar ", "Margem Complementar", "MARGEM",
            ],
        })
        assert mascara_margem_complementar(df).tolist() == [
            True, True, False,
        ]

    def test_subtipo_nan_nao_e_mc(self):
        df = pd.DataFrame({"SUBTIPO": [None, np.nan, MC]})
        assert mascara_margem_complementar(df).tolist() == [
            False, False, True,
        ]

    def test_flag_sem_subtipo(self):
        df = pd.DataFrame({COL_FLAG_MARGEM_COMPLEMENTAR: [True, False]})
        assert mascara_margem_complementar(df).tolist() == [True, False]

    def test_flag_nan_e_falso(self):
        df = pd.DataFrame({
            COL_FLAG_MARGEM_COMPLEMENTAR: pd.array(
                [True, None, False], dtype="object"
            ),
        })
        assert mascara_margem_complementar(df).tolist() == [
            True, False, False,
        ]

    def test_ou_entre_subtipo_e_flag(self):
        # Linha 0 so SUBTIPO, linha 1 so flag, linha 2 nenhum, 3 ambos.
        df = pd.DataFrame({
            "SUBTIPO": [MC, "NOVO", "NOVO", MC],
            COL_FLAG_MARGEM_COMPLEMENTAR: [False, True, False, True],
        })
        assert mascara_margem_complementar(df).tolist() == [
            True, True, False, True,
        ]

    def test_sem_nenhuma_coluna_tudo_falso(self):
        df = pd.DataFrame({"VALOR": [1.0, 2.0, 3.0]})
        m = mascara_margem_complementar(df)
        assert m.tolist() == [False, False, False]
        assert m.dtype == bool

    def test_frame_vazio(self):
        m = mascara_margem_complementar(pd.DataFrame({"SUBTIPO": []}))
        assert len(m) == 0

    def test_indice_nao_padrao_alinha(self):
        # Indice de um frame ja filtrado: a mascara precisa herdar o indice
        # (senao `df[mask]` desalinha ou levanta).
        df = pd.DataFrame(
            {"SUBTIPO": ["NOVO", MC, "NOVO", MC]}, index=[10, 20, 30, 40]
        )
        sub = df.loc[[20, 30, 40]]
        m = mascara_margem_complementar(sub)
        assert m.index.tolist() == [20, 30, 40]
        assert sub[m].index.tolist() == [20, 40]


@pytest.mark.unit
class TestKpisAnaliseMC:
    def _df_analise(self, subtipos):
        return pd.DataFrame({
            "VALOR": [100.0, 200.0, 300.0, 400.0][: len(subtipos)],
            "SUBTIPO": subtipos,
        })

    def test_parcela_mc_dentro_do_total(self):
        df_analise = self._df_analise([MC, "NOVO", MC, "REFIN"])
        df = pd.DataFrame({"VALOR": [1000.0]})
        r = calcular_kpis_analise(df_analise, df, 10)
        assert r["valor_analise_mc"] == pytest.approx(400.0)  # 100 + 300
        assert r["qtd_analise_mc"] == 2
        # Total continua com a MC dentro.
        assert r["valor_analise"] == pytest.approx(1000.0)
        assert r["qtd_analise"] == 4

    def test_chaves_existentes_inalteradas_com_e_sem_mc(self):
        df = pd.DataFrame({"VALOR": [1000.0, 500.0]})
        com_mc = self._df_analise([MC, "NOVO", MC, "REFIN"])
        sem_mc = self._df_analise(["NOVO", "NOVO", "NOVO", "REFIN"])
        r_com = calcular_kpis_analise(com_mc, df, 10)
        r_sem = calcular_kpis_analise(sem_mc, df, 10)
        for chave in (
            "valor_analise",
            "qtd_analise",
            "ticket_medio_analise",
            "media_diaria_analise",
            "variacao_analise",
        ):
            assert r_com[chave] == pytest.approx(r_sem[chave]), chave
        assert r_sem["valor_analise_mc"] == 0
        assert r_sem["qtd_analise_mc"] == 0

    def test_sem_criterio_zera_mc(self):
        df_analise = pd.DataFrame({"VALOR": [100.0, 200.0]})
        r = calcular_kpis_analise(df_analise, pd.DataFrame({"VALOR": [1.0]}), 5)
        assert r["valor_analise_mc"] == 0
        assert r["qtd_analise_mc"] == 0
        assert r["valor_analise"] == pytest.approx(300.0)

    def test_via_flag(self):
        df_analise = pd.DataFrame({
            "VALOR": [100.0, 200.0],
            COL_FLAG_MARGEM_COMPLEMENTAR: [False, True],
        })
        r = calcular_kpis_analise(df_analise, pd.DataFrame({"VALOR": [1.0]}), 5)
        assert r["valor_analise_mc"] == pytest.approx(200.0)
        assert r["qtd_analise_mc"] == 1

    def test_vazio_traz_chaves_mc(self):
        r = calcular_kpis_analise(
            pd.DataFrame(), pd.DataFrame({"VALOR": [1.0]}), 5
        )
        assert r["valor_analise_mc"] == 0
        assert r["qtd_analise_mc"] == 0


@pytest.mark.unit
class TestKpisCanceladosMC:
    def test_parcela_mc_so_sobre_liquidos(self):
        df_canc = pd.DataFrame({
            "VALOR": [100.0, 200.0, 300.0, 400.0, 500.0],
            "SUBTIPO": [MC, MC, MC, "NOVO", MC],
            "CLASSIFICACAO": [
                "liquido", "redigitada", "recuperada", "liquido", "liquido",
            ],
        })
        r = calcular_kpis_cancelados(
            df_canc, pd.DataFrame({"VALOR": [1.0]}), pd.DataFrame()
        )
        # Liquidos MC: 100 e 500. Redigitada/recuperada MC ficam fora.
        assert r["valor_cancelados_mc"] == pytest.approx(600.0)
        assert r["qtd_cancelados_mc"] == 2
        # Total liquido (com MC dentro): 100 + 400 + 500.
        assert r["valor_cancelados"] == pytest.approx(1000.0)
        assert r["qtd_cancelados"] == 3
        assert r["qtd_redigitadas"] == 1
        assert r["qtd_recuperadas"] == 1

    def test_mc_nao_liquida_nao_entra(self):
        df_canc = pd.DataFrame({
            "VALOR": [100.0, 200.0],
            "SUBTIPO": [MC, MC],
            "CLASSIFICACAO": ["redigitada", "recuperada"],
        })
        r = calcular_kpis_cancelados(
            df_canc, pd.DataFrame({"VALOR": [1.0]}), pd.DataFrame()
        )
        assert r["valor_cancelados_mc"] == 0
        assert r["qtd_cancelados_mc"] == 0

    def test_sem_classificacao_tudo_liquido(self):
        df_canc = pd.DataFrame({
            "VALOR": [100.0, 200.0], "SUBTIPO": [MC, "NOVO"],
        })
        r = calcular_kpis_cancelados(
            df_canc, pd.DataFrame({"VALOR": [1.0]}), pd.DataFrame()
        )
        assert r["valor_cancelados_mc"] == pytest.approx(100.0)
        assert r["qtd_cancelados_mc"] == 1

    def test_chaves_existentes_inalteradas_com_e_sem_mc(self):
        base = {
            "VALOR": [100.0, 200.0, 300.0],
            "CLASSIFICACAO": ["liquido", "redigitada", "liquido"],
        }
        com_mc = pd.DataFrame({**base, "SUBTIPO": [MC, MC, "NOVO"]})
        sem_mc = pd.DataFrame({**base, "SUBTIPO": ["NOVO", "NOVO", "NOVO"]})
        df = pd.DataFrame({"VALOR": [1.0, 2.0]})
        df_analise = pd.DataFrame({"VALOR": [5.0]})
        r_com = calcular_kpis_cancelados(com_mc, df, df_analise)
        r_sem = calcular_kpis_cancelados(sem_mc, df, df_analise)
        for chave in (
            "valor_cancelados", "qtd_cancelados", "indice_perda",
            "qtd_bruto", "qtd_redigitadas", "qtd_recuperadas",
        ):
            assert r_com[chave] == pytest.approx(r_sem[chave]), chave

    def test_vazio_traz_chaves_mc(self):
        r = calcular_kpis_cancelados(
            pd.DataFrame(), pd.DataFrame({"VALOR": [1.0]}), pd.DataFrame()
        )
        assert r["valor_cancelados_mc"] == 0
        assert r["qtd_cancelados_mc"] == 0


@pytest.mark.unit
class TestAssertividadeMC:
    def _fontes(self):
        # Pagas: A=2 (1 MC), B=1 (MC)
        df = pd.DataFrame({
            "CONSULTOR": ["A", "A", "B"],
            "VALOR": [1.0, 1.0, 1.0],
            "SUBTIPO": [MC, "NOVO", MC],
        })
        # Analise: A=1 (MC)
        df_analise = pd.DataFrame({
            "CONSULTOR": ["A"], "VALOR": [1.0], "SUBTIPO": [MC],
        })
        # Cancelados: A redigitada MC, A liquido NOVO, B liquido MC
        df_canc = pd.DataFrame({
            "CONSULTOR": ["A", "A", "B"],
            "VALOR": [1.0, 1.0, 1.0],
            "SUBTIPO": [MC, "NOVO", MC],
            "CLASSIFICACAO": ["redigitada", "liquido", "liquido"],
        })
        return df_canc, df, df_analise

    def test_contagens_mc_por_consultor_e_org(self):
        r = calcular_assertividade_consultores(*self._fontes())
        por = r["por_consultor"].set_index("CONSULTOR")
        # A: MC = 1 paga + 1 analise + 1 cancelada = 3; redig MC = 1
        assert por.loc["A", "total_propostas_mc"] == 3
        assert por.loc["A", "redigitadas_mc"] == 1
        # B: MC = 1 paga + 1 cancelada = 2; redig MC = 0
        assert por.loc["B", "total_propostas_mc"] == 2
        assert por.loc["B", "redigitadas_mc"] == 0
        assert r["total_propostas_mc"] == 5
        assert r["total_redigitadas_mc"] == 1

    def test_mc_e_subconjunto_e_formula_inalterada(self):
        com_mc = calcular_assertividade_consultores(*self._fontes())
        df_canc, df, df_analise = self._fontes()
        sem = [f.assign(SUBTIPO="NOVO") for f in (df_canc, df, df_analise)]
        sem_mc = calcular_assertividade_consultores(*sem)
        assert com_mc["total_propostas"] == sem_mc["total_propostas"]
        assert com_mc["total_redigitadas"] == sem_mc["total_redigitadas"]
        assert com_mc["assertividade_org"] == pytest.approx(
            sem_mc["assertividade_org"]
        )
        a = com_mc["por_consultor"].set_index("CONSULTOR")
        b = sem_mc["por_consultor"].set_index("CONSULTOR")
        for col in ("total_propostas", "redigitadas", "assertividade"):
            pd.testing.assert_series_equal(a[col], b[col].loc[a.index])
        assert (a["total_propostas_mc"] <= a["total_propostas"]).all()
        assert (a["redigitadas_mc"] <= a["redigitadas"]).all()
        assert (b["total_propostas_mc"] == 0).all()
        assert sem_mc["total_propostas_mc"] == 0
        # Formula: A = (1 - 1/5) * 100
        assert a.loc["A", "assertividade"] == pytest.approx(80.0)

    def test_supervisores_excluidos_tambem_do_mc(self):
        df_canc, df, df_analise = self._fontes()
        sup = pd.DataFrame({"SUPERVISOR": ["a"]})  # match normalizado
        r = calcular_assertividade_consultores(
            df_canc, df, df_analise, df_supervisores=sup
        )
        assert r["por_consultor"]["CONSULTOR"].tolist() == ["B"]
        assert r["total_propostas"] == 2
        assert r["total_propostas_mc"] == 2
        assert r["total_redigitadas_mc"] == 0

    def test_frame_vazio_traz_colunas_mc(self):
        r = calcular_assertividade_consultores(
            pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
        )
        assert r["por_consultor"].empty
        assert "total_propostas_mc" in r["por_consultor"].columns
        assert "redigitadas_mc" in r["por_consultor"].columns
        assert r["total_propostas_mc"] == 0
        assert r["total_redigitadas_mc"] == 0

    def test_fontes_sem_criterio_zeram_mc(self):
        df = pd.DataFrame({"CONSULTOR": ["A", "A"], "VALOR": [1.0, 1.0]})
        r = calcular_assertividade_consultores(
            pd.DataFrame(), df, pd.DataFrame()
        )
        assert r["total_propostas"] == 2
        assert r["total_propostas_mc"] == 0
        assert r["por_consultor"]["total_propostas_mc"].tolist() == [0]


def _df_produtos():
    """Frame ja passado por adicionar_produto_detalhado."""
    df = pd.DataFrame({
        "VALOR": [100.0, 200.0, 300.0, 400.0, 500.0, 600.0],
        "grupo_dashboard": [
            "CONSIGNADO", "CONSIGNADO", "CONSIGNADO",
            "CNC", "PACK", "CLT",
        ],
        "categoria_codigo": [
            "CONSIG_BMG", "CONSIG_BMG", "PORTABILIDADE",
            "CNC", "FGTS", "CLT",
        ],
        "SUBTIPO": [MC, "NOVO", MC, MC, MC, "NOVO"],
    })
    return adicionar_produto_detalhado(df)


@pytest.mark.unit
class TestSepararMargemComplementar:
    def test_so_consignado_vira_mc(self):
        out = separar_margem_complementar(_df_produtos())
        # Linha 0: CONSIGNADO + MC -> MARGEM COMPL.
        assert out[COL_PRODUTO_DETALHADO].iloc[0] == ROTULO_MARGEM_COMPLEMENTAR
        # Linha 1: CONSIGNADO nao-MC permanece.
        assert out[COL_PRODUTO_DETALHADO].iloc[1] == "CONSIGNADO"
        # Linhas 3 (CNC) e 4 (PACK/FGTS) com SUBTIPO MC nao sao puxadas.
        assert out[COL_PRODUTO_DETALHADO].iloc[3] == "CNC"
        assert out[COL_PRODUTO_DETALHADO].iloc[4] == "FGTS"
        assert out[COL_PRODUTO_DETALHADO].iloc[5] == "CLT"

    def test_portabilidade_tem_precedencia(self):
        out = separar_margem_complementar(_df_produtos())
        # Linha 2 e MC e PORTABILIDADE (ainda rotulada CONSIGNADO): fica
        # fora da MC.
        assert out[COL_PRODUTO_DETALHADO].iloc[2] == "CONSIGNADO"
        port_depois = separar_portabilidade(out)
        assert port_depois[COL_PRODUTO_DETALHADO].iloc[2] == (
            ROTULO_PORTABILIDADE
        )

    def test_ordem_com_separar_portabilidade_nao_importa(self):
        df = _df_produtos()
        a = separar_portabilidade(separar_margem_complementar(df))
        b = separar_margem_complementar(separar_portabilidade(df))
        pd.testing.assert_frame_equal(a, b)
        assert a[COL_PRODUTO_DETALHADO].tolist() == [
            ROTULO_MARGEM_COMPLEMENTAR,
            "CONSIGNADO",
            ROTULO_PORTABILIDADE,
            "CNC",
            "FGTS",
            "CLT",
        ]

    def test_via_flag_sem_subtipo(self):
        df = _df_produtos().drop(columns=["SUBTIPO"])
        df[COL_FLAG_MARGEM_COMPLEMENTAR] = [
            True, False, False, False, False, False,
        ]
        out = separar_margem_complementar(df)
        assert out[COL_PRODUTO_DETALHADO].tolist()[:2] == [
            ROTULO_MARGEM_COMPLEMENTAR, "CONSIGNADO",
        ]

    def test_sem_produto_detalhado_copia_inalterada(self):
        df = _df_produtos().drop(columns=[COL_PRODUTO_DETALHADO])
        out = separar_margem_complementar(df)
        pd.testing.assert_frame_equal(out, df)
        assert out is not df

    def test_sem_criterio_copia_inalterada(self):
        df = _df_produtos().drop(columns=["SUBTIPO"])
        out = separar_margem_complementar(df)
        pd.testing.assert_frame_equal(out, df)
        assert out is not df

    def test_nao_muta_entrada(self):
        df = _df_produtos()
        antes = df.copy(deep=True)
        separar_margem_complementar(df)
        pd.testing.assert_frame_equal(df, antes)

    def test_sem_categoria_codigo_ainda_separa(self):
        df = _df_produtos().drop(columns=["categoria_codigo"])
        out = separar_margem_complementar(df)
        assert out[COL_PRODUTO_DETALHADO].iloc[0] == ROTULO_MARGEM_COMPLEMENTAR

    def test_soma_por_produto_inalterada(self):
        df = _df_produtos()
        out = separar_margem_complementar(df)
        antes = df.groupby(COL_PRODUTO_DETALHADO)["VALOR"].sum()
        depois = out.groupby(COL_PRODUTO_DETALHADO)["VALOR"].sum()
        # Total geral identico.
        assert depois.sum() == pytest.approx(antes.sum())
        # CONSIGNADO antigo = CONSIGNADO + MARGEM COMPL. novos.
        assert antes["CONSIGNADO"] == pytest.approx(
            depois["CONSIGNADO"] + depois[ROTULO_MARGEM_COMPLEMENTAR]
        )
        assert depois[ROTULO_MARGEM_COMPLEMENTAR] == pytest.approx(100.0)
        # Demais produtos intactos.
        for prod in ("CNC", "FGTS", "CLT"):
            assert depois[prod] == pytest.approx(antes[prod])

    def test_rotulo_nao_colide(self):
        existentes = {
            "CNC", "SAQUE", "CLT", "CONSIGNADO", "PACK",
            ROTULO_PORTABILIDADE, PACK_LABEL_AGREGADO,
            *PACK_SPLIT_LABELS.values(),
        }
        assert ROTULO_MARGEM_COMPLEMENTAR == "MARGEM COMPL."
        assert ROTULO_MARGEM_COMPLEMENTAR not in existentes
