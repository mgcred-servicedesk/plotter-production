"""
Testes da página "Acompanhamento MC" (``pages/margem_complementar.py``),
da permissão ``mc_acompanhamento`` e do roteamento em ``app.py``.

O cálculo (funil, duplicidade, fechamento) já tem teste de KPI em
``test_kpis_margem_complementar*.py``. Aqui fica o que só a UI garante:

- permissão da chave e roteamento fail-closed da flag da página;
- o resumo da aba Em Análise (aparece/some/erro sem número parcial);
- a página: abre pela flag, seletor de temporada troca o frame carregado,
  temporada fechada sem previsão/disputa, erro -> ``st.error``;
- RLS/privacidade: o consultor só vê as linhas dele e NADA que identifique
  a outra digitação do cliente (ID, CONTRATO_ID, CHAVE_CLIENTE, nome/loja
  do outro consultor) aparece em lugar nenhum do que é renderizado;
- tom não afirmativo ("possível duplicidade") e sem posição na fila;
- roteamento do ``app.py`` (ramo "Nenhum dado encontrado" -> resumo).

Sem rede: o loader ``carregar_margem_complementar_temporada`` é trocado
por um fake (monkeypatch no módulo consumidor). Técnica de
``test_pages_resumo_lojas_pontuacao.py``: ``AppTest.from_function``; o
monkeypatch vale porque o AppTest roda no mesmo processo.
"""
from datetime import date

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.dashboard.pages import margem_complementar as mc
from src.dashboard.permissions import MATRIZ, pode_ver
from tests.conftest import MC_HOJE, linhas_mc

PERFIS = ["admin", "gestor", "gerente_comercial", "supervisor", "consultor"]

# Sentinelas: valores que NUNCA podem aparecer no que o consultor ANA vê.
OUTRO_CONSULTOR = "ZZ OUTRO CONSULTOR SENT"
OUTRA_LOJA = "ZZ LOJA OUTRA SENT"
OUTRA_PROPOSTA = "OUT-SENT"
_SENT_OUTROS = [OUTRO_CONSULTOR, OUTRA_LOJA, OUTRA_PROPOSTA]
# ID/CONTRATO_ID/CHAVE_CLIENTE sentinelas — de TODAS as linhas (inclusive
# as do próprio consultor: nem o dele pode aparecer).
_PREFIXO_ID = "ID-SENT-"
_BASE_CONTRATO = 7700000
_BASE_CHAVE = 8800000

ANA = {"nome": "Ana", "perfil": "consultor", "escopo": ["ANA"]}
ADMIN = {"nome": "Adm", "perfil": "admin", "escopo": []}
SUPERVISOR_A = {"nome": "Sup", "perfil": "supervisor", "escopo": ["LOJA A"]}


# ══════════════════════════════════════════════════════
# Dados sintéticos
# ══════════════════════════════════════════════════════

_COLS_DUP = [
    "DUPLICIDADE_CLIENTE", "DISPUTA_ATIVA", "POSICAO_FILA", "CHAVE_CLIENTE",
]


def _frame(linhas):
    """Frame do loader (15 colunas da 160 + 4 da 161) a partir de dicts.

    Cada dict: num, cons, loja, regiao, status, cli (sufixo da chave),
    dup, disp, pos, cad, pgto, valor.
    """
    n = len(linhas)
    df = linhas_mc(n)
    for col, chave, padrao in [
        ("NUM_PROPOSTA", "num", None),
        ("CONSULTOR", "cons", None),
        ("LOJA", "loja", None),
        ("STATUS_MC", "status", None),
        ("VALOR", "valor", 100.0),
    ]:
        df[col] = [ln.get(chave, padrao) for ln in linhas]
    df["REGIAO"] = [ln.get("regiao", "SUL") for ln in linhas]
    df["REGIAO_ATUAL"] = df["REGIAO"]
    df["DATA_CADASTRO"] = pd.to_datetime([ln["cad"] for ln in linhas])
    df["DATA_STATUS_PAGAMENTO"] = pd.to_datetime(
        [ln.get("pgto") for ln in linhas]
    )
    df["ID"] = [f"{_PREFIXO_ID}{i}" for i in range(n)]
    df["CONTRATO_ID"] = [_BASE_CONTRATO + i for i in range(n)]
    df["DUPLICIDADE_CLIENTE"] = [ln.get("dup", False) for ln in linhas]
    df["DISPUTA_ATIVA"] = [ln.get("disp", False) for ln in linhas]
    df["POSICAO_FILA"] = pd.array(
        [ln.get("pos") for ln in linhas], dtype="Int64"
    )
    df["CHAVE_CLIENTE"] = pd.array(
        [_BASE_CHAVE + ln["cli"] for ln in linhas], dtype="Int64"
    )
    return df


def _ana(num, cli, status="ABERTO", **kw):
    return {
        "num": num, "cons": "ANA", "loja": "LOJA A", "status": status,
        "cli": cli, "cad": "2026-11-15", **kw,
    }


def _outro(num, cli, status="ABERTO", **kw):
    return {
        "num": num, "cons": OUTRO_CONSULTOR, "loja": OUTRA_LOJA,
        "regiao": "OESTE", "status": status, "cli": cli,
        "cad": "2026-11-20", **kw,
    }


# Temporada 2026/27 (Y=2027, em curso em MC_HOJE). ANA:
#  A1 aberta, disputa ativa com OUT-SENT-1 (posição 1);
#  A2 aberta, cliente duplicado mas a outra está cancelada (sem disputa);
#  A3 aberta solo; A4 cancelada solo; A5 paga solo.
LINHAS_2027 = [
    _ana("ANA-1", 101, dup=True, disp=True, pos=1),
    _ana("ANA-2", 102, dup=True, disp=False, pos=1),
    _ana("ANA-3", 103, pos=1),
    _ana("ANA-4", 104, status="CANCELADO"),
    _ana("ANA-5", 105, status="PAGO", pos=1, pgto="2026-12-01"),
    _outro("OUT-SENT-1", 101, dup=True, disp=True, pos=2),
    _outro("OUT-SENT-2", 102, status="CANCELADO", dup=True),
    _outro("OUT-SENT-3", 199, pos=1, valor=5555.0),
    _outro("OUT-SENT-4", 198, status="PAGO", pos=1, pgto="2026-12-02"),
]
# Temporada 2025/26 (Y=2026, fechada): tamanho diferente da 2027.
LINHAS_2026 = [
    _ana("F-ANA-1", 201, status="PAGO", pos=1, pgto="2026-02-10",
         dup=True, disp=True),
    _ana("F-ANA-2", 202, status="ABERTO", pos=1, dup=True, disp=True),
    _outro("F-OUT-SENT-1", 201, status="CANCELADO", dup=True),
    _outro("F-OUT-SENT-2", 299, status="PAGO", pos=1, pgto="2026-03-01"),
]
for _ln in LINHAS_2026:
    _ln["cad"] = "2025-11-15"
# Anterior (2024/25) só para o comparativo/previsão de 2026: vazia.


def _df_2027():
    return _frame(LINHAS_2027)


def _df_2026():
    return _frame(LINHAS_2026)


def _vazio():
    return _frame(LINHAS_2027).iloc[0:0].copy()


class _Loader:
    """Fake do loader com espião: registra os anos pedidos."""

    def __init__(self, dados):
        self.dados = dados
        self.chamadas = []

    def __call__(self, ano_macica):
        self.chamadas.append(ano_macica)
        valor = self.dados.get(ano_macica, _vazio())
        if isinstance(valor, Exception):
            raise valor
        return valor.copy()


@pytest.fixture
def instalar(monkeypatch):
    """Instala o fake no módulo da página e devolve o espião."""

    def _instalar(dados):
        loader = _Loader(dados)
        monkeypatch.setattr(
            mc, "carregar_margem_complementar_temporada", loader
        )
        return loader

    return _instalar


def _dados(**sobrescritas):
    base = {2027: _df_2027(), 2026: _df_2026(), 2025: _vazio()}
    base.update(sobrescritas)
    return base


# ══════════════════════════════════════════════════════
# Scripts AppTest e utilitários de leitura
# ══════════════════════════════════════════════════════

def _app_pagina(ano=2026, mes=12, dia=7):
    from datetime import date

    import pandas as pd
    import streamlit as st

    from src.dashboard.pages import margem_complementar as mc
    from src.dashboard.rls import _obter_perfil_efetivo

    perfil = (_obter_perfil_efetivo() or {}).get("perfil")
    if mc.acompanhamento_mc_solicitado(perfil):
        mc.render_pagina_margem_complementar(
            pd.DataFrame({"SUPERVISOR": []}), hoje=date(ano, mes, dia)
        )
    else:
        st.write("PAGINA_FECHADA")


def _app_resumo(ano=2026, mes=12, dia=7):
    from datetime import date

    from src.dashboard.pages import margem_complementar as mc

    mc.render_resumo_margem_complementar(hoje=date(ano, mes, dia))


def _novo(script, usuario, aberto=False, **kwargs):
    at = AppTest.from_function(script, kwargs=kwargs, default_timeout=60)
    at.session_state["usuario_logado"] = usuario
    if aberto:
        at.session_state["mc_acompanhamento_aberto"] = True
    return at


def _pagina(usuario=ADMIN, **kwargs):
    return _novo(_app_pagina, usuario, aberto=True, **kwargs)


def _varrer(no):
    filhos = getattr(no, "children", None)
    if not filhos:
        return
    for c in filhos.values():
        yield c
        yield from _varrer(c)


def _tabela(el):
    v = el.value
    return getattr(v, "data", v)


def _texto_total(at) -> str:
    """TUDO que foi renderizado: protos (rótulos, opções, textos) e o
    conteúdo de cada dataframe (cabeçalhos, valores, índice)."""
    partes = []
    for raiz in (at.main, at.sidebar):
        for el in _varrer(raiz):
            if type(el).__name__ == "Dataframe":
                t = _tabela(el)
                partes.append(" ".join(map(str, t.columns)))
                partes.append(t.to_csv())
            else:
                partes.append(str(getattr(el, "proto", "")))
    return "\n".join(partes)


def _metricas(at):
    return {m.label: m.value for m in at.metric}


def _lista_propostas(at):
    for d in at.dataframe:
        t = _tabela(d)
        if "Nº proposta" in t.columns:
            return t
    raise AssertionError("lista de propostas não renderizada")


def _tabelas(at):
    return [_tabela(d) for d in at.dataframe]


def _sem_toggle_dup(at):
    """Mostra todas as propostas (o toggle default só mostra duplicidade)."""
    at.toggle(key="mc_so_duplicidade").set_value(False).run()


# ══════════════════════════════════════════════════════
# 1. Permissão e roteamento fail-closed
# ══════════════════════════════════════════════════════

@pytest.mark.unit
class TestPermissaoMcAcompanhamento:
    @pytest.mark.parametrize("perfil", PERFIS)
    def test_todos_os_cinco_perfis_veem(self, perfil):
        assert MATRIZ["mc_acompanhamento"][perfil] is True
        assert pode_ver("mc_acompanhamento", perfil) is True

    def test_matriz_cobre_exatamente_os_cinco_perfis(self):
        assert sorted(MATRIZ["mc_acompanhamento"]) == sorted(PERFIS)

    @pytest.mark.parametrize("perfil", [None, "", "desconhecido"])
    def test_sem_perfil_ou_desconhecido_nao_ve(self, perfil):
        assert pode_ver("mc_acompanhamento", perfil) is False

    def test_constante_da_pagina_aponta_para_a_chave_da_matriz(self):
        assert mc.PERMISSAO_MC == "mc_acompanhamento"
        assert mc.PERMISSAO_MC in MATRIZ


@pytest.fixture
def estado_limpo():
    """Garante a flag da página ausente antes/depois (session_state bare)."""
    import streamlit as st

    st.session_state.pop("mc_acompanhamento_aberto", None)
    yield st.session_state
    st.session_state.pop("mc_acompanhamento_aberto", None)


@pytest.mark.unit
class TestAcompanhamentoMcSolicitado:
    def test_sem_flag_nao_solicitado(self, estado_limpo):
        assert mc.acompanhamento_mc_solicitado("admin") is False

    @pytest.mark.parametrize("perfil", PERFIS)
    def test_flag_com_perfil_autorizado_mantem(self, estado_limpo, perfil):
        mc.abrir_acompanhamento_mc()
        assert mc.acompanhamento_mc_solicitado(perfil) is True
        assert estado_limpo.get("mc_acompanhamento_aberto") is True

    @pytest.mark.parametrize("perfil", [None, "", "desconhecido"])
    def test_flag_sem_permissao_e_descartada(self, estado_limpo, perfil):
        mc.abrir_acompanhamento_mc()
        assert mc.acompanhamento_mc_solicitado(perfil) is False
        # fail-closed: a flag não fica pendurada para um perfil futuro
        assert "mc_acompanhamento_aberto" not in estado_limpo
        assert mc.acompanhamento_mc_solicitado("admin") is False


@pytest.mark.unit
class TestTemporadaPadrao:
    @pytest.mark.parametrize(
        "hoje,esperado",
        [
            (date(2026, 12, 7), 2027),   # dez -> Y+1
            (date(2026, 10, 1), 2027),   # primeiro dia da temporada
            (date(2027, 1, 15), 2027),   # jan -> Y
            (date(2027, 4, 30), 2027),   # último dia
            (date(2026, 5, 1), 2026),    # fora: última fechada
            (date(2026, 6, 15), 2026),
            (date(2026, 9, 30), 2026),   # último dia fora da temporada
        ],
    )
    def test_vigente_ou_ultima_fechada(self, hoje, esperado):
        assert mc.temporada_padrao(hoje) == esperado


# ══════════════════════════════════════════════════════
# 3. Resumo da aba Em Análise
# ══════════════════════════════════════════════════════

@pytest.mark.unit
class TestResumoMargemComplementar:
    def test_com_mc_no_escopo_mostra_metricas_e_botao(self, instalar):
        loader = instalar(_dados())
        at = _novo(_app_resumo, ADMIN)
        at.run()
        assert not at.exception and not at.error
        assert "Abertos aguardando" in _metricas(at)
        # 2027: abertos = ANA-1,2,3 + OUT-1,3 = 5
        assert _metricas(at)["Abertos aguardando"] == "5"
        assert [b.key for b in at.button] == ["mc_abrir_resumo"]
        assert loader.chamadas[0] == 2027

    def test_sem_mc_no_escopo_some_sem_botao_nem_erro(self, instalar):
        instalar({2027: _vazio()})
        at = _novo(_app_resumo, ADMIN)
        at.run()
        assert not at.exception and not at.error
        assert len(at.metric) == 0
        assert len(at.button) == 0

    def test_consultor_sem_linhas_dele_nao_ve_resumo(self, instalar):
        instalar(_dados())
        at = _novo(
            _app_resumo,
            {"nome": "X", "perfil": "consultor", "escopo": ["NINGUEM"]},
        )
        at.run()
        assert not at.exception
        assert len(at.metric) == 0 and len(at.button) == 0

    def test_consultor_ve_so_o_proprio_recorte(self, instalar):
        instalar(_dados())
        at = _novo(_app_resumo, ANA)
        at.run()
        assert not at.exception
        # ANA: abertas ANA-1,2,3 = 3 (a organização tem 5)
        assert _metricas(at)["Abertos aguardando"] == "3"
        assert OUTRO_CONSULTOR not in _texto_total(at)

    def test_erro_de_io_vira_st_error_sem_numeros(self, instalar):
        instalar({2027: ConnectionError("simulado")})
        at = _novo(_app_resumo, ADMIN)
        at.run()
        assert not at.exception
        assert len(at.error) == 1
        assert "Não foi possível carregar" in at.error[0].value
        # nunca some calado nem mostra zeros no lugar do dado
        assert len(at.metric) == 0
        assert len(at.button) == 0

    def test_liquidada_vira_st_error_sem_metricas(self, instalar):
        df = _df_2027()
        df.loc[0, "STATUS_MC"] = "LIQUIDADA"
        instalar(_dados() | {2027: df})
        at = _novo(_app_resumo, ADMIN)
        at.run()
        assert not at.exception
        assert len(at.error) == 1
        assert "Status inesperado" in at.error[0].value
        assert len(at.metric) == 0

    def test_clique_no_botao_abre_a_pagina(self, instalar):
        instalar(_dados())
        at = _novo(_app_resumo, ADMIN)
        at.run()
        at.button(key="mc_abrir_resumo").click().run()
        assert at.session_state["mc_acompanhamento_aberto"] is True

    def test_perfil_sem_permissao_ve_resumo_mas_nao_o_botao(self, instalar):
        instalar(_dados())
        at = _novo(
            _app_resumo,
            {"nome": "X", "perfil": "desconhecido", "escopo": []},
        )
        at.run()
        # perfil desconhecido: RLS fail-closed -> nada no escopo -> some
        assert not at.exception
        assert len(at.button) == 0

    def test_fora_de_temporada_resume_a_ultima_fechada(self, instalar):
        loader = instalar(_dados())
        at = _novo(_app_resumo, ADMIN, ano=2026, mes=6, dia=15)
        at.run()
        assert not at.exception and not at.error
        assert loader.chamadas[0] == 2026
        m = _metricas(at)
        assert "Conversão final" in m and "Pagos" in m
        assert "Abertos aguardando" not in m
        assert m["Possível disputa"] == "—"


# ══════════════════════════════════════════════════════
# 4. Página
# ══════════════════════════════════════════════════════

@pytest.mark.unit
class TestPaginaAbreEnavega:
    def test_sem_flag_nao_renderiza_a_pagina(self, instalar):
        instalar(_dados())
        at = _novo(_app_pagina, ADMIN, aberto=False)
        at.run()
        assert not at.exception
        assert "mc_voltar" not in [b.key for b in at.button]
        assert at.markdown[0].value == "PAGINA_FECHADA"

    def test_perfil_sem_permissao_descarta_flag_e_nao_abre(self, instalar):
        instalar(_dados())
        at = _pagina({"nome": "X", "perfil": "desconhecido", "escopo": []})
        at.run()
        assert not at.exception
        assert "mc_voltar" not in [b.key for b in at.button]
        assert "mc_acompanhamento_aberto" not in at.session_state

    def test_abre_pela_flag_com_temporada_padrao(self, instalar):
        loader = instalar(_dados())
        at = _pagina()
        at.run()
        assert not at.exception and not at.error
        assert "mc_voltar" in [b.key for b in at.button]
        assert at.button_group(key="mc_temporada").value == 2027
        # selecionada, anterior (fechada) e a sonda de 2 anos antes
        assert {2027, 2026, 2025} <= set(loader.chamadas)
        m = _metricas(at)
        assert m["Digitados"] == "9"
        assert m["Pagos"] == "2"

    def test_voltar_fecha_a_pagina(self, instalar):
        instalar(_dados())
        at = _pagina()
        at.run()
        at.button(key="mc_voltar").click().run()
        assert not at.exception
        assert "mc_acompanhamento_aberto" not in at.session_state

    def test_seletor_troca_o_frame_carregado(self, instalar):
        loader = instalar(_dados())
        at = _pagina()
        at.run()
        assert _metricas(at)["Digitados"] == "9"
        loader.chamadas.clear()

        at.button_group(key="mc_temporada").set_value(2026).run()
        assert not at.exception and not at.error
        # frame 2025/26: 4 digitadas, 2 pagas (F-ANA-1, F-OUT-2)
        m = _metricas(at)
        assert m["Digitados"] == "4"
        assert m["Pagos"] == "2"
        # ano da maciça certo: pede 2026 e a anterior 2025, jamais 2028
        assert 2026 in loader.chamadas and 2025 in loader.chamadas
        assert 2028 not in loader.chamadas
        assert at.button_group(key="mc_temporada").value == 2026

    def test_opcoes_incluem_y_menos_2_so_com_dado(self, instalar):
        instalar(_dados())
        at = _pagina()
        at.run()
        assert len(at.button_group(key="mc_temporada").proto.options) == 2
        instalar(_dados() | {2025: _df_2026().assign(
            DATA_CADASTRO=pd.Timestamp("2024-11-15"),
            DATA_STATUS_PAGAMENTO=pd.Timestamp("2025-02-10"),
        )})
        at = _pagina()
        at.run()
        assert not at.exception
        assert len(at.button_group(key="mc_temporada").proto.options) == 3

    def test_sem_mc_no_escopo_mostra_info(self, instalar):
        instalar({2027: _vazio(), 2026: _vazio(), 2025: _vazio()})
        at = _pagina()
        at.run()
        assert not at.exception
        assert any("Sem Margem Complementar" in i.value for i in at.info)
        assert len(at.metric) == 0


@pytest.mark.unit
class TestPaginaTemporadaFechada:
    def test_fechada_sem_previsao_e_sem_disputa(self, instalar):
        instalar(_dados())
        at = _pagina()
        at.run()
        at.button_group(key="mc_temporada").set_value(2026).run()
        assert not at.exception and not at.error
        texto = _texto_total(at)
        assert _metricas(at)["Possível disputa"] == "—"
        assert "Previsão de pagamentos" not in texto
        assert "Pagamentos esperados na temporada" not in _metricas(at)
        # quebras: sem a coluna "Possível disputa" (temporada encerrada)
        quebras = [
            t for t in _tabelas(at) if "Possível duplicidade" in t.columns
        ]
        assert quebras
        assert all("Possível disputa" not in t.columns for t in quebras)

    def test_aberta_mostra_previsao_e_disputa(self, instalar):
        instalar(_dados())
        at = _pagina()
        at.run()
        assert "Previsão de pagamentos" in _texto_total(at)
        assert _metricas(at)["Possível disputa"] == "2 propostas abertas"


@pytest.mark.unit
class TestPaginaErrosNuncaNumeroParcial:
    def test_erro_de_io_na_selecionada(self, instalar):
        instalar({2027: ConnectionError("simulado"), 2026: _df_2026()})
        at = _pagina()
        at.run()
        assert not at.exception
        assert len(at.error) == 1
        assert "Não foi possível carregar" in at.error[0].value
        assert len(at.metric) == 0 and len(at.dataframe) == 0

    def test_liquidada_nao_exibe_numeros(self, instalar):
        df = _df_2027()
        df.loc[0, "STATUS_MC"] = "LIQUIDADA"
        instalar(_dados() | {2027: df})
        at = _pagina()
        at.run()
        assert not at.exception
        assert any("Status inesperado" in e.value for e in at.error)
        assert len(at.metric) == 0 and len(at.dataframe) == 0

    def test_falha_da_anterior_avisa_sem_derrubar_a_selecionada(
        self, instalar
    ):
        instalar(_dados() | {2026: ConnectionError("simulado")})
        at = _pagina()
        at.run()
        assert not at.exception
        msgs = [e.value for e in at.error]
        assert any("previsão indisponível" in m for m in msgs)
        assert any("comparativo indisponível" in m for m in msgs)
        # a temporada selecionada segue com número real
        assert _metricas(at)["Digitados"] == "9"

    def test_falha_da_sonda_y_menos_2_so_avisa(self, instalar):
        instalar(_dados() | {2025: ConnectionError("simulado")})
        at = _pagina()
        at.run()
        assert not at.exception and not at.error
        assert any("Não foi possível verificar" in c.value for c in at.caption)
        assert _metricas(at)["Digitados"] == "9"


# ══════════════════════════════════════════════════════
# 5. RLS / privacidade
# ══════════════════════════════════════════════════════

def _sentinelas_proibidas(df):
    """ID, CONTRATO_ID e CHAVE_CLIENTE de TODAS as linhas do frame."""
    return (
        [str(v) for v in df["ID"]]
        + [str(v) for v in df["CONTRATO_ID"]]
        + [str(int(v)) for v in df["CHAVE_CLIENTE"]]
    )


@pytest.mark.unit
class TestRlsPrivacidadeConsultor:
    def test_so_as_linhas_do_consultor(self, instalar):
        instalar(_dados())
        at = _pagina(ANA)
        at.run()
        assert not at.exception and not at.error
        _sem_toggle_dup(at)
        lista = _lista_propostas(at)
        assert set(lista["Consultor"]) == {"ANA"}
        assert set(lista["Loja"]) == {"LOJA A"}
        assert sorted(lista["Nº proposta"]) == [f"ANA-{i}" for i in range(1, 6)]
        assert _metricas(at)["Digitados"] == "5"

    def test_nenhum_identificador_nem_o_outro_consultor_em_lugar_algum(
        self, instalar
    ):
        instalar(_dados())
        at = _pagina(ANA)
        at.run()
        _sem_toggle_dup(at)
        texto = _texto_total(at)
        proibidos = _SENT_OUTROS + _sentinelas_proibidas(_df_2027())
        for sent in proibidos:
            assert sent not in texto, f"vazou {sent!r}"
        # ...inclusive na temporada fechada
        at.button_group(key="mc_temporada").set_value(2026).run()
        _sem_toggle_dup(at)
        texto = _texto_total(at)
        for sent in _SENT_OUTROS + _sentinelas_proibidas(_df_2026()):
            assert sent not in texto, f"vazou {sent!r}"

    def test_lista_sem_colunas_de_identificacao(self, instalar):
        instalar(_dados())
        at = _pagina(ANA)
        at.run()
        _sem_toggle_dup(at)
        cols = {c.upper() for c in _lista_propostas(at).columns}
        assert not cols & {"ID", "CONTRATO_ID", "CHAVE_CLIENTE"}
        assert not any("CHAVE" in c or "CONTRATO" in c for c in cols)

    def test_flag_de_duplicidade_sem_revelar_o_outro(self, instalar):
        instalar(_dados())
        at = _pagina(ANA)
        at.run()
        # toggle default = só duplicidade (ANA-1 e ANA-2)
        lista = _lista_propostas(at)
        col = "⚠ Possível duplicidade"
        assert col in lista.columns
        assert sorted(lista["Nº proposta"]) == ["ANA-1", "ANA-2"]
        assert set(lista[col]) == {"sim"}
        texto = _texto_total(at)
        assert OUTRO_CONSULTOR not in texto and OUTRA_LOJA not in texto

    def test_supervisor_so_ve_a_propria_loja(self, instalar):
        instalar(_dados())
        at = _pagina(SUPERVISOR_A)
        at.run()
        assert not at.exception and not at.error
        _sem_toggle_dup(at)
        assert set(_lista_propostas(at)["Loja"]) == {"LOJA A"}
        texto = _texto_total(at)
        for sent in _SENT_OUTROS:
            assert sent not in texto

    def test_admin_ve_tudo_inclusive_o_outro(self, instalar):
        """Contra-prova: o recorte é do perfil, não um filtro global."""
        instalar(_dados())
        at = _pagina(ADMIN)
        at.run()
        _sem_toggle_dup(at)
        assert OUTRO_CONSULTOR in set(_lista_propostas(at)["Consultor"])
        assert len(_lista_propostas(at)) == 9


# ══════════════════════════════════════════════════════
# 6. Tom não afirmativo e sem posição na fila (decisão 08/12/2026)
# ══════════════════════════════════════════════════════

# Frases que afirmavam duplicidade/disputa/fila como fato. O casamento é
# pelo nome (sem CPF): a página só pode falar em possibilidade.
_AFIRMACOES_PROIBIDAS = (
    "Em duplicidade",
    "Clientes em duplicidade",
    "disputa ativa",
    "Abertas em disputa",
    "competem",
    "Fila (posição",
    "posição indicativa",
)


@pytest.mark.unit
class TestTomNaoAfirmativo:
    @pytest.mark.parametrize("usuario", [ANA, ADMIN])
    @pytest.mark.parametrize("ano", [2027, 2026])
    def test_lista_sem_coluna_de_posicao(self, instalar, usuario, ano):
        instalar(_dados())
        at = _pagina(usuario)
        at.run()
        at.button_group(key="mc_temporada").set_value(ano).run()
        _sem_toggle_dup(at)
        lista = _lista_propostas(at)
        assert not any("fila" in c.lower() or "posi" in c.lower()
                       for c in lista.columns)
        # nenhuma célula "1º"/"2º" (formato da antiga coluna)
        valores = lista.astype(str).to_numpy().ravel()
        assert not any(v.endswith("º") for v in valores)

    @pytest.mark.parametrize("usuario", [ANA, ADMIN])
    @pytest.mark.parametrize("ano", [2027, 2026])
    def test_pagina_fala_em_possibilidade(self, instalar, usuario, ano):
        instalar(_dados())
        at = _pagina(usuario)
        at.run()
        at.button_group(key="mc_temporada").set_value(ano).run()
        texto = _texto_total(at)
        for frase in _AFIRMACOES_PROIBIDAS:
            assert frase not in texto, frase
        assert "Possível duplicidade" in texto
        assert mc._RESSALVA_DUP in texto

    def test_resumo_fala_em_possibilidade(self, instalar):
        instalar(_dados())
        at = _novo(_app_resumo, ADMIN)
        at.run()
        assert not at.exception and not at.error
        texto = _texto_total(at)
        for frase in _AFIRMACOES_PROIBIDAS:
            assert frase not in texto, frase
        m = _metricas(at)
        assert "Possível duplicidade" in m and "Possível disputa" in m
        assert mc._RESSALVA_DUP in texto

    def test_ressalva_aparece_sem_destaque(self, instalar):
        """Lista com possível duplicidade mas sem disputa (temporada
        fechada): sem linha destacada, a ressalva ainda aparece."""
        instalar(_dados())
        at = _pagina(ANA)
        at.run()
        at.button_group(key="mc_temporada").set_value(2026).run()
        captions = [c.value for c in at.caption]
        assert not any("Linhas destacadas" in c for c in captions)
        assert mc._RESSALVA_DUP in captions


# ══════════════════════════════════════════════════════
# Escopo do botão da fileira de drill-down
# ══════════════════════════════════════════════════════

def _app_fileira(on_abrir: bool = True):
    import streamlit as st

    from src.dashboard.pages import margem_complementar as mc
    from src.dashboard.rls import _obter_perfil_efetivo
    from src.dashboard.ui import kpi_cards_reforma

    perfil = (_obter_perfil_efetivo() or {}).get("perfil")
    kpi_cards_reforma.render_kpis_contexto(
        {"meta_mix": 1},
        {"valor_analise": 0, "qtd_analise": 0},
        {"valor_cancelados": 0, "indice_perda": 0},
        {},
        perfil=perfil,
        on_abrir_mc=mc.abrir_acompanhamento_mc if on_abrir else None,
    )
    st.write(f"FLAG={st.session_state.get('mc_acompanhamento_aberto')}")


@pytest.mark.unit
class TestBotaoFileiraDrilldown:
    """Gate do botão: ``cards_drilldown`` E callback (só com MC no escopo).

    A condição composta vive no ``app.py`` (fluxo principal, não coberto
    por AppTest — ver docstring); aqui o que cada metade garante.
    """

    @pytest.mark.parametrize("perfil", PERFIS)
    def test_botao_so_para_quem_ve_a_fileira(self, perfil):
        at = _novo(
            _app_fileira, {"nome": "x", "perfil": perfil, "escopo": ["ANA"]}
        )
        at.run()
        assert not at.exception
        tem_botao = "mgbtn_margem_complementar" in [b.key for b in at.button]
        assert tem_botao is pode_ver("cards_drilldown", perfil)

    @pytest.mark.parametrize("perfil", ["supervisor", "consultor"])
    def test_supervisor_e_consultor_nao_ganham_a_fileira(self, perfil):
        at = _novo(
            _app_fileira, {"nome": "x", "perfil": perfil, "escopo": ["ANA"]}
        )
        at.run()
        assert "mgbtn_margem_complementar" not in [b.key for b in at.button]

    def test_sem_callback_sem_botao(self):
        at = _novo(_app_fileira, ADMIN, on_abrir=False)
        at.run()
        assert "mgbtn_margem_complementar" not in [b.key for b in at.button]

    def test_clique_chama_o_callback_e_abre_a_pagina(self):
        at = _novo(_app_fileira, ADMIN)
        at.run()
        at.button(key="mgbtn_margem_complementar").click().run()
        assert not at.exception
        assert at.session_state["mc_acompanhamento_aberto"] is True


@pytest.mark.unit
class TestHaMargemComplementarNoEscopo:
    """Gate de dado do botão: ``ha_margem_complementar_no_escopo``."""

    def _com_perfil(self, monkeypatch, perfil):
        import streamlit as st

        monkeypatch.setitem(st.session_state, "usuario_logado", perfil)

    def test_admin_com_mc(self, instalar, monkeypatch):
        instalar(_dados())
        self._com_perfil(monkeypatch, ADMIN)
        assert mc.ha_margem_complementar_no_escopo(MC_HOJE) is True

    def test_consultor_sem_linhas_no_escopo_nao_tem(
        self, instalar, monkeypatch
    ):
        instalar(_dados())
        self._com_perfil(
            monkeypatch,
            {"nome": "x", "perfil": "consultor", "escopo": ["NINGUEM"]},
        )
        assert mc.ha_margem_complementar_no_escopo(MC_HOJE) is False

    def test_consultor_com_linhas_no_escopo_tem(self, instalar, monkeypatch):
        instalar(_dados())
        self._com_perfil(monkeypatch, ANA)
        assert mc.ha_margem_complementar_no_escopo(MC_HOJE) is True

    def test_sem_perfil_fail_closed_nega(self, instalar, monkeypatch):
        import streamlit as st

        instalar(_dados())
        monkeypatch.delitem(st.session_state, "usuario_logado", raising=False)
        assert mc.ha_margem_complementar_no_escopo(MC_HOJE) is False

    def test_erro_de_io_mantem_o_botao_para_a_pagina_mostrar_o_erro(
        self, instalar, monkeypatch
    ):
        instalar({2027: ConnectionError("simulado")})
        self._com_perfil(monkeypatch, ADMIN)
        assert mc.ha_margem_complementar_no_escopo(MC_HOJE) is True


# ══════════════════════════════════════════════════════
# 7. Roteamento do app.py (carga do período trocada por frames vazios)
# ══════════════════════════════════════════════════════

_APP = str(
    __import__("pathlib").Path(__file__).resolve().parents[1] / "app.py"
)


class _HojeFixo(date):
    @classmethod
    def today(cls):
        return MC_HOJE


@pytest.fixture
def app_sem_dado_no_periodo(instalar, monkeypatch):
    """app.py inteiro, sem rede: o período vem vazio; MC pelo fake.

    ``df_analise_extra`` != None simula "sem pagos, com pipeline" (os
    ramos sem pagos encerram antes do fluxo principal).
    """
    from src.dashboard import loaders

    def _montar(usuario, analise_nao_vazia=False, mc_dados=None):
        instalar(mc_dados if mc_dados is not None else _dados())
        monkeypatch.setattr(mc, "date", _HojeFixo)
        pagos = pd.DataFrame({"VALOR": pd.Series(dtype=float)})
        analise = (
            pd.DataFrame({"VALOR": [1.0]}) if analise_nao_vazia else pagos
        )
        sup = pd.DataFrame({"SUPERVISOR": pd.Series(dtype=str)})
        monkeypatch.setattr(
            loaders,
            "carregar_periodo_dashboard",
            lambda mes, ano, on_progress=None: (
                pagos, pagos, sup, pagos, pagos, analise, pagos,
            ),
        )
        at = AppTest.from_file(_APP, default_timeout=120)
        at.session_state["usuario_logado"] = usuario
        return at

    return _montar


def _chaves_botoes(at):
    return [b.key for b in at.button]


@pytest.mark.slow
@pytest.mark.unit
class TestRoteamentoAppSemDadoNoPeriodo:
    def test_ramo_nenhum_dado_mostra_o_resumo_e_o_botao(
        self, app_sem_dado_no_periodo
    ):
        at = app_sem_dado_no_periodo(ADMIN)
        at.run()
        assert not at.exception
        assert any("Nenhum dado encontrado" in w.value for w in at.warning)
        assert "mc_abrir_resumo" in _chaves_botoes(at)
        assert "Abertos aguardando" in _metricas(at)

    def test_consultor_ve_o_resumo_so_do_proprio_recorte(
        self, app_sem_dado_no_periodo
    ):
        at = app_sem_dado_no_periodo(ANA)
        at.run()
        assert not at.exception
        assert "mc_abrir_resumo" in _chaves_botoes(at)
        assert _metricas(at)["Abertos aguardando"] == "3"
        # e nenhuma fileira de drill-down (esse ramo nem chega nela)
        assert "mgbtn_margem_complementar" not in _chaves_botoes(at)
        assert OUTRO_CONSULTOR not in _texto_total(at)

    def test_ramo_nenhum_dado_sem_mc_no_escopo_nao_mostra_resumo(
        self, app_sem_dado_no_periodo
    ):
        at = app_sem_dado_no_periodo(
            {"nome": "x", "perfil": "consultor", "escopo": ["NINGUEM"]}
        )
        at.run()
        assert not at.exception
        assert any("Nenhum dado encontrado" in w.value for w in at.warning)
        assert "mc_abrir_resumo" not in _chaves_botoes(at)

    def test_abre_a_pagina_e_voltar_retorna(self, app_sem_dado_no_periodo):
        at = app_sem_dado_no_periodo(ADMIN)
        at.run()
        at.button(key="mc_abrir_resumo").click().run()
        assert not at.exception and not at.error
        assert "mc_voltar" in _chaves_botoes(at)
        assert _metricas(at)["Digitados"] == "9"
        assert not at.warning
        at.button(key="mc_voltar").click().run()
        assert not at.exception
        assert "mc_voltar" not in _chaves_botoes(at)
        assert "mc_abrir_resumo" in _chaves_botoes(at)
        assert any("Nenhum dado encontrado" in w.value for w in at.warning)

    def test_pagina_abre_tambem_no_ramo_sem_pagos_com_pipeline(
        self, app_sem_dado_no_periodo
    ):
        at = app_sem_dado_no_periodo(ADMIN, analise_nao_vazia=True)
        at.session_state["mc_acompanhamento_aberto"] = True
        at.run()
        assert not at.exception and not at.error
        assert "mc_voltar" in _chaves_botoes(at)
        assert _metricas(at)["Digitados"] == "9"
        # a página substitui o ramo "sem pagos": nenhum aviso dele
        assert not any("Nenhum contrato pago" in w.value for w in at.warning)

    def test_pagina_de_consultor_no_app_so_mostra_as_linhas_dele(
        self, app_sem_dado_no_periodo
    ):
        at = app_sem_dado_no_periodo(ANA)
        at.session_state["mc_acompanhamento_aberto"] = True
        at.run()
        assert not at.exception and not at.error
        assert _metricas(at)["Digitados"] == "5"
        texto = _texto_total(at)
        for sent in _SENT_OUTROS:
            assert sent not in texto

    def test_flag_com_perfil_sem_permissao_nao_abre_a_pagina(
        self, app_sem_dado_no_periodo
    ):
        at = app_sem_dado_no_periodo(
            {"nome": "x", "perfil": "desconhecido", "escopo": []}
        )
        at.session_state["mc_acompanhamento_aberto"] = True
        at.run()
        assert "mc_voltar" not in _chaves_botoes(at)
        assert "mc_acompanhamento_aberto" not in at.session_state
