"""
Testes dos cards de ``src/dashboard/ui/kpi_cards_reforma.py`` e
``src/dashboard/ui/kpi_cards.py``: o helper puro ``_card_contexto`` e o
HTML dos cards Em Análise / Cancelados (linhas em branco e a nota "Não
inclui Margem Complementar", decisão de 10/12/2026).

Streamlit importa em modo bare (sem servidor); ``st.markdown`` é trocado
por um espião que captura o HTML.
"""
import pytest

from src.dashboard.ui.kpi_cards_reforma import _card_contexto


@pytest.mark.unit
class TestCardContexto:
    def test_estrutura_basica(self):
        html = _card_contexto("Lbl", "42", "sub")
        assert 'class="mg-kpi-context"' in html
        assert '<div class="mg-kpi-ctx-label">Lbl</div>' in html
        assert '<div class="mg-kpi-ctx-valor">42</div>' in html
        assert '<div class="mg-kpi-ctx-sub">sub</div>' in html

    def test_valor_style_injetado(self):
        html = _card_contexto(
            "L", "1", "s", valor_style=' style="color: #fff;"'
        )
        assert (
            '<div class="mg-kpi-ctx-valor" style="color: #fff;">1</div>'
            in html
        )

    def test_separador_milhar_br(self):
        # "1,234" (US) -> "1.234" (BR), aplicado ao card inteiro
        html = _card_contexto("L", "1,234", "s")
        assert "1.234" in html
        assert "1,234" not in html


@pytest.mark.unit
class TestContextoSemLinhaEmBranco:
    """``render_kpis_contexto`` nao pode mandar linha em branco ao markdown.

    Uma linha so de espacos encerra o bloco HTML do markdown; o resto
    do card (recuado 4+ espacos) vira bloco de codigo na tela. Era o
    que acontecia fora da temporada da Margem Complementar: as linhas
    MC (entao "dos quais MC", hoje a nota "Nao inclui") viravam "" numa
    linha propria.
    """

    @staticmethod
    def _html(monkeypatch, qtd_analise_mc, qtd_cancel_mc):
        from src.dashboard.ui import kpi_cards_reforma as mod

        capturado = []
        monkeypatch.setattr(
            mod.st, "markdown", lambda body, **_k: capturado.append(body)
        )
        monkeypatch.setattr(mod.st, "caption", lambda *_a, **_k: None)
        # Medias visiveis (4 cards); fileira de drill-down fora (sem
        # st.columns/st.button neste teste).
        monkeypatch.setattr(
            mod, "pode_ver", lambda chave, _p: chave != "cards_drilldown"
        )
        mod.render_kpis_contexto(
            {"meta_mix": 1, "du_total": 20, "du_decorridos": 5},
            {
                "valor_analise": 0,
                "qtd_analise": 0,
                "qtd_analise_mc": qtd_analise_mc,
                "valor_analise_mc": 1000.0 * qtd_analise_mc,
            },
            {
                "valor_cancelados": 0,
                "indice_perda": 0,
                "qtd_cancelados_mc": qtd_cancel_mc,
                "valor_cancelados_mc": 1000.0 * qtd_cancel_mc,
            },
            {},
            perfil="admin",
        )
        assert len(capturado) == 1
        return capturado[0]

    @pytest.mark.parametrize(
        "qtd_analise_mc,qtd_cancel_mc",
        [(0, 0), (3, 0), (0, 2), (3, 2)],
        ids=["fora-da-temporada", "so-analise", "so-cancel", "com-mc"],
    )
    def test_sem_linha_em_branco(self, monkeypatch, qtd_analise_mc, qtd_cancel_mc):
        html = self._html(monkeypatch, qtd_analise_mc, qtd_cancel_mc)
        brancas = [
            i for i, linha in enumerate(html.splitlines()) if not linha.strip()
        ]
        assert brancas == []

    def test_nota_mc_so_com_mc(self, monkeypatch):
        """Fora da temporada (MC = 0) nada aparece; com MC, uma nota por
        card com a parte EXCLUIDA (chaves ``*_mc``), formato
        "Nao inclui Margem Complementar (N · R$ X)"."""
        sem = self._html(monkeypatch, 0, 0)
        assert "Margem Complementar" not in sem
        com = self._html(monkeypatch, 3, 2)
        assert com.count("Não inclui Margem Complementar") == 2
        assert "Não inclui Margem Complementar (3 · R&#36; 3,0K)" in com
        assert "Não inclui Margem Complementar (2 · R&#36; 2,0K)" in com
        # O texto antigo ("dos quais MC") nao volta.
        assert "dos quais" not in com

    @pytest.mark.parametrize(
        "qtd_analise_mc,qtd_cancel_mc,esperado",
        [(3, 0, "(3 · "), (0, 2, "(2 · ")],
        ids=["so-analise", "so-cancel"],
    )
    def test_nota_so_no_card_com_mc(
        self, monkeypatch, qtd_analise_mc, qtd_cancel_mc, esperado
    ):
        html = self._html(monkeypatch, qtd_analise_mc, qtd_cancel_mc)
        assert html.count("Não inclui Margem Complementar") == 1
        assert f"Não inclui Margem Complementar {esperado}" in html


@pytest.mark.unit
class TestCardsSemPagosNotaMc:
    """Cards Em Análise / Cancelados de ``ui/kpi_cards.py`` (ramo "sem
    pagos" do ``app.py``): mesma nota "Não inclui", só com MC > 0."""

    @staticmethod
    def _html(monkeypatch, card, kpis):
        from src.dashboard.ui import kpi_cards as mod

        capturado = []
        monkeypatch.setattr(
            mod.st, "markdown", lambda body, **_k: capturado.append(body)
        )
        getattr(mod, card)(kpis)
        assert len(capturado) == 1
        return capturado[0]

    def test_em_analise_com_mc(self, monkeypatch):
        html = self._html(monkeypatch, "_card_em_analise", {
            "valor_analise": 1000.0, "qtd_analise": 4,
            "qtd_analise_mc": 3, "valor_analise_mc": 3000.0,
        })
        assert "Não inclui Margem Complementar (3 · R&#36; 3,0K)" in html
        assert "\n" not in html  # HTML em linha unica

    def test_em_analise_sem_mc(self, monkeypatch):
        html = self._html(monkeypatch, "_card_em_analise", {
            "valor_analise": 1000.0, "qtd_analise": 4,
            "qtd_analise_mc": 0, "valor_analise_mc": 0,
        })
        assert "Margem Complementar" not in html

    def test_cancelados_com_mc(self, monkeypatch):
        html = self._html(monkeypatch, "_card_cancelados", {
            "valor_cancelados": 500.0, "qtd_cancelados": 2,
            "indice_perda": 10.0, "qtd_redigitadas": 1,
            "qtd_recuperadas": 0,
            "qtd_cancelados_mc": 2, "valor_cancelados_mc": 2000.0,
        })
        assert "Não inclui Margem Complementar (2 · R&#36; 2,0K)" in html
        assert "1 redigitada" in html

    def test_cancelados_sem_mc(self, monkeypatch):
        html = self._html(monkeypatch, "_card_cancelados", {
            "valor_cancelados": 500.0, "qtd_cancelados": 2,
            "indice_perda": 10.0,
        })
        assert "Margem Complementar" not in html
