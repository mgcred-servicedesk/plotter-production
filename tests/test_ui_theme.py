"""
Tema do dashboard (``ui/theme.py``): fonte única no tema nativo.

O Streamlit pinta widgets e tabelas com ``[theme.light]``/``[theme.dark]``
do ``config.toml`` e guarda a escolha no navegador. O Python só registra o
pedido do toggle; o script de ``aplicar_tema`` aciona o menu nativo e
mantém ``html[data-theme]`` igual ao que está na tela.

O comportamento no navegador (troca pelo toggle e pelo sistema
operacional, F5, menu do admin, trava contra laço) foi validado com
Playwright em 12/2026; aqui ficam as partes que o Python decide.
"""
import ast
import json
import re
import tomllib
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.dashboard import loaders
from src.dashboard.ui.theme import _NATIVE_THEME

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


def _cfg_do_script(at: AppTest) -> dict:
    """Configuração que o Python passou ao script do tema neste run."""
    return json.loads(
        re.search(r"const cfg = (\{.*\});", _script_do_tema(at)).group(1)
    )


@pytest.mark.unit
class TestTemaNativoNoConfig:
    def test_cores_iguais_a_native_theme(self):
        """As cores dos gráficos e do ``sac`` saem de ``_NATIVE_THEME``;
        as dos widgets, do ``config.toml``. Divergir não falha nem avisa."""
        tema = tomllib.loads(
            (_RAIZ / ".streamlit" / "config.toml").read_text(encoding="utf-8")
        )["theme"]
        assert {t: tema[t] for t in ("light", "dark")} == _NATIVE_THEME
        # `base` fixa um tema só e desliga o duplo.
        assert "base" not in tema


@pytest.mark.unit
class TestPedidoDeTema:
    """O navegador só informa o tema novo na interação seguinte: o pedido
    do toggle cobre o run do clique, e mais nenhum."""

    @pytest.fixture
    def at(self, monkeypatch):
        def _falha(*a, **k):
            raise RuntimeError("sem banco no teste")

        monkeypatch.setattr(loaders, "carregar_periodo_dashboard", _falha)
        at = AppTest.from_file(_APP, default_timeout=60)
        at.session_state["usuario_logado"] = {
            "nome": "Teste", "perfil": "admin", "escopo": [],
        }
        at.session_state["periodo_padrao_carregado"] = True
        at.context["theme"] = "light"
        return at.run()

    def test_sem_pedido_segue_o_navegador(self, at):
        assert _cfg_do_script(at)["tema"] == "light"
        at.context["theme"] = "dark"
        at.run()
        cfg = _cfg_do_script(at)
        assert (cfg["tema"], cfg["pedido"]) == ("dark", "")

    def test_navegador_sem_tema_cai_no_claro(self, at):
        at.context.clear()
        at.run()
        assert _cfg_do_script(at)["tema"] == "light"

    def test_pedido_vale_um_run(self, at):
        at.button(key="theme_mode_dark").click().run()
        cfg = _cfg_do_script(at)
        assert (cfg["tema"], cfg["pedido"]) == ("dark", "Dark")
        # Consumido: o run seguinte volta a ler o navegador.
        at.run()
        cfg = _cfg_do_script(at)
        assert (cfg["tema"], cfg["pedido"]) == ("light", "")

    def test_sistema_nao_inventa_tema(self, at):
        """O Python não sabe o tema do SO: desenha com o atual, e o
        script pede outro run se o navegador virar."""
        at.button(key="theme_mode_system").click().run()
        cfg = _cfg_do_script(at)
        assert (cfg["tema"], cfg["pedido"]) == ("light", "System")

    def test_repetir_o_pedido_muda_o_srcdoc(self, at):
        """Com ``srcdoc`` idêntico o iframe não recarrega, e o segundo
        clique não faria nada."""
        at.button(key="theme_mode_dark").click().run()
        primeiro = _script_do_tema(at)
        at.button(key="theme_mode_dark").click().run()
        assert _script_do_tema(at) != primeiro

    def test_css_nao_define_color_scheme(self, at):
        """O script lê o tema nativo do ``color-scheme`` do ``.stApp``:
        defini-lo no nosso CSS esconderia a troca."""
        css = "".join(m.value for m in at.markdown)
        assert "--mg-bg" in css
        assert not re.search(r"color-scheme\s*:", css)
