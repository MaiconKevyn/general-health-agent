# Projeto

**Objetivo.** Um agente que recebe um banco de saúde desconhecido, entende esquema, valores e relações sem regras escritas para aquele hospital, e responde perguntas em SQL ou se abstém.

**Pergunta do Paper 2.** O que o agente consegue aprender do próprio banco, o que só a documentação resolve, e quais componentes ainda ajudam quando medidos em escala?

**Prazo.** CBMS 2027, submissão em 20 de janeiro de 2027, seis páginas.

## O agente hoje

A [configuração selecionada](../healthbench/config.py) é `selected-v1`. Ela gera SQL com instruções de saída, verifica localmente a grafia dos literais e permite uma única correção após erro SQL, resultado vazio ou inteiramente nulo. O primeiro pedido não recebe valores candidatos, descrições induzidas nem catálogo. A verificação local de grafia continua usando os valores autorizados.

As decisões foram medidas por componente. A combinação ainda não tem uma pontuação própria. O comando mantém `h10_nodoc` como padrão durante a validação e `d1` como referência de comparação.

A documentação externa não é um componente. É uma condição de acesso, e o agente autônomo é sempre avaliado sem ela.

## Perguntas de pesquisa

| | Pergunta | Componentes |
|---|---|---|
| RQ1 | Valores do banco e instruções de saída melhoram o SQL? | Valores, instruções, grafia |
| RQ2 | Perfis e relações ajudam a escolher campos e junções? | Perfil, cobertura de junções |
| RQ3 | O que o agente infere sem definições externas? | Descrições induzidas, catálogo |
| RQ4 | Revisar ou votar compensa? | G.1, revisão, correção após execução, voto |
| RQ5 | O desempenho se mantém entre esquemas? | Candidata contra D.1 |

As decisões de cada componente estão no [painel](painel-agente.html), gerado de [components.csv](../ablation/components.csv).

## Estado em 23 de dezembro de 2026

| Etapa | Estado |
|---|---|
| Código reorganizado, com pedidos idênticos aos já medidos | Feito |
| Resultados da amostra de 600 em uma só tabela | Feito |
| Coleta integral P9.1, 50.593 respostas | [Relatório conferido](../results/p91/README.md), incluindo os dois recortes e as 48 células |
| Regra de voto | Não confirmada. [O voto sai](decisoes.md) |
| G.1 | Implementado nos dois adaptadores. Aguardando os seis pares com Luna |
| [Seleção de esquema e confiança](exploracao.md) | Verificadas em SQLite sintético. Sem medida de ganho real |
| Correção após execução e retirada dos valores | [Pontuação integral conferida](decisoes.md). A correção fica e os valores candidatos saem |
| Combinação selecionada | `selected-v1` passou nos testes sintéticos em SQLite e DuckDB. Preparação da comparação integral com D.1 em andamento |
| Banco de saúde inédito | Falta escolher o banco e quem escreve as referências |
| Artigo | [Manuscrito](../paper/generalization/main.tex) com a P9.1, a correção e os valores. Falta revisão dos autores |

## Próxima decisão

**Decidir se a combinação substitui D.1.** A [comparação integral pareada](decisoes.md) de `selected-v1` com `d1` foi autorizada. Aplicar a [regra de decisão](protocolo.md#regra-de-decisão) antes de mudar o padrão.

## O que não podemos afirmar

- **Generalização confirmada.** Os seis conjuntos já orientaram o desenvolvimento.
- **Superioridade sobre outros sistemas.** Ver a [comparação publicada](literatura.md).
- **Validade clínica.** Medimos concordância com a referência de cada conjunto.
