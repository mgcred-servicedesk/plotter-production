"""
Testes da Margem Complementar (MC) — consignado BMG sazonal.

Cobre ``mascara_margem_complementar``, ``excluir_margem_complementar`` e a
exclusão da MC do pipeline geral (decisão de 10/12/2026, que supera a de
07/12): ``calcular_kpis_analise`` / ``calcular_kpis_cancelados`` (chaves
principais sem MC; ``*_mc`` = parte excluída), ``calcular_assertividade_
consultores`` e ``calcular_oportunidades_perdidas`` (sem MC). Regras em
``docs/agents/business-rules.md`` § "Margem Complementar (temporada)".

Foco nos mecanismos: critério da máscara (SUBTIPO OU flag), exclusão em
cada componente (pagos inclusive nos denominadores), parte excluída na
mesma base (líquidos) e idempotência.
"""
import numpy as np
import pandas as pd
import pytest

from src.dashboard.kpis.gerais import (
    COL_FLAG_MARGEM_COMPLEMENTAR,
    SUBTIPO_MARGEM_COMPLEMENTAR,
    calcular_assertividade_consultores,
    calcular_kpis_analise,
    calcular_kpis_cancelados,
    calcular_oportunidades_perdidas,
    excluir_margem_complementar,
    mascara_margem_complementar,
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
class TestExcluirMargemComplementar:
    def test_remove_so_mc_preservando_indice(self):
        df = pd.DataFrame({
            "VALOR": [100.0, 200.0, 300.0, 400.0],
            "SUBTIPO": [MC, "NOVO", " margem complementar ", "REFIN"],
        })
        out = excluir_margem_complementar(df)
        assert out["SUBTIPO"].tolist() == ["NOVO", "REFIN"]
        assert out.index.tolist() == [1, 3]
        assert out["VALOR"].sum() == pytest.approx(600.0)

    def test_via_flag_sem_subtipo(self):
        df = pd.DataFrame({
            "VALOR": [1.0, 2.0, 3.0],
            COL_FLAG_MARGEM_COMPLEMENTAR: [True, False, None],
        })
        out = excluir_margem_complementar(df)
        # Flag nula e falsa: a linha fica.
        assert out["VALOR"].tolist() == [2.0, 3.0]

    def test_ou_entre_subtipo_e_flag(self):
        df = pd.DataFrame({
            "VALOR": [1.0, 2.0, 3.0, 4.0],
            "SUBTIPO": [MC, "NOVO", "NOVO", MC],
            COL_FLAG_MARGEM_COMPLEMENTAR: [False, True, False, True],
        })
        assert excluir_margem_complementar(df)["VALOR"].tolist() == [3.0]

    def test_df_vazio_sem_colunas(self):
        df = pd.DataFrame()
        out = excluir_margem_complementar(df)
        assert out.empty
        assert list(out.columns) == []
        assert out is not df

    def test_df_vazio_com_colunas_mantem_colunas(self):
        df = pd.DataFrame({
            "VALOR": pd.Series(dtype=float), "SUBTIPO": pd.Series(dtype=str),
        })
        out = excluir_margem_complementar(df)
        assert out.empty
        assert list(out.columns) == ["VALOR", "SUBTIPO"]

    def test_sem_coluna_de_criterio_nao_perde_linhas(self):
        df = pd.DataFrame({"VALOR": [1.0, 2.0, 3.0]}, index=[7, 8, 9])
        out = excluir_margem_complementar(df)
        pd.testing.assert_frame_equal(out, df)
        assert out is not df

    def test_todo_mc_vira_vazio_com_colunas_e_dtypes(self):
        df = pd.DataFrame({
            "VALOR": [10.0, 20.0], "SUBTIPO": [MC, MC], "QTD": [1, 2],
        })
        out = excluir_margem_complementar(df)
        assert out.empty
        assert list(out.columns) == ["VALOR", "SUBTIPO", "QTD"]
        assert out.dtypes.equals(df.dtypes)
        assert out["VALOR"].sum() == 0

    def test_nao_muta_entrada(self):
        df = pd.DataFrame({"VALOR": [1.0, 2.0], "SUBTIPO": [MC, "NOVO"]})
        antes = df.copy(deep=True)
        out = excluir_margem_complementar(df)
        out["VALOR"] = 999.0
        pd.testing.assert_frame_equal(df, antes)

    def test_complementar_da_mascara(self):
        df = pd.DataFrame({
            "VALOR": [1.0, 2.0, 3.0, 4.0, 5.0],
            "SUBTIPO": [MC, "NOVO", MC, None, "REFIN"],
        })
        sem = excluir_margem_complementar(df)
        so_mc = df[mascara_margem_complementar(df)]
        assert len(sem) + len(so_mc) == len(df)
        assert set(sem.index).isdisjoint(so_mc.index)


@pytest.mark.unit
class TestKpisAnaliseMC:
    """Chaves principais SEM MC; ``*_mc`` = MC excluida do total."""

    def _df_analise(self, subtipos):
        return pd.DataFrame({
            "VALOR": [100.0, 200.0, 300.0, 400.0][: len(subtipos)],
            "SUBTIPO": subtipos,
        })

    def test_chaves_principais_sem_mc_e_parte_excluida(self):
        df_analise = self._df_analise([MC, "NOVO", MC, "REFIN"])
        df = pd.DataFrame({"VALOR": [1000.0], "SUBTIPO": ["NOVO"]})
        r = calcular_kpis_analise(df_analise, df, 10)
        # Sem MC: 200 + 400.
        assert r["valor_analise"] == pytest.approx(600.0)
        assert r["qtd_analise"] == 2
        assert r["ticket_medio_analise"] == pytest.approx(300.0)
        assert r["media_diaria_analise"] == pytest.approx(60.0)
        # digitado = 1000 + 600 -> media 160; 60 / 160 = 37,5%.
        assert r["variacao_analise"] == pytest.approx(37.5)
        # Parte excluida: 100 + 300.
        assert r["valor_analise_mc"] == pytest.approx(400.0)
        assert r["qtd_analise_mc"] == 2

    def test_denominador_da_variacao_exclui_mc_paga(self):
        df_analise = pd.DataFrame({"VALOR": [600.0], "SUBTIPO": ["NOVO"]})
        df = pd.DataFrame({
            "VALOR": [1000.0, 3000.0], "SUBTIPO": ["NOVO", MC],
        })
        r = calcular_kpis_analise(df_analise, df, 10)
        # Sem a MC paga: digitado = 1000 + 600 -> 60 / 160 = 37,5%.
        # Com ela seria 600 / 4600 = 13,04%.
        assert r["variacao_analise"] == pytest.approx(37.5)
        # MC paga nao e "MC excluida da analise".
        assert r["valor_analise_mc"] == 0
        assert r["qtd_analise_mc"] == 0

    def test_mc_paga_via_flag_tambem_sai_do_denominador(self):
        df_analise = pd.DataFrame({"VALOR": [600.0]})
        df = pd.DataFrame({
            "VALOR": [1000.0, 3000.0],
            COL_FLAG_MARGEM_COMPLEMENTAR: [False, True],
        })
        r = calcular_kpis_analise(df_analise, df, 10)
        assert r["variacao_analise"] == pytest.approx(37.5)

    def test_idempotente_com_frames_ja_sem_mc(self):
        df_analise = self._df_analise([MC, "NOVO", MC, "REFIN"])
        df = pd.DataFrame({
            "VALOR": [1000.0, 500.0, 250.0], "SUBTIPO": ["NOVO", MC, "REFIN"],
        })
        r_com = calcular_kpis_analise(df_analise, df, 10)
        r_pre = calcular_kpis_analise(
            excluir_margem_complementar(df_analise),
            excluir_margem_complementar(df),
            10,
        )
        for chave in (
            "valor_analise",
            "qtd_analise",
            "ticket_medio_analise",
            "media_diaria_analise",
            "variacao_analise",
        ):
            assert r_com[chave] == pytest.approx(r_pre[chave]), chave
        assert r_pre["valor_analise_mc"] == 0
        assert r_pre["qtd_analise_mc"] == 0
        assert r_com["qtd_analise_mc"] == 2

    def test_analise_toda_mc_zera_principais(self):
        df_analise = self._df_analise([MC, MC])
        df = pd.DataFrame({"VALOR": [1000.0], "SUBTIPO": ["NOVO"]})
        r = calcular_kpis_analise(df_analise, df, 10)
        assert r["valor_analise"] == 0
        assert r["qtd_analise"] == 0
        assert r["ticket_medio_analise"] == 0
        assert r["media_diaria_analise"] == 0
        assert r["variacao_analise"] == 0
        assert r["valor_analise_mc"] == pytest.approx(300.0)
        assert r["qtd_analise_mc"] == 2

    def test_sem_criterio_nada_e_excluido(self):
        df_analise = pd.DataFrame({"VALOR": [100.0, 200.0]})
        r = calcular_kpis_analise(df_analise, pd.DataFrame({"VALOR": [1.0]}), 5)
        assert r["valor_analise_mc"] == 0
        assert r["qtd_analise_mc"] == 0
        assert r["valor_analise"] == pytest.approx(300.0)
        assert r["qtd_analise"] == 2

    def test_via_flag(self):
        df_analise = pd.DataFrame({
            "VALOR": [100.0, 200.0],
            COL_FLAG_MARGEM_COMPLEMENTAR: [False, True],
        })
        r = calcular_kpis_analise(df_analise, pd.DataFrame({"VALOR": [1.0]}), 5)
        assert r["valor_analise"] == pytest.approx(100.0)
        assert r["qtd_analise"] == 1
        assert r["valor_analise_mc"] == pytest.approx(200.0)
        assert r["qtd_analise_mc"] == 1

    def test_ramo_sem_pagos_do_app(self):
        # app.py passa os pagos como frame vazio so com VALOR.
        df_analise = self._df_analise([MC, "NOVO"])
        sem_pagos = pd.DataFrame({"VALOR": pd.Series(dtype=float)})
        r = calcular_kpis_analise(df_analise, sem_pagos, 5)
        assert r["valor_analise"] == pytest.approx(200.0)
        assert r["variacao_analise"] == pytest.approx(100.0)
        assert r["valor_analise_mc"] == pytest.approx(100.0)

    def test_vazio_traz_chaves_mc(self):
        r = calcular_kpis_analise(
            pd.DataFrame(), pd.DataFrame({"VALOR": [1.0]}), 5
        )
        assert r["valor_analise_mc"] == 0
        assert r["qtd_analise_mc"] == 0


@pytest.mark.unit
class TestKpisCanceladosMC:
    """Card inteiro SEM MC; ``*_mc`` = MC liquida excluida."""

    def test_card_inteiro_sem_mc(self):
        df_canc = pd.DataFrame({
            "VALOR": [100.0, 200.0, 300.0, 400.0, 500.0, 600.0, 700.0],
            "SUBTIPO": [MC, MC, MC, "NOVO", MC, "NOVO", "NOVO"],
            "CLASSIFICACAO": [
                "liquido", "redigitada", "recuperada", "liquido", "liquido",
                "redigitada", "recuperada",
            ],
        })
        r = calcular_kpis_cancelados(
            df_canc, pd.DataFrame({"VALOR": [1.0]}), pd.DataFrame()
        )
        # Sem MC: 400 liquido, 600 redigitada, 700 recuperada.
        assert r["valor_cancelados"] == pytest.approx(400.0)
        assert r["qtd_cancelados"] == 1
        assert r["qtd_bruto"] == 3
        assert r["qtd_redigitadas"] == 1
        assert r["qtd_recuperadas"] == 1
        # MC liquida excluida: 100 + 500. Redigitada/recuperada MC fora.
        assert r["valor_cancelados_mc"] == pytest.approx(600.0)
        assert r["qtd_cancelados_mc"] == 2

    def test_indice_perda_sem_mc_em_todos_os_componentes(self):
        df_canc = pd.DataFrame({
            "VALOR": [10.0, 20.0],
            "SUBTIPO": ["NOVO", MC],
            "CLASSIFICACAO": ["liquido", "liquido"],
        })
        df = pd.DataFrame({
            "VALOR": [1.0, 1.0, 1.0, 1.0],
            "SUBTIPO": ["NOVO", "NOVO", MC, MC],
        })
        df_analise = pd.DataFrame({
            "VALOR": [1.0, 1.0, 1.0], "SUBTIPO": ["NOVO", MC, MC],
        })
        r = calcular_kpis_cancelados(df_canc, df, df_analise)
        # Sem MC: 1 / (2 pagos + 1 cancelado + 1 analise) = 25%.
        # Deixar a MC em qualquer componente muda o numero:
        # tudo com MC 2/9; so cancelados com MC 2/(2+2+1);
        # pagos com MC 1/(4+1+1); analise com MC 1/(2+1+3).
        assert r["indice_perda"] == pytest.approx(25.0)

    def test_mc_so_redigitada_ou_recuperada_nao_entra_em_nada(self):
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
        assert r["qtd_bruto"] == 0
        assert r["qtd_redigitadas"] == 0
        assert r["qtd_recuperadas"] == 0

    def test_sem_classificacao_tudo_liquido(self):
        df_canc = pd.DataFrame({
            "VALOR": [100.0, 200.0], "SUBTIPO": [MC, "NOVO"],
        })
        r = calcular_kpis_cancelados(
            df_canc, pd.DataFrame({"VALOR": [1.0]}), pd.DataFrame()
        )
        assert r["valor_cancelados"] == pytest.approx(200.0)
        assert r["qtd_cancelados"] == 1
        assert r["valor_cancelados_mc"] == pytest.approx(100.0)
        assert r["qtd_cancelados_mc"] == 1

    def test_cancelados_todos_mc_zeram_o_card(self):
        df_canc = pd.DataFrame({
            "VALOR": [100.0, 200.0],
            "SUBTIPO": [MC, MC],
            "CLASSIFICACAO": ["liquido", "liquido"],
        })
        r = calcular_kpis_cancelados(
            df_canc, pd.DataFrame({"VALOR": [1.0]}), pd.DataFrame()
        )
        assert r["valor_cancelados"] == 0
        assert r["qtd_cancelados"] == 0
        assert r["qtd_bruto"] == 0
        assert r["indice_perda"] == 0
        assert r["valor_cancelados_mc"] == pytest.approx(300.0)
        assert r["qtd_cancelados_mc"] == 2

    def test_idempotente_com_frames_ja_sem_mc(self):
        df_canc = pd.DataFrame({
            "VALOR": [100.0, 200.0, 300.0, 400.0],
            "SUBTIPO": [MC, MC, "NOVO", "NOVO"],
            "CLASSIFICACAO": ["liquido", "redigitada", "liquido", "recuperada"],
        })
        df = pd.DataFrame({"VALOR": [1.0, 2.0], "SUBTIPO": [MC, "NOVO"]})
        df_analise = pd.DataFrame({"VALOR": [5.0, 6.0], "SUBTIPO": ["NOVO", MC]})
        r_com = calcular_kpis_cancelados(df_canc, df, df_analise)
        r_pre = calcular_kpis_cancelados(
            excluir_margem_complementar(df_canc),
            excluir_margem_complementar(df),
            excluir_margem_complementar(df_analise),
        )
        for chave in (
            "valor_cancelados", "qtd_cancelados", "indice_perda",
            "qtd_bruto", "qtd_redigitadas", "qtd_recuperadas",
        ):
            assert r_com[chave] == pytest.approx(r_pre[chave]), chave
        assert r_pre["valor_cancelados_mc"] == 0
        assert r_pre["qtd_cancelados_mc"] == 0
        assert r_com["qtd_cancelados_mc"] == 1

    def test_vazio_traz_chaves_mc(self):
        r = calcular_kpis_cancelados(
            pd.DataFrame(), pd.DataFrame({"VALOR": [1.0]}), pd.DataFrame()
        )
        assert r["valor_cancelados_mc"] == 0
        assert r["qtd_cancelados_mc"] == 0


@pytest.mark.unit
class TestAssertividadeMC:
    """Sem MC nas tres fontes (pagas inclusive); sem colunas/chaves _mc."""

    COLUNAS = ["CONSULTOR", "total_propostas", "redigitadas", "assertividade"]
    CHAVES = {
        "assertividade_org", "total_redigitadas", "total_propostas",
        "por_consultor",
    }

    def _fontes(self):
        # Pagas: A = MC, NOVO, NOVO; B = MC, NOVO
        df = pd.DataFrame({
            "CONSULTOR": ["A", "A", "A", "B", "B"],
            "VALOR": [1.0] * 5,
            "SUBTIPO": [MC, "NOVO", "NOVO", MC, "NOVO"],
        })
        # Analise: A = MC, NOVO; B = MC
        df_analise = pd.DataFrame({
            "CONSULTOR": ["A", "A", "B"],
            "VALOR": [1.0] * 3,
            "SUBTIPO": [MC, "NOVO", MC],
        })
        # Cancelados: A = MC redig, NOVO redig, NOVO liq;
        # B = MC redig, MC liq, NOVO liq; C = so MC liq.
        df_canc = pd.DataFrame({
            "CONSULTOR": ["A", "A", "A", "B", "B", "B", "C"],
            "VALOR": [1.0] * 7,
            "SUBTIPO": [MC, "NOVO", "NOVO", MC, MC, "NOVO", MC],
            "CLASSIFICACAO": [
                "redigitada", "redigitada", "liquido",
                "redigitada", "liquido", "liquido", "liquido",
            ],
        })
        return df_canc, df, df_analise

    def test_sem_mc_nas_tres_fontes(self):
        r = calcular_assertividade_consultores(*self._fontes())
        por = r["por_consultor"].set_index("CONSULTOR")
        # A: 2 pagas + 1 analise + 2 canceladas = 5; 1 redigitada -> 80%.
        assert por.loc["A", "total_propostas"] == 5
        assert por.loc["A", "redigitadas"] == 1
        assert por.loc["A", "assertividade"] == pytest.approx(80.0)
        # B: 1 paga + 0 analise + 1 cancelada = 2; 0 redigitadas -> 100%.
        assert por.loc["B", "total_propostas"] == 2
        assert por.loc["B", "redigitadas"] == 0
        assert por.loc["B", "assertividade"] == pytest.approx(100.0)
        # C so tem MC: some da tabela.
        assert "C" not in por.index
        assert r["total_propostas"] == 7
        assert r["total_redigitadas"] == 1
        assert r["assertividade_org"] == pytest.approx((1 - 1 / 7) * 100)

    @pytest.mark.parametrize(
        "fonte", ["pagos", "analise", "cancelado_liquido", "redigitada"]
    )
    def test_mc_em_cada_fonte_nao_altera_resultado(self, fonte):
        df = pd.DataFrame({
            "CONSULTOR": ["A", "A"], "VALOR": [1.0, 1.0],
            "SUBTIPO": ["NOVO", "NOVO"],
        })
        df_analise = pd.DataFrame({
            "CONSULTOR": ["A"], "VALOR": [1.0], "SUBTIPO": ["NOVO"],
        })
        df_canc = pd.DataFrame({
            "CONSULTOR": ["A"], "VALOR": [1.0], "SUBTIPO": ["NOVO"],
            "CLASSIFICACAO": ["redigitada"],
        })
        base = calcular_assertividade_consultores(df_canc, df, df_analise)
        mc = {"CONSULTOR": ["A"], "VALOR": [1.0], "SUBTIPO": [MC]}
        if fonte == "pagos":
            df = pd.concat([df, pd.DataFrame(mc)], ignore_index=True)
        elif fonte == "analise":
            df_analise = pd.concat(
                [df_analise, pd.DataFrame(mc)], ignore_index=True
            )
        else:
            classif = "liquido" if fonte == "cancelado_liquido" else (
                "redigitada"
            )
            df_canc = pd.concat(
                [df_canc, pd.DataFrame({**mc, "CLASSIFICACAO": [classif]})],
                ignore_index=True,
            )
        r = calcular_assertividade_consultores(df_canc, df, df_analise)
        # A: 2 + 1 + 1 = 4; 1 redigitada -> 75%.
        assert r["total_propostas"] == base["total_propostas"] == 4
        assert r["total_redigitadas"] == base["total_redigitadas"] == 1
        assert r["assertividade_org"] == pytest.approx(75.0)
        pd.testing.assert_frame_equal(
            r["por_consultor"], base["por_consultor"]
        )

    def test_sem_colunas_nem_chaves_mc(self):
        r = calcular_assertividade_consultores(*self._fontes())
        assert list(r["por_consultor"].columns) == self.COLUNAS
        assert set(r) == self.CHAVES

    def test_frame_vazio_sem_colunas_nem_chaves_mc(self):
        r = calcular_assertividade_consultores(
            pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
        )
        assert r["por_consultor"].empty
        assert list(r["por_consultor"].columns) == self.COLUNAS
        assert set(r) == self.CHAVES

    def test_tudo_mc_cai_no_retorno_vazio(self):
        df_canc, df, df_analise = self._fontes()
        so_mc = [f.assign(SUBTIPO=MC) for f in (df_canc, df, df_analise)]
        r = calcular_assertividade_consultores(*so_mc)
        assert r["por_consultor"].empty
        assert r["total_propostas"] == 0
        assert r["assertividade_org"] == 100.0

    def test_idempotente_com_frames_ja_sem_mc(self):
        fontes = self._fontes()
        r_com = calcular_assertividade_consultores(*fontes)
        r_pre = calcular_assertividade_consultores(
            *[excluir_margem_complementar(f) for f in fontes]
        )
        assert r_com["total_propostas"] == r_pre["total_propostas"]
        assert r_com["total_redigitadas"] == r_pre["total_redigitadas"]
        pd.testing.assert_frame_equal(
            r_com["por_consultor"], r_pre["por_consultor"]
        )

    def test_supervisores_continuam_excluidos(self):
        df_canc, df, df_analise = self._fontes()
        sup = pd.DataFrame({"SUPERVISOR": ["a"]})  # match normalizado
        r = calcular_assertividade_consultores(
            df_canc, df, df_analise, df_supervisores=sup
        )
        assert r["por_consultor"]["CONSULTOR"].tolist() == ["B"]
        assert r["total_propostas"] == 2

    def test_fontes_sem_criterio_contam_tudo(self):
        df = pd.DataFrame({"CONSULTOR": ["A", "A"], "VALOR": [1.0, 1.0]})
        r = calcular_assertividade_consultores(
            pd.DataFrame(), df, pd.DataFrame()
        )
        assert r["total_propostas"] == 2


@pytest.mark.unit
class TestOportunidadesPerdidasMC:
    def _df(self):
        return pd.DataFrame({
            "VALOR": [1000.0, 500.0, 300.0, 200.0],
            "SUBTIPO": [MC, "NOVO", MC, "NOVO"],
            "RECUPERADA_OUTRO": [True, True, False, False],
            "RECUPERADA_OUTRA_LOJA": [True, False, True, True],
        })

    def test_exclui_mc(self):
        r = calcular_oportunidades_perdidas(self._df())
        # So a NOVO de 500 (a MC de 1000 sai).
        assert r == {"qtd_perdidas": 1, "valor_perdido": pytest.approx(500.0)}

    def test_exclui_mc_em_outro_nivel(self):
        r = calcular_oportunidades_perdidas(
            self._df(), "RECUPERADA_OUTRA_LOJA"
        )
        # MC 1000 e 300 saem; fica a NOVO de 200.
        assert r["qtd_perdidas"] == 1
        assert r["valor_perdido"] == pytest.approx(200.0)

    def test_via_flag(self):
        df = self._df().drop(columns=["SUBTIPO"])
        df[COL_FLAG_MARGEM_COMPLEMENTAR] = [True, False, True, False]
        r = calcular_oportunidades_perdidas(df)
        assert r["qtd_perdidas"] == 1
        assert r["valor_perdido"] == pytest.approx(500.0)

    def test_todas_mc_zera(self):
        df = self._df().assign(SUBTIPO=MC)
        assert calcular_oportunidades_perdidas(df) == {
            "qtd_perdidas": 0, "valor_perdido": 0.0,
        }

    def test_sem_criterio_conta_tudo(self):
        df = self._df().drop(columns=["SUBTIPO"])
        r = calcular_oportunidades_perdidas(df)
        assert r["qtd_perdidas"] == 2
        assert r["valor_perdido"] == pytest.approx(1500.0)

    def test_idempotente(self):
        df = self._df()
        assert calcular_oportunidades_perdidas(df) == (
            calcular_oportunidades_perdidas(excluir_margem_complementar(df))
        )
