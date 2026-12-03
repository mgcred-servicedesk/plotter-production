"""
Script de tema (``ui/theme.py::aplicar_tema``), corrigido em 12/2026.

O que estava errado (medido no navegador, progress 2026-12-02):

- ``html[data-theme]`` era marcado por um ``<script>`` em ``st.markdown``,
  que nunca executa: o atributo ficava ``null``.
- No modo "system", a recarga para o tema do SO partia do iframe e o
  sandbox do ``st.iframe`` a bloqueava; o ``return`` logo depois pulava a
  tematização dos iframes do ``sac``.

O comportamento no navegador (recarga única antes do login, nenhuma
depois, iframes tematizados, troca de tema no meio da sessão) foi
validado com Playwright; aqui ficam as partes que o Python decide.
"""
import ast
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.dashboard import loaders

_RAIZ = Path(__file__).resolve().parent.parent
_APP = str(_RAIZ / "app.py")


@pytest.mark.unit
class TestScriptSoEmIframe:
    def test_nenhum_script_em_markdown_ou_html(self):
        """``<script>`` em ``st.markdown``/``st.html`` não executa — e não
        falha nem avisa. Script vai em ``st.iframe``."""
        achados = []
        for arq in [*sorted((_RAIZ / "src").rglob("*.py")), Path(_APP)]:
            for n in ast.walk(ast.parse(arq.read_text(encoding="utf-8"))):
                if (
                    isinstance(n, ast.Call)
                    and ast.unparse(n.func) in ("st.markdown", "st.html")
                    and n.args
                    and "<script" in ast.unparse(n.args[0])
                ):
                    achados.append(f"{arq.name}:{n.lineno}")
        assert achados == []


def _script_do_tema(at: AppTest) -> str:
    def walk(no):
        filhos = getattr(no, "children", None)
        if isinstance(filhos, dict):
            for c in filhos.values():
                yield from walk(c)
        else:
            yield no

    for no in walk(at.main):
        srcdoc = getattr(getattr(no, "proto", None), "srcdoc", "") or ""
        if "mgcred-theme" in srcdoc:
            return srcdoc
    raise AssertionError("iframe do script de tema nao encontrado")


@pytest.mark.unit
class TestRecargaSoAntesDoLogin:
    """Recarregar a página cria sessão nova do Streamlit: o login se
    perde. O ``app.py`` só libera a recarga do tema do SO sem login."""

    @pytest.fixture(autouse=True)
    def _sem_banco(self, monkeypatch):
        def _falha(*a, **k):
            raise RuntimeError("sem banco no teste")

        monkeypatch.setattr(loaders, "carregar_periodo_dashboard", _falha)

    def test_sem_login_libera(self):
        at = AppTest.from_file(_APP, default_timeout=60)
        at.run()
        script = _script_do_tema(at)
        assert "'system' === 'system' && true" in script

    def test_logado_nao_libera(self):
        at = AppTest.from_file(_APP, default_timeout=60)
        at.session_state["usuario_logado"] = {
            "nome": "Teste", "perfil": "admin", "escopo": [],
        }
        at.session_state["periodo_padrao_carregado"] = True
        at.run()
        script = _script_do_tema(at)
        assert "'system' === 'system' && false" in script

    def test_modo_explicito_nao_recarrega(self):
        at = AppTest.from_file(_APP, default_timeout=60)
        at.session_state["theme_mode"] = "dark"
        at.run()
        script = _script_do_tema(at)
        assert "'dark' === 'system'" in script
        assert "const tema = 'dark';" in script
