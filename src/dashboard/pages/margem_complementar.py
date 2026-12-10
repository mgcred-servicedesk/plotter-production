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

Sub-aba "Margem Complementar" de Analiticos (10/12/2026,
``render_margem_complementar_analiticos``): a temporada padrao inteira,
sem seletor, com a mesma carga, recorte e definicoes desta pagina —
cards Digitados / Em analise / Pagos / Cancelados liquidos e a lista de
propostas. Mora aqui (como o resumo da aba Em Analise) para reusar o
recorte e os filtros sem expor helpers privados.

Permissao: chave ``mc_acompanhamento`` de ``permissions.MATRIZ`` (os cinco
perfis). O roteamento e fail-closed (``acompanhamento_mc_solicitado``):
flag de pagina sem permissao e descartada. Cada perfil ve o proprio
recorte — ``aplicar_rls`` + filtros da sidebar (``_recortar_escopo_mc``)
e, por cima, os filtros da pagina (Regiao, Loja, Consultor).

Erros: falha de I/O ou dado inconsistente (``ValueError`` do modulo de
KPI, ex.: status LIQUIDADA) viram ``st.error`` no lugar dos numeros —
tudo e calculado ANTES de renderizar, nunca numeros parciais.

Abas: Visao geral, Digitacao diaria, Funil por safra, Por loja /
consultor e Propostas. A "Digitacao diaria" (10/12/2026) recebe a
digitacao de MC que saiu do detalhe do card Em Analise: ultimo dia por
dimensao e os ultimos 7 dias, sobre o mesmo escopo das outras abas.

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
from src.dashboard.kpis.detalhes_cards import (
    detalhe_digitacao_diaria,
    filtrar_ultimo_dia,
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
    marcar_superadas_mesmo_consultor,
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
# Filtros Regiao -> Loja -> Consultor, nessa ordem.
_CHAVES_FILTROS_PAGINA = (_KEY_REGIAO, _KEY_LOJA, _KEY_CONSULTOR)

# ── Textos ───────────────────────────────────────────────────────────
_LEGENDA_PAGINA = (
    "Margem Complementar aguarda o aumento de rendimento na maciça "
    "jan→fev; esta visão cobre a temporada inteira (01/10 a 30/04), sem "
    "a janela de 30 dias do pipeline e sem depender do mês selecionado. "
    "Seguro Prestamista fora."
)
_AJUDA_PREVISAO_MC = (
    "Valor já pago mais o que ainda pode pagar. A faixa usa a variação "
    "da conversão em reais entre safras da temporada anterior da organização."
)
_LEGENDA_COMPARATIVO_MC = (
    "O status da temporada anterior na mesma data não é reconstruível; "
    "compara-se digitação até a data e conversão final."
)
_MSG_DADO_INCONSISTENTE_MC = (
    "Dados inconsistentes na Margem Complementar. Contate o admin."
)
_ROTULO_SUPERVISOR = " (Supervisor)"
_ROTULO_BOTAO_ABRIR = "Abrir acompanhamento da Margem Complementar"
# Casamento pelo nome (sem CPF): o que a pagina mostra e indicio, nao fato.
_RESSALVA_DUP = (
    "Casamento pelo nome do cliente: homônimos ou mais de um benefício "
    "podem explicar. Sinal para conferência, não confirmação."
)

_AJUDA_ASSERTIVIDADE_MC = (
    "Percentual de propostas digitadas sem outra proposta posterior do "
    "mesmo cliente e consultor na temporada. " + _RESSALVA_DUP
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
_COLUNAS_ASSERTIVIDADE_MC = {
    "superadas_qtd": "Superadas",
    "assertividade_digitacao": "Assertividade",
}
_QTD_FUNIL_MC = [
    "Digitados", "Pagos", "Canc. líquidos", "Redigitados",
    "Canc. no fechamento", "Abertos", "Superadas", *_COLUNAS_DUP_MC.values(),
]
_MOEDA_FUNIL_MC = [
    "Digitados R$", "Pagos R$", "Canc. líquidos R$", "Abertos R$",
]
_PERC_FUNIL_MC = ["Conversão %", "Conversão R$ %", "Assertividade"]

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

# Abas da pagina, na ordem de exibicao.
_ABAS_PAGINA_MC = [
    "Visão geral",
    "Digitação diária",
    "Funil por safra",
    "Por loja / consultor",
    "Propostas",
]

# Digitacao diaria (espelha o detalhe do card Em Analise): admin e gestor
# veem por Regiao; os demais perfis (gerente comercial, supervisor,
# consultor), por Loja.
_PERFIS_DIGITACAO_POR_REGIAO = ("admin", "gestor")
_DIAS_SERIE_DIGITACAO = 7
_ROTULO_DIMENSAO = {"REGIAO": "Região", "LOJA": "Loja"}
_COLUNAS_SERIE_DIGITACAO = {
    "data_cadastro": "Data",
    "valor_digitado": "Valor digitado",
    "Var. %": "Var. %",
}
_LEGENDA_DIGITACAO_MC = (
    "Digitação = todas as propostas de Margem Complementar da temporada "
    "pela data de cadastro, em qualquer situação atual (inclusive "
    "canceladas), no recorte dos filtros acima. Var. % compara o valor "
    "com o dia com digitação anterior."
)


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


def _carregar_temporada_marcada(ano_macica: int) -> pd.DataFrame:
    """Marca superadas na temporada inteira, antes de qualquer recorte."""
    return marcar_superadas_mesmo_consultor(
        carregar_margem_complementar_temporada(ano_macica)
    )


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
        return _carregar_temporada_marcada(ano_ant), False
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


def _dimensao_digitacao(perfil: Optional[str]) -> str:
    """``REGIAO`` para admin/gestor; ``LOJA`` para os demais perfis."""
    if perfil in _PERFIS_DIGITACAO_POR_REGIAO:
        return "REGIAO"
    return "LOJA"


def _calcular_digitacao_mc(
    df_escopo: pd.DataFrame, dimensao: str
) -> Optional[Dict]:
    """Digitacao de MC do escopo: ultimo dia por dimensao + ultimos 7 dias.

    Digitacao = TODAS as propostas do frame da temporada (qualquer
    status atual, inclusive cancelada) pela ``DATA_CADASTRO`` normalizada
    para data — mede o volume digitado, nao o resultado. ``df_escopo`` ja
    vem com RLS, filtros da sidebar e filtros da pagina; nao passa pelo
    fechamento (que so muda status).

    - ``ultimo_dia``: maior ``DATA_CADASTRO`` do escopo (``rotulo``
      dd/mm/aaaa), uma linha por ``dimensao`` com ``Qtd``/``Valor``,
      maior valor primeiro, e a linha ``Total``;
    - ``serie``: ``Data``, ``Valor digitado`` e ``Var. %`` dos ultimos 7
      dias COM digitacao, do mais recente ao mais antigo. Reusa
      ``detalhe_digitacao_diaria`` (a mesma do detalhe do card): a
      variacao e calculada sobre a serie inteira da temporada e so
      depois cortada, entao o 7º dia compara com o 8º.

    Escopo vazio -> ``None`` (a aba avisa, sem tabela vazia).
    """
    if df_escopo.empty:
        return None
    rotulo_dim = _ROTULO_DIMENSAO[dimensao]
    df_ultimo, rotulo = filtrar_ultimo_dia(df_escopo)
    por_dim = (
        df_ultimo.assign(
            **{dimensao: df_ultimo[dimensao].astype(str).map(_rotulo_vazio)}
        )
        .groupby(dimensao, as_index=False)
        .agg(Qtd=("VALOR", "size"), Valor=("VALOR", "sum"))
        .sort_values(["Valor", dimensao], ascending=[False, True])
        .rename(columns={dimensao: rotulo_dim})
    )
    total = pd.DataFrame(
        [{
            rotulo_dim: "Total",
            "Qtd": int(por_dim["Qtd"].sum()),
            "Valor": float(por_dim["Valor"].sum()),
        }]
    )
    ultimo_dia = pd.concat([por_dim, total], ignore_index=True)

    diario = (
        df_escopo.assign(
            data_cadastro=pd.to_datetime(
                df_escopo["DATA_CADASTRO"], errors="coerce"
            ).dt.normalize()
        )
        .dropna(subset=["data_cadastro"])
        .groupby("data_cadastro", as_index=False)
        .agg(
            qtd_digitada=("VALOR", "size"),
            valor_digitado=("VALOR", "sum"),
        )
    )
    # DU so alimentam a linha de projecao do mes, desligada aqui: a
    # temporada atravessa meses e nao tem DU de referencia. Zero e
    # neutro (nao entra em nenhuma conta com incluir_projecao=False).
    serie = detalhe_digitacao_diaria(
        diario,
        du_decorridos=0,
        du_totais=0,
        ultimos_dias=_DIAS_SERIE_DIGITACAO,
        incluir_projecao=False,
        base_variacao="valor",
    )
    serie = (
        serie[list(_COLUNAS_SERIE_DIGITACAO)]
        .iloc[::-1]
        .reset_index(drop=True)
        .rename(columns=_COLUNAS_SERIE_DIGITACAO)
    )
    return {
        "dimensao": dimensao,
        "rotulo": rotulo,
        "ultimo_dia": ultimo_dia,
        "serie": serie,
    }


def _calcular_pagina(
    df_escopo: pd.DataFrame,
    df_ant_bruto: Optional[pd.DataFrame],
    df_ant_escopo: Optional[pd.DataFrame],
    ano_macica: int,
    hoje: date,
    *,
    dimensao_digitacao: str,
) -> Dict:
    """Todos os numeros da pagina, ANTES de qualquer render.

    Um ``ValueError`` em qualquer etapa impede a pagina inteira — nunca
    numeros parciais na tela. ``df_ant_escopo`` = anterior com o MESMO
    recorte da selecionada (comparativo); ``df_ant_bruto`` = anterior
    global (base da previsao). ``dimensao_digitacao``: ``REGIAO`` ou
    ``LOJA`` (:func:`_dimensao_digitacao`) da aba "Digitação diária".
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
        digitacao=_calcular_digitacao_mc(df_escopo, dimensao_digitacao),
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


def _faixa_moeda(minimo: float, maximo: float) -> str:
    return (
        f"{formatar_moeda_compacta(minimo)}–"
        f"{formatar_moeda_compacta(maximo)}"
    )


def _rotulo_vazio(valor: str) -> str:
    """O loader grava nulo como "" — exibe como os demais nulos."""
    return NAO_IDENTIFICADO if valor == "" else valor


def _exibir_dado_inconsistente_mc(rotulo: str, exc: ValueError) -> None:
    logger.exception("Margem Complementar inconsistente (%s)", rotulo)
    st.error(_MSG_DADO_INCONSISTENTE_MC)
    st.caption(f"Detalhe técnico: {exc}")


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
        df_bruto = _carregar_temporada_marcada(ano)
    except ValueError as exc:
        _cabecalho_resumo(rotulo)
        _exibir_dado_inconsistente_mc(rotulo, exc)
        _botao_abrir(pode_abrir, "mc_abrir_resumo")
        return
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
        _cabecalho_resumo(rotulo)
        _exibir_dado_inconsistente_mc(rotulo, exc)
        _botao_abrir(pode_abrir, "mc_abrir_resumo")
        return

    _cabecalho_resumo(rotulo)
    tot = dados["totais"]
    c1, c2, c3, c4 = st.columns(4)
    if dados["fechada"]:
        with c1:
            st.metric("Pagos", formatar_moeda(tot["pagos_valor"]))
            st.caption(_n_propostas(tot["pagos_qtd"]))
        with c2:
            st.metric(
                "Conversão final",
                _pct_mc(tot["conversao_valor"]),
                help="Valor pago dividido pelo valor digitado.",
            )
            st.caption(
                f"{formatar_numero(tot['cancelados_fechamento_qtd'])} "
                "cancelados no fechamento"
            )
    else:
        with c1:
            _render_card_abertos_mc(tot, "Abertos aguardando")
        with c2:
            prev = dados["previsao"]
            if erro_anterior:
                st.metric("Valor esperado na temporada", "—")
                st.caption("Temporada anterior indisponível")
            elif prev is None:
                st.metric("Valor esperado na temporada", "—")
                st.caption("Sem base histórica suficiente")
            else:
                _render_previsao_mc(prev)

    _render_cards_duplicidade(dados["duplicidade"], dados["fechada"], (c3, c4))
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


def _render_filtros_pagina(
    df: pd.DataFrame,
    chaves: Tuple[str, str, str] = _CHAVES_FILTROS_PAGINA,
) -> Dict[str, str]:
    """Regiao -> Loja -> Consultor, opcoes do frame ja recortado.

    Filtro com um valor so nao aparece (nada a escolher) e vale "todos".
    ``chaves``: keys dos tres selectbox, na ordem (a sub-aba de
    Analiticos usa as proprias, para nao dividir estado com a pagina).
    """
    key_regiao, key_loja, key_consultor = chaves
    filtros = {"REGIAO": _TODAS, "LOJA": _TODAS, "CONSULTOR": _TODOS}
    col1, col2, col3 = st.columns(3)
    with col1:
        if "REGIAO" in df.columns and df["REGIAO"].nunique() > 1:
            filtros["REGIAO"] = _selectbox_filtro(
                "Região", df["REGIAO"], key_regiao, _TODAS
            )
    df = _aplicar_filtros_pagina(df, filtros)
    with col2:
        if df["LOJA"].nunique() > 1:
            filtros["LOJA"] = _selectbox_filtro(
                "Loja", df["LOJA"], key_loja, _TODAS
            )
    df = _aplicar_filtros_pagina(df, filtros)
    with col3:
        if df["CONSULTOR"].nunique() > 1:
            filtros["CONSULTOR"] = _selectbox_filtro(
                "Consultor", df["CONSULTOR"], key_consultor, _TODOS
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
        df_bruto = _carregar_temporada_marcada(ano)
    except ValueError as exc:
        _exibir_dado_inconsistente_mc(rotulo, exc)
        return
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
            df_escopo,
            df_ant_bruto,
            df_ant_escopo,
            ano,
            hoje,
            dimensao_digitacao=_dimensao_digitacao(_perfil_atual()),
        )
    except ValueError as exc:
        _exibir_dado_inconsistente_mc(rotulo, exc)
        return

    (
        aba_geral,
        aba_digitacao,
        aba_funil,
        aba_quebras,
        aba_propostas,
    ) = st.tabs(_ABAS_PAGINA_MC)
    with aba_geral:
        _render_visao_geral(dados, ano, erro_anterior)
    with aba_digitacao:
        _render_digitacao_mc(dados["digitacao"])
    with aba_funil:
        _render_funil_mc(dados["funil"], dados["totais"], dados["fechada"])
    with aba_quebras:
        _render_quebras_mc(dados, df_sup)
    with aba_propostas:
        _render_propostas_mc(dados)


def _render_digitacao_mc(dig: Optional[Dict]) -> None:
    """Ultimo dia por dimensao ao lado dos ultimos 7 dias.

    Mesmo arranjo do detalhe do card Em Analise (colunas 3:2).
    """
    if dig is None:
        st.info("Sem digitação de Margem Complementar no seu escopo.")
        return
    st.caption(_LEGENDA_DIGITACAO_MC)
    col_dia, col_serie = st.columns([3, 2], gap="large")
    with col_dia:
        divisor(
            label=f"Digitação do Último Dia — {dig['rotulo']}",
            icon="event_available",
            color="gray",
        )
        exibir_tabela(
            dig["ultimo_dia"],
            colunas_numero=["Qtd"],
            colunas_moeda=["Valor"],
        )
    with col_serie:
        divisor(
            label=f"Digitação — Últimos {_DIAS_SERIE_DIGITACAO} Dias",
            icon="date_range",
            color="gray",
        )
        exibir_tabela(
            dig["serie"],
            colunas_moeda=["Valor digitado"],
            colunas_percentual=["Var. %"],
        )


def _render_visao_geral(dados: Dict, ano: int, erro_anterior: bool) -> None:
    _render_cards_mc(dados["totais"], dados["fechada"], ano)

    divisor(
        label="Possível duplicidade entre consultores/lojas",
        icon="group",
        color="gray",
    )
    _render_cards_duplicidade(
        dados["duplicidade"], dados["fechada"], st.columns(2)
    )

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
    """Funil em reais e indicadores de conversão e assertividade."""
    _render_cards_status_mc(
        tot, fechada, ano_macica, rotulo_abertos="Abertos aguardando"
    )
    conversao, assertividade = st.columns(2)
    with conversao:
        st.metric(
            "Conversão",
            _pct_mc(tot["conversao_valor"]),
            help="Valor pago dividido pelo valor digitado.",
        )
    with assertividade:
        st.metric(
            "Assertividade de digitação",
            _pct_mc(tot["assertividade_digitacao"]),
            help=_AJUDA_ASSERTIVIDADE_MC,
        )


def _render_cards_duplicidade(dup: Dict, fechada: bool, colunas) -> None:
    c1, c2 = colunas
    with c1:
        st.metric(
            "Possível duplicidade",
            formatar_moeda(dup["valor_propostas_dup"]),
            help=(
                "Propostas de clientes que também aparecem com MC "
                "digitada por outro consultor ou loja. " + _RESSALVA_DUP
            ),
        )
        st.caption(
            f"{_n_propostas(dup['propostas_dup'])} · "
            f"{_n_clientes(dup['clientes_dup'])}"
        )
    with c2:
        if fechada:
            st.metric("Possível disputa", "—")
            st.caption("Temporada encerrada")
        else:
            st.metric(
                "Possível disputa",
                formatar_moeda(dup["valor_abertas_disputa"]),
                help=(
                    "Propostas abertas de clientes que também aparecem com "
                    "proposta viva em outro consultor ou loja. " + _RESSALVA_DUP
                ),
            )
            st.caption(
                f"{_n_propostas(dup['abertas_disputa'])} · "
                f"{_n_clientes(dup['clientes_disputa'])}"
            )


def _render_previsao_mc(prev: Optional[Dict]) -> None:
    """Exibe a faixa em reais calculada para o total da temporada."""
    if prev is None:
        st.info("Sem base histórica suficiente para previsão.")
        return
    st.metric(
        "Valor esperado na temporada",
        _faixa_moeda(prev["final_valor_min"], prev["final_valor_max"]),
        help=_AJUDA_PREVISAO_MC,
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
        metricas.update(_COLUNAS_ASSERTIVIDADE_MC)
        metricas.update(_COLUNAS_DUP_MC)
        if fechada:
            metricas.pop("abertas_disputa_qtd")
    out = df[[*chaves, *metricas]].rename(columns={**chaves, **metricas})
    for col in out.columns.intersection(_PERC_FUNIL_MC):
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
        colunas_percentual=[c for c in _PERC_FUNIL_MC if c in tabela.columns],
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

    c1, c2 = st.columns(2)
    with c1:
        st.metric(
            f"Digitados até {corte_at:%d/%m/%Y}",
            formatar_moeda(comp["digitados_atual_valor"]),
            _delta(
                comp["variacao_valor"],
                formatar_moeda_compacta(comp["digitados_anterior_valor"]),
            ),
            delta_color="off",
        )
        qtd = _n_propostas(comp["digitados_atual_qtd"])
        variacao = _delta(
            comp["variacao_qtd"],
            _n_propostas(comp["digitados_anterior_qtd"]),
        )
        st.caption(f"{qtd} ({variacao})" if variacao else qtd)
    with c2:
        st.metric(
            f"Conversão final da {rotulo_ant}",
            _pct_mc(comp["conversao_anterior_valor"]),
            help="Valor pago dividido pelo valor digitado.",
        )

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
            "Conversão final anterior R$ %": (
                pd.to_numeric(
                    por_safra["conversao_anterior_valor"], errors="coerce"
                ) * 100
            ),
        }
    )
    exibir_tabela(
        tabela,
        colunas_numero=["Digitados", "Digitados anterior"],
        colunas_moeda=["Digitados R$", "Digitados R$ anterior"],
        colunas_percentual=["Conversão final anterior R$ %"],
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
    st.caption(_AJUDA_ASSERTIVIDADE_MC)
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


# ══════════════════════════════════════════════════════
# Sub-aba "Margem Complementar" de Analiticos (10/12/2026)
# ══════════════════════════════════════════════════════

# Keys proprias (nem `nav_*`, nem as da pagina): estado separado.
_CHAVES_FILTROS_ANALITICO = (
    "anal_mc_regiao", "anal_mc_loja", "anal_mc_consultor",
)
_KEY_STATUS_ANALITICO = "anal_mc_status"
# STATUS_FINAL -> rotulo da coluna Status. ABERTO e "Em análise", o
# vocabulario de Analiticos; o filtro de status casa por esse rotulo.
_ROTULO_STATUS_ANALITICO = {
    STATUS_ABERTO: "Em análise",
    STATUS_PAGO: "Pago",
    STATUS_CANCELADO: "Cancelado",
}
_OPCOES_STATUS_ANALITICO = [_TODOS, *_ROTULO_STATUS_ANALITICO.values()]
_LEGENDA_ANALITICO_MC = (
    "Temporada vigente pela data de hoje (fora dela, mai–set, a última, "
    "já encerrada), inteira: não depende do mês selecionado nem da "
    "janela de 30 dias das listas Em Análise e Cancelados. Mesmos números "
    "da página Acompanhamento MC para o mesmo recorte. Seguro Prestamista "
    "fora."
)
_LEGENDA_CARDS_ANALITICO_MC = (
    "Digitados = em análise + pagos + cancelados líquidos + redigitados. "
    "Região, loja e consultor valem para os cards e para a lista; o "
    "status, só para a lista."
)
# Lista: coluna do frame -> cabecalho, na ordem de exibicao. Lista
# BRANCA: ID, CONTRATO_ID e CHAVE_CLIENTE nunca saem (nem no CSV).
_COLUNAS_LISTA_ANALITICO = {
    "NUM_PROPOSTA": "Nº ADE",
    "DATA_CADASTRO": "Data Cadastro",
    "REGIAO": "Região",
    "LOJA": "Loja",
    "CONSULTOR": "Consultor",
    COL_STATUS_FINAL: "Status",
    "VALOR": "Valor",
    "DATA_STATUS_PAGAMENTO": "Data Pagamento",
}


def render_margem_complementar_analiticos(
    hoje: Optional[date] = None,
) -> None:
    """Sub-aba "Margem Complementar" de Analiticos: a temporada inteira.

    Temporada padrao pela data de HOJE (:func:`temporada_padrao`), sem
    seletor e sem relacao com o mes selecionado na sidebar. Mesma cadeia
    da pagina: ``_carregar_temporada_marcada`` ->
    ``_recortar_escopo_mc`` (RLS + sidebar) -> Regiao -> Loja ->
    Consultor (keys proprias) -> ``aplicar_fechamento_temporada``.

    Cards (Digitados, Em analise, Pagos, Cancelados liquidos) =
    ``totais_funil``, os mesmos da Visao geral da pagina; seguem os
    filtros de local, nao o de status (mostram a distribuicao). A lista
    segue todos os filtros.

    Erros como na pagina: falha de carga e ``ValueError`` (ex.: LIQUIDADA)
    viram ``st.error``, sem numero parcial; sem MC no escopo, ``st.info``.
    ``hoje`` so para teste; default ``date.today()``.
    """
    hoje = hoje or date.today()
    ano = temporada_padrao(hoje)
    rotulo = rotulo_temporada(ano)
    divisor(
        label=f"Margem Complementar · {_rotulo_opcao(ano, hoje)}",
        icon="hourglass_top",
        color="gray",
    )
    st.caption(_LEGENDA_ANALITICO_MC)

    try:
        df_bruto = _carregar_temporada_marcada(ano)
    except ValueError as exc:
        _exibir_dado_inconsistente_mc(rotulo, exc)
        return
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

    filtros = _render_filtros_pagina(
        df_sidebar, chaves=_CHAVES_FILTROS_ANALITICO
    )
    df_escopo = _aplicar_filtros_pagina(df_sidebar, filtros)

    # Tudo calculado antes de renderizar numeros.
    try:
        df_final = aplicar_fechamento_temporada(df_escopo, ano, hoje)
        tot = totais_funil(df_final)
        lista = _lista_analitico_mc(df_final)
    except ValueError as exc:
        _exibir_dado_inconsistente_mc(rotulo, exc)
        return

    _render_cards_status_mc(
        tot, temporada_fechada(ano, hoje), ano, rotulo_abertos="Em análise"
    )
    st.caption(_LEGENDA_CARDS_ANALITICO_MC)

    divisor(
        label="Propostas da temporada", icon="table_chart", color="gray"
    )
    col_status, _ = st.columns([1, 3])
    with col_status:
        status = st.selectbox(
            "Status", _OPCOES_STATUS_ANALITICO, key=_KEY_STATUS_ANALITICO
        )
    if status != _TODOS:
        lista = lista[lista["Status"] == status]
    if lista.empty:
        st.info(f"Nenhuma proposta com status “{status}” neste recorte.")
        return
    st.caption(
        f"{_n_propostas(len(lista))} · {_moeda_md(lista['Valor'].sum())}"
    )
    exibir_tabela(
        lista,
        colunas_moeda=["Valor"],
        paginacao=100,
        key="anal_mc_propostas",
    )
    botao_exportar_csv(
        lista, "margem_complementar_temporada", "exp_anal_mc_propostas"
    )


def _n_propostas(qtd: int) -> str:
    return f"{formatar_numero(qtd)} {'proposta' if qtd == 1 else 'propostas'}"


def _n_clientes(qtd: int) -> str:
    return f"{formatar_numero(qtd)} {'cliente' if qtd == 1 else 'clientes'}"


def _render_card_abertos_mc(tot: Dict, rotulo: str) -> None:
    st.metric(
        rotulo, formatar_moeda(tot["abertos_valor"]),
        help="Propostas abertas, aguardando a maciça.",
    )
    st.caption(_n_propostas(tot["abertos_qtd"]))
    superadas = tot["abertos_superados_qtd"]
    flexao = "superada" if superadas == 1 else "superadas"
    st.caption(
        f"dos quais {formatar_numero(superadas)} {flexao} · "
        f"{_moeda_md(tot['abertos_superados_valor'])}",
        help=_AJUDA_ASSERTIVIDADE_MC,
    )


def _render_cards_status_mc(
    tot: Dict, fechada: bool, ano_macica: int, *, rotulo_abertos: str
) -> None:
    """Cards de status da Visão geral e de Analíticos."""
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("Digitados", formatar_moeda(tot["digitados_valor"]))
        st.caption(_n_propostas(tot["digitados_qtd"]))
    with c2:
        _render_card_abertos_mc(tot, rotulo_abertos)
    with c3:
        st.metric("Pagos", formatar_moeda(tot["pagos_valor"]))
        st.caption(_n_propostas(tot["pagos_qtd"]))
    with c4:
        st.metric(
            "Cancelados líquidos",
            formatar_moeda(tot["cancelados_liq_valor"]),
            help=(
                "Cancelado com outra proposta MC posterior do mesmo "
                "cliente na mesma temporada não conta como líquido."
            ),
        )
        # Total cancelado (liquidos + redigitados) na linha de baixo: a
        # conta fecha com Digitados em qtd e em R$ (decisao 10/12/2026).
        total_qtd = tot["cancelados_liq_qtd"] + tot["cancelados_redig_qtd"]
        total_valor = (
            tot["cancelados_liq_valor"] + tot["cancelados_redig_valor"]
        )
        st.caption(
            f"{_n_propostas(tot['cancelados_liq_qtd'])} · total cancelado "
            f"{_moeda_md(total_valor)} ({formatar_numero(total_qtd)}, dos "
            f"quais {formatar_numero(tot['cancelados_redig_qtd'])} "
            "redigitados fora da conta)"
        )
    if fechada:
        st.caption(
            f"Temporada encerrada em 30/04/{ano_macica}: "
            f"{formatar_numero(tot['cancelados_fechamento_qtd'])} "
            "cancelados no fechamento (abertos sem pagamento contam como "
            "cancelados)."
        )


def _lista_analitico_mc(df_final: pd.DataFrame) -> pd.DataFrame:
    """Propostas do recorte (frame pos-fechamento), prontas para exibir.

    Lista branca (`_COLUNAS_LISTA_ANALITICO`): ID, CONTRATO_ID e
    CHAVE_CLIENTE nunca saem, nem no CSV — por isso o Nº ADE e so o
    NUM_PROPOSTA, sem o fallback para CONTRATO_ID das outras listas de
    Analiticos. Status pelo ``STATUS_FINAL`` (o mesmo dos cards); data de
    pagamento so na proposta paga. Ordem: cadastro mais recente primeiro,
    depois Nº ADE — nunca agrupada por cliente.
    """
    faltando = [
        c for c in _COLUNAS_LISTA_ANALITICO if c not in df_final.columns
    ]
    if faltando:
        raise ValueError(
            f"Margem Complementar: colunas ausentes na lista: {faltando}"
        )
    out = df_final[list(_COLUNAS_LISTA_ANALITICO)].copy()
    pago = out[COL_STATUS_FINAL] == STATUS_PAGO
    out["NUM_PROPOSTA"] = out["NUM_PROPOSTA"].astype(str)
    out["DATA_CADASTRO"] = pd.to_datetime(out["DATA_CADASTRO"])
    out["DATA_STATUS_PAGAMENTO"] = pd.to_datetime(
        out["DATA_STATUS_PAGAMENTO"]
    ).where(pago)
    for col in ("REGIAO", "LOJA", "CONSULTOR"):
        out[col] = out[col].astype(str).map(_rotulo_vazio)
    out[COL_STATUS_FINAL] = out[COL_STATUS_FINAL].map(
        _ROTULO_STATUS_ANALITICO
    )
    out = out.sort_values(
        ["DATA_CADASTRO", "NUM_PROPOSTA"],
        ascending=[False, True],
        kind="mergesort",
    )
    return out.rename(columns=_COLUNAS_LISTA_ANALITICO).reset_index(
        drop=True
    )
