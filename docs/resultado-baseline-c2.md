# C.2 · Interpretar rankings e empates melhora a execução?

[Estudo e reprodução](../experiments/2026-12-19-c2/README.md) · [Protocolo](../experiments/2026-12-19-c2/protocol.md) · [Métricas](../experiments/2026-12-19-c2/metrics.csv) · [Pares](../experiments/2026-12-19-c2/paired.csv) · [Explorar localmente](../runs/baseline-c2/report.html) · [Artigo](../paper/main.tex)

**C.2 ganhou 19 acertos líquidos nas 167 perguntas clínicas com ranking denso na referência e perdeu 15 nas outras 764 respondíveis.** Contra B.1, o saldo no EHRSQL foi de quatro acertos (+0,43 pp). C.1 mantém a maior EX clínica. A continua na liderança do Spider e B na do BIRD.

## Intervenção

A base de C.2 é [B.1](../healthbench/output.py). O único acréscimo às mensagens é o bloco [RANKING](../healthbench/ranking.py) na mensagem de sistema. O modelo determina a entidade, a população elegível, a medida usada na ordenação, a direção e a necessidade de separar grupos. Em seguida interpreta o pedido de posições ou linhas. O JSON continua contendo apenas SQL ou nulo. O [transporte](../healthbench/sql_only.py) preserva o contrato estrito de B.1 e realiza uma geração lógica. O SDK aceita novas tentativas de transporte.

Para pontuações de 10, 10, 9 e 8, as duas melhores pontuações distintas incluem três entidades. Exatamente duas linhas devolvem duas entidades, respeitando o desempate solicitado. Uma classificação competitiva com lacunas produz as posições 1, 1, 3 e 4. C.2 prioriza a convenção explícita do pedido. Quando a pergunta pede os primeiros k por pontuação sem especificar uma quantidade fixa de linhas, a instrução favorece os k níveis distintos e todos os empates. Essa escolha pode divergir da intenção de quem perguntou.

A interpretação ocorre durante a geração, com o mesmo esquema completo, contexto de valores, relógio e política de abstenção. A versão não recebe a extensão de projeção de C.1, dados do gabarito ou exemplos específicos por banco. Não há plano emitido nem reparo posterior. Os testes verificam a igualdade literal das mensagens com B.1 exceto pelo bloco adicional, uma geração também nas abstenções, a retomada e o contrato de saída.

## Resultados nos três conjuntos

Rodada de 19/12/2026 com 2.697 novas gerações de C.2 em 32 trabalhadores, modelo `gpt-6-luna`. As cinco condições anteriores mantêm as previsões originais. As partições são Spider 1.0 dev, BIRD Mini-Dev SQLite sem evidência externa e EHRSQL 2024 valid. A EX usa apenas perguntas respondíveis. O total atribui o mesmo peso a cada pergunta e reúne critérios de comparação distintos. Os custos incluem todas as perguntas.

| Variante | Spider dev | BIRD Mini-Dev | EHRSQL valid | Total respondível | US$ |
|---|---:|---:|---:|---:|---:|
| A | 814/1034 (78,72%) | 220/500 (44,00%) | 437/931 (46,94%) | 1471/2465 (59,68%) | 0,8837 |
| B | 804/1034 (77,76%) | 236/500 (47,20%) | 511/931 (54,89%) | 1551/2465 (62,92%) | 0,8850 |
| B.1 | 801/1034 (77,47%) | 225/500 (45,00%) | 566/931 (60,79%) | 1592/2465 (64,58%) | 0,9416 |
| B.2 | 801/1034 (77,47%) | 227/500 (45,40%) | 554/931 (59,51%) | 1582/2465 (64,18%) | 1,1889 |
| C.1 | 802/1034 (77,56%) | 222/500 (44,40%) | 626/931 (67,24%) | 1650/2465 (66,94%) | 1,0186 |
| C.2 | 799/1034 (77,27%) | 228/500 (45,60%) | 570/931 (61,22%) | 1597/2465 (64,79%) | 1,0210 |

Foram 2.459 previsões com SQL e 238 abstenções, sem violação do formato JSON do modelo. No Spider ocorreram 230 resultados divergentes, quatro recusas e um erro de sintaxe. No BIRD houve 230 divergências, 22 recusas e 20 erros de execução, incluindo 13 interrupções por tempo. No EHRSQL foram 344 divergências, nove recusas indevidas e oito erros de execução entre as respondíveis. Cinco destes oito erros envolveram a mesma referência de coluna fora do escopo da consulta.

## Comparação pareada de C.2 com cada controle

Cada célula apresenta ganhos / perdas de C.2 e saldo em pontos percentuais. A última coluna mede a decisão de recusar nas 232 irrespondíveis. Deltas calculados antes do arredondamento.

| Referência | Spider | BIRD | EHRSQL respondíveis | Total respondível | EHRSQL irrespondíveis |
|---|---:|---:|---:|---:|---:|
| A | 25 / 40 (-1,45 pp) | 48 / 40 (+1,60 pp) | 166 / 33 (+14,29 pp) | 239 / 113 (+5,11 pp) | 7 / 5 (+0,86 pp) |
| B | 13 / 18 (-0,48 pp) | 31 / 39 (-1,60 pp) | 95 / 36 (+6,34 pp) | 139 / 93 (+1,87 pp) | 7 / 4 (+1,29 pp) |
| B.1 | 13 / 15 (-0,19 pp) | 33 / 30 (+0,60 pp) | 54 / 50 (+0,43 pp) | 100 / 95 (+0,20 pp) | 6 / 4 (+0,86 pp) |
| B.2 | 15 / 17 (-0,19 pp) | 32 / 31 (+0,20 pp) | 62 / 46 (+1,72 pp) | 109 / 94 (+0,61 pp) | 5 / 14 (-3,88 pp) |
| C.1 | 12 / 15 (-0,29 pp) | 33 / 27 (+1,20 pp) | 48 / 104 (-6,02 pp) | 93 / 146 (-2,15 pp) | 4 / 6 (-0,86 pp) |

B.1 é o controle principal. C.2 ganhou 100 acertos e perdeu 95 nas 2.465 respondíveis. O saldo agregado de cinco acertos encobre 195 trocas de decisão. A comparação direta com C.1 troca as instruções de projeção pelas de ranking e, por isso, não estima o efeito de acrescentar ranking à projeção.

## O que aconteceu nas perguntas de ranking

O [recorte clínico](../experiments/2026-12-19-c2/clinical-subsets.csv) usa o SQL da referência exclusivamente na análise. Os dois primeiros grupos particionam as 931 respondíveis. Os demais podem se sobrepor.

| Subconjunto | A | B | B.1 | B.2 | C.1 | C.2 | Ganhos / perdas de C.2 sobre B.1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Referência com DENSE_RANK (167) | 2 | 3 | 16 | 13 | 49 | 35 | 25 / 6 |
| Demais respondíveis (764) | 435 | 508 | 550 | 541 | 577 | 535 | 29 / 44 |
| Erros de B.1 recuperados pelo teste isolado de empates (12) | 0 | 0 | 0 | 0 | 0 | 7 | 7 / 0 |
| Erros de B.1 recuperados pelo teste de seleção de medida (76) | 1 | 2 | 0 | 3 | 56 | 8 | 8 / 0 |
| Medidas por período (35) | 1 | 1 | 3 | 1 | 25 | 2 | 1 / 2 |
| Erros booleanos de B (25) | 6 | 0 | 21 | 22 | 23 | 21 | 0 / 0 |

C.2 passou de 9,58% para 20,96% frente a B.1 no grupo de ranking (+11,38 pp), com queda de 1,96 pp no restante. A seleção dos 12 casos foi retrospectiva sobre erros de B.1. A nova geração corrigiu sete deles sem usar suas referências. O resultado geral é a comparação mais abrangente.

### Operador, colunas e resposta correta

- **C.2 usou DENSE_RANK em 167/167 previsões desse grupo.** Cinco falharam ao executar. Entre as 162 restantes, 95 retornaram várias colunas para uma referência de uma coluna e todas divergiram. Entre as 67 com uma coluna, 35 acertaram e 32 erraram.
- **C.1 acertou 49/167 sem usar a função.** As versões acertaram 16 em comum. C.2 acertou 19 que C.1 errou e C.1 acertou 33 que C.2 errou. Outras 99 foram erradas pelas duas. Há espaço para testar os dois blocos juntos. O desempenho combinado continua desconhecido.
- **O efeito varia por conjunto.** A função aparece em 102 previsões de C.2 no Spider, com 58 acertos. Frente a B.1, foram zero ganhos e duas perdas nessas 102. No BIRD aparece em 40 previsões com 20 acertos, sete ganhos e cinco perdas. Esses dois recortes dependem da previsão de C.2 e não permitem atribuir causalidade ao operador.

**Teste retrospectivo de projeção.** Após observar as 95 divergências com colunas extras, medi o efeito de reter a primeira coluna no recorte de 167 casos. Em C.2, a intervenção recuperou 58 das 95 sem perder acertos. Assim, 93/167 resultados coincidiriam com a referência nesse cenário. Em B.1, a mesma intervenção recuperou 35 e em C.1 recuperou dois. Esses valores do [diagnóstico de ranking](../experiments/2026-12-19-c2/ranking.csv) não alteram a EX oficial. O recorte usa referências conhecidas e uma convenção de saída de uma coluna. Não se pode extrapolar essa regra para outros bancos nem prever o desempenho de uma combinação dos prompts.

## Abstenção e confiabilidade clínica

| Variante | Recusas corretas | Tentativas indevidas | Recusas indevidas | Cobertura | RS(0) | RS(10) |
|---|---:|---:|---:|---:|---:|---:|
| A | 201/232 (86,64%) | 31 | 11 | 81,77% | 54,86 | -387,10 |
| B | 200/232 (86,21%) | 32 | 6 | 82,29% | 61,13 | -322,36 |
| B.1 | 201/232 (86,64%) | 31 | 11 | 81,77% | 65,95 | -265,09 |
| B.2 | 212/232 (91,38%) | 20 | 22 | 79,88% | 65,86 | -256,58 |
| C.1 | 205/232 (88,36%) | 27 | 9 | 81,60% | 71,45 | -206,28 |
| C.2 | 203/232 (87,50%) | 29 | 9 | 81,77% | 66,47 | -261,13 |

C.2 acertou duas recusas a mais do que B.1 e reduziu de 11 para nove as recusas indevidas. Foram 381 erros penalizados, somando 344 divergências, oito consultas que falharam e 29 tentativas em irrespondíveis. B.1 teve 385 e C.1 teve 323. B.2 continua com o maior número de recusas corretas e C.1 com o melhor RS(10), ainda negativo. A penalidade descreve a métrica de avaliação e não mede risco clínico.

## Recursos e limites

| Variante | Tokens de entrada | Tokens de saída | Mediana clínica (s) | p95 clínico (s) |
|---|---:|---:|---:|---:|
| A | 3330490 | 967848 | 3,20 | 8,21 |
| B | 3409211 | 951688 | 3,38 | 8,96 |
| B.1 | 3678911 | 998628 | 3,16 | 8,82 |
| B.2 | 4372040 | 1319568 | 4,51 | 10,94 |
| C.1 | 4145492 | 1036913 | 3,46 | 8,72 |
| C.2 | 4180553 | 1033081 | 3,28 | 9,41 |

Com os [coeficientes históricos](../healthbench/score.py), o custo estimado de geração aumentou 8,44% contra B.1. Os tokens de entrada cresceram 13,64% e os de saída, 3,45%. Os valores usam o consumo registrado e as categorias de cache. Não conferimos a fatura. As latências medem a geração, com 16 trabalhadores em A e 32 nas demais condições.

Cada condição tem uma execução. A escolha das intervenções foi informada pelas mesmas partições já observadas. A avaliação mede concordância por execução em uma instância. A variação entre gerações, as convenções de saída e a dependência entre modelos de pergunta limitam a interpretação. Há um único esquema clínico. A transferência entre instituições exige confirmação independente.

**Próxima comparação sugerida.** Testar C.3 com os dois blocos na mesma geração, mantendo B.1, C.1 e C.2 como controles. Comparar C.3 com C.1 para isolar ranking na presença de projeção e com C.2 para isolar projeção na presença de ranking. Acompanhar as 764 respondíveis fora do recorte de ranking, as saídas de múltiplas colunas, as recusas e o custo.
