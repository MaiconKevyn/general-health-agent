# Projeto

**Objetivo.** Um agente que recebe um banco de saúde desconhecido, entende esquema, valores e relações sem regras escritas para aquele hospital, e responde perguntas em SQL ou se abstém.

**Pergunta do Paper 2.** O que o agente consegue aprender do próprio banco, o que só a documentação resolve, e quais componentes ainda ajudam quando medidos em escala?

**Prazo.** CBMS 2027, submissão em 20 de janeiro de 2027, seis páginas.

## O agente hoje

A P9.1 favorece a referência simples `d1` para uso sem documentação. Ela recupera valores, gera SQL e verifica a grafia dos literais. O catálogo com descrições induzidas de `h10_nodoc` melhorou as recusas corretas, mas o intervalo do ganho de EX incluiu zero. A configuração continua disponível para reproduzir os estudos.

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
| Correção após execução e retirada dos valores | [Medidas na população integral](decisoes.md). A correção fica e os valores saem |
| Banco de saúde inédito | Falta escolher o banco e quem escreve as referências |
| Artigo | [Manuscrito](../paper/generalization/main.tex) com a P9.1, a correção e os valores. Falta revisão dos autores |

## Próxima decisão

**Medir o agente que sobrou.** Pela [regra de decisão](protocolo.md#regra-de-decisão) ficam as instruções de saída, a grafia e a correção após execução. Essa combinação nunca foi medida. Falta autorizar a comparação com D.1 na população integral. O código recusado só sai depois disso.

## O que não podemos afirmar

- **Generalização confirmada.** Os seis conjuntos já orientaram o desenvolvimento.
- **Superioridade sobre outros sistemas.** Ver a [comparação publicada](literatura.md).
- **Validade clínica.** Medimos concordância com a referência de cada conjunto.
