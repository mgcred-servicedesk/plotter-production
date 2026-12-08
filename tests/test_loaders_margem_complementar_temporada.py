"""
Testes do loader da Margem Complementar por temporada
(``src/dashboard/loaders.py``, migration 160): ``_fetch_...``,
``_temporada_mc_em_curso`` e o dispatcher
``carregar_margem_complementar_temporada``. RPC e relogio monkeypatched:
nada de rede nem de cache real do Streamlit.

Foco nos mecanismos: contrato de 19 colunas/tipos (161),, falha de I/O que
LEVANTA (nunca vazio no lugar do erro), valor nulo que nao vira 0 calado e
escolha atual x historico pelo relogio.
"""
from datetime import datetime

import pandas as pd
import pytest

from src.dashboard import loaders
from src.dashboard.kpis.margem_complementar import aplicar_fechamento_temporada
from src.dashboard.loaders import COLUNAS_MARGEM_COMPLEMENTAR_TEMPORADA


def _linha_rpc(**extra):
    """Linha crua da RPC obter_margem_complementar_temporada_json."""
    linha = {
        "id": 10,
        "contrato_id": 99,
        "num_proposta": "P-1",
        "data_cadastro": "2026-11-12",
        "loja": "L1",
        "regiao": "NORTE",
        "regiao_atual": "SUL",
        "consultor": "ANA",
        "banco": "BMG",
        "tipo_operacao": "Margem Complementar",
        "valor": 1500.5,
        "status_mc": "PAGO",
        "data_status_banco": "2026-12-01",
        "data_status_pagamento": "2027-01-20",
        "redigitada_temporada": True,
        # Migration 161.
        "duplicidade_cliente": True,
        "disputa_ativa": False,
        "posicao_fila": 2,
        "chave_cliente": 7,
    }
    linha.update(extra)
    return linha


def _fetch(monkeypatch, linhas, capturar=None):
    def rpc(nome, params):
        if capturar is not None:
            capturar.append((nome, params))
        return linhas

    monkeypatch.setattr(loaders, "_executar_rpc", rpc)
    return loaders._fetch_margem_complementar_temporada(2027)


@pytest.mark.unit
class TestFetchMargemComplementarTemporada:
    def test_chama_a_rpc_json_com_o_ano_da_macica(self, monkeypatch):
        chamadas = []
        _fetch(monkeypatch, [_linha_rpc()], capturar=chamadas)
        assert chamadas == [
            ("obter_margem_complementar_temporada_json",
             {"p_ano_macica": 2027})
        ]

    def test_mapeia_chaves_para_colunas_do_contrato(self, monkeypatch):
        df = _fetch(monkeypatch, [_linha_rpc()])
        assert list(df.columns) == COLUNAS_MARGEM_COMPLEMENTAR_TEMPORADA
        assert len(COLUNAS_MARGEM_COMPLEMENTAR_TEMPORADA) == 19
        r = df.iloc[0]
        assert r["ID"] == "10"
        assert r["CONTRATO_ID"] == 99
        assert r["NUM_PROPOSTA"] == "P-1"
        assert (r["LOJA"], r["REGIAO"], r["REGIAO_ATUAL"]) == (
            "L1", "NORTE", "SUL",
        )
        assert (r["CONSULTOR"], r["BANCO"]) == ("ANA", "BMG")
        assert r["TIPO OPER."] == "Margem Complementar"
        assert r["STATUS_MC"] == "PAGO"

    def test_tipos_datetime_float_bool(self, monkeypatch):
        df = _fetch(monkeypatch, [_linha_rpc()])
        for col in ("DATA_CADASTRO", "DATA_STATUS_BANCO",
                    "DATA_STATUS_PAGAMENTO"):
            assert pd.api.types.is_datetime64_any_dtype(df[col]), col
        assert df["DATA_CADASTRO"].iloc[0] == pd.Timestamp("2026-11-12")
        assert df["DATA_STATUS_PAGAMENTO"].iloc[0] == pd.Timestamp("2027-01-20")
        assert df["VALOR"].dtype == float
        assert df["VALOR"].iloc[0] == pytest.approx(1500.5)
        assert df["REDIGITADA_TEMPORADA"].dtype == bool
        assert bool(df["REDIGITADA_TEMPORADA"].iloc[0]) is True

    def test_valor_inteiro_da_rpc_vira_float(self, monkeypatch):
        df = _fetch(monkeypatch, [_linha_rpc(valor=2000)])
        assert df["VALOR"].dtype == float

    def test_redigitada_nula_ou_ausente_vira_false(self, monkeypatch):
        df = _fetch(monkeypatch, [
            _linha_rpc(id=1, redigitada_temporada=None),
            {k: v for k, v in _linha_rpc(id=2).items()
             if k != "redigitada_temporada"},
            _linha_rpc(id=3, redigitada_temporada=True),
        ])
        assert df["REDIGITADA_TEMPORADA"].dtype == bool
        assert list(df["REDIGITADA_TEMPORADA"]) == [False, False, True]

    def test_texto_nulo_vira_string_vazia(self, monkeypatch):
        df = _fetch(monkeypatch, [_linha_rpc(
            num_proposta=None, loja=None, regiao=None, regiao_atual=None,
            consultor=None, banco=None, tipo_operacao=None,
        )])
        r = df.iloc[0]
        for col in ("NUM_PROPOSTA", "LOJA", "REGIAO", "REGIAO_ATUAL",
                    "CONSULTOR", "BANCO", "TIPO OPER."):
            assert r[col] == "", col

    def test_datas_nulas_viram_nat(self, monkeypatch):
        df = _fetch(monkeypatch, [_linha_rpc(
            data_status_banco=None, data_status_pagamento=None,
            status_mc="ABERTO",
        )])
        assert pd.isna(df["DATA_STATUS_BANCO"].iloc[0])
        assert pd.isna(df["DATA_STATUS_PAGAMENTO"].iloc[0])
        assert pd.api.types.is_datetime64_any_dtype(
            df["DATA_STATUS_PAGAMENTO"]
        )

    def test_status_nulo_nao_e_mascarado_e_o_kpi_falha_alto(self, monkeypatch):
        # O loader nao inventa status: nulo/LIQUIDADA seguem como vieram e
        # o fechamento do KPI levanta (nunca conta como aberto).
        df = _fetch(monkeypatch, [
            _linha_rpc(id=1, status_mc="ABERTO"),
            _linha_rpc(id=2, status_mc="LIQUIDADA"),
        ])
        assert list(df["STATUS_MC"]) == ["ABERTO", "LIQUIDADA"]
        with pytest.raises(ValueError, match="LIQUIDADA"):
            aplicar_fechamento_temporada(df, 2027, datetime(2026, 12, 7).date())

    def test_valor_nulo_levanta_em_vez_de_virar_zero(self, monkeypatch):
        with pytest.raises(TypeError):
            _fetch(monkeypatch, [_linha_rpc(valor=None)])

    @pytest.mark.parametrize("retorno", [[], None])
    def test_vazio_tem_as_19_colunas_e_dtypes(self, monkeypatch, retorno):
        df = _fetch(monkeypatch, retorno)
        assert df.empty
        assert list(df.columns) == COLUNAS_MARGEM_COMPLEMENTAR_TEMPORADA
        assert df["VALOR"].dtype == float
        assert df["REDIGITADA_TEMPORADA"].dtype == bool
        assert pd.api.types.is_datetime64_any_dtype(df["DATA_CADASTRO"])
        assert df["DUPLICIDADE_CLIENTE"].dtype == bool
        assert df["DISPUTA_ATIVA"].dtype == bool
        assert str(df["POSICAO_FILA"].dtype) == "Int64"
        assert str(df["CHAVE_CLIENTE"].dtype) == "Int64"

    def test_vazio_passa_pelo_fechamento_do_kpi(self, monkeypatch):
        df = _fetch(monkeypatch, [])
        out = aplicar_fechamento_temporada(
            df, 2027, datetime(2026, 12, 7).date()
        )
        assert out.empty

    def test_erro_da_rpc_propaga_e_nao_vira_vazio(self, monkeypatch):
        def rpc(nome, params):
            raise RuntimeError("falha de I/O")

        monkeypatch.setattr(loaders, "_executar_rpc", rpc)
        with pytest.raises(RuntimeError, match="falha de I/O"):
            loaders._fetch_margem_complementar_temporada(2027)

    def test_colunas_da_161_mapeadas_com_tipos(self, monkeypatch):
        df = _fetch(monkeypatch, [
            _linha_rpc(id=1),
            _linha_rpc(id=2, status_mc="CANCELADO", posicao_fila=None,
                       duplicidade_cliente=False, chave_cliente=None),
        ])
        assert list(df["DUPLICIDADE_CLIENTE"]) == [True, False]
        assert list(df["DISPUTA_ATIVA"]) == [False, False]
        assert str(df["POSICAO_FILA"].dtype) == "Int64"
        assert df["POSICAO_FILA"].iloc[0] == 2
        # NULL = cancelada (fora da fila) / cliente sem nome: segue NA,
        # nunca vira 0 ou 1 calado.
        assert pd.isna(df["POSICAO_FILA"].iloc[1])
        assert df["CHAVE_CLIENTE"].iloc[0] == 7
        assert pd.isna(df["CHAVE_CLIENTE"].iloc[1])

    @pytest.mark.parametrize("chave", [
        "duplicidade_cliente", "disputa_ativa", "posicao_fila",
        "chave_cliente",
    ])
    def test_rpc_sem_colunas_da_161_levanta(self, monkeypatch, chave):
        # RPC anterior a 161: falha visivel em vez de "sem duplicidade".
        linha = {k: v for k, v in _linha_rpc().items() if k != chave}
        with pytest.raises(RuntimeError, match="migration 161"):
            _fetch(monkeypatch, [linha])

    def test_varias_linhas_preservam_ordem(self, monkeypatch):
        df = _fetch(monkeypatch, [
            _linha_rpc(id=1), _linha_rpc(id=2), _linha_rpc(id=3),
        ])
        assert list(df["ID"]) == ["1", "2", "3"]


class _RelogioFixo:
    """Substitui ``loaders.datetime`` (so ``now()`` e usado)."""

    def __init__(self, agora):
        self._agora = agora

    def now(self):
        return self._agora


@pytest.mark.unit
class TestTemporadaMcEmCurso:
    @pytest.mark.parametrize(
        "agora,esperado",
        [
            (datetime(2026, 12, 7, 10, 0), True),
            (datetime(2027, 4, 30, 23, 59), True),   # 30/04 ainda em curso
            (datetime(2027, 5, 1, 0, 0), False),     # 01/05 fechada
            (datetime(2027, 9, 1, 8, 0), False),
            (datetime(2025, 6, 1, 8, 0), True),      # futura: ainda nao iniciada
        ],
    )
    def test_fronteira_30_de_abril(self, monkeypatch, agora, esperado):
        monkeypatch.setattr(loaders, "datetime", _RelogioFixo(agora))
        assert loaders._temporada_mc_em_curso(2027) is esperado


@pytest.mark.unit
class TestCarregarMargemComplementarTemporada:
    @pytest.fixture
    def espioes(self, monkeypatch):
        chamadas = {"atual": [], "historico": []}

        def fake(nome):
            def _f(*args, **kwargs):
                chamadas[nome].append((args, kwargs))
                return pd.DataFrame({"origem": [nome]})
            return _f

        monkeypatch.setattr(
            loaders, "_margem_complementar_temporada_atual", fake("atual")
        )
        monkeypatch.setattr(
            loaders, "_margem_complementar_temporada_historico",
            fake("historico"),
        )
        return chamadas

    def test_temporada_em_curso_usa_o_wrapper_atual(
        self, monkeypatch, espioes
    ):
        monkeypatch.setattr(
            loaders, "datetime", _RelogioFixo(datetime(2026, 12, 7))
        )
        df = loaders.carregar_margem_complementar_temporada(2027)
        assert df["origem"].iloc[0] == "atual"
        assert len(espioes["atual"]) == 1
        assert espioes["historico"] == []

    def test_temporada_fechada_usa_o_wrapper_historico(
        self, monkeypatch, espioes
    ):
        monkeypatch.setattr(
            loaders, "datetime", _RelogioFixo(datetime(2026, 12, 7))
        )
        df = loaders.carregar_margem_complementar_temporada(2026)
        assert df["origem"].iloc[0] == "historico"
        assert len(espioes["historico"]) == 1
        assert espioes["atual"] == []

    def test_30_abril_atual_e_1_maio_historico(self, monkeypatch, espioes):
        monkeypatch.setattr(
            loaders, "datetime", _RelogioFixo(datetime(2027, 4, 30, 12))
        )
        loaders.carregar_margem_complementar_temporada(2027)
        monkeypatch.setattr(
            loaders, "datetime", _RelogioFixo(datetime(2027, 5, 1, 12))
        )
        loaders.carregar_margem_complementar_temporada(2027)
        assert len(espioes["atual"]) == 1
        assert len(espioes["historico"]) == 1

    @pytest.mark.parametrize("ano_macica,nome", [
        (2027, "atual"), (2026, "historico"),
    ])
    def test_passa_ano_e_cache_version_explicitos(
        self, monkeypatch, espioes, ano_macica, nome
    ):
        monkeypatch.setattr(
            loaders, "datetime", _RelogioFixo(datetime(2026, 12, 7))
        )
        loaders.carregar_margem_complementar_temporada(ano_macica)
        (args, kwargs), = espioes[nome]
        assert args == (ano_macica,)
        assert kwargs == {"cache_version": 2}  # 161: frame ganhou 4 colunas
