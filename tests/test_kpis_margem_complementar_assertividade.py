"""
Testes da assertividade de digitacao da Margem Complementar (MC) —
``marcar_superadas_mesmo_consultor`` e os agregados do funil
(``src/dashboard/kpis/margem_complementar.py``).

Regra (decisao de 10/12/2026, docs/agents/business-rules.md § "Margem
Complementar (temporada)" > "Assertividade de digitacao (MC)"): a proposta
e superada quando existe OUTRA proposta MC da temporada, do mesmo cliente
(``CHAVE_CLIENTE`` igual e nao nula) e do mesmo consultor
(``normalizar_nome``), que vem DEPOIS dela na ordem da Regra C
(``DATA_CADASTRO``, cancelado antes de vivo pelo ``STATUS_MC``,
``CONTRATO_ID``, ``ID``). Qualquer status. ``assertividade_digitacao`` =
1 - superadas_qtd / digitados_qtd (None/NaN sem base).

Foco nos mecanismos: so o mesmo consultor; a ordem (dia, cancelado antes
de vivo pelo status do BANCO, desempates); chave nula nunca casa; a marca
calculada na temporada inteira nao muda com o recorte; o funil falha alto
sem a marca (nunca assume zero); abertos e previsao inalterados.
"""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from src.dashboard.kpis.margem_complementar import (
    COL_SUPERADA,
    COLS_MARCA_SUPERADA,
    COLS_METRICAS,
    COLS_METRICAS_RAZAO,
    COLS_METRICAS_SOMA,
    aplicar_fechamento_temporada,
    comparativo_temporadas,
    funil_por_safra,
    marcar_superadas_mesmo_consultor,
    prever_pagamentos,
    quebra_temporada,
    totais_funil,
)
from tests.conftest import MC_HOJE as HOJE
from tests.conftest import MC_Y_ATUAL as Y_ATUAL
from tests.conftest import fechar_mc as _fechar
from tests.conftest import linhas_mc as _linhas

HOJE_FECHADA = date(2027, 5, 1)
CHAVE_SECRETA = 987654


# ── Helpers ────────────────────────────────────────────────────────────

def _r(cli, cons="ANA", cad="2026-11-15", status="ABERTO", contrato=None,
       id_=None, loja="L1", valor=100.0, redig=False):
    """Uma proposta (dict). ``contrato``/``id_`` None = sequencial."""
    return {"cli": cli, "cons": cons, "cad": cad, "status": status,
            "contrato": contrato, "id": id_, "loja": loja, "valor": valor,
            "redig": redig}


def _pre(rows):
    """Frame no contrato do loader (19 colunas), PRE-marca e PRE-fechamento."""
    n = len(rows)
    df = _linhas(
        n, DUPLICIDADE_CLIENTE=False, DISPUTA_ATIVA=False, POSICAO_FILA=1,
        CHAVE_CLIENTE=0,
    )
    df["ID"] = [
        r["id"] if r["id"] is not None else f"id-{i:03d}"
        for i, r in enumerate(rows)
    ]
    df["CONTRATO_ID"] = [
        r["contrato"] if r["contrato"] is not None else 1000 + i
        for i, r in enumerate(rows)
    ]
    df["CONSULTOR"] = [r["cons"] for r in rows]
    df["LOJA"] = [r["loja"] for r in rows]
    df["DATA_CADASTRO"] = pd.to_datetime([r["cad"] for r in rows])
    df["STATUS_MC"] = [r["status"] for r in rows]
    df["VALOR"] = [r["valor"] for r in rows]
    df["REDIGITADA_TEMPORADA"] = [r["redig"] for r in rows]
    df["DATA_STATUS_PAGAMENTO"] = pd.to_datetime(
        ["2027-01-20" if r["status"] == "PAGO" else None for r in rows]
    )
    df["CHAVE_CLIENTE"] = pd.array([r["cli"] for r in rows], dtype="Int64")
    return df


def _marca(rows):
    return marcar_superadas_mesmo_consultor(_pre(rows))[COL_SUPERADA].tolist()


def _cenario_rows():
    """11 propostas, 4 superadas pelo mesmo consultor.

    r0  cli 1 ANA L1 10/11 CANCELADO 100 -> superada (r1)
    r1  cli 1 ANA L1 20/11 ABERTO    110 -> superada (r2, em OUTRA loja)
    r2  cli 1 ANA L2 05/12 ABERTO    120
    r3  cli 2 ANA L1 12/11 ABERTO    200 -> superada (r4)
    r4  cli 2 ANA L1 01/12 PAGO      210
    r5  cli 3 BIA L2 15/11 ABERTO    300    (refeita por OUTRO consultor)
    r6  cli 3 CAIO L2 25/11 ABERTO   310
    r7  sem chave BIA L2 15/11 CANCELADO 40
    r8  sem chave BIA L2 16/11 ABERTO    45
    r9  cli 4 BIA L1 03/12 CANCELADO 60 (contrato 9) -> superada (r10:
        mesmo dia, cancelado antes de vivo, mesmo com contrato maior)
    r10 cli 4 BIA L1 03/12 ABERTO    65 (contrato 8)
    REDIGITADA_TEMPORADA como a Regra C daria (cliente com proposta
    posterior): r0, r1, r3, r5, r9.
    """
    return [
        _r(1, "ANA", "2026-11-10", "CANCELADO", valor=100.0, redig=True),
        _r(1, "ANA", "2026-11-20", "ABERTO", valor=110.0, redig=True),
        _r(1, "ANA", "2026-12-05", "ABERTO", loja="L2", valor=120.0),
        _r(2, "ANA", "2026-11-12", "ABERTO", valor=200.0, redig=True),
        _r(2, "ANA", "2026-12-01", "PAGO", valor=210.0),
        _r(3, "BIA", "2026-11-15", "ABERTO", loja="L2", valor=300.0,
           redig=True),
        _r(3, "CAIO", "2026-11-25", "ABERTO", loja="L2", valor=310.0),
        _r(None, "BIA", "2026-11-15", "CANCELADO", loja="L2", valor=40.0),
        _r(None, "BIA", "2026-11-16", "ABERTO", loja="L2", valor=45.0),
        _r(4, "BIA", "2026-12-03", "CANCELADO", contrato=9, valor=60.0,
           redig=True),
        _r(4, "BIA", "2026-12-03", "ABERTO", contrato=8, valor=65.0),
    ]


def _cenario(hoje=HOJE):
    """Marca na temporada inteira, depois o fechamento (ordem da pagina)."""
    return _fechar(_pre(_cenario_rows()), hoje=hoje)


# ── A marca ────────────────────────────────────────────────────────────

@pytest.mark.unit
class TestMarcarSuperadasMesmoConsultor:
    def test_mesmo_consultor_a_mais_antiga_e_superada(self):
        assert _marca([
            _r(1, cad="2026-11-10"), _r(1, cad="2026-11-20"),
        ]) == [True, False]

    def test_ordem_das_linhas_no_frame_nao_importa(self):
        assert _marca([
            _r(1, cad="2026-11-20"), _r(1, cad="2026-11-10"),
        ]) == [False, True]

    def test_refeita_por_outro_consultor_nao_conta(self):
        # Ja aparece como "possivel duplicidade" na pagina.
        assert _marca([
            _r(1, cons="ANA", cad="2026-11-10"),
            _r(1, cons="BIA", cad="2026-11-20"),
        ]) == [False, False]

    def test_outro_cliente_do_mesmo_consultor_nao_conta(self):
        assert _marca([
            _r(1, cad="2026-11-10"), _r(2, cad="2026-11-20"),
        ]) == [False, False]

    def test_consultor_comparado_pelo_nome_normalizado(self):
        assert _marca([
            _r(1, cons="Ana Lúcia", cad="2026-11-10"),
            _r(1, cons="  ANA   LUCIA ", cad="2026-11-20"),
        ]) == [True, False]

    @pytest.mark.parametrize("vivo", ["ABERTO", "PAGO"])
    def test_mesmo_dia_cancelado_vem_antes_do_vivo(self, vivo):
        # Contrato do cancelado MAIOR: sem "cancelado antes de vivo" o
        # vivo seria o superado.
        assert _marca([
            _r(1, status=vivo, contrato=1),
            _r(1, status="CANCELADO", contrato=2),
        ]) == [False, True]

    @pytest.mark.parametrize("status", ["CANCELADO", "ABERTO"])
    def test_mesmo_dia_mesmo_estado_desempata_por_contrato_id(self, status):
        assert _marca([
            _r(1, status=status, contrato=7),
            _r(1, status=status, contrato=5),
        ]) == [False, True]

    def test_contrato_igual_desempata_por_id(self):
        assert _marca([
            _r(1, contrato=5, id_="id-b"), _r(1, contrato=5, id_="id-a"),
        ]) == [False, True]

    def test_dia_vem_antes_do_status_e_do_contrato(self):
        # Cancelado no dia seguinte e posterior ao aberto da vespera, por
        # menor que seja o contrato: o aberto e superado.
        assert _marca([
            _r(1, cad="2026-11-10", status="ABERTO", contrato=9),
            _r(1, cad="2026-11-11", status="CANCELADO", contrato=1),
        ]) == [True, False]

    def test_hora_nao_desempata_so_o_dia(self):
        # A 160 ordena por DATE: no mesmo dia decide o contrato, nao a hora.
        assert _marca([
            _r(1, cad="2026-11-15 18:00", contrato=1),
            _r(1, cad="2026-11-15 08:00", contrato=2),
        ]) == [True, False]

    def test_ordem_usa_o_status_do_banco_nao_o_final(self):
        # Temporada fechada: o ABERTO vira CANCELADO no STATUS_FINAL. A
        # ordem continua pelo STATUS_MC (como a Regra C da 160): o
        # cancelado de verdade (contrato 2) segue antes do aberto
        # (contrato 1) do mesmo dia.
        rows = [
            _r(1, status="CANCELADO", contrato=2),
            _r(1, status="ABERTO", contrato=1),
        ]
        pre = marcar_superadas_mesmo_consultor(_pre(rows))
        assert pre[COL_SUPERADA].tolist() == [True, False]
        pos = aplicar_fechamento_temporada(_pre(rows), Y_ATUAL, HOJE_FECHADA)
        assert set(pos["STATUS_FINAL"]) == {"CANCELADO"}
        assert marcar_superadas_mesmo_consultor(pos)[
            COL_SUPERADA
        ].tolist() == [True, False]

    def test_tres_propostas_as_duas_mais_antigas_superadas(self):
        assert _marca([
            _r(1, cad="2026-11-10", status="CANCELADO"),
            _r(1, cad="2026-12-10", status="ABERTO"),
            _r(1, cad="2026-11-20", status="ABERTO"),
        ]) == [True, False, True]

    def test_qualquer_status_da_superada_inclusive_paga(self):
        assert _marca([
            _r(1, cad="2026-11-10", status="PAGO"),
            _r(1, cad="2026-11-20", status="ABERTO"),
        ]) == [True, False]

    def test_chave_nula_nunca_e_superada_nem_supera(self):
        assert _marca([
            _r(None, cad="2026-11-10"),
            _r(None, cad="2026-11-20"),
            _r(1, cad="2026-11-12"),
            _r(None, cad="2026-11-25"),
        ]) == [False, False, False, False]

    @pytest.mark.parametrize("cons", [None, "", "   "])
    def test_consultor_ausente_nunca_casa(self, cons):
        assert _marca([
            _r(1, cons=cons, cad="2026-11-10"),
            _r(1, cons=cons, cad="2026-11-20"),
        ]) == [False, False]

    def test_indice_repetido_marca_pela_posicao(self):
        a = _pre([_r(1, cad="2026-11-10"), _r(2, cad="2026-11-10")])
        b = _pre([_r(1, cad="2026-11-20"), _r(2, cad="2026-11-05")])
        df = pd.concat([a, b])  # indice 0, 1, 0, 1
        out = marcar_superadas_mesmo_consultor(df)
        assert out[COL_SUPERADA].tolist() == [True, False, False, True]
        assert list(out.index) == [0, 1, 0, 1]

    def test_nao_muta_e_so_acrescenta_a_marca(self):
        df = _pre(_cenario_rows())
        antes = df.copy(deep=True)
        out = marcar_superadas_mesmo_consultor(df)
        pd.testing.assert_frame_equal(df, antes)
        assert list(out.columns) == [*df.columns, COL_SUPERADA]
        assert out[COL_SUPERADA].dtype == bool

    @pytest.mark.parametrize(
        "vazio",
        [None, pd.DataFrame(), "loader_vazio"],
        ids=["none", "sem_colunas", "com_colunas"],
    )
    def test_vazio_devolve_a_coluna(self, vazio):
        # Como aplicar_fechamento_temporada: sem linha, nada a classificar.
        if isinstance(vazio, str):
            vazio = _pre([_r(1)]).iloc[0:0]
        out = marcar_superadas_mesmo_consultor(vazio)
        assert out.empty
        assert COL_SUPERADA in out.columns
        if vazio is not None:
            assert list(out.columns) == [*vazio.columns, COL_SUPERADA]

    @pytest.mark.parametrize("coluna", list(COLS_MARCA_SUPERADA))
    def test_coluna_faltando_levanta(self, coluna):
        df = _pre([_r(1)]).drop(columns=[coluna])
        with pytest.raises(ValueError, match="colunas ausentes"):
            marcar_superadas_mesmo_consultor(df)

    @pytest.mark.parametrize("coluna", ["DATA_CADASTRO", "STATUS_MC"])
    def test_nulo_que_indefine_a_ordem_levanta_sem_expor_a_chave(
        self, coluna
    ):
        df = _pre([_r(CHAVE_SECRETA), _r(CHAVE_SECRETA, cad="2026-11-20")])
        df[coluna] = df[coluna].astype(object)
        df.loc[1, coluna] = None
        with pytest.raises(ValueError, match="ordem") as exc:
            marcar_superadas_mesmo_consultor(df)
        assert str(CHAVE_SECRETA) not in str(exc.value)

    def test_nulo_em_linha_sem_chave_nao_levanta(self):
        # Linha que nao entra na comparacao nao indefine ordem nenhuma.
        df = _pre([_r(None), _r(1)])
        df["DATA_CADASTRO"] = df["DATA_CADASTRO"].astype(object)
        df.loc[0, "DATA_CADASTRO"] = None
        out = marcar_superadas_mesmo_consultor(df)
        assert out[COL_SUPERADA].tolist() == [False, False]


# ── A marca e da proposta: o recorte nao a muda ────────────────────────

@pytest.mark.unit
class TestMarcaIndependeDoRecorte:
    """r1 (ANA, L1) e superada por r2 (ANA, L2): a posterior fica FORA do
    recorte da loja L1."""

    def test_recortar_depois_de_marcar_preserva_a_marca(self):
        inteira = marcar_superadas_mesmo_consultor(_pre(_cenario_rows()))
        l1 = inteira[inteira["LOJA"] == "L1"]
        assert l1[COL_SUPERADA].sum() == 4
        # Contraste: marcar so o recorte perderia r1 (a posterior esta em
        # L2) — o cenario distingue as duas ordens.
        so_l1 = marcar_superadas_mesmo_consultor(
            _pre(_cenario_rows()).pipe(lambda d: d[d["LOJA"] == "L1"])
        )
        assert so_l1[COL_SUPERADA].sum() == 3

    def test_funil_do_recorte_conta_a_superada_de_posterior_fora_dele(self):
        inteira = marcar_superadas_mesmo_consultor(_pre(_cenario_rows()))
        recorte = inteira[inteira["LOJA"] == "L1"]
        t = totais_funil(aplicar_fechamento_temporada(recorte, Y_ATUAL, HOJE))
        assert t["digitados_qtd"] == 6
        assert t["superadas_qtd"] == 4
        assert t["superadas_valor"] == pytest.approx(100 + 110 + 200 + 60)
        assert t["assertividade_digitacao"] == pytest.approx(1 - 4 / 6)

    def test_recorte_por_consultor(self):
        inteira = marcar_superadas_mesmo_consultor(_pre(_cenario_rows()))
        ana = inteira[inteira["CONSULTOR"] == "ANA"]
        t = totais_funil(aplicar_fechamento_temporada(ana, Y_ATUAL, HOJE))
        assert (t["digitados_qtd"], t["superadas_qtd"]) == (5, 3)
        assert t["abertos_superados_qtd"] == 2


# ── Agregados ──────────────────────────────────────────────────────────

@pytest.mark.unit
class TestAgregadosSuperadas:
    def test_totais(self):
        t = totais_funil(_cenario())
        assert t["digitados_qtd"] == 11
        assert t["digitados_valor"] == pytest.approx(1560.0)
        assert t["superadas_qtd"] == 4
        assert t["superadas_valor"] == pytest.approx(470.0)
        assert t["abertos_superados_qtd"] == 2
        assert t["abertos_superados_valor"] == pytest.approx(310.0)
        assert t["assertividade_digitacao"] == pytest.approx(7 / 11)

    def test_abertos_continuam_com_as_superadas_abertas(self):
        # Decisao do usuario: o aviso e so informativo.
        t = totais_funil(_cenario())
        assert t["abertos_qtd"] == 7
        assert t["abertos_valor"] == pytest.approx(1150.0)
        assert t["digitados_qtd"] == (
            t["pagos_qtd"] + t["cancelados_liq_qtd"]
            + t["cancelados_redig_qtd"] + t["abertos_qtd"]
        )

    def test_paga_superada_conta_em_superadas_e_nao_em_abertas(self):
        t = totais_funil(_fechar(_pre([
            _r(1, cad="2026-11-10", status="PAGO", valor=80.0),
            _r(1, cad="2026-11-20", status="ABERTO", valor=90.0),
        ])))
        assert (t["superadas_qtd"], t["superadas_valor"]) == (1, 80.0)
        assert t["abertos_superados_qtd"] == 0
        assert t["assertividade_digitacao"] == pytest.approx(0.5)

    def test_chaves_e_tipos(self):
        t = totais_funil(_cenario())
        assert list(t) == COLS_METRICAS
        assert isinstance(t["superadas_qtd"], int)
        assert isinstance(t["abertos_superados_qtd"], int)
        assert isinstance(t["superadas_valor"], float)

    def test_por_safra_conta_na_safra_da_propria_superada(self):
        f = funil_por_safra(_cenario()).set_index("rotulo_safra")
        nov, dez = f.loc["11/2026"], f.loc["12/2026"]
        assert (nov["digitados_qtd"], nov["superadas_qtd"]) == (7, 3)
        assert nov["abertos_superados_qtd"] == 2
        assert nov["assertividade_digitacao"] == pytest.approx(4 / 7)
        assert (dez["digitados_qtd"], dez["superadas_qtd"]) == (4, 1)
        assert dez["abertos_superados_qtd"] == 0
        assert dez["assertividade_digitacao"] == pytest.approx(3 / 4)

    def test_por_loja_conta_no_grupo_da_propria_superada(self):
        q = quebra_temporada(_cenario(), ["LOJA"]).set_index("LOJA")
        assert (q.loc["L1", "digitados_qtd"], q.loc["L1", "superadas_qtd"]) \
            == (6, 4)
        assert q.loc["L1", "assertividade_digitacao"] == pytest.approx(1 / 3)
        assert q.loc["L2", "superadas_qtd"] == 0
        assert q.loc["L2", "assertividade_digitacao"] == pytest.approx(1.0)

    def test_por_loja_e_consultor(self):
        q = quebra_temporada(_cenario(), ["LOJA", "CONSULTOR"]).set_index(
            ["LOJA", "CONSULTOR"]
        )
        assert q.loc[("L1", "ANA"), "superadas_qtd"] == 3
        assert q.loc[("L1", "ANA"), "abertos_superados_qtd"] == 2
        assert q.loc[("L1", "BIA"), "superadas_qtd"] == 1
        assert q.loc[("L2", "ANA"), "superadas_qtd"] == 0
        assert q.loc[("L2", "CAIO"), "superadas_qtd"] == 0

    @pytest.mark.parametrize("agrupar", ["safra", "loja", "consultor"])
    def test_soma_dos_grupos_igual_ao_total(self, agrupar):
        df = _cenario()
        t = totais_funil(df)
        g = {
            "safra": lambda: funil_por_safra(df),
            "loja": lambda: quebra_temporada(df, ["LOJA"]),
            "consultor": lambda: quebra_temporada(df, ["LOJA", "CONSULTOR"]),
        }[agrupar]()
        for c in COLS_METRICAS_SOMA:
            assert g[c].sum() == pytest.approx(t[c]), c

    @pytest.mark.parametrize(
        "hoje", [HOJE, HOJE_FECHADA], ids=["aberta", "fechada"]
    )
    def test_invariantes(self, hoje):
        df = _cenario(hoje)
        t = totais_funil(df)
        frames = [
            pd.DataFrame([t]),
            funil_por_safra(df),
            quebra_temporada(df, ["LOJA"]),
            quebra_temporada(df, ["LOJA", "CONSULTOR"]),
        ]
        for g in frames:
            for sufixo in ("qtd", "valor"):
                assert (
                    g[f"abertos_superados_{sufixo}"]
                    <= g[f"abertos_{sufixo}"] + 1e-9
                ).all()
                assert (
                    g[f"superadas_{sufixo}"] <= g[f"digitados_{sufixo}"] + 1e-9
                ).all()
                soma = (
                    g[f"pagos_{sufixo}"] + g[f"cancelados_liq_{sufixo}"]
                    + g[f"cancelados_redig_{sufixo}"] + g[f"abertos_{sufixo}"]
                )
                assert np.allclose(g[f"digitados_{sufixo}"], soma)

    def test_fechamento_zera_abertas_superadas_e_mantem_as_superadas(self):
        aberta = totais_funil(_cenario())
        fechada = totais_funil(_cenario(HOJE_FECHADA))
        assert fechada["abertos_superados_qtd"] == 0
        assert fechada["abertos_superados_valor"] == 0.0
        for c in ("superadas_qtd", "superadas_valor",
                  "assertividade_digitacao"):
            assert fechada[c] == pytest.approx(aberta[c]), c

    def test_sem_superada_assertividade_e_100_nao_none(self):
        t = totais_funil(_fechar(_pre([_r(1), _r(2), _r(3)])))
        assert t["superadas_qtd"] == 0
        assert t["assertividade_digitacao"] == pytest.approx(1.0)

    @pytest.mark.parametrize("vazio", [None, pd.DataFrame()])
    def test_sem_base_assertividade_none_nunca_zero(self, vazio):
        t = totais_funil(vazio)
        assert t["assertividade_digitacao"] is None
        assert t["superadas_qtd"] == 0
        assert t["abertos_superados_qtd"] == 0
        assert set(COLS_METRICAS_RAZAO) <= set(t)
        assert "assertividade_digitacao" in funil_por_safra(vazio).columns

    def test_previsao_nao_muda_com_as_superadas(self):
        anterior = _fechar(
            pd.concat(
                [
                    _linhas(30, cad="2025-11-15", status="PAGO",
                            pgto="2026-01-20"),
                    _linhas(70, cad="2025-11-15", status="CANCELADO"),
                    _linhas(40, cad="2025-12-15", status="PAGO",
                            pgto="2026-02-10"),
                    _linhas(60, cad="2025-12-15", status="CANCELADO"),
                ],
                ignore_index=True,
            ),
            y=Y_ATUAL - 1,
        )
        com = _cenario()
        sem = com.assign(**{COL_SUPERADA: False})
        p_com = prever_pagamentos(com, anterior, Y_ATUAL, HOJE)
        p_sem = prever_pagamentos(sem, anterior, Y_ATUAL, HOJE)
        assert p_com is not None
        assert p_com["abertos_qtd"] == 7
        for k, v in p_sem.items():
            if isinstance(v, pd.DataFrame):
                pd.testing.assert_frame_equal(p_com[k], v)
            else:
                assert p_com[k] == v, k


# ── Falhar alto sem a marca ────────────────────────────────────────────

_AGREGADORES = {
    "totais_funil": totais_funil,
    "funil_por_safra": funil_por_safra,
    "quebra_temporada": lambda df: quebra_temporada(df, ["LOJA"]),
}


@pytest.mark.unit
class TestFalhaAltaSemMarca:
    @pytest.mark.parametrize("nome", list(_AGREGADORES))
    def test_funil_sem_a_coluna_levanta(self, nome):
        sem_marca = aplicar_fechamento_temporada(
            _pre(_cenario_rows()), Y_ATUAL, HOJE
        )
        with pytest.raises(ValueError, match=COL_SUPERADA):
            _AGREGADORES[nome](sem_marca)

    @pytest.mark.parametrize("nome", list(_AGREGADORES))
    def test_marca_nula_levanta(self, nome):
        df = _cenario()
        df[COL_SUPERADA] = df[COL_SUPERADA].astype(object)
        df.loc[0, COL_SUPERADA] = None
        with pytest.raises(ValueError, match="nula"):
            _AGREGADORES[nome](df)

    def test_juntar_frame_marcado_com_nao_marcado_levanta(self):
        # A armadilha real: a parte nova entra com a marca nula.
        df = pd.concat(
            [
                _cenario(),
                aplicar_fechamento_temporada(
                    _pre([_r(9)]), Y_ATUAL, HOJE
                ),
            ],
            ignore_index=True,
        )
        with pytest.raises(ValueError, match="nula"):
            totais_funil(df)

    def test_temporada_anterior_sem_marca_levanta_no_comparativo(self):
        anterior = aplicar_fechamento_temporada(
            _pre([_r(1, cad="2025-11-15", status="CANCELADO")]),
            Y_ATUAL - 1, HOJE,
        )
        with pytest.raises(ValueError, match=COL_SUPERADA):
            comparativo_temporadas(_cenario(), anterior, Y_ATUAL, HOJE)

    def test_temporada_anterior_sem_marca_levanta_na_previsao(self):
        anterior = aplicar_fechamento_temporada(
            _pre([_r(1, cad="2025-11-15", status="CANCELADO")]),
            Y_ATUAL - 1, HOJE,
        )
        with pytest.raises(ValueError, match=COL_SUPERADA):
            prever_pagamentos(_cenario(), anterior, Y_ATUAL, HOJE)

    def test_vazio_sem_marca_nao_levanta(self):
        # Sem linha, nao ha o que marcar: somaveis 0 e razoes None.
        vazio = aplicar_fechamento_temporada(
            _pre([_r(1)]).iloc[0:0], Y_ATUAL, HOJE
        )
        t = totais_funil(vazio)
        assert t["digitados_qtd"] == 0
        assert t["assertividade_digitacao"] is None
