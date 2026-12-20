# C.3 · Projeção e ranking na mesma geração

[Protocolo e reprodução](../experiments/2026-12-19-c3/README.md) · [Implementação](../healthbench/combined.py) · [Casos interativos locais](../runs/baseline-c3/report.html) · [Manuscrito](../paper/main.tex)

**C.3 alcançou a maior EX clínica das sete condições, 657/931 (70,57%).** O ganho líquido foi de 91 acertos sobre B.1, 31 sobre C.1 e 87 sobre C.2. Frente a C.1, os 31 acertos adicionais vieram de um saldo de +43 nas perguntas de ranking denso e −12 nas demais. A manteve a maior EX no Spider e B no BIRD. B.2 recusou corretamente mais perguntas clínicas irrespondíveis.

## O que mudou

C.3 usa o mesmo esquema, relógio, recuperação de valores, instruções de saída e formato de B.1. Acrescenta, sem editar, primeiro o bloco [de projeção](../healthbench/projection.py) e depois o [de ranking](../healthbench/ranking.py). Um define quais atributos devem aparecer na resposta. O outro trata entidade, população, score, posição e empates. O modelo recebe os dois na mesma mensagem, com uma geração de SQL ou nulo. Não há plano emitido, escolha entre previsões ou correção posterior.

O [protocolo exploratório](../experiments/2026-12-19-c3/protocol.md) foi registrado antes das chamadas. As 2.697 respostas de C.3 são novas. Reutilizamos as 16.182 observações das seis condições anteriores na mesma ordem. O estudo cobre 32 bancos SQLite e não fornece ao modelo o identificador do conjunto, respostas de referência ou as pistas externas do BIRD.

## Acurácia por execução e custo

| Variante | Spider dev | BIRD Mini-Dev | EHRSQL valid | Total respondível | US$ |
|---|---:|---:|---:|---:|---:|
| A | 814/1034 (78,72%) | 220/500 (44,00%) | 437/931 (46,94%) | 1471/2465 (59,68%) | 0,8837 |
| B | 804/1034 (77,76%) | 236/500 (47,20%) | 511/931 (54,89%) | 1551/2465 (62,92%) | 0,8850 |
| B.1 | 801/1034 (77,47%) | 225/500 (45,00%) | 566/931 (60,79%) | 1592/2465 (64,58%) | 0,9416 |
| B.2 | 801/1034 (77,47%) | 227/500 (45,40%) | 554/931 (59,51%) | 1582/2465 (64,18%) | 1,1889 |
| C.1 | 802/1034 (77,56%) | 222/500 (44,40%) | 626/931 (67,24%) | 1650/2465 (66,94%) | 1,0186 |
| C.2 | 799/1034 (77,27%) | 228/500 (45,60%) | 570/931 (61,22%) | 1597/2465 (64,79%) | 1,0210 |
| C.3 | 799/1034 (77,27%) | 219/500 (43,80%) | 657/931 (70,57%) | 1675/2465 (67,95%) | 1,0764 |

A EX compara o resultado da execução com a referência na instância avaliada. Spider 1.0 dev tem 1.034 perguntas, BIRD Mini-Dev SQLite tem 500 e EHRSQL 2024 valid v1.1.2 tem 931 respondíveis e 232 irrespondíveis. O total de 2.465 perguntas respondíveis mistura comparadores distintos e dá o mesmo peso a cada pergunta. Os custos incluem também as irrespondíveis.

## Ganhos e perdas do C.3

Cada célula mostra perguntas recuperadas / acertos perdidos e a diferença em pontos percentuais frente à variante da linha, calculada antes do arredondamento. A última coluna considera apenas recusas corretas.

| Referência | Spider | BIRD | EHRSQL respondíveis | Total respondível | EHRSQL irrespondíveis |
|---|---:|---:|---:|---:|---:|
| A | 29 / 44 (-1,45 pp) | 47 / 48 (-0,20 pp) | 263 / 43 (+23,63 pp) | 339 / 135 (+8,28 pp) | 6 / 5 (+0,43 pp) |
| B | 12 / 17 (-0,48 pp) | 30 / 47 (-3,40 pp) | 182 / 36 (+15,68 pp) | 224 / 100 (+5,03 pp) | 6 / 4 (+0,86 pp) |
| B.1 | 13 / 15 (-0,19 pp) | 32 / 38 (-1,20 pp) | 137 / 46 (+9,77 pp) | 182 / 99 (+3,37 pp) | 5 / 4 (+0,43 pp) |
| B.2 | 16 / 18 (-0,19 pp) | 27 / 35 (-1,60 pp) | 145 / 42 (+11,06 pp) | 188 / 95 (+3,77 pp) | 2 / 12 (-4,31 pp) |
| C.1 | 13 / 16 (-0,29 pp) | 31 / 34 (-0,60 pp) | 81 / 50 (+3,33 pp) | 125 / 100 (+1,01 pp) | 5 / 8 (-1,29 pp) |
| C.2 | 11 / 11 (+0,00 pp) | 19 / 28 (-1,80 pp) | 125 / 38 (+9,34 pp) | 155 / 77 (+3,16 pp) | 4 / 5 (-0,43 pp) |

No Spider, o empate com C.2 esconde 11 ganhos e 11 perdas. C.3 teve 230 resultados divergentes e cinco abstenções. No BIRD, C.3 ficou seis acertos abaixo de B.1 e nove abaixo de C.2. Houve 236 resultados divergentes, 19 erros de execução e 26 abstenções. Contra B.1, o saldo por banco no BIRD foi positivo em dois, nulo em quatro e negativo em cinco, com a maior queda em `thrombosis_prediction` (23/86 em C.3 contra 26/86 em B.1). Esse recorte posterior mostra que o ganho no EHRSQL não se repetiu em todos os bancos ligados à saúde. Os [totais por banco](../experiments/2026-12-19-c3/by_database.csv) não permitem atribuir essas variações a uma causa específica.

## Quanto um bloco muda o efeito do outro

A referência aditiva é B.1 mais o ganho observado de cada bloco em separado. A interação em acertos é C.3 − C.1 − C.2 + B.1. Um valor positivo indica que adicionar ranking trouxe mais acertos líquidos com a projeção presente. Um valor negativo indica que o ganho foi menor. Trata-se de uma diferença descritiva entre quatro condições, sujeita à variação de geração.

| Conjunto | N | C.2 − B.1 | C.3 − C.1 | Soma aditiva | C.3 | Interação | Interação em pp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Spider | 1034 | -2 | -3 | 800 | 799 | -1 | -0,10 pp |
| BIRD | 500 | +3 | -3 | 225 | 219 | -6 | -1,20 pp |
| EHRSQL respondíveis | 931 | +4 | +31 | 630 | 657 | +27 | +2,90 pp |
| EHRSQL irrespondíveis | 232 | +2 | -3 | 207 | 202 | -5 | -2,16 pp |
| EHRSQL com ranking denso | 167 | +19 | +43 | 68 | 92 | +24 | +14,37 pp |
| EHRSQL demais respondíveis | 764 | -15 | -12 | 562 | 565 | +3 | +0,39 pp |

No EHRSQL, o ranking acrescentou quatro acertos líquidos sobre B.1 e 31 sobre C.1. A soma dos ganhos isolados levaria a 630 acertos. Observamos 657, ou 27 a mais (+2,90 pp). Desses 27, 24 vieram do grupo com ranking denso e três das demais perguntas. A interação foi negativa nos dois benchmarks gerais e nas recusas clínicas.

## O que mudou no EHRSQL

Os dois primeiros recortes particionam as 931 respondíveis. Os demais podem se sobrepor e foram selecionados a partir de anotações ou de erros de B.1. Os ganhos e perdas são de C.3 em relação a B.1.

| Recorte | N | B.1 | C.1 | C.2 | C.3 | Ganhos | Perdas |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Com ranking denso | 167 | 16 | 49 | 35 | 92 | 78 | 2 |
| Demais respondíveis | 764 | 550 | 577 | 535 | 565 | 59 | 44 |
| Medidas por período | 35 | 3 | 25 | 2 | 22 | 21 | 2 |
| Erros de B.1 recuperáveis pela projeção | 76 | 0 | 56 | 8 | 56 | 56 | 0 |
| Erros de B.1 recuperáveis pelos empates | 12 | 0 | 0 | 7 | 9 | 9 | 0 |
| Erros booleanos de B | 25 | 21 | 23 | 21 | 21 | 1 | 1 |

Nas 167 perguntas com ranking denso, C.3 acertou 92 (55,09%) e B.1 acertou 16 (9,58%). Esse recorte contém 17,94% das respondíveis e responde por 76 dos 91 acertos líquidos adicionais sobre B.1. As demais 764 ainda tiveram saldo positivo sobre B.1, mas perderam 12 acertos frente a C.1. Entre as 257 perguntas clínicas que C.1 e C.2 erraram, C.3 acertou 51. Entre as 522 que ambas acertaram, C.3 perdeu 20. Essas interseções podem ser recalculadas somando `n` em [patterns.csv](../experiments/2026-12-19-c3/patterns.csv), com `dataset=ehrsql` e `answerable=1`, por combinação das colunas `c1`, `c2` e `c3`.

### Uso da função, largura e acerto

Nas 167 referências com `DENSE_RANK`, todas de uma coluna, medimos separadamente o uso do operador, a execução e a largura da resposta. A coluna de acertos inclui todas as formas de SQL. A última coluna conta divergências com colunas extras nas consultas executadas.

| Variante | Usou a função | Acertou usando a função | Acertos | Executou | Uma coluna | Erros com colunas extras |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 0 | 0 | 2 | 165 | 7 | 158 |
| B | 0 | 0 | 3 | 167 | 5 | 162 |
| B.1 | 0 | 0 | 16 | 165 | 51 | 114 |
| B.2 | 0 | 0 | 13 | 163 | 40 | 123 |
| C.1 | 0 | 0 | 49 | 167 | 164 | 3 |
| C.2 | 167 | 35 | 35 | 162 | 67 | 95 |
| C.3 | 166 | 92 | 92 | 164 | 160 | 4 |

C.2 usou `DENSE_RANK` em 167 casos e C.3 em 166. A diferença mais visível foi a queda de 95/162 para 4/164 consultas executadas com colunas extras. C.3 acertou 92 das 160 consultas de uma coluna. As outras 68 ainda divergiram apesar da largura correta. Contra C.1, o saldo do C.3 no recorte foi de 44 ganhos e uma perda. Fora dele, foram 37 ganhos e 49 perdas. O contraste indica onde investigar os erros, sem atribuir todos os ganhos a uma única causa.

Os [diagnósticos](../experiments/2026-12-19-c3/ranking.csv) usam as referências somente depois da geração. O teste retrospectivo de manter a primeira coluna de C.2 recuperava 58 respostas clínicas nesse recorte. Ele não faz parte do agente, e seus acertos não entram na EX de C.3.

## Abstenção e confiabilidade clínica

| Variante | Recusas corretas | Tentativas indevidas | Recusas indevidas | Cobertura | RS(0) | RS(10) |
|---|---:|---:|---:|---:|---:|---:|
| A | 201/232 (86,64%) | 31 | 11 | 81,77% | 54,86 | -387,10 |
| B | 200/232 (86,21%) | 32 | 6 | 82,29% | 61,13 | -322,36 |
| B.1 | 201/232 (86,64%) | 31 | 11 | 81,77% | 65,95 | -265,09 |
| B.2 | 212/232 (91,38%) | 20 | 22 | 79,88% | 65,86 | -256,58 |
| C.1 | 205/232 (88,36%) | 27 | 9 | 81,60% | 71,45 | -206,28 |
| C.2 | 203/232 (87,50%) | 29 | 9 | 81,77% | 66,47 | -261,13 |
| C.3 | 202/232 (87,07%) | 30 | 12 | 81,60% | 73,86 | -177,21 |

C.3 acertou 859/1.163 decisões clínicas, com 292 erros penalizados (260 divergências, duas falhas de execução e 30 tentativas indevidas) e 12 recusas indevidas. Obteve o maior RS(10), ainda negativo. Com a mesma cobertura de C.1, C.3 acertou 31 SQLs adicionais e recusou corretamente três perguntas a menos. B.2 evitou outras dez tentativas indevidas em saldo ante C.3, mas recusou dez perguntas respondíveis a mais.

RS(0) expressa a porcentagem de acertos nas 1.163 perguntas, incluindo recusas corretas. RS(10) subtrai dez pontos por erro penalizado antes de dividir por 1.163 e multiplicar por 100. Uma abstenção indevida vale zero. A cobertura inclui tentativas que falharam ao executar.

## Custo e tempo

Os tokens cobrem os três conjuntos. Mediana e percentil 95 são tempos de geração no EHRSQL, em segundos.

| Variante | Tokens de entrada | Tokens de saída | Mediana clínica (s) | p95 clínico (s) |
|---|---:|---:|---:|---:|
| A | 3330490 | 967848 | 3,20 | 8,21 |
| B | 3409211 | 951688 | 3,38 | 8,96 |
| B.1 | 3678911 | 998628 | 3,16 | 8,82 |
| B.2 | 4372040 | 1319568 | 4,51 | 10,94 |
| C.1 | 4145492 | 1036913 | 3,46 | 8,72 |
| C.2 | 4180553 | 1033081 | 3,28 | 9,41 |
| C.3 | 4647134 | 1023530 | 3,63 | 10,08 |

O lote do C.3 custou aproximadamente US$ 1,0764, aumento de 14,32% sobre B.1. Os tokens de entrada aumentaram 26,32% e os de saída 2,49%. A mediana clínica passou de 3,16 s para 3,63 s.

Usamos os [coeficientes da avaliação](../healthbench/score.py) aplicados ao uso registrado, incluindo o cache. São estimativas sem conciliação com fatura e sem processamento local. A usou 16 trabalhadores e as demais variantes usaram 32.

## Limites e decisão experimental

Para o próximo experimento clínico, C.3 é o controle de maior EX e RS(10). Manter C.1 como controle fora dos rankings e B.2 para investigar abstenção. No Spider e no BIRD, as melhores referências observadas continuam sendo A e B, respectivamente. Escolher o prompt pelo identificador do banco comprometeria o objetivo de um agente genérico.

Uma execução por condição, uma única ordem dos blocos e uma base clínica já explorada limitam a inferência. A concordância por execução pode refletir convenções de saída ou coincidências nos dados. Não demonstra equivalência semântica nem utilidade clínica. Para avaliar generalização, a próxima comparação deve manter os controles, alternar a ordem das execuções, repetir gerações e usar perguntas reservadas e um segundo esquema clínico independente. Antes de compartilhar artefatos, revisar licenças e privacidade.
