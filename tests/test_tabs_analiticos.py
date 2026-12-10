"""
Testes dos helpers puros de ``src/dashboard/tabs/analiticos.py``.

``_opcoes_coluna`` alimenta os selectbox de Produto/Subproduto do
detalhamento: precisa ignorar NaN (pagos) e "" (em analise/cancelados,
onde o join de produto nao resolveu) sem quebrar o ``sorted``.

O Detalhamento de Reconquista tem, alem disso, um render testado via
``AppTest``: o escopo (mes selecionado x todos os meses) e um widget, e
widget fora de um script run real devolve sempre o valor padrao.
"""
from datetime import date

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.dashboard.kpis.produtos import COL_PRODUTO_DETALHADO
from src.dashboard.loaders import _marcar_vigencia_reconquista
from src.dashboard.tabs.analiticos import _COLS_PRODUTO, _opcoes_coluna


@pytest.mark.unit
class TestOpcoesColuna:
    def test_ignora_nan_e_vazio(self):
        df = pd.DataFrame({
            "SUBTIPO": ["REFIN", "", None, np.nan, "  ", "NOVO"],
        })
        assert _opcoes_coluna(df, "SUBTIPO") == ["NOVO", "REFIN"]

    def test_dedup_e_ordenacao_com_strip(self):
        df = pd.DataFrame({"SUBTIPO": [" REFIN", "REFIN ", "MARGEM"]})
        assert _opcoes_coluna(df, "SUBTIPO") == ["MARGEM", "REFIN"]

    def test_coluna_ausente_retorna_vazio(self):
        assert _opcoes_coluna(pd.DataFrame({"X": [1]}), "SUBTIPO") == []

    def test_df_vazio_retorna_vazio(self):
        df = pd.DataFrame(columns=["SUBTIPO"])
        assert _opcoes_coluna(df, "SUBTIPO") == []


@pytest.mark.unit
class TestColsProduto:
    def test_hierarquia_grupo_tipo_subtipo(self):
        # Ordem importa: e a hierarquia exibida nas tabelas analiticas.
        # O grupo e a dimensao desmembrada (PACK -> FGTS / ANT. DE
        # BENEF. / CNC 13º), nao o grupo_dashboard cru.
        assert _COLS_PRODUTO == [
            COL_PRODUTO_DETALHADO, "TIPO_PRODUTO", "SUBTIPO",
        ]


# ── Detalhamento de Reconquista (AppTest) ────────────────────────────
#
# ``AppTest.from_function`` roda o corpo da funcao abaixo como script de
# verdade. A funcao precisa ser top-level e autocontida (imports no
# corpo).

def _script_render_detalhamento(clientes):
    import streamlit as st  # noqa: F401  (necessario no script isolado)

    from src.dashboard.tabs.analiticos import (
        _render_reconquista_detalhamento,
    )

    _render_reconquista_detalhamento(clientes, "08/2026")


def _clientes_reconquista() -> pd.DataFrame:
    """Um lead por mes de referencia, ja marcado como o loader marca.

    Mes selecionado 08/2026. Pelo eixo da CAMPANHA (defasado), ref 07 e
    a apuracao vigente e ref 08 e a proxima; pelo eixo do ANALITICO (fim
    de relacionamento), o recorte padrao e ref 08 — os dois se cruzam de
    proposito, para o teste distinguir um do outro.
    """
    df = pd.DataFrame([
        {
            "co_adesao": i,
            "ref_ano": 2026,
            "ref_mes": mes,
            "status": "SEM RECONQUISTA",
            "flag_elegibilidade": "ELEGIVEL",
            "loja": f"LOJA {mes}",
            "regiao": "R1",
            "consultor": "CONSULTOR 1",
            "dt_fim_relacionamento": f"2026-0{mes}-10",
            "saldo_contabil": 100.0,
            "dias_atraso": 5,
        }
        for i, mes in enumerate([5, 6, 7, 8], start=1)
    ])
    return _marcar_vigencia_reconquista(df, 8, 2026)


def _tabela(at: AppTest) -> pd.DataFrame:
    """DataFrame renderizado (o valor vem embrulhado em Styler)."""
    valor = at.dataframe[0].value
    return valor.data if hasattr(valor, "data") else valor


def _rodar() -> AppTest:
    at = AppTest.from_function(
        _script_render_detalhamento,
        kwargs=dict(clientes=_clientes_reconquista()),
    )
    at.run()
    assert not at.exception
    return at


@pytest.mark.unit
class TestRenderReconquistaDetalhamento:
    """Desde 10/2026 o Detalhamento e so "Todos os meses": o export virou
    analitico (a apuracao e a liga), sem escopo do mes selecionado e sem
    as colunas Apuracao/Vigencia da campanha defasada.
    """

    def test_lista_todos_os_meses_do_mais_recente_ao_mais_antigo(self):
        df = _tabela(_rodar())
        assert df["Cod ADE"].tolist() == [4, 3, 2, 1]
        assert df["Mês Fim Relac."].tolist() == [
            "08/2026", "07/2026", "06/2026", "05/2026",
        ]

    def test_sem_colunas_da_apuracao_defasada(self):
        cols = set(_tabela(_rodar()).columns)
        assert "Mês Fim Relac." in cols
        assert not {"Apuração", "Vigência"} & cols

    def test_sem_pill_de_escopo(self):
        at = _rodar()
        assert "rec_det_escopo" not in at.session_state
        assert len(at.button_group) == 0

    def test_filtro_de_fim_de_relacionamento_sempre_presente(self):
        # Loja + Fim de Relacionamento.
        assert len(_rodar().multiselect) == 2

    def test_caption_fala_de_todos_os_meses_sem_defasagem(self):
        caption = _rodar().caption[0].value
        assert "todos os meses" in caption
        assert "05/2026 a 08/2026" in caption
        assert "defasagem" not in caption


# ── Sub-aba Reconquista: qual quebra por loja chega na tela ──────────
#
# A tela mostra o eixo do ANALITICO (`por_loja_mes`, fim de
# relacionamento no mes selecionado), nao o da apuracao defasada
# (`por_loja`). Os dois vem no mesmo dict do loader, entao o unico jeito
# de provar qual foi lido e povoar as duas chaves com lojas diferentes.

def _script_render_reconquista(reconquista):
    import streamlit as st  # noqa: F401  (necessario no script isolado)

    from src.dashboard.tabs.analiticos import _render_reconquista

    _render_reconquista(reconquista)


def _quebra_por_loja(loja: str) -> pd.DataFrame:
    return pd.DataFrame([{
        "loja": loja,
        "regiao": "R1",
        "total_clientes": 2,
        "efetivadas": 1,
        "promessas": 1,
        "sem_reconquista": 0,
        "saldo_medio": 100.0,
        "dias_atraso_medio": 3.0,
        "conversao_pct": 50.0,
        "faixa": "+20% sobre prêmio CNC",
    }])


def _dict_reconquista() -> dict:
    """Mes selecionado 09/2026; apuracao vigente le fim relac. 08/2026."""
    return {
        "ref_mes": 8, "ref_ano": 2026,
        "apuracao_mes": 9, "apuracao_ano": 2026,
        "totais": {
            "total": 2, "efetivadas": 1, "promessas": 1,
            "sem_reconquista": 0, "conversao": 50.0,
            "faixa": {"rotulo": "+20% sobre prêmio CNC"},
        },
        "por_loja": _quebra_por_loja("LOJA DA APURACAO"),
        "por_loja_mes": _quebra_por_loja("LOJA DO MES"),
        "clientes": _clientes_reconquista(),
        "clientes_todos": _clientes_reconquista(),
    }


@pytest.mark.unit
class TestRenderReconquistaPorLoja:
    def test_por_loja_usa_o_mes_selecionado_nao_a_apuracao(self):
        at = AppTest.from_function(
            _script_render_reconquista,
            kwargs=dict(reconquista=_dict_reconquista()),
        )
        at.session_state["nav_reconquista"] = "Por Loja"
        at.run()
        assert not at.exception
        lojas = _tabela(at)["Loja"].tolist()
        assert lojas == ["LOJA DO MES"]

    def test_caption_avisa_que_a_faixa_e_previa(self):
        at = AppTest.from_function(
            _script_render_reconquista,
            kwargs=dict(reconquista=_dict_reconquista()),
        )
        at.session_state["nav_reconquista"] = "Por Loja"
        at.run()
        captions = " ".join(c.value for c in at.caption)
        # O mes do recorte, a apuracao que vale pro premio e o aviso.
        assert "09/2026" in captions
        assert "08/2026" in captions
        assert "prévia" in captions

    def test_sem_coluna_faixa_premio(self):
        """Faixa Premio saiu em 10/2026: o export nao decide premio."""
        at = AppTest.from_function(
            _script_render_reconquista,
            kwargs=dict(reconquista=_dict_reconquista()),
        )
        at.session_state["nav_reconquista"] = "Por Loja"
        at.run()
        assert not at.exception
        assert "Faixa Prêmio" not in _tabela(at).columns


# ── Sub-aba Liga ─────────────────────────────────────────────────────


def _liga() -> pd.DataFrame:
    return pd.DataFrame([
        {"co_adesao": 10, "qtde": 1, "loja": "LOJA A", "regiao": "R1",
         "consultor": "ANA", "data_reconquista": "2026-09-16"},
        {"co_adesao": 11, "qtde": 1, "loja": "LOJA B", "regiao": "R1",
         "consultor": "BRUNO", "data_reconquista": "2026-09-16"},
        {"co_adesao": 12, "qtde": 0, "loja": "LOJA A", "regiao": "R1",
         "consultor": "ANA", "data_reconquista": "2026-09-16"},
    ])


def _dict_liga(status: str = "ok") -> dict:
    d = _dict_reconquista()
    d["totais"] = {
        **d["totais"], "efetivadas": 2, "liga_status": status,
        "liga_listadas": 3, "liga_nao_contabilizadas": 1,
    }
    d["liga"] = _liga() if status == "ok" else pd.DataFrame()
    return d


def _rodar_liga(status: str = "ok", contab: str | None = None) -> AppTest:
    at = AppTest.from_function(
        _script_render_reconquista,
        kwargs=dict(reconquista=_dict_liga(status)),
    )
    if contab is not None:
        at.session_state["rec_liga_contab"] = contab
    at.run()
    assert not at.exception
    return at


@pytest.mark.unit
class TestRenderReconquistaLiga:
    def test_abre_na_liga_quando_a_apuracao_e_da_liga(self):
        df = _tabela(_rodar_liga())
        assert "Contabilizada" in df.columns

    def test_filtro_padrao_mostra_so_contabilizadas(self):
        df = _tabela(_rodar_liga())
        assert df["Cod ADE"].tolist() == [10, 11]
        assert set(df["Contabilizada"]) == {"Sim"}

    def test_nao_contabilizadas_a_um_filtro(self):
        df = _tabela(_rodar_liga(contab="Não contabilizadas"))
        assert df["Cod ADE"].tolist() == [12]

    def test_todas_lista_as_duas(self):
        assert len(_tabela(_rodar_liga(contab="Todas"))) == 3

    def test_caption_do_topo_usa_a_contagem_da_liga_sem_conversao(self):
        captions = " ".join(c.value for c in _rodar_liga().caption)
        assert "2 contabilizadas pela liga" in captions
        assert "Conversão" not in captions

    def test_liga_nao_importada_avisa_em_vez_de_zerar(self):
        at = _rodar_liga(status="nao_importada")
        avisos = " ".join(w.value for w in at.warning)
        assert "ainda não importada" in avisos
        assert len(at.dataframe) == 0
        captions = " ".join(c.value for c in at.caption)
        assert "contabilizadas pela liga" not in captions

    def test_antes_da_liga_abre_no_por_loja(self):
        at = AppTest.from_function(
            _script_render_reconquista,
            kwargs=dict(reconquista=_dict_reconquista()),
        )
        at.run()
        assert not at.exception
        assert _tabela(at)["Loja"].tolist() == ["LOJA DO MES"]


# ── Seletor de banco da Distribuicao de Produtos (AppTest) ───────────
#
# ``_selecionar_banco`` so existe dentro de um script run real: a lista
# de opcoes depende do ``df`` e o guard de cascata escreve em
# ``session_state`` ANTES de instanciar o widget. Fora de um run,
# widget devolve sempre o padrao e o guard nunca roda.

def _script_selecionar_banco(df):
    import streamlit as st

    from src.dashboard.tabs.analiticos import _selecionar_banco

    # Expoe o retorno para a asserção — o widget em si nao carrega a
    # tupla resultante (so o rotulo selecionado).
    st.session_state["_saida"] = _selecionar_banco(df)


def _df_bancos() -> pd.DataFrame:
    return pd.DataFrame({
        "BANCO": ["BMG", "BANCO BMG", "C6 BANK", "MASTER", None],
    })


def _rodar_seletor(df=None, selecionado=None) -> AppTest:
    at = AppTest.from_function(
        _script_selecionar_banco, kwargs=dict(df=_df_bancos() if df is None else df),
    )
    if selecionado is not None:
        at.session_state["dist_prod_banco"] = selecionado
    at.run()
    assert not at.exception
    return at


@pytest.mark.unit
class TestSelecionarBanco:
    def test_opcoes_sao_todos_preset_e_bancos_canonicos(self):
        at = _rodar_seletor()
        # "BMG" e "BANCO BMG" colapsam numa opcao so; nulo fica de fora.
        assert at.selectbox[0].options == [
            "Todos", "BMG/Help", "BMG", "C6", "MASTER",
        ]

    def test_todos_e_o_padrao_e_nao_recorta(self):
        at = _rodar_seletor()
        assert at.selectbox[0].value == "Todos"
        assert at.session_state["_saida"] is None

    def test_preset_devolve_o_par_bmg_help(self):
        at = _rodar_seletor(selecionado="BMG/Help")
        assert at.session_state["_saida"] == ("BMG", "HELP")

    def test_banco_unico_devolve_tupla_de_um(self):
        at = _rodar_seletor(selecionado="C6")
        assert at.session_state["_saida"] == ("C6",)

    def test_banco_que_sumiu_da_base_reseta_para_todos(self):
        # Guard de cascata: trocar o mes na sidebar pode tirar da base o
        # banco selecionado. Sem o reset, o widget subiria com um valor
        # fora das opcoes.
        at = _rodar_seletor(selecionado="VCTEX")
        assert at.selectbox[0].value == "Todos"
        assert at.session_state["_saida"] is None

    def test_sem_coluna_banco_sobra_todos_e_o_preset(self):
        at = _rodar_seletor(df=pd.DataFrame({"X": [1]}))
        assert at.selectbox[0].options == ["Todos", "BMG/Help"]
        assert at.session_state["_saida"] is None


# ── Expanders de Aceleradores: critério canônico ─────────────────────
#
# Os expanders de Emissão e Super Conta reimplementavam a máscara
# inline — uma quarta superfície para "o que é Emissão / Super Conta",
# além de `mascaras_aceleradores` (kpis/gerais.py), `kpis/produtos.py`
# e `tabs/produtos.py::_PRODS_QTD`. Passaram a usar a canônica.
#
# `_criterio_inline_*` abaixo é o código ANTIGO, copiado verbatim como
# referência: a troca só é válida se as duas marcam as mesmas linhas
# em cada fonte (pagos COM a flag `is_super_conta`; em análise e
# cancelados SEM ela) e nos casos de borda de texto.

def _criterio_inline_emissao(fonte):
    from src.config.settings import PRODUTOS_EMISSAO

    return fonte["TIPO_PRODUTO"].astype(str).str.upper().isin(
        {p.upper() for p in PRODUTOS_EMISSAO}
    )


def _criterio_inline_super_conta(fonte):
    return (
        fonte["SUBTIPO"].astype(object).fillna("").astype(str)
        .str.strip().str.upper()
        == "SUPER CONTA"
    )


_TIPOS = ["EMISSAO", "emissao cc", "EMISSAO CB", "CNC", "", None, np.nan]
_SUBTIPOS = [" super conta ", "SUPER CONTA", "NOVO", "", None, np.nan, "SUPERCONTA"]


def _fontes_adversariais():
    n = len(_TIPOS) * len(_SUBTIPOS)
    tipos = [t for t in _TIPOS for _ in _SUBTIPOS]
    subtipos = [s for _ in _TIPOS for s in _SUBTIPOS]
    base = pd.DataFrame({
        "TIPO_PRODUTO": tipos, "SUBTIPO": subtipos, "VALOR": [1.0] * n,
    })
    pagos = base.copy()
    # A flag como a consolidação a deriva (kpis/consolidacao.py).
    pagos["is_super_conta"] = (
        pagos["SUBTIPO"].astype(str).str.strip().str.upper() == "SUPER CONTA"
    )
    return {
        "pagos (com flag)": pagos,
        "em análise (sem flag)": base.copy(),
        "tipo todo NaN float": pd.DataFrame({
            "TIPO_PRODUTO": [np.nan] * 3, "SUBTIPO": [np.nan] * 3,
        }),
        "tipo todo None": pd.DataFrame(
            [{"TIPO_PRODUTO": None, "SUBTIPO": None}] * 3
        ),
    }


@pytest.mark.unit
class TestLinhasAceleradorIgualAoCriterioAntigo:
    @pytest.mark.parametrize("nome_fonte", list(_fontes_adversariais()))
    def test_emissao(self, nome_fonte):
        from src.dashboard.tabs.analiticos import _linhas_acelerador

        fonte = _fontes_adversariais()[nome_fonte]
        esperado = fonte[_criterio_inline_emissao(fonte)]
        pd.testing.assert_frame_equal(
            _linhas_acelerador(fonte, "Emissao"), esperado
        )

    @pytest.mark.parametrize("nome_fonte", list(_fontes_adversariais()))
    def test_super_conta(self, nome_fonte):
        from src.dashboard.tabs.analiticos import _linhas_acelerador

        fonte = _fontes_adversariais()[nome_fonte]
        esperado = fonte[_criterio_inline_super_conta(fonte)]
        pd.testing.assert_frame_equal(
            _linhas_acelerador(fonte, "Super Conta"), esperado
        )

    def test_segue_a_definicao_canonica(self, monkeypatch):
        """O mecanismo, não a aparência: se a regra canônica mudar, o
        expander muda junto — é o motivo da troca."""
        import src.dashboard.tabs.analiticos as mod

        fonte = pd.DataFrame({"TIPO_PRODUTO": ["X", "Y"], "SUBTIPO": ["", ""]})
        monkeypatch.setattr(
            mod, "mascaras_aceleradores",
            lambda df: {"Emissao": pd.Series([False, True], index=df.index)},
        )
        assert _linhas_acelerador_de(mod, fonte)["TIPO_PRODUTO"].tolist() == ["Y"]


def _linhas_acelerador_de(mod, fonte):
    return mod._linhas_acelerador(fonte, "Emissao")


@pytest.mark.unit
class TestNrAde:
    def test_prefere_num_proposta_e_cai_para_contrato_id(self):
        from src.dashboard.tabs.analiticos import _nr_ade

        df = pd.DataFrame({
            "NUM_PROPOSTA": ["123", "", None],
            "CONTRATO_ID": [1, 2, 3],
        })
        assert _nr_ade(df).tolist() == ["123", "2", "3"]

    def test_sem_num_proposta_usa_contrato_id(self):
        from src.dashboard.tabs.analiticos import _nr_ade

        df = pd.DataFrame({"CONTRATO_ID": [7, 8]})
        assert _nr_ade(df).tolist() == ["7", "8"]


# ── Fim de relacionamento — Liga (foto mensal, independente dos KPIs) ──


def _fdr_clientes() -> pd.DataFrame:
    return pd.DataFrame([
        {"co_adesao": 20, "qtde": 1, "loja": "LOJA A", "regiao": "R1",
         "consultor": "ANA", "data_contrato": "2026-06-03",
         "data_fim_relacionamento": "2026-08-16"},
        {"co_adesao": 21, "qtde": 1, "loja": "LOJA B", "regiao": "R2",
         "consultor": "BRUNO", "data_contrato": "2026-09-29",
         "data_fim_relacionamento": "2026-10-18"},
        {"co_adesao": 22, "qtde": 0, "loja": "LOJA A", "regiao": "R1",
         "consultor": "ANA", "data_contrato": "2026-07-24",
         "data_fim_relacionamento": "2026-09-14"},
    ])


def _script_render_fdr(clientes, status, reconquista=None):
    import streamlit as st
    from unittest.mock import patch
    from src.dashboard.tabs import analiticos

    def _load(mes, ano):
        st.session_state["fdr_cargas"] = st.session_state.get("fdr_cargas", 0) + 1
        st.session_state["fdr_periodo"] = (mes, ano)
        return {"clientes": clientes, "status": status}

    with patch.object(analiticos, "carregar_fim_relacionamento_liga", _load):
        if reconquista is None:
            analiticos._render_fim_relacionamento_liga(10, 2026)
        else:
            analiticos._render_reconquista(reconquista)


def _rodar_fdr(status="ok", clientes=None, reconquista=None, **filtros):
    at = AppTest.from_function(
        _script_render_fdr,
        kwargs={"clientes": _fdr_clientes() if clientes is None else clientes,
                "status": status, "reconquista": reconquista},
    )
    for chave, valor in filtros.items():
        at.session_state[chave] = valor
    at.run()
    assert not at.exception
    return at


@pytest.mark.unit
class TestRenderFimRelacionamentoLiga:
    def test_foto_inteira_inclui_zero_e_datas_anteriores(self):
        at = _rodar_fdr()
        df = _tabela(at)
        assert df["Cod ADE"].tolist() == [20, 22, 21]
        assert df["Qt Fim Relacionamento"].tolist() == [1, 0, 1]
        assert df["Data Contrato"].tolist() == [
            "03/06/2026", "24/07/2026", "29/09/2026",
        ]
        assert df["Data Fim Relacionamento"].tolist() == [
            "16/08/2026", "14/09/2026", "18/10/2026",
        ]
        assert at.selectbox(key="rec_fdr_contab").value == "Todas"
        assert "Foto completa de **10/2026**" in at.caption[0].value

    def test_zero_fica_acessivel_por_filtro(self):
        at = _rodar_fdr(rec_fdr_contab="Não contabilizadas")
        assert _tabela(at)["Cod ADE"].tolist() == [22]
        assert _tabela(at)["Contabilizada"].tolist() == ["Não"]

    def test_filtro_contabilizadas(self):
        at = _rodar_fdr(rec_fdr_contab="Contabilizadas")
        assert _tabela(at)["Cod ADE"].tolist() == [20, 21]

    def test_filtros_loja_e_consultor(self):
        at = _rodar_fdr(rec_fdr_lojas=["LOJA B"], rec_fdr_cons="BRUNO")
        assert _tabela(at)["Cod ADE"].tolist() == [21]
        assert "1 de 3 adesões" in at.caption[-1].value

    def test_filtros_sem_correspondencia_nao_reintroduzem_linhas(self):
        at = _rodar_fdr(rec_fdr_lojas=["LOJA B"], rec_fdr_cons="ANA")
        assert len(at.dataframe) == 0
        assert "0 de 3 adesões" in at.caption[-1].value

    def test_metricas_do_escopo_nao_sao_total_global_ou_do_filtro(self):
        # Simula o loader apos RLS: somente LOJA A, duas adesoes.
        clientes = _fdr_clientes().query("loja == 'LOJA A'")
        at = _rodar_fdr(clientes=clientes, rec_fdr_contab="Não contabilizadas")
        assert [(m.label, m.value) for m in at.metric] == [
            ("Adesões listadas", "2"), ("Contabilizadas", "1"),
            ("Não contabilizadas", "1"),
        ]
        assert _tabela(at)["Cod ADE"].tolist() == [22]

    @pytest.mark.parametrize("status,tipo,texto", [
        ("nao_importada", "warning", "ainda não importado"),
        ("erro", "error", "Não foi possível carregar"),
    ])
    def test_indisponibilidade_nao_vira_zero(self, status, tipo, texto):
        at = _rodar_fdr(status=status)
        assert texto in getattr(at, tipo)[0].value
        assert len(at.metric) == 0
        assert len(at.dataframe) == 0
        assert len(at.selectbox) == 0

    def test_carga_sem_dados_no_escopo_tem_mensagem_propria(self):
        at = _rodar_fdr(clientes=pd.DataFrame())
        assert "no seu escopo" in at.info[0].value
        assert len(at.metric) == 0
        assert len(at.warning) == 0

    def test_navegacao_lazy_nao_carrega_fdr_ao_abrir_liga(self):
        at = _rodar_fdr(reconquista=_dict_liga())
        assert "fdr_cargas" not in at.session_state
        at.button_group(key="nav_reconquista").set_value(
            "Fim de relacionamento — Liga"
        ).run()
        assert not at.exception
        assert at.session_state["fdr_cargas"] == 1
        assert at.session_state["fdr_periodo"] == (9, 2026)
        assert len(_tabela(at)) == 3

    def test_subaba_sem_corte_de_vigencia_ou_dependencia_da_liga(self):
        reconquista = {
            "apuracao_mes": 7, "apuracao_ano": 2026,
            "ref_mes": 6, "ref_ano": 2026,
        }
        at = _rodar_fdr(
            reconquista=reconquista, status="nao_importada",
            nav_reconquista="Fim de relacionamento — Liga",
        )
        assert at.session_state["fdr_periodo"] == (7, 2026)
        assert "07/2026" in at.warning[0].value


# ── Cards das listas Em Analise / Cancelados x Margem Complementar ───
#
# Decisao de 10/12/2026: a lista (e o cabecalho) mostram a MC; os cards
# Valor Total / Ticket Medio / Quantidade sao SEM MC e um 4º card
# "Margem Compl." traz a parcela MC — so quando ela existe no recorte.

_MC = "MARGEM COMPLEMENTAR"


def _pipeline_analiticos(linhas) -> pd.DataFrame:
    """linhas: (num, subtipo, valor[, classificacao])."""
    n = len(linhas)
    df = pd.DataFrame({
        "CONTRATO_ID": list(range(n)),
        "NUM_PROPOSTA": [ln[0] for ln in linhas],
        "DATA_CADASTRO": pd.to_datetime(["2026-12-04"] * n),
        "LOJA": ["LOJA A"] * n,
        "REGIAO": ["SUL"] * n,
        "CONSULTOR": ["ANA"] * n,
        "grupo_dashboard": ["CONSIGNADO"] * n,
        "categoria_codigo": ["CONSIG_BMG"] * n,
        "TIPO_PRODUTO": ["CONSIGNADO BMG"] * n,
        "SUBTIPO": [ln[1] for ln in linhas],
        "VALOR": [float(ln[2]) for ln in linhas],
        "BANCO": ["BMG"] * n,
        "STATUS_BANCO": ["EM ANALISE"] * n,
    })
    if any(len(ln) > 3 for ln in linhas):
        df["CLASSIFICACAO"] = [ln[3] for ln in linhas]
    return df


def _script_lista_pipeline(df, sub_aba):
    import streamlit as st  # noqa: F401  (necessario no script isolado)

    from src.dashboard.tabs import analiticos

    if sub_aba == "analise":
        analiticos._render_detalhamento_em_analise(df)
    else:
        analiticos._render_detalhamento_cancelados(df)


def _rodar_lista(df, sub_aba, **estado) -> AppTest:
    at = AppTest.from_function(
        _script_lista_pipeline,
        kwargs={"df": df, "sub_aba": sub_aba},
        default_timeout=30,
    )
    for chave, valor in estado.items():
        at.session_state[chave] = valor
    at.run()
    assert not at.exception
    return at


def _metricas_lista(at) -> dict:
    return {m.label: m.value for m in at.metric}


def _lista(at) -> pd.DataFrame:
    for d in at.dataframe:
        if "Nº ADE" in d.value.columns:
            return d.value
    raise AssertionError("lista de detalhamento nao renderizada")


_ANALISE_COM_MC = [
    ("AN-1", "NOVO", 100), ("AN-2", "REFIN", 200), ("AN-3", "NOVO", 300),
    ("AN-MC1", _MC, 1000), ("AN-MC2", _MC, 2000),
]


@pytest.mark.unit
class TestCardsListasPipelineMargemComplementar:
    def test_em_analise_cards_sem_mc_e_4o_card(self):
        at = _rodar_lista(_pipeline_analiticos(_ANALISE_COM_MC), "analise")
        m = _metricas_lista(at)
        assert m["Valor Total"] == "R$ 600,00"
        assert m["Ticket Medio"] == "R$ 200,00"
        assert m["Quantidade"] == "3"
        assert m["Margem Compl."] == "R$ 3.000,00"
        assert any(c.value == "2 propostas" for c in at.caption)

    def test_em_analise_lista_e_cabecalho_com_mc(self):
        at = _rodar_lista(_pipeline_analiticos(_ANALISE_COM_MC), "analise")
        assert len(_lista(at)) == 5
        assert "AN-MC1" in set(_lista(at)["Nº ADE"])
        # Cabecalho = Quantidade (3) + MC (2).
        assert any(
            "5 contratos em analise" in md.value for md in at.markdown
        )

    def test_sem_mc_tres_cards_como_antes(self):
        sem_mc = [ln for ln in _ANALISE_COM_MC if ln[1] != _MC]
        at = _rodar_lista(_pipeline_analiticos(sem_mc), "analise")
        m = _metricas_lista(at)
        assert list(m) == ["Valor Total", "Ticket Medio", "Quantidade"]
        assert m["Valor Total"] == "R$ 600,00"
        assert m["Quantidade"] == "3"

    def test_recorte_so_mc_zera_os_tres_e_mostra_o_4o(self):
        at = _rodar_lista(
            _pipeline_analiticos(_ANALISE_COM_MC), "analise",
            det_analise_sub=_MC,
        )
        m = _metricas_lista(at)
        assert m["Valor Total"] == "R$ 0,00"
        assert m["Quantidade"] == "0"
        assert m["Margem Compl."] == "R$ 3.000,00"
        assert len(_lista(at)) == 2

    def test_cancelados_base_liquida_sem_mc(self):
        df = _pipeline_analiticos([
            ("CA-1", "NOVO", 100, "liquido"),
            ("CA-R", "NOVO", 999, "redigitada"),
            ("CA-MC", _MC, 1000, "liquido"),
            ("CA-MCR", _MC, 5000, "redigitada"),
        ])
        at = _rodar_lista(df, "cancelados")
        m = _metricas_lista(at)
        assert m["Valor Total"] == "R$ 100,00"
        assert m["Quantidade"] == "1"
        # MC LIQUIDA: a redigitada MC fica fora, como nos cards.
        assert m["Margem Compl."] == "R$ 1.000,00"
        assert any(c.value == "1 proposta" for c in at.caption)
        # Lista e "Total geral" seguem com MC (4 no bruto).
        assert len(_lista(at)) == 4
        assert any(
            "Total geral: 4 no bruto" in c.value for c in at.caption
        )
        assert any(
            "2 cancelados liquidos" in md.value for md in at.markdown
        )

    def test_cancelados_sem_mc_tres_cards(self):
        df = _pipeline_analiticos([("CA-1", "NOVO", 100, "liquido")])
        at = _rodar_lista(df, "cancelados")
        assert "Margem Compl." not in _metricas_lista(at)


# ── Sub-aba "Margem Complementar" (10/12/2026) ───────────────────────
#
# A temporada vigente inteira, logo depois de "Cancelados". Conteúdo
# (cards, filtros, RLS, CSV, erros) testado em
# ``test_pages_margem_complementar.py`` § 8; aqui, a navegação: posição,
# ícone, perfis e carga lazy (a temporada só carrega ao abrir a sub-aba).

def _script_tab_analiticos(perfil):
    import pandas as pd

    from src.dashboard.tabs.analiticos import render_tab_analiticos

    vazio = pd.DataFrame()
    render_tab_analiticos(vazio, vazio, vazio, vazio, perfil=perfil)


class _HojeMc(date):
    @classmethod
    def today(cls):
        from tests.conftest import MC_HOJE

        return MC_HOJE


@pytest.fixture
def loader_mc_espiao(monkeypatch):
    """Loader da temporada MC trocado por espião (sem rede), hoje fixo."""
    from src.dashboard.pages import margem_complementar as mc
    from tests.conftest import linhas_mc

    chamadas = []

    def _loader(ano_macica):
        chamadas.append(ano_macica)
        return linhas_mc(
            3, cad="2026-11-15", DUPLICIDADE_CLIENTE=False,
            DISPUTA_ATIVA=False, POSICAO_FILA=1, CHAVE_CLIENTE=1,
        )

    monkeypatch.setattr(mc, "carregar_margem_complementar_temporada", _loader)
    monkeypatch.setattr(mc, "date", _HojeMc)
    return chamadas


def _rodar_tab(perfil="admin", escopo=None) -> AppTest:
    at = AppTest.from_function(
        _script_tab_analiticos, kwargs={"perfil": perfil},
        default_timeout=30,
    )
    at.session_state["usuario_logado"] = {
        "nome": "X", "perfil": perfil, "escopo": escopo or [],
    }
    at.run()
    assert not at.exception
    return at


def _opcoes_subnav(at) -> list:
    grupo = at.button_group(key="nav_analiticos")
    return [o.content for o in grupo.proto.options]


@pytest.mark.unit
class TestSubAbaMargemComplementarNavegacao:
    @pytest.mark.parametrize(
        "perfil,escopo",
        [("admin", None), ("gestor", None),
         ("gerente_comercial", ["SUL"]), ("supervisor", ["L1"]),
         ("consultor", ["C1"])],
    )
    def test_logo_depois_de_cancelados_para_todos_os_perfis(
        self, loader_mc_espiao, perfil, escopo
    ):
        opcoes = _opcoes_subnav(_rodar_tab(perfil, escopo))
        assert "Margem Complementar" in opcoes
        assert opcoes.index("Margem Complementar") == (
            opcoes.index("Cancelados") + 1
        )

    def test_icone_material_valido(self):
        from streamlit.material_icon_names import ALL_MATERIAL_ICONS

        from src.dashboard.tabs.analiticos import _ICONES_ANALITICOS

        assert _ICONES_ANALITICOS["Margem Complementar"] == "hourglass_top"
        assert set(_ICONES_ANALITICOS.values()) <= ALL_MATERIAL_ICONS

    def test_carga_lazy_so_ao_abrir_a_subaba(self, loader_mc_espiao):
        at = _rodar_tab()
        # sub-aba padrão (Propostas Pagas): a temporada não é carregada
        assert loader_mc_espiao == []
        at.button_group(key="nav_analiticos").set_value("Em Analise").run()
        at.button_group(key="nav_analiticos").set_value("Cancelados").run()
        assert loader_mc_espiao == []

        at.button_group(key="nav_analiticos").set_value(
            "Margem Complementar"
        ).run()
        assert not at.exception and not at.error
        # temporada padrão de 07/12/2026 = 2026/27 (ano da maciça 2027)
        assert loader_mc_espiao == [2027]
        assert {m.label for m in at.metric} == {
            "Digitados", "Em análise", "Pagos", "Cancelados líquidos",
        }
