"""
Testes do helper puro ``_card_contexto`` de
``src/dashboard/ui/kpi_cards_reforma.py``.

Streamlit importa em modo bare (sem servidor); o helper é uma função
pura de string e não chama ``st.*``.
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
    "dos quais MC" viravam "" numa linha propria.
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

    def test_linha_mc_so_com_mc(self, monkeypatch):
        assert "dos quais MC" not in self._html(monkeypatch, 0, 0)
        assert self._html(monkeypatch, 3, 2).count("dos quais MC") == 2
