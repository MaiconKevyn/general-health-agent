# Transferência de Text-to-SQL para eICU e MIMIC-III

[Protocolo anterior às chamadas](../experiments/2026-12-19-transfer/protocol.md) · [Como reproduzir](../experiments/2026-12-19-transfer/README.md) · [Métricas](../experiments/2026-12-19-transfer/metrics.csv) · [Comparações pareadas](../experiments/2026-12-19-transfer/paired.csv) · [Famílias de perguntas](../experiments/2026-12-19-transfer/templates.csv)

Executamos A, B, B.1, B.2, C.1, C.2 e C.3 sem alterar o gerador do estudo de desenvolvimento. As 25.046 previsões externas são novas, com uma geração salva por pergunta e variante. A análise local utiliza os mesmos critérios dentro de cada banco. O contraste principal verifica a diferença entre C.3 e A na acurácia de execução (EX). Ele abrange várias mudanças simultâneas, incluindo recuperação lexical e instruções de saída. Para isolar melhor a combinação de projeção e ranking, consulte também o contraste com B.1.

## eICU · test

C.3 recuperou 207 acertos e perdeu 52 em relação a A entre 1.204 perguntas respondíveis. A diferença foi de **12,87 pontos percentuais**, com intervalo de 95% de 7,88 a 18,21 por reamostragem pareada de famílias.

| Variante | EX | Recusas corretas | Recusas indevidas | Cobertura | F1 execução | RS(10) | Custo estimado |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 554/1.204 (46,01%) | 425/588 (72,28%) | 56 | 73,16% | 44,06% | -367,80 | US$ 0,6485 |
| B | 540/1.204 (44,85%) | 433/588 (73,64%) | 60 | 72,49% | 43,15% | -369,25 | US$ 0,5036 |
| B.1 | 602/1.204 (50,00%) | 453/588 (77,04%) | 69 | 70,87% | 48,67% | -313,90 | US$ 0,7089 |
| B.2 | 564/1.204 (46,84%) | 492/588 (83,67%) | 124 | 65,62% | 47,39% | -282,59 | US$ 0,8194 |
| C.1 | 686/1.204 (56,98%) | 444/588 (75,51%) | 60 | 71,88% | 55,06% | -272,88 | US$ 0,7600 |
| C.2 | 638/1.204 (52,99%) | 457/588 (77,72%) | 69 | 70,65% | 51,66% | -289,34 | US$ 0,7653 |
| C.3 | 709/1.204 (58,89%) | 439/588 (74,66%) | 68 | 71,71% | 56,97% | -257,37 | US$ 0,8004 |

| Contraste | Casos | Ganhos | Perdas | Saldo | Diferença em p.p. |
|---|---|---:|---:|---:|---:|
| B − A | Vinculação de valores (1204) | 60 | 74 | -14 | -1,16 |
| B.1 − B | Instruções de saída (1204) | 100 | 38 | 62 | 5,15 |
| B.2 − B.1 | Plano explícito (1204) | 39 | 77 | -38 | -3,16 |
| C.3 − B.1 | Projeção e ranking (1204) | 151 | 44 | 107 | 8,89 |
| C.3 − C.1 | Ranking após projeção (1204) | 82 | 59 | 23 | 1,91 |
| C.3 − A | Recusas corretas (588) | 38 | 24 | 14 | 2,38 |

| Texto da família em relação ao MIMIC-IV valid | Famílias | A | C.3 | Ganhos | Perdas | Diferença em p.p. |
|---|---:|---:|---:|---:|---:|---:|
| Coincidente | 112 | 368/819 (44,93%) | 506/819 (61,78%) | 171 | 33 | 16,85 |
| Sem coincidência | 53 | 186/385 (48,31%) | 203/385 (52,73%) | 36 | 19 | 4,42 |

Ao comparar todas as linhas em vez das 100 primeiras, 2 decisões de acerto mudaram entre as sete variantes. Excluindo somente a referência com dois valores nulos, A obteve 554/1.203 e C.3 obteve 709/1.203.

## MIMIC-III · test

C.3 recuperou 223 acertos e perdeu 49 em relação a A entre 1.198 perguntas respondíveis. A diferença foi de **14,52 pontos percentuais**, com intervalo de 95% de 9,53 a 19,67 por reamostragem pareada de famílias.

| Variante | EX | Recusas corretas | Recusas indevidas | Cobertura | F1 execução | RS(10) | Custo estimado |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 564/1.198 (47,08%) | 457/588 (77,72%) | 10 | 73,85% | 44,82% | -365,57 | US$ 0,8244 |
| B | 580/1.198 (48,41%) | 445/588 (75,68%) | 11 | 74,47% | 45,89% | -362,54 | US$ 0,5678 |
| B.1 | 643/1.198 (53,67%) | 473/588 (80,44%) | 18 | 72,51% | 51,58% | -302,58 | US$ 0,8549 |
| B.2 | 622/1.198 (51,92%) | 505/588 (85,88%) | 26 | 70,27% | 50,71% | -291,32 | US$ 0,9855 |
| C.1 | 729/1.198 (60,85%) | 455/588 (77,38%) | 11 | 73,91% | 57,90% | -264,61 | US$ 0,8916 |
| C.2 | 678/1.198 (56,59%) | 477/588 (81,12%) | 9 | 72,79% | 54,28% | -283,59 | US$ 0,8997 |
| C.3 | 738/1.198 (61,60%) | 452/588 (76,87%) | 13 | 73,96% | 58,59% | -259,80 | US$ 0,9586 |

| Contraste | Casos | Ganhos | Perdas | Saldo | Diferença em p.p. |
|---|---|---:|---:|---:|---:|
| B − A | Vinculação de valores (1198) | 80 | 64 | 16 | 1,34 |
| B.1 − B | Instruções de saída (1198) | 100 | 37 | 63 | 5,26 |
| B.2 − B.1 | Plano explícito (1198) | 38 | 59 | -21 | -1,75 |
| C.3 − B.1 | Projeção e ranking (1198) | 136 | 41 | 95 | 7,93 |
| C.3 − C.1 | Ranking após projeção (1198) | 65 | 56 | 9 | 0,75 |
| C.3 − A | Recusas corretas (588) | 27 | 32 | -5 | -0,85 |

| Texto da família em relação ao MIMIC-IV valid | Famílias | A | C.3 | Ganhos | Perdas | Diferença em p.p. |
|---|---:|---:|---:|---:|---:|---:|
| Coincidente | 118 | 373/848 (43,99%) | 524/848 (61,79%) | 181 | 30 | 17,81 |
| Sem coincidência | 49 | 191/350 (54,57%) | 214/350 (61,14%) | 42 | 19 | 6,57 |

Ao comparar todas as linhas em vez das 100 primeiras, 3 decisões de acerto mudaram entre as sete variantes.

## O que muda ao trocar de banco

C.3 liderou em EX e F1 de execução nos dois testes. A recuperação lexical isolada, em B, perdeu 14 acertos no eICU e ganhou 16 no MIMIC-III em relação a A. Ao incluir as instruções de projeção e ranking de C.3 sobre B.1, o saldo foi de mais 107 e 95 acertos, respectivamente. B.2 acertou 53 recusas a mais que C.3 em cada banco, mas deixou de responder a 56 e 13 perguntas respondíveis adicionais. São diferenças observadas em uma execução por condição.

O ganho de C.3 sobre A caiu de 16,85 para 4,42 pontos percentuais no eICU e de 17,81 para 6,57 no MIMIC-III quando passamos das famílias coincidentes para as demais. Os grupos podem ter dificuldades diferentes. Esse contraste motivou limitar a conclusão do artigo à transferência entre esquemas do EHRSQL.

## Escopo e limites

A avaliação local começou com quatro trabalhadores, passou para oito e terminou com doze. O limite por consulta permaneceu em 60 segundos. Erros de execução e estouros de tempo estão agrupados em `sql_error`. Em uma análise posterior, mesmo se todas as falhas de A em itens respondíveis fossem convertidas em acertos (20 no eICU e 46 no MIMIC-III), mantendo C.3 fixo, a vantagem de C.3 ainda seria de 135 e 128 acertos. Esse limite não garante a ordem entre variantes próximas.

As 2.402 consultas de referência executaram duas vezes antes das novas chamadas. Os 1.176 itens sem SQL tinham rótulos consistentes. A comparação reproduz o pós-processamento do EHRSQL original, com horário de referência de 31 de dezembro de 2105 às 23h59. Usamos os bancos com valores embaralhados dos autores. A igualdade de resposta em uma instância não estabelece equivalência de SQL nem utilidade clínica. O valor de RS(10) penaliza cada tentativa errada com dez pontos e mede uma convenção da tarefa.

A comparação entre esquemas usa perguntas de uma família de benchmarks com sobreposição de modelos de pergunta. O recorte sem coincidência textual admite paráfrases. Os intervalos de 95% refletem a variação das famílias dentro de cada banco. Houve uma execução por condição. A comparação com os resultados de MIMIC-IV valid é descritiva devido a diferenças de população, dificuldade e avaliador.

O custo externo estimado das previsões salvas foi US$ 10,9887, pelas tarifas históricas do projeto. Sem conciliação com faturas ou inclusão de processamento local e eventuais tentativas de transporte sem registro de uso.
