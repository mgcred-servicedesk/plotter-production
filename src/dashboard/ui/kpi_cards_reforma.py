"""
KPI Cards Reformulados — Prioridade 2 da Reforma UX/UI.

Novo layout: 3 KPIs principais dominantes + KPIs de contexto.
- Realizado (fonte grande, destaque)
- % Meta (com indicador visual de status)
- Falta (faltante para meta)

Cores semânticas: Verde (>100%), Amarelo (60-99%), Vermelho (<60%)
"""

import re
from typing import Callable, Dict, List, Optional, Sequence

import pandas as pd
import streamlit as st

from src.dashboard.components.tables import botao_exportar_csv, exibir_tabela
from src.dashboard.formatters import (
    formatar_decimal,
    formatar_moeda,
    formatar_moeda_compacta,
    formatar_numero,
    formatar_percentual,
)
from src.config.settings import PACK_LABEL_AGREGADO
from src.dashboard.kpis.gerais import avaliar_regra_mix, projetar_regra_mix
from src.dashboard.kpis.reconquista import (
    CONSIGNAVEL_ERRO,
    EXTRATOR_ERRO,
    EXTRATOR_FORA,
    EXTRATOR_NAO_IMPORTADA,
    LIGA_ERRO,
    LIGA_FORA,
    LIGA_NAO_IMPORTADA,
    PROMESSA_ERRO,
    PROMESSA_FORA,
    PROMESSA_NAO_IMPORTADA,
    PROMESSA_REIMPORTAR,
    carteira_elegivel_vigente,
)
from src.dashboard.kpis.prestamista import (
    PRESTAMISTA_ERRO,
    PRESTAMISTA_NAO_IMPORTADO,
    QUEBRAS_POR_PERFIL,
    SEMAFORO_AMARELO,
    SEMAFORO_VERDE,
    SEMAFORO_VERMELHO,
    classificar_ipv,
    quebra_prestamista,
)
from src.dashboard.permissions import pode_ver
from src.dashboard.ui.colors import (
    get_status_full,
    get_churn_status,
    get_ritmo_status,
)


def _formatar_valor_moeda(valor: float) -> str:
    """Formata valor em milhões com 2 casas decimais."""
    if valor >= 1_000_000:
        return f"R$ {valor / 1e6:.2f}M"
    elif valor >= 1_000:
        return f"R$ {valor / 1e3:.1f}K"
    else:
        return f"R$ {valor:,.0f}"


def _formatar_valor_moeda_total(valor: float) -> str:
    """Formata valor completo com separadores de milhar."""
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def texto_faltas_mix(pendentes: List[Dict]) -> str:
    """``CLT R$ 3.2K · Consignado R$ 12.0K`` — o que falta em cada produto.

    ``$`` vira ``&#36;``: com dois valores na mesma linha o markdown do
    Streamlit leria o trecho entre os cifroes como LaTeX.
    """
    return " · ".join(
        f"{_display_name_produto(p['produto'])} "
        f"{_formatar_valor_moeda(p['falta'])}".replace("$", "&#36;")
        for p in pendentes
    )


def nomes_pendentes_mix(regra: Dict) -> str:
    """``CNC, CLT`` — nomes dos produtos pendentes da regra, sem valores."""
    return ", ".join(
        _display_name_produto(p["produto"]) for p in regra.get("pendentes", [])
    )


def mensagem_regra_mix(regra: Dict) -> str:
    """Frase do estado parcial da regra do MIX (vazia fora dele).

    So existe quando o total ou algum produto ja bateu e ainda ha
    produto abaixo da meta — o quadro nao pode dizer "meta atingida" e
    avisa o que falta em cada produto restante.
    """
    if not regra.get("parcial"):
        return ""
    faltas = texto_faltas_mix(regra["pendentes"])
    if regra.get("total_batido"):
        return f"Total do MIX batido — falta bater: {faltas}"
    batidos = ", ".join(_display_name_produto(p) for p in regra["batidos"])
    return f"Já bateu: {batidos} · Falta: {faltas}"


# ── Margem Complementar (MC) — nota "Não inclui" ─────────────────────
# Desde 10/12/2026 a MC sai do pipeline geral: os cards Em Analise e
# Cancelados (aqui, em ``ui/kpi_cards.py`` e nas paginas de detalhe)
# mostram o total SEM MC e uma nota discreta com a parte excluida — as
# chaves ``*_mc`` de ``calcular_kpis_analise`` /
# ``calcular_kpis_cancelados``. So aparece com qtd MC > 0: fora da
# temporada nada muda na tela. Regra em business-rules.md § "Margem
# Complementar (temporada)".
LEGENDA_MARGEM_COMPLEMENTAR = (
    "A Margem Complementar é acompanhada na página Acompanhamento MC; "
    "a nota conta só os últimos 30 dias de digitação."
)

# Estilo discreto da nota dentro do HTML dos cards (mesmo tom do texto
# auxiliar de ``ui/prioridades_acao.py``).
ESTILO_NOTA_MC = "font-size:11px; color:var(--mg-text-muted);"


def texto_nao_inclui_mc(qtd: int, valor: float) -> str:
    """``Não inclui Margem Complementar (1.008 · R&#36; 1,9M)``.

    ``qtd``/``valor`` sao a MC EXCLUIDA do total do card (chaves
    ``*_mc``). Para HTML/markdown (cards, ``st.caption``): ``$`` vira
    ``&#36;`` porque dois valores em moeda na mesma linha de markdown
    viram LaTeX. Sem virgula fora do valor — nao passa por
    ``_card_contexto``, mas fica seguro se passar a passar.
    """
    return (
        f"Não inclui Margem Complementar ({formatar_numero(qtd)} · "
        f"{formatar_moeda_compacta(valor)})"
    ).replace("$", "&#36;")


def _card_contexto(
    label: str,
    valor: str,
    sub: str,
    valor_style: str = "",
) -> str:
    """Monta um card no padrao ``mg-kpi-context`` (label / valor / sub).

    ``valor`` ja vem formatado; ``valor_style`` injeta um atributo
    ``style`` opcional no valor (ex.: cor). O separador de milhar BR
    (","->".") e aplicado ao card inteiro, como nos cards do Reconquista.
    """
    return (
        f'<div class="mg-kpi-context" style="flex: 1;">'
        f'<div class="mg-kpi-ctx-label">{label}</div>'
        f'<div class="mg-kpi-ctx-valor"{valor_style}>{valor}</div>'
        f'<div class="mg-kpi-ctx-sub">{sub}</div>'
        f'</div>'
    ).replace(",", ".")


def render_kpis_principais(
    kpis: Dict,
    kpis_analise: Dict,
    kpis_cancel: Dict,
    daily_pago: Optional[Sequence[float]] = None,
    metas_produto: Optional[List[Dict]] = None,
) -> None:
    """
    Renderiza os 3 KPIs principais em linha dominante.

    Layout:
        | REALIZADO | % MIX | FALTA |

    Args:
        kpis: KPIs gerais (total_vendas, perc_ating, meta, etc)
        kpis_analise: KPIs de contratos em análise
        kpis_cancel: KPIs de cancelados
        daily_pago: Série diária de valores pagos (para sparkline)
        metas_produto: metas por produto (``calcular_metas_produto_diarias``)
            — sustentam a regra do MIX no card "Falta para Meta".
    """
    total_vendas = kpis.get("total_vendas", 0)
    # "% Mix Atingido" = total vendido ÷ meta MIX, em VALOR (R$), sem
    # ponderar por produto (decisao de 11/2026). O total passar da meta
    # NAO e meta atingida: o veredito e o que falta seguem a regra do
    # MIX no card "Falta para Meta" ao lado — so com o total E cada
    # produto na meta, e o excedente de um produto nao compensa a falta
    # de outro. Meta PRATA/OURO = pontos (página à parte).
    meta_mix = kpis.get("meta_mix", 0)
    regra = avaliar_regra_mix(metas_produto, total_vendas, meta_mix)
    gap = regra["falta"]
    perc_ating = kpis.get("perc_ating_valor", 0)

    cor_status, bg_status, emoji_status, label_status = get_status_full(perc_ating)

    # Linha dos 3 KPIs principais
    du_restantes = kpis.get("du_restantes", 1)
    projecao = kpis.get("projecao", 0)
    # perc_proj em VALOR (projecao R$ / meta_mix), mesma base do % do
    # card. A projecao pela regra do MIX (ritmo de cada produto) fica no
    # bloco "Para Onde Estamos Indo". kpis["perc_proj"] global é
    # projecao_pts/meta_prata — base diferente.
    perc_proj = (projecao / meta_mix * 100) if meta_mix > 0 else 0

    pagos_fmt = _formatar_valor_moeda(total_vendas)
    pagos_total = _formatar_valor_moeda_total(total_vendas)
    proj_fmt = _formatar_valor_moeda(projecao)
    meta_mix_fmt = _formatar_valor_moeda_total(meta_mix)

    card_pagos = f"""
        <div class="mg-kpi-hero" style="flex: 1.2;">
            <div class="mg-kpi-label">💰 Pagos</div>
            <div class="mg-kpi-valor">{pagos_fmt}</div>
            <div class="mg-kpi-sub" style="font-size: 16px; font-weight: 500;">
                {pagos_total}
                <span style="color: var(--mg-text-muted); font-size: 14px;">
                    → Proj: {proj_fmt}
                </span>
            </div>
        </div>"""

    if meta_mix > 0:
        card_meta = f"""
            <div class="mg-kpi-hero" style="flex: 1;">
                <div class="mg-kpi-label">📊 % Mix Atingido</div>
                <div class="mg-kpi-valor" style="color: {cor_status};">
                    {formatar_percentual(perc_ating)}
                </div>
                <div class="mg-kpi-sub" style="font-size: 14px;">
                    Projeção: {formatar_percentual(perc_proj)} |
                    MIX: {meta_mix_fmt}
                </div>
            </div>"""
    else:
        card_meta = """
            <div class="mg-kpi-hero" style="flex: 1;">
                <div class="mg-kpi-label">📊 % Mix Atingido</div>
                <div class="mg-kpi-valor" style="color: var(--mg-text-muted);">—</div>
                <div class="mg-kpi-sub" style="font-size: 14px;">
                    Sem meta definida
                </div>
            </div>"""

    if meta_mix <= 0:
        card_gap = """
            <div class="mg-kpi-hero" style="flex: 1;">
                <div class="mg-kpi-label">🎯 Falta para Meta</div>
                <div class="mg-kpi-valor" style="color: var(--mg-text-muted);">—</div>
                <div class="mg-kpi-sub" style="font-size: 14px;">
                    Sem meta definida
                </div>
            </div>"""
    elif not regra["atingida"]:
        gap_fmt = _formatar_valor_moeda(gap)
        gap_por_dia = gap / du_restantes if du_restantes > 1 else gap
        gap_por_dia_fmt = _formatar_valor_moeda(gap_por_dia)
        detalhe = (
            mensagem_regra_mix(regra)
            if regra["parcial"]
            else f"Falta: {_formatar_valor_moeda_total(gap)}"
        )
        card_gap = f"""
            <div class="mg-kpi-hero" style="flex: 1;">
                <div class="mg-kpi-label">🎯 Falta para Meta</div>
                <div class="mg-kpi-valor mg-kpi-gap">-{gap_fmt}</div>
                <div class="mg-kpi-sub" style="font-size: 14px;">
                    {detalhe}<br>
                    <strong>{gap_por_dia_fmt}/dia</strong>
                </div>
            </div>"""
    else:
        card_gap = f"""
            <div class="mg-kpi-hero" style="flex: 1;">
                <div class="mg-kpi-label">🎯 Falta para Meta</div>
                <div class="mg-kpi-valor" style="color: var(--mg-success-text);">✓ Meta Atingida</div>
                <div class="mg-kpi-sub" style="font-size: 14px;">
                    +{_formatar_valor_moeda_total(total_vendas - meta_mix)} acima
                </div>
            </div>"""

    st.markdown(
        f'<div style="display:flex; gap:clamp(10px,1.2vw,20px); align-items:stretch;">'
        f"{card_pagos}{card_meta}{card_gap}"
        f"</div>",
        unsafe_allow_html=True,
    )


def render_kpis_contexto(
    kpis: Dict,
    kpis_analise: Dict,
    kpis_cancel: Dict,
    medias: Dict,
    perfil: Optional[str] = None,
    on_abrir_mc: Optional[Callable[[], None]] = None,
) -> None:
    """
    Renderiza KPIs de contexto em linha secundária.

    Layout:
        | Em Análise | Cancelados | Média por Consultor | Média por Loja |

    Os cards de Média por Consultor e Média por Loja são exibidos apenas
    para admin, gestor e gerente_comercial. Supervisor e consultor não
    veem esses cards. Os dados já vêm filtrados por RLS, então o
    gerente_comercial vê apenas as lojas/consultores das regiões do
    seu escopo.

    Args:
        kpis: KPIs gerais
        kpis_analise: KPIs de contratos em análise
        kpis_cancel: KPIs de cancelados
        medias: Médias DU
        perfil: Perfil efetivo do usuario logado.
        on_abrir_mc: Abre a pagina "Acompanhamento MC". Quando passado
            (``app.py`` so o passa se ha MC no escopo), a fileira de
            drill-down ganha o botao "Margem Complementar". O estado da
            pagina e do modulo dono (``pages/margem_complementar.py``).
    """
    valor_analise = kpis_analise.get("valor_analise", 0)
    qtd_analise = kpis_analise.get("qtd_analise", 0)
    valor_cancel = kpis_cancel.get("valor_cancelados", 0)
    indice_perda = kpis_cancel.get("indice_perda", 0)
    # Margem Complementar EXCLUIDA dos totais acima (decisao 10/12/2026)
    # — nota "Nao inclui". `.get` com 0 porque o cache de pipeline de uma
    # sessao viva pode ter o dict sem as chaves.
    qtd_analise_mc = int(kpis_analise.get("qtd_analise_mc", 0) or 0)
    valor_analise_mc = kpis_analise.get("valor_analise_mc", 0) or 0
    qtd_cancel_mc = int(kpis_cancel.get("qtd_cancelados_mc", 0) or 0)
    valor_cancel_mc = kpis_cancel.get("valor_cancelados_mc", 0) or 0
    linha_analise_mc = (
        f'<span style="{ESTILO_NOTA_MC}">'
        f"{texto_nao_inclui_mc(qtd_analise_mc, valor_analise_mc)}</span><br>"
        if qtd_analise_mc > 0
        else ""
    )
    linha_cancel_mc = (
        f'<span style="{ESTILO_NOTA_MC}">'
        f"{texto_nao_inclui_mc(qtd_cancel_mc, valor_cancel_mc)}</span><br>"
        if qtd_cancel_mc > 0
        else ""
    )

    # Médias por consultor (em valor)
    total_vendas = kpis.get("total_vendas", 0)
    du_total = kpis.get("du_total", 0)
    # Denominador PONDERADO quando disponivel (migration 091) — a mesma
    # base que o Caderno divide em `weightedHeadcount`. `num_consultores`
    # (quem produziu) continua exibido, agora como diagnostico: a
    # diferenca entre os dois e justamente o que a media escondia.
    num_consultores = medias.get("num_consultores", 0) or kpis.get(
        "num_consultores", 0
    )
    peso_consultores = float(medias.get("peso_consultores", 0) or 0)
    usa_peso = (
        medias.get("denominador_consultores") == "peso"
        and peso_consultores > 0
    )
    denom_consultor = (
        peso_consultores if usa_peso else float(num_consultores)
    )
    if usa_peso:
        rotulo_denominador = (
            f"Dividido por {formatar_decimal(denom_consultor)} gente-m&#234;s "
            f"({num_consultores:,} produziram)"
        )
    else:
        rotulo_denominador = f"Acumulado entre {num_consultores:,} consultores"
    # Numerador = producao da populacao CONSULTOR (sem supervisor, sem
    # VAI E VEM), a mesma que o denominador mede. `total_vendas` inclui
    # os dois — e a regra de 2026-08-10, correta para meta/gap/projecao
    # da rede logo acima, errada aqui: media por consultor sobre duas
    # populacoes diferentes e o defeito que a 096 corrigiu no Caderno
    # criando `paidByConsultants`. Fallback para `total_vendas` so se a
    # chave faltar (dict de media montado por outro caminho).
    prod_consultores = medias.get("producao_consultores")
    num_consultor = (
        float(prod_consultores)
        if prod_consultores is not None
        else float(total_vendas or 0)
    )
    media_consultor = (
        num_consultor / denom_consultor if denom_consultor > 0 else 0
    )
    media_du_consultor = medias.get("media_du_consultor", 0)
    projecao_consultor = media_du_consultor * du_total

    # Médias por loja (em valor). Numerador e denominador SEM VAI E VEM
    # (setor de digitacao, nao loja comparavel): `kpis['num_lojas']` e
    # `total_vendas` contam o setor como loja e diluiam a media. Fallback
    # para `kpis` so se a chave faltar (dict de media de outro caminho).
    prod_lojas = medias.get("producao_lojas")
    if prod_lojas is not None:
        num_lojas = int(medias.get("num_lojas", 0) or 0)
        num_loja = float(prod_lojas)
    else:
        num_lojas = kpis.get("num_lojas", 1)
        num_loja = float(total_vendas or 0)
    # Rotulo da base: lojas fisicas + Digital (o canal entra na
    # comparacao mas nao e loja fisica). Sem Digital no escopo (ex.:
    # gerente de outra regiao) cai no texto simples.
    num_digitais = int(medias.get("num_lojas_digitais", 0) or 0)
    num_fisicas = num_lojas - num_digitais
    if num_digitais > 0:
        rotulo_lojas = (
            f"{num_fisicas:,} lojas f&#237;sicas + Digital "
            f"({num_lojas:,} na compara&#231;&#227;o)"
        )
    else:
        rotulo_lojas = f"Acumulado entre {num_lojas:,} lojas"
    media_loja = num_loja / num_lojas if num_lojas > 0 else 0
    du_dec = kpis.get("du_decorridos", 1)
    if num_lojas > 0 and du_dec > 0:
        media_du_loja = num_loja / num_lojas / du_dec
    else:
        media_du_loja = media_loja
    projecao_loja = media_du_loja * du_total

    # Calcular potencial e impacto
    taxa_conv = 0.35
    potencial = valor_analise * taxa_conv
    meta_mix_ctx = kpis.get("meta_mix", 1)
    impacto_cancel = (valor_cancel / meta_mix_ctx * 100) if meta_mix_ctx > 0 else 0

    # Linha de contexto — flex container único para altura uniforme
    cor_churn, emoji_churn, nivel_churn = get_churn_status(indice_perda)
    mostrar_medias = pode_ver("cards_medias_consultor_loja", perfil)

    # As notas MC vao COLADAS na linha anterior, nunca numa linha
    # propria: fora da temporada sao "" e uma linha so de espacos
    # encerra o bloco HTML do markdown — o resto do card (recuado 4+
    # espacos) vira bloco de codigo na tela.
    card_analise = f"""
        <div class="mg-kpi-context" style="flex: 1;">
            <div class="mg-kpi-ctx-label">⏳ Em Análise</div>
            <div class="mg-kpi-ctx-valor">{_formatar_valor_moeda(valor_analise)}</div>
            <div class="mg-kpi-ctx-sub">
                <span style="font-size:12px;">{formatar_moeda(valor_analise)}</span><br>
                {qtd_analise:,} propostas<br>{linha_analise_mc}
                💡 Se converter 35%: <strong>+{_formatar_valor_moeda(potencial)}</strong>
            </div>
        </div>"""

    card_cancel = f"""
        <div class="mg-kpi-context" style="flex: 1;">
            <div class="mg-kpi-ctx-label">⚠️ Cancelados</div>
            <div class="mg-kpi-ctx-valor">{_formatar_valor_moeda(valor_cancel)}</div>
            <div class="mg-kpi-ctx-sub">
                <span style="font-size:12px;">{formatar_moeda(valor_cancel)}</span><br>{linha_cancel_mc}
                % Cancelamento:
                <strong style="color: {cor_churn};">{formatar_percentual(indice_perda)}</strong>
                {emoji_churn}<br>
                📉 Nível: <strong>{nivel_churn}</strong>
                | Impacto: <strong>-{impacto_cancel:.1f}% da meta</strong>
            </div>
        </div>"""

    cards_html = f"{card_analise}{card_cancel}"
    botoes = [
        ("em_analise", "⏳ Em Análise"),
        ("cancelados", "⚠️ Cancelados"),
    ]

    if mostrar_medias:
        card_consultor = f"""
        <div class="mg-kpi-context" style="flex: 1;">
            <div class="mg-kpi-ctx-label">👤 Média por Consultor</div>
            <div class="mg-kpi-ctx-valor">{_formatar_valor_moeda(media_consultor)}</div>
            <div class="mg-kpi-ctx-sub">
                <span style="font-size:12px;">{formatar_moeda(media_consultor)}</span><br>
                {rotulo_denominador}<br>
                Média DU/consultor:
                <strong>{_formatar_valor_moeda(media_du_consultor)}</strong><br>
                Projeção fim do mês:
                <strong>{_formatar_valor_moeda(projecao_consultor)}</strong>
            </div>
        </div>"""

        card_loja = f"""
        <div class="mg-kpi-context" style="flex: 1;">
            <div class="mg-kpi-ctx-label">🏪 Média por Loja</div>
            <div class="mg-kpi-ctx-valor">{_formatar_valor_moeda(media_loja)}</div>
            <div class="mg-kpi-ctx-sub">
                <span style="font-size:12px;">{formatar_moeda(media_loja)}</span><br>
                {rotulo_lojas}<br>
                Média DU/loja:
                <strong>{_formatar_valor_moeda(media_du_loja)}</strong><br>
                Projeção fim do mês:
                <strong>{_formatar_valor_moeda(projecao_loja)}</strong>
            </div>
        </div>"""

        cards_html += f"{card_consultor}{card_loja}"
        botoes.extend([
            ("media_consultor", "👤 Média / Consultor"),
            ("media_loja", "🏪 Média / Loja"),
        ])

    st.markdown(
        f'<div style="display:flex; gap:clamp(10px,1.2vw,20px); align-items:stretch;">'
        f"{cards_html}"
        f"</div>",
        unsafe_allow_html=True,
    )
    if qtd_analise_mc > 0 or qtd_cancel_mc > 0:
        st.caption(LEGENDA_MARGEM_COMPLEMENTAR)

    # Navegacao para as paginas de detalhe via botao (soft-rerun).
    # NAO usar <a href>: ele recarrega a pagina inteira -> nova sessao
    # Streamlit -> st.session_state zera -> usuario deslogado. O botao
    # so seta card_page e chama st.rerun(), preservando o login.
    #
    # Supervisor e consultor nao acessam o drill-down dos cards: os
    # botoes sao ocultados (e o roteamento em app.py tambem e fechado
    # para esses perfis, como defesa em profundidade).
    if not pode_ver("cards_drilldown", perfil):
        return
    if on_abrir_mc is not None:
        botoes.append(("margem_complementar", "Margem Complementar"))
    _btn_cols = st.columns(len(botoes), gap="small")
    for _col, (_chave, _rotulo) in zip(_btn_cols, botoes):
        with _col:
            if st.button(
                f"🔍 {_rotulo}",
                key=f"mgbtn_{_chave}",
                width="stretch",
            ):
                # Margem Complementar nao e card_page: pagina propria,
                # com permissao propria (`mc_acompanhamento`).
                if _chave == "margem_complementar":
                    on_abrir_mc()
                else:
                    st.session_state["card_page"] = _chave
                st.rerun()


def render_bloco_media_projecao(
    kpis: Dict,
    metas_produto: Optional[List[Dict]] = None,
) -> None:
    """
    Renderiza o bloco de Média vs Meta e Projeção.
    Design compacto unificado: Média → Necessário → Projeção

    ``metas_produto`` sustenta a regra do MIX (``avaliar_regra_mix``):
    "Meta atingida" so com o total e cada produto na meta, e o
    "Necessário" sai da soma do que falta em cada produto.
    """
    from src.dashboard.ui.colors import get_status_text_color

    projecao = kpis.get("projecao", 0)
    meta_mix = kpis.get("meta_mix", 1)
    media_du = kpis.get("media_du", 0)
    total_vendas = kpis.get("total_vendas", 0)
    du_restantes = kpis.get("du_restantes", 1)
    du_total = kpis.get("du_total", 1)
    du_decorridos = kpis.get("du_decorridos", 1)

    # perc_proj precisa estar na mesma base do resto do card (valor vs meta MIX).
    # O kpis["perc_proj"] global é projecao_pts/meta_prata (pontos vs Prata),
    # o que geraria incoerência com média/necessário/projeção em R$ vs MIX.
    # Pela regra do MIX: projeção de cada produto contra a meta dele, sem
    # o excedente de um compensar outro (``projetar_regra_mix``).
    regra_proj = projetar_regra_mix(metas_produto, projecao, meta_mix)
    perc_proj = regra_proj["perc"]

    # Calcular média necessária e projeção. O gap segue a regra do MIX:
    # o excedente de um produto nao cobre a falta de outro.
    regra = avaliar_regra_mix(metas_produto, total_vendas, meta_mix)
    gap = regra["falta"]
    media_necessaria = (
        gap / du_restantes if du_restantes > 0 else 0
    )
    desvio = (
        ((media_du - media_necessaria) / media_necessaria * 100)
        if media_necessaria > 0
        else 0
    )

    # Cores por status
    cor_media, emoji_media, status_texto = get_ritmo_status(desvio)
    cor_proj = (
        get_status_text_color(perc_proj) if meta_mix > 0 else "var(--mg-text)"
    )
    projecao_fmt = (
        f"{formatar_moeda_compacta(projecao)} ({formatar_percentual(perc_proj)})"
        if meta_mix > 0
        else formatar_moeda_compacta(projecao)
    )

    # Progresso temporal: percentual de dias úteis decorridos
    perc_tempo = (
        (du_decorridos / du_total * 100) if du_total > 0 else 0
    )

    # Mensagem contextual
    meta_atingida = regra["atingida"]
    periodo_encerrado = du_restantes <= 0
    msg_regra = mensagem_regra_mix(regra)
    linha_regra = (
        f'<div style="text-align: center; font-size: 13px; margin-top: 8px;'
        f' color: var(--mg-text-muted);">{msg_regra}</div>'
        if msg_regra
        else ""
    )
    if meta_mix <= 0:
        msg_desvio = "Sem meta definida"
    elif meta_atingida:
        msg_desvio = "Meta atingida"
    elif periodo_encerrado:
        # Sem dia útil restante a média necessária é 0, e o desvio 0 saía
        # como "na média" (verde).
        cor_media = "var(--mg-danger-text)"
        msg_desvio = "Período encerrado — meta não atingida"
    elif regra_proj["pendentes"]:
        # O ritmo total pode sobrar num produto e faltar em outro: a
        # média geral "acima do necessário" escondia isso. Produto
        # projetado abaixo da meta = ritmo dele abaixo do necessário.
        cor_media = "var(--mg-danger-text)"
        msg_desvio = (
            "Ritmo abaixo do necessário em: "
            f"{nomes_pendentes_mix(regra_proj)}"
        )
    else:
        msg_desvio = (
            f"{abs(desvio):.0f}% "
            f"{'acima' if desvio > 0 else 'abaixo'} do necessário"
        )
    if meta_mix <= 0:
        msg_fechamento = ""
    else:
        verbo = "Fechamos" if periodo_encerrado else "Fecharemos"
        direcao = "acima" if perc_proj >= 100 else "abaixo"
        msg_fechamento = (
            f"{verbo} {abs(100 - perc_proj):.0f}% {direcao} da meta"
        )

    st.markdown("---")
    st.markdown("### 📈 Para Onde Estamos Indo")

    # Card único compacto
    st.markdown(
        f"""
        <div style="background: var(--mg-surface); border-radius: 12px;
                    padding: 20px; border: 1px solid var(--mg-border);">
            <!-- Linha de métricas principais -->
            <div style="display: flex; justify-content: space-between; align-items: center;
                        margin-bottom: 16px;">
                <div style="text-align: center; flex: 1;">
                    <div style="font-size: 13px; color: var(--mg-text-muted);
                                text-transform: uppercase;
                                letter-spacing: 0.5px; margin-bottom: 4px;">
                        Média Atual
                    </div>
                    <div style="font-size: 24px; font-weight: 700; color: {cor_media};">
                        {formatar_moeda_compacta(media_du)}/dia
                    </div>
                </div>
                <div style="font-size: 24px; color: var(--mg-text-subtle); margin: 0 12px;">→</div>
                <div style="text-align: center; flex: 1;">
                    <div style="font-size: 13px; color: var(--mg-text-muted);
                                text-transform: uppercase;
                                letter-spacing: 0.5px; margin-bottom: 4px;">
                        Necessário
                    </div>
                    <div style="font-size: 24px; font-weight: 700; color: var(--mg-text);">
                        {formatar_moeda_compacta(media_necessaria)}/dia
                    </div>
                </div>
                <div style="font-size: 24px; color: var(--mg-text-subtle); margin: 0 12px;">→</div>
                <div style="text-align: center; flex: 1;">
                    <div style="font-size: 13px; color: var(--mg-text-muted);
                                text-transform: uppercase;
                                letter-spacing: 0.5px; margin-bottom: 4px;">
                        Projeção Fim
                    </div>
                    <div style="font-size: 24px; font-weight: 700; color: {cor_proj};">
                        {projecao_fmt}
                    </div>
                </div>
            </div>
            <!-- Barra de progresso temporal -->
            <div style="margin-bottom: 12px;">
                <div style="display: flex; justify-content: space-between;
                            font-size: 13px; color: var(--mg-text-muted); margin-bottom: 6px;">
                    <span>Início do mês</span>
                    <span>{du_decorridos} de {du_total} dias úteis ({perc_tempo:.0f}%)</span>
                    <span>Fechamento</span>
                </div>
                <div style="background: var(--mg-border); height: 8px;
                            border-radius: 4px; overflow: hidden;">
                    <div style="background: var(--mg-gradient-1);
                                width: {perc_tempo:.0f}%; height: 100%; border-radius: 4px;
                                transition: width 0.5s ease;"></div>
                </div>
            </div>
            <!-- Mensagem contextual -->
            <div style="display: flex; justify-content: center; gap: 24px;
                        font-size: 14px; color: var(--mg-text-muted);">
                <span><strong style="color: {cor_media};">{msg_desvio}</strong></span>
                <span>·</span>
                <span><strong style="color: {cor_proj};">{msg_fechamento}</strong></span>
            </div>{linha_regra}
        </div>
        """,
        unsafe_allow_html=True,
    )


def _display_name_produto(produto: str) -> str:
    """Retorna nome amigável para produto do MIX."""
    nomes = {
        "CNC": "CNC",
        "CLT": "CLT",
        "SAQUE": "Saque",
        "CONSIGNADO": "Consignado",
        "FGTS_ANT_BEN_CNC13": PACK_LABEL_AGREGADO,
    }
    return nomes.get(produto, produto)


def _calcular_indicador_media(
    valor_atual: float, media_org: float
) -> tuple[str, str, str, str]:
    """
    Calcula indicador visual de comparação com média da organização.

    Compara a Média DU do perfil contra a Média DU empresa (mesma
    granularidade conceitual: ritmo diário). Faróis:
      - Acima (>= +10%): verde
      - Na média (-10% a +10%): amarelo
      - Abaixo (<= -10%): vermelho

    Retorna: (emoji, cor, label, descricao)
    """
    if media_org <= 0:
        return "➡️", "var(--mg-text-muted)", "—", "Sem dados"

    razao = valor_atual / media_org
    perc_diff = (razao - 1) * 100

    if razao >= 1.10:
        return (
            "🟢",
            "var(--mg-success-text)",
            f"+{perc_diff:.0f}%",
            "Acima da média",
        )
    elif razao <= 0.90:
        return (
            "🔴",
            "var(--mg-danger-text)",
            f"{perc_diff:.0f}%",
            "Abaixo da média",
        )
    else:
        return (
            "🟡",
            "var(--mg-warning-text)",
            f"{perc_diff:+.0f}%",
            "Na média",
        )


def render_cards_produto_mix(
    metas_produto: List[Dict],
    medias_organizacao: Optional[Dict[str, float]] = None,
    perfil: Optional[str] = None,
) -> None:
    """Renderiza cards compactos para cada produto do MIX."""
    if not metas_produto:
        return

    # Filtra apenas os 5 produtos principais do MIX
    produtos_mix = [
        p for p in metas_produto
        if p.get("produto", "") in {
            "CNC", "CLT", "SAQUE", "CONSIGNADO", "FGTS_ANT_BEN_CNC13"
        }
    ]
    if not produtos_mix:
        return

    # Perfis que devem ver o comparativo com média da organização.
    # A granularidade da "média empresa" é definida em
    # ``calcular_medias_organizacao`` (gerais.py):
    #   - gerente_comercial: média DU entre regiões (sem ALEXANDRE)
    #   - supervisor: média DU entre lojas
    #   - consultor: média DU entre consultores (sem supervisores)
    perfis_comparativo = {"gerente_comercial", "supervisor", "consultor"}
    mostrar_comparativo = perfil in perfis_comparativo

    st.markdown("---")

    # Cards MIX — carrossel horizontal estilo Netflix
    cards_html = []
    for prod in produtos_mix:
        nome = _display_name_produto(prod.get("produto", ""))
        valor = float(prod.get("valor_atual", 0) or 0)
        meta_total = float(prod.get("meta_total", 0) or 0)
        meta_dia = float(prod.get("meta_diaria", 0) or 0)
        media_du = float(prod.get("ritmo_diario", 0) or 0)
        projecao = float(prod.get("projecao", 0) or 0)
        perc_proj = float(prod.get("perc_projecao", 0) or 0)

        # Indicador de comparação com média da organização.
        # IMPORTANTE: comparamos a Média DU do perfil (`media_du`)
        # com a Média DU empresa (`media_org`) — ambas no mesmo
        # ritmo diário, calculadas em ``calcular_medias_organizacao``.
        if mostrar_comparativo and medias_organizacao:
            media_org = float(
                medias_organizacao.get(prod.get("produto", ""), 0) or 0
            )
            emoji, cor_ind, label_ind, descricao = (
                _calcular_indicador_media(media_du, media_org)
            )
            linha_comparativo = (
                f'<div style="margin-top: 6px; padding-top: 6px; '
                f'border-top: 1px solid var(--mg-border);">'
                f'<span style="font-size: 13px; color: var(--mg-text-muted);">'
                f'Média empresa: </span>'
                f'<strong style="color: {cor_ind};">{formatar_moeda(media_org)}</strong> '
                f'<span style="color: {cor_ind}; font-size: 13px;">'
                f'{emoji} {descricao} ({label_ind})</span></div>'
            )
        else:
            if meta_total <= 0:
                linha_comparativo = (
                    "<span style='color: var(--mg-text-muted);'>"
                    "Sem meta neste período</span>"
                )
            else:
                perc = float(prod.get("perc_atingido", 0) or 0)
                cor = (
                    "var(--mg-success-text)" if perc >= 100
                    else "var(--mg-warning-text)" if perc >= 70
                    else "var(--mg-danger-text)"
                )
                linha_comparativo = (
                    f"Atingimento: <span style='color: {cor}; font-weight: 600;'>"
                    f"{perc:.1f}%</span>"
                )

        cor_proj = (
            "var(--mg-success-text)" if perc_proj >= 100
            else "var(--mg-warning-text)" if perc_proj >= 70
            else "var(--mg-danger-text)"
        )
        cards_html.append(
            # `flex:1 0 <basis>` (grow 1, shrink 0): em telas largas os
            # cards crescem e ocupam a linha toda — antes ficavam presos
            # em 260px e sobrava espaco vazio, o que tambem espremia a
            # tipografia (que escala por cqi). Shrink 0 preserva o
            # carrossel: em telas estreitas eles mantem a base e o
            # container rola. `max-width` evita o card gigante quando ha
            # poucos produtos no MIX.
            f'<div class="mg-kpi-context" style="'
            f'flex:1 0 clamp(180px, 20%, 260px); max-width:340px; '
            f'scroll-snap-align:start;">'
            f'<div class="mg-kpi-ctx-label">{nome}</div>'
            f'<div class="mg-kpi-ctx-valor">{formatar_moeda(valor)}</div>'
            f'<div class="mg-kpi-ctx-sub">'
            f'Meta: <strong>{formatar_moeda(meta_total)}</strong><br>'
            f'Meta/dia: <strong>{formatar_moeda(meta_dia)}</strong><br>'
            f'Média DU: <strong>{formatar_moeda(media_du)}</strong><br>'
            f'Projeção: <strong>{formatar_moeda(projecao)}</strong>'
            f'<span style="font-size:12px; color:{cor_proj};">({perc_proj:.1f}%)</span><br>'
            f'{linha_comparativo}'
            f'</div></div>'
        )

    btn_style = (
        "background:var(--mg-surface); border:1px solid var(--mg-border); "
        "border-radius:8px; width:32px; height:32px; cursor:pointer; "
        "font-size:18px; line-height:1; display:flex; align-items:center; "
        "justify-content:center; box-shadow:var(--mg-shadow-sm); "
        "color:var(--mg-text); flex-shrink:0;"
    )
    # Botões sem onclick — JS anexado via st.iframe (same-origin)
    # porque React descarta atributos onclick ao renderizar via dangerouslySetInnerHTML
    st.markdown(
        f'<div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:12px;">'
        f'<span style="font-size:1.25rem; font-weight:700;">🏷️ Produtos MIX</span>'
        f'<div style="display:flex; gap:8px;">'
        f'<button id="mg-mix-prev" style="{btn_style}">&#8249;</button>'
        f'<button id="mg-mix-next" style="{btn_style}">&#8250;</button>'
        f'</div></div>'
        f'<div id="mg-mix-scroll" style="display:flex; gap:clamp(10px,1.2vw,20px); align-items:stretch; '
        f'overflow-x:auto; scroll-snap-type:x mandatory; -webkit-overflow-scrolling:touch; '
        f'padding-bottom:4px;">'
        + "".join(cards_html)
        + "</div>",
        unsafe_allow_html=True,
    )
    st.iframe(
        """
        <script>
        (function () {
            function attach() {
                var p = window.parent.document;
                var scroll = p.getElementById('mg-mix-scroll');
                var prev   = p.getElementById('mg-mix-prev');
                var next   = p.getElementById('mg-mix-next');
                if (!scroll || !prev || !next) { setTimeout(attach, 100); return; }
                prev.onclick = function () { scroll.scrollBy({ left: -216, behavior: 'smooth' }); };
                next.onclick = function () { scroll.scrollBy({ left:  216, behavior: 'smooth' }); };
            }
            attach();
        })();
        </script>
        """,
        height=1,
    )


def render_cards_aceleradores(
    kpis_qtd: List[Dict],
    perfil: str = "",
) -> None:
    """Renderiza cards para Aceleradores (contados por quantidade)."""
    if not kpis_qtd:
        return

    st.markdown("---")
    st.markdown("### 🚀 Aceleradores")

    _usa_ref = perfil in ("supervisor", "consultor")
    _label_ref = (
        "Média p/ Loja" if perfil == "supervisor"
        else "Média p/ Consultor" if perfil == "consultor"
        else "Média DU"
    )

    # Cards Aceleradores — flex container único para altura uniforme
    cards_html = []
    for prod in kpis_qtd:
        nome = prod.get("nome", prod.get("produto", ""))
        qtd = int(prod.get("qtd_paga", 0) or 0)
        proj = int(prod.get("projecao", 0) or 0)
        qtd_analise = int(prod.get("qtd_analise", 0) or 0)
        if _usa_ref and prod.get("media_ref") is not None:
            val_comp = int(round(float(prod["media_ref"])))
        else:
            val_comp = int(round(float(prod.get("ritmo_diario", 0) or 0)))
        cards_html.append(
            # `flex:1 1 220px` + wrap na linha: com 4 aceleradores lado a
            # lado, abaixo de ~1000px cada card caia para menos de 200px
            # e a tipografia (que escala por cqi) travava no piso.
            f'<div class="mg-kpi-context" style="flex:1 1 220px; min-width:0;">'
            f'<div class="mg-kpi-ctx-label">{nome}</div>'
            f'<div class="mg-kpi-ctx-valor">{qtd:,}</div>'
            f'<div class="mg-kpi-ctx-sub">'
            f'Projeção: <strong>{proj:,}</strong><br>'
            f'{_label_ref}: <strong>{val_comp:,}</strong><br>'
            f'Análise: <strong>{qtd_analise:,}</strong>'
            f'</div></div>'
        )

    st.markdown(
        '<div style="display:flex; flex-wrap:wrap; '
        'gap:clamp(10px,1.2vw,20px); align-items:stretch;">'
        + "".join(cards_html)
        + "</div>",
        unsafe_allow_html=True,
    )


_MESES_RECONQ = {
    1: "Jan", 2: "Fev", 3: "Mar", 4: "Abr", 5: "Mai", 6: "Jun",
    7: "Jul", 8: "Ago", 9: "Set", 10: "Out", 11: "Nov", 12: "Dez",
}


def _render_barra_reconquista(barra_esq: str, barra_dir: str, cor_barra: str) -> None:
    """Renderiza a barra-resumo (número à esquerda + faixa/alerta à
    direita) acima dos cards de Reconquista. Compartilhada pelos dois
    regimes (acelerador combinado e conversão), que só diferem no HTML
    de cada lado — mantém o markup em um único lugar."""
    st.markdown(
        '<div style="display:flex; align-items:center; gap:16px; '
        'flex-wrap:wrap; margin:4px 2px 12px; padding:12px 18px; '
        'background: var(--mg-surface); border: 1px solid var(--mg-border); '
        f'border-left: 4px solid {cor_barra}; '
        'border-radius: var(--mg-radius-md);">'
        f'<div>{barra_esq}</div>'
        f'<div style="flex:1; min-width:180px;">{barra_dir}</div>'
        '</div>',
        unsafe_allow_html=True,
    )


def _cor_texto_faixa(faixa: Dict) -> str:
    """Cor de texto da faixa de prêmio/deflator.

    O hex de ``faixa["cor"]`` (kpis/reconquista.py) não tem contraste
    para texto; a faixa é traduzida em token pelo ajuste.
    """
    ajuste = faixa.get("ajuste_pct")
    if ajuste is None:
        return "var(--mg-text)"
    if ajuste == 0:
        return "var(--mg-text-muted)"
    if ajuste > 0:
        return "var(--mg-success-text)"
    return "var(--mg-danger-text)" if ajuste <= -20 else "var(--mg-warning-text)"


# Janela da maciça no texto bruto do arquivo ("Maciça 202701 | 03/12 a
# 05/01"): o trecho depois do "|". Formato fora disso => sem janela.
_RE_JANELA_MACICA = re.compile(
    r"\d{1,2}/\d{1,2}(?:/\d{2,4})?\s+a\s+\d{1,2}/\d{1,2}(?:/\d{2,4})?"
)


def _janela_macica(texto) -> Optional[str]:
    """"03/12 a 05/01" do texto bruto da janela; None se nao casar."""
    if not isinstance(texto, str) or "|" not in texto:
        return None
    m = _RE_JANELA_MACICA.search(texto.split("|", 1)[1])
    return " ".join(m.group(0).split()) if m else None


def rotulo_promessa_macica(totais: Dict) -> Optional[str]:
    """Rotulo do periodo das Promessas quando ele conta pela maciça.

    `totais["promessa_macica"]` (AAAAMM) so existe a partir de 11/2026
    (periodo M mede a maciça M+1). Devolve "Maciça 202612" e, com a
    janela do arquivo (`promessa_janela`, so em PROMESSA_OK), "Maciça
    202612 (05/11 a 02/12)". None antes de 11/2026: quem chama mantem o
    rotulo do mes.
    """
    macica = totais.get("promessa_macica")
    if macica is None:
        return None
    rotulo = f"Maciça {macica}"
    janela = _janela_macica(totais.get("promessa_janela"))
    return f"{rotulo} ({janela})" if janela else rotulo


def texto_promessa_reimportar(mm_aaaa: str, macica) -> str:
    """Aviso de PROMESSA_REIMPORTAR: periodo por maciça com dado gravado
    na regra antiga (data da promessa)."""
    alvo = f"Maciça {macica}" if macica is not None else "maciça vigente"
    return (
        f"Promessa Diária de {mm_aaaa} está na regra antiga (data da "
        f"promessa). Reimporte o arquivo no angry-man para contar pela "
        f"{alvo}."
    )


def _sub_promessas_v3(totais: Dict) -> str:
    """Subtexto do card Promessas na V3 (Promessa Diaria, PROMESSA_OK).

    Insights do proprio arquivo, sem variacao vs periodo anterior
    (decisao V3). Percentual no padrao do modulo (`:.1f`) e sem virgula
    literal — `_card_contexto` troca "," por "." no card inteiro.
    `promessas_efetivadas` None = badge da liga indisponivel: o texto
    diz isso em vez de mostrar 0.
    """
    pct_aceito = float(totais.get("pct_retorno_aceito") or 0.0)
    pendentes = int(totais.get("retorno_pendente") or 0)
    nao_aceitos = int(totais.get("retorno_nao_aceito") or 0)
    outros = int(totais.get("retorno_outros") or 0)

    linha_retorno = (
        f'Retorno INSS: <strong>{pct_aceito:.1f}%</strong> aceito · '
        f'{pendentes:,} pendentes · {nao_aceitos:,} não aceitos'
    )
    if outros > 0:
        linha_retorno += f' · {outros:,} outros'

    efetivadas = totais.get("promessas_efetivadas")
    linha_efet = (
        "Efetivação indisponível"
        if efetivadas is None
        else f"{int(efetivadas):,} já efetivadas (liga)"
    )

    linhas = [linha_retorno, f'<span style="color: var(--mg-text-subtle);">{linha_efet}</span>']
    nao_elegiveis = int(totais.get("nao_elegiveis") or 0)
    if nao_elegiveis > 0:
        linhas.append(
            f'<span style="color: var(--mg-text-subtle);">+{nao_elegiveis:,} não '
            f'elegíveis fora da conta</span>'
        )
    # A partir de 11/2026 o periodo conta pela maciça: o card diz qual.
    rotulo_macica = rotulo_promessa_macica(totais)
    if rotulo_macica:
        linhas.append(
            f'<span style="color: var(--mg-text-subtle);">{rotulo_macica}</span>'
        )
    return "<br>".join(linhas)


def _texto_liga_secundaria(totais: Dict) -> str:
    """Linha "Liga Help" do card de Efetivadas (>= 11/2026).

    A liga continua importada como metrica propria: mostra a contagem
    `qtde = 1` quando ha liga do periodo; senao diz por que nao ha
    numero (nunca 0 no lugar de "nao importada"). Sem virgula literal:
    `_card_contexto` troca "," por "." no card inteiro.
    """
    status = totais.get("liga_status", LIGA_FORA)
    if status == LIGA_NAO_IMPORTADA:
        return "Liga Help: não importada"
    if status == LIGA_ERRO:
        return "Liga Help: indisponível"
    n = totais.get("liga_efetivadas")
    if n is None:
        return "Liga Help: indisponível"
    return f"Liga Help: {int(n):,} contabilizadas"


def render_cards_reconquista(
    dados: Optional[Dict],
    mes: int,
    ano: int,
) -> None:
    """Bloco resumido de KPIs do Reconquista MG CRED (v2).

    Renderiza 3 cards minimalistas (Efetivadas, Promessas, Cobrança
    Consignável) no estilo `mg-kpi-context`, seguidos da faixa do
    acelerador combinado por consultor. A apuracao é mensal por
    dt_fim_relacionamento com defasagem de 1 mes (ja resolvida no
    loader). No-op se `dados` for vazio.
    """
    if not dados:
        return

    totais = dados.get("totais") or {}
    total = int(totais.get("total", 0))            # elegiveis (base)
    total_geral = int(totais.get("total_geral", total))

    ref_mes = dados.get("ref_mes")
    ref_ano = dados.get("ref_ano")
    ref_label = (
        f"{_MESES_RECONQ.get(ref_mes, '?')}/{ref_ano}" if ref_mes else "—"
    )

    # Liga (>= 09/2026): Efetivadas = contagem do banco no proprio mes;
    # Promessas seguem do export (fim de relacionamento em M-1).
    liga_status = totais.get("liga_status", LIGA_FORA)
    em_liga = liga_status != LIGA_FORA
    liga_sem_dado = liga_status in (LIGA_NAO_IMPORTADA, LIGA_ERRO)
    apur_label = f"{_MESES_RECONQ.get(mes, '?')}/{ano}"

    # Extrator de Reconquistas (>= 11/2026): Efetivadas = elegiveis do
    # extrator do banco; a liga vira linha secundaria do card. Sem import
    # ou com erro: "—" e sem faixa do acelerador — a liga NAO entra no
    # lugar. Chave ausente => FORA (regime da liga/export intocado).
    extrator_status = totais.get("extrator_status", EXTRATOR_FORA)
    em_extrator = extrator_status != EXTRATOR_FORA
    extrator_sem_dado = extrator_status in (
        EXTRATOR_NAO_IMPORTADA, EXTRATOR_ERRO,
    )
    # A parcela de Reconquista do acelerador: extrator a partir de
    # 11/2026, liga antes.
    efetivadas_sem_dado = (
        extrator_sem_dado if em_extrator else liga_sem_dado
    )
    apur_mm_aaaa = f"{mes:02d}/{ano}"

    # Promessa Diaria (V3, >= 09/2026): Promessas = elegiveis do arquivo
    # do banco no periodo, sem variacao vs periodo anterior. 09-10/2026
    # contam pelo mes de dt_promessa; a partir de 11/2026, pela maciça
    # vigente (periodo M mede a maciça M+1). Sem import, com erro de
    # leitura ou gravado na regra antiga (REIMPORTAR) o card mostra "—",
    # nunca 0. Chave ausente => legado (FORA), caminho do export intocado.
    promessa_status = totais.get("promessa_status", PROMESSA_FORA)
    em_promessa_v3 = promessa_status != PROMESSA_FORA
    promessa_sem_dado = promessa_status in (
        PROMESSA_NAO_IMPORTADA, PROMESSA_ERRO, PROMESSA_REIMPORTAR,
    )
    rotulo_macica = rotulo_promessa_macica(totais)
    if not em_promessa_v3:
        caption_prom = f"**Promessas** = fim de relacionamento em {ref_label}"
    elif rotulo_macica:
        caption_prom = (
            f"**Promessas** = promessas da {rotulo_macica} "
            f"(Promessa Diária)"
        )
    else:
        caption_prom = (
            f"**Promessas** = promessas feitas em {apur_label} "
            f"(Promessa Diária)"
        )

    st.markdown("---")
    st.markdown("### 🎯 Reconquista")
    if em_extrator:
        st.caption(
            f"Apuração {apur_label} · **Efetivadas** = reconquistas "
            f"elegíveis do Extrator de Reconquistas (banco) de "
            f"{apur_label} · {caption_prom}"
        )
        if extrator_status == EXTRATOR_NAO_IMPORTADA:
            st.warning(
                f"Extrator de Reconquistas de {apur_label} ainda não "
                f"importado — sem Efetivadas nem faixa do acelerador até "
                f"o upload no importador."
            )
        elif extrator_status == EXTRATOR_ERRO:
            st.error(
                f"Não foi possível carregar o Extrator de Reconquistas de "
                f"{apur_label} — Efetivadas e faixa do acelerador "
                f"indisponíveis."
            )
    elif em_liga:
        st.caption(
            f"Apuração {apur_label} · **Efetivadas** = contabilizadas "
            f"pela liga (banco) em {apur_label} · {caption_prom}"
        )
        if liga_status == LIGA_NAO_IMPORTADA:
            st.warning(
                f"Liga de {apur_label} ainda não importada — sem "
                f"Efetivadas nem faixa do acelerador até o upload no "
                f"importador."
            )
        elif liga_status == LIGA_ERRO:
            st.error(
                f"Não foi possível carregar a liga de {apur_label} — "
                f"Efetivadas e faixa do acelerador indisponíveis."
            )
    elif em_promessa_v3:
        # Hoje liga e V3 comecam juntas (09/2026); ramo defensivo caso
        # as vigencias se separem: Efetivadas do export, Promessas da V3.
        st.caption(
            f"Apuração {apur_label} · **Efetivadas** = fim de "
            f"relacionamento em {ref_label} · {caption_prom}"
        )
    else:
        st.caption(
            f"Apuração {apur_label} · fim de "
            f"relacionamento em **{ref_label}**"
        )

    if promessa_status == PROMESSA_NAO_IMPORTADA:
        st.warning(
            f"Promessa Diária de {apur_mm_aaaa} ainda não importada — "
            f"sem Promessas até o upload no importador."
        )
    elif promessa_status == PROMESSA_REIMPORTAR:
        st.warning(texto_promessa_reimportar(
            apur_mm_aaaa, totais.get("promessa_macica"),
        ))
    elif promessa_status == PROMESSA_ERRO:
        st.error(
            f"Não foi possível carregar a Promessa Diária de "
            f"{apur_mm_aaaa} — Promessas indisponíveis."
        )

    # Cobranca Consignavel com erro: contagem None, sem faixa do
    # acelerador (o loader nao a calcula). Chave ausente => sem erro.
    consignavel_erro = (
        totais.get("consignavel_status") == CONSIGNAVEL_ERRO
    )
    if consignavel_erro:
        st.error(
            f"Não foi possível carregar a Cobrança Consignável de "
            f"{apur_mm_aaaa} — contagem e faixa do acelerador "
            f"indisponíveis."
        )

    # Na liga / Promessa V3 o export vazio nao encerra o bloco:
    # Efetivadas e Promessas nao dependem dele.
    if total == 0 and not em_liga and not em_promessa_v3:
        msg = (
            f"Sem contratos com fim de relacionamento em {ref_label}."
            if total_geral == 0
            else f"Sem clientes elegíveis em {ref_label} "
            f"({total_geral} não elegíveis)."
        )
        st.info(msg)
        return

    efet = int(totais.get("efetivadas", 0))
    # `promessas` e None na V3 sem dado (nao importada/erro): o 0 aqui
    # so alimenta as contas do legado — o card V3 sem dado mostra "—".
    prom = int(totais.get("promessas") or 0)
    # Acelerador novo (vigente a partir de 08/2026). Chave ausente no
    # dict => 0, mesmo tratamento dado aos demais totais opcionais.
    # Com erro de leitura a contagem e None: o card mostra "—", e o 0
    # aqui so alimenta contas que a UI nao exibe nesse caso.
    consignavel = int(totais.get("cobranca_consignavel", 0) or 0)
    acelerador = efet + consignavel
    acelerador_perfil = totais.get("acelerador_perfil")
    faixa_agregada = totais.get("faixa_agregada")
    conversao = float(totais.get("conversao", 0.0))
    faixa = totais.get("faixa") or {}
    cor_faixa = _cor_texto_faixa(faixa)
    faixa_rotulo = faixa.get("rotulo", "—")

    pct_efet = efet / total * 100 if total else 0.0
    pct_prom = prom / total * 100 if total else 0.0

    # Taxa que a base alcançaria se todas as promessas virassem efetivadas.
    taxa_potencial = (efet + prom) / total * 100 if total else 0.0

    # Variação das promessas vs o período de apuração anterior.
    prom_ant = int(totais.get("promessas_anterior", 0))
    if prom_ant > 0:
        var_prom = (prom - prom_ant) / prom_ant * 100
        if var_prom > 0:
            seta_prom, cor_prom = "▲", "var(--mg-success-text)"
        elif var_prom < 0:
            seta_prom, cor_prom = "▼", "var(--mg-danger-text)"
        else:
            seta_prom, cor_prom = "→", "var(--mg-text-muted)"
        var_prom_html = (
            f'<span style="color: {cor_prom};">'
            f'{seta_prom} {abs(var_prom):.1f}%</span> vs período ant.'
        )
    elif prom > 0:
        var_prom_html = '<span style="color: var(--mg-text-subtle);">novo vs período ant.</span>'
    else:
        var_prom_html = '<span style="color: var(--mg-text-subtle);">— vs período ant.</span>'

    if extrator_sem_dado:
        card_efet = _card_contexto(
            "✅ Efetivadas",
            "—",
            (
                "Extrator de Reconquistas não importado"
                if extrator_status == EXTRATOR_NAO_IMPORTADA
                else "Falha ao carregar o Extrator de Reconquistas"
            )
            + f'<br><span style="color: var(--mg-text-subtle);">{apur_label}</span>',
        )
    elif em_extrator:
        card_efet = _card_contexto(
            "✅ Efetivadas",
            f"{efet:,}",
            (
                f'Reconquistas elegíveis · {apur_label}'
                f'<br><span style="color: var(--mg-text-subtle);">'
                f'{_texto_liga_secundaria(totais)}</span>'
            ),
        )
    elif liga_sem_dado:
        card_efet = _card_contexto(
            "✅ Efetivadas",
            "—",
            (
                "Liga não importada"
                if liga_status == LIGA_NAO_IMPORTADA
                else "Falha ao carregar a liga"
            )
            + f'<br><span style="color: var(--mg-text-subtle);">{apur_label}</span>',
        )
    elif em_liga:
        # Sem base total na liga: so a quantidade (sem conversao/faixa
        # CNC — decisao do usuario, 02/10/2026).
        nao_contab = int(totais.get("liga_nao_contabilizadas", 0) or 0)
        card_efet = _card_contexto(
            "✅ Efetivadas",
            f"{efet:,}",
            (
                f'Contabilizadas pela liga · {apur_label}'
                f'<br><span style="color: var(--mg-text-subtle);">{nao_contab:,} '
                f'listadas não contabilizadas</span>'
            ),
        )
    else:
        card_efet = _card_contexto(
            "✅ Efetivadas",
            f"{efet:,}",
            (
                f'<strong style="color: {cor_faixa};">{pct_efet:.1f}%</strong> '
                f'de conversão'
                f'<br><span style="color: var(--mg-text-subtle);">sobre {total} elegíveis</span>'
            ),
            valor_style=f' style="color: {cor_faixa};"',
        )

    # "Se efetivadas" soma Efetivadas e Promessas sobre a base do
    # export — na liga as duas parcelas vem de fontes diferentes, entao
    # a linha sai.
    sub_prom = f'{pct_prom:.1f}% · {var_prom_html}'
    if em_liga:
        sub_prom += (
            f'<br><span style="color: var(--mg-text-subtle);">sobre {total} elegíveis '
            f'de {ref_label}</span>'
        )
    else:
        sub_prom += (
            f'<br><span style="color: var(--mg-text-subtle);">Se efetivadas: '
            f'<strong>{taxa_potencial:.1f}%</strong> da base</span>'
        )
    if promessa_sem_dado:
        motivo_prom = {
            PROMESSA_NAO_IMPORTADA: "Promessa Diária não importada",
            PROMESSA_REIMPORTAR: "Promessa Diária na regra antiga — reimportar",
        }.get(promessa_status, "Falha ao carregar a Promessa Diária")
        card_prom = _card_contexto(
            "⏳ Promessas",
            "—",
            motivo_prom
            + f'<br><span style="color: var(--mg-text-subtle);">'
            f'{rotulo_macica or apur_label}</span>',
        )
    elif em_promessa_v3:
        card_prom = _card_contexto(
            "⏳ Promessas", f"{prom:,}", _sub_promessas_v3(totais),
        )
    else:
        card_prom = _card_contexto("⏳ Promessas", f"{prom:,}", sub_prom)

    # Acelerador combinado: soma com Efetivadas para resolver a faixa
    # do consultor (a legenda mostra a soma; a faixa vem por consultor
    # logo abaixo). Sem vírgula literal no texto — `_card_contexto`
    # troca "," por "." no card inteiro (separador de milhar BR).
    acelerador_txt = (
        "—" if efetivadas_sem_dado or consignavel_erro
        else f"{acelerador:,}"
    )
    if consignavel_erro:
        card_consignavel = _card_contexto(
            "💰 Cobrança Consignável",
            "—",
            (
                "Falha ao carregar a Cobrança Consignável"
                '<br><span style="color: var(--mg-text-subtle);">Acelerador combinado: '
                '<strong>—</strong> com Efetivadas</span>'
            ),
        )
    else:
        card_consignavel = _card_contexto(
            "💰 Cobrança Consignável",
            f"{consignavel:,}",
            (
                'Contrato Novo · BMG · propostas pagas'
                f'<br><span style="color: var(--mg-text-subtle);">Acelerador combinado: '
                f'<strong>{acelerador_txt}</strong> com Efetivadas</span>'
            ),
        )

    # Barra-resumo acima dos cards — só para perfil consultor (decisão do
    # usuário: supervisor/gerente_comercial/gestor/admin não veem nenhuma
    # moldura de faixa/prêmio aqui, nem a antiga nem a nova; ficam só com
    # os 3 cards + tabelas abaixo, que já refletem o "quadro atual" no
    # escopo RLS de cada um). Dentro de consultor, dois regimes:
    #  - `faixa_agregada` presente (apuração >= 08/2026): contagem
    #    combinada à esquerda e, à direita, só o alerta da faixa negativa
    #    (`is_deflator`, vindo do banco — nada hardcoded aqui). Acima dela
    #    nenhuma faixa/prêmio positivo é revelado — o rótulo por consultor
    #    fica na tabela abaixo.
    #  - `faixa_agregada` ausente (apuração anterior a 08/2026): sistema
    #    antigo (% de conversão + `_faixa_premio_conversao`).
    if acelerador_perfil == "consultor" and faixa_agregada is not None:
        alerta_deflator = bool(faixa_agregada.get("is_deflator", False))
        cor_barra = (
            "var(--mg-danger-text)" if alerta_deflator else "var(--mg-text)"
        )
        barra_esq = (
            '<div style="font-size:12px; color:var(--mg-text-muted);">'
            '🎯 Reconquistas + Cobrança Consignável</div>'
            f'<div style="font-size:26px; font-weight:700; '
            f'color:{cor_barra};">'
            + f"{acelerador:,}".replace(",", ".")
            + '</div>'
        )
        if alerta_deflator:
            barra_dir = (
                '<div style="font-size:12px; color:var(--mg-text-muted);">'
                'Faixa de prêmio</div>'
                f'<div style="font-size:16px; font-weight:600; '
                f'color:{cor_barra};">-10% SOBRE PRÊMIO TOTAL</div>'
            )
        else:
            # Sem rótulo "Faixa de prêmio" acima: não há faixa a exibir
            # aqui, e o texto apenas nomeia o número da esquerda.
            barra_dir = (
                '<div style="font-size:16px; font-weight:600; '
                'color:var(--mg-text); line-height:1.35;">'
                'Quantidade de Reconquistas e Cobrança Consignável '
                'Elegível</div>'
            )
        _render_barra_reconquista(barra_esq, barra_dir, cor_barra)
    elif (
        acelerador_perfil == "consultor"
        and not em_liga
        and not consignavel_erro
    ):
        # Na liga sem dado (ou com erro na Cobranca Consignavel)
        # `faixa_agregada` tambem e None, mas o sistema antigo
        # (conversao do export) nao vale mais — sem barra.
        cor_barra = cor_faixa
        barra_esq = (
            '<div style="font-size:12px; color:var(--mg-text-muted);">'
            '🎯 Conversão (elegíveis)</div>'
            f'<div style="font-size:26px; font-weight:700; '
            f'color:{cor_barra};">{conversao:.1f}%</div>'
        )
        barra_dir = (
            '<div style="font-size:12px; color:var(--mg-text-muted);">'
            'Faixa de prêmio</div>'
            f'<div style="font-size:16px; font-weight:600; '
            f'color:{cor_barra};">{faixa_rotulo}</div>'
        )
        _render_barra_reconquista(barra_esq, barra_dir, cor_barra)
    # else: perfil != consultor -> nenhuma barra (nem antiga, nem nova).

    st.markdown(
        '<div style="display:flex; gap:clamp(10px,1.2vw,20px); align-items:stretch;">'
        + card_efet + card_prom + card_consignavel
        + '</div>',
        unsafe_allow_html=True,
    )

    _render_faixa_acelerador_consultor(dados.get("por_consultor"))

    # Prévia da apuração seguinte (promessas já se acumulando na esteira).
    # Sai com a Carteira Elegível vigente (>= 10/2026): ela lê o export,
    # que deixou de ser importado — a prévia ficaria congelada. A lista
    # de trabalho passa a ser Analíticos › Reconquista › Carteira Elegível.
    if not carteira_elegivel_vigente(mes, ano):
        _render_previa_reconquista(dados.get("prox"))

    st.markdown(
        '<div style="margin-top: 12px; padding: 10px 16px; '
        'background: var(--mg-surface); border: 1px solid var(--mg-border); '
        'border-left: 3px solid var(--mg-primary); '
        'border-radius: var(--mg-radius-md); '
        'font-size: clamp(12px, 0.85vw, 13px); color: var(--mg-text-muted); '
        'line-height: 1.45;">'
        'ℹ️&nbsp; O resultado definitivo, com o percentual alcançado por cada '
        'loja, será divulgado após a virada da maciça.'
        '</div>',
        unsafe_allow_html=True,
    )


# Ordem e rotulos da tabela do acelerador combinado por consultor.
# Iterar o dict preserva a ordem de insercao -> ordem das colunas.
_COLS_ACELERADOR_CONSULTOR = {
    "consultor": "Consultor",
    "efetivadas": "Efetivadas",
    "cobranca_consignavel": "Cobrança Consignável",
    "total_acelerador": "Total Acelerador",
    "faixa_rotulo": "Faixa",
}


def _render_faixa_acelerador_consultor(
    por_consultor: Optional[pd.DataFrame],
) -> None:
    """Faixa do acelerador combinado (Efetivadas + Cobrança Consignável).

    Exibe apenas o ROTULO da faixa atingida por consultor — o valor da
    premiacao em R$ nao aparece no dashboard (decisao de negocio: o
    premio e resolvido fora daqui). Tabela em vez de cards porque a
    lista de consultores e longa.

    No-op quando o loader nao entrega `por_consultor` — e o loader que
    decide escopo (perfil), vigencia (>= 08/2026) e faixas cadastradas;
    a UI so renderiza o que recebe.
    """
    if por_consultor is None or por_consultor.empty:
        return

    cols = [
        c for c in _COLS_ACELERADOR_CONSULTOR
        if c in por_consultor.columns
    ]
    if "consultor" not in cols:
        return

    # Sem reordenar: o loader ja entrega ordenado por total_acelerador
    # (desc) com desempate por consultor. Re-sortar aqui so pela 1a
    # coluna desfaria o desempate (sort_values nao e estavel por padrao).
    df_view = por_consultor[cols].rename(
        columns=_COLS_ACELERADOR_CONSULTOR
    )

    # Respiro entre a fileira de cards e a tabela: a fileira e um
    # <div> flex bruto (sem margin-bottom) e o design system so define
    # margin para `.main h3` — mesmo motivo do spacer da previa.
    st.markdown("<div style='height: 20px;'></div>", unsafe_allow_html=True)
    st.markdown("#### 🏅 Faixa do acelerador por consultor")
    st.caption(
        "Efetivadas + Cobrança Consignável no período de apuração · "
        "exibe a faixa atingida (o valor do prêmio é resolvido fora "
        "do dashboard)."
    )
    exibir_tabela(
        df_view,
        colunas_numero=[
            "Efetivadas", "Cobrança Consignável", "Total Acelerador",
        ],
        paginacao=100,
        key="reconq_acelerador_consultor",
    )


def _render_previa_reconquista(prox: Optional[Dict]) -> None:
    """Bloco-prévia da próxima apuração (mês selecionado como referência).

    Antecipa as promessas que já se acumulam na esteira para a apuração
    seguinte (mes+1). EFETIVADA tende a 0 até a virada da maciça
    (`dt_macica > dt_fim`); por isso o card de Efetivadas só mostra o
    percentual quando há valor consolidado. No-op se não houver clientes
    na esteira (regra "exibir sempre que houver dados").
    """
    if not prox:
        return

    totais = prox.get("totais") or {}
    total = int(totais.get("total", 0))
    if total == 0:
        return

    apur_label = (
        f"{_MESES_RECONQ.get(prox.get('apuracao_mes'), '?')}"
        f"/{prox.get('apuracao_ano')}"
    )
    ref_label = (
        f"{_MESES_RECONQ.get(prox.get('ref_mes'), '?')}/{prox.get('ref_ano')}"
    )

    efet = int(totais.get("efetivadas", 0))
    prom = int(totais.get("promessas", 0))
    sem = int(totais.get("sem_reconquista", 0))
    pct_prom = prom / total * 100
    pct_sem = sem / total * 100
    taxa_potencial = (efet + prom) / total * 100

    # Efetivadas só ganham percentual quando há consolidação; caso
    # contrário sinaliza que ainda depende da virada da maciça.
    if efet > 0:
        pct_efet = efet / total * 100
        efet_valor_style = ''
        efet_sub = f'{pct_efet:.1f}% da base'
    else:
        efet_valor_style = ' style="color: var(--mg-text-subtle);"'
        efet_sub = (
            '<span style="color: var(--mg-text-subtle);">consolida após a virada da maciça'
            '</span>'
        )

    card_total = _card_contexto(
        "📋 Clientes na esteira",
        f"{total:,}",
        f"Fim de relacionamento {ref_label}",
    )

    card_efet = _card_contexto(
        "✅ Efetivadas",
        f"{efet:,}",
        efet_sub,
        valor_style=efet_valor_style,
    )

    card_prom = _card_contexto(
        "⏳ Promessas",
        f"{prom:,}",
        (
            f'{pct_prom:.1f}% da base'
            f'<br><span style="color: var(--mg-text-subtle);">Se efetivadas: '
            f'<strong>{taxa_potencial:.1f}%</strong> da base</span>'
        ),
    )

    card_sem = _card_contexto(
        "🎯 Sem reconquista",
        f"{sem:,}",
        f"{pct_sem:.1f}% · a trabalhar",
    )

    # Respiro vertical ao redor da fileira (top livra o divisor do summary,
    # bottom evita colar na borda) e gap um pouco mais generoso entre cards
    # — mesma cadência de "Onde Agir Agora".
    cards = (
        '<div style="display:flex; gap:clamp(12px,1.4vw,22px); '
        'align-items:stretch; padding:8px 2px 12px;">'
        + card_total + card_efet + card_prom + card_sem
        + '</div>'
    )

    # Respiro entre os cards principais e a prévia (o expander não tem
    # margin-top próprio no design system, senão cola nos cards acima).
    st.markdown(
        "<div style='height: 20px;'></div>", unsafe_allow_html=True
    )

    # Colapsado por padrão (mesmo padrão de "Onde Agir Agora"): o label
    # nomeia a prévia e os quadros só aparecem ao expandir.
    with st.expander(
        f"🔮 Prévia · Apuração de {apur_label} "
        f"— fim de relacionamento em {ref_label}"
    ):
        st.markdown(cards, unsafe_allow_html=True)


# ══════════════════════════════════════════════════════
# Seguro Prestamista CNC (IPV)
# ══════════════════════════════════════════════════════

# Cor e marcador do semaforo do IPV (meta/alerta vem do banco, por
# periodo — ver kpis/prestamista.py).
_COR_SEMAFORO = {
    SEMAFORO_VERDE: "var(--mg-success-text)",
    SEMAFORO_AMARELO: "var(--mg-warning-text)",
    SEMAFORO_VERMELHO: "var(--mg-danger-text)",
}
_ICONE_SEMAFORO = {
    SEMAFORO_VERDE: "🟢",
    SEMAFORO_AMARELO: "🟡",
    SEMAFORO_VERMELHO: "🔴",
}

_ROTULOS_QUEBRA = {
    "regiao": "Região",
    "loja": "Loja",
    "consultor": "Consultor",
    "elegiveis": "Elegíveis",
    "seguros": "Seguros",
    "ipv": "IPV",
    "status": "Status",
}


def _fmt_ipv(ipv: Optional[float]) -> str:
    return "—" if ipv is None or pd.isna(ipv) else f"{ipv * 100:.1f}%"


def _tabela_quebra_prestamista(
    df: pd.DataFrame,
    niveis: List[str],
    meta: Optional[Dict],
    key: str,
    exportar: bool = False,
) -> None:
    quebra = quebra_prestamista(df, niveis)
    if quebra.empty:
        st.info("Sem propostas neste recorte.")
        return
    view = quebra.copy()
    view["status"] = [
        _ICONE_SEMAFORO.get(classificar_ipv(v, meta), "")
        for v in view["ipv"]
    ]
    # Tabela espera percentual em 0-100 (formatter `_JS_PERC`).
    view["ipv"] = [None if pd.isna(v) else v * 100 for v in view["ipv"]]
    view = view[[*niveis, "elegiveis", "seguros", "ipv", "status"]]
    exibir_tabela(
        view.rename(columns=_ROTULOS_QUEBRA),
        colunas_numero=["Elegíveis", "Seguros"],
        colunas_percentual=["IPV"],
        paginacao=100,
        key=key,
    )
    if exportar:
        # CSV com o semaforo em texto (o icone nao serve fora da tela).
        csv = view.copy()
        csv["status"] = [
            (classificar_ipv(v, meta) or "").capitalize() for v in quebra["ipv"]
        ]
        csv["ipv"] = pd.to_numeric(csv["ipv"]).round(2)
        botao_exportar_csv(
            csv.rename(columns=_ROTULOS_QUEBRA),
            f"prestamista_ipv_por_{niveis[-1]}",
            f"exp_{key}",
        )


def render_cards_prestamista(
    dados: Optional[Dict],
    mes: int,
    ano: int,
    perfil: Optional[str],
    du_decorridos: int = 0,
    du_total: int = 0,
) -> None:
    """Bloco do Seguro Prestamista CNC: IPV contra a meta + quebras.

    IPV = seguros ativos / propostas elegiveis do recorte (o loader ja
    aplicou a RLS por perfil). Quebras por perfil em
    `QUEBRAS_POR_PERFIL`. No-op se `dados` for None.
    """
    if not dados:
        return

    periodo = f"{_MESES_RECONQ.get(mes, '?')}/{ano}"
    st.markdown("---")
    st.markdown("### 🛡️ Prestamista CNC")

    status = dados.get("status")
    if status == PRESTAMISTA_ERRO:
        st.error(
            f"Não foi possível carregar o Prestamista CNC de {periodo} — "
            "IPV indisponível."
        )
        return
    if status == PRESTAMISTA_NAO_IMPORTADO:
        st.info(
            f"Arquivo do Prestamista CNC de {periodo} ainda não importado."
        )
        return

    meta = dados.get("meta")
    totais = dados.get("totais") or {}
    eleg = int(totais.get("elegiveis", 0))
    seg = int(totais.get("seguros", 0))
    ipv = totais.get("ipv")

    if meta:
        meta_pct = float(meta["meta_ipv"])
        cap = (
            f"IPV = seguros ativos / propostas elegíveis · {periodo} · "
            f"meta {meta_pct * 100:.0f}% (amarelo a partir de "
            f"{float(meta['faixa_alerta']) * 100:.0f}%)"
        )
        if meta.get("is_fallback"):
            cap += " · meta herdada do período anterior"
        st.caption(cap)
    else:
        st.caption(
            f"IPV = seguros ativos / propostas elegíveis · {periodo}"
        )
        if dados.get("meta_erro"):
            st.warning("Falha ao carregar a meta — IPV exibido sem semáforo.")
        else:
            st.warning("Sem meta cadastrada para o período — IPV sem semáforo.")

    if eleg == 0 and seg == 0 and not totais.get("propostas"):
        st.info("Sem propostas de Prestamista CNC no seu escopo.")
        return

    cor = _COR_SEMAFORO.get(classificar_ipv(ipv, meta), "var(--mg-text)")
    card_ipv = _card_contexto(
        "🛡️ IPV",
        _fmt_ipv(ipv),
        f"{seg:,} seguros de {eleg:,} elegíveis",
        valor_style=f' style="color: {cor};"',
    )
    card_seg = _card_contexto(
        "✅ Seguros ativos",
        f"{seg:,}",
        f'<span style="color: var(--mg-text-subtle);">de {eleg:,} elegíveis</span>',
    )
    du_txt = (
        f'<span style="color: var(--mg-text-subtle);">{du_decorridos} de '
        f"{du_total} DU</span>"
    )
    if meta and ipv is not None:
        # Distancia em pontos percentuais; meta batida = 0 p.p.
        faltam_pp = max(float(meta["meta_ipv"]) - ipv, 0.0) * 100
        card_falta = _card_contexto(
            "🎯 Faltam para a meta", f"{faltam_pp:.1f} p.p.", du_txt
        )
    else:
        card_falta = _card_contexto("🎯 Faltam para a meta", "—", du_txt)

    st.markdown(
        '<div style="display:flex; flex-wrap:wrap; '
        'gap:clamp(10px,1.2vw,20px); align-items:stretch;">'
        + card_ipv + card_seg + card_falta
        + "</div>",
        unsafe_allow_html=True,
    )

    if QUEBRAS_POR_PERFIL.get(perfil or ""):
        st.markdown(
            "<div style='height: 20px;'></div>", unsafe_allow_html=True
        )
        render_quebras_prestamista(
            dados.get("propostas"), meta, perfil, key_prefix="prestamista"
        )


def render_quebras_prestamista(
    propostas: Optional[pd.DataFrame],
    meta: Optional[Dict],
    perfil: Optional[str],
    key_prefix: str,
    exportar: bool = False,
) -> None:
    """Abas de IPV por nivel conforme o perfil (`QUEBRAS_POR_PERFIL`).

    Compartilhada pelo card do Dashboard e pela sub-aba Prestamista dos
    Analiticos (``key_prefix`` distingue as chaves das tabelas).
    ``exportar`` poe o botao de CSV abaixo de cada tabela (Analiticos).
    No-op para perfil sem quebra (consultor, desconhecido).
    """
    quebras = QUEBRAS_POR_PERFIL.get(perfil or "", [])
    if not quebras:
        return
    abas = st.tabs([titulo for titulo, _ in quebras])
    for aba, (_, niveis) in zip(abas, quebras):
        with aba:
            _tabela_quebra_prestamista(
                propostas,
                niveis,
                meta,
                key=f"{key_prefix}_{'_'.join(niveis)}",
                exportar=exportar,
            )


def render_kpis_reforma(
    kpis: Dict,
    kpis_analise: Dict,
    kpis_cancel: Dict,
    medias: Dict,
    metas_produto: Optional[List[Dict]] = None,
    kpis_qtd: Optional[List[Dict]] = None,
    daily_pago: Optional[Sequence[float]] = None,
    medias_organizacao: Optional[Dict[str, float]] = None,
    perfil: Optional[str] = None,
    reconquista: Optional[Dict] = None,
    mes: Optional[int] = None,
    ano: Optional[int] = None,
    prestamista: Optional[Dict] = None,
    on_abrir_mc: Optional[Callable[[], None]] = None,
) -> None:
    """
    Renderiza o novo bloco de KPIs reformulado.

    ``on_abrir_mc``: repassado a ``render_kpis_contexto`` (botao
    "Margem Complementar" na fileira de drill-down).

    Ordem:
    1. 3 KPIs principais (dominantes)
    2. KPIs de contexto
    3. Cards por produto MIX
    4. Cards Aceleradores (qtd)
    5. Prestamista CNC (IPV)
    6. Cards Reconquista (resumo da maciça ativa)
    7. Ritmo + Projeção
    """
    # 1. KPIs Principais
    render_kpis_principais(
        kpis, kpis_analise, kpis_cancel, daily_pago,
        metas_produto=metas_produto,
    )

    # Espaçamento
    st.markdown("<div style='height: 20px;'></div>", unsafe_allow_html=True)

    # 2. KPIs de Contexto
    render_kpis_contexto(
        kpis, kpis_analise, kpis_cancel, medias, perfil=perfil,
        on_abrir_mc=on_abrir_mc,
    )

    # 3. Cards por produto MIX
    render_cards_produto_mix(
        metas_produto,
        medias_organizacao=medias_organizacao,
        perfil=perfil,
    )

    # 4. Cards Aceleradores (por quantidade)
    render_cards_aceleradores(kpis_qtd, perfil=perfil or "")

    # 5. Prestamista CNC (IPV)
    if prestamista is not None and mes is not None and ano is not None:
        render_cards_prestamista(
            prestamista, mes, ano, perfil,
            du_decorridos=int(kpis.get("du_decorridos", 0) or 0),
            du_total=int(kpis.get("du_total", 0) or 0),
        )

    # 6. Cards Reconquista
    if reconquista is not None and mes is not None and ano is not None:
        render_cards_reconquista(reconquista, mes, ano)

    # 7. Média e Projeção
    render_bloco_media_projecao(kpis, metas_produto)
