"""
Separador de seção nativo — substitui ``sac.divider`` (12/2026).

Cada ``sac.divider`` era um iframe que executava o bundle do
``streamlit-antd-components`` (2,4 MB de JS). Medido num repro isolado:
6 separadores custavam ~430 ms de thread principal no navegador e +28 MB
de heap; os mesmos 6 em HTML nativo, ~30 ms (progress 2026-12-02). E,
por viver em iframe, o ``sac`` dependia da injeção de JS de
``ui/theme.py`` para o modo escuro — que falha na primeira visita.

Aqui é um ``st.html`` no próprio documento: herda as variáveis
``--mg-*`` do tema (modo escuro sem JS) e o estilo mora em
``assets/dashboard_style.css`` (``.mg-divisor``). ``st.html`` e não
``st.markdown`` porque o rótulo não passa por markdown — um ``$`` não
vira LaTeX e um ``_`` no nome do ícone não vira itálico.

Ícones são Material Symbols (mesmo vocabulário do ``st.pills`` da
navegação); a fonte já é carregada pelo Streamlit. Nomes válidos:
``streamlit.material_icon_names.ALL_MATERIAL_ICONS``.
"""

import html
from typing import Optional

import streamlit as st

# Cor do rótulo e do ícone. A linha é sempre neutra. Cor comunica
# hierarquia (azul = seção principal, cinza = subseção), não status —
# ver conventions.md.
CORES_DIVISOR = frozenset({"blue", "gray", "green", "orange"})


def html_divisor(
    label: str,
    icon: Optional[str] = None,
    color: str = "gray",
) -> str:
    """HTML do separador. Separado de ``divisor`` para teste sem Streamlit."""
    if color not in CORES_DIVISOR:
        raise ValueError(
            f"cor de divisor desconhecida: {color!r} "
            f"(use uma de {sorted(CORES_DIVISOR)})"
        )
    icone = (
        f'<span class="mg-divisor__icone" aria-hidden="true">'
        f"{html.escape(icon)}</span>"
        if icon
        else ""
    )
    return (
        f'<div class="mg-divisor mg-divisor--{color}" role="separator">'
        f"{icone}<span>{html.escape(label)}</span></div>"
    )


def divisor(
    label: str,
    icon: Optional[str] = None,
    color: str = "gray",
) -> None:
    """Separador de seção: ícone + rótulo à esquerda e linha até a borda.

    Mesmos parâmetros do ``sac.divider`` que substitui, menos ``align``
    (todo uso era ``"left"``). ``icon`` é nome de Material Symbol
    (ex.: ``"bar_chart"``), não de Bootstrap Icons.
    """
    st.html(html_divisor(label, icon, color))
