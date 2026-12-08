"""
Matriz de permissoes de UI por perfil de usuario.

Centraliza as decisoes de "quem ve o que" no dashboard.
Usado pelas abas e componentes para ocultar/exibir
elementos conforme o perfil efetivo (considera
'visualizar como' do admin).

Elementos (keys):
    tab_produtos          Aba Produtos (visao agregada)
    tab_regioes           Aba Regioes
    tab_rankings_lojas    Rankings globais de lojas
    tab_rankings_cons     Rankings de consultores
    tab_analiticos        Analiticos (heatmap, distribuicao)
    tab_evolucao          Evolucao temporal
    tab_em_analise        Pipeline em analise
    tab_detalhes          Tabela detalhada
    tab_pagamentos_online Estimativa horaria do extrator DNA
    tab_chat_ia           Aba Assistente de IA (chat com tool-use
                          sobre os KPIs ja calculados do periodo)
    cards_gerenciais      Cards agregados (num consultores,
                          ticket medio/consultor etc.)
    cards_drilldown       Botoes de detalhe (drill-down) dos
                          cards de contexto (Em Analise,
                          Cancelados, Medias)
    mc_acompanhamento     Pagina "Acompanhamento MC" (Margem
                          Complementar da temporada inteira),
                          cada perfil no seu recorte (aplicar_rls)
    resumo_lojas_pontuacao Resumo por loja no fim do Dashboard
                          de Pontuacao (pontos, projecao,
                          atingimento, meta diaria)
    resumo_lojas_por_regiao Flag 'Separar por região' desse resumo
    visualizar_como       Seletor 'Visualizar Como'
    gestao_usuarios       Pagina de gestao de usuarios
    atualizar_dados       Botao 'Atualizar Dados' da sidebar (limpa
                          caches compartilhados por todos os usuarios)
"""

from typing import Optional

# ── Matriz de visibilidade ───────────────────────────
# True  = perfil ve o elemento
# False = perfil NAO ve o elemento
MATRIZ: dict[str, dict[str, bool]] = {
    # Abas principais
    "tab_produtos": {
        "admin": True,
        "gestor": True,
        "gerente_comercial": True,
        "supervisor": True,
        "consultor": True,
    },
    "tab_regioes": {
        "admin": True,
        "gestor": True,
        "gerente_comercial": False,
        "supervisor": False,
        "consultor": False,
    },
    "tab_rankings_lojas": {
        "admin": True,
        "gestor": True,
        "gerente_comercial": True,
        "supervisor": True,
        "consultor": True,
    },
    "tab_rankings_cons": {
        "admin": True,
        "gestor": True,
        "gerente_comercial": True,
        "supervisor": True,
        "consultor": True,
    },
    "tab_analiticos": {
        "admin": True,
        "gestor": True,
        "gerente_comercial": True,
        "supervisor": True,
        "consultor": True,
    },
    "tab_evolucao": {
        "admin": True,
        "gestor": True,
        "gerente_comercial": True,
        "supervisor": True,
        "consultor": True,
    },
    "tab_em_analise": {
        "admin": True,
        "gestor": True,
        "gerente_comercial": True,
        "supervisor": True,
        "consultor": True,
    },
    "tab_detalhes": {
        "admin": True,
        "gestor": True,
        "gerente_comercial": True,
        "supervisor": True,
        "consultor": True,
    },
    "tab_pagamentos_online": {
        "admin": True,
        "gestor": True,
        "gerente_comercial": False,
        "supervisor": False,
        "consultor": False,
    },
    "tab_gestao": {
        "admin": True,
        "gestor": True,
        "gerente_comercial": True,
        "supervisor": False,
        "consultor": False,
    },
    # Aba visivel aos cinco perfis para sinalizar roadmap. No rollout
    # inicial, somente admin usa o chat; os demais perfis veem estado
    # "Em breve" no renderer da aba.
    "tab_chat_ia": {
        "admin": True,
        "gestor": True,
        "gerente_comercial": True,
        "supervisor": True,
        "consultor": True,
    },
    # Grupos de cards
    "cards_gerenciais": {
        "admin": True,
        "gestor": True,
        "gerente_comercial": True,
        "supervisor": True,
        "consultor": True,
    },
    "cards_medias_consultor_loja": {
        "admin": True,
        "gestor": True,
        "gerente_comercial": True,
        "supervisor": False,
        "consultor": False,
    },
    "cards_drilldown": {
        "admin": True,
        "gestor": True,
        "gerente_comercial": True,
        "supervisor": False,
        "consultor": False,
    },
    # Pagina dedicada da Margem Complementar. Chave PROPRIA (nao reusa
    # `cards_drilldown`, que exclui supervisor/consultor): todos acessam,
    # cada um no seu recorte (aplicar_rls dentro da pagina).
    "mc_acompanhamento": {
        "admin": True,
        "gestor": True,
        "gerente_comercial": True,
        "supervisor": True,
        "consultor": True,
    },
    # Tabela por loja no fim do Dashboard de Pontuacao
    "resumo_lojas_pontuacao": {
        "admin": True,
        "gestor": True,
        "gerente_comercial": True,
        "supervisor": False,
        "consultor": False,
    },
    # Flag 'Separar por regiao' do resumo — gerente ja ve so a regiao dele
    "resumo_lojas_por_regiao": {
        "admin": True,
        "gestor": True,
        "gerente_comercial": False,
        "supervisor": False,
        "consultor": False,
    },
    # Ferramentas
    "visualizar_como": {
        "admin": True,
        "gestor": True,
        "gerente_comercial": False,
        "supervisor": False,
        "consultor": False,
    },
    "gestao_usuarios": {
        "admin": True,
        "gestor": False,
        "gerente_comercial": False,
        "supervisor": False,
        "consultor": False,
    },
    # O cache do Streamlit e do PROCESSO: um clique faz a proxima tela de
    # todo mundo recarregar do banco. So admin (progress 2026-12-02).
    "atualizar_dados": {
        "admin": True,
        "gestor": False,
        "gerente_comercial": False,
        "supervisor": False,
        "consultor": False,
    },
}


def pode_ver(elemento: str, perfil: Optional[str]) -> bool:
    """
    Retorna True se o perfil pode ver o elemento.

    Args:
        elemento: Chave em MATRIZ (ex: 'tab_regioes').
        perfil: Papel do usuario efetivo (admin, gestor,
            gerente_comercial, supervisor, consultor).
            None trata como sem acesso.

    Returns:
        True se autorizado. Se elemento nao existir em
        MATRIZ, retorna False (fail-closed).
    """
    if not perfil:
        return False
    return MATRIZ.get(elemento, {}).get(perfil, False)


def abas_visiveis(perfil: Optional[str]) -> list[str]:
    """
    Retorna lista de chaves de aba (tab_*) visiveis
    para o perfil, na ordem definida em MATRIZ.
    """
    return [
        chave
        for chave in MATRIZ
        if chave.startswith("tab_") and pode_ver(chave, perfil)
    ]
