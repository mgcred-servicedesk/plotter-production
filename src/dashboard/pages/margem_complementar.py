"""Pagina "Acompanhamento MC": a Margem Complementar da temporada inteira.

Visao ampla da Margem Complementar (MC), independente do mes selecionado
na sidebar: a temporada sai de um seletor proprio (padrao = a vigente
pela data de HOJE; fora de temporada, mai-set, a ultima, ja fechada).
Regras de dominio em ``kpis/margem_complementar.py`` e em
docs/agents/business-rules.md § "Margem Complementar (temporada)".

Entradas (soft-rerun via ``st.session_state``, nunca ``<a href>``, que
recria a sessao e desloga):

- resumo compacto no fim da aba Em Analise
  (``render_resumo_margem_complementar``), visivel a todos os perfis;
- botao "Margem Complementar" na fileira de drill-down dos cards
  (``ui/kpi_cards_reforma.py``), via o callback ``abrir_acompanhamento_mc``
  que ``app.py`` repassa so quando ha MC no escopo.

Permissao: chave ``mc_acompanhamento`` de ``permissions.MATRIZ`` (os cinco
perfis). O roteamento e fail-closed (``acompanhamento_mc_solicitado``):
flag de pagina sem permissao e descartada. Cada perfil ve o proprio
recorte — ``aplicar_rls`` + filtros da sidebar (``_recortar_escopo_mc``)
e, por cima, os filtros da pagina (Regiao, Loja, Consultor).

Erros: falha de I/O ou dado inconsistente (``ValueError`` do modulo de
KPI, ex.: status LIQUIDADA) viram ``st.error`` no lugar dos numeros —
tudo e calculado ANTES de renderizar, nunca numeros parciais.

Privacidade da duplicidade: a pagina diz que o cliente tem outra
digitacao de MC, nunca de quem. ``CHAVE_CLIENTE``/``ID``/``CONTRATO_ID``
nao aparecem e a lista de propostas nunca e agrupada por cliente.

Tom nao afirmativo (08/12/2026): o casamento e pelo NOME do cliente (sem
CPF/beneficio na base), entao homonimos e multi-beneficio geram falso
positivo. Os textos falam em "possivel duplicidade"/"possivel disputa" —
sinal para conferencia, nunca afirmacao. A posicao na fila deixou de ser
exibida (era aproximada e lia como verdade).
"""

import logging
from datetime import date
from typing import Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

from src.dashboard.components.divisor import divisor
from src.dashboard.components.tables import botao_exportar_csv, exibir_tabela
from src.dashboard.formatters import (
    formatar_decimal,
    formatar_moeda,
    formatar_moeda_compacta,
    formatar_numero,
)
from src.dashboard.kpis.margem_complementar import (
    COL_DISPUTA,
    COL_DUPLICIDADE,
    COL_STATUS_FINAL,
    COLS_QUEBRA_DUPLICIDADE,
    NAO_IDENTIFICADO,
    STATUS_ABERTO,
    STATUS_CANCELADO,
    STATUS_PAGO,
    aplicar_fechamento_temporada,
    comparativo_temporadas,
    funil_por_safra,
    lista_propostas_temporada,
    prever_pagamentos,
    quebra_duplicidade,
    quebra_temporada,
    rotulo_temporada,
    temporada_do_periodo,
    temporada_fechada,
    totais_duplicidade,
    totais_funil,
)
from src.dashboard.loaders import carregar_margem_complementar_temporada
from src.dashboard.permissions import pode_ver
from src.dashboard.rls import _obter_perfil_efetivo, aplicar_rls
from src.dashboard.ui.sidebar import aplicar_filtros_ui
from src.shared.texto import normalizar_nome

logger = logging.getLogger(__name__)

# ── Estado e permissao (este modulo e o dono) ────────────────────────
_CHAVE_PAGINA = "mc_acompanhamento_aberto"
PERMISSAO_MC = "mc_acompanhamento"

# Widgets da pagina (chaves proprias, nao `nav_*`: sao filtros).
_KEY_TEMPORADA = "mc_temporada"
_KEY_REGIAO = "mc_filtro_regiao"
_KEY_LOJA = "mc_filtro_loja"
_KEY_CONSULTOR = "mc_filtro_consultor"
_KEY_SO_DUP = "mc_so_duplicidade"
_TODAS = "Todas"
_TODOS = "Todos"

# ── Textos ───────────────────────────────────────────────────────────
_LEGENDA_PAGINA = (
    "Margem Complementar aguarda o aumento de rendimento na maciça "
    "jan→fev; esta visão cobre a temporada inteira (01/10 a 30/04), sem "
    "a janela de 30 dias do pipeline e sem depender do mês selecionado. "
    "Seguro Prestamista fora."
)
_LEGENDA_PREVISAO_MC = (
    "Base: conversão por safra da temporada anterior (organização), "
    "aplicada aos digitados do seu escopo; faixa = variação entre "
    "safras. Estimativa, não meta."
)
_LEGENDA_COMPARATIVO_MC = (
    "O status da temporada anterior na mesma data não é reconstruível; "
    "compara-se digitação até a data e conversão final."
)
_MSG_DADO_INCONSISTENTE_MC = (
    "Status inesperado na Margem Complementar — dado inconsistente, "
    "contate o admin. Os números não foram exibidos para não contar "
    "errado."
)
_ROTULO_SUPERVISOR = " (Supervisor)"
_ROTULO_BOTAO_ABRIR = "Abrir acompanhamento da Margem Complementar"
# Casamento pelo nome (sem CPF): o que a pagina mostra e indicio, nao fato.
_RESSALVA_DUP = (
    "Casamento pelo nome do cliente: homônimos ou mais de um benefício "
    "podem explicar. Sinal para conferência, não confirmação."
)

# Metricas do funil -> cabecalho da tabela (mesma ordem de exibicao).
_COLUNAS_FUNIL_MC = {
    "digitados_qtd": "Digitados",
    "digitados_valor": "Digitados R$",
    "pagos_qtd": "Pagos",
    "pagos_valor": "Pagos R$",
    "cancelados_liq_qtd": "Canc. líquidos",
    "cancelados_liq_valor": "Canc. líquidos R$",
    "cancelados_redig_qtd": "Redigitados",
    "cancelados_fechamento_qtd": "Canc. no fechamento",
    "abertos_qtd": "Abertos",
    "abertos_valor": "Abertos R$",
    "conversao_qtd": "Conversão %",
    "conversao_valor": "Conversão R$ %",
}
# Duplicidade nas quebras por loja/consultor (`quebra_duplicidade`).
_COLUNAS_DUP_MC = {
    "propostas_dup_qtd": "Possível duplicidade",
    "abertas_disputa_qtd": "Possível disputa",
}
_QTD_FUNIL_MC = [
    "Digitados", "Pagos", "Canc. líquidos", "Redigitados",
    "Canc. no fechamento", "Abertos", *_COLUNAS_DUP_MC.values(),
]
_MOEDA_FUNIL_MC = [
    "Digitados R$", "Pagos R$", "Canc. líquidos R$", "Abertos R$",
]
_PERC_FUNIL_MC = ["Conversão %", "Conversão R$ %"]

# Lista de propostas: coluna do KPI -> cabecalho exibido.
# Sem coluna de posicao na fila (decisao 08/12/2026): a ordem e
# aproximada (sem hora, casamento por nome) e lia como afirmacao.
_COL_ALERTA_DUP = "⚠ Possível duplicidade"
_COLUNAS_LISTA = {
    "DATA_CADASTRO": "Data",
    "NUM_PROPOSTA": "Nº proposta",
    "LOJA": "Loja",
    "CONSULTOR": "Consultor",
    "VALOR": "Valor",
    COL_STATUS_FINAL: "Status",
    COL_DUPLICIDADE: _COL_ALERTA_DUP,
}
_ROTULO_STATUS = {
    STATUS_PAGO: "Pago",
    STATUS_CANCELADO: "Cancelado",
    STATUS_ABERTO: "Aberto",
}


# ══════════════════════════════════════════════════════
# Navegacao (estado da pagina)
# ══════════════════════════════════════════════════════

def abrir_acompanhamento_mc() -> None:
    """Marca a pagina como aberta; quem chama faz o ``st.rerun()``.

    Soft-rerun: nunca ``<a href>`` (recria a sessao e desloga).
    """
    st.session_state[_CHAVE_PAGINA] = True


def _fechar_acompanhamento_mc() -> None:
    st.session_state.pop(_CHAVE_PAGINA, None)


def acompanhamento_mc_solicitado(perfil: Optional[str]) -> bool:
    """A pagina foi pedida E o perfil pode ve-la? (fail-closed).

    Flag presente para perfil sem ``mc_acompanhamento`` (ou sem perfil)
    e descartada, para nao deixar estado pendurado.
    """
    if not st.session_state.get(_CHAVE_PAGINA):
        return False
    if not pode_ver(PERMISSAO_MC, perfil):
        _fechar_acompanhamento_mc()
        return False
    return True


def _perfil_atual() -> Optional[str]:
    return (_obter_perfil_efetivo() or {}).get("perfil")


# ══════════════════════════════════════════════════════
# Temporada, carga e recorte
# ══════════════════════════════════════════════════════

def temporada_padrao(hoje: date) -> int:
    """Temporada vigente em ``hoje``; fora dela (mai-set), a ultima.

    Fora de temporada a ultima e a do proprio ano (fechada em 30/04):
    06/2026 -> 2026 (Temporada 2025/26).
    """
    ano = temporada_do_periodo(hoje.month, hoje.year)
    return ano if ano is not None else hoje.year


def _recortar_escopo_mc(df: pd.DataFrame) -> pd.DataFrame:
    """RLS do perfil e, depois, os filtros granulares da sidebar.

    Mesma cadeia do ``df_analise_f`` do ``app.py`` (os filtros locais da
    aba Em Analise — loja/regiao/status do pipeline — nao se aplicam).
    """
    df = aplicar_rls(df)
    if (
        st.session_state.get("ui_filtro_lojas")
        or st.session_state.get("ui_filtro_consultor")
    ):
        df = aplicar_filtros_ui(df)
    return df


def _carregar_anterior(
    ano_macica: int, hoje: date
) -> Tuple[Optional[pd.DataFrame], bool]:
    """Temporada Y-1 GLOBAL (sem recorte) e se a carga falhou.

    So existe base (conversao final) se a anterior ja fechou; antes
    disso devolve ``(None, False)``. Falha de carga nao derruba a
    temporada selecionada — as secoes dependentes avisam com st.error.
    """
    ano_ant = ano_macica - 1
    if not temporada_fechada(ano_ant, hoje):
        return None, False
    try:
        return carregar_margem_complementar_temporada(ano_ant), False
    except Exception:
        logger.exception(
            "Falha ao carregar a MC da %s", rotulo_temporada(ano_ant)
        )
        return None, True


def ha_margem_complementar_no_escopo(hoje: Optional[date] = None) -> bool:
    """Ha MC na temporada padrao no escopo do usuario?

    Gate do botao da fileira de drill-down. Falha de carga devolve
    ``True`` (registrada no log): o botao aparece e a pagina mostra o
    erro em vez de a entrada sumir calada.
    """
    ano = temporada_padrao(hoje or date.today())
    try:
        df = carregar_margem_complementar_temporada(ano)
    except Exception:
        logger.exception(
            "Falha ao carregar a MC da %s", rotulo_temporada(ano)
        )
        return True
    return not _recortar_escopo_mc(df).empty


# ══════════════════════════════════════════════════════
# Calculo (tudo antes de renderizar)
# ══════════════════════════════════════════════════════

def _calcular_nucleo(
    df_escopo: pd.DataFrame,
    df_ant_bruto: Optional[pd.DataFrame],
    ano_macica: int,
    hoje: date,
) -> Dict:
    """Totais, duplicidade e previsao — o que o resumo da aba usa.

    ``df_ant_bruto``: temporada Y-1 GLOBAL (sem recorte) ou None; so
    serve de base da previsao (so agregados saem dela).
    """
    fechada = temporada_fechada(ano_macica, hoje)
    df_final = aplicar_fechamento_temporada(df_escopo, ano_macica, hoje)
    dados: Dict = {
        "fechada": fechada,
        "df_final": df_final,
        "totais": totais_funil(df_final),
        "duplicidade": totais_duplicidade(df_final, fechada),
        "previsao": None,
    }
    if df_ant_bruto is not None and not fechada:
        df_ant_org = aplicar_fechamento_temporada(
            df_ant_bruto, ano_macica - 1, hoje
        )
        dados["previsao"] = prever_pagamentos(
            df_final, df_ant_org, ano_macica, hoje
        )
    return dados


def _quebra_com_duplicidade(
    df_final: pd.DataFrame, niveis: List[str], fechada: bool
) -> pd.DataFrame:
    """`quebra_temporada` + `quebra_duplicidade` pelos mesmos niveis.

    Os dois agrupam o MESMO frame: grupo sem par na duplicidade (ou
    disputa nula com a temporada aberta) e frame incoerente -> ValueError.
    """
    quebra = quebra_temporada(df_final, niveis)
    dup = quebra_duplicidade(df_final, niveis, fechada)
    out = quebra.merge(dup, on=niveis, how="left", validate="one_to_one")
    faltando = out["propostas_dup_qtd"].isna()
    if not fechada:
        faltando = faltando | out["abertas_disputa_qtd"].isna()
    if faltando.any():
        raise ValueError(
            f"quebra por {niveis}: {int(faltando.sum())} grupo(s) sem "
            "duplicidade calculada — quebras incoerentes."
        )
    return out


def _calcular_pagina(
    df_escopo: pd.DataFrame,
    df_ant_bruto: Optional[pd.DataFrame],
    df_ant_escopo: Optional[pd.DataFrame],
    ano_macica: int,
    hoje: date,
) -> Dict:
    """Todos os numeros da pagina, ANTES de qualquer render.

    Um ``ValueError`` em qualquer etapa impede a pagina inteira — nunca
    numeros parciais na tela. ``df_ant_escopo`` = anterior com o MESMO
    recorte da selecionada (comparativo); ``df_ant_bruto`` = anterior
    global (base da previsao).
    """
    dados = _calcular_nucleo(df_escopo, df_ant_bruto, ano_macica, hoje)
    df_final = dados["df_final"]
    fechada = dados["fechada"]
    dados.update(
        funil=funil_por_safra(df_final),
        por_loja=_quebra_com_duplicidade(df_final, ["LOJA"], fechada),
        por_consultor=_quebra_com_duplicidade(
            df_final, ["LOJA", "CONSULTOR"], fechada
        ),
        propostas=lista_propostas_temporada(df_final, fechada),
        propostas_dup=lista_propostas_temporada(
            df_final, fechada, somente_duplicidade=True
        ),
        comparativo=None,
    )
    if df_ant_escopo is not None and not df_ant_escopo.empty:
        dados["comparativo"] = comparativo_temporadas(
            df_final,
            aplicar_fechamento_temporada(
                df_ant_escopo, ano_macica - 1, hoje
            ),
            ano_macica,
            hoje,
        )
    return dados


# ══════════════════════════════════════════════════════
# Formatacao
# ══════════════════════════════════════════════════════

def _pct_mc(fracao: Optional[float]) -> str:
    """Fracao (0.338) -> "33,8%"; sem base (None/NaN) -> travessao."""
    if fracao is None or pd.isna(fracao):
        return "—"
    return f"{formatar_decimal(fracao * 100, 1)}%"


def _moeda_md(valor: float) -> str:
    """Moeda para markdown: ``$`` vira entidade (dois viram LaTeX)."""
    return formatar_moeda(valor).replace("$", "&#36;")


def _faixa_qtd(minimo: float, maximo: float) -> str:
    return f"{formatar_numero(round(minimo))}–{formatar_numero(round(maximo))}"


def _faixa_moeda(minimo: float, maximo: float) -> str:
    return (
        f"{formatar_moeda_compacta(minimo)}–"
        f"{formatar_moeda_compacta(maximo)}"
    )


def _rotulo_vazio(valor: str) -> str:
    """O loader grava nulo como "" — exibe como os demais nulos."""
    return NAO_IDENTIFICADO if valor == "" else valor


# ══════════════════════════════════════════════════════
# Resumo compacto (fim da aba Em Analise)
# ══════════════════════════════════════════════════════

def render_resumo_margem_complementar(hoje: Optional[date] = None) -> None:
    """Resumo da temporada padrao + botao que abre a pagina.

    Temporada pela data de HOJE (nunca o mes selecionado): a vigente ou,
    fora de temporada, a ultima (fechada). Aparece so se houver MC dela
    no escopo (RLS + filtros da sidebar). ``hoje`` so para teste.
    """
    hoje = hoje or date.today()
    ano = temporada_padrao(hoje)
    rotulo = rotulo_temporada(ano)
    pode_abrir = pode_ver(PERMISSAO_MC, _perfil_atual())

    try:
        df_bruto = carregar_margem_complementar_temporada(ano)
    except Exception:
        logger.exception("Falha ao carregar a MC da %s", rotulo)
        _cabecalho_resumo(rotulo)
        st.error(
            f"Não foi possível carregar a Margem Complementar da "
            f"{rotulo}. Recarregue a página; se persistir, contate o "
            "admin."
        )
        return

    df_escopo = _recortar_escopo_mc(df_bruto)
    if df_escopo.empty:
        return

    df_ant_bruto, erro_anterior = _carregar_anterior(ano, hoje)
    try:
        dados = _calcular_nucleo(df_escopo, df_ant_bruto, ano, hoje)
    except ValueError as exc:
        logger.exception("Margem Complementar inconsistente (%s)", rotulo)
        _cabecalho_resumo(rotulo)
        st.error(_MSG_DADO_INCONSISTENTE_MC)
        st.caption(f"Detalhe técnico: {exc}")
        _botao_abrir(pode_abrir, "mc_abrir_resumo")
        return

    _cabecalho_resumo(rotulo)
    tot = dados["totais"]
    dup = dados["duplicidade"]
    c1, c2, c3, c4 = st.columns(4)
    if dados["fechada"]:
        with c1:
            st.metric("Pagos", formatar_numero(tot["pagos_qtd"]))
            st.caption(_moeda_md(tot["pagos_valor"]))
        with c2:
            st.metric(
                "Conversão final",
                _pct_mc(tot["conversao_qtd"]),
                help="Pagos ÷ digitados, por proposta.",
            )
            st.caption(
                f"{formatar_numero(tot['cancelados_fechamento_qtd'])} "
                "cancelados no fechamento"
            )
    else:
        with c1:
            st.metric(
                "Abertos aguardando", formatar_numero(tot["abertos_qtd"])
            )
            st.caption(_moeda_md(tot["abertos_valor"]))
        with c2:
            prev = dados["previsao"]
            if erro_anterior:
                st.metric("Pagamentos esperados", "—")
                st.caption("Temporada anterior indisponível")
            elif prev is None:
                st.metric("Pagamentos esperados", "—")
                st.caption("Sem base histórica suficiente")
            else:
                st.metric(
                    "Pagamentos esperados",
                    _faixa_qtd(prev["final_qtd_min"], prev["final_qtd_max"]),
                    help="Pagos até hoje + o que ainda deve pagar (faixa).",
                )
                st.caption(
                    _faixa_moeda(
                        prev["final_valor_min"], prev["final_valor_max"]
                    ).replace("$", "&#36;")
                )
    with c3:
        st.metric(
            "Possível duplicidade",
            f"{formatar_numero(dup['clientes_dup'])} clientes",
            help=(
                "Cliente que também aparece com MC digitada por outro "
                "consultor ou loja. " + _RESSALVA_DUP
            ),
        )
        st.caption(f"{formatar_numero(dup['propostas_dup'])} propostas")
    with c4:
        if dados["fechada"]:
            st.metric("Possível disputa", "—")
            st.caption("Temporada encerrada")
        else:
            st.metric(
                "Possível disputa",
                f"{formatar_numero(dup['abertas_disputa'])} abertas",
                help=(
                    "Propostas abertas de clientes que também aparecem com "
                    "proposta viva em outro consultor ou loja. "
                    + _RESSALVA_DUP
                ),
            )
            st.caption(
                f"de {formatar_numero(dup['clientes_disputa'])} clientes"
            )
    _botao_abrir(pode_abrir, "mc_abrir_resumo")


def _cabecalho_resumo(rotulo: str) -> None:
    divisor(
        label=f"Margem Complementar · {rotulo}",
        icon="hourglass_top",
        color="blue",
    )
    st.caption(
        "Temporada inteira (01/10 a 30/04), sem a janela de 30 dias do "
        "pipeline e sem os filtros desta aba. Detalhes, previsão, funil "
        "e propostas na página de acompanhamento."
    )


def _botao_abrir(pode_abrir: bool, key: str) -> None:
    if not pode_abrir:
        return
    if st.button(
        _ROTULO_BOTAO_ABRIR,
        key=key,
        icon=":material/open_in_new:",
        width="stretch",
    ):
        abrir_acompanhamento_mc()
        st.rerun()


# ══════════════════════════════════════════════════════
# Pagina dedicada
# ══════════════════════════════════════════════════════

def _opcoes_temporada(padrao: int) -> Tuple[List[int], bool]:
    """Padrao e a anterior sempre; a de 2 anos antes so se tiver dado.

    Nao vai mais longe (nao carrega temporada sem necessidade). A sonda
    usa o loader cacheado (24h para temporada fechada) e o mesmo recorte
    da pagina (RLS + sidebar). Devolve ``(opcoes, falhou_sonda)``.
    """
    opcoes = [padrao, padrao - 1]
    try:
        df = carregar_margem_complementar_temporada(padrao - 2)
    except Exception:
        logger.exception(
            "Falha ao carregar a MC da %s", rotulo_temporada(padrao - 2)
        )
        return opcoes, True
    if not _recortar_escopo_mc(df).empty:
        opcoes.append(padrao - 2)
    return opcoes, False


def _rotulo_opcao(ano: int, hoje: date) -> str:
    situacao = "encerrada" if temporada_fechada(ano, hoje) else "em curso"
    return f"{rotulo_temporada(ano)} · {situacao}"


def _selectbox_filtro(
    rotulo: str, valores: pd.Series, key: str, todos: str
) -> str:
    """Filtro em cascata; valor guardado fora das opcoes volta a "todos"."""
    opcoes = [todos, *sorted(valores.astype(str).unique().tolist())]
    if st.session_state.get(key) not in opcoes:
        st.session_state.pop(key, None)
    return st.selectbox(
        rotulo,
        opcoes,
        key=key,
        format_func=lambda v: v if v == todos else _rotulo_vazio(v),
    )


def _render_filtros_pagina(df: pd.DataFrame) -> Dict[str, str]:
    """Regiao -> Loja -> Consultor, opcoes do frame ja recortado.

    Filtro com um valor so nao aparece (nada a escolher) e vale "todos".
    """
    filtros = {"REGIAO": _TODAS, "LOJA": _TODAS, "CONSULTOR": _TODOS}
    col1, col2, col3 = st.columns(3)
    with col1:
        if "REGIAO" in df.columns and df["REGIAO"].nunique() > 1:
            filtros["REGIAO"] = _selectbox_filtro(
                "Região", df["REGIAO"], _KEY_REGIAO, _TODAS
            )
    df = _aplicar_filtros_pagina(df, filtros)
    with col2:
        if df["LOJA"].nunique() > 1:
            filtros["LOJA"] = _selectbox_filtro(
                "Loja", df["LOJA"], _KEY_LOJA, _TODAS
            )
    df = _aplicar_filtros_pagina(df, filtros)
    with col3:
        if df["CONSULTOR"].nunique() > 1:
            filtros["CONSULTOR"] = _selectbox_filtro(
                "Consultor", df["CONSULTOR"], _KEY_CONSULTOR, _TODOS
            )
    return filtros


def _aplicar_filtros_pagina(
    df: Optional[pd.DataFrame], filtros: Dict[str, str]
) -> Optional[pd.DataFrame]:
    if df is None:
        return None
    for col, valor in filtros.items():
        if valor in (_TODAS, _TODOS) or col not in df.columns:
            continue
        df = df[df[col].astype(str) == valor]
    return df


def render_pagina_margem_complementar(
    df_sup: Optional[pd.DataFrame],
    hoje: Optional[date] = None,
) -> None:
    """Pagina "Acompanhamento MC" (o chamador encerra o render depois).

    ``df_sup``: lista GLOBAL de supervisores, so para marcar a producao
    em nome de supervisor nas quebras (nunca exibida). ``hoje`` e a data
    de OBSERVACAO (fechamento, corte do comparativo e da previsao) — so
    parametro para teste; default ``date.today()``.
    """
    hoje = hoje or date.today()
    if st.button("← Voltar ao Dashboard", key="mc_voltar"):
        _fechar_acompanhamento_mc()
        st.rerun()

    divisor(
        label="Acompanhamento da Margem Complementar",
        icon="hourglass_top",
        color="blue",
    )
    st.caption(_LEGENDA_PAGINA)

    padrao = temporada_padrao(hoje)
    opcoes, falhou_sonda = _opcoes_temporada(padrao)
    ano = st.pills(
        "Temporada",
        options=opcoes,
        default=padrao,
        required=True,
        format_func=lambda y: _rotulo_opcao(y, hoje),
        key=_KEY_TEMPORADA,
    )
    if falhou_sonda:
        st.caption(
            f"Não foi possível verificar a {rotulo_temporada(padrao - 2)} "
            "— recarregue para tentar de novo."
        )
    rotulo = rotulo_temporada(ano)

    try:
        df_bruto = carregar_margem_complementar_temporada(ano)
    except Exception:
        logger.exception("Falha ao carregar a MC da %s", rotulo)
        st.error(
            f"Não foi possível carregar a Margem Complementar da "
            f"{rotulo}. Recarregue a página; se persistir, contate o "
            "admin."
        )
        return

    df_sidebar = _recortar_escopo_mc(df_bruto)
    if df_sidebar.empty:
        st.info(f"Sem Margem Complementar na {rotulo} no seu escopo.")
        return

    filtros = _render_filtros_pagina(df_sidebar)
    df_escopo = _aplicar_filtros_pagina(df_sidebar, filtros)

    df_ant_bruto, erro_anterior = _carregar_anterior(ano, hoje)
    df_ant_escopo = (
        _aplicar_filtros_pagina(_recortar_escopo_mc(df_ant_bruto), filtros)
        if df_ant_bruto is not None
        else None
    )

    try:
        dados = _calcular_pagina(
            df_escopo, df_ant_bruto, df_ant_escopo, ano, hoje
        )
    except ValueError as exc:
        logger.exception("Margem Complementar inconsistente (%s)", rotulo)
        st.error(_MSG_DADO_INCONSISTENTE_MC)
        st.caption(f"Detalhe técnico: {exc}")
        return

    aba_geral, aba_funil, aba_quebras, aba_propostas = st.tabs(
        ["Visão geral", "Funil por safra", "Por loja / consultor", "Propostas"]
    )
    with aba_geral:
        _render_visao_geral(dados, ano, erro_anterior)
    with aba_funil:
        _render_funil_mc(dados["funil"], dados["totais"], dados["fechada"])
    with aba_quebras:
        _render_quebras_mc(dados, df_sup)
    with aba_propostas:
        _render_propostas_mc(dados)


def _render_visao_geral(dados: Dict, ano: int, erro_anterior: bool) -> None:
    _render_cards_mc(dados["totais"], dados["fechada"], ano)

    divisor(
        label="Possível duplicidade entre consultores/lojas",
        icon="group",
        color="gray",
    )
    _render_cards_duplicidade(dados["duplicidade"], dados["fechada"])

    if not dados["fechada"]:
        divisor(
            label="Previsão de pagamentos",
            icon="event_upcoming",
            color="gray",
        )
        if erro_anterior:
            st.error(
                "Não foi possível carregar a temporada anterior — "
                "previsão indisponível. Recarregue a página."
            )
        else:
            _render_previsao_mc(dados["previsao"])

    rotulo_ant = rotulo_temporada(ano - 1)
    divisor(
        label=f"Comparativo com a {rotulo_ant}",
        icon="compare_arrows",
        color="gray",
    )
    if erro_anterior:
        st.error(
            "Não foi possível carregar a temporada anterior — "
            "comparativo indisponível. Recarregue a página."
        )
    elif dados["comparativo"] is None:
        st.caption(
            f"Sem Margem Complementar na {rotulo_ant} no seu escopo — "
            "comparativo omitido."
        )
    else:
        _render_comparativo_mc(dados["comparativo"], ano)


def _render_cards_mc(tot: Dict, fechada: bool, ano_macica: int) -> None:
    """Digitados, abertos, cancelados liquidos, pagos e conversao."""
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        st.metric("Digitados", formatar_numero(tot["digitados_qtd"]))
        st.caption(_moeda_md(tot["digitados_valor"]))
    with c2:
        st.metric(
            "Abertos aguardando", formatar_numero(tot["abertos_qtd"])
        )
        st.caption(_moeda_md(tot["abertos_valor"]))
    with c3:
        st.metric(
            "Cancelados líquidos",
            formatar_numero(tot["cancelados_liq_qtd"]),
            help=(
                "Cancelado com outra proposta MC posterior do mesmo "
                "cliente na mesma temporada não conta como líquido."
            ),
        )
        st.caption(
            f"{_moeda_md(tot['cancelados_liq_valor'])} · "
            f"{formatar_numero(tot['cancelados_redig_qtd'])} redigitados "
            "fora da conta"
        )
    with c4:
        st.metric("Pagos", formatar_numero(tot["pagos_qtd"]))
        st.caption(_moeda_md(tot["pagos_valor"]))
    with c5:
        st.metric(
            "Conversão",
            _pct_mc(tot["conversao_qtd"]),
            help="Pagos ÷ digitados, por proposta.",
        )
        st.caption(f"Em R&#36;: {_pct_mc(tot['conversao_valor'])}")

    if fechada:
        st.caption(
            f"Temporada encerrada em 30/04/{ano_macica}: "
            f"{formatar_numero(tot['cancelados_fechamento_qtd'])} "
            "cancelados no fechamento (abertos sem pagamento contam como "
            "cancelados)."
        )


def _render_cards_duplicidade(dup: Dict, fechada: bool) -> None:
    """Possivel duplicidade e, com a temporada aberta, possivel disputa."""
    c1, c2 = st.columns(2)
    with c1:
        st.metric(
            "Clientes com possível duplicidade",
            formatar_numero(dup["clientes_dup"]),
            help=(
                "Clientes que aparecem com MC digitada por 2 ou mais "
                "consultores ou lojas na temporada, em qualquer situação. "
                + _RESSALVA_DUP
            ),
        )
        st.caption(
            f"{formatar_numero(dup['propostas_dup'])} propostas · "
            f"{_moeda_md(dup['valor_propostas_dup'])}"
        )
    with c2:
        if fechada:
            st.metric("Possível disputa", "—")
            st.caption("Temporada encerrada.")
        else:
            st.metric(
                "Possível disputa",
                f"{formatar_numero(dup['abertas_disputa'])} propostas abertas",
                help=(
                    "Propostas abertas de clientes que também aparecem com "
                    "proposta viva em outro consultor ou loja — podem estar "
                    "concorrendo pela mesma margem. " + _RESSALVA_DUP
                ),
            )
            st.caption(
                f"de {formatar_numero(dup['clientes_disputa'])} clientes · "
                f"{_moeda_md(dup['valor_abertas_disputa'])}"
            )


def _render_previsao_mc(prev: Optional[Dict]) -> None:
    """Faixa min–max (nunca o central sozinho) e distribuicao por mes."""
    if prev is None:
        st.info("Sem base histórica suficiente para previsão.")
        return

    c1, c2 = st.columns(2)
    with c1:
        st.metric(
            "Pagamentos esperados na temporada",
            _faixa_qtd(prev["final_qtd_min"], prev["final_qtd_max"]),
            help="Pagos até hoje + o que ainda deve pagar (faixa).",
        )
        st.caption(
            f"Já pagos: {formatar_numero(prev['pagos_qtd'])} · ainda por "
            f"pagar: {_faixa_qtd(prev['restante_qtd_min'], prev['restante_qtd_max'])} "
            f"dos {formatar_numero(prev['abertos_qtd'])} abertos"
        )
    with c2:
        st.metric(
            "Valor esperado na temporada",
            _faixa_moeda(prev["final_valor_min"], prev["final_valor_max"]),
        )
        restante_valor = _faixa_moeda(
            prev["restante_valor_min"], prev["restante_valor_max"]
        ).replace("$", "&#36;")
        st.caption(
            f"Já pagos: {_moeda_md(prev['pagos_valor'])} · ainda por "
            f"pagar: {restante_valor}"
        )

    st.caption(
        f"{_LEGENDA_PREVISAO_MC} Conversão de referência: "
        f"{_pct_mc(prev['conversao_ref_qtd_min'])}–"
        f"{_pct_mc(prev['conversao_ref_qtd_max'])} "
        f"(safras {', '.join(prev['safras_base'])})."
    )

    dist = prev["por_mes_pagamento"]
    if dist is None or dist.empty:
        st.caption("Nada a distribuir por mês de pagamento.")
        return
    tabela = pd.DataFrame(
        {
            "Mês de pagamento": dist["rotulo"],
            "Qtd mín": dist["qtd_min"].round().astype(int),
            "Qtd máx": dist["qtd_max"].round().astype(int),
            "Valor mín": dist["valor_min"],
            "Valor máx": dist["valor_max"],
        }
    )
    exibir_tabela(
        tabela,
        colunas_numero=["Qtd mín", "Qtd máx"],
        colunas_moeda=["Valor mín", "Valor máx"],
    )


def _tabela_metricas_mc(
    df: pd.DataFrame,
    chaves: Dict[str, str],
    fechada: bool,
    com_duplicidade: bool = False,
) -> pd.DataFrame:
    """Colunas-chave renomeadas + metricas do funil para exibicao.

    Conversao sai em pontos percentuais (o formatter de percentual da
    tabela espera 33.8, nao 0.338). "Canc. no fechamento" so com a
    temporada fechada (antes dela e sempre zero); "Abertas em disputa"
    so com ela aberta (fechada nao ha fila).
    """
    metricas = dict(_COLUNAS_FUNIL_MC)
    if not fechada:
        metricas.pop("cancelados_fechamento_qtd")
    if com_duplicidade:
        metricas.update(_COLUNAS_DUP_MC)
        if fechada:
            metricas.pop("abertas_disputa_qtd")
    out = df[[*chaves, *metricas]].rename(columns={**chaves, **metricas})
    for col in _PERC_FUNIL_MC:
        out[col] = pd.to_numeric(out[col], errors="coerce") * 100
    return out


def _linha_total_mc(tot: Dict, chaves: Dict[str, str]) -> pd.DataFrame:
    """Linha "Total" no formato de `_tabela_metricas_mc`."""
    linha = {col: "" for col in chaves}
    linha[next(iter(chaves))] = "Total"
    for k, v in tot.items():
        linha[k] = v
    return pd.DataFrame([linha])


def _exibir_tabela_mc(tabela: pd.DataFrame) -> None:
    exibir_tabela(
        tabela,
        colunas_numero=[c for c in _QTD_FUNIL_MC if c in tabela.columns],
        colunas_moeda=_MOEDA_FUNIL_MC,
        colunas_percentual=_PERC_FUNIL_MC,
    )


def _com_total_mc(
    df: pd.DataFrame,
    tot: Dict,
    chaves: Dict[str, str],
    fechada: bool,
    com_duplicidade: bool = False,
) -> pd.DataFrame:
    total = _tabela_metricas_mc(
        _linha_total_mc(tot, chaves), chaves, fechada, com_duplicidade
    )
    return pd.concat(
        [_tabela_metricas_mc(df, chaves, fechada, com_duplicidade), total],
        ignore_index=True,
    )


def _render_funil_mc(
    funil: pd.DataFrame, tot: Dict, fechada: bool
) -> None:
    st.caption(
        "Safra = mês da digitação. Digitados = pagos + cancelados "
        "líquidos + redigitados + abertos."
    )
    _exibir_tabela_mc(
        _com_total_mc(funil, tot, {"rotulo_safra": "Safra"}, fechada)
    )


def _render_comparativo_mc(comp: Dict, ano_macica: int) -> None:
    """Digitacao ate a mesma data x anterior + conversao final dela."""
    rotulo_ant = rotulo_temporada(ano_macica - 1)
    corte_at = comp["corte_atual"]
    corte_an = comp["corte_anterior"]

    def _delta(var: Optional[float], base: str) -> Optional[str]:
        if var is None:
            return None
        sinal = "+" if var >= 0 else "-"
        return (
            f"{sinal}{formatar_decimal(abs(var) * 100, 1)}% vs {base} "
            f"até {corte_an:%d/%m/%Y}"
        )

    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric(
            f"Digitados até {corte_at:%d/%m/%Y}",
            formatar_numero(comp["digitados_atual_qtd"]),
            _delta(
                comp["variacao_qtd"],
                formatar_numero(comp["digitados_anterior_qtd"]),
            ),
            delta_color="off",
        )
    with c2:
        st.metric(
            f"Valor digitado até {corte_at:%d/%m/%Y}",
            formatar_moeda(comp["digitados_atual_valor"]),
            _delta(
                comp["variacao_valor"],
                formatar_moeda_compacta(comp["digitados_anterior_valor"]),
            ),
            delta_color="off",
        )
    with c3:
        st.metric(
            f"Conversão final da {rotulo_ant}",
            _pct_mc(comp["conversao_anterior_qtd"]),
        )
        st.caption(f"Em R&#36;: {_pct_mc(comp['conversao_anterior_valor'])}")

    if comp["variacao_qtd"] is None:
        st.caption(
            f"Sem digitação na {rotulo_ant} até {corte_an:%d/%m/%Y} no "
            "seu escopo — sem variação."
        )
    st.caption(_LEGENDA_COMPARATIVO_MC)

    por_safra = comp["por_safra"]
    if por_safra.empty:
        return
    tabela = pd.DataFrame(
        {
            "Safra": por_safra["rotulo_safra_atual"],
            "Digitados": por_safra["digitados_atual_qtd"],
            "Digitados R$": por_safra["digitados_atual_valor"],
            "Safra anterior": por_safra["rotulo_safra_anterior"],
            "Digitados anterior": por_safra["digitados_anterior_qtd"],
            "Digitados R$ anterior": por_safra["digitados_anterior_valor"],
            "Conversão final anterior %": (
                pd.to_numeric(
                    por_safra["conversao_anterior_qtd"], errors="coerce"
                ) * 100
            ),
        }
    )
    exibir_tabela(
        tabela,
        colunas_numero=["Digitados", "Digitados anterior"],
        colunas_moeda=["Digitados R$", "Digitados R$ anterior"],
        colunas_percentual=["Conversão final anterior %"],
    )


def _supervisores_norm(df_sup: Optional[pd.DataFrame]) -> set:
    if df_sup is None or "SUPERVISOR" not in df_sup.columns:
        return set()
    return set(normalizar_nome(df_sup["SUPERVISOR"].dropna()))


def _marcar_supervisores_mc(
    por_consultor: pd.DataFrame, supervisores_norm: set
) -> pd.DataFrame:
    """Supervisor: linha marcada "(Supervisor)", depois dos consultores.

    Convencao "Producao de supervisor — conta pro total, marcada, fora
    do ranking" (business-rules.md): nao sai do total (o total por
    consultor bate com o por loja), so nao se mistura a ordenacao dos
    consultores.
    """
    if por_consultor.empty or not supervisores_norm:
        return por_consultor
    eh_sup = normalizar_nome(por_consultor["CONSULTOR"].astype(str)).isin(
        supervisores_norm
    )
    if not eh_sup.any():
        return por_consultor
    sup = por_consultor[eh_sup].copy()
    sup["CONSULTOR"] = sup["CONSULTOR"].astype(str) + _ROTULO_SUPERVISOR
    return pd.concat(
        [por_consultor[~eh_sup], sup], ignore_index=True
    )


def _render_quebras_mc(dados: Dict, df_sup: Optional[pd.DataFrame]) -> None:
    fechada = dados["fechada"]
    dup = dados["duplicidade"]
    # Total das quebras: funil + duplicidade do escopo (mesmas chaves das
    # colunas de `quebra_duplicidade`).
    tot = {
        **dados["totais"],
        COLS_QUEBRA_DUPLICIDADE[0]: dup["propostas_dup"],
        COLS_QUEBRA_DUPLICIDADE[1]: dup["abertas_disputa"],
    }
    por_consultor = dados["por_consultor"].copy()
    por_consultor["CONSULTOR"] = por_consultor["CONSULTOR"].map(
        _rotulo_vazio
    )
    por_consultor = _marcar_supervisores_mc(
        por_consultor, _supervisores_norm(df_sup)
    )

    st.caption(
        "Possível duplicidade = propostas de clientes que também aparecem "
        "com MC digitada por outro consultor ou loja (qualquer situação)."
        + (
            "" if fechada else
            " Possível disputa = abertas cujo cliente também aparece com "
            "proposta viva em outro consultor ou loja."
        )
        + " " + _RESSALVA_DUP
    )
    aba_loja, aba_cons = st.tabs(["Por Loja", "Por Consultor"])
    with aba_loja:
        _exibir_tabela_mc(
            _com_total_mc(
                dados["por_loja"], tot, {"LOJA": "Loja"}, fechada,
                com_duplicidade=True,
            )
        )
    with aba_cons:
        chaves: Dict[str, str] = {"LOJA": "Loja", "CONSULTOR": "Consultor"}
        _exibir_tabela_mc(
            _com_total_mc(
                por_consultor, tot, chaves, fechada, com_duplicidade=True
            )
        )
        if por_consultor["CONSULTOR"].astype(str).str.endswith(
            _ROTULO_SUPERVISOR
        ).any():
            st.caption(
                "(Supervisor) = produção em nome de supervisor: conta no "
                "total da loja, listada depois dos consultores."
            )


def _tabela_propostas(lista: pd.DataFrame) -> pd.DataFrame:
    """Lista do KPI -> colunas de exibicao (rotulos, sim/—)."""
    out = lista[list(_COLUNAS_LISTA)].copy()
    out["CONSULTOR"] = out["CONSULTOR"].astype(str).map(_rotulo_vazio)
    out[COL_STATUS_FINAL] = out[COL_STATUS_FINAL].map(
        lambda s: _ROTULO_STATUS.get(s, s)
    )
    out[COL_DUPLICIDADE] = out[COL_DUPLICIDADE].map(
        lambda d: "sim" if d else "—"
    )
    return out.rename(columns=_COLUNAS_LISTA)


def _render_propostas_mc(dados: Dict) -> None:
    """Propostas da temporada; nunca agrupadas por cliente."""
    tem_dup = dados["duplicidade"]["propostas_dup"] > 0
    so_dup = st.toggle(
        "Só possíveis duplicidades",
        value=tem_dup,
        disabled=not tem_dup,
        key=_KEY_SO_DUP,
    )
    # O estado do toggle pode vir ligado de outra temporada/recorte; sem
    # duplicidade no escopo ele fica desabilitado e nao filtra nada.
    so_dup = so_dup and tem_dup
    lista = dados["propostas_dup"] if so_dup else dados["propostas"]
    if lista.empty:
        st.info("Nenhuma proposta para exibir.")
        return

    # Destaque: proposta viva em disputa ativa (temporada aberta; NA com
    # ela fechada -> sem destaque).
    destaque = lista[COL_DISPUTA].fillna(False).astype(bool)
    tabela = _tabela_propostas(lista)
    if destaque.any():
        st.caption(
            "Linhas destacadas: proposta viva cujo cliente também aparece "
            "com proposta viva em outro consultor ou loja (possível "
            "disputa). " + _RESSALVA_DUP
        )
    elif lista[COL_DUPLICIDADE].any():
        st.caption(_RESSALVA_DUP)
    exibir_tabela(
        tabela,
        colunas_moeda=["Valor"],
        highlight_mask=destaque,
        paginacao=100,
        key="mc_propostas",
    )
    botao_exportar_csv(
        tabela, "margem_complementar_propostas", "exp_mc_propostas"
    )
