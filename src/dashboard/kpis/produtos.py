"""
KPIs e distribuicoes por grupo de produto.

Guarda tambem a dimensao derivada ``PRODUTO_DETALHADO``, que desmembra o
grupo ``PACK`` nas suas tres categorias. Superficies que comparam valor
x META continuam agrupando por ``grupo_dashboard`` (a meta
``FGTS_ANT_BENEF_13`` e conjunta — nao existe alvo por categoria).
"""

from collections.abc import Sequence
from typing import Optional

import pandas as pd

from src.config.settings import (  # noqa: F401  (PACK_SPLIT_LABELS reexportado)
    NOMES_DISPLAY_PRODUTO,
    PACK_SPLIT_LABELS,
)
from src.dashboard.kpis.gerais import (
    COL_FLAG_MARGEM_COMPLEMENTAR,
    mascara_margem_complementar,
    mascaras_aceleradores,
    contar_consultores,
    excluir_supervisores,
)
from src.shared.dias_uteis import calcular_dias_uteis
from src.shared.texto import normalizar_rotulo

# Nome da coluna derivada que substitui ``grupo_dashboard`` nas visoes
# sem meta (listagens, rankings, distribuicao, detalhe dos cards).
COL_PRODUTO_DETALHADO = "PRODUTO_DETALHADO"

# Bancos aceitos pelo preset "BMG/Help". Valores JA normalizados
# (strip + upper) — a comparacao canoniza a coluna antes do ``isin``.
#
# Duplicado de ``src/dashboard/tabs/produtos.py`` (``_BANCOS_BMG_HELP``,
# origem da lista) **de proposito**: importar de la criaria import
# cruzado UI -> KPI, invertendo a direcao de dependencia entre as
# camadas. Se a lista mudar, mudar nos dois lugares. Ver
# ``docs/agents/business-rules.md`` § 'Flag "Somente BMG/Help"'.
_BANCOS_BMG_HELP = ("BMG", "BANCO BMG", "HELP", "BANCO HELP")

# Aliases canonicos de ``BANCO``. Chaves JA normalizadas (strip+upper).
# A base nao e uniforme: o mesmo banco chega com e sem o prefixo
# "BANCO ", com e sem acento, com e sem o sufixo " BANK". Sem canonizar,
# um seletor por banco listaria "BMG" e "BANCO BMG" como duas opcoes
# que partem o mesmo banco ao meio.
#
# So entram equivalencias JA declaradas no codebase: BMG/HELP vem de
# :data:`_BANCOS_BMG_HELP`; C6 e Itau vem de ``_PORTAB_BANCO_TO_CONSIG``
# (``src/dashboard/loaders.py``). ``ITAU-360`` fica **de fora de
# proposito** — e um canal proprio na base, nao um alias de ``ITAU``, e
# fundir os dois seria decisao de negocio, nao de normalizacao.
_BANCO_ALIAS = {
    "BANCO BMG": "BMG",
    "BANCO HELP": "HELP",
    "C6 BANK": "C6",
    "BANCO C6": "C6",
    "BANCO ITAU": "ITAU",
    "BANCO ITAÚ": "ITAU",
    "ITAÚ": "ITAU",
}


def adicionar_produto_detalhado(df: pd.DataFrame) -> pd.DataFrame:
    """Acrescenta ``PRODUTO_DETALHADO`` desmembrando o grupo 'PACK'.

    Para cada linha: se ``categoria_codigo`` pertence ao PACK
    (``PACK_SPLIT_LABELS``), usa o rotulo granular (FGTS / ANT. DE
    BENEF. / CNC 13º); caso contrario mantem o ``grupo_dashboard``
    (aplicando ``NOMES_DISPLAY_PRODUTO`` como rede de seguranca para
    qualquer 'PACK' residual que nao tenha caido no split). Copia
    defensiva.

    Se faltar ``grupo_dashboard``, devolve o df inalterado (os
    consumidores fazem fallback para ``grupo_dashboard`` quando a coluna
    nao existe).
    """
    if df.empty or "grupo_dashboard" not in df.columns:
        return df
    out = df.copy()
    base = out["grupo_dashboard"].replace(NOMES_DISPLAY_PRODUTO)
    if "categoria_codigo" in out.columns:
        granular = out["categoria_codigo"].map(PACK_SPLIT_LABELS)
        out[COL_PRODUTO_DETALHADO] = granular.fillna(base)
    else:
        out[COL_PRODUTO_DETALHADO] = base
    return out


# Rotulo proprio da Portabilidade nas visoes por PRODUTO_DETALHADO que a
# separam do consignado Novo/Refin (detalhe Em Analise e Distribuicao).
ROTULO_PORTABILIDADE = "PORTABILIDADE"


def separar_portabilidade(df: pd.DataFrame) -> pd.DataFrame:
    """Rotula a Portabilidade como coluna propria em ``PRODUTO_DETALHADO``.

    A categoria ``PORTABILIDADE`` tem ``grupo_dashboard = CONSIGNADO`` e
    por isso somava na mesma coluna do consignado Novo/Refin. Aqui as
    linhas com ``categoria_codigo == 'PORTABILIDADE'`` passam a
    ``PORTABILIDADE``; o restante do consignado continua ``CONSIGNADO``.
    Espera o df ja passado por ``adicionar_produto_detalhado``. Copia
    defensiva; sem ``categoria_codigo`` ou sem ``PRODUTO_DETALHADO``
    devolve copia inalterada.
    """
    out = df.copy()
    if (
        "categoria_codigo" not in out.columns
        or COL_PRODUTO_DETALHADO not in out.columns
    ):
        return out
    mask = out["categoria_codigo"] == "PORTABILIDADE"
    out.loc[mask, COL_PRODUTO_DETALHADO] = ROTULO_PORTABILIDADE
    return out


# Rotulo proprio da Margem Complementar nos quadros por PRODUTO_DETALHADO
# que a separam do consignado (Digitacao do Ultimo Dia, Analise por
# Produto, Cancelados por Produto). Nao colide com nenhum valor que
# ``PRODUTO_DETALHADO`` assume hoje: ``grupo_dashboard`` (CNC, SAQUE, CLT,
# CONSIGNADO, PACK), ``PACK_SPLIT_LABELS`` (FGTS, ANT. DE BENEF., CNC
# 13º), ``PACK_LABEL_AGREGADO``, ``ROTULO_PORTABILIDADE`` nem os
# ``tipo`` de produto em maiusculas de ``rotular_produto_sem_grupo``
# (nenhum contem "MARGEM" — conferido na base em 07/12/2026). O ponto
# final abreviado o distingue de qualquer subtipo/tipo cru.
ROTULO_MARGEM_COMPLEMENTAR = "MARGEM COMPL."

# Valor de ``PRODUTO_DETALHADO`` de onde a MC sai. ``grupo_dashboard`` da
# categoria CONSIG_BMG (database/schema.sql); sem renomeacao em
# ``NOMES_DISPLAY_PRODUTO``.
_ROTULO_CONSIGNADO = "CONSIGNADO"


def separar_margem_complementar(df: pd.DataFrame) -> pd.DataFrame:
    """Rotula a Margem Complementar como coluna propria em ``PRODUTO_DETALHADO``.

    Irma de :func:`separar_portabilidade`, mesmo contrato: espera o df ja
    passado por ``adicionar_produto_detalhado``; copia defensiva; sem
    ``PRODUTO_DETALHADO`` ou sem criterio de MC (coluna ``SUBTIPO`` ou
    flag ``eh_margem_complementar`` — ver
    :func:`~src.dashboard.kpis.gerais.mascara_margem_complementar`)
    devolve copia inalterada.

    So linhas hoje rotuladas ``CONSIGNADO`` passam a
    ``MARGEM COMPL.``: a MC "sai do CONSIGNADO" e nunca e puxada de
    outro grupo. **Portabilidade tem precedencia**: linha com
    ``categoria_codigo == 'PORTABILIDADE'`` fica de fora mesmo que seja
    MC, e uma linha ja rotulada ``PORTABILIDADE`` nao e ``CONSIGNADO``
    — entao a ordem de chamada das duas funcoes nao muda o resultado.

    Uso restrito aos quadros por produto sem meta. Metas e pontuacao
    **nao** mudam: MC segue em CONSIGNADO em toda visao que compara com
    meta (ver business-rules.md § "Margem Complementar (temporada)").
    """
    out = df.copy()
    if COL_PRODUTO_DETALHADO not in out.columns or not (
        "SUBTIPO" in out.columns or COL_FLAG_MARGEM_COMPLEMENTAR in out.columns
    ):
        return out
    mask = mascara_margem_complementar(out) & (
        out[COL_PRODUTO_DETALHADO] == _ROTULO_CONSIGNADO
    )
    if "categoria_codigo" in out.columns:
        mask &= out["categoria_codigo"] != "PORTABILIDADE"
    out.loc[mask, COL_PRODUTO_DETALHADO] = ROTULO_MARGEM_COMPLEMENTAR
    return out


def calcular_kpis_por_produto(
    df: pd.DataFrame,
    df_metas_produto: pd.DataFrame,
    categorias: pd.DataFrame,
    ano: int,
    mes: int,
    dia_atual: Optional[int] = None,
    df_supervisores: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """Calcula KPIs por grupo de produto do dashboard."""
    du_total, du_dec, du_rest = calcular_dias_uteis(ano, mes, dia_atual)

    num_consultores = contar_consultores(df, df_supervisores)

    # Grupos do dashboard vindos do banco
    grupos = (
        categorias[categorias["grupo_dashboard"].notna()]["grupo_dashboard"]
        .unique()
        .tolist()
    )

    # Mapeamento grupo_dashboard → grupo_meta
    grupo_meta_map = (
        categorias[categorias["grupo_dashboard"].notna()]
        .groupby("grupo_dashboard")["grupo_meta"]
        .first()
        .to_dict()
    )

    dados = []
    for grupo in sorted(grupos):
        df_grupo = df[df["grupo_dashboard"] == grupo].copy()

        valor = df_grupo["VALOR"].sum()
        quantidade = len(df_grupo[df_grupo["VALOR"] > 0])

        # Buscar meta por grupo_meta
        meta_key = grupo_meta_map.get(grupo, grupo)
        meta_total = 0
        if not df_metas_produto.empty and meta_key in df_metas_produto.columns:
            meta_total = (
                pd.to_numeric(
                    df_metas_produto[meta_key],
                    errors="coerce",
                )
                .fillna(0)
                .sum()
            )

        perc_ating = (valor / meta_total * 100) if meta_total > 0 else 0
        media_du = valor / du_dec if du_dec > 0 else 0
        meta_diaria = meta_total / du_total if du_total > 0 else 0
        gap = max(0, meta_total - valor)
        meta_diaria_rest = gap / du_rest if du_rest > 0 else 0
        ticket = valor / quantidade if quantidade > 0 else 0
        projecao = media_du * du_total
        perc_proj = (projecao / meta_total * 100) if meta_total > 0 else 0
        valor_medio_cons = valor / num_consultores if num_consultores > 0 else 0

        dados.append(
            {
                "Produto": grupo,
                "Valor": valor,
                "Meta": meta_total,
                "Meta Diária": meta_diaria,
                "Meta Diária Restante": meta_diaria_rest,
                "% Atingimento": perc_ating,
                "Quantidade": quantidade,
                "Ticket Médio": ticket,
                "Valor Médio/Consultor": valor_medio_cons,
                "Média DU": media_du,
                "Projeção": projecao,
                "% Projeção": perc_proj,
            }
        )

    return pd.DataFrame(dados)


def canonizar_banco(valor) -> str:
    """Forma canonica de um valor cru de ``BANCO`` (strip+upper+alias).

    Valor desconhecido volta apenas normalizado — canonizar nunca
    descarta banco, so funde variantes declaradas em
    :data:`_BANCO_ALIAS`.
    """
    norm = str(valor).strip().upper()
    return _BANCO_ALIAS.get(norm, norm)


# Preset "BMG/Help" na forma canonica ("BMG", "HELP"). **Derivado** de
# :data:`_BANCOS_BMG_HELP` em vez de escrito a mao para que a lista-fonte
# continue literalmente identica a de ``src/dashboard/tabs/produtos.py``
# — a nota de sincronizacao entre os dois arquivos so vale se ninguem
# reescrever a tupla numa forma diferente.
BANCOS_BMG_HELP = tuple(sorted({canonizar_banco(b) for b in _BANCOS_BMG_HELP}))


def opcoes_banco(df: pd.DataFrame) -> list[str]:
    """Bancos canonicos distintos presentes em ``df``, ordenados.

    Alimenta o seletor de banco da Distribuicao de Produtos. Nulo e
    vazio ficam de fora (mesma regra de ``_opcoes_coluna`` em
    ``src/dashboard/tabs/analiticos.py``). Sem coluna ``BANCO``, devolve
    lista vazia — o seletor fica so com "Todos" e o preset.
    """
    if "BANCO" not in df.columns:
        return []
    serie = df["BANCO"].dropna()
    if serie.empty:
        return []
    return sorted({v for v in serie.map(canonizar_banco).unique() if v})


def _mask_banco(df: pd.DataFrame, bancos) -> pd.Series:
    """Mascara de ``BANCO`` canonizado dentro de ``bancos``.

    ``bancos`` e canonizado tambem, entao aceita tanto a forma canonica
    ("BMG") quanto a crua ("BANCO BMG") sem mudar o resultado.

    ``BANCO`` ausente do frame vira mascara toda-False — com um recorte
    ativo isso **zera a tabela inteira**, coerente com "criterio sem
    coluna zera a contagem" (nunca devolve dado nao filtrado como se
    filtrado fosse).
    """
    if "BANCO" not in df.columns:
        return pd.Series(False, index=df.index)
    alvo = {canonizar_banco(b) for b in bancos}
    return df["BANCO"].map(canonizar_banco).isin(alvo)


def _mascaras_aceleradores(
    df: pd.DataFrame,
) -> tuple[pd.Series, pd.Series, pd.Series, pd.Series, pd.Series, pd.Series]:
    """Devolve as 6 mascaras de acelerador.

    Ordem: bmg, seguro, emissao, super conta, CLT, consignado
    (Novo/Refin).

    Criterio declarado cuja coluna nao existe no frame vira mascara
    toda-False (nunca infla contagem). Usado pelas distribuicoes por
    consultor e por loja — e recalculado apos qualquer filtro/reset_index,
    porque a mascara so vale para o indice em que foi construida.

    CLT e Consignado reusam o criterio canonico de
    ``docs/agents/business-rules.md`` § "CLT e Consignado (Novo/Refin)
    pagos": CLT e ``CONSIG_PRIV`` menos ``SEGURO PRESTAMISTA`` (que e
    seguro, nao credito); Consignado e ``CONSIG_{BMG,ITAU,C6}``
    restrito a ``SUBTIPO ∈ {NOVO, REFIN}`` (Portabilidade e Refin da
    Portabilidade se excluem sozinhos, porque mantem
    ``categoria_codigo = PORTABILIDADE``; ``MARGEM COMPLEMENTAR`` fica
    de fora por nao ser Novo nem Refin).
    """

    def _norm(col: str) -> pd.Series:
        return normalizar_rotulo(df[col])

    # Os quatro primeiros vem de `mascaras_aceleradores` (kpis/gerais),
    # a fonte unica da definicao. Ate 09/2026 eram reimplementados aqui
    # com o mesmo texto: as duas superficies concordavam por
    # coincidencia, e uma mudanca de regra num lado deixaria a outra
    # para tras (ver docs/agents/business-rules.md).
    #
    # Uma diferenca desaparece nessa juncao, na direcao certa: para
    # Super Conta, aquela funcao prefere a flag canonica
    # `is_super_conta` (derivada em `kpis/consolidacao.py`) e so cai
    # para o SUBTIPO quando o frame nao a traz. Aqui o SUBTIPO era a
    # UNICA fonte — o que dava o mesmo resultado hoje, porque a
    # derivacao e identica, mas deixaria de dar no dia em que a regra
    # de Super Conta mudar na consolidacao.
    aceleradores = mascaras_aceleradores(df)
    mask_bmg = aceleradores["BMG Med"]
    mask_seg = aceleradores["Vida Familiar"]
    mask_em = aceleradores["Emissao"]
    mask_sc = aceleradores["Super Conta"]

    mask_clt = (
        (df["categoria_codigo"] == "CONSIG_PRIV")
        & (_norm("TIPO OPER.") != "SEGURO PRESTAMISTA")
        if {"categoria_codigo", "TIPO OPER."}.issubset(df.columns)
        else pd.Series(False, index=df.index)
    )
    mask_consig = (
        df["categoria_codigo"].isin({"CONSIG_BMG", "CONSIG_ITAU", "CONSIG_C6"})
        & _norm("SUBTIPO").isin({"NOVO", "REFIN"})
        if {"categoria_codigo", "SUBTIPO"}.issubset(df.columns)
        else pd.Series(False, index=df.index)
    )
    return mask_bmg, mask_seg, mask_em, mask_sc, mask_clt, mask_consig


def calcular_distribuicao_produtos(
    df: pd.DataFrame,
    df_supervisores: Optional[pd.DataFrame] = None,
    bancos: Optional[Sequence[str]] = None,
) -> tuple[pd.DataFrame, list[str], list[str]]:
    """Distribuicao de valor e quantidade por consultor.

    Produtos de valor (CNC, SAQUE, etc.): agrega por VALOR (R$).
    Aceleradores (BMG Med, Vida Familiar, Emissao, Super Conta, CLT,
    Consignado (Novo/Refin)): agrega por quantidade de contratos.

    CLT e Consignado sao colunas de **quantidade acrescentadas por
    cima**: o valor em R$ desses produtos ja aparece nas colunas de
    valor do pivot (via ``grupo_dashboard`` 'CLT'/'CONSIGNADO'), e por
    isso eles **nao** sao excluidos de ``mask_cred`` — mesmo tratamento
    que Super Conta ja recebe (conta duas vezes, em valor e em
    quantidade). Criterio em ``docs/agents/business-rules.md``
    § "CLT e Consignado (Novo/Refin) pagos".

    ``bancos`` restringe a **tabela inteira** (todas as colunas: valor,
    quantidade e TOTAL) a ``BANCO ∈ bancos`` (canonizado por
    :func:`canonizar_banco`) — o recorte entra no topo, antes de
    qualquer mascara, entao todo o pipeline ja o herda. ``None`` ou
    vazio = sem recorte, todos os bancos.

    Um banco so (``("C6",)``) ou um preset de varios
    (:data:`BANCOS_BMG_HELP`) usam o mesmo caminho — a UI escolhe. Nao
    confundir com o toggle "Somente BMG/Help" de "Emissao e Seguros —
    Analise Regional" (``src/dashboard/tabs/produtos.py``), que segue
    booleano de proposito: la BMG/Help e regra de comissionamento de
    CLT/Consignado, aqui e so um recorte de bancos.

    Visao consultor-level → aplica ``excluir_supervisores``
    (``docs/agents/business-rules.md`` § "Exclusao de supervisores").

    Returns (df, colunas_moeda, colunas_numero).
    """
    if "CONSULTOR" not in df.columns:
        return pd.DataFrame(), [], []

    if bancos:
        # Recorte no topo: pivot de valor, 6 mascaras, TOTAL e os merges
        # de LOJA/REGIAO abaixo passam a ler o frame ja filtrado, sem
        # branch por coluna. Sem ``BANCO``, zera a tabela inteira.
        df = df[_mask_banco(df, bancos)].copy()

    mask_bmg, mask_seg, mask_em, mask_sc, mask_clt, mask_consig = _mascaras_aceleradores(df)

    mask_all = (
        (df["VALOR"] > 0) | mask_bmg | mask_seg | mask_em | mask_sc | mask_clt | mask_consig
    )
    df_v = excluir_supervisores(df[mask_all].copy().reset_index(drop=True), df_supervisores)

    # Recompute flags on filtered df
    bmg_v, seg_v, em_v, sc_v, clt_v, consig_v = _mascaras_aceleradores(df_v)

    # ── Pivot de VALOR (produtos de crédito) ────────────────────────────────
    mask_cred = (df_v["VALOR"] > 0) & ~bmg_v & ~seg_v & ~em_v
    # PACK desmembrado: a distribuicao nao compara com meta, entao cada
    # categoria vira sua propria coluna (FGTS / ANT. DE BENEF. / CNC 13º).
    # Portabilidade sai do CONSIGNADO e ganha coluna propria.
    df_cred = separar_portabilidade(
        adicionar_produto_detalhado(df_v[mask_cred].copy())
    )
    df_cred["PRODUTO_MIX"] = (
        df_cred[COL_PRODUTO_DETALHADO].fillna("OUTROS")
        if COL_PRODUTO_DETALHADO in df_cred.columns
        else df_cred["grupo_dashboard"].fillna("OUTROS")
    )

    if not df_cred.empty:
        pv_val = df_cred.pivot_table(
            index="CONSULTOR",
            columns="PRODUTO_MIX",
            values="VALOR",
            aggfunc="sum",
            fill_value=0,
        ).reset_index()
        cols_valor = [c for c in pv_val.columns if c != "CONSULTOR"]
    else:
        pv_val = pd.DataFrame(columns=["CONSULTOR"])
        cols_valor = []

    # ── Pivot de Qtd (aceleradores) ─────────────────────────────────────────
    _ACEL = [
        ("BMG Med", bmg_v),
        ("Vida Familiar", seg_v),
        ("Emissao", em_v),
        ("Super Conta", sc_v),
        # "CLT (Qtd)", e nao "CLT": ``CONSIG_PRIV`` tem
        # ``grupo_dashboard = 'CLT'`` (database/schema.sql), entao o pivot
        # de VALOR ja emite uma coluna chamada "CLT". Nomes iguais fazem o
        # merge virar "CLT_x"/"CLT_y", e ai os filtros ``c in
        # distrib.columns`` derrubam AS DUAS — o R$ de CLT sumiria do
        # TOTAL silenciosamente. "CONSIGNADO" (valor) x "Consignado
        # (Novo/Refin)" (qtd) nao colidem, por isso so CLT precisa do
        # sufixo.
        ("CLT (Qtd)", clt_v),
        ("Consignado (Novo/Refin)", consig_v),
    ]
    pv_qtd = pd.DataFrame({"CONSULTOR": df_v["CONSULTOR"].unique()})
    cols_qtd: list[str] = []
    for nome, mask in _ACEL:
        if mask.any():
            qtd = df_v[mask].groupby("CONSULTOR").size().rename(nome)
            pv_qtd = pv_qtd.merge(qtd.reset_index(), on="CONSULTOR", how="left")
            pv_qtd[nome] = pv_qtd[nome].fillna(0).astype(int)
            cols_qtd.append(nome)

    # ── Merge e TOTAL ────────────────────────────────────────────────────────
    distrib = pv_val.merge(pv_qtd, on="CONSULTOR", how="outer").fillna(0)
    cv_exist = [c for c in cols_valor if c in distrib.columns]
    distrib["TOTAL"] = distrib[cv_exist].sum(axis=1)

    if "LOJA" in df.columns:
        distrib = distrib.merge(
            df[["CONSULTOR", "LOJA"]].drop_duplicates("CONSULTOR"),
            on="CONSULTOR", how="left",
        )
    if "REGIAO" in df.columns:
        distrib = distrib.merge(
            df[["LOJA", "REGIAO"]].drop_duplicates(),
            on="LOJA", how="left",
        )

    # Ordem: info | produtos valor | TOTAL | aceleradores
    col_order = ["CONSULTOR"]
    if "LOJA" in distrib.columns:
        col_order.append("LOJA")
    if "REGIAO" in distrib.columns:
        col_order.append("REGIAO")
    col_order += sorted(cv_exist) + ["TOTAL"] + [c for c in cols_qtd if c in distrib.columns]

    distrib = distrib[[c for c in col_order if c in distrib.columns]]
    distrib = distrib.sort_values("TOTAL", ascending=False).reset_index(drop=True)

    colunas_moeda = [c for c in sorted(cv_exist) + ["TOTAL"] if c in distrib.columns]
    colunas_numero = [c for c in cols_qtd if c in distrib.columns]
    return distrib, colunas_moeda, colunas_numero


def calcular_distribuicao_produtos_por_loja(
    df: pd.DataFrame,
    bancos: Optional[Sequence[str]] = None,
) -> tuple[pd.DataFrame, list[str], list[str]]:
    """Distribuicao de valor e quantidade por LOJA.

    Mesmas mascaras e mesmos pivots de
    :func:`calcular_distribuicao_produtos` — incluindo as colunas de
    quantidade CLT e Consignado (Novo/Refin) e o parametro ``bancos``,
    que aqui tambem recorta a **tabela inteira** (valor + quantidade +
    TOTAL), e nao apenas as duas colunas novas. Com duas diferencas
    centrais:

    1. **Eixo de agregacao**: ``LOJA`` no lugar de ``CONSULTOR``.
    2. **Nao exclui supervisor**: a producao do proprio supervisor entra
       somada (e anonima) no total da loja — nao ha ``excluir_supervisores``
       aqui, e por isso a funcao nao recebe ``df_supervisores``.

    O item 2 segue o precedente ja documentado em
    ``docs/agents/business-rules.md`` §§ "Producao de supervisor — conta
    pro total, marcada, fora do ranking" e "Exclusao de supervisores":
    total por loja/regiao soma supervisor; so visao consultor-level o
    exclui (``calcular_distribuicao_produtos`` continua excluindo).

    Returns (df, colunas_moeda, colunas_numero).
    """
    if "LOJA" not in df.columns:
        return pd.DataFrame(), [], []

    if bancos:
        # Recorte no topo: pivot de valor, 6 mascaras, TOTAL e o merge
        # de REGIAO abaixo passam a ler o frame ja filtrado, sem branch
        # por coluna. Sem ``BANCO``, zera a tabela inteira.
        df = df[_mask_banco(df, bancos)].copy()

    mask_bmg, mask_seg, mask_em, mask_sc, mask_clt, mask_consig = _mascaras_aceleradores(df)

    mask_all = (
        (df["VALOR"] > 0) | mask_bmg | mask_seg | mask_em | mask_sc | mask_clt | mask_consig
    )
    # Sem excluir_supervisores: producao de supervisor conta pra loja.
    df_v = df[mask_all].copy().reset_index(drop=True)

    # Recompute flags on filtered df
    bmg_v, seg_v, em_v, sc_v, clt_v, consig_v = _mascaras_aceleradores(df_v)

    # ── Pivot de VALOR (produtos de crédito) ────────────────────────────────
    mask_cred = (df_v["VALOR"] > 0) & ~bmg_v & ~seg_v & ~em_v
    # PACK desmembrado: a distribuicao nao compara com meta, entao cada
    # categoria vira sua propria coluna (FGTS / ANT. DE BENEF. / CNC 13º).
    # Portabilidade sai do CONSIGNADO e ganha coluna propria.
    df_cred = separar_portabilidade(
        adicionar_produto_detalhado(df_v[mask_cred].copy())
    )
    df_cred["PRODUTO_MIX"] = (
        df_cred[COL_PRODUTO_DETALHADO].fillna("OUTROS")
        if COL_PRODUTO_DETALHADO in df_cred.columns
        else df_cred["grupo_dashboard"].fillna("OUTROS")
    )

    if not df_cred.empty:
        pv_val = df_cred.pivot_table(
            index="LOJA",
            columns="PRODUTO_MIX",
            values="VALOR",
            aggfunc="sum",
            fill_value=0,
        ).reset_index()
        cols_valor = [c for c in pv_val.columns if c != "LOJA"]
    else:
        pv_val = pd.DataFrame(columns=["LOJA"])
        cols_valor = []

    # ── Pivot de Qtd (aceleradores) ─────────────────────────────────────────
    _ACEL = [
        ("BMG Med", bmg_v),
        ("Vida Familiar", seg_v),
        ("Emissao", em_v),
        ("Super Conta", sc_v),
        # "CLT (Qtd)", e nao "CLT": ``CONSIG_PRIV`` tem
        # ``grupo_dashboard = 'CLT'`` (database/schema.sql), entao o pivot
        # de VALOR ja emite uma coluna chamada "CLT". Nomes iguais fazem o
        # merge virar "CLT_x"/"CLT_y", e ai os filtros ``c in
        # distrib.columns`` derrubam AS DUAS — o R$ de CLT sumiria do
        # TOTAL silenciosamente. "CONSIGNADO" (valor) x "Consignado
        # (Novo/Refin)" (qtd) nao colidem, por isso so CLT precisa do
        # sufixo.
        ("CLT (Qtd)", clt_v),
        ("Consignado (Novo/Refin)", consig_v),
    ]
    pv_qtd = pd.DataFrame({"LOJA": df_v["LOJA"].unique()})
    cols_qtd: list[str] = []
    for nome, mask in _ACEL:
        if mask.any():
            qtd = df_v[mask].groupby("LOJA").size().rename(nome)
            pv_qtd = pv_qtd.merge(qtd.reset_index(), on="LOJA", how="left")
            pv_qtd[nome] = pv_qtd[nome].fillna(0).astype(int)
            cols_qtd.append(nome)

    # ── Merge e TOTAL ────────────────────────────────────────────────────────
    distrib = pv_val.merge(pv_qtd, on="LOJA", how="outer").fillna(0)
    cv_exist = [c for c in cols_valor if c in distrib.columns]
    distrib["TOTAL"] = distrib[cv_exist].sum(axis=1)

    if "REGIAO" in df.columns:
        # drop_duplicates("LOJA") — e nao o par (LOJA, REGIAO): loja que
        # trocou de regiao no meio do periodo (vigencia temporal) traria
        # duas linhas e duplicaria a loja inteira no resultado.
        distrib = distrib.merge(
            df[["LOJA", "REGIAO"]].drop_duplicates("LOJA"),
            on="LOJA", how="left",
        )

    # Ordem: info | produtos valor | TOTAL | aceleradores
    col_order = ["LOJA"]
    if "REGIAO" in distrib.columns:
        col_order.append("REGIAO")
    col_order += sorted(cv_exist) + ["TOTAL"] + [c for c in cols_qtd if c in distrib.columns]

    distrib = distrib[[c for c in col_order if c in distrib.columns]]
    distrib = distrib.sort_values("TOTAL", ascending=False).reset_index(drop=True)

    colunas_moeda = [c for c in sorted(cv_exist) + ["TOTAL"] if c in distrib.columns]
    colunas_numero = [c for c in cols_qtd if c in distrib.columns]
    return distrib, colunas_moeda, colunas_numero
