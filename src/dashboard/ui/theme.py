"""
Sistema de tema (light/dark) e paletas de cores para
graficos Plotly.

Exporta:
  - ``CHART_COLORS`` — paleta de cores fixa para plots.
  - ``get_theme()`` — retorna o tema ativo ('light'/'dark').
  - ``set_theme_mode()`` — pede a troca do tema nativo.
  - ``chart_theme()`` — retorna paleta do tema ativo para
    uso em graficos Plotly.
  - ``aplicar_tema()`` — CSS custom properties + script que
    acompanha o tema nativo do Streamlit.
  - ``carregar_estilos_customizados()`` — injeta o CSS
    design system de ``assets/dashboard_style.css``.
  - ``ocultar_widgets_nativos()`` — esconde menu/deploy/status
    nativos do Streamlit.
  - ``render_overlay_fresh_login()`` — overlay de transicao
    exibido no primeiro run pos-login.
"""

import html
import json

import streamlit as st


# ─────────────────────────────────────────────────────────
# Design tokens — Fase 1 do redesign
#
# Paleta baseada em OKLCH (perceptually uniform) com
# fallback hex. Light = warm neutrals, dark = warm black
# (inspirado em Linear, Vercel, Stripe).
# ─────────────────────────────────────────────────────────

# Paleta estendida para graficos Plotly (CSS nao alcanca)
_CHART_THEME = {
    "light": {
        "text": "#1F2937",
        "text_secondary": "rgba(31,41,55,0.62)",
        "bg": "rgba(0,0,0,0)",
        "grid": "rgba(31,41,55,0.06)",
        "grid_zero": "rgba(31,41,55,0.12)",
        "tooltip_bg": "rgba(20,20,22,0.94)",
        "tooltip_text": "#FAFAF9",
        "border": "rgba(31,41,55,0.08)",
    },
    "dark": {
        "text": "#F5F4F2",
        "text_secondary": "rgba(245,244,242,0.58)",
        "bg": "rgba(0,0,0,0)",
        "grid": "rgba(245,244,242,0.05)",
        "grid_zero": "rgba(245,244,242,0.10)",
        "tooltip_bg": "rgba(10,10,11,0.96)",
        "tooltip_text": "#F5F4F2",
        "border": "rgba(245,244,242,0.08)",
    },
}

# Referencia das cores de ``[theme.light]``/``[theme.dark]`` em
# ``.streamlit/config.toml`` (um teste exige as duas iguais).
_NATIVE_THEME = {
    "light": {
        "primaryColor": "#3366E6",
        "backgroundColor": "#FAFAF9",
        "secondaryBackgroundColor": "#FFFFFF",
        "textColor": "#1F2937",
    },
    "dark": {
        "primaryColor": "#5C8FF7",
        "backgroundColor": "#0A0A0B",
        "secondaryBackgroundColor": "#141416",
        "textColor": "#F5F4F2",
    },
}

# Variaveis CSS por tema (--mg-*)
# - bg: app background
# - surface: card/surface background (antes: secondary-bg)
# - surface-elevated: popovers, dropdowns, tooltips
# - border: separadores sutis
# - border-strong: bordas de inputs, cards com peso
# - text / text-muted / text-subtle: hierarquia tipografica
# - {success,warning,danger,primary}-text: cor de TEXTO de status
#   (>= 4,5:1). Sem o sufixo, a cor e de borda, barra e icone.
# - on-primary: texto sobre fundo --mg-primary
# - shadow-{xs,sm,md,lg}: elevation system em camadas
_CSS_VARS = {
    "light": """
        --mg-primary: #3366E6;
        --mg-primary-hover: #2952C7;
        --mg-primary-soft: rgba(51,102,230,0.10);
        --mg-primary-ring: rgba(51,102,230,0.22);

        --mg-bg: #FAFAF9;
        --mg-surface: #FFFFFF;
        --mg-surface-elevated: #FFFFFF;
        --mg-sidebar-bg: #FFFFFF;
        --mg-secondary-bg: #FFFFFF;

        --mg-text: #1F2937;
        --mg-text-muted: #565E6C;
        --mg-text-subtle: #565E6C;
        --mg-text-secondary: #565E6C;

        --mg-border: #EBEAE8;
        --mg-border-strong: #D9D8D4;
        --mg-card-border: #EBEAE8;

        --mg-hover-bg: rgba(51,102,230,0.05);
        --mg-scrollbar: rgba(31,41,55,0.18);

        --mg-success: #10A37F;
        --mg-success-soft: rgba(16,163,127,0.10);
        --mg-warning: #D97706;
        --mg-warning-soft: rgba(217,119,6,0.10);
        --mg-danger: #DC2626;
        --mg-danger-soft: rgba(220,38,38,0.10);

        --mg-primary-text: #2952C7;
        --mg-on-primary: #FFFFFF;
        --mg-success-text: #065F46;
        --mg-warning-text: #92400E;
        --mg-danger-text: #991B1B;

        --mg-shadow-xs: 0 1px 2px rgba(17,24,39,0.04);
        --mg-shadow-sm: 0 2px 4px rgba(17,24,39,0.05),
                        0 1px 2px rgba(17,24,39,0.04);
        --mg-shadow-md: 0 4px 8px rgba(17,24,39,0.06),
                        0 2px 4px rgba(17,24,39,0.04);
        --mg-shadow-lg: 0 12px 24px rgba(17,24,39,0.08),
                        0 4px 8px rgba(17,24,39,0.05);

        --mg-shadow: var(--mg-shadow-xs);
        --mg-shadow-hover: var(--mg-shadow-md);

        --mg-gradient-1: linear-gradient(180deg, #3366E6, #5C8FF7);
        --mg-gradient-2: linear-gradient(180deg, #10A37F, #34D399);
        --mg-gradient-3: linear-gradient(180deg, #D97706, #FBBF24);
        --mg-gradient-4: linear-gradient(180deg, #10A37F, #5EEAD4);
    """,
    "dark": """
        --mg-primary: #5C8FF7;
        --mg-primary-hover: #7AA5F9;
        --mg-primary-soft: rgba(92,143,247,0.14);
        --mg-primary-ring: rgba(92,143,247,0.32);

        --mg-bg: #0A0A0B;
        --mg-surface: #141416;
        --mg-surface-elevated: #1C1C1F;
        --mg-sidebar-bg: #101012;
        --mg-secondary-bg: #141416;

        --mg-text: #F5F4F2;
        --mg-text-muted: #9A9A9F;
        --mg-text-subtle: #8A8A90;
        --mg-text-secondary: #9A9A9F;

        --mg-border: #1F1F22;
        --mg-border-strong: #2A2A2E;
        --mg-card-border: #1F1F22;

        --mg-hover-bg: rgba(92,143,247,0.08);
        --mg-scrollbar: rgba(245,244,242,0.14);

        --mg-success: #34D399;
        --mg-success-soft: rgba(52,211,153,0.14);
        --mg-warning: #FBBF24;
        --mg-warning-soft: rgba(251,191,36,0.14);
        --mg-danger: #F87171;
        --mg-danger-soft: rgba(248,113,113,0.14);

        --mg-primary-text: #7AA5F9;
        --mg-on-primary: #0A0A0B;
        --mg-success-text: #34D399;
        --mg-warning-text: #FBBF24;
        --mg-danger-text: #F87171;

        --mg-shadow-xs: 0 1px 2px rgba(0,0,0,0.30);
        --mg-shadow-sm: 0 2px 4px rgba(0,0,0,0.35),
                        0 1px 2px rgba(0,0,0,0.30),
                        inset 0 1px 0 rgba(255,255,255,0.03);
        --mg-shadow-md: 0 4px 12px rgba(0,0,0,0.45),
                        0 2px 4px rgba(0,0,0,0.35),
                        inset 0 1px 0 rgba(255,255,255,0.04);
        --mg-shadow-lg: 0 16px 32px rgba(0,0,0,0.55),
                        0 6px 12px rgba(0,0,0,0.40),
                        inset 0 1px 0 rgba(255,255,255,0.05);

        --mg-shadow: var(--mg-shadow-xs);
        --mg-shadow-hover: var(--mg-shadow-md);

        --mg-gradient-1: linear-gradient(180deg, #5C8FF7, #93B5FA);
        --mg-gradient-2: linear-gradient(180deg, #34D399, #6EE7B7);
        --mg-gradient-3: linear-gradient(180deg, #FBBF24, #FDE047);
        --mg-gradient-4: linear-gradient(180deg, #34D399, #5EEAD4);
    """,
}


# Paleta de cores para graficos (tokens semanticos).
# Sequencia pensada para categorias distintas em series
# comparadas — mantem ordem estavel entre temas.
CHART_COLORS = {
    "primary": "#3366E6",
    "primary_dark": "#2952C7",
    "secondary": "#10A37F",
    "success": "#10A37F",
    "danger": "#DC2626",
    "warning": "#D97706",
    "neutral": "#6B7280",
    "purple": "#7C3AED",
    "rose": "#E11D48",
    "seq": [
        "#3366E6",
        "#10A37F",
        "#D97706",
        "#7C3AED",
        "#0EA5E9",
        "#E11D48",
        "#14B8A6",
        "#6B7280",
    ],
}


def set_theme_mode(mode: str) -> None:
    """Pede a troca do tema nativo (``'light'``/``'dark'``/``'system'``).

    Quem guarda a escolha e o Streamlit, no navegador. Aqui fica so o
    pedido, que o proximo ``aplicar_tema()`` consome. O contador muda o
    ``srcdoc``: com ele identico o iframe nao recarrega, e repetir o
    mesmo pedido nao faria nada.
    """
    if mode not in _ITEM_MENU_TEMA:
        return
    st.session_state["_tema_pedido"] = mode
    st.session_state["_tema_pedido_n"] = (
        st.session_state.get("_tema_pedido_n", 0) + 1
    )


def _tema_nativo() -> str:
    """Tema que o navegador informou ('light' se nao informou: AppTest)."""
    return st.context.theme.type or "light"


def get_theme() -> str:
    """Tema deste run ('light'/'dark'), resolvido em ``aplicar_tema()``."""
    return st.session_state.get("theme") or _tema_nativo()


def chart_theme() -> dict:
    """Retorna paleta de cores para graficos Plotly."""
    return _CHART_THEME[get_theme()]


# Rotulo do item de tema no menu nativo, por modo do toggle.
_ITEM_MENU_TEMA = {"light": "Light", "dark": "Dark", "system": "System"}

# Roda em ``st.iframe`` (same-origin, alcanca window.parent); ``__CFG__``
# vira o JSON montado em ``aplicar_tema``. Trocar o ``srcdoc`` mata os
# observers e timers da versao anterior deste script.
_SCRIPT_TEMA = """<script>
(function() {
    const cfg = __CFG__;
    const p = window.parent;
    const d = p.document;
    const html = d.documentElement;
    const ID_VEU = 'mgcred-menu-oculto';
    let trocando = false;

    const menuAberto = () => d.querySelector('[data-testid="stMainMenuPopover"]');
    const botaoMenu = () => d.querySelector('[data-testid="stMainMenuButton"]');

    // Tema nativo que esta na tela (o .stApp recebe color-scheme).
    function observado() {
        const app = d.querySelector('[data-testid="stApp"]');
        const cs = app ? p.getComputedStyle(app).colorScheme : '';
        return cs === 'dark' || cs === 'light' ? cs : cfg.tema;
    }

    // ── iframes do sac: CSS do pai nao atravessa o iframe ──
    // O sac atual desenha com Mantine e segue o tema nativo: as regras
    // .ant-segmented nao casam com nada hoje (medido em 12/2026).
    function inject(iframe) {
        try {
            const doc = iframe.contentDocument
                     || iframe.contentWindow.document;
            if (!doc || !doc.documentElement) return;
            let s = doc.getElementById('mgcred-theme');
            if (!s) {
                s = doc.createElement('style');
                s.id = 'mgcred-theme';
                doc.head.appendChild(s);
            }
            const c = cfg.cores[observado()];
            s.textContent = `
                :root, body { background:transparent!important; color:${c.textColor}!important }
                .ant-segmented { background:${c.textColor}10!important }
                .ant-segmented-item-label { color:${c.textColor}!important }
                .ant-segmented-item-selected .ant-segmented-item-label { color:${c.primaryColor}!important }
                .ant-segmented-thumb { background:${c.secondaryBackgroundColor}!important }
            `;
        } catch(e) {}
    }

    // Injeta agora E a cada `load`: iframe do mesmo dominio nasce com
    // contentDocument about:blank (nunca nulo), e o estilo escrito nele
    // se perdia quando o componente carregava.
    const ouvidos = new WeakSet();
    function tematizarIframes() {
        d.querySelectorAll('iframe').forEach(f => {
            inject(f);
            if (!ouvidos.has(f)) {
                ouvidos.add(f);
                f.addEventListener('load', () => inject(f));
            }
        });
    }

    // ── html[data-theme] segue o tema nativo, sem rerun ──
    function sincronizar() {
        const tema = observado();
        if (html.getAttribute('data-theme') !== tema) {
            html.setAttribute('data-theme', tema);
            tematizarIframes();
        }
        if (trocando) return;
        // O Python desenhou com outro tema (menu nativo, SO): um rerun
        // refaz graficos e logo. Um por tema — se o Python nao acatar,
        // a trava impede o laco.
        if (tema === cfg.tema) {
            p.__mgcred_tema_rerun = null;
        } else if (p.__mgcred_tema_rerun !== tema) {
            const bt = d.querySelector('.st-key-mgcred_tema_rerun button');
            if (bt) { p.__mgcred_tema_rerun = tema; bt.click(); }
        }
    }

    // ── pedido do toggle: aciona o item do menu nativo ──
    // O veu so existe durante o clique: o popover e um portal, e
    // esconde-lo sempre tiraria o menu do admin.
    function trocarTemaNativo(item) {
        const bt = botaoMenu();
        if (!bt) return;
        trocando = true;
        const foco = d.activeElement;
        const veu = d.createElement('style');
        veu.id = ID_VEU;
        veu.textContent = '[data-testid="stMainMenuPopover"] { visibility:hidden!important }';
        d.head.appendChild(veu);
        if (!menuAberto()) bt.click();
        let n = 0;
        const t = setInterval(() => {
            const alvo = d.querySelector(
                '[data-testid="stMainMenuItem-theme-' + item + '"]');
            if (!alvo && n++ < 40) return;
            clearInterval(t);
            if (alvo) alvo.click();
            // Escolher o tema nao fecha o menu.
            if (menuAberto()) bt.click();
            setTimeout(() => {
                veu.remove();
                if (foco) foco.focus({ preventScroll: true });
                trocando = false;
                sincronizar();
            }, 250);
        }, 25);
    }

    // Sobra de um pedido interrompido por outro rerun.
    const resto = d.getElementById(ID_VEU);
    if (resto) {
        if (menuAberto() && botaoMenu()) botaoMenu().click();
        resto.remove();
    }

    if (p.__mgcred_tema_obs) p.__mgcred_tema_obs.forEach(o => o.disconnect());
    const obsTema = new p.MutationObserver(sincronizar);
    obsTema.observe(d.querySelector('[data-testid="stApp"]'),
        { attributes: true, attributeFilter: ['class', 'style'] });
    const obsIframes = new p.MutationObserver(muts => {
        for (const m of muts)
            for (const n of m.addedNodes)
                if (n.tagName === 'IFRAME' || (n.querySelectorAll && n.querySelectorAll('iframe').length))
                    { setTimeout(tematizarIframes, 100); return; }
    });
    obsIframes.observe(d.body, { childList: true, subtree: true });
    p.__mgcred_tema_obs = [obsTema, obsIframes];

    if (cfg.pedido) trocarTemaNativo(cfg.pedido);
    sincronizar();
    tematizarIframes();
    setTimeout(tematizarIframes, 500);
    setTimeout(tematizarIframes, 1500);
})();
</script>"""


def aplicar_tema() -> None:
    """Resolve o tema deste run e injeta CSS (``--mg-*``) e script.

    Fonte unica: o tema nativo do Streamlit (``config.toml``). O pedido
    do toggle vale por UM run: o navegador so informa o tema novo na
    interacao seguinte, e ate la ``st.context`` ainda traz o antigo.

    Os tokens saem tres vezes: em ``:root`` com o tema que o Python
    conhece (primeira pintura) e em ``html[data-theme]`` para os dois,
    que o script alterna sem rerun.
    """
    pedido = st.session_state.pop("_tema_pedido", "")
    theme = pedido if pedido in _NATIVE_THEME else _tema_nativo()
    st.session_state["theme"] = theme

    # CSS custom properties — o CSS file usa var(--mg-*).
    # SEM color-scheme aqui: quem define e o tema nativo, e o script o le
    # do .stApp.
    st.markdown(
        f"""<style>
        :root {{ {_CSS_VARS[theme]}
            --primary-color: var(--mg-primary) !important;
            --background-color: var(--mg-bg) !important;
            --secondary-background-color: var(--mg-secondary-bg) !important;
            --text-color: var(--mg-text) !important;
        }}
        html[data-theme="light"] {{ {_CSS_VARS["light"]} }}
        html[data-theme="dark"] {{ {_CSS_VARS["dark"]} }}
        html, body, .stApp,
        [data-testid="stAppViewContainer"],
        .main, .main .block-container {{
            background-color: var(--mg-bg) !important;
            color: var(--mg-text) !important;
        }}
        [data-testid="stHeader"], header {{
            background-color: var(--mg-bg) !important;
        }}
        [data-testid="stBottomBlockContainer"] {{
            background-color: var(--mg-bg) !important;
        }}
        section[data-testid="stSidebar"],
        section[data-testid="stSidebar"] > div {{
            background-color: var(--mg-sidebar-bg) !important;
        }}
        /* Seletor de tema do menu nativo: o toggle da sidebar o aciona
           por script. Fora da vista, e nao display:none, porque o 1o
           item do menu recebe o foco do teclado. */
        [data-testid="stThemeSwitcher"] {{
            position: absolute !important;
            width: 1px !important;
            height: 1px !important;
            overflow: hidden !important;
            clip-path: inset(50%) !important;
        }}
        [data-testid="stThemeSwitcher"] + [data-testid="stMainMenuDivider"] {{
            display: none !important;
        }}
        /* O wrapper tambem: com 0px ele ainda ocupa o gap da pagina */
        [data-testid="stLayoutWrapper"]:has(> .st-key-mgcred_tema_rerun) {{
            display: none !important;
        }}
        </style>""",
        unsafe_allow_html=True,
    )

    # Clicado pelo script quando o tema nativo muda fora do toggle.
    with st.container(key="mgcred_tema_rerun"):
        st.button("Atualizar tema", key="btn_tema_rerun")

    cfg = {
        "tema": theme,
        "pedido": _ITEM_MENU_TEMA.get(pedido, ""),
        "n": st.session_state.get("_tema_pedido_n", 0),
        "cores": _NATIVE_THEME,
    }
    st.iframe(_SCRIPT_TEMA.replace("__CFG__", json.dumps(cfg)), height=1)


@st.cache_data(show_spinner=False)
def _ler_css(css_path: str, mtime: float) -> str:
    """Le o conteudo do CSS. Cache invalida quando ``mtime`` muda."""
    with open(css_path) as f:
        return f.read()


def carregar_estilos_customizados() -> None:
    """Carrega CSS customizado do dashboard (com cache por mtime)."""
    import os

    css_path = "assets/dashboard_style.css"
    try:
        mtime = os.path.getmtime(css_path)
        css_content = _ler_css(css_path, mtime)
        st.markdown(
            f"<style>/* CSS v{mtime} */\n{css_content}</style>",
            unsafe_allow_html=True,
        )
    except FileNotFoundError:
        pass


def ocultar_widgets_nativos() -> None:
    """Oculta widgets nativos do Streamlit (menu, deploy, animacao).

    Esconde os widgets **individualmente** — nunca o
    ``[data-testid="stHeader"]`` inteiro, pois o botao de reabrir a
    sidebar (``stExpandSidebarButton``) e renderizado dentro dele;
    esconde-lo junto deixa a sidebar sem forma de reabrir depois de
    colapsada.

    Quem decide *para quem* ocultar e o chamador (``app.py`` aplica
    apenas a nao-admins) — este modulo nao conhece perfil.
    """
    st.markdown(
        """<style>
        [data-testid="stMainMenu"],
        [data-testid="stAppDeployButton"],
        [data-testid="stStatusWidget"] { display: none !important; }
        </style>""",
        unsafe_allow_html=True,
    )


def render_overlay_fresh_login(nome: str) -> None:
    """Overlay de transicao para login recem-efetuado.

    Cobre o viewport inteiro (``position:fixed``, ``z-index:9999``)
    desde o inicio do run pos-login, ocultando qualquer residuo do
    formulario enquanto a sidebar e o skeleton carregam. A animacao
    CSS faz o fade-out automatico apos ~0.9 s, revelando o conteudo
    abaixo — nao ha rerun nem estado a limpar depois.

    ``nome`` (primeiro nome do usuario) e escapado antes de entrar
    no HTML. O chamador decide *quando* exibir, consumindo a flag
    ``_fresh_login`` de ``st.session_state``.
    """
    st.markdown(
        f"""
        <style>
        .mg-fresh-overlay {{
            position: fixed;
            inset: 0;
            background: var(--mg-secondary-bg, #f9fafc);
            z-index: 9999;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            gap: 0.75rem;
            animation: mg-fresh-out 0.35s ease 0.9s forwards;
        }}
        @keyframes mg-fresh-out {{
            to {{ opacity: 0; pointer-events: none; visibility: hidden; }}
        }}
        .mg-fresh-check {{
            width: 56px;
            height: 56px;
            background: #22c55e;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            color: #fff;
            font-size: 1.5rem;
            font-weight: 700;
            box-shadow: 0 4px 16px rgba(34,197,94,0.3);
        }}
        .mg-fresh-name {{
            font-size: 1.05rem;
            font-weight: 600;
            color: var(--mg-text, #1a1a2e);
            margin: 0;
        }}
        .mg-fresh-sub {{
            font-size: 0.82rem;
            color: var(--mg-text-secondary, rgba(26,26,46,0.55));
            margin: 0;
        }}
        </style>
        <div class="mg-fresh-overlay">
            <div class="mg-fresh-check">&#10003;</div>
            <p class="mg-fresh-name">Bem-vindo, {html.escape(nome)}!</p>
            <p class="mg-fresh-sub">Carregando dashboard&hellip;</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
