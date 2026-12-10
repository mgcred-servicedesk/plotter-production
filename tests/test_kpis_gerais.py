"""
Testes dos KPIs gerais e helpers compartilhados
(``src/dashboard/kpis/gerais.py``).

Inclui os helpers ``excluir_supervisores`` / ``contar_consultores``,
reusados pelos demais módulos KPI. ``calcular_kpis_gerais`` depende de
``calcular_dias_uteis`` → usa a fixture ``sem_feriados``.

As seis classes ``TestObter*Periodo`` cobrem a composição + cache manual
de cada uma das ``obter_*_periodo`` (``obter_kpis_gerais_periodo``,
``obter_kpis_pipeline_periodo``, ``obter_medias_periodo``,
``obter_medias_organizacao_periodo``, ``obter_metas_prod_diarias_periodo``,
``obter_kpis_qtd_periodo`` — sucessoras da antiga ``obter_kpis_periodo``,
decomposta por ISP): miss/hit/invalidação por escopo (a fronteira de RLS
entre perfis, ver docstring de ``_chave_kpis``) e a forma do valor
cacheado. A correção interna de cada ``calcular_*`` já está coberta
pelas classes acima, não é reexercitada ali. ``TestLimparCacheKpis``
cobre ``limpar_cache_kpis`` esquecendo os 6 pares de uma vez.
"""
from datetime import datetime, timedelta

import pandas as pd
import pytest

from src.dashboard.kpis import gerais as kpis_gerais_module
from src.dashboard.kpis.gerais import (
    JANELA_PIPELINE_DIAS,
    PRODUTOS_DASHBOARD,
    KpisPipeline,
    _chave_kpis,
    _revisao_calendario,
    _revisao_entradas,
    calcular_assertividade_consultores,
    calcular_kpis_analise,
    calcular_kpis_cancelados,
    calcular_kpis_gerais,
    calcular_kpis_qtd_produtos,
    calcular_medias_du_por_nivel,
    calcular_medias_organizacao,
    calcular_metas_produto_diarias,
    calcular_oportunidades_perdidas,
    contar_consultores,
    excluir_supervisores,
    filtrar_janela_recente,
    limpar_cache_kpis,
    metas_pontos_consultor,
    metas_produto_loja_principal,
    obter_kpis_gerais_periodo,
    obter_kpis_pipeline_periodo,
    obter_kpis_qtd_periodo,
    obter_medias_organizacao_periodo,
    obter_medias_periodo,
    obter_metas_prod_diarias_periodo,
    peso_headcount_escopo,
    resolver_loja_principal,
    separar_cancelados_liquidos,
)
from src.shared.dias_uteis import calcular_dias_uteis


@pytest.mark.unit
class TestHelpers:
    def test_excluir_supervisores_remove_listados(self, sample_pagos_produto_df):
        sup = pd.DataFrame({"SUPERVISOR": ["João"]})
        out = excluir_supervisores(sample_pagos_produto_df, sup)
        assert "João" not in out["CONSULTOR"].values
        assert len(out) == 3

    def test_excluir_supervisores_ignora_caixa_espaco_e_acento(self):
        """Cadastro de supervisores e contratos grafam o nome diferente
        (caso real 08/2026: supervisora vazou no ranking de consultores)."""
        df = pd.DataFrame({
            "CONSULTOR": [
                "Djane Maria Pereira dos Santos",
                "  joão da silva ",
                "ANA SOUZA",
                None,
            ],
            "VALOR": [1.0, 2.0, 3.0, 4.0],
        })
        sup = pd.DataFrame({
            "SUPERVISOR": ["DJANE MARIA PEREIRA DOS SANTOS", "JOAO DA SILVA", None],
        })
        out = excluir_supervisores(df, sup)
        assert out["VALOR"].tolist() == [3.0, 4.0]

    def test_excluir_supervisores_sem_df_sup_retorna_copia(
        self, sample_pagos_produto_df
    ):
        out = excluir_supervisores(sample_pagos_produto_df, None)
        assert len(out) == len(sample_pagos_produto_df)
        assert out is not sample_pagos_produto_df  # cópia

    def test_contar_consultores(self, sample_pagos_produto_df):
        assert contar_consultores(sample_pagos_produto_df, None) == 4

    def test_contar_consultores_exclui_supervisores(self, sample_pagos_produto_df):
        sup = pd.DataFrame({"SUPERVISOR": ["João", "Maria"]})
        assert contar_consultores(sample_pagos_produto_df, sup) == 2

    def test_contar_consultores_sem_coluna(self):
        assert contar_consultores(pd.DataFrame({"VALOR": [1]}), None) == 0

    def test_contar_consultores_ignora_caixa_espaco_e_acento(self):
        """Caso real 11/2026: o cadastro de HELP BONSUCESSO grafa a
        supervisora em caixa mista e ela contava como consultora."""
        df = pd.DataFrame({
            "CONSULTOR": [
                "Djane Maria Pereira dos Santos",
                "  joão da silva ",
                "ANA SOUZA",
            ],
        })
        sup = pd.DataFrame({
            "SUPERVISOR": ["DJANE MARIA PEREIRA DOS SANTOS", "JOAO DA SILVA", None],
        })
        assert contar_consultores(df, sup) == 1


@pytest.mark.unit
class TestResolverLojaPrincipal:
    """A loja do consultor virou a CHAVE da meta individual: precisa
    ser a de MAIOR pontuação no período, com desempate alfabético — e
    não mais a primeira linha na ordem de chegada."""

    def test_uma_loja_por_consultor(self):
        df = pd.DataFrame({
            "CONSULTOR": ["João", "Maria"],
            "LOJA": ["A", "B"],
            "pontos": [100.0, 50.0],
        })
        out = resolver_loja_principal(df)
        assert out["João"] == "A"
        assert out["Maria"] == "B"

    def test_loja_de_maior_pontuacao_vence_independente_da_ordem(self):
        # Linhas em ordem "errada": a loja Z aparece primeiro mas soma
        # MENOS pontos (10) do que a loja A (5 + 40 = 45).
        df = pd.DataFrame({
            "CONSULTOR": ["Ana", "Ana", "Ana"],
            "LOJA":      ["Z", "A", "A"],
            "pontos":    [10.0, 5.0, 40.0],
        })
        out = resolver_loja_principal(df)
        assert out["Ana"] == "A"

    def test_empate_exato_resolve_por_ordem_alfabetica(self):
        df = pd.DataFrame({
            "CONSULTOR": ["Ana", "Ana"],
            "LOJA":      ["Z", "A"],
            "pontos":    [30.0, 30.0],
        })
        out = resolver_loja_principal(df)
        assert out["Ana"] == "A"

    def test_df_vazio_devolve_series_vazia(self):
        out = resolver_loja_principal(pd.DataFrame())
        assert out.empty

    def test_sem_coluna_consultor_devolve_series_vazia(self):
        df = pd.DataFrame({"LOJA": ["A"], "pontos": [10.0]})
        assert resolver_loja_principal(df).empty

    def test_sem_coluna_loja_devolve_series_vazia(self):
        df = pd.DataFrame({"CONSULTOR": ["Ana"], "pontos": [10.0]})
        assert resolver_loja_principal(df).empty

    def test_sem_coluna_pontos_devolve_series_vazia(self):
        df = pd.DataFrame({"CONSULTOR": ["Ana"], "LOJA": ["A"]})
        assert resolver_loja_principal(df).empty


@pytest.mark.unit
class TestMetasPontosConsultor:
    """``calcular_kpis_gerais`` SOMA ``META_PRATA``/``META_OURO`` do
    frame recebido — uma pessoa tem UMA meta, então o recorte de um
    único consultor precisa virar exatamente UMA linha (a da loja
    dele), sem somar a meta de duas lojas quando ele produziu em
    ambas."""

    @pytest.fixture
    def df_metas_loja(self):
        """Escopo LOJA — inclui REGIAO/REGIAO_ATUAL, que
        ``metas_pontos_consultor`` precisa preservar."""
        return pd.DataFrame({
            "LOJA": ["A", "B"],
            "REGIAO": ["R1", "R2"],
            "REGIAO_ATUAL": ["R1", "R2"],
            "META_PRATA": [10000.0, 20000.0],
            "META_OURO": [15000.0, 25000.0],
        })

    @pytest.fixture
    def df_metas_consultor(self):
        return pd.DataFrame({
            "LOJA": ["A", "B"],
            "META_PRATA": [500.0, 1500.0],
            "META_OURO": [800.0, 2500.0],
        })

    def test_uma_linha_com_meta_individual_e_colunas_preservadas(
        self, df_metas_loja, df_metas_consultor
    ):
        df = pd.DataFrame({
            "CONSULTOR": ["João"], "LOJA": ["A"], "pontos": [100.0],
        })
        linha, loja = metas_pontos_consultor(df_metas_loja, df_metas_consultor, df)
        assert loja == "A"
        assert len(linha) == 1
        assert linha["META_PRATA"].iloc[0] == pytest.approx(500.0)
        assert linha["META_OURO"].iloc[0] == pytest.approx(800.0)
        # Colunas do escopo LOJA (REGIAO/REGIAO_ATUAL) preservadas
        assert linha["REGIAO"].iloc[0] == "R1"
        assert linha["REGIAO_ATUAL"].iloc[0] == "R1"

    def test_consultor_com_producao_em_duas_lojas_usa_a_principal(
        self, df_metas_loja, df_metas_consultor
    ):
        # Loja B tem mais pontos (50) que a loja A (10) -> meta de B.
        df = pd.DataFrame({
            "CONSULTOR": ["Ana", "Ana"],
            "LOJA": ["A", "B"],
            "pontos": [10.0, 50.0],
        })
        linha, loja = metas_pontos_consultor(df_metas_loja, df_metas_consultor, df)
        assert loja == "B"
        assert len(linha) == 1
        assert linha["META_PRATA"].iloc[0] == pytest.approx(1500.0)

    def test_recorte_com_mais_de_um_consultor_devolve_vazio(
        self, df_metas_loja, df_metas_consultor
    ):
        df = pd.DataFrame({
            "CONSULTOR": ["João", "Maria"],
            "LOJA": ["A", "B"],
            "pontos": [100.0, 50.0],
        })
        linha, loja = metas_pontos_consultor(df_metas_loja, df_metas_consultor, df)
        assert loja is None
        # Nunca soma metas de pessoas diferentes: frame vazio (meta 0),
        # nunca uma linha com META_PRATA somando as duas.
        assert linha.empty

    def test_consultor_sem_producao_devolve_loja_none(
        self, df_metas_loja, df_metas_consultor
    ):
        df = pd.DataFrame(columns=["CONSULTOR", "LOJA", "pontos"])
        linha, loja = metas_pontos_consultor(df_metas_loja, df_metas_consultor, df)
        assert loja is None
        assert linha.empty

    def test_loja_ausente_do_metas_consultor_zera_prata_e_ouro(
        self, df_metas_loja
    ):
        df = pd.DataFrame({
            "CONSULTOR": ["João"], "LOJA": ["A"], "pontos": [100.0],
        })
        metas_consultor_incompleto = pd.DataFrame(
            {"LOJA": ["B"], "META_PRATA": [1500.0]}
        )  # loja A ausente
        linha, loja = metas_pontos_consultor(
            df_metas_loja, metas_consultor_incompleto, df
        )
        assert loja == "A"
        assert len(linha) == 1
        assert linha["META_PRATA"].iloc[0] == 0.0
        assert linha["META_OURO"].iloc[0] == 0.0


@pytest.mark.unit
class TestMetasProdutoLojaPrincipal:
    """O pivot CONSULTOR traz uma linha por loja do recorte e
    ``calcular_kpis_gerais`` SOMA os componentes do MIX sobre todas.
    Uma pessoa tem UMA meta MIX: a da loja principal (10/2026: quem
    produziu em duas lojas via 245.000 em vez de 115.000)."""

    @pytest.fixture
    def df_metas_consultor(self):
        # Patamares reais de 10/2026: A soma 130.000, B soma 115.000.
        return pd.DataFrame({
            "LOJA": ["A", "B", "C"],
            "CLT": [15000.0, 12000.0, 15000.0],
            "CNC": [40000.0, 35000.0, 40000.0],
            "CONSIGNADO": [67000.0, 61000.0, 67000.0],
            "SAQUE": [0.0, 0.0, 0.0],
            "FGTS_ANT_BENEF_13": [8000.0, 7000.0, 8000.0],
            "BMG_MED": [6.0, 6.0, 6.0],
            "META_PRATA": [280000.0, 245000.0, 280000.0],
        })

    def _kpis(self, df, df_metas_kpis, df_metas_prod):
        return calcular_kpis_gerais(
            df, df_metas_kpis, df_metas_prod, 2026, 10, dia_atual=16,
        )

    def test_producao_em_duas_lojas_meta_mix_so_da_principal(
        self, df_metas_consultor
    ):
        # Loja B soma mais pontos -> meta MIX de B (115.000), nunca A+B.
        df = pd.DataFrame({
            "CONSULTOR": ["Ana", "Ana"],
            "LOJA": ["A", "B"],
            "VALOR": [1000.0, 9000.0],
            "pontos": [1000.0, 9000.0],
            "categoria_codigo": ["CNC", "CNC"],
        })
        recorte = df_metas_consultor[df_metas_consultor["LOJA"].isin(["A", "B"])]
        linha, loja = metas_pontos_consultor(
            pd.DataFrame(columns=["LOJA"]), recorte, df
        )
        prod = metas_produto_loja_principal(recorte, loja)

        assert loja == "B"
        assert prod["LOJA"].tolist() == ["B"]
        assert self._kpis(df, linha, prod)["meta_mix"] == pytest.approx(
            115000.0
        )
        # Card por produto: meta de CNC so de B (35.000), nunca A+B.
        cnc = next(
            p for p in calcular_metas_produto_diarias(df, prod, 20, 12)
            if p["produto"] == "CNC"
        )
        assert cnc["meta_total"] == pytest.approx(35000.0)

    def test_gerente_com_varias_lojas_marcadas_usa_so_a_do_consultor(
        self, df_metas_consultor
    ):
        # Gerente marcou A, B e C; o consultor so produziu em C.
        df = pd.DataFrame({
            "CONSULTOR": ["Stella"],
            "LOJA": ["C"],
            "VALOR": [5000.0],
            "pontos": [5000.0],
            "categoria_codigo": ["CNC"],
        })
        linha, loja = metas_pontos_consultor(
            pd.DataFrame(columns=["LOJA"]), df_metas_consultor, df
        )
        prod = metas_produto_loja_principal(df_metas_consultor, loja)

        assert self._kpis(df, linha, prod)["meta_mix"] == pytest.approx(
            130000.0
        )
        # Cards por produto leem o mesmo frame: meta de CNC so de C.
        cnc = next(
            p for p in calcular_metas_produto_diarias(df, prod, 20, 12)
            if p["produto"] == "CNC"
        )
        assert cnc["meta_total"] == pytest.approx(40000.0)

    def test_loja_none_devolve_vazio_sem_fallback(self, df_metas_consultor):
        out = metas_produto_loja_principal(df_metas_consultor, None)
        assert out.empty
        assert list(out.columns) == list(df_metas_consultor.columns)

    def test_loja_ausente_do_pivot_devolve_vazio(self, df_metas_consultor):
        assert metas_produto_loja_principal(df_metas_consultor, "Z").empty

    def test_pivot_sem_coluna_loja_devolve_vazio(self):
        out = metas_produto_loja_principal(
            pd.DataFrame(columns=["LOJA"]).drop(columns="LOJA"), "A"
        )
        assert out.empty


@pytest.mark.unit
class TestFiltrarJanelaRecente:
    """``DATA_CADASTRO`` chega ja como datetime do loader (``pd.to_datetime``
    com ``errors='coerce'``) — a funcao NAO reconverte, entao os testes usam
    objetos ``datetime`` reais na coluna (nao strings)."""

    _REF = datetime(2026, 6, 30, 12, 0, 0)

    def test_mantem_linhas_dentro_da_janela(self):
        df = pd.DataFrame({
            "DATA_CADASTRO": [self._REF, self._REF - timedelta(days=15)],
            "VALOR": [100.0, 200.0],
        })
        out = filtrar_janela_recente(df, referencia=self._REF)
        assert len(out) == 2

    def test_borda_referencia_menos_30_dias_e_inclusiva(self):
        borda = self._REF - timedelta(days=JANELA_PIPELINE_DIAS)
        df = pd.DataFrame({
            "DATA_CADASTRO": [borda],
            "VALOR": [100.0],
        })
        out = filtrar_janela_recente(df, referencia=self._REF)
        # corte = referencia - dias, comparacao >= : a borda exata fica
        assert len(out) == 1

    def test_exclui_fora_da_janela(self):
        fora = self._REF - timedelta(days=JANELA_PIPELINE_DIAS + 1)
        df = pd.DataFrame({
            "DATA_CADASTRO": [fora],
            "VALOR": [100.0],
        })
        out = filtrar_janela_recente(df, referencia=self._REF)
        assert out.empty

    def test_data_nula_e_excluida(self):
        df = pd.DataFrame({
            "DATA_CADASTRO": [pd.NaT, self._REF],
            "VALOR": [100.0, 200.0],
        })
        out = filtrar_janela_recente(df, referencia=self._REF)
        # NaT >= corte e sempre False -> linha nula nunca entra na janela
        assert len(out) == 1
        assert out["VALOR"].tolist() == [200.0]

    def test_parametro_dias_customizado_sobrepoe_default(self):
        df = pd.DataFrame({
            "DATA_CADASTRO": [self._REF - timedelta(days=10)],
            "VALOR": [100.0],
        })
        out = filtrar_janela_recente(df, dias=7, referencia=self._REF)
        assert out.empty

    def test_sem_referencia_usa_now(self):
        df = pd.DataFrame({
            "DATA_CADASTRO": [datetime.now()],
            "VALOR": [100.0],
        })
        out = filtrar_janela_recente(df)  # referencia default -> now()
        assert len(out) == 1

    def test_df_vazio_devolve_copia(self):
        df = pd.DataFrame(columns=["DATA_CADASTRO", "VALOR"])
        out = filtrar_janela_recente(df, referencia=self._REF)
        assert out.empty
        assert out is not df

    def test_sem_coluna_data_cadastro_devolve_copia(self):
        df = pd.DataFrame({"VALOR": [100.0]})
        out = filtrar_janela_recente(df, referencia=self._REF)
        assert out["VALOR"].tolist() == [100.0]
        assert out is not df


@pytest.fixture
def df_pagos_gerais():
    return pd.DataFrame({
        "LOJA": ["A", "A", "B"],
        "REGIAO": ["R1", "R1", "R2"],
        "CONSULTOR": ["João", "Maria", "Pedro"],
        "VALOR": [1000.0, 500.0, 0.0],
        "pontos": [100.0, 50.0, 0.0],
    })


@pytest.mark.unit
class TestCalcularKpisGerais:
    def test_totais_metas_e_contagens(self, df_pagos_gerais, sem_feriados):
        df_metas = pd.DataFrame({"META_PRATA": [10000.0], "META_OURO": [20000.0]})
        df_metas_produto = pd.DataFrame({"MIX": [5000.0]})
        r = calcular_kpis_gerais(
            df_pagos_gerais, df_metas, df_metas_produto,
            ano=2026, mes=3, dia_atual=16,
        )
        assert r["total_vendas"] == pytest.approx(1500.0)
        assert r["total_pontos"] == pytest.approx(150.0)
        assert r["total_transacoes"] == 2  # VALOR > 0
        assert r["meta_prata"] == pytest.approx(10000.0)
        assert r["meta_ouro"] == pytest.approx(20000.0)
        assert r["meta_mix"] == pytest.approx(5000.0)
        assert r["perc_ating_prata"] == pytest.approx(1.5)
        assert r["ticket_medio"] == pytest.approx(750.0)
        assert r["num_lojas"] == 2
        assert r["num_consultores"] == 3
        assert r["num_regioes"] == 2

    def test_meta_mix_soma_componentes_sem_coluna_mix(
        self, df_pagos_gerais, sem_feriados
    ):
        df_metas = pd.DataFrame({"META_PRATA": [0.0]})
        # Sem coluna "MIX" → soma os componentes canônicos
        df_metas_produto = pd.DataFrame({
            "CNC": [100.0], "CLT": [200.0], "SAQUE": [300.0],
            "CONSIGNADO": [400.0], "FGTS_ANT_BENEF_13": [500.0],
        })
        r = calcular_kpis_gerais(
            df_pagos_gerais, df_metas, df_metas_produto,
            ano=2026, mes=3, dia_atual=16,
        )
        assert r["meta_mix"] == pytest.approx(1500.0)

    def test_derivados_de_dias_uteis(self, df_pagos_gerais, sem_feriados):
        du_total, du_dec, _ = calcular_dias_uteis(2026, 3, 16)
        df_metas = pd.DataFrame({"META_PRATA": [10000.0]})
        r = calcular_kpis_gerais(
            df_pagos_gerais, df_metas, pd.DataFrame(),
            ano=2026, mes=3, dia_atual=16,
        )
        assert r["media_du"] == pytest.approx(1500 / du_dec)
        assert r["media_du_pontos"] == pytest.approx(150 / du_dec)
        assert r["meta_diaria_pts"] == pytest.approx(10000 / du_total)
        assert r["meta_diaria"] == r["meta_diaria_pts"]  # alias

    def test_metas_ausentes_nao_quebram(self, df_pagos_gerais, sem_feriados):
        r = calcular_kpis_gerais(
            df_pagos_gerais, pd.DataFrame(), pd.DataFrame(),
            ano=2026, mes=3, dia_atual=16,
        )
        assert r["meta_prata"] == 0
        assert r["perc_ating_prata"] == 0
        assert r["meta_mix"] == 0

    def test_exclui_supervisores_na_contagem(self, df_pagos_gerais, sem_feriados):
        sup = pd.DataFrame({"SUPERVISOR": ["João"]})
        r = calcular_kpis_gerais(
            df_pagos_gerais, pd.DataFrame(), pd.DataFrame(),
            ano=2026, mes=3, dia_atual=16, df_supervisores=sup,
        )
        assert r["num_consultores"] == 2  # João removido

    def test_exclui_supervisor_com_grafia_diferente_na_contagem(
        self, df_pagos_gerais, sem_feriados
    ):
        df = df_pagos_gerais.assign(
            CONSULTOR=["Djane Maria Pereira dos Santos", "Maria", "Pedro"]
        )
        sup = pd.DataFrame({"SUPERVISOR": ["DJANE MARIA PEREIRA DOS SANTOS"]})
        r = calcular_kpis_gerais(
            df, pd.DataFrame(), pd.DataFrame(),
            ano=2026, mes=3, dia_atual=16, df_supervisores=sup,
        )
        assert r["num_consultores"] == 2


@pytest.mark.unit
class TestCalcularKpisAnalise:
    def test_vazio(self):
        df = pd.DataFrame({"VALOR": [100.0]})
        r = calcular_kpis_analise(pd.DataFrame(), df, 10)
        assert r == {
            "valor_analise": 0, "qtd_analise": 0, "ticket_medio_analise": 0,
            "media_diaria_analise": 0, "variacao_analise": 0,
            "valor_analise_mc": 0, "qtd_analise_mc": 0,
        }

    def test_calculo(self):
        df_analise = pd.DataFrame({"VALOR": [1000.0, 500.0]})
        df = pd.DataFrame({"VALOR": [2000.0]})
        r = calcular_kpis_analise(df_analise, df, du_decorridos=10)
        assert r["valor_analise"] == pytest.approx(1500.0)
        assert r["qtd_analise"] == 2
        assert r["ticket_medio_analise"] == pytest.approx(750.0)
        assert r["media_diaria_analise"] == pytest.approx(150.0)
        # total digitado = 2000 + 1500 = 3500 → média 350; 150/350 = 42.857%
        assert r["variacao_analise"] == pytest.approx(150 / 350 * 100)

    def test_sem_pagos_frame_vazio_com_valor(self):
        # Ramo "sem pagos" do app.py: os pagos chegam como frame vazio
        # COM a coluna VALOR. Antes o app passava pd.DataFrame() sem
        # colunas e a funcao levantava KeyError com analise nao vazia.
        df_analise = pd.DataFrame({"VALOR": [1000.0, 500.0]})
        sem_pagos = pd.DataFrame({"VALOR": pd.Series(dtype=float)})
        r = calcular_kpis_analise(df_analise, sem_pagos, du_decorridos=5)
        assert r["valor_analise"] == pytest.approx(1500.0)
        # Sem pagos, o pipeline e todo o digitado: variacao = 100%.
        assert r["variacao_analise"] == pytest.approx(100.0)

    def test_pagos_sem_coluna_valor_falha_alto(self):
        # A funcao NAO tolera frame de pagos sem VALOR — no caminho
        # normal isso seria frame malformado; quem chama sem pagos deve
        # passar o frame vazio com a coluna (ver teste acima).
        df_analise = pd.DataFrame({"VALOR": [1000.0]})
        with pytest.raises(KeyError):
            calcular_kpis_analise(df_analise, pd.DataFrame(), 5)


@pytest.mark.unit
class TestSepararCanceladosLiquidos:
    def test_sem_coluna_classificacao(self):
        # Retrocompat: sem CLASSIFICACAO, tudo é liquido.
        df = pd.DataFrame({"VALOR": [1.0, 2.0]})
        liq, n_redig, n_recup = separar_cancelados_liquidos(df)
        assert len(liq) == 2
        assert n_redig == 0
        assert n_recup == 0

    def test_com_classificacao(self):
        df = pd.DataFrame({
            "VALOR": [1.0, 2.0, 3.0, 4.0],
            "CLASSIFICACAO": [
                "liquido", "redigitada", "recuperada", "liquido",
            ],
        })
        liq, n_redig, n_recup = separar_cancelados_liquidos(df)
        assert len(liq) == 2
        assert n_redig == 1
        assert n_recup == 1


@pytest.mark.unit
class TestCalcularKpisCancelados:
    def test_vazio(self):
        r = calcular_kpis_cancelados(pd.DataFrame(), pd.DataFrame(), pd.DataFrame())
        assert r == {
            "valor_cancelados": 0,
            "qtd_cancelados": 0,
            "indice_perda": 0,
            "qtd_bruto": 0,
            "qtd_redigitadas": 0,
            "qtd_recuperadas": 0,
            "valor_cancelados_mc": 0,
            "qtd_cancelados_mc": 0,
        }

    def test_indice_perda(self):
        df_canc = pd.DataFrame({"VALOR": [500.0]})
        df = pd.DataFrame({"VALOR": [100.0, 200.0]})  # 2 pagos
        df_analise = pd.DataFrame({"VALOR": [300.0]})  # 1 análise
        r = calcular_kpis_cancelados(df_canc, df, df_analise)
        assert r["valor_cancelados"] == pytest.approx(500.0)
        assert r["qtd_cancelados"] == 1
        # 1 / (2 + 1 + 1) = 25%
        assert r["indice_perda"] == pytest.approx(25.0)
        # Sem CLASSIFICACAO: bruto = liquido, sem contexto.
        assert r["qtd_bruto"] == 1
        assert r["qtd_redigitadas"] == 0
        assert r["qtd_recuperadas"] == 0

    def test_liquido_exclui_redigitada_e_recuperada(self):
        df_canc = pd.DataFrame({
            "VALOR": [500.0, 300.0, 200.0, 100.0],
            "CLASSIFICACAO": [
                "liquido", "redigitada", "recuperada", "liquido",
            ],
        })
        df = pd.DataFrame({"VALOR": [100.0, 200.0]})  # 2 pagos
        df_analise = pd.DataFrame({"VALOR": [300.0]})  # 1 análise
        r = calcular_kpis_cancelados(df_canc, df, df_analise)
        # Só os 2 liquidos contam (500 + 100).
        assert r["valor_cancelados"] == pytest.approx(600.0)
        assert r["qtd_cancelados"] == 2
        assert r["qtd_bruto"] == 4
        assert r["qtd_redigitadas"] == 1
        assert r["qtd_recuperadas"] == 1
        # churn = 2 / (2 + 2 + 1) = 40%
        assert r["indice_perda"] == pytest.approx(40.0)


@pytest.mark.unit
class TestCalcularAssertividadeConsultores:
    def test_vazio(self):
        r = calcular_assertividade_consultores(
            pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
        )
        assert r["assertividade_org"] == 100.0
        assert r["total_redigitadas"] == 0
        assert r["por_consultor"].empty
        # O recorte "das quais MC" de 07/12/2026 foi removido em 10/12.
        assert "total_propostas_mc" not in r
        assert "total_redigitadas_mc" not in r

    def test_por_consultor(self):
        # Pagas: A=2, B=1
        df = pd.DataFrame({
            "CONSULTOR": ["A", "A", "B"],
            "VALOR": [1.0, 1.0, 1.0],
        })
        # Em análise: A=1
        df_analise = pd.DataFrame({"CONSULTOR": ["A"], "VALOR": [1.0]})
        # Canceladas (bruto): A=2 (1 redigitada), B=1
        df_canc = pd.DataFrame({
            "CONSULTOR": ["A", "A", "B"],
            "VALOR": [1.0, 1.0, 1.0],
            "CLASSIFICACAO": ["redigitada", "liquido", "liquido"],
        })
        r = calcular_assertividade_consultores(df_canc, df, df_analise)
        por = r["por_consultor"].set_index("CONSULTOR")
        # A: total = 2 + 1 + 2 = 5; redig = 1 → 80%
        assert por.loc["A", "total_propostas"] == 5
        assert por.loc["A", "redigitadas"] == 1
        assert por.loc["A", "assertividade"] == pytest.approx(80.0)
        # B: total = 1 + 0 + 1 = 2; redig = 0 → 100%
        assert por.loc["B", "total_propostas"] == 2
        assert por.loc["B", "assertividade"] == pytest.approx(100.0)
        # Org: total = 7, redig = 1
        assert r["total_propostas"] == 7
        assert r["total_redigitadas"] == 1
        assert r["assertividade_org"] == pytest.approx((1 - 1 / 7) * 100)


@pytest.mark.unit
class TestCalcularOportunidadesPerdidas:
    def test_vazio(self):
        r = calcular_oportunidades_perdidas(pd.DataFrame())
        assert r == {"qtd_perdidas": 0, "valor_perdido": 0.0}

    def test_sem_coluna_retorna_zero(self):
        df = pd.DataFrame({"VALOR": [1000.0]})
        r = calcular_oportunidades_perdidas(df)
        assert r == {"qtd_perdidas": 0, "valor_perdido": 0.0}

    def test_conta_apenas_recuperada_outro(self):
        df = pd.DataFrame({
            "VALOR": [1000.0, 500.0, 300.0],
            "RECUPERADA_OUTRO": [True, False, True],
        })
        r = calcular_oportunidades_perdidas(df)
        assert r["qtd_perdidas"] == 2
        assert r["valor_perdido"] == pytest.approx(1300.0)

    def test_coluna_flag_por_nivel(self):
        # Supervisor/gerente usam colunas de loja/regiao.
        df = pd.DataFrame({
            "VALOR": [100.0, 200.0, 400.0],
            "RECUPERADA_OUTRA_LOJA": [True, False, True],
        })
        r = calcular_oportunidades_perdidas(df, "RECUPERADA_OUTRA_LOJA")
        assert r["qtd_perdidas"] == 2
        assert r["valor_perdido"] == pytest.approx(500.0)


@pytest.mark.unit
class TestCalcularMediasDuPorNivel:
    def test_medias(self):
        df = pd.DataFrame({
            "LOJA": ["A", "A", "B"],
            "CONSULTOR": ["João", "Maria", "Pedro"],
            "VALOR": [1000.0, 500.0, 600.0],
        })
        r = calcular_medias_du_por_nivel(df, du_decorridos=10)
        # lojas: A=1500, B=600 → média 1050 → /10 = 105
        assert r["num_lojas"] == 2
        assert r["media_du_loja"] == pytest.approx(105.0)
        # consultores: 1000,500,600 → média 700 → /10 = 70
        assert r["num_consultores"] == 3
        assert r["media_du_consultor"] == pytest.approx(70.0)

    def test_exclui_supervisores(self):
        df = pd.DataFrame({
            "LOJA": ["A", "A"],
            "CONSULTOR": ["João", "Maria"],
            "VALOR": [1000.0, 500.0],
        })
        sup = pd.DataFrame({"SUPERVISOR": ["João"]})
        r = calcular_medias_du_por_nivel(df, 10, df_supervisores=sup)
        assert r["num_consultores"] == 1

    def test_exclui_loja_backoffice(self):
        # Vai e Vem (backoffice) não entra na média por loja nem na
        # média por consultor.
        df = pd.DataFrame({
            "LOJA": ["A", "VAI E VEM"],
            "CONSULTOR": ["João", "Amos"],
            "VALOR": [1000.0, 500.0],
        })
        r = calcular_medias_du_por_nivel(df, du_decorridos=10)
        assert r["num_lojas"] == 1
        assert r["media_du_loja"] == pytest.approx(100.0)
        assert r["num_consultores"] == 1
        assert r["media_du_consultor"] == pytest.approx(100.0)


@pytest.mark.unit
class TestCalcularMediasOrganizacao:
    def _df(self):
        return pd.DataFrame({
            "REGIAO": ["R1", "R2", "ALEXANDRE"],
            "LOJA": ["A", "B", "C"],
            "CONSULTOR": ["João", "Maria", "Pedro"],
            "categoria_codigo": ["CNC", "CNC", "CNC"],
            "VALOR": [1000.0, 2000.0, 9999.0],
        })

    def test_perfil_none_retorna_vazio(self):
        assert calcular_medias_organizacao(self._df(), 1, perfil=None) == {}

    def test_perfil_desconhecido_retorna_vazio(self):
        assert calcular_medias_organizacao(self._df(), 1, perfil="diretor") == {}

    def test_du_zero_retorna_vazio(self):
        assert calcular_medias_organizacao(
            self._df(), 0, perfil="gerente_comercial"
        ) == {}

    def test_gerente_exclui_regiao_alexandre(self):
        medias = calcular_medias_organizacao(
            self._df(), du_decorridos=1, perfil="gerente_comercial"
        )
        # R1=1000, R2=2000 (ALEXANDRE fora) → média 1500
        assert medias["CNC"] == pytest.approx(1500.0)

    def test_consultor_exclui_supervisores(self):
        sup = pd.DataFrame({"SUPERVISOR": ["Pedro"]})
        medias = calcular_medias_organizacao(
            self._df(), du_decorridos=1, perfil="consultor", df_sup=sup,
        )
        # João=1000, Maria=2000 (Pedro removido) → média 1500
        assert medias["CNC"] == pytest.approx(1500.0)

    def test_supervisor_agrupa_por_loja(self):
        # Sem exclusão de região → A=1000, B=2000, C=9999 → média 4333
        medias = calcular_medias_organizacao(
            self._df(), du_decorridos=1, perfil="supervisor",
        )
        assert medias["CNC"] == pytest.approx((1000 + 2000 + 9999) / 3)


@pytest.mark.unit
class TestCalcularMetasProdutoDiarias:
    def test_valores_e_metas_por_produto(self):
        df = pd.DataFrame({
            "LOJA": ["A", "A"],
            "categoria_codigo": ["CNC", "SAQUE"],
            "VALOR": [1000.0, 500.0],
        })
        df_metas_produto = pd.DataFrame({
            "LOJA": ["A"], "CNC": [3000.0], "SAQUE": [2000.0],
        })
        res = calcular_metas_produto_diarias(
            df, df_metas_produto, du_total=20, du_decorridos=10,
        )
        by = {r["produto"]: r for r in res}
        cnc = by["CNC"]
        assert cnc["valor_atual"] == pytest.approx(1000.0)
        assert cnc["meta_total"] == pytest.approx(3000.0)
        assert cnc["ritmo_diario"] == pytest.approx(100.0)
        assert cnc["meta_diaria"] == pytest.approx(150.0)
        assert cnc["perc_atingido"] == pytest.approx(1000 / 3000 * 100)
        assert cnc["projecao"] == pytest.approx(2000.0)

    def test_consignado_soma_novo_refin_e_portabilidade(self):
        """A meta CONSIGNADO cobre Novo + Refin + Portabilidade; o
        realizado precisa somar os tres (10/2026: 39% sem Portabilidade
        contra 57% reais)."""
        df = pd.DataFrame({
            "LOJA": ["A", "A", "A"],
            "categoria_codigo": ["CONSIG_BMG", "CONSIG_C6", "PORTABILIDADE"],
            "VALOR": [1000.0, 500.0, 1500.0],
        })
        df_metas_produto = pd.DataFrame({
            "LOJA": ["A"], "CONSIGNADO": [6000.0],
        })
        res = calcular_metas_produto_diarias(
            df, df_metas_produto, du_total=20, du_decorridos=10,
        )
        consig = {r["produto"]: r for r in res}["CONSIGNADO"]
        assert consig["valor_atual"] == pytest.approx(3000.0)
        assert consig["perc_atingido"] == pytest.approx(50.0)


@pytest.mark.unit
class TestCalcularKpisQtdProdutos:
    def test_quantidades_analise_e_meta(self):
        df = pd.DataFrame({
            "LOJA": ["A", "A"],
            "is_emissao_cartao": [True, True],
            "is_super_conta": [False, True],
            "is_bmg_med": [False, False],
            "is_seguro_vida": [False, False],
        })
        df_analise = pd.DataFrame({
            "SUBTIPO": ["SUPER CONTA", None],
            "TIPO OPER.": ["CARTÃO BENEFICIO", "BMG MED"],
            "TIPO_PRODUTO": ["EMISSAO", "BMG MED"],
        })
        df_metas_produto = pd.DataFrame({
            "LOJA": ["A"], "EMISSAO": [5.0], "SUPER_CONTA": [3.0],
            "BMG_MED": [2.0], "VIDA_FAMILIAR": [1.0],
        })
        res = calcular_kpis_qtd_produtos(
            df, df_analise, df_metas_produto, du_total=20, du_decorridos=10,
        )
        by = {r["produto"]: r for r in res}
        assert set(by) == {"EMISSAO", "SUPER_CONTA", "BMG_MED", "VIDA_FAMILIAR"}

        emissao = by["EMISSAO"]
        assert emissao["qtd_paga"] == 2
        assert emissao["qtd_analise"] == 1  # TIPO_PRODUTO EMISSAO
        assert emissao["meta"] == pytest.approx(5.0)
        assert emissao["perc_atingido"] == pytest.approx(40.0)

        assert by["SUPER_CONTA"]["qtd_paga"] == 1
        assert by["SUPER_CONTA"]["qtd_analise"] == 1  # SUBTIPO == SUPER CONTA
        assert by["BMG_MED"]["qtd_analise"] == 1  # TIPO OPER. BMG MED

    def test_media_ref_a_partir_de_df_org(self):
        df = pd.DataFrame({"LOJA": ["A"], "is_emissao_cartao": [True]})
        df_org = pd.DataFrame({"is_emissao_cartao": [True, True, True]})
        res = calcular_kpis_qtd_produtos(
            df, pd.DataFrame(), pd.DataFrame(),
            du_total=20, du_decorridos=10, df_org=df_org, org_norm=3,
        )
        emissao = next(r for r in res if r["produto"] == "EMISSAO")
        # qtd_org = 3, normalizado por 3 → media_ref = 1.0
        assert emissao["media_ref"] == pytest.approx(1.0)

    def test_consultor_com_producao_em_duas_lojas_usa_meta_da_principal(self):
        """Meta de acelerador é alvo INDIVIDUAL (6 em PRATA) — somar as
        lojas ativas dobraria a meta de quem produziu nas duas no mês
        (transferência): 6 + 6 = 12 em vez de 6. Com um único
        consultor no recorte, a meta vem só da loja principal dele
        (maior pontuação — mesmo critério de ``resolver_loja_principal``)."""
        df = pd.DataFrame({
            "LOJA": ["A", "B"],
            "CONSULTOR": ["Ana", "Ana"],
            "pontos": [10.0, 50.0],  # loja B tem mais pontos → principal
            "is_emissao_cartao": [True, True],
            "is_super_conta": [False, False],
            "is_bmg_med": [False, False],
            "is_seguro_vida": [False, False],
        })
        df_metas_produto = pd.DataFrame({
            "LOJA": ["A", "B"],
            "EMISSAO": [6.0, 6.0],
            "SUPER_CONTA": [6.0, 6.0],
            "BMG_MED": [6.0, 6.0],
            "VIDA_FAMILIAR": [6.0, 6.0],
        })
        res = calcular_kpis_qtd_produtos(
            df, pd.DataFrame(), df_metas_produto, du_total=20, du_decorridos=10,
        )
        emissao = next(r for r in res if r["produto"] == "EMISSAO")
        assert emissao["meta"] == pytest.approx(6.0)  # não 12

    def test_org_wide_com_metas_escopo_loja_nao_define_meta_de_acelerador(self):
        """A empresa não define alvo de acelerador por loja — o alvo
        só existe no escopo CONSULTOR. Um recorte que NÃO é de um
        único consultor (várias pessoas) usa a meta de escopo LOJA
        passada pelo chamador, que estruturalmente não tem as colunas
        de acelerador — a meta fica 0 para todos os quatro, nunca
        extrapolada (meta individual × headcount)."""
        df = pd.DataFrame({
            "LOJA": ["A", "B"],
            "CONSULTOR": ["Ana", "Bruno"],
            "is_emissao_cartao": [True, True],
            "is_super_conta": [False, False],
            "is_bmg_med": [False, False],
            "is_seguro_vida": [False, False],
        })
        df_metas_produto = pd.DataFrame(  # escopo LOJA: sem colunas de acelerador
            {"LOJA": ["A", "B"], "CNC": [20000.0, 20000.0]}
        )
        res = calcular_kpis_qtd_produtos(
            df, pd.DataFrame(), df_metas_produto, du_total=20, du_decorridos=10,
        )
        assert all(r["meta"] == 0 for r in res)


# ══════════════════════════════════════════════════════════════════
# Fixtures/kwargs-builders compartilhados pelas 6 classes de
# obter_*_periodo e por TestLimparCacheKpis.
#
# O cenário de RLS é sempre o mesmo: dois "gerentes" com o MESMO role
# e escopos diferentes (perfil A: regiões R1/R2; perfil B: região R3)
# — o caso mais próximo de um vazamento de RLS entre perfis (ver
# docstring de ``_chave_kpis``: role sozinho não separa dois gerentes).
# ══════════════════════════════════════════════════════════════════

_MES, _ANO, _DIA_ATUAL, _DU_DECORRIDOS = 6, 2026, 16, 10

_PERFIL_A = {"perfil": "gerente_comercial", "escopo": ["R1", "R2"]}
_PERFIL_B = {"perfil": "gerente_comercial", "escopo": ["R3"]}


@pytest.fixture
def df_metas_produto_periodo():
    """Metas por produto fixas (só LOJA "A"): a soma de componentes do
    MIX em ``calcular_kpis_gerais`` não é filtrada por LOJA, então o
    valor é o mesmo em qualquer cenário — as funções que SÃO filtradas
    por LOJA (metas_prod_diarias/kpis_qtd) simplesmente zeram para
    lojas ausentes aqui, sem erro."""
    return pd.DataFrame({
        "LOJA": ["A"],
        "CNC": [3000.0],
        "CLT": [0.0],
        "SAQUE": [2000.0],
        "CONSIGNADO": [0.0],
        "FGTS_ANT_BENEF_13": [0.0],
        "EMISSAO": [5.0],
        "SUPER_CONTA": [3.0],
        "BMG_MED": [2.0],
        "VIDA_FAMILIAR": [1.0],
    })


@pytest.fixture
def df_escopo_a():
    """Escopo A: lojas A/B, regiões R1/R2. total_vendas = 1800."""
    return pd.DataFrame({
        "LOJA": ["A", "A", "B"],
        "REGIAO": ["R1", "R1", "R2"],
        "CONSULTOR": ["João", "Maria", "Pedro"],
        "categoria_codigo": ["CNC", "SAQUE", "CNC"],
        "VALOR": [1000.0, 500.0, 300.0],
        "pontos": [100.0, 50.0, 30.0],
        "is_super_conta": [False, False, False],
        "is_emissao_cartao": [False, False, False],
        "is_bmg_med": [False, False, False],
        "is_seguro_vida": [False, False, False],
        "DATA": pd.to_datetime(
            ["2026-06-01", "2026-06-01", "2026-06-02"]
        ),
    })


@pytest.fixture
def df_escopo_b():
    """Escopo B: loja C, região R3. total_vendas = 9999 (não colide
    com o total de A)."""
    return pd.DataFrame({
        "LOJA": ["C"],
        "REGIAO": ["R3"],
        "CONSULTOR": ["Ana"],
        "categoria_codigo": ["SAQUE"],
        "VALOR": [9999.0],
        "pontos": [999.0],
        "is_super_conta": [False],
        "is_emissao_cartao": [False],
        "is_bmg_med": [False],
        "is_seguro_vida": [False],
        "DATA": pd.to_datetime(["2026-06-03"]),
    })


def _df_metas():
    return pd.DataFrame({"META_PRATA": [10000.0], "META_OURO": [20000.0]})


def _df_analise_periodo():
    return pd.DataFrame({
        "VALOR": [200.0],
        "SUBTIPO": ["OUTRO"],
        "TIPO OPER.": ["OUTRO"],
    })


def _df_cancelados_periodo():
    return pd.DataFrame({"VALOR": [100.0], "CLASSIFICACAO": ["liquido"]})


def _df_sup_vazio():
    return pd.DataFrame(columns=["SUPERVISOR"])


def _kwargs_gerais(ss, df, perfil, df_metas_produto, role="gerente_comercial"):
    return dict(
        session_state=ss,
        mes=_MES,
        ano=_ANO,
        role=role,
        perfil_efetivo=perfil,
        df=df,
        df_metas=_df_metas(),
        df_metas_produto=df_metas_produto,
        dia_atual=_DIA_ATUAL,
        df_sup=_df_sup_vazio(),
    )


def _kwargs_pipeline(ss, df, perfil, role="gerente_comercial"):
    return dict(
        session_state=ss,
        mes=_MES,
        ano=_ANO,
        role=role,
        perfil_efetivo=perfil,
        df=df,
        df_analise=_df_analise_periodo(),
        df_cancelados=_df_cancelados_periodo(),
        du_decorridos=_DU_DECORRIDOS,
    )


def _kwargs_medias(ss, df, perfil, role="gerente_comercial"):
    return dict(
        session_state=ss,
        mes=_MES,
        ano=_ANO,
        role=role,
        perfil_efetivo=perfil,
        df=df,
        du_decorridos=_DU_DECORRIDOS,
        df_sup=_df_sup_vazio(),
    )


def _kwargs_medias_organizacao(ss, df_full, perfil, role="gerente_comercial"):
    return dict(
        session_state=ss,
        mes=_MES,
        ano=_ANO,
        role=role,
        perfil_efetivo=perfil,
        df_full=df_full,
        du_decorridos=_DU_DECORRIDOS,
        df_sup_full=_df_sup_vazio(),
    )


def _kwargs_metas_prod_diarias(
    ss, df, perfil, df_metas_produto, role="gerente_comercial"
):
    return dict(
        session_state=ss,
        mes=_MES,
        ano=_ANO,
        role=role,
        perfil_efetivo=perfil,
        df=df,
        df_metas=_df_metas(),
        df_metas_produto=df_metas_produto,
        df_sup=_df_sup_vazio(),
        dia_atual=_DIA_ATUAL,
        du_decorridos=_DU_DECORRIDOS,
    )


def _kwargs_kpis_qtd(
    ss, df, perfil, df_metas_produto, df_full, role="gerente_comercial"
):
    return dict(
        session_state=ss,
        mes=_MES,
        ano=_ANO,
        role=role,
        perfil_efetivo=perfil,
        df=df,
        df_metas=_df_metas(),
        df_metas_produto=df_metas_produto,
        df_sup=_df_sup_vazio(),
        df_analise=_df_analise_periodo(),
        df_full=df_full,
        df_sup_full=_df_sup_vazio(),
        dia_atual=_DIA_ATUAL,
        du_decorridos=_DU_DECORRIDOS,
    )


# Entradas que compoem a REVISAO (7o componente de `_chave_kpis`) de
# cada `obter_*_periodo` — espelha, por nome de parametro, o que a
# funcao passa a `_revisao_entradas`. Fica aqui, e nao inline em cada
# teste, para que uma entrada nova esquecida em `gerais.py` apareca
# como chave divergente num unico lugar.
_ENTRADAS_REVISAO = {
    "_kpis_gerais_chave": (
        "df", "df_metas", "df_metas_produto", "df_sup", "dia_atual",
    ),
    "_kpis_pipeline_chave": (
        "df", "df_analise", "df_cancelados", "du_decorridos",
    ),
    "_medias_chave": ("df", "df_sup", "du_decorridos", "peso_headcount"),
    "_medias_organizacao_chave": ("df_full", "df_sup_full", "du_decorridos"),
    "_metas_prod_diarias_chave": (
        "df", "df_metas", "df_metas_produto", "df_sup", "dia_atual",
        "du_decorridos",
    ),
    "_kpis_qtd_chave": (
        "df", "df_metas", "df_metas_produto", "df_sup", "df_analise",
        "df_full", "df_sup_full", "dia_atual", "du_decorridos",
    ),
}


# As que dependem de ``du_total`` calculado por dentro recebem o
# calendario como ultima entrada da revisao (ver TestCalendarioNaRevisao).
_REVISAO_COM_CALENDARIO = {
    "_kpis_gerais_chave", "_metas_prod_diarias_chave", "_kpis_qtd_chave",
}


def _chave_esperada(nome_chave: str, kwargs: dict, ss) -> tuple:
    """Reconstroi a chave que a `obter_*_periodo` deve ter gravado."""
    entradas = [kwargs.get(n) for n in _ENTRADAS_REVISAO[nome_chave]]
    if nome_chave in _REVISAO_COM_CALENDARIO:
        entradas.append(
            _revisao_calendario(
                kwargs["mes"], kwargs["ano"], kwargs["dia_atual"]
            )
        )
    return _chave_kpis(
        kwargs["mes"],
        kwargs["ano"],
        kwargs["role"],
        kwargs["perfil_efetivo"],
        ss,
        _revisao_entradas(*entradas),
    )


@pytest.mark.unit
class TestObterKpisGeraisPeriodo:
    """``obter_kpis_gerais_periodo`` — KPIs gerais do período + o trio
    de VALOR (meta_global_valor/perc_ating_valor/gap_valor), com cache
    em ``_kpis_gerais_cache``/``_kpis_gerais_chave``."""

    def test_cache_miss_dispara_calculo_e_grava_estado(
        self, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        ss = {}
        kwargs = _kwargs_gerais(
            ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo
        )
        resultado = obter_kpis_gerais_periodo(**kwargs)

        chave_esperada = _chave_esperada("_kpis_gerais_chave", kwargs, ss)
        assert ss.get("_kpis_gerais_chave") == chave_esperada
        assert resultado["total_vendas"] == pytest.approx(1800.0)
        assert ss["_kpis_gerais_cache"]["total_vendas"] == pytest.approx(1800.0)
        # Cache é o PRÓPRIO dict de retorno, não um wrapper.
        assert ss["_kpis_gerais_cache"] is resultado

    def test_cache_hit_nao_recalcula(
        self, monkeypatch, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        original = kpis_gerais_module.calcular_kpis_gerais
        chamadas = []

        def _espiao(*args, **kwargs):
            chamadas.append(1)
            return original(*args, **kwargs)

        monkeypatch.setattr(kpis_gerais_module, "calcular_kpis_gerais", _espiao)

        ss = {}
        kwargs = _kwargs_gerais(ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo)

        resultado_1 = obter_kpis_gerais_periodo(**kwargs)
        assert len(chamadas) == 1
        cache_id_apos_miss = id(ss["_kpis_gerais_cache"])

        resultado_2 = obter_kpis_gerais_periodo(**kwargs)
        assert len(chamadas) == 1  # não recalculou na segunda chamada
        assert id(ss["_kpis_gerais_cache"]) == cache_id_apos_miss
        assert resultado_1 == resultado_2

    def test_mudanca_escopo_invalida_e_recalcula(
        self, df_escopo_a, df_escopo_b, df_metas_produto_periodo, sem_feriados
    ):
        """Dois gerentes com o MESMO role, escopos diferentes — o caso
        mais próximo de um vazamento de RLS entre perfis."""
        ss = {}
        resultado_a = obter_kpis_gerais_periodo(
            **_kwargs_gerais(ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo)
        )
        assert resultado_a["total_vendas"] == pytest.approx(1800.0)
        chave_apos_a = ss["_kpis_gerais_chave"]

        resultado_b = obter_kpis_gerais_periodo(
            **_kwargs_gerais(ss, df_escopo_b, _PERFIL_B, df_metas_produto_periodo)
        )
        assert ss["_kpis_gerais_chave"] != chave_apos_a

        # B não pode herdar o total cacheado de A.
        assert resultado_b["total_vendas"] == pytest.approx(9999.0)
        assert resultado_b["total_vendas"] != resultado_a["total_vendas"]
        # O resultado já retornado para A permanece intacto — cada
        # cálculo produz um dict NOVO, não é view do que B sobrescreveu.
        assert resultado_a["total_vendas"] == pytest.approx(1800.0)

    def test_meta_global_valor_deriva_de_meta_mix(
        self, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        ss = {}
        resultado = obter_kpis_gerais_periodo(
            **_kwargs_gerais(ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo)
        )
        # meta_mix (sem coluna MIX) = soma dos componentes: CNC 3000 + SAQUE
        # 2000 = 5000. Meta em VALOR (R$), distinta de meta_prata (PONTOS).
        assert resultado["meta_global_valor"] == pytest.approx(5000.0)
        assert resultado["perc_ating_valor"] == pytest.approx(1800 / 5000 * 100)
        assert resultado["gap_valor"] == pytest.approx(5000 - 1800)

    def test_meta_global_valor_zero_nao_gera_erro_de_divisao(
        self, df_escopo_a, sem_feriados
    ):
        """``meta_mix = 0`` (sem metas de produto) não pode gerar
        ZeroDivisionError em ``perc_ating_valor``."""
        ss = {}
        kwargs = _kwargs_gerais(ss, df_escopo_a, _PERFIL_A, pd.DataFrame())
        resultado = obter_kpis_gerais_periodo(**kwargs)
        assert resultado["meta_global_valor"] == 0
        assert resultado["perc_ating_valor"] == 0
        assert resultado["gap_valor"] == 0

    def test_cache_e_dict_com_chaves_do_calculo_mais_extras_de_valor(
        self, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        ss = {}
        obter_kpis_gerais_periodo(
            **_kwargs_gerais(ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo)
        )
        base = calcular_kpis_gerais(
            df_escopo_a, _df_metas(), df_metas_produto_periodo,
            _ANO, _MES, _DIA_ATUAL, _df_sup_vazio(),
        )
        cache = ss["_kpis_gerais_cache"]
        assert isinstance(cache, dict)
        assert set(cache.keys()) == set(base.keys()) | {
            "meta_global_valor", "perc_ating_valor", "gap_valor",
        }


@pytest.mark.unit
class TestObterKpisPipelinePeriodo:
    """``obter_kpis_pipeline_periodo`` — "Em Análise" + "Cancelados",
    retorna ``KpisPipeline``, com cache em
    ``_kpis_pipeline_cache``/``_kpis_pipeline_chave``."""

    def test_cache_miss_dispara_calculo_e_grava_estado(self, df_escopo_a):
        ss = {}
        kwargs = _kwargs_pipeline(ss, df_escopo_a, _PERFIL_A)
        resultado = obter_kpis_pipeline_periodo(**kwargs)

        chave_esperada = _chave_esperada("_kpis_pipeline_chave", kwargs, ss)
        assert ss.get("_kpis_pipeline_chave") == chave_esperada
        esperado_analise = calcular_kpis_analise(
            _df_analise_periodo(), df_escopo_a, _DU_DECORRIDOS
        )
        esperado_cancel = calcular_kpis_cancelados(
            _df_cancelados_periodo(), df_escopo_a, _df_analise_periodo()
        )
        assert resultado.kpis_analise == esperado_analise
        assert resultado.kpis_cancel == esperado_cancel
        assert ss["_kpis_pipeline_cache"] == {
            "kpis_analise": esperado_analise, "kpis_cancel": esperado_cancel,
        }

    def test_cache_hit_nao_recalcula(self, monkeypatch, df_escopo_a):
        original_analise = kpis_gerais_module.calcular_kpis_analise
        original_cancel = kpis_gerais_module.calcular_kpis_cancelados
        chamadas_analise, chamadas_cancel = [], []

        def _espiao_analise(*args, **kwargs):
            chamadas_analise.append(1)
            return original_analise(*args, **kwargs)

        def _espiao_cancel(*args, **kwargs):
            chamadas_cancel.append(1)
            return original_cancel(*args, **kwargs)

        monkeypatch.setattr(
            kpis_gerais_module, "calcular_kpis_analise", _espiao_analise
        )
        monkeypatch.setattr(
            kpis_gerais_module, "calcular_kpis_cancelados", _espiao_cancel
        )

        ss = {}
        kwargs = _kwargs_pipeline(ss, df_escopo_a, _PERFIL_A)

        resultado_1 = obter_kpis_pipeline_periodo(**kwargs)
        assert len(chamadas_analise) == 1
        assert len(chamadas_cancel) == 1
        cache_id_apos_miss = id(ss["_kpis_pipeline_cache"])

        resultado_2 = obter_kpis_pipeline_periodo(**kwargs)
        assert len(chamadas_analise) == 1
        assert len(chamadas_cancel) == 1
        assert id(ss["_kpis_pipeline_cache"]) == cache_id_apos_miss
        assert resultado_1 == resultado_2

    def test_mudanca_escopo_invalida_e_recalcula(self, df_escopo_a, df_escopo_b):
        ss = {}
        resultado_a = obter_kpis_pipeline_periodo(
            **_kwargs_pipeline(ss, df_escopo_a, _PERFIL_A)
        )
        esperado_a = calcular_kpis_cancelados(
            _df_cancelados_periodo(), df_escopo_a, _df_analise_periodo()
        )
        assert resultado_a.kpis_cancel == esperado_a
        chave_apos_a = ss["_kpis_pipeline_chave"]

        resultado_b = obter_kpis_pipeline_periodo(
            **_kwargs_pipeline(ss, df_escopo_b, _PERFIL_B)
        )
        assert ss["_kpis_pipeline_chave"] != chave_apos_a
        esperado_b = calcular_kpis_cancelados(
            _df_cancelados_periodo(), df_escopo_b, _df_analise_periodo()
        )
        # indice_perda depende de qtd_pagos (len(df)), que muda com o
        # escopo: A tem 3 linhas, B tem 1 → B não pode herdar o de A.
        assert resultado_b.kpis_cancel == esperado_b
        assert resultado_b.kpis_cancel != resultado_a.kpis_cancel
        assert resultado_a.kpis_cancel == esperado_a

    def test_retorno_e_namedtuple_com_2_campos(self, df_escopo_a):
        ss = {}
        resultado = obter_kpis_pipeline_periodo(
            **_kwargs_pipeline(ss, df_escopo_a, _PERFIL_A)
        )
        assert resultado._fields == ("kpis_analise", "kpis_cancel")
        assert isinstance(resultado, KpisPipeline)

    def test_cache_e_dict_com_as_2_chaves_do_kpis_pipeline(self, df_escopo_a):
        ss = {}
        obter_kpis_pipeline_periodo(**_kwargs_pipeline(ss, df_escopo_a, _PERFIL_A))
        cache = ss["_kpis_pipeline_cache"]
        assert isinstance(cache, dict)
        assert set(cache.keys()) == set(KpisPipeline._fields)
        assert len(cache) == 2

    def test_frames_com_mc_saem_sem_mc_e_com_a_parte_excluida(
        self, df_escopo_a
    ):
        # Contrato com o app (10/12/2026): os frames chegam COM a Margem
        # Complementar, pagos inclusive; a exclusao e interna.
        mc = "MARGEM COMPLEMENTAR"
        df = df_escopo_a.assign(SUBTIPO=["NOVO", "NOVO", mc])  # 300 MC paga
        df_analise = pd.DataFrame({
            "VALOR": [200.0, 700.0], "SUBTIPO": ["NOVO", mc],
        })
        df_canc = pd.DataFrame({
            "VALOR": [100.0, 900.0],
            "SUBTIPO": ["NOVO", mc],
            "CLASSIFICACAO": ["liquido", "liquido"],
        })
        ss = {}
        kwargs = _kwargs_pipeline(ss, df, _PERFIL_A)
        kwargs.update(df_analise=df_analise, df_cancelados=df_canc)
        analise, cancel = obter_kpis_pipeline_periodo(**kwargs)

        assert analise["valor_analise"] == pytest.approx(200.0)
        assert analise["qtd_analise"] == 1
        assert analise["valor_analise_mc"] == pytest.approx(700.0)
        assert analise["qtd_analise_mc"] == 1
        # digitado sem MC = 1500 pagos + 200 analise.
        assert analise["variacao_analise"] == pytest.approx(200 / 1700 * 100)

        assert cancel["valor_cancelados"] == pytest.approx(100.0)
        assert cancel["qtd_cancelados"] == 1
        assert cancel["valor_cancelados_mc"] == pytest.approx(900.0)
        assert cancel["qtd_cancelados_mc"] == 1
        # 1 / (2 pagos + 1 cancelado + 1 analise), todos sem MC.
        assert cancel["indice_perda"] == pytest.approx(25.0)


@pytest.mark.unit
class TestObterMediasPeriodo:
    """``obter_medias_periodo`` — médias DU por loja/consultor do
    escopo PÓS-RLS, com cache em ``_medias_cache``/``_medias_chave``."""

    def test_cache_miss_dispara_calculo_e_grava_estado(self, df_escopo_a):
        ss = {}
        kwargs = _kwargs_medias(ss, df_escopo_a, _PERFIL_A)
        resultado = obter_medias_periodo(**kwargs)

        chave_esperada = _chave_esperada("_medias_chave", kwargs, ss)
        assert ss.get("_medias_chave") == chave_esperada
        esperado = calcular_medias_du_por_nivel(
            df_escopo_a, _DU_DECORRIDOS, _df_sup_vazio()
        )
        assert resultado == esperado
        assert ss["_medias_cache"] is resultado

    def test_cache_hit_nao_recalcula(self, monkeypatch, df_escopo_a):
        original = kpis_gerais_module.calcular_medias_du_por_nivel
        chamadas = []

        def _espiao(*args, **kwargs):
            chamadas.append(1)
            return original(*args, **kwargs)

        monkeypatch.setattr(
            kpis_gerais_module, "calcular_medias_du_por_nivel", _espiao
        )

        ss = {}
        kwargs = _kwargs_medias(ss, df_escopo_a, _PERFIL_A)

        resultado_1 = obter_medias_periodo(**kwargs)
        assert len(chamadas) == 1
        cache_id_apos_miss = id(ss["_medias_cache"])

        resultado_2 = obter_medias_periodo(**kwargs)
        assert len(chamadas) == 1
        assert id(ss["_medias_cache"]) == cache_id_apos_miss
        assert resultado_1 == resultado_2

    def test_mudanca_escopo_invalida_e_recalcula(self, df_escopo_a, df_escopo_b):
        ss = {}
        resultado_a = obter_medias_periodo(
            **_kwargs_medias(ss, df_escopo_a, _PERFIL_A)
        )
        esperado_a = calcular_medias_du_por_nivel(
            df_escopo_a, _DU_DECORRIDOS, _df_sup_vazio()
        )
        assert resultado_a == esperado_a
        chave_apos_a = ss["_medias_chave"]

        resultado_b = obter_medias_periodo(
            **_kwargs_medias(ss, df_escopo_b, _PERFIL_B)
        )
        assert ss["_medias_chave"] != chave_apos_a
        esperado_b = calcular_medias_du_por_nivel(
            df_escopo_b, _DU_DECORRIDOS, _df_sup_vazio()
        )
        assert resultado_b == esperado_b
        assert resultado_b != resultado_a
        assert resultado_a == esperado_a

    def test_cache_e_dict_com_as_chaves_de_medias_du_por_nivel(self, df_escopo_a):
        ss = {}
        obter_medias_periodo(**_kwargs_medias(ss, df_escopo_a, _PERFIL_A))
        cache = ss["_medias_cache"]
        assert isinstance(cache, dict)
        # `peso_consultores` e `denominador_consultores` entraram com o
        # denominador ponderado (091): o card precisa saber por qual dos
        # dois numeros a media foi dividida para rotular o rodape.
        # `producao_lojas` e `num_lojas_digitais` entraram com a exclusao
        # do VAI E VEM da media por loja (e1bcd05, 2026-10-07): o card
        # (`kpi_cards_reforma.py`) usa a primeira como numerador da media
        # por loja e a segunda para rotular "lojas fisicas + Digital".
        assert set(cache.keys()) == {
            "media_du_loja", "media_du_consultor", "num_lojas",
            "num_consultores", "producao_consultores", "peso_consultores",
            "denominador_consultores", "producao_lojas",
            "num_lojas_digitais",
        }


@pytest.mark.unit
class TestDenominadorPonderado:
    """Denominador da media por consultor — peso (091) vs produtores.

    O ponto da mudanca nao e o tamanho da diferenca, e a DIRECAO:
    dividir por quem produziu faz a media subir quando mais gente deixa
    de produzir, enquanto o Caderno, que divide pelo gente-mes, desce.
    """

    def _df(self):
        return pd.DataFrame({
            "CONSULTOR": ["A", "B"],
            "LOJA": ["L1", "L1"],
            "VALOR": [1000.0, 3000.0],
        })

    def test_sem_peso_mantem_o_comportamento_antigo(self):
        r = calcular_medias_du_por_nivel(self._df(), 10, _df_sup_vazio())
        # (1000 + 3000) / 2 produtores / 10 DU
        assert r["media_du_consultor"] == pytest.approx(200.0)
        assert r["denominador_consultores"] == "produtores"
        assert r["num_consultores"] == 2

    def test_peso_vira_o_denominador(self):
        r = calcular_medias_du_por_nivel(
            self._df(), 10, _df_sup_vazio(), peso_headcount=4.0
        )
        # (1000 + 3000) / 4,0 gente-mes / 10 DU
        assert r["media_du_consultor"] == pytest.approx(100.0)
        assert r["denominador_consultores"] == "peso"
        assert r["peso_consultores"] == pytest.approx(4.0)
        # produtores segue exposto, como diagnostico
        assert r["num_consultores"] == 2

    def test_peso_fracionario_e_aceito(self):
        r = calcular_medias_du_por_nivel(
            self._df(), 1, _df_sup_vazio(), peso_headcount=2.5
        )
        assert r["media_du_consultor"] == pytest.approx(1600.0)

    def test_peso_zero_ou_negativo_cai_no_fallback(self):
        for peso in (0.0, -3.0):
            r = calcular_medias_du_por_nivel(
                self._df(), 10, _df_sup_vazio(), peso_headcount=peso
            )
            assert r["denominador_consultores"] == "produtores"
            assert r["media_du_consultor"] == pytest.approx(200.0)

    def test_quem_nao_produziu_nao_some_do_denominador(self):
        """O vies que a mudanca corrige, em um caso.

        Mesma producao, metade das pessoas vendendo. Pelo denominador
        antigo a media DOBRA; pelo ponderado ela nao se mexe, porque o
        denominador vem do quadro, nao da producao.
        """
        df_todos = self._df()
        df_metade = df_todos[df_todos["CONSULTOR"] == "A"].copy()
        df_metade.loc[:, "VALOR"] = 4000.0

        antigo_todos = calcular_medias_du_por_nivel(
            df_todos, 10, _df_sup_vazio())["media_du_consultor"]
        antigo_metade = calcular_medias_du_por_nivel(
            df_metade, 10, _df_sup_vazio())["media_du_consultor"]
        assert antigo_metade == pytest.approx(antigo_todos * 2)

        novo_todos = calcular_medias_du_por_nivel(
            df_todos, 10, _df_sup_vazio(), peso_headcount=2.0
        )["media_du_consultor"]
        novo_metade = calcular_medias_du_por_nivel(
            df_metade, 10, _df_sup_vazio(), peso_headcount=2.0
        )["media_du_consultor"]
        assert novo_metade == pytest.approx(novo_todos)


@pytest.mark.unit
class TestPesoHeadcountEscopo:
    """``peso_headcount_escopo`` — soma o peso do escopo ja recortado."""

    def _hc(self):
        return pd.DataFrame({
            "LOJA": ["L1", "L2"],
            "PESO": [10.5, 4.5],
            "REGIAO": ["R1", "R1"],
        })

    def test_soma_o_peso_do_escopo(self):
        assert peso_headcount_escopo(self._hc()) == pytest.approx(15.0)

    def test_consultor_selecionado_devolve_none(self):
        # A 091 agrega por LOJA; nao existe peso por pessoa. Restringir a
        # uma pessoa deixaria o denominador da loja inteira contra a
        # producao de um so.
        assert peso_headcount_escopo(self._hc(), "FULANO") is None

    def test_frame_vazio_ausente_ou_sem_coluna_devolve_none(self):
        assert peso_headcount_escopo(None) is None
        assert peso_headcount_escopo(pd.DataFrame()) is None
        assert peso_headcount_escopo(pd.DataFrame({"LOJA": ["L1"]})) is None

    def test_peso_zerado_devolve_none(self):
        df = self._hc()
        df["PESO"] = [0.0, 0.0]
        assert peso_headcount_escopo(df) is None


@pytest.mark.unit
class TestPopulacaoUnicaNumerador:
    """``producao_consultores`` — o numerador que casa com o peso.

    O peso da 091 exclui supervisor e backoffice por construcao;
    ``total_vendas`` inclui os dois desde 2026-08-10. Dividir um pelo
    outro e media sobre duas populacoes — o mesmo defeito que a 096
    corrigiu no Caderno criando ``paidByConsultants``.
    """

    def _df(self):
        return pd.DataFrame({
            "CONSULTOR": ["A", "B", "CHEFE", "DIGITADOR"],
            "LOJA": ["L1", "L1", "L1", "VAI E VEM"],
            "VALOR": [1000.0, 3000.0, 500.0, 200.0],
        })

    def _sup(self):
        return pd.DataFrame({"SUPERVISOR": ["CHEFE"]})

    def test_numerador_exclui_supervisor_e_backoffice(self):
        r = calcular_medias_du_por_nivel(
            self._df(), 10, self._sup(), peso_headcount=4.0
        )
        # 4000 dos consultores reais; os 700 de CHEFE + VAI E VEM ficam
        # no total_vendas da rede, nunca nesta media.
        assert r["producao_consultores"] == pytest.approx(4000.0)
        assert r["num_consultores"] == 2

    def test_numerador_bate_com_a_media_du_exibida(self):
        """A coerencia interna do card, em um assert.

        O numero grande (producao/peso) dividido pelos DU tem de dar
        exatamente a linha "Media DU/consultor" logo abaixo dele. Era
        isso que quebrava: o topo usava total_vendas, o rodape usava a
        populacao limpa, e os dois nao convergiam no fechamento.
        """
        r = calcular_medias_du_por_nivel(
            self._df(), 10, self._sup(), peso_headcount=4.0
        )
        media_card = r["producao_consultores"] / r["peso_consultores"]
        assert media_card / 10 == pytest.approx(r["media_du_consultor"])

    def test_numerador_vale_tambem_no_fallback_por_produtores(self):
        # Sem peso o denominador volta a ser quem produziu, mas a
        # populacao do numerador nao muda: supervisor nunca entra em
        # media por consultor (business-rules.md).
        r = calcular_medias_du_por_nivel(self._df(), 10, self._sup())
        assert r["denominador_consultores"] == "produtores"
        assert r["producao_consultores"] == pytest.approx(4000.0)
        assert r["media_du_consultor"] == pytest.approx(200.0)

    def test_frame_vazio_zera_sem_estourar(self):
        vazio = pd.DataFrame(columns=["CONSULTOR", "LOJA", "VALOR"])
        r = calcular_medias_du_por_nivel(vazio, 10, self._sup())
        assert r["producao_consultores"] == 0.0
        assert r["media_du_consultor"] == 0


@pytest.mark.unit
class TestObterMediasOrganizacaoPeriodo:
    """``obter_medias_organizacao_periodo`` — médias da organização
    inteira (PRÉ-RLS, base de comparação), com granularidade que segue
    o filtro de UI, cache em
    ``_medias_organizacao_cache``/``_medias_organizacao_chave``."""

    def test_cache_miss_dispara_calculo_e_grava_estado(self, df_escopo_a):
        ss = {}
        kwargs = _kwargs_medias_organizacao(ss, df_escopo_a, _PERFIL_A)
        resultado = obter_medias_organizacao_periodo(**kwargs)

        chave_esperada = _chave_esperada(
            "_medias_organizacao_chave", kwargs, ss
        )
        assert ss.get("_medias_organizacao_chave") == chave_esperada
        esperado = calcular_medias_organizacao(
            df_escopo_a, du_decorridos=_DU_DECORRIDOS,
            perfil="gerente_comercial", df_sup=_df_sup_vazio(),
        )
        assert resultado == esperado
        assert ss["_medias_organizacao_cache"] is resultado

    def test_cache_hit_nao_recalcula(self, monkeypatch, df_escopo_a):
        original = kpis_gerais_module.calcular_medias_organizacao
        chamadas = []

        def _espiao(*args, **kwargs):
            chamadas.append(1)
            return original(*args, **kwargs)

        monkeypatch.setattr(
            kpis_gerais_module, "calcular_medias_organizacao", _espiao
        )

        ss = {}
        kwargs = _kwargs_medias_organizacao(ss, df_escopo_a, _PERFIL_A)

        resultado_1 = obter_medias_organizacao_periodo(**kwargs)
        assert len(chamadas) == 1
        cache_id_apos_miss = id(ss["_medias_organizacao_cache"])

        resultado_2 = obter_medias_organizacao_periodo(**kwargs)
        assert len(chamadas) == 1
        assert id(ss["_medias_organizacao_cache"]) == cache_id_apos_miss
        assert resultado_1 == resultado_2

    def test_mudanca_escopo_invalida_e_recalcula(self, df_escopo_a, df_escopo_b):
        ss = {}
        resultado_a = obter_medias_organizacao_periodo(
            **_kwargs_medias_organizacao(ss, df_escopo_a, _PERFIL_A)
        )
        esperado_a = calcular_medias_organizacao(
            df_escopo_a, du_decorridos=_DU_DECORRIDOS,
            perfil="gerente_comercial", df_sup=_df_sup_vazio(),
        )
        assert resultado_a == esperado_a
        chave_apos_a = ss["_medias_organizacao_chave"]

        resultado_b = obter_medias_organizacao_periodo(
            **_kwargs_medias_organizacao(ss, df_escopo_b, _PERFIL_B)
        )
        assert ss["_medias_organizacao_chave"] != chave_apos_a
        esperado_b = calcular_medias_organizacao(
            df_escopo_b, du_decorridos=_DU_DECORRIDOS,
            perfil="gerente_comercial", df_sup=_df_sup_vazio(),
        )
        assert resultado_b == esperado_b
        assert resultado_b != resultado_a
        assert resultado_a == esperado_a

    def test_granularidade_segue_filtro_ui_quando_gerente_afunila(self):
        """``ui_filtro_lojas``/``ui_filtro_consultor`` decidem
        ``_perfil_media`` — sem filtro, usa o role; com lojas, afunila
        para "supervisor"; com consultor, afunila para "consultor"
        (mais granular que qualquer filtro de loja).

        Usa um df dedicado (não ``df_escopo_a``): lá LOJA e REGIAO
        coincidem 1-para-1, então agrupar por uma ou por outra dá a
        MESMA média — não provaria que a granularidade mudou de fato.
        Aqui LOJA A concentra 2 consultores de R1, LOJA B é a outra
        loja de R1 e LOJA C é a única de R2: região, loja e consultor
        agrupam em partições diferentes entre si.
        """
        df_full = pd.DataFrame({
            "REGIAO": ["R1", "R1", "R1", "R2"],
            "LOJA": ["A", "A", "B", "C"],
            "CONSULTOR": ["X", "Y", "Z", "W"],
            "categoria_codigo": ["CNC", "CNC", "CNC", "CNC"],
            "VALOR": [1000.0, 2000.0, 300.0, 9000.0],
        })
        esperado_regiao = calcular_medias_organizacao(
            df_full, du_decorridos=_DU_DECORRIDOS,
            perfil="gerente_comercial", df_sup=_df_sup_vazio(),
        )
        esperado_loja = calcular_medias_organizacao(
            df_full, du_decorridos=_DU_DECORRIDOS,
            perfil="supervisor", df_sup=_df_sup_vazio(),
        )
        esperado_consultor = calcular_medias_organizacao(
            df_full, du_decorridos=_DU_DECORRIDOS,
            perfil="consultor", df_sup=_df_sup_vazio(),
        )
        # As 3 granularidades produzem médias diferentes (senão o teste
        # não provaria nada).
        assert esperado_regiao != esperado_loja
        assert esperado_loja != esperado_consultor

        r_sem_filtro = obter_medias_organizacao_periodo(
            **_kwargs_medias_organizacao({}, df_full, _PERFIL_A)
        )
        assert r_sem_filtro == esperado_regiao

        r_com_lojas = obter_medias_organizacao_periodo(
            **_kwargs_medias_organizacao(
                {"ui_filtro_lojas": ["A"]}, df_full, _PERFIL_A
            )
        )
        assert r_com_lojas == esperado_loja

        r_com_consultor = obter_medias_organizacao_periodo(
            **_kwargs_medias_organizacao(
                {"ui_filtro_consultor": "X"}, df_full, _PERFIL_A
            )
        )
        assert r_com_consultor == esperado_consultor

    def test_cache_e_dict_com_uma_chave_por_produto_dashboard(self, df_escopo_a):
        ss = {}
        obter_medias_organizacao_periodo(
            **_kwargs_medias_organizacao(ss, df_escopo_a, _PERFIL_A)
        )
        cache = ss["_medias_organizacao_cache"]
        assert isinstance(cache, dict)
        assert set(cache.keys()) == set(PRODUTOS_DASHBOARD.keys())


@pytest.mark.unit
class TestObterMetasProdDiariasPeriodo:
    """``obter_metas_prod_diarias_periodo`` — meta diária restante por
    produto; depende de ``du_total``, obtido via chamada INTERNA a
    ``obter_kpis_gerais_periodo``. Cache em
    ``_metas_prod_diarias_cache``/``_metas_prod_diarias_chave``."""

    def test_cache_miss_dispara_calculo_e_grava_estado(
        self, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        ss = {}
        kwargs = _kwargs_metas_prod_diarias(
            ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo
        )
        resultado = obter_metas_prod_diarias_periodo(**kwargs)

        chave_esperada = _chave_esperada(
            "_metas_prod_diarias_chave", kwargs, ss
        )
        assert ss.get("_metas_prod_diarias_chave") == chave_esperada
        kpis_gerais = calcular_kpis_gerais(
            df_escopo_a, _df_metas(), df_metas_produto_periodo,
            _ANO, _MES, _DIA_ATUAL, _df_sup_vazio(),
        )
        esperado = calcular_metas_produto_diarias(
            df_escopo_a, df_metas_produto_periodo,
            kpis_gerais["du_total"], _DU_DECORRIDOS,
        )
        assert resultado == esperado
        assert ss["_metas_prod_diarias_cache"] is resultado

    def test_cache_hit_nao_recalcula(
        self, monkeypatch, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        original = kpis_gerais_module.calcular_metas_produto_diarias
        chamadas = []

        def _espiao(*args, **kwargs):
            chamadas.append(1)
            return original(*args, **kwargs)

        monkeypatch.setattr(
            kpis_gerais_module, "calcular_metas_produto_diarias", _espiao
        )

        ss = {}
        kwargs = _kwargs_metas_prod_diarias(
            ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo
        )

        resultado_1 = obter_metas_prod_diarias_periodo(**kwargs)
        assert len(chamadas) == 1
        cache_id_apos_miss = id(ss["_metas_prod_diarias_cache"])

        resultado_2 = obter_metas_prod_diarias_periodo(**kwargs)
        assert len(chamadas) == 1
        assert id(ss["_metas_prod_diarias_cache"]) == cache_id_apos_miss
        assert resultado_1 == resultado_2

    def test_mudanca_escopo_invalida_e_recalcula(
        self, df_escopo_a, df_escopo_b, df_metas_produto_periodo, sem_feriados
    ):
        ss = {}
        resultado_a = obter_metas_prod_diarias_periodo(
            **_kwargs_metas_prod_diarias(
                ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo
            )
        )
        kpis_a = calcular_kpis_gerais(
            df_escopo_a, _df_metas(), df_metas_produto_periodo,
            _ANO, _MES, _DIA_ATUAL, _df_sup_vazio(),
        )
        esperado_a = calcular_metas_produto_diarias(
            df_escopo_a, df_metas_produto_periodo,
            kpis_a["du_total"], _DU_DECORRIDOS,
        )
        assert resultado_a == esperado_a
        chave_apos_a = ss["_metas_prod_diarias_chave"]

        resultado_b = obter_metas_prod_diarias_periodo(
            **_kwargs_metas_prod_diarias(
                ss, df_escopo_b, _PERFIL_B, df_metas_produto_periodo
            )
        )
        assert ss["_metas_prod_diarias_chave"] != chave_apos_a
        kpis_b = calcular_kpis_gerais(
            df_escopo_b, _df_metas(), df_metas_produto_periodo,
            _ANO, _MES, _DIA_ATUAL, _df_sup_vazio(),
        )
        esperado_b = calcular_metas_produto_diarias(
            df_escopo_b, df_metas_produto_periodo,
            kpis_b["du_total"], _DU_DECORRIDOS,
        )
        assert resultado_b == esperado_b
        assert resultado_b != resultado_a
        assert resultado_a == esperado_a

    def test_reaproveita_cache_de_kpis_gerais_sem_recalculo_redundante(
        self, monkeypatch, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        """``du_total`` vem de chamar ``obter_kpis_gerais_periodo``
        internamente — se ``app.py`` já o chamou neste rerun (mesma
        chave), essa chamada interna tem que ser cache HIT, não um
        segundo ``calcular_kpis_gerais``."""
        original = kpis_gerais_module.calcular_kpis_gerais
        chamadas = []

        def _espiao(*args, **kwargs):
            chamadas.append(1)
            return original(*args, **kwargs)

        monkeypatch.setattr(kpis_gerais_module, "calcular_kpis_gerais", _espiao)

        ss = {}
        obter_kpis_gerais_periodo(
            **_kwargs_gerais(ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo)
        )
        assert len(chamadas) == 1

        obter_metas_prod_diarias_periodo(
            **_kwargs_metas_prod_diarias(
                ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo
            )
        )
        assert len(chamadas) == 1  # cache hit interno: sem recálculo

    def test_cache_e_lista_com_um_item_por_produto_dashboard(
        self, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        ss = {}
        obter_metas_prod_diarias_periodo(
            **_kwargs_metas_prod_diarias(
                ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo
            )
        )
        cache = ss["_metas_prod_diarias_cache"]
        assert isinstance(cache, list)
        assert {item["produto"] for item in cache} == set(PRODUTOS_DASHBOARD.keys())
        assert len(cache) == len(PRODUTOS_DASHBOARD)


@pytest.mark.unit
class TestObterKpisQtdPeriodo:
    """``obter_kpis_qtd_periodo`` — KPIs de QUANTIDADE por produto,
    misturando frames PÓS-RLS (``df``/``df_analise``) e PRÉ-RLS
    (``df_full``/``df_sup_full``, alimentam ``_ritmo_organizacao`` para
    a Média DU de referência). Depende de ``du_total`` via chamada
    INTERNA a ``obter_kpis_gerais_periodo``. Cache em
    ``_kpis_qtd_cache``/``_kpis_qtd_chave``."""

    def test_cache_miss_dispara_calculo_e_grava_estado(
        self, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        ss = {}
        kwargs = _kwargs_kpis_qtd(
            ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo, df_escopo_a
        )
        resultado = obter_kpis_qtd_periodo(**kwargs)

        chave_esperada = _chave_esperada("_kpis_qtd_chave", kwargs, ss)
        assert ss.get("_kpis_qtd_chave") == chave_esperada
        kpis_gerais = calcular_kpis_gerais(
            df_escopo_a, _df_metas(), df_metas_produto_periodo,
            _ANO, _MES, _DIA_ATUAL, _df_sup_vazio(),
        )
        # role="gerente_comercial" -> _ritmo_organizacao devolve (None, 1).
        esperado = calcular_kpis_qtd_produtos(
            df_escopo_a, _df_analise_periodo(), df_metas_produto_periodo,
            kpis_gerais["du_total"], _DU_DECORRIDOS, df_org=None, org_norm=1,
        )
        assert resultado == esperado
        assert ss["_kpis_qtd_cache"] is resultado

    def test_cache_hit_nao_recalcula(
        self, monkeypatch, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        original = kpis_gerais_module.calcular_kpis_qtd_produtos
        chamadas = []

        def _espiao(*args, **kwargs):
            chamadas.append(1)
            return original(*args, **kwargs)

        monkeypatch.setattr(
            kpis_gerais_module, "calcular_kpis_qtd_produtos", _espiao
        )

        ss = {}
        kwargs = _kwargs_kpis_qtd(
            ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo, df_escopo_a
        )

        resultado_1 = obter_kpis_qtd_periodo(**kwargs)
        assert len(chamadas) == 1
        cache_id_apos_miss = id(ss["_kpis_qtd_cache"])

        resultado_2 = obter_kpis_qtd_periodo(**kwargs)
        assert len(chamadas) == 1
        assert id(ss["_kpis_qtd_cache"]) == cache_id_apos_miss
        assert resultado_1 == resultado_2

    def test_mudanca_escopo_invalida_e_recalcula(
        self, df_escopo_a, df_escopo_b, df_metas_produto_periodo, sem_feriados
    ):
        ss = {}
        resultado_a = obter_kpis_qtd_periodo(
            **_kwargs_kpis_qtd(
                ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo, df_escopo_a
            )
        )
        kpis_a = calcular_kpis_gerais(
            df_escopo_a, _df_metas(), df_metas_produto_periodo,
            _ANO, _MES, _DIA_ATUAL, _df_sup_vazio(),
        )
        esperado_a = calcular_kpis_qtd_produtos(
            df_escopo_a, _df_analise_periodo(), df_metas_produto_periodo,
            kpis_a["du_total"], _DU_DECORRIDOS, df_org=None, org_norm=1,
        )
        assert resultado_a == esperado_a
        chave_apos_a = ss["_kpis_qtd_chave"]

        resultado_b = obter_kpis_qtd_periodo(
            **_kwargs_kpis_qtd(
                ss, df_escopo_b, _PERFIL_B, df_metas_produto_periodo, df_escopo_b
            )
        )
        assert ss["_kpis_qtd_chave"] != chave_apos_a
        kpis_b = calcular_kpis_gerais(
            df_escopo_b, _df_metas(), df_metas_produto_periodo,
            _ANO, _MES, _DIA_ATUAL, _df_sup_vazio(),
        )
        # LOJA de B (C) não bate com a meta cadastrada só p/ LOJA A ->
        # "meta" zera para B, diferente de A -> não pode herdar de A.
        esperado_b = calcular_kpis_qtd_produtos(
            df_escopo_b, _df_analise_periodo(), df_metas_produto_periodo,
            kpis_b["du_total"], _DU_DECORRIDOS, df_org=None, org_norm=1,
        )
        assert resultado_b == esperado_b
        assert resultado_b != resultado_a
        assert resultado_a == esperado_a

    def test_reaproveita_cache_de_kpis_gerais_sem_recalculo_redundante(
        self, monkeypatch, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        """Mesmo trade-off de ``obter_metas_prod_diarias_periodo``: a
        chamada interna a ``obter_kpis_gerais_periodo`` deve ser cache
        HIT quando a chave já foi populada neste rerun."""
        original = kpis_gerais_module.calcular_kpis_gerais
        chamadas = []

        def _espiao(*args, **kwargs):
            chamadas.append(1)
            return original(*args, **kwargs)

        monkeypatch.setattr(kpis_gerais_module, "calcular_kpis_gerais", _espiao)

        ss = {}
        obter_kpis_gerais_periodo(
            **_kwargs_gerais(ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo)
        )
        assert len(chamadas) == 1

        obter_kpis_qtd_periodo(
            **_kwargs_kpis_qtd(
                ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo, df_escopo_a
            )
        )
        assert len(chamadas) == 1  # cache hit interno: sem recálculo

    def test_role_supervisor_usa_ritmo_organizacao_para_media_ref(
        self, sem_feriados
    ):
        """``df_full``/``df_sup_full`` (PRÉ-RLS) alimentam
        ``_ritmo_organizacao`` para dar ao supervisor uma referência de
        quantidade por loja da própria região — o comportamento de
        ``_ritmo_organizacao`` em si já é coberto por
        ``TestRitmoOrganizacao`` (``test_app_helpers.py``); aqui só
        confirmamos que ``obter_kpis_qtd_periodo`` liga essa base ao
        resultado (``media_ref``)."""
        df = pd.DataFrame({
            "LOJA": ["A"],
            "REGIAO": ["R1"],
            "VALOR": [500.0],
            "pontos": [50.0],
            "is_emissao_cartao": [False],
        })
        df_full = pd.DataFrame({
            "LOJA": ["A", "B"],
            "REGIAO": ["R1", "R1"],
            "is_emissao_cartao": [True, True],
        })
        ss = {}
        perfil = {"perfil": "supervisor", "escopo": ["A"]}
        resultado = obter_kpis_qtd_periodo(
            session_state=ss,
            mes=_MES,
            ano=_ANO,
            role="supervisor",
            perfil_efetivo=perfil,
            df=df,
            df_metas=_df_metas(),
            df_metas_produto=pd.DataFrame(),
            df_sup=_df_sup_vazio(),
            df_analise=pd.DataFrame(),
            df_full=df_full,
            df_sup_full=_df_sup_vazio(),
            dia_atual=_DIA_ATUAL,
            du_decorridos=_DU_DECORRIDOS,
        )
        emissao = next(r for r in resultado if r["produto"] == "EMISSAO")
        # df_org = as 2 lojas de R1 (A, B), ambas com is_emissao_cartao=True:
        # qtd_org=2, org_norm=2 lojas -> media_ref = 2/2 = 1.0
        assert emissao["media_ref"] == pytest.approx(1.0)

    def test_cache_e_lista_com_um_item_por_produto_qtd(
        self, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        ss = {}
        obter_kpis_qtd_periodo(
            **_kwargs_kpis_qtd(
                ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo, df_escopo_a
            )
        )
        cache = ss["_kpis_qtd_cache"]
        assert isinstance(cache, list)
        assert {item["produto"] for item in cache} == {
            "EMISSAO", "SUPER_CONTA", "BMG_MED", "VIDA_FAMILIAR",
        }
        assert len(cache) == 4


@pytest.mark.unit
class TestLimparCacheKpis:
    """``limpar_cache_kpis`` esquece os 6 pares ``_*_cache``/``_*_chave``
    das ``obter_*_periodo`` de uma vez — o botão "Atualizar Dados" não
    conhece esses nomes."""

    _NOMES_CACHE = (
        "_kpis_gerais_cache", "_kpis_gerais_chave",
        "_kpis_pipeline_cache", "_kpis_pipeline_chave",
        "_medias_cache", "_medias_chave",
        "_medias_organizacao_cache", "_medias_organizacao_chave",
        "_metas_prod_diarias_cache", "_metas_prod_diarias_chave",
        "_kpis_qtd_cache", "_kpis_qtd_chave",
    )

    def _chamar_as_6(self, ss, df, perfil, df_metas_produto):
        obter_kpis_gerais_periodo(**_kwargs_gerais(ss, df, perfil, df_metas_produto))
        obter_kpis_pipeline_periodo(**_kwargs_pipeline(ss, df, perfil))
        obter_medias_periodo(**_kwargs_medias(ss, df, perfil))
        obter_medias_organizacao_periodo(
            **_kwargs_medias_organizacao(ss, df, perfil)
        )
        obter_metas_prod_diarias_periodo(
            **_kwargs_metas_prod_diarias(ss, df, perfil, df_metas_produto)
        )
        obter_kpis_qtd_periodo(
            **_kwargs_kpis_qtd(ss, df, perfil, df_metas_produto, df)
        )

    def test_limpar_cache_kpis_forca_recalculo(
        self, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        ss = {}
        self._chamar_as_6(ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo)
        assert all(nome in ss for nome in self._NOMES_CACHE)
        assert len(self._NOMES_CACHE) == 12

        # Guarda o objeto, nao o id(): liberado, o endereco pode ser
        # reusado pelo valor recalculado e o teste falha sem bug.
        antes = {
            nome: ss[nome]
            for nome in self._NOMES_CACHE
            if nome.endswith("_cache")
        }

        limpar_cache_kpis(ss)
        assert not any(nome in ss for nome in self._NOMES_CACHE)

        # Mesma chave de escopo de novo, mas sem cache: as 6 recalculam.
        self._chamar_as_6(ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo)
        for nome, valor_antes in antes.items():
            assert ss[nome] is not valor_antes, f"{nome} não foi recalculado"

    def test_limpar_cache_kpis_e_idempotente(self):
        """Chamada com o cache já ausente não pode levantar KeyError —
        o botão pode ser clicado antes de qualquer cálculo."""
        ss = {}
        limpar_cache_kpis(ss)
        assert ss == {}


@pytest.mark.unit
class TestRevisaoDosDadosNasSeisFuncoes:
    """O 7º componente da chave, exercitado ponta a ponta.

    O bug que estes testes travam: a chave só tinha período, perfil,
    escopo e filtros de UI — todos componentes que **o usuário** muda.
    Dado novo chegando sozinho (fim do TTL de ``consolidar_dados``, 30
    min no mês corrente; upload do angry-man; correção do ETL) não
    mexia em nenhum deles, então as seis ``obter_*_periodo`` seguiam
    devolvendo o número da carga anterior até alguém tocar num filtro.

    Reprodução original, antes da correção: ``obter_kpis_gerais_periodo``
    com 1 linha de R$ 100 devolvia ``total_vendas == 100``; a chamada
    seguinte, com 2 linhas somando R$ 200, devolvia 100 de novo.

    Cada teste chama DUAS vezes com o MESMO ``session_state``, o MESMO
    perfil e a MESMA sidebar — só o dado muda.
    """

    def _df_com_linha_extra(self, df):
        """Mesmo escopo (loja A, região R1), um contrato a mais — é o
        que uma recarga no meio do mês traz."""
        extra = df.iloc[[0]].copy()
        extra["CONSULTOR"] = ["Carlos"]
        extra["VALOR"] = [700.0]
        extra["pontos"] = [70.0]
        return pd.concat([df, extra], ignore_index=True)

    def test_gerais_reflete_contrato_novo(
        self, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        ss = {}
        antes = obter_kpis_gerais_periodo(
            **_kwargs_gerais(
                ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo
            )
        )
        assert antes["total_vendas"] == pytest.approx(1800.0)

        depois = obter_kpis_gerais_periodo(
            **_kwargs_gerais(
                ss,
                self._df_com_linha_extra(df_escopo_a),
                _PERFIL_A,
                df_metas_produto_periodo,
            )
        )
        assert depois["total_vendas"] == pytest.approx(2500.0)

    def test_gerais_reflete_meta_corrigida(
        self, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        """Mesmo contrato, meta de produto corrigida no Supabase — o
        frame de metas muda sem o ``df`` mudar."""
        ss = {}
        obter_kpis_gerais_periodo(
            **_kwargs_gerais(
                ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo
            )
        )

        metas_dobradas = df_metas_produto_periodo.copy()
        metas_dobradas["CNC"] = metas_dobradas["CNC"] * 2
        depois = obter_kpis_gerais_periodo(
            **_kwargs_gerais(ss, df_escopo_a, _PERFIL_A, metas_dobradas)
        )
        # meta_mix = CNC 6000 + SAQUE 2000
        assert depois["meta_global_valor"] == pytest.approx(8000.0)

    def test_gerais_reflete_nova_data_de_referencia(
        self, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        """``dia_atual`` é a data de referência da apuração: avança
        sozinho com o dado (é o último dia com produção), sem o usuário
        mexer em nada. Fora da chave, a projeção ficava no dia anterior."""
        ss = {}
        kwargs = _kwargs_gerais(
            ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo
        )
        obter_kpis_gerais_periodo(**kwargs)
        chave_dia_15 = ss["_kpis_gerais_chave"]

        obter_kpis_gerais_periodo(**{**kwargs, "dia_atual": _DIA_ATUAL + 1})
        assert ss["_kpis_gerais_chave"] != chave_dia_15

    def test_pipeline_reflete_cancelamento_novo(self, df_escopo_a):
        ss = {}
        kwargs = _kwargs_pipeline(ss, df_escopo_a, _PERFIL_A)
        antes = obter_kpis_pipeline_periodo(**kwargs)
        assert antes.kpis_cancel["valor_cancelados"] == pytest.approx(100.0)

        cancelados_novos = pd.DataFrame({
            "VALOR": [100.0, 400.0],
            "CLASSIFICACAO": ["liquido", "liquido"],
        })
        depois = obter_kpis_pipeline_periodo(
            **{**kwargs, "df_cancelados": cancelados_novos}
        )
        assert depois.kpis_cancel["valor_cancelados"] == pytest.approx(500.0)

    def test_medias_refletem_producao_nova(self, df_escopo_a):
        ss = {}
        kwargs = _kwargs_medias(ss, df_escopo_a, _PERFIL_A)
        antes = obter_medias_periodo(**kwargs)
        depois = obter_medias_periodo(
            **{**kwargs, "df": self._df_com_linha_extra(df_escopo_a)}
        )
        assert depois != antes

    def test_medias_organizacao_refletem_producao_nova(self, df_escopo_a):
        ss = {}
        kwargs = _kwargs_medias_organizacao(ss, df_escopo_a, _PERFIL_A)
        antes = obter_medias_organizacao_periodo(**kwargs)
        depois = obter_medias_organizacao_periodo(
            **{**kwargs, "df_full": self._df_com_linha_extra(df_escopo_a)}
        )
        assert depois != antes

    def test_metas_prod_diarias_refletem_producao_nova(
        self, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        ss = {}
        kwargs = _kwargs_metas_prod_diarias(
            ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo
        )
        obter_metas_prod_diarias_periodo(**kwargs)
        chave_antes = ss["_metas_prod_diarias_chave"]

        obter_metas_prod_diarias_periodo(
            **{**kwargs, "df": self._df_com_linha_extra(df_escopo_a)}
        )
        assert ss["_metas_prod_diarias_chave"] != chave_antes

    def test_kpis_qtd_refletem_producao_nova(
        self, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        ss = {}
        kwargs = _kwargs_kpis_qtd(
            ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo, df_escopo_a
        )
        obter_kpis_qtd_periodo(**kwargs)
        chave_antes = ss["_kpis_qtd_chave"]

        obter_kpis_qtd_periodo(
            **{**kwargs, "df": self._df_com_linha_extra(df_escopo_a)}
        )
        assert ss["_kpis_qtd_chave"] != chave_antes

    def test_dado_identico_ainda_e_cache_hit(
        self, monkeypatch, df_escopo_a, df_metas_produto_periodo, sem_feriados
    ):
        """A contrapartida: a revisão não pode transformar todo rerun em
        cache miss. Frames com o MESMO conteúdo (objetos diferentes, que
        é o que ``st.cache_data`` devolve a cada acesso) têm a mesma
        revisão."""
        original = kpis_gerais_module.calcular_kpis_gerais
        chamadas = []

        def _espiao(*args, **kwargs):
            chamadas.append(1)
            return original(*args, **kwargs)

        monkeypatch.setattr(
            kpis_gerais_module, "calcular_kpis_gerais", _espiao
        )

        ss = {}
        for _ in range(3):
            obter_kpis_gerais_periodo(
                **_kwargs_gerais(
                    ss,
                    df_escopo_a.copy(),
                    _PERFIL_A,
                    df_metas_produto_periodo.copy(),
                )
            )
        assert len(chamadas) == 1


@pytest.mark.unit
class TestCalendarioNaRevisao:
    """Feriado cadastrado no meio do mês precisa invalidar os KPIs.

    Três das seis ``obter_*_periodo`` dependem de ``du_total``, que
    ``calcular_kpis_gerais`` calcula POR DENTRO a partir de
    ``carregar_feriados``. As outras três recebem ``du_decorridos``
    pronto do ``app.py`` e já invalidam por ele.

    O bug: com feriado num dia AINDA NÃO DECORRIDO, ``du_decorridos``
    não muda, os frames não mudam — e a chave também não. O KPI seguia
    com o ``total_du`` antigo na sessão de TODO usuário, porque limpar
    ``st.cache_data`` (o que o CRUD de feriados fazia) não toca
    ``session_state``.

    Junho/2026, referência no dia 16; o feriado entra no dia 25.
    """

    _FERIADO = datetime(2026, 6, 25).date()

    def _calendario(self, monkeypatch, feriados):
        import src.shared.dias_uteis as du

        monkeypatch.setattr(du, "carregar_feriados", lambda mes, ano: feriados)

    def test_gerais_reflete_feriado_futuro(
        self, monkeypatch, df_escopo_a, df_metas_produto_periodo
    ):
        ss = {}
        kwargs = _kwargs_gerais(
            ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo
        )
        self._calendario(monkeypatch, set())
        antes = obter_kpis_gerais_periodo(**kwargs)["du_total"]

        self._calendario(monkeypatch, {self._FERIADO})
        depois = obter_kpis_gerais_periodo(**kwargs)["du_total"]

        assert depois == antes - 1

    def test_metas_prod_diarias_refletem_feriado_futuro(
        self, monkeypatch, df_escopo_a, df_metas_produto_periodo
    ):
        ss = {}
        kwargs = _kwargs_metas_prod_diarias(
            ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo
        )
        self._calendario(monkeypatch, set())
        antes = obter_metas_prod_diarias_periodo(**kwargs)

        self._calendario(monkeypatch, {self._FERIADO})
        depois = obter_metas_prod_diarias_periodo(**kwargs)

        # Um DU restante a menos: a meta diária de quem tem gap sobe.
        assert depois != antes

    def test_kpis_qtd_refletem_feriado_futuro(
        self, monkeypatch, df_escopo_a, df_metas_produto_periodo
    ):
        ss = {}
        kwargs = _kwargs_kpis_qtd(
            ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo, df_escopo_a
        )
        self._calendario(monkeypatch, set())
        antes = obter_kpis_qtd_periodo(**kwargs)

        self._calendario(monkeypatch, {self._FERIADO})
        depois = obter_kpis_qtd_periodo(**kwargs)

        assert depois != antes

    def test_calendario_igual_continua_cache_hit(
        self, monkeypatch, df_escopo_a, df_metas_produto_periodo
    ):
        """A correção não pode custar o cache: sem mudança de
        calendário, a segunda chamada não recalcula."""
        chamadas = []
        original = kpis_gerais_module.calcular_kpis_gerais

        def contar(*a, **k):
            chamadas.append(1)
            return original(*a, **k)

        monkeypatch.setattr(kpis_gerais_module, "calcular_kpis_gerais", contar)
        self._calendario(monkeypatch, {self._FERIADO})
        ss = {}
        kwargs = _kwargs_gerais(
            ss, df_escopo_a, _PERFIL_A, df_metas_produto_periodo
        )
        obter_kpis_gerais_periodo(**kwargs)
        obter_kpis_gerais_periodo(**kwargs)
        assert len(chamadas) == 1
