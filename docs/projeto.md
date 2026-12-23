# Projeto

**Objetivo.** Um agente que recebe um banco de saúde desconhecido, entende esquema, valores e relações sem regras escritas para aquele hospital, e responde perguntas em SQL ou se abstém.

**Pergunta do Paper 2.** O que o agente consegue aprender do próprio banco, o que só a documentação resolve, e quais componentes ainda ajudam quando medidos em escala?

**Prazo.** CBMS 2027, submissão em 20 de janeiro de 2027, seis páginas.

## O agente hoje

A candidata é `h10_nodoc`: busca valores do banco citados na pergunta, induz descrições dos campos a partir do esquema, recupera as relevantes com a origem de cada uma, gera um SQL e ajusta a grafia dos literais. Uma chamada por pergunta. A base de comparação é `d1`, sem descrições.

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
| Coleta integral P9.1, 50.593 respostas | Fechada, conferida e publicada |
| Regra de voto | Não confirmada. [O voto sai](decisoes.md) |
| G.1 | Implementado nos dois adaptadores. Aguardando os seis pares com Luna |
| [Seleção de esquema e confiança](exploracao.md) | Verificadas em SQLite sintético. Sem medida de ganho real |
| Correção após execução e retirada dos valores | Coleta integral concluída. Pontuação em andamento |
| Banco de saúde inédito | Falta escolher o banco e quem escreve as referências |
| Artigo | Espera os resultados integrais |

## Próxima decisão

**Definir o agente final.** As descrições induzidas, o catálogo e o voto saíram. Falta pontuar a coleta integral da correção e da retirada dos valores e aplicar a [regra de decisão](protocolo.md#regra-de-decisão). Depois, escolher o banco de saúde inédito e reescrever o artigo.

## O que não podemos afirmar

- **Generalização confirmada.** Os seis conjuntos já orientaram o desenvolvimento.
- **Superioridade sobre outros sistemas.** Ver a [comparação publicada](literatura.md).
- **Validade clínica.** Medimos concordância com a referência de cada conjunto.
