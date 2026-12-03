"""
Seletores de ``assets/dashboard_style.css`` contra o Streamlit instalado.

CSS com seletor que não casa não falha nem avisa: só deixa de aplicar.
Foi assim que as pills de navegação ficaram com o estilo padrão do
Streamlit desde o upgrade para a 1.66 — as regras miravam
``[data-testid="stBaseButton-pills"]``, que a versão nova não gera mais
(medido no navegador em 2026-12-02; progress do dia).

A catraca lê o bundle JS do frontend **instalado** e exige que todo
``data-testid`` citado no stylesheet exista nele. O próximo upgrade que
renomear um testid quebra este teste, em vez de quebrar a tela calado.
"""
import re
from pathlib import Path

import pytest
import streamlit

_CSS = Path(__file__).resolve().parent.parent / "assets" / "dashboard_style.css"
_BUNDLE_DIR = Path(streamlit.__file__).parent / "static" / "static" / "js"

# Mortos ANTES desta catraca, deixados para decisão (não apagar código
# sem instrução). Quando corrigir, tire daqui: o teste exige a lista
# exata.
#   stSidebarCollapsedControl — CSS da tela de login; o botão de reabrir
#   a sidebar hoje é stExpandSidebarButton.
_MORTOS_CONHECIDOS = {"stSidebarCollapsedControl"}


@pytest.fixture(scope="module")
def bundle() -> str:
    arquivos = sorted(_BUNDLE_DIR.glob("*.js"))
    assert arquivos, f"bundle do Streamlit nao encontrado em {_BUNDLE_DIR}"
    return "".join(
        a.read_text(encoding="utf-8", errors="ignore") for a in arquivos
    )


def _css_sem_comentarios() -> str:
    """Comentario pode citar seletor antigo de proposito (historico)."""
    return re.sub(r"/\*.*?\*/", "", _CSS.read_text(encoding="utf-8"), flags=re.S)


def _testids_do_css() -> set[str]:
    return set(
        re.findall(r'data-testid="?([A-Za-z0-9_-]+)"?\]', _css_sem_comentarios())
    )


@pytest.mark.unit
class TestSeletoresDoStylesheet:
    def test_detector_acha_os_testids(self):
        """Sanidade: um detector vazio faria a catraca passar."""
        assert "stButtonGroup" in _testids_do_css()

    def test_todo_testid_existe_no_streamlit_instalado(self, bundle):
        ausentes = {t for t in _testids_do_css() if t not in bundle}
        assert ausentes == _MORTOS_CONHECIDOS

    def test_pills_usam_atributos_que_o_streamlit_gera(self, bundle):
        """As regras de pill miram ``button[data-variant="pills"]`` com
        ``aria-checked``; os dois atributos precisam existir no bundle."""
        css = _css_sem_comentarios()
        assert 'button[data-variant="pills"][aria-checked="true"]' in css
        assert "stBaseButton-pills" not in css
        assert "data-variant" in bundle and "aria-checked" in bundle
