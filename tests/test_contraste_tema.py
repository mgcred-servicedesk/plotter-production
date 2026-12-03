"""
Contraste do texto nos dois temas (WCAG AA: 4,5:1).

Em 12/2026, 28% dos textos do tema claro ficavam abaixo do mínimo e
etiquetas de prioridade sumiam no escuro: os cards usavam a mesma cor de
status para borda e texto, em hex que não muda com o tema. Texto de
status usa os tokens ``--mg-*-text`` de ``ui/theme.py``; aqui fica a
conta que garante que eles são legíveis.
"""
import re
from pathlib import Path

import pytest

from src.dashboard.ui import theme, theme_claro_avancado
from src.dashboard.ui.colors import (
    get_churn_status,
    get_ritmo_status,
    get_status_bg_color,
    get_status_full,
    get_status_text_color,
)
from src.dashboard.ui.prioridades_acao import _html_card_loja

_UI = Path(theme.__file__).resolve().parent
_MINIMO = 4.5

# Paletas: único lugar com hex. O resto da UI usa tokens.
_PALETAS = {"theme.py", "theme_claro_avancado.py", "colors.py", "charts.py"}
_HEX = re.compile(r"(?<!&)#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")

_STATUS = ("success", "warning", "danger", "primary")


def _tokens(css: str) -> dict[str, str]:
    return dict(re.findall(r"(--[\w-]+):\s*([^;]+);", css))


def _tokens_do_tema(tema: str) -> dict[str, str]:
    tokens = _tokens(theme._CSS_VARS[tema])
    if tema == "light":
        # A camada Aurora troca os fundos do claro.
        aurora = theme_claro_avancado._CSS
        bloco = aurora.split(':root[data-theme="light"] {', 1)[1]
        tokens |= _tokens(bloco.split("}", 1)[0])
    return tokens


def _rgba(cor: str) -> tuple[float, float, float, float]:
    if cor.startswith("#"):
        r, g, b = (int(cor[i:i + 2], 16) for i in (1, 3, 5))
        return r, g, b, 1.0
    r, g, b, a = (float(x) for x in re.findall(r"[\d.]+", cor))
    return r, g, b, a


def _sobre(cor: str, fundo: str) -> str:
    """Compõe ``cor`` (com alfa) sobre um fundo opaco."""
    *c, a = _rgba(cor)
    f = _rgba(fundo)
    return "#" + "".join(
        f"{round(x * a + y * (1 - a)):02x}" for x, y in zip(c, f)
    )


def _contraste(a: str, b: str) -> float:
    def lum(cor: str) -> float:
        canais = [v / 255 for v in _rgba(cor)[:3]]
        r, g, b_ = (
            v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
            for v in canais
        )
        return 0.2126 * r + 0.7152 * g + 0.0722 * b_

    claro, escuro = sorted((lum(a), lum(b)), reverse=True)
    return (claro + 0.05) / (escuro + 0.05)


def _pares(tema: str) -> dict[str, tuple[str, str]]:
    """``{rótulo: (cor do texto, fundo)}`` usados na tela."""
    t = _tokens_do_tema(tema)
    fundos = {
        n: t[f"--mg-{n}"]
        for n in ("bg", "surface", "surface-elevated", "sidebar-bg")
    }
    if tema == "light":
        fundos["vidro"] = _sobre(t["--tca-glass-bg"], t["--mg-bg"])

    pares = {}
    for nome, fundo in fundos.items():
        for txt in ("text", "text-muted", "text-subtle", "text-secondary"):
            pares[f"{txt} em {nome}"] = (t[f"--mg-{txt}"], fundo)
        for s in _STATUS:
            cor = t[f"--mg-{s}-text"]
            pares[f"{s}-text em {nome}"] = (cor, fundo)
            suave = _sobre(t[f"--mg-{s}-soft"], fundo)
            pares[f"{s}-text em {s}-soft/{nome}"] = (cor, suave)
    for s in _STATUS:
        # Número do card de prioridade: fundo na cor do texto de status.
        pares[f"surface em {s}-text"] = (
            t["--mg-surface"], t[f"--mg-{s}-text"],
        )
    pares["on-primary em primary"] = (t["--mg-on-primary"], t["--mg-primary"])
    return pares


@pytest.mark.unit
class TestContrasteDosTokens:
    def test_conta_do_contraste(self):
        assert _contraste("#000000", "#FFFFFF") == pytest.approx(21)
        assert _contraste("#777777", "#FFFFFF") == pytest.approx(4.48, abs=0.01)

    @pytest.mark.parametrize("tema", ["light", "dark"])
    def test_texto_legivel_em_todo_fundo(self, tema):
        baixos = {
            rotulo: round(c, 2)
            for rotulo, par in _pares(tema).items()
            if (c := _contraste(*par)) < _MINIMO
        }
        assert baixos == {}


@pytest.mark.unit
class TestStatusComoTexto:
    def test_ui_sem_hex_fora_das_paletas(self):
        """Hex não muda com o tema. Guardado numa variável, vira
        ``color:`` linhas depois — por isso a regra vale para o arquivo."""
        achados = [
            f"{arq.name}:{i}: {linha.strip()}"
            for arq in sorted(_UI.glob("*.py"))
            if arq.name not in _PALETAS
            for i, linha in enumerate(
                arq.read_text(encoding="utf-8").splitlines(), 1
            )
            if _HEX.search(linha)
        ]
        assert achados == []

    @pytest.mark.parametrize("perc", [0, 60, 100])
    def test_funcoes_de_texto_devolvem_token(self, perc):
        for cor in (
            get_status_text_color(perc),
            get_status_full(perc)[0],
            get_churn_status(perc)[0],
            get_ritmo_status(perc - 60)[0],
        ):
            assert re.fullmatch(r"var\(--mg-\w+-text\)", cor)
        assert re.fullmatch(r"var\(--mg-\w+-soft\)", get_status_bg_color(perc))

    def test_card_de_prioridade_so_usa_hex_na_borda(self):
        """``get_status_color`` (hex) é de borda: em texto, some no claro."""
        item = {"consultor": "C", "perc_media": 30.0}
        html = _html_card_loja(1, {
            "perc_ating": 50.0, "loja": "L", "valor": 1.0, "meta": 2.0,
            "consultores_baixa_perf": [item],
            "produtos_baixa_perf": [{"produto": "P", "perc": 70.0}],
        })
        assert "border-left-color: #" in html
        assert not re.search(r"(?<![-\w])(?:color|background):\s*#", html)
