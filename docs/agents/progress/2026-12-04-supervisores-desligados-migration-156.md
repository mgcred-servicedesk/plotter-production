# Migration 156 — preparada para revisão, sem aplicação
Data: 2026-12-04.

O usuário confirmou que Emerson deve permanecer consultor apenas nos meses anteriores à promoção de 01/11/2026. Mariana deve ser excluída em toda a rede, inclusive Ramos. Viviane saiu em 03/11/2026 e não deve virar consultora por não estar ativa no fechamento.

A migration usa o cargo no último dia de vínculo da pessoa dentro da competência; para quem continua vinculado, a referência permanece o último dia do mês. A exclusão é global por nome normalizado. Um vínculo posterior real de consultor permite representar rebaixamento/retorno sem apagar o histórico.

SQL: database/migrations/156_supervisor_ultimo_vinculo_competencia.sql.
Patch complementar (não aplicado): docs/agents/progress/156_supervisores_indicadores_dashboard.patch. Ajusta somente a exclusão no cálculo de dias do dashboard, preservando a lista usada para atribuição das equipes atuais. Aplicar após a migration, e testar os loaders com um cliente RPC antes de publicar o dashboard.

Verificação somente leitura com as expressões propostas:
- Viviane ausente da produtividade mensal e semanal de novembro.
- Emerson não é supervisor em outubro; Emerson/Mariana excluídos em novembro.
- Headcount Vicente de Carvalho: peso 2,0526 -> 2,0000; cabeças 3 -> 2. Demais lojas iguais.
- Produtividade: 123 linhas mensais, R$ 9.947.097,40. Sem sobreposições.
- Guarda de origem: zero. Conciliação individual/agregado: zero divergências.
- Sintaxe Python resultante do patch validada com ast.parse; git apply --check passou.
- Testes embutidos na migration somente executarão quando o usuário autorizar aplicação.
- Nenhuma função foi substituída no banco e nenhum snapshot foi gerado nesta preparação.
