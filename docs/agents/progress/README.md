# Histórico de progresso

As decisões de abril a novembro de 2026 estão consolidadas por período. Dezembro permanece em registros individuais enquanto as mudanças recentes são verificadas. A consolidação de 04/12 reuniu 193 originais em cinco históricos: a pasta passou a ter 13 documentos Markdown, e o texto até novembro foi reduzido em aproximadamente 48%. Foram conferidos 623 links e âncoras.

## Onde procurar

| Período | Documento | Registros reunidos |
|---|---|---:|
| Abril a julho | [Histórico inicial](2026-04-a-07-consolidado.md) | 58 |
| Agosto | [Arquitetura e vigências](2026-08-consolidado.md) | 48 |
| Setembro | [Produtividade e campanhas](2026-09-consolidado.md) | 45 |
| Outubro | [Fechamento e fontes de dados](2026-10-consolidado.md) | 32 |
| Novembro | [Consistência e desempenho](2026-11-consolidado.md) | 10 |

Comece pela síntese do período. Use as seções com data para entender uma decisão específica e os pontos de continuidade para localizar assuntos que ainda exigem confirmação.

## Como interpretar

- Os documentos de [domínio](../README.md) definem as regras operacionais. O histórico explica como e por que elas mudaram.
- Plano preparado, código implementado, migration aplicada, aplicativo distribuído e site publicado são estados diferentes.
- Contagens, versões e tempos de testes antigos são fotografias da época.
- Pendência histórica sem encerramento explícito exige revalidação; não autoriza executar SQL, publicar ou rematerializar.
- Decisão revogada não deve reaparecer como tarefa. Exemplos: filtro de estorno e âncora original do primeiro dia.
- Não ler todo o histórico por padrão: consultar o período e o assunto necessários.

## Originais e recuperação

A consolidação foi autorizada em 04/12/2026. Antes da remoção dos 193 originais, foi criado o [backup integral](../../archives/progress-originais-2026-12-04.zip), com os nomes e bytes originais. O ZIP inclui também os arquivos recentes e os documentos de referência existentes na captura.

O arquivo `MANIFEST.sha256.json`, dentro do ZIP, relaciona cada caminho e seu hash. O [checksum do ZIP](../../archives/progress-originais-2026-12-04.sha256) permite verificar o pacote completo. Para recuperar um registro, extraia somente o membro desejado; não restaure toda a árvore sobre trabalho posterior.

Cada seção consolidada mantém uma âncora com o nome antigo sem a extensão. As referências internas foram redirecionadas para essas seções. Os seis documentos de dezembro permaneceram separados; apenas os links para históricos consolidados foram redirecionados. O patch da migration 156 permaneceu intacto.

## Novos registros e próximas consolidações

Use o [template](TEMPLATE.md) para novas decisões relevantes. Reutilize um registro da mesma frente enquanto ele ainda estiver em andamento, quando autorizado; evite criar um arquivo só para repetir teste ou status.

O histórico continua protegido contra reescritas casuais. Consolidações de períodos encerrados exigem autorização, backup verificável, preservação de decisões e pendências, atualização das referências e conferência dos links. Migrations e código não são alterados por uma consolidação documental.
