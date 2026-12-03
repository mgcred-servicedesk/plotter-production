"""
Separador de seção nativo (``components/divisor.py``), que substituiu o
``sac.divider`` em 12/2026.

Cada ``sac.divider`` era um iframe com 2,4 MB de JS: 6 deles custavam
~430 ms de thread principal no navegador, contra ~30 ms nativos
(progress 2026-12-02). Os testes travam as duas coisas que a troca
poderia deixar escapar em silêncio:

- nome de ícone inválido — o Material Symbols desenha o TEXTO do nome
  quando a ligadura não existe (``calendar-check`` vira palavra na tela);
- ``sac.divider`` voltando por copiar-e-colar de código antigo.
"""
import ast
from pathlib import Path

import pytest
from streamlit.material_icon_names import ALL_MATERIAL_ICONS

from src.dashboard.components.divisor import CORES_DIVISOR, html_divisor

_SRC = Path(__file__).resolve().parent.parent / "src"
_APP = Path(__file__).resolve().parent.parent / "app.py"

# Funcoes que repassam o icone ao `divisor` (posicao do argumento icone).
_REPASSAM_ICONE = {"divisor": 1, "_divider": 1, "_divider_quadro": 1, "_divider_titulo": 1}


def _arquivos():
    return [*sorted(_SRC.rglob("*.py")), _APP]


def _icones_literais():
    """(arquivo:linha, nome) de todo icone literal que chega ao divisor."""
    achados = []
    for arq in _arquivos():
        for n in ast.walk(ast.parse(arq.read_text(encoding="utf-8"))):
            if not isinstance(n, ast.Call):
                continue
            nome = ast.unparse(n.func).rsplit(".", 1)[-1]
            candidatos = []
            if nome in _REPASSAM_ICONE:
                i = _REPASSAM_ICONE[nome]
                if len(n.args) > i:
                    candidatos.append(n.args[i])
                candidatos += [k.value for k in n.keywords if k.arg == "icon"]
            # detalhes_cards repassa `icone=` ate o _divider_titulo
            candidatos += [k.value for k in n.keywords if k.arg == "icone"]
            for c in candidatos:
                if isinstance(c, ast.Constant) and isinstance(c.value, str):
                    achados.append((f"{arq.name}:{n.lineno}", c.value))
    return achados


@pytest.mark.unit
class TestIconesValidos:
    def test_detector_acha_os_icones(self):
        """Sanidade: um detector vazio faria o teste abaixo passar."""
        assert len(_icones_literais()) >= 30

    def test_todo_icone_e_material_symbol(self):
        invalidos = [
            (onde, nome) for onde, nome in _icones_literais()
            if nome not in ALL_MATERIAL_ICONS
        ]
        assert invalidos == []


@pytest.mark.unit
class TestSemSacDivider:
    def test_nenhum_sac_divider_no_codigo(self):
        usos = [
            f"{arq.name}:{n.lineno}"
            for arq in _arquivos()
            for n in ast.walk(ast.parse(arq.read_text(encoding="utf-8")))
            if isinstance(n, ast.Call) and ast.unparse(n.func) == "sac.divider"
        ]
        assert usos == []


@pytest.mark.unit
class TestHtmlDivisor:
    def test_rotulo_icone_e_cor(self):
        h = html_divisor("Analise de Produtos", "sell", "blue")
        assert 'class="mg-divisor mg-divisor--blue"' in h
        assert '<span class="mg-divisor__icone" aria-hidden="true">sell</span>' in h
        assert "<span>Analise de Produtos</span>" in h

    def test_sem_icone(self):
        h = html_divisor("Metas do time")
        assert "mg-divisor__icone" not in h
        assert "mg-divisor--gray" in h

    def test_rotulo_e_escapado(self):
        h = html_divisor('Loja <b>"A"</b> & R$ 5', None, "gray")
        assert "<b>" not in h
        assert "&lt;b&gt;&quot;A&quot;&lt;/b&gt; &amp; R$ 5" in h

    @pytest.mark.parametrize("cor", sorted(CORES_DIVISOR))
    def test_toda_cor_tem_regra_no_css(self, cor):
        css = (
            Path(__file__).resolve().parent.parent
            / "assets" / "dashboard_style.css"
        ).read_text(encoding="utf-8")
        # gray e a cor base (.mg-divisor); as demais tem classe propria
        assert cor == "gray" or f".mg-divisor--{cor}" in css

    def test_spans_herdam_a_cor_da_variante(self):
        """A folha tem `p, span, ... { color: var(--mg-text) !important }`.
        Sem esta regra o rotulo e o icone saem na cor do texto e a
        variante (--blue etc.) so pinta a linha — medido no navegador."""
        css = (
            Path(__file__).resolve().parent.parent
            / "assets" / "dashboard_style.css"
        ).read_text(encoding="utf-8")
        bloco = css.split(".mg-divisor > span {", 1)[1].split("}", 1)[0]
        assert "color: inherit !important" in bloco

    def test_cor_desconhecida_falha_alto(self):
        with pytest.raises(ValueError, match="violet"):
            html_divisor("Rankings por Regiao", "location_on", "violet")
