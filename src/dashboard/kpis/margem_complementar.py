"""
Regras do bloco "Aguardando macica" — Margem Complementar (MC), fase 2.

Recebe frames JA CARREGADOS (RPC `obter_margem_complementar_temporada`,
migration 160) e devolve frames/dicts — **nao** toca o Supabase. A carga,
o cache e o recorte por perfil ficam no loader.

## O frame de entrada (contrato do loader)

`ID`, `CONTRATO_ID`, `NUM_PROPOSTA`, `DATA_CADASTRO` (datetime64), `LOJA`,
`REGIAO`, `REGIAO_ATUAL`, `CONSULTOR`, `BANCO`, `TIPO OPER.`, `VALOR`,
`STATUS_MC` ('PAGO' | 'CANCELADO' | 'ABERTO' | 'LIQUIDADA'),
`DATA_STATUS_BANCO`, `DATA_STATUS_PAGAMENTO` (datetime64/NaT) e
`REDIGITADA_TEMPORADA` (bool, Regra C ja calculada no banco). Seguro
Prestamista ja vem fora. Da migration 161: `DUPLICIDADE_CLIENTE` (bool),
`DISPUTA_ATIVA` (bool), `POSICAO_FILA` (Int64, NA = cancelada) e
`CHAVE_CLIENTE` (Int64 opaco — so para contar clientes distintos, NUNCA
sai em retorno destinado a tela).

`SUPERADA_MESMO_CONSULTOR` (bool) NAO vem do loader: e gravada por
`marcar_superadas_mesmo_consultor` (passo 0 abaixo).

## O fluxo

0. `marcar_superadas_mesmo_consultor` sobre a temporada INTEIRA, logo
   apos a carga — antes do RLS, dos filtros e do fechamento. A marca e
   propriedade da proposta: recortar por loja/consultor nao pode mudar
   quem e superada. Toda funcao do funil exige a coluna.
1. `aplicar_fechamento_temporada` valida o frame e grava `STATUS_FINAL`
   (temporada fechada: ABERTO vira CANCELADO). Toda funcao de agregacao
   exige `STATUS_FINAL` — e a prova de que a validacao rodou.
2. `funil_por_safra` / `totais_funil` / `quebra_temporada`: o funil
   (inclui superadas e a assertividade de digitacao).
3. `comparativo_temporadas`: digitacao ate a mesma data x temporada
   anterior + conversao final da anterior.
4. `prever_pagamentos`: faixa do que ainda deve pagar, com a taxa da
   ORGANIZACAO na temporada anterior aplicada ao escopo do usuario.
5. `totais_duplicidade` / `quebra_duplicidade` / `lista_propostas_temporada`:
   mesmo cliente digitado por >= 2 consultores ou lojas (a proposta
   digitada primeiro tem a vez de averbar) — aponta que ha outra
   digitacao SEM dizer qual e o outro consultor/loja.

## Fechamento pela data de OBSERVACAO

O status que a RPC devolve e o de hoje (nao ha historico de status). O
fechamento usa a data de observacao (`hoje`), nunca o mes selecionado:
selecionar 02/2026 em 12/2026 mostra os 309 ABERTO de 2025/26 como
cancelados, porque hoje eles ja sao.

## Falhar alto

`STATUS_MC` fora de PAGO/CANCELADO/ABERTO (LIQUIDADA, nulo, valor
desconhecido), `REDIGITADA_TEMPORADA` nula, `DATA_CADASTRO` nula ou fora
da janela da temporada -> `ValueError`. Funil sem a coluna
`SUPERADA_MESMO_CONSULTOR` (ou com ela nula) -> `ValueError`: nunca
assumir "nenhuma superada". Nunca contar errado.

Ver docs/agents/business-rules.md § "Margem Complementar (temporada)".
"""

import logging
from datetime import date
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from src.shared.texto import normalizar_nome

logger = logging.getLogger(__name__)

# ── Constantes ─────────────────────────────────────────────────────────

STATUS_PAGO = "PAGO"
STATUS_CANCELADO = "CANCELADO"
STATUS_ABERTO = "ABERTO"
STATUS_LIQUIDADA = "LIQUIDADA"  # existe na RPC so para o app falhar alto
STATUS_VALIDOS = (STATUS_PAGO, STATUS_CANCELADO, STATUS_ABERTO)

COL_STATUS_MC = "STATUS_MC"
COL_STATUS_FINAL = "STATUS_FINAL"
# True = ABERTO no banco que o fechamento da temporada virou CANCELADO.
COL_CANCELADO_FECHAMENTO = "CANCELADO_POR_FECHAMENTO"
COL_REDIGITADA = "REDIGITADA_TEMPORADA"

# Mes de inicio/fim (inclusive) da janela de digitacao da temporada Y:
# 01/10/(Y-1) a 30/04/Y.
_MES_INICIO = 10
_MES_FIM = 4

# Safra da temporada anterior so entra na faixa da previsao (e so empresta
# a propria conversao) com pelo menos este volume de digitados na
# ORGANIZACAO. Out/2025 teve 46 digitados e 1 pago (2%): ruido, nao taxa.
VOLUME_MINIMO_SAFRA = 100
# Minimo de safras relevantes para existir faixa (com uma so, min = max
# e a "faixa" vira numero exato).
SAFRAS_MINIMAS_FAIXA = 2

# Metricas do funil (mesmas colunas em funil_por_safra, quebra_temporada
# e mesmas chaves em totais_funil), em dois grupos com papeis distintos:
# as SOMAVEIS (contagem e R$, somadas por safra/grupo/total) e as RAZOES
# (calculadas DEPOIS da agregacao, nunca somadas; NaN/None sem base).
# Quem precisa separar usa os dois grupos — nunca a posicao na lista.
COLS_METRICAS_SOMA = [
    "digitados_qtd",
    "digitados_valor",
    "pagos_qtd",
    "pagos_valor",
    "cancelados_liq_qtd",
    "cancelados_liq_valor",
    "cancelados_redig_qtd",
    # Valor dos redigitados (10/12/2026): fecha a conta em R$ com os
    # digitados.
    "cancelados_redig_valor",
    "cancelados_fechamento_qtd",
    "abertos_qtd",
    "abertos_valor",
    # Assertividade de digitacao (10/12/2026): propostas superadas pelo
    # MESMO consultor (qualquer status) e, delas, as ainda abertas (so
    # informativo: abertos e previsao nao mudam).
    "superadas_qtd",
    "superadas_valor",
    "abertos_superados_qtd",
    "abertos_superados_valor",
]
COLS_METRICAS_RAZAO = [
    "conversao_qtd",
    "conversao_valor",
    "assertividade_digitacao",
]
COLS_METRICAS = [*COLS_METRICAS_SOMA, *COLS_METRICAS_RAZAO]
COLS_FUNIL = ["safra", "rotulo_safra", *COLS_METRICAS]

# Baldes do mes de pagamento, relativos ao ano Y da macica.
BALDE_ATE_DEZ = "ate_dez"
BALDE_JAN = "jan"
BALDE_FEV = "fev"
BALDE_MAR_ABR = "mar_abr"
BALDE_MAI_EM_DIANTE = "mai_em_diante"
BALDES_PAGAMENTO = (
    BALDE_ATE_DEZ, BALDE_JAN, BALDE_FEV, BALDE_MAR_ABR, BALDE_MAI_EM_DIANTE,
)
COLS_DISTRIBUICAO = [
    "balde", "rotulo", "fracao_qtd", "fracao_valor",
    "qtd_min", "qtd_central", "qtd_max",
    "valor_min", "valor_central", "valor_max",
]

COLS_COMPARATIVO_SAFRA = [
    "mes_safra",
    "rotulo_safra_atual",
    "rotulo_safra_anterior",
    "digitados_atual_qtd",
    "digitados_atual_valor",
    "digitados_anterior_qtd",
    "digitados_anterior_valor",
    "conversao_anterior_qtd",
    "conversao_anterior_valor",
]

NAO_IDENTIFICADO = "(Não Identificado)"

# Duplicidade entre consultores/lojas e fila de averbacao (migration 161).
COL_DUPLICIDADE = "DUPLICIDADE_CLIENTE"
COL_DISPUTA = "DISPUTA_ATIVA"
COL_POSICAO_FILA = "POSICAO_FILA"
# Chave OPACA do cliente: so para nunique. Nunca em retorno de tela.
COL_CHAVE_CLIENTE = "CHAVE_CLIENTE"
COLS_DUPLICIDADE_161 = (
    COL_DUPLICIDADE, COL_DISPUTA, COL_POSICAO_FILA, COL_CHAVE_CLIENTE,
)
COL_POSICAO_EXIBIDA = "POSICAO_FILA_EXIBIDA"

# Assertividade de digitacao (decisao de 10/12/2026): True = existe OUTRA
# proposta MC da temporada, do mesmo cliente e do mesmo consultor, que vem
# DEPOIS desta na ordem da Regra C. Gravada por
# `marcar_superadas_mesmo_consultor` sobre a temporada inteira.
COL_SUPERADA = "SUPERADA_MESMO_CONSULTOR"
COLS_MARCA_SUPERADA = (
    COL_CHAVE_CLIENTE,
    "CONSULTOR",
    "DATA_CADASTRO",
    "CONTRATO_ID",
    "ID",
    COL_STATUS_MC,
)

# Decisao A (07/12/2026): a posicao na fila so e EXIBIDA para proposta
# viva em disputa ativa (>= 2 consultores/lojas entre as vivas do
# cliente), rotulada "indicativa". Entre propostas do MESMO consultor a
# ordem nao decide nada (cliente pode ter >1 MC paga legitima — mais de
# um beneficio). False = exibe a posicao de toda proposta viva.
FILA_SO_EM_DISPUTA = True

# Colunas exibiveis da lista de propostas (sem ID, CONTRATO_ID nem
# CHAVE_CLIENTE — nada que identifique o cliente ou cruze com outro
# consultor).
COLS_LISTA_PROPOSTAS = [
    "DATA_CADASTRO",
    "NUM_PROPOSTA",
    "LOJA",
    "CONSULTOR",
    "VALOR",
    COL_STATUS_FINAL,
    COL_DUPLICIDADE,
    COL_DISPUTA,
    COL_POSICAO_EXIBIDA,
]
COLS_QUEBRA_DUPLICIDADE = ["propostas_dup_qtd", "abertas_disputa_qtd"]


# ── Temporada ──────────────────────────────────────────────────────────

def temporada_do_periodo(mes: int, ano: int) -> Optional[int]:
    """Ano da macica (Y) da temporada que contem o periodo (mes, ano).

    out-dez -> ano + 1; jan-abr -> ano; mai-set -> None (fora de
    temporada). Ex.: 11/2026 -> 2027; 02/2026 -> 2026; 06/2026 -> None.
    """
    if mes >= _MES_INICIO:
        return ano + 1
    if mes <= _MES_FIM:
        return ano
    return None


def rotulo_temporada(ano_macica: int) -> str:
    """`Temporada (Y-1)/YY` — 2027 -> "Temporada 2026/27"."""
    return f"Temporada {ano_macica - 1}/{ano_macica % 100:02d}"


def janela_temporada(ano_macica: int) -> Tuple[date, date]:
    """(inicio, fim) inclusivos da digitacao: 01/10/(Y-1) a 30/04/Y."""
    return date(ano_macica - 1, _MES_INICIO, 1), date(ano_macica, _MES_FIM, 30)


def temporada_fechada(ano_macica: int, hoje: date) -> bool:
    """A temporada Y esta fechada na data de observacao `hoje`?"""
    return hoje > janela_temporada(ano_macica)[1]


def _mesma_data_ano_anterior(d: date) -> date:
    """Mesma data um ano antes; 29/02 vira 28/02."""
    try:
        return d.replace(year=d.year - 1)
    except ValueError:
        return d.replace(year=d.year - 1, day=28)


def _rotulo_mes(ano: int, mes: int) -> str:
    return f"{int(mes):02d}/{int(ano)}"


# ── Validacao e fechamento ─────────────────────────────────────────────

def _frame_vazio_final(df: Optional[pd.DataFrame]) -> pd.DataFrame:
    cols = list(df.columns) if df is not None else []
    for c in (COL_STATUS_FINAL, COL_CANCELADO_FECHAMENTO):
        if c not in cols:
            cols.append(c)
    return pd.DataFrame(columns=cols)


def _validar(df: pd.DataFrame, ano_macica: int) -> None:
    """Levanta ValueError em qualquer linha que nao se sabe contar."""
    faltando = [
        c for c in (COL_STATUS_MC, COL_REDIGITADA, "DATA_CADASTRO", "VALOR")
        if c not in df.columns
    ]
    if faltando:
        raise ValueError(
            f"Margem Complementar: colunas ausentes no frame: {faltando}"
        )

    status = df[COL_STATUS_MC]
    invalido = status.isna() | ~status.isin(STATUS_VALIDOS)
    if invalido.any():
        contagem = (
            status[invalido].astype(object).fillna("<nulo>")
            .value_counts().to_dict()
        )
        raise ValueError(
            "Margem Complementar: STATUS_MC fora de PAGO/CANCELADO/ABERTO "
            f"em {int(invalido.sum())} linha(s): {contagem}. LIQUIDADA ou "
            "status desconhecido nao e contado como aberto nem cancelado."
        )

    if df[COL_REDIGITADA].isna().any():
        raise ValueError(
            "Margem Complementar: REDIGITADA_TEMPORADA nula em "
            f"{int(df[COL_REDIGITADA].isna().sum())} linha(s) — sem a "
            "Regra C nao da para separar o cancelado liquido."
        )

    cad = pd.to_datetime(df["DATA_CADASTRO"])
    if cad.isna().any():
        raise ValueError(
            "Margem Complementar: DATA_CADASTRO nula em "
            f"{int(cad.isna().sum())} linha(s) — safra desconhecida."
        )
    inicio, fim = janela_temporada(ano_macica)
    fora = (cad.dt.date < inicio) | (cad.dt.date > fim)
    if fora.any():
        raise ValueError(
            f"Margem Complementar: {int(fora.sum())} linha(s) com "
            f"DATA_CADASTRO fora da {rotulo_temporada(ano_macica)} "
            f"({inicio:%d/%m/%Y} a {fim:%d/%m/%Y})."
        )


def aplicar_fechamento_temporada(
    df: Optional[pd.DataFrame],
    ano_macica: int,
    hoje: date,
) -> pd.DataFrame:
    """Copia do frame com `STATUS_FINAL` e `CANCELADO_POR_FECHAMENTO`.

    Valida o frame (ver "Falhar alto" no modulo). Com a temporada fechada
    na data de observacao (`hoje > 30/04/Y`), ABERTO vira CANCELADO em
    `STATUS_FINAL`; `STATUS_MC` (o observado no banco) e preservado. A
    Regra C (`REDIGITADA_TEMPORADA`) vale igual para esses cancelados.
    `VALOR` sai numerico (nulo -> 0) e `REDIGITADA_TEMPORADA` bool.
    Frame vazio/None -> frame vazio com as colunas novas.
    """
    if df is None or df.empty:
        return _frame_vazio_final(df)
    _validar(df, ano_macica)

    out = df.copy()
    out["VALOR"] = pd.to_numeric(out["VALOR"], errors="coerce").fillna(0.0)
    out["DATA_CADASTRO"] = pd.to_datetime(out["DATA_CADASTRO"])
    out[COL_REDIGITADA] = out[COL_REDIGITADA].astype(bool)
    fechar = temporada_fechada(ano_macica, hoje)
    vira_cancelado = (out[COL_STATUS_MC] == STATUS_ABERTO) & fechar
    out[COL_STATUS_FINAL] = out[COL_STATUS_MC].astype(object).where(
        ~vira_cancelado, STATUS_CANCELADO
    )
    out[COL_CANCELADO_FECHAMENTO] = vira_cancelado.astype(bool)
    return out


def _exigir_final(df: pd.DataFrame, nome: str) -> None:
    if COL_STATUS_FINAL not in df.columns:
        raise ValueError(
            f"{nome}: frame sem {COL_STATUS_FINAL} — aplique "
            "aplicar_fechamento_temporada antes."
        )


def _exigir_fechada(df: pd.DataFrame, nome: str) -> None:
    """A temporada de referencia precisa estar fechada (sem ABERTO)."""
    _exigir_final(df, nome)
    if (df[COL_STATUS_FINAL] == STATUS_ABERTO).any():
        raise ValueError(
            f"{nome}: a temporada de referencia ainda tem ABERTO — a "
            "conversao final so existe com a temporada fechada."
        )


# ── Assertividade de digitacao: proposta superada pelo mesmo consultor ─
#
# Decisao de 10/12/2026: o consultor que refaz a MC do mesmo cliente errou
# a digitacao anterior. Refeita por OUTRO consultor nao conta aqui — ja
# aparece como "possivel duplicidade". O casamento e pelo NOME do cliente
# (CHAVE_CLIENTE opaca da migration 161, sem CPF/beneficio na base):
# homonimos e cliente com mais de um beneficio podem gerar falso positivo,
# entao a marca e um indicio para conferencia, nao uma afirmacao.

def marcar_superadas_mesmo_consultor(df: pd.DataFrame) -> pd.DataFrame:
    """Copia do frame com `SUPERADA_MESMO_CONSULTOR` (bool).

    True = existe OUTRA proposta MC no frame, do mesmo cliente
    (`CHAVE_CLIENTE` igual e nao nula) e do mesmo consultor (`CONSULTOR`
    por `normalizar_nome`), que vem DEPOIS desta na ordem da Regra C
    (migration 160): `(DATA_CADASTRO, cancelado antes de vivo,
    CONTRATO_ID, ID)`, com o status do BANCO (`STATUS_MC`, como a 160) —
    nunca o `STATUS_FINAL` do fechamento. Qualquer status, dos dois lados.
    Sempre que a marca e True, a Regra C tambem marca a proposta
    (`REDIGITADA_TEMPORADA`): a ordem e a mesma, so a particao e menor.

    Chamar sobre a temporada INTEIRA, logo apos a carga — antes do RLS,
    dos filtros e de `aplicar_fechamento_temporada` (que a pagina aplica
    ja no recorte). A marca e propriedade da proposta: calculada num
    recorte, perderia a proposta posterior que ficou de fora (ex.: o
    consultor refez a MC em outra loja).

    Nunca casam: `CHAVE_CLIENTE` nula (cliente sem nome) e consultor
    nulo/vazio — nome ausente nao e "o mesmo consultor" (contrato de
    `normalizar_nome`). Nao loga nem devolve nada derivado da chave alem
    da propria marca.

    Levanta ValueError (frame com linhas): coluna de `COLS_MARCA_SUPERADA`
    ausente; `DATA_CADASTRO` ou `STATUS_MC` nulo numa linha que entra na
    comparacao (a ordem ficaria indefinida). Frame vazio/None -> frame
    vazio com a coluna (como `aplicar_fechamento_temporada`: sem linha,
    nao ha proposta a classificar errado). Nao muta a entrada.
    """
    nome = "marcar_superadas_mesmo_consultor"
    if df is None or df.empty:
        cols = list(df.columns) if df is not None else []
        out = pd.DataFrame(columns=cols) if df is None else df.copy()
        out[COL_SUPERADA] = pd.Series(dtype=bool)
        return out
    faltando = [c for c in COLS_MARCA_SUPERADA if c not in df.columns]
    if faltando:
        raise ValueError(
            f"{nome}: colunas ausentes no frame: {faltando} — sem elas nao "
            "da para dizer que nenhuma proposta foi superada."
        )

    out = df.copy()
    n = len(out)
    marca = np.zeros(n, dtype=bool)

    # Posicional (reset_index): o indice da entrada pode repetir.
    chave = out[COL_CHAVE_CLIENTE].astype("Int64").reset_index(drop=True)
    cons = normalizar_nome(out["CONSULTOR"]).reset_index(drop=True)
    cons = cons.where(cons.notna() & (cons != ""))
    elegivel = chave.notna() & cons.notna()
    if not elegivel.any():
        out[COL_SUPERADA] = marca
        return out

    # Dia, como a coluna DATE da 160 (hora nao desempata).
    cad = (
        pd.to_datetime(out["DATA_CADASTRO"]).dt.normalize()
        .reset_index(drop=True)
    )
    status = out[COL_STATUS_MC].reset_index(drop=True)
    sem_ordem = elegivel & (cad.isna() | status.isna())
    if sem_ordem.any():
        raise ValueError(
            f"{nome}: {int(sem_ordem.sum())} linha(s) com DATA_CADASTRO "
            "ou STATUS_MC nulo — a ordem da Regra C fica indefinida."
        )

    base = pd.DataFrame(
        {
            "pos": np.arange(n),
            "chave": chave,
            "cons": cons,
            "cad": cad,
            # False (cancelado) ordena antes de True (vivo): o cancelado
            # do dia vem antes da proposta viva do mesmo dia (160).
            "vivo": status != STATUS_CANCELADO,
            "contrato": out["CONTRATO_ID"].reset_index(drop=True),
            "id": out["ID"].reset_index(drop=True),
        }
    )[elegivel]
    base = base.sort_values(
        ["chave", "cons", "cad", "vivo", "contrato", "id"],
        na_position="last",
    )
    # cumcount de tras para frente: 0 = a ultima do par cliente+consultor;
    # > 0 = ha outra depois dela.
    depois = base.groupby(["chave", "cons"], sort=False).cumcount(
        ascending=False
    )
    marca[base["pos"].to_numpy()[(depois > 0).to_numpy()]] = True
    out[COL_SUPERADA] = marca
    return out


def _exigir_marca(df: pd.DataFrame, nome: str) -> None:
    """O funil exige a marca de superadas — nunca assume "nenhuma"."""
    if COL_SUPERADA not in df.columns:
        raise ValueError(
            f"{nome}: frame sem {COL_SUPERADA} — aplique "
            "marcar_superadas_mesmo_consultor na temporada INTEIRA, logo "
            "apos a carga (antes do RLS, dos filtros e do fechamento)."
        )
    nulos = df[COL_SUPERADA].isna()
    if nulos.any():
        raise ValueError(
            f"{nome}: {COL_SUPERADA} nula em {int(nulos.sum())} linha(s)."
        )


# ── Funil ──────────────────────────────────────────────────────────────

def _razao(num: float, den: float) -> Optional[float]:
    return float(num) / float(den) if den and den > 0 else None


def _indicadores(df: pd.DataFrame) -> pd.DataFrame:
    """Colunas 0/1 e valor por estado final (frame ja validado e marcado).

    Superada conta em qualquer status; `abertos_superados_*` e o
    subconjunto ainda ABERTO (`STATUS_FINAL`), so informativo — a
    superada aberta continua em `abertos_*` (decisao de 10/12/2026).
    """
    st = df[COL_STATUS_FINAL]
    redig = df[COL_REDIGITADA].astype(bool)
    sup = df[COL_SUPERADA].astype(bool)
    valor = pd.to_numeric(df["VALOR"], errors="coerce").fillna(0.0)
    pago = st == STATUS_PAGO
    canc = st == STATUS_CANCELADO
    canc_liq = canc & ~redig
    aberto = st == STATUS_ABERTO
    return pd.DataFrame(
        {
            "digitados_qtd": 1,
            "digitados_valor": valor,
            "pagos_qtd": pago.astype(int),
            "pagos_valor": valor.where(pago, 0.0),
            "cancelados_liq_qtd": canc_liq.astype(int),
            "cancelados_liq_valor": valor.where(canc_liq, 0.0),
            "cancelados_redig_qtd": (canc & redig).astype(int),
            "cancelados_redig_valor": valor.where(canc & redig, 0.0),
            "cancelados_fechamento_qtd": (
                df[COL_CANCELADO_FECHAMENTO].astype(bool).astype(int)
                if COL_CANCELADO_FECHAMENTO in df.columns else 0
            ),
            "abertos_qtd": aberto.astype(int),
            "abertos_valor": valor.where(aberto, 0.0),
            "superadas_qtd": sup.astype(int),
            "superadas_valor": valor.where(sup, 0.0),
            "abertos_superados_qtd": (aberto & sup).astype(int),
            "abertos_superados_valor": valor.where(aberto & sup, 0.0),
        },
        index=df.index,
    )


def _com_conversao(agg: pd.DataFrame) -> pd.DataFrame:
    """Razoes depois da agregacao (NaN sem base — nunca 0% inventado).

    Conversao = pagos / digitados; assertividade de digitacao = 1 -
    superadas_qtd / digitados_qtd, por proposta.
    """
    dq = agg["digitados_qtd"].astype(float)
    dv = agg["digitados_valor"].astype(float)
    agg["conversao_qtd"] = agg["pagos_qtd"] / dq.where(dq > 0)
    agg["conversao_valor"] = agg["pagos_valor"] / dv.where(dv > 0)
    agg["assertividade_digitacao"] = 1 - agg["superadas_qtd"] / dq.where(
        dq > 0
    )
    return agg


def totais_funil(df: Optional[pd.DataFrame]) -> Dict:
    """Funil da temporada inteira: chaves = `COLS_METRICAS`, nessa ordem.

    Somaveis (`COLS_METRICAS_SOMA`): int nas `_qtd`, float nas `_valor`.
    Razoes (`COLS_METRICAS_RAZAO`) `None` sem base: conversao_qtd/_valor
    = pagos / digitados; assertividade_digitacao = 1 - superadas_qtd /
    digitados_qtd. Invariantes, em quantidade e em valor:
    digitados_qtd = pagos_qtd + cancelados_liq_qtd +
    cancelados_redig_qtd + abertos_qtd; digitados_valor = pagos_valor +
    cancelados_liq_valor + cancelados_redig_valor + abertos_valor;
    abertos_superados_* <= abertos_*; superadas_* <= digitados_*.

    Frame nao vazio exige `STATUS_FINAL` e `SUPERADA_MESMO_CONSULTOR`
    (ValueError). Vazio/None -> somaveis 0 e razoes None.
    """
    if df is None or df.empty:
        tot = {c: 0 for c in COLS_METRICAS_SOMA}
        tot.update({c: None for c in COLS_METRICAS_RAZAO})
        return tot
    _exigir_final(df, "totais_funil")
    _exigir_marca(df, "totais_funil")
    s = _indicadores(df).sum()
    tot = {
        c: (int(s[c]) if c.endswith("_qtd") else float(s[c]))
        for c in COLS_METRICAS_SOMA
    }
    tot["conversao_qtd"] = _razao(tot["pagos_qtd"], tot["digitados_qtd"])
    tot["conversao_valor"] = _razao(
        tot["pagos_valor"], tot["digitados_valor"]
    )
    taxa_superadas = _razao(tot["superadas_qtd"], tot["digitados_qtd"])
    tot["assertividade_digitacao"] = (
        None if taxa_superadas is None else 1.0 - taxa_superadas
    )
    return {c: tot[c] for c in COLS_METRICAS}


def funil_por_safra(df: Optional[pd.DataFrame]) -> pd.DataFrame:
    """Funil por safra (mes de `DATA_CADASTRO`), ordem cronologica.

    Colunas `COLS_FUNIL`: `safra` (Timestamp do dia 1), `rotulo_safra`
    ("MM/AAAA") e `COLS_METRICAS`. Razoes NaN sem base. A linha de
    total e `totais_funil` (mesmas chaves). A superada conta na safra
    dela (a `DATA_CADASTRO` da propria proposta). Exige `STATUS_FINAL` e
    `SUPERADA_MESMO_CONSULTOR`.
    """
    if df is None or df.empty:
        return pd.DataFrame(columns=COLS_FUNIL)
    _exigir_final(df, "funil_por_safra")
    _exigir_marca(df, "funil_por_safra")
    ind = _indicadores(df)
    ind["safra"] = (
        pd.to_datetime(df["DATA_CADASTRO"]).dt.to_period("M").dt.to_timestamp()
    )
    agg = ind.groupby("safra", as_index=False).sum()
    agg = _com_conversao(agg).sort_values("safra")
    agg["rotulo_safra"] = [
        _rotulo_mes(s.year, s.month) for s in agg["safra"]
    ]
    return agg[COLS_FUNIL].reset_index(drop=True)


def quebra_temporada(
    df: Optional[pd.DataFrame],
    niveis: List[str],
) -> pd.DataFrame:
    """Funil agrupado por `niveis` (ex.: ["LOJA"], ["LOJA", "CONSULTOR"]).

    Colunas: `niveis` + `COLS_METRICAS`. Nulo no nivel ->
    "(Não Identificado)". Nao exclui ninguem (supervisor, Vai e Vem): o
    recorte e decisao de quem chama. Ordem: abertos_valor desc,
    digitados_qtd desc, niveis asc. A superada conta no grupo dela (loja/
    consultor da propria proposta) e a marca vem pronta do frame
    (calculada na temporada inteira): recortar nao muda quem e superada.
    Exige `STATUS_FINAL` e `SUPERADA_MESMO_CONSULTOR`.
    """
    cols = [*niveis, *COLS_METRICAS]
    if df is None or df.empty or any(n not in df.columns for n in niveis):
        return pd.DataFrame(columns=cols)
    _exigir_final(df, "quebra_temporada")
    _exigir_marca(df, "quebra_temporada")
    ind = _indicadores(df)
    for n in niveis:
        ind[n] = df[n].astype(object).where(df[n].notna(), NAO_IDENTIFICADO)
    agg = _com_conversao(ind.groupby(niveis, as_index=False).sum())
    agg = agg.sort_values(
        ["abertos_valor", "digitados_qtd", *niveis],
        ascending=[False, False, *([True] * len(niveis))],
    )
    return agg[cols].reset_index(drop=True)


# ── Duplicidade entre consultores/lojas e fila de averbacao ────────────
#
# Regra do banco: para cada cliente, a MC digitada PRIMEIRO tem a vez de
# averbar e pagar; se falhar, a proxima entra na fila. As flags vem
# prontas do banco (migration 161), calculadas sobre a ORGANIZACAO: no
# recorte de um consultor, a flag aponta que existe digitacao FORA do
# recorte — sem dizer qual consultor/loja (o nome do cliente nao sai do
# banco; CHAVE_CLIENTE e opaca e so serve para contar clientes).

def _preparar_duplicidade(
    df: pd.DataFrame,
    fechada: bool,
    nome: str,
) -> pd.DataFrame:
    """Valida as colunas da 161 e devolve os indicadores por linha.

    Colunas: `dup` (cliente com duplicidade), `disputa` (proposta VIVA de
    cliente em disputa ativa; False com a temporada fechada), `aberto`
    (STATUS_FINAL ABERTO), `posicao` (Int64, NA salvo quando exibivel —
    regra `FILA_SO_EM_DISPUTA`), `chave` e `valor`.

    Levanta ValueError (nunca assume "sem duplicidade"): coluna da 161
    ausente, flag nula, disputa sem duplicidade, duplicidade sem chave de
    cliente e `fechada` incoerente com o fechamento aplicado ao frame.

    Proposta viva no banco sem `POSICAO_FILA` so gera aviso no log (desde
    08/12/2026): a pagina nao exibe mais a posicao, entao ela nao pode
    derrubar os numeros. A posicao fica NA nessa linha.
    """
    _exigir_final(df, nome)
    faltando = [c for c in (*COLS_DUPLICIDADE_161, COL_STATUS_MC)
                if c not in df.columns]
    if faltando:
        raise ValueError(
            f"{nome}: colunas ausentes no frame: {faltando} — a "
            "duplicidade vem da migration 161; sem ela nao da para "
            "dizer que nao ha duplicidade."
        )
    for c in (COL_DUPLICIDADE, COL_DISPUTA):
        if df[c].isna().any():
            raise ValueError(
                f"{nome}: {c} nula em {int(df[c].isna().sum())} linha(s)."
            )

    dup = df[COL_DUPLICIDADE].astype(bool)
    disputa_cli = df[COL_DISPUTA].astype(bool)
    chave = df[COL_CHAVE_CLIENTE].astype("Int64")
    posicao = df[COL_POSICAO_FILA].astype("Int64")

    if (disputa_cli & ~dup).any():
        raise ValueError(
            f"{nome}: {int((disputa_cli & ~dup).sum())} linha(s) com "
            f"{COL_DISPUTA} sem {COL_DUPLICIDADE} — disputa ativa e "
            "subconjunto da duplicidade; frame incoerente."
        )
    if (dup & chave.isna()).any():
        raise ValueError(
            f"{nome}: {int((dup & chave.isna()).sum())} linha(s) com "
            f"{COL_DUPLICIDADE} e {COL_CHAVE_CLIENTE} nula — a contagem "
            "de clientes sairia errada."
        )
    viva_banco = df[COL_STATUS_MC] != STATUS_CANCELADO
    if (viva_banco & posicao.isna()).any():
        logger.warning(
            "%s: %d proposta(s) viva(s) no banco sem %s — posicao fica NA.",
            nome, int((viva_banco & posicao.isna()).sum()), COL_POSICAO_FILA,
        )

    st = df[COL_STATUS_FINAL]
    if fechada and (st == STATUS_ABERTO).any():
        raise ValueError(
            f"{nome}: fechada=True, mas o frame ainda tem ABERTO em "
            f"{COL_STATUS_FINAL} — fechamento nao aplicado ou data de "
            "observacao divergente."
        )
    if (
        not fechada
        and COL_CANCELADO_FECHAMENTO in df.columns
        and df[COL_CANCELADO_FECHAMENTO].astype(bool).any()
    ):
        raise ValueError(
            f"{nome}: fechada=False, mas o frame tem "
            f"{COL_CANCELADO_FECHAMENTO} — o fechamento ja foi aplicado."
        )

    # Viva = STATUS_FINAL (nao o observado): o ABERTO que o fechamento
    # cancelou sai da fila. Temporada fechada: nao ha mais fila.
    viva = st != STATUS_CANCELADO
    disputa = disputa_cli & viva & (not fechada)
    exibe = viva & (not fechada)
    if FILA_SO_EM_DISPUTA:
        exibe = exibe & disputa
    return pd.DataFrame(
        {
            "dup": dup,
            "disputa": disputa,
            "aberto": st == STATUS_ABERTO,
            "posicao": posicao.where(exibe, pd.NA).astype("Int64"),
            "chave": chave,
            "valor": pd.to_numeric(df["VALOR"], errors="coerce").fillna(0.0),
        },
        index=df.index,
    )


def totais_duplicidade(
    df_final: Optional[pd.DataFrame],
    fechada: bool,
) -> Dict:
    """Totais de duplicidade/disputa no escopo (frame pos-fechamento).

    Chaves:
      clientes_dup (int): clientes distintos (CHAVE_CLIENTE) com
        DUPLICIDADE_CLIENTE no escopo;
      propostas_dup (int) / valor_propostas_dup (float): propostas do
        escopo desses clientes — todas, inclusive canceladas;
      abertas_disputa (int) / valor_abertas_disputa (float): propostas
        STATUS_FINAL ABERTO com DISPUTA_ATIVA;
      clientes_disputa (int): clientes distintos dessas abertas.
    Temporada fechada (`fechada=True`): nao ha fila — as 3 chaves de
    disputa sao None (nunca 0). Frame vazio/None -> zeros (disputa None
    se fechada).
    """
    vazio_disputa = None if fechada else 0
    if df_final is None or df_final.empty:
        return {
            "clientes_dup": 0,
            "propostas_dup": 0,
            "valor_propostas_dup": 0.0,
            "clientes_disputa": vazio_disputa,
            "abertas_disputa": vazio_disputa,
            "valor_abertas_disputa": (
                None if fechada else 0.0
            ),
        }
    ind = _preparar_duplicidade(df_final, fechada, "totais_duplicidade")
    dup = ind[ind["dup"]]
    disp = ind[ind["disputa"] & ind["aberto"]]
    return {
        "clientes_dup": int(dup["chave"].nunique()),
        "propostas_dup": int(len(dup)),
        "valor_propostas_dup": float(dup["valor"].sum()),
        "clientes_disputa": None if fechada else int(disp["chave"].nunique()),
        "abertas_disputa": None if fechada else int(len(disp)),
        "valor_abertas_disputa": (
            None if fechada else float(disp["valor"].sum())
        ),
    }


def quebra_duplicidade(
    df_final: Optional[pd.DataFrame],
    niveis: List[str],
    fechada: bool,
) -> pd.DataFrame:
    """Duplicidade por `niveis` (ex.: ["LOJA"], ["LOJA", "CONSULTOR"]).

    Colunas: `niveis` + `COLS_QUEBRA_DUPLICIDADE`:
      propostas_dup_qtd (int64): propostas do grupo com DUPLICIDADE_CLIENTE;
      abertas_disputa_qtd (Int64): ABERTO com DISPUTA_ATIVA; NA em todas
        as linhas com a temporada fechada.
    Uma linha por grupo presente no frame (inclusive com zero) — feita
    para juntar a `quebra_temporada` pelos mesmos `niveis` (mesmo
    tratamento de nulo -> "(Não Identificado)"). Ordem: niveis asc.
    Frame vazio/None ou nivel ausente -> frame vazio com as colunas
    (como `quebra_temporada`).
    """
    cols = [*niveis, *COLS_QUEBRA_DUPLICIDADE]
    if df_final is None or df_final.empty or any(
        n not in df_final.columns for n in niveis
    ):
        return pd.DataFrame(columns=cols)
    ind = _preparar_duplicidade(df_final, fechada, "quebra_duplicidade")
    base = pd.DataFrame(
        {
            "propostas_dup_qtd": ind["dup"].astype(int),
            "abertas_disputa_qtd": (ind["disputa"] & ind["aberto"]).astype(int),
        },
        index=df_final.index,
    )
    for n in niveis:
        base[n] = df_final[n].astype(object).where(
            df_final[n].notna(), NAO_IDENTIFICADO
        )
    agg = base.groupby(niveis, as_index=False).sum()
    agg["propostas_dup_qtd"] = agg["propostas_dup_qtd"].astype("int64")
    agg["abertas_disputa_qtd"] = agg["abertas_disputa_qtd"].astype("Int64")
    if fechada:
        agg["abertas_disputa_qtd"] = pd.array(
            [pd.NA] * len(agg), dtype="Int64"
        )
    agg = agg.sort_values(niveis)
    return agg[cols].reset_index(drop=True)


def lista_propostas_temporada(
    df_final: Optional[pd.DataFrame],
    fechada: bool,
    somente_duplicidade: bool = False,
) -> pd.DataFrame:
    """Propostas MC do escopo, prontas para exibir (`COLS_LISTA_PROPOSTAS`).

    Nunca inclui ID, CONTRATO_ID nem CHAVE_CLIENTE, e a ordem nao agrupa
    por cliente (agrupar revelaria, numa visao de gerente, qual e a outra
    digitacao). Colunas:
      DATA_CADASTRO, NUM_PROPOSTA, LOJA, CONSULTOR, VALOR, STATUS_FINAL;
      DUPLICIDADE_CLIENTE (bool): o cliente tem MC de outro consultor ou
        outra loja na temporada (em toda a organizacao, inclusive
        canceladas);
      DISPUTA_ATIVA (boolean): ESTA proposta esta viva (STATUS_FINAL <>
        CANCELADO) e o cliente tem outra viva de outro consultor/loja; NA
        em todas as linhas com a temporada fechada;
      POSICAO_FILA_EXIBIDA (Int64): posicao INDICATIVA na fila do cliente
        (1 = vez de averbar); NA salvo proposta viva + temporada aberta
        (+ disputa ativa, com `FILA_SO_EM_DISPUTA`).
    Ordem: disputa ativa primeiro, depois duplicidade, depois
    DATA_CADASTRO desc, NUM_PROPOSTA asc. `somente_duplicidade=True`
    filtra as linhas com DUPLICIDADE_CLIENTE. Frame vazio/None -> frame
    vazio com as colunas.
    """
    if df_final is None or df_final.empty:
        return pd.DataFrame(columns=COLS_LISTA_PROPOSTAS)
    ind = _preparar_duplicidade(
        df_final, fechada, "lista_propostas_temporada"
    )
    faltando = [
        c for c in COLS_LISTA_PROPOSTAS[:6] if c not in df_final.columns
    ]
    if faltando:
        raise ValueError(
            f"lista_propostas_temporada: colunas ausentes: {faltando}"
        )
    out = df_final[COLS_LISTA_PROPOSTAS[:6]].copy()
    out["DATA_CADASTRO"] = pd.to_datetime(out["DATA_CADASTRO"])
    out["VALOR"] = ind["valor"]
    out[COL_DUPLICIDADE] = ind["dup"].astype(bool)
    out[COL_DISPUTA] = ind["disputa"].astype("boolean")
    if fechada:
        out[COL_DISPUTA] = pd.array([pd.NA] * len(out), dtype="boolean")
    out[COL_POSICAO_EXIBIDA] = ind["posicao"]
    if somente_duplicidade:
        out = out[out[COL_DUPLICIDADE]]
    out = out.assign(
        _disp=ind.loc[out.index, "disputa"].astype(int),
        _dup=out[COL_DUPLICIDADE].astype(int),
    ).sort_values(
        ["_disp", "_dup", "DATA_CADASTRO", "NUM_PROPOSTA"],
        ascending=[False, False, False, True],
        kind="mergesort",
    )
    return out[COLS_LISTA_PROPOSTAS].reset_index(drop=True)


# ── Comparativo com a temporada anterior ───────────────────────────────

def _ordem_mes_temporada(mes: int) -> int:
    """out=0, nov=1, ..., abr=6 (meses fora da janela vao para o fim)."""
    return (mes - _MES_INICIO) % 12


def _digitados_por_mes(df: pd.DataFrame, corte: date) -> pd.DataFrame:
    """qtd/valor digitados ate `corte` (inclusive), por mes do ano."""
    vazio = pd.DataFrame(
        {
            "mes_safra": pd.Series(dtype="int64"),
            "qtd": pd.Series(dtype="int64"),
            "valor": pd.Series(dtype="float64"),
        }
    )
    if df is None or df.empty:
        return vazio
    cad = pd.to_datetime(df["DATA_CADASTRO"])
    m = cad.dt.date <= corte
    if not m.any():
        return vazio
    base = pd.DataFrame(
        {
            "mes_safra": cad[m].dt.month.astype(int),
            "qtd": 1,
            "valor": pd.to_numeric(df.loc[m, "VALOR"], errors="coerce")
            .fillna(0.0),
        }
    )
    return base.groupby("mes_safra", as_index=False).sum()


def comparativo_temporadas(
    df_atual: Optional[pd.DataFrame],
    df_anterior: Optional[pd.DataFrame],
    ano_macica: int,
    hoje: date,
) -> Dict:
    """Temporada Y x temporada Y-1, no MESMO escopo (frames pos-fechamento).

    Digitacao acumulada ate a mesma data relativa: corte_atual =
    min(hoje, 30/04/Y); corte_anterior = mesma data um ano antes (07/12/2026
    <-> 07/12/2025). Status point-in-time da anterior NAO e comparado: nao
    ha historico de status, so o de hoje (da anterior, ja fechada). A
    conversao da anterior e a FINAL (temporada fechada). A anterior passa
    pelo funil, entao precisa de `SUPERADA_MESMO_CONSULTOR` (marcada na
    temporada inteira dela, antes do recorte) — ValueError sem a coluna.

    Retorna dict:
      corte_atual, corte_anterior (date);
      digitados_atual_qtd/_valor, digitados_anterior_qtd/_valor;
      variacao_qtd/_valor (atual/anterior - 1; None sem base anterior);
      conversao_anterior_qtd/_valor (final, None sem base);
      por_safra: DataFrame `COLS_COMPARATIVO_SAFRA`, ordem out..abr, so
        meses com digitacao em alguma das duas (digitados ate o corte;
        conversao_anterior = final da safra inteira, NaN sem base).
    """
    corte_atual = min(hoje, janela_temporada(ano_macica)[1])
    corte_anterior = _mesma_data_ano_anterior(corte_atual)

    tem_anterior = df_anterior is not None and not df_anterior.empty
    if tem_anterior:
        _exigir_fechada(df_anterior, "comparativo_temporadas")

    atual = _digitados_por_mes(df_atual, corte_atual)
    anterior = _digitados_por_mes(df_anterior, corte_anterior)

    funil_ant = funil_por_safra(df_anterior)
    conv_ant = pd.DataFrame(
        {
            "mes_safra": pd.Series(
                [s.month for s in funil_ant["safra"]], dtype="int64"
            ),
            "conversao_anterior_qtd": (
                funil_ant["conversao_qtd"].astype(float).to_numpy()
            ),
            "conversao_anterior_valor": (
                funil_ant["conversao_valor"].astype(float).to_numpy()
            ),
        }
    )

    por_safra = (
        atual.rename(
            columns={"qtd": "digitados_atual_qtd",
                     "valor": "digitados_atual_valor"}
        )
        .merge(
            anterior.rename(
                columns={"qtd": "digitados_anterior_qtd",
                         "valor": "digitados_anterior_valor"}
            ),
            on="mes_safra",
            how="outer",
        )
        .merge(conv_ant, on="mes_safra", how="left")
    )
    for c in ("digitados_atual_qtd", "digitados_anterior_qtd"):
        por_safra[c] = por_safra[c].fillna(0).astype(int)
    for c in ("digitados_atual_valor", "digitados_anterior_valor"):
        por_safra[c] = por_safra[c].fillna(0.0).astype(float)
    por_safra["mes_safra"] = por_safra["mes_safra"].astype(int)
    ano_ini = ano_macica - 1
    por_safra["rotulo_safra_atual"] = [
        _rotulo_mes(ano_ini if m >= _MES_INICIO else ano_macica, m)
        for m in por_safra["mes_safra"]
    ]
    por_safra["rotulo_safra_anterior"] = [
        _rotulo_mes(ano_ini - 1 if m >= _MES_INICIO else ano_macica - 1, m)
        for m in por_safra["mes_safra"]
    ]
    por_safra = (
        por_safra.assign(
            _ordem=por_safra["mes_safra"].map(_ordem_mes_temporada)
        )
        .sort_values("_ordem")
        .reindex(columns=COLS_COMPARATIVO_SAFRA)
        .reset_index(drop=True)
    )

    dq_at = int(atual["qtd"].sum()) if not atual.empty else 0
    dv_at = float(atual["valor"].sum()) if not atual.empty else 0.0
    dq_an = int(anterior["qtd"].sum()) if not anterior.empty else 0
    dv_an = float(anterior["valor"].sum()) if not anterior.empty else 0.0
    tot_ant = totais_funil(df_anterior)

    def _var(a: float, b: float) -> Optional[float]:
        return a / b - 1 if b > 0 else None

    return {
        "corte_atual": corte_atual,
        "corte_anterior": corte_anterior,
        "digitados_atual_qtd": dq_at,
        "digitados_atual_valor": dv_at,
        "digitados_anterior_qtd": dq_an,
        "digitados_anterior_valor": dv_an,
        "variacao_qtd": _var(dq_at, dq_an),
        "variacao_valor": _var(dv_at, dv_an),
        "conversao_anterior_qtd": tot_ant["conversao_qtd"],
        "conversao_anterior_valor": tot_ant["conversao_valor"],
        "por_safra": por_safra,
    }


# ── Previsao de pagamentos ─────────────────────────────────────────────

def _balde_pagamento(ano: int, mes: int, ano_macica: int) -> str:
    """Balde do mes de pagamento relativo ao ano Y da macica."""
    if (ano, mes) < (ano_macica, 1):
        return BALDE_ATE_DEZ
    if (ano, mes) == (ano_macica, 1):
        return BALDE_JAN
    if (ano, mes) == (ano_macica, 2):
        return BALDE_FEV
    if (ano, mes) <= (ano_macica, 4):
        return BALDE_MAR_ABR
    return BALDE_MAI_EM_DIANTE


def _rotulo_balde(balde: str, ano_macica: int) -> str:
    return {
        BALDE_ATE_DEZ: f"até 12/{ano_macica - 1}",
        BALDE_JAN: f"01/{ano_macica}",
        BALDE_FEV: f"02/{ano_macica}",
        BALDE_MAR_ABR: f"03–04/{ano_macica}",
        BALDE_MAI_EM_DIANTE: f"05/{ano_macica} em diante",
    }[balde]


def _curva_pagamento(
    df_anterior: pd.DataFrame,
    ano_macica_anterior: int,
    corte_anterior: date,
) -> Optional[pd.DataFrame]:
    """Fracao (qtd e valor) dos pagos da anterior APOS o corte, por balde.

    Condicional ao corte: o que ainda falta pagar hoje se distribui como
    o que a anterior pagou depois da mesma data. None sem pago apos o corte.
    """
    pagos = df_anterior[df_anterior[COL_STATUS_FINAL] == STATUS_PAGO]
    dt = pd.to_datetime(pagos["DATA_STATUS_PAGAMENTO"])
    if dt.isna().any():
        raise ValueError(
            "prever_pagamentos: PAGO sem DATA_STATUS_PAGAMENTO na temporada "
            f"de referencia ({int(dt.isna().sum())} linha(s)) — a curva de "
            "pagamento nao pode ser montada."
        )
    m = dt.dt.date > corte_anterior
    if not m.any():
        return None
    base = pd.DataFrame(
        {
            "balde": [
                _balde_pagamento(d.year, d.month, ano_macica_anterior)
                for d in dt[m]
            ],
            "qtd": 1,
            "valor": pd.to_numeric(pagos.loc[m, "VALOR"], errors="coerce")
            .fillna(0.0),
        }
    )
    agg = base.groupby("balde").sum().reindex(BALDES_PAGAMENTO, fill_value=0)
    tq = float(agg["qtd"].sum())
    tv = float(agg["valor"].sum())
    curva = pd.DataFrame(
        {
            "balde": list(BALDES_PAGAMENTO),
            "fracao_qtd": (agg["qtd"] / tq).to_numpy(),
            # Sem valor pago (tudo R$ 0) a curva de valor cai na de qtd.
            "fracao_valor": (
                (agg["valor"] / tv) if tv > 0 else (agg["qtd"] / tq)
            ).to_numpy(),
        }
    )
    return curva


def prever_pagamentos(
    df_atual: Optional[pd.DataFrame],
    df_anterior_org: Optional[pd.DataFrame],
    ano_macica: int,
    hoje: date,
) -> Optional[Dict]:
    """Faixa de pagamentos que a temporada Y ainda deve ter no escopo.

    `df_atual`: temporada Y no escopo do usuario (pos-RLS, pos-fechamento).
    `df_anterior_org`: temporada Y-1 da ORGANIZACAO inteira (sem recorte),
    pos-fechamento — so agregados saem daqui. Os dois passam pelo funil e
    precisam de `SUPERADA_MESMO_CONSULTOR` (ValueError sem a coluna); a
    previsao nao usa as superadas — a aberta superada segue nos abertos e
    na previsao (decisao de 10/12/2026).

    Formula (qtd; valor identico com somas de VALOR):
      c_s     = conversao final da safra de mesmo mes na anterior, se ela
                teve >= VOLUME_MINIMO_SAFRA digitados; senao a conversao
                total da anterior.
      c_min/c_max = min/max das conversoes das safras relevantes.
      esperado_central = sum_s d_s * c_s; esperado_min/max = sum_s d_s *
                c_min/c_max (d_s = digitados do escopo na safra s), com
                min <= central <= max garantido.
      restante_x = clamp(esperado_x - pagos_atuais, 0, abertos_atuais).
      final_x    = pagos_atuais + restante_x.
      por_mes_pagamento: restante_x * fracao do balde, a fracao vindo dos
                pagos da anterior com DATA_STATUS_PAGAMENTO apos a mesma
                data um ano antes (curva condicional ao que ja passou).

    Retorna None quando nao ha base: anterior vazia ou com menos de
    SAFRAS_MINIMAS_FAIXA safras relevantes (a UI mostra "sem base", nunca
    zero). Dict:
      restante_qtd_min/_central/_max, restante_valor_min/_central/_max,
      final_qtd_min/_central/_max, final_valor_min/_central/_max (float;
        a UI mostra a FAIXA min–max, o central nao e exibido sozinho);
      pagos_qtd, pagos_valor, abertos_qtd, abertos_valor (escopo, hoje);
      conversao_ref_qtd_min/_max, conversao_ref_valor_min/_max,
      conversao_ref_qtd_total, conversao_ref_valor_total (anterior, org);
      safras_base: list[str] rotulos das safras relevantes;
      por_mes_pagamento: DataFrame `COLS_DISTRIBUICAO` (baldes com fracao
        > 0; vazio se nao ha restante a distribuir ou curva).
    """
    if df_anterior_org is None or df_anterior_org.empty:
        return None
    _exigir_fechada(df_anterior_org, "prever_pagamentos")
    if df_atual is not None and not df_atual.empty:
        _exigir_final(df_atual, "prever_pagamentos")

    funil_ant = funil_por_safra(df_anterior_org)
    tot_ant = totais_funil(df_anterior_org)
    relevantes = funil_ant[funil_ant["digitados_qtd"] >= VOLUME_MINIMO_SAFRA]
    if len(relevantes) < SAFRAS_MINIMAS_FAIXA:
        return None

    conv_mes_q = {
        s.month: float(c)
        for s, c in zip(relevantes["safra"], relevantes["conversao_qtd"])
    }
    cq_tot = tot_ant["conversao_qtd"]
    # Conversao em R$ de reserva: a total da anterior ou, sem valor
    # nenhum na base, a de qtd. Definida ANTES de conv_mes_v para que a
    # safra sem valor caia nela (e nao em None -> TypeError adiante).
    cv_tot = (
        tot_ant["conversao_valor"]
        if tot_ant["conversao_valor"] is not None else cq_tot
    )
    conv_mes_v = {
        s.month: (float(c) if pd.notna(c) else cv_tot)
        for s, c in zip(relevantes["safra"], relevantes["conversao_valor"])
    }
    cq_min = float(relevantes["conversao_qtd"].min())
    cq_max = float(relevantes["conversao_qtd"].max())
    cv_rel = relevantes["conversao_valor"].dropna()
    cv_min = float(cv_rel.min()) if not cv_rel.empty else cv_tot
    cv_max = float(cv_rel.max()) if not cv_rel.empty else cv_tot

    funil_at = funil_por_safra(df_atual)
    tot_at = totais_funil(df_atual)
    meses = [s.month for s in funil_at["safra"]]
    dq = funil_at["digitados_qtd"].astype(float).tolist()
    dv = funil_at["digitados_valor"].astype(float).tolist()

    esp_q_c = sum(d * conv_mes_q.get(m, cq_tot) for d, m in zip(dq, meses))
    esp_v_c = sum(d * conv_mes_v.get(m, cv_tot) for d, m in zip(dv, meses))
    esp_q = (
        min(sum(dq) * cq_min, esp_q_c), esp_q_c, max(sum(dq) * cq_max, esp_q_c)
    )
    esp_v = (
        min(sum(dv) * cv_min, esp_v_c), esp_v_c, max(sum(dv) * cv_max, esp_v_c)
    )

    pq, pv = float(tot_at["pagos_qtd"]), float(tot_at["pagos_valor"])
    aq, av = float(tot_at["abertos_qtd"]), float(tot_at["abertos_valor"])

    def _clamp(x: float, teto: float) -> float:
        return min(max(x, 0.0), teto)

    rq = tuple(_clamp(e - pq, aq) for e in esp_q)
    rv = tuple(_clamp(e - pv, av) for e in esp_v)

    corte_atual = min(hoje, janela_temporada(ano_macica)[1])
    curva = _curva_pagamento(
        df_anterior_org, ano_macica - 1, _mesma_data_ano_anterior(corte_atual)
    )
    if curva is None or rq[2] <= 0:
        dist = pd.DataFrame(columns=COLS_DISTRIBUICAO)
    else:
        curva = curva[(curva["fracao_qtd"] > 0) | (curva["fracao_valor"] > 0)]
        dist = curva.assign(
            rotulo=[_rotulo_balde(b, ano_macica) for b in curva["balde"]],
            qtd_min=curva["fracao_qtd"] * rq[0],
            qtd_central=curva["fracao_qtd"] * rq[1],
            qtd_max=curva["fracao_qtd"] * rq[2],
            valor_min=curva["fracao_valor"] * rv[0],
            valor_central=curva["fracao_valor"] * rv[1],
            valor_max=curva["fracao_valor"] * rv[2],
        )[COLS_DISTRIBUICAO].reset_index(drop=True)

    return {
        "restante_qtd_min": rq[0],
        "restante_qtd_central": rq[1],
        "restante_qtd_max": rq[2],
        "restante_valor_min": rv[0],
        "restante_valor_central": rv[1],
        "restante_valor_max": rv[2],
        "final_qtd_min": pq + rq[0],
        "final_qtd_central": pq + rq[1],
        "final_qtd_max": pq + rq[2],
        "final_valor_min": pv + rv[0],
        "final_valor_central": pv + rv[1],
        "final_valor_max": pv + rv[2],
        "pagos_qtd": int(pq),
        "pagos_valor": pv,
        "abertos_qtd": int(aq),
        "abertos_valor": av,
        "conversao_ref_qtd_min": cq_min,
        "conversao_ref_qtd_max": cq_max,
        "conversao_ref_valor_min": cv_min,
        "conversao_ref_valor_max": cv_max,
        "conversao_ref_qtd_total": cq_tot,
        "conversao_ref_valor_total": cv_tot,
        "safras_base": list(relevantes["rotulo_safra"]),
        "por_mes_pagamento": dist,
    }
