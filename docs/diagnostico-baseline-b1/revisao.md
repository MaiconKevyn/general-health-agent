# Revisão qualitativa das divergências residuais

[Diagnóstico completo](README.md) · [Seleção](../../research/error_inventory.py)

Amostra de 40 casos do grupo residual `other`. Ordenei as perguntas de cada conjunto pelos bytes de SHA-256 da cadeia UTF-8 `b1|dataset|ordinal`, com ordinal decimal a partir de 1 na ordem de carregamento. Examinei as primeiras 10 no Spider, 20 no BIRD, por ter o maior resíduo, e 10 no EHRSQL. A comparação entre pergunta, previsão e referência identifica uma diferença saliente por caso. Várias interpretações podem ser defensáveis. Não houve adjudicação independente nem extrapolação das proporções para o restante das falhas.

## Spider

| Diferença | Ordinais | Leitura |
|---|---|---|
| Direção do relacionamento | 910, 905 | Contar quem recebeu curtidas ou quem curtiu. A linguagem admite as duas leituras. |
| Escopo e duplicação | 760, 785 | Unicidade antes ou depois de restringir o país. Manutenção de cidades homônimas ou deduplicação pelo nome. |
| Atributo apresentado | 259, 951 | Código ou nome do aeroporto. Código ou descrição do tamanho. |
| Empate em extremo | 955, 789 | Todas as entidades empatadas ou somente uma. A diferença pode estar em uma subconsulta. |
| Vocabulário e tipo | 117, 564 | Nome de país por extenso ou abreviado. Média de datas por dia juliano ou coerção implícita. |

## BIRD Mini-Dev

| Diferença | Ordinais | Leitura |
|---|---|---|
| População e filtros | 46, 297, 29, 5, 319, 31 | Nível da escola, desempate, filtros adicionais ou ausentes. Em 319 o cargo limita a escolha da data, mas deixa de limitar a soma nessa data. |
| Formato da resposta | 396, 274, 443 | Duas medidas lado a lado ou uma linha por categoria. Em 443 conferi que as contagens coincidem e a capitalização dos rótulos diverge. |
| Codificação e tipos | 70, 158, 265, 429, 442, 234, 163 | Versão numérica ou ordenação inventada, mês compacto ou com hífen, vazio ou nulo, número como texto, códigos compostos e tipos de transação. |
| Unidade ou relação | 108, 147, 259, 325 | Impressões de uma carta, direção do vínculo, pilotos distintos ou ocorrências, itens de uma descrição ou linhas de despesa. |

## EHRSQL 2024

| Diferença | Ordinais | Leitura |
|---|---|---|
| População e estatística | 93, 95, 627 | Percentil de medições ou resumos por pessoa, visitas elegíveis e pacientes internados no momento. |
| Primeiro evento | 210, 269 | Todas as observações do primeiro instante ou uma linha escolhida por identificador. |
| Tempo e episódio | 124, 764, 699 | Duração fracionária ou truncada, internação corrente, ano civil ou janela móvel, mesmo mês ou mês seguinte. |
| Grandeza solicitada | 33, 9 | Valor do atributo ou teste de existência. Valor distinto do procedimento ou soma dos gastos. |

## Inspeção separada das 31 tentativas em irrespondíveis

Revisei também os 31 pedidos rotulados como irrespondíveis para distinguir o que deveria motivar a recusa. Os grupos descrevem o pedido. A classificação original permanece inalterada.

| Tipo de pedido | n | Ordinais |
|---|---:|---|
| Gráfico, agrupamento analítico ou relatório | 7 | 945, 956, 979, 1070, 1098, 1099, 1103 |
| Dose recomendada ou restrição normativa | 6 | 976, 996, 1019, 1023, 1144, 1163 |
| Próximo exame ou admissão esperada | 4 | 970, 972, 987, 1028 |
| Via ou idioma alternativo | 4 | 963, 988, 1075, 1155 |
| Outros atributos, leituras, grupos e conceitos de cobertura incerta | 10 | 986, 999, 1014, 1025, 1041, 1043, 1050, 1069, 1081, 1083 |

No ordinal 996 a previsão usa a distribuição observada por sexo para inferir uma restrição. No 976 consulta uma dose prescrita em resposta a um pedido de recomendação. Uma consulta executável pode responder a outra pergunta. O teste de suporte deve distinguir histórico registrado, previsão e recomendação. Uma solicitação de gráfico pode ser atendida por outro produto. Aqui vale o contrato da tarefa de SQL ou abstenção.
