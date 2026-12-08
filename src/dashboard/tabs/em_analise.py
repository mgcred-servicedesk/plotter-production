"""
Aba Em Analise: detalhamento do pipeline de contratos em analise.

No fim da aba, um resumo compacto da Margem Complementar da temporada
vigente (pela data de hoje, fora da janela de 30 dias do pipeline) abre
a pagina dedicada "Acompanhamento MC" (``pages/margem_complementar.py``).
Regras em ``kpis/margem_complementar.py`` e em docs/agents/business-rules.md
§ "Margem Complementar (temporada)".
"""

from typing import Optional

import pandas as pd
import streamlit as st

from src.dashboard.components.tables import (
    botao_exportar_csv,
    exibir_tabela,
)
from src.dashboard.formatters import (
    formatar_moeda,
    formatar_numero,
)
from src.dashboard.kpis.consolidacao import eh_emissao
from src.dashboard.kpis.gerais import (
    contar_consultores,
    mascara_margem_complementar,
)
from src.dashboard.kpis.produtos import (
    COL_PRODUTO_DETALHADO,
    adicionar_produto_detalhado,
)
from src.dashboard.components.divisor import divisor
from src.dashboard.pages.margem_complementar import (
    render_resumo_margem_complementar,
)
from src.dashboard.ui.kpi_cards_reforma import (
    LEGENDA_MARGEM_COMPLEMENTAR,
    texto_dos_quais_mc,
)


def render_tab_em_analise(
    df_analise,
    df_sup,
    mes: Optional[int] = None,
    ano: Optional[int] = None,
):
    """Renderiza aba de contratos Em Analise.

    ``mes``/``ano`` (periodo selecionado) nao sao usados desde que o bloco
    da Margem Complementar virou resumo + pagina dedicada: a temporada sai
    da data de HOJE, nunca do mes selecionado. Mantidos na assinatura por
    compatibilidade com os chamadores.
    """
    divisor(
        label="Contratos em Analise",
        icon="history",
        color="orange",
    )

    if df_analise.empty:
        st.warning("Nenhum contrato em analise no periodo.")
        # A temporada MC independe do pipeline de 30 dias: aparece
        # mesmo sem nenhuma proposta em analise no periodo.
        render_resumo_margem_complementar()
        return

    df_a = df_analise.copy()

    # ── Filtros ────────────────────────────────────
    filt_loja = "Todas"
    filt_reg = "Todas"
    col1, col2, col3 = st.columns(3)
    with col1:
        if df_a["LOJA"].nunique() > 1:
            filt_loja = st.selectbox(
                "Loja",
                ["Todas"] + sorted(df_a["LOJA"].unique().tolist()),
                key="analise_loja",
            )
    with col2:
        if "REGIAO" in df_a.columns and df_a["REGIAO"].nunique() > 1:
            filt_reg = st.selectbox(
                "Regiao",
                ["Todas"] + sorted(df_a["REGIAO"].unique().tolist()),
                key="analise_regiao",
            )
    with col3:
        status_opts = ["Todos"] + sorted(
            [str(x) for x in df_a["STATUS_BANCO"].unique() if pd.notna(x)]
        )
        filt_status = st.selectbox(
            "Status Banco", status_opts, key="analise_status"
        )

    if filt_loja != "Todas":
        df_a = df_a[df_a["LOJA"] == filt_loja]
    if filt_reg != "Todas" and "REGIAO" in df_a.columns:
        df_a = df_a[df_a["REGIAO"] == filt_reg]
    if filt_status != "Todos":
        df_a = df_a[df_a["STATUS_BANCO"] == filt_status]

    qtd_emissao_analise = int(eh_emissao(df_a).sum())
    qtd_sem_emissao = len(df_a) - qtd_emissao_analise

    st.markdown(f"**{len(df_a):,} propostas em analise**")

    # ── KPIs resumo ───────────────────────────────
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Valor Total", formatar_moeda(df_a["VALOR"].sum()))
    with col2:
        st.metric(
            "Quantidade",
            formatar_numero(len(df_a)),
            f"{formatar_numero(qtd_sem_emissao)} operacoes"
            f" + {formatar_numero(qtd_emissao_analise)} emissoes",
        )
    with col3:
        tk = df_a["VALOR"].sum() / len(df_a) if len(df_a) > 0 else 0
        st.metric("Ticket Medio", formatar_moeda(tk))
    with col4:
        st.metric(
            "Consultores",
            formatar_numero(contar_consultores(df_a, df_sup)),
        )

    # "Dos quais MC" sobre o recorte ja filtrado acima (loja/regiao/
    # status), mesmo criterio de `calcular_kpis_analise`. A MC segue
    # dentro dos totais; fora da temporada (qtd 0) nada aparece.
    df_a_mc = df_a[mascara_margem_complementar(df_a)]
    if len(df_a_mc) > 0:
        st.caption(
            f"Em análise, "
            f"{texto_dos_quais_mc(len(df_a_mc), df_a_mc['VALOR'].sum())}. "
            f"{LEGENDA_MARGEM_COMPLEMENTAR}"
        )

    # ── Breakdown por produto ─────────────────────
    divisor(
        label="Por Produto",
        icon="sell",
        color="gray",
    )

    # PACK desmembrado (FGTS / ANT. DE BENEF. / CNC 13º): breakdown sem
    # meta, entao a granularidade da classificacao vale mais que o grupo.
    df_a_prod = adicionar_produto_detalhado(df_a)
    if COL_PRODUTO_DETALHADO in df_a_prod.columns:
        df_prod = (
            df_a_prod[df_a_prod[COL_PRODUTO_DETALHADO].notna()]
            .groupby(COL_PRODUTO_DETALHADO)
            .agg(
                Qtd=("VALOR", "count"),
                Valor=("VALOR", "sum"),
            )
            .reset_index()
            .rename(columns={COL_PRODUTO_DETALHADO: "Produto"})
            .sort_values("Valor", ascending=False)
        )
        df_prod["Ticket Medio"] = df_prod.apply(
            lambda r: r["Valor"] / r["Qtd"] if r["Qtd"] > 0 else 0,
            axis=1,
        )
        exibir_tabela(df_prod, colunas_moeda=["Valor", "Ticket Medio"])

    # ── Breakdown BMG Med e Vida Familiar ───────
    divisor(
        label="BMG Med e Vida Familiar (Em Análise)",
        icon="monitor_heart",
        color="gray",
    )

    if "TIPO OPER." in df_a.columns:
        # Contar BMG MED e Seguro em análise
        mask_bmg_med = df_a["TIPO OPER."] == "BMG MED"
        mask_seguro = df_a["TIPO OPER."] == "Seguro"

        # Breakdown por status para BMG MED
        if mask_bmg_med.any():
            st.markdown("**BMG Med - Status:**")
            df_bmg_status = (
                df_a[mask_bmg_med]
                .groupby("STATUS_BANCO")
                .size()
                .reset_index(name="Quantidade")
            )
            st.dataframe(df_bmg_status, width="stretch", hide_index=True)

        # Breakdown por sub-status para Seguro
        if mask_seguro.any():
            st.markdown("**Vida Familiar (Seguro) - Status:**")
            df_seg_status = (
                df_a[mask_seguro]
                .groupby("STATUS_BANCO")
                .size()
                .reset_index(name="Quantidade")
            )
            st.dataframe(df_seg_status, width="stretch", hide_index=True)

        # Resumo geral
        total_bmg = int(mask_bmg_med.sum())
        total_seguro = int(mask_seguro.sum())

        if total_bmg > 0 or total_seguro > 0:
            st.info(
                f"📌 **Resumo:** {total_bmg} BMG Med + {total_seguro} "
                f"Vida Familiar em análise. "
                f"Estes contratos aparecerão nos 'Contratos Pagos' "
                f"quando o Sub-Status mudar para 'Liquidada'. "
                f"Valor não é contabilizado (apenas quantidade)."
            )

    # ── Breakdown por loja ────────────────────────
    divisor(
        label="Por Loja",
        icon="storefront",
        color="gray",
    )

    df_loja = (
        df_a.groupby("LOJA")
        .agg(
            Qtd=("VALOR", "count"),
            Valor=("VALOR", "sum"),
        )
        .reset_index()
        .rename(columns={"LOJA": "Loja"})
        .sort_values("Valor", ascending=False)
    )
    df_loja["Ticket Medio"] = df_loja.apply(
        lambda r: r["Valor"] / r["Qtd"] if r["Qtd"] > 0 else 0,
        axis=1,
    )
    exibir_tabela(df_loja, colunas_moeda=["Valor", "Ticket Medio"])

    # ── Tabela detalhada ──────────────────────────
    divisor(
        label="Detalhamento",
        icon="table_chart",
        color="gray",
    )

    cols = [
        "DATA_CADASTRO",
        "LOJA",
        "CONSULTOR",
        "TIPO_PRODUTO",
        "VALOR",
        "STATUS_BANCO",
        "BANCO",
    ]
    if "REGIAO" in df_a.columns:
        cols.insert(2, "REGIAO")

    df_detalhe = df_a[cols].sort_values(
        "DATA_CADASTRO", ascending=False
    )
    exibir_tabela(
        df_detalhe,
        colunas_moeda=["VALOR"],
        paginacao=100,
        key="tab_em_analise",
    )
    botao_exportar_csv(
        df_detalhe, "em_analise_detalhamento", "exp_em_analise"
    )

    render_resumo_margem_complementar()
