# C.1 · A escolha dinâmica das colunas melhora a resposta?

[Estudo e reprodução](../experiments/2026-12-19-c1/README.md) · [Protocolo](../experiments/2026-12-19-c1/protocol.md) · [Métricas](../experiments/2026-12-19-c1/metrics.csv) · [Pares](../experiments/2026-12-19-c1/paired.csv) · [Explorar localmente](../runs/baseline-c1/report.html) · [Artigo](../paper/main.tex)

**Na validação do EHRSQL, C.1 passou de 566 para 626 acertos sobre 931 perguntas respondíveis em relação a B.1.** O saldo de 60 acertos representa +6,44 pontos percentuais. Nos outros conjuntos, o saldo foi de +1 no Spider e −3 no BIRD. A melhoria observada concentra-se no conjunto clínico. A continua na liderança do Spider e B na do BIRD.

## Intervenção

O [gerador de C.1](../healthbench/projection.py) acrescenta uma instrução à mensagem de sistema de [B.1](../healthbench/output.py). A regra é comum a todos os bancos. O modelo interpreta a pergunta e determina quais expressões aparecem no SELECT externo. O pedido de entidades selecionadas por frequência pode exigir apenas seus nomes. Uma lista de nomes com as respectivas contagens deve incluir ambos. A referência temporal pode apenas definir intervalos ou fazer parte do que o usuário deseja receber.

Por exemplo, para uma tabela ilustrativa de vendas, “quais categorias tiveram mais vendas?” pede a categoria, com a contagem usada para ordenar. “Mostre a categoria e a quantidade de vendas de cada uma” pede duas colunas. Uma mudança no critério de seleção de linhas empatadas pertence a um experimento separado.

O gerador retorna somente SQL ou nulo, sem plano explícito. Não há classificador adicional, truncamento, reparo ou escolha de consulta com auxílio da referência. Os testes comparam o payload de B.1 e C.1 e verificam uma chamada lógica, a preservação de várias colunas e a retomada sem repetição. O SDK admite novas tentativas de transporte.

## Desempenho observado

Rodada de desenvolvimento de 19/12/2026. Foram geradas 2.697 novas respostas de C.1, em 32 trabalhadores com `gpt-6-luna`, sem `evidence` do BIRD. Os quatro lotes anteriores foram reutilizados. As partições foram Spider 1.0 dev, BIRD Mini-Dev SQLite e EHRSQL 2024 valid. As 232 perguntas irrespondíveis são avaliadas separadamente. O total dá peso igual a cada pergunta respondível e reúne comparadores distintos. Os custos incluem todas as perguntas.

| Variante | Spider dev | BIRD Mini-Dev | EHRSQL valid | Total respondível | US$ |
|---|---:|---:|---:|---:|---:|
| A | 814/1034 (78,72%) | 220/500 (44,00%) | 437/931 (46,94%) | 1471/2465 (59,68%) | 0,8837 |
| B | 804/1034 (77,76%) | 236/500 (47,20%) | 511/931 (54,89%) | 1551/2465 (62,92%) | 0,8850 |
| B.1 | 801/1034 (77,47%) | 225/500 (45,00%) | 566/931 (60,79%) | 1592/2465 (64,58%) | 0,9416 |
| B.2 | 801/1034 (77,47%) | 227/500 (45,40%) | 554/931 (59,51%) | 1582/2465 (64,18%) | 1,1889 |
| C.1 | 802/1034 (77,56%) | 222/500 (44,40%) | 626/931 (67,24%) | 1650/2465 (66,94%) | 1,0186 |

C.1 teve 2.456 previsões com SQL, 241 abstenções e nenhuma saída inválida no contrato do modelo. No Spider houve 229 divergências e três recusas. No BIRD houve 230 divergências, 24 recusas e 24 falhas do SQLite, incluindo 16 interrupções por tempo. No EHRSQL houve 296 divergências e nove recusas em perguntas respondíveis.

## Comparação pareada de C.1 com cada controle

Cada célula apresenta ganhos / perdas e o saldo em pontos percentuais. As quatro primeiras colunas de resultados consideram apenas as respondíveis. A última trata a abstenção em irrespondíveis como acerto. Os deltas são calculados antes do arredondamento das acurácias.

| Referência | Spider | BIRD | EHRSQL respondíveis | Total respondível | EHRSQL irrespondíveis |
|---|---:|---:|---:|---:|---:|
| A | 31 / 43 (-1,16 pp) | 50 / 48 (+0,40 pp) | 222 / 33 (+20,30 pp) | 303 / 124 (+7,26 pp) | 9 / 5 (+1,72 pp) |
| B | 16 / 18 (-0,19 pp) | 34 / 48 (-2,80 pp) | 145 / 30 (+12,35 pp) | 195 / 96 (+4,02 pp) | 9 / 4 (+2,16 pp) |
| B.1 | 14 / 13 (+0,10 pp) | 35 / 38 (-0,60 pp) | 94 / 34 (+6,44 pp) | 143 / 85 (+2,35 pp) | 7 / 3 (+1,72 pp) |
| B.2 | 17 / 16 (+0,10 pp) | 33 / 38 (-1,00 pp) | 112 / 40 (+7,73 pp) | 162 / 94 (+2,76 pp) | 5 / 12 (-3,02 pp) |

Contra B.1, o saldo de 58 acertos em 2.465 respondíveis vem de 143 ganhos e 85 regressões. No Spider, o saldo de uma pergunta oculta 27 mudanças. No BIRD são 73. Uma pequena diferença líquida pode coexistir com mudanças de interpretação em muitos pedidos.

## O que aconteceu com a projeção

O [diagnóstico de largura](../experiments/2026-12-19-c1/projection-width.csv) compara o número de colunas com a referência nas perguntas respondíveis cujas duas previsões executaram. Consultas que retornam zero linhas também têm largura definida pelo SQLite.

| Conjunto | Pares executados | Largura correta B.1 | Largura correta C.1 | Corrigida / perdida | Ganhos de EX simultâneos à correção da largura |
|---|---:|---:|---:|---:|---:|
| Spider | 1.029 | 1.007 | 1.010 | 4 / 1 | 2 |
| BIRD | 442 | 437 | 438 | 2 / 1 | 1 |
| EHRSQL | 914 | 753 | 891 | 139 / 1 | 60 |

No EHRSQL, as 914 referências desse recorte têm uma coluna. Em 139 casos a largura passou a coincidir e em 60 desses o resultado também passou a estar correto. Em 79 a largura foi corrigida e o resultado continuou divergente. A mudança inversa de largura perdeu um acerto. **Esses 60 ganhos simultâneos e o saldo de 60 no conjunto clínico inteiro são contagens diferentes.** A primeira é uma interseção em consultas executadas, a segunda é o saldo de 94 ganhos e 34 perdas nas 931 respondíveis. Outras partes do SQL também podem mudar.

A primeira coluna isolada havia eliminado centenas de acertos na [simulação de B.1](diagnostico-baseline-b1/README.md). Entre as consultas executadas nas duas versões com referência de várias colunas, a largura correta foi de 347 para 348 em 363 no Spider e permaneceu 204/206 no BIRD. Nesses mesmos recortes, a EX passou de 261 para 262 e de 110 para 107 acertos, respectivamente. A largura correta não garante o conteúdo.

### Recortes clínicos selecionados previamente

| Subconjunto | A | B | B.1 | B.2 | C.1 | Ganhos / perdas contra B.1 |
|---|---:|---:|---:|---:|---:|---:|
| Erros de B.1 recuperáveis por seleção de medida (76) | 1 | 2 | 0 | 3 | 56 | 56 / 0 |
| Medidas por período (35) | 1 | 1 | 3 | 1 | 25 | 24 / 2 |
| Ranking denso na referência (167) | 2 | 3 | 16 | 13 | 49 | 35 / 2 |
| Erros de representação booleana de B (25) | 6 | 0 | 21 | 22 | 23 | 2 / 0 |

Os [recortes](../experiments/2026-12-19-c1/clinical-subsets.csv) se sobrepõem. Das 76 divergências identificadas retrospectivamente, C.1 corrigiu 56 (73,68%) gerando SQL novo. O denominador foi selecionado por falha em B.1, portanto o zero de B.1 é uma condição de inclusão. O resultado completo é a referência para comparação. No ranking, o crescimento ocorreu sem orientar uma nova regra de empates. Restam 118 falhas entre essas 167 perguntas.

## Abstenção e confiabilidade

| Variante | Recusas corretas | Tentativas indevidas | Recusas indevidas | Cobertura | RS(0) | RS(10) |
|---|---:|---:|---:|---:|---:|---:|
| A | 201/232 (86,64%) | 31 | 11 | 81,77% | 54,86 | -387,10 |
| B | 200/232 (86,21%) | 32 | 6 | 82,29% | 61,13 | -322,36 |
| B.1 | 201/232 (86,64%) | 31 | 11 | 81,77% | 65,95 | -265,09 |
| B.2 | 212/232 (91,38%) | 20 | 22 | 79,88% | 65,86 | -256,58 |
| C.1 | 205/232 (88,36%) | 27 | 9 | 81,60% | 71,45 | -206,28 |

C.1 acertou quatro recusas a mais que B.1 e reduziu as recusas indevidas de 11 para nove. B.2 conserva o maior número de recusas corretas, com sete a mais que C.1. Em contrapartida, os erros penalizados em C.1 são 296 resultados incorretos e 27 tentativas em irrespondíveis, totalizando 323 contra 385 de B.1 e 375 de B.2. C.1 tem o melhor RS(10) observado, ainda negativo. Essa penalidade do benchmark não quantifica risco clínico.

## Recursos e limites

| Variante | Tokens de entrada | Tokens de saída | Mediana clínica (s) | p95 clínico (s) |
|---|---:|---:|---:|---:|
| A | 3330490 | 967848 | 3,20 | 8,21 |
| B | 3409211 | 951688 | 3,38 | 8,96 |
| B.1 | 3678911 | 998628 | 3,16 | 8,82 |
| B.2 | 4372040 | 1319568 | 4,51 | 10,94 |
| C.1 | 4145492 | 1036913 | 3,46 | 8,72 |

O custo estimado de geração de C.1 aumentou 8,18% em relação a B.1. Os tokens de entrada cresceram 12,68% e os de saída, 3,83%. Usamos os [coeficientes históricos](../healthbench/score.py) com categorias de cache, sem conferência de fatura. A mediana e o p95 são tempos de geração sob concorrência. A usou 16 trabalhadores e as demais condições, 32.

Cada configuração tem uma execução. As previsões de B.1 orientaram o desenho de C.1 e as partições já eram conhecidas. A variação do modelo e as convenções de apresentação da referência podem explicar parte das mudanças. Uma série sem rótulos temporais pode coincidir com o gabarito e ser menos útil para uma pessoa. O estudo mede concordância do resultado executado, sem demonstrar equivalência semântica ou transferência clínica entre instituições.

**Próximo controle sugerido.** Manter C.1 como referência de projeção e B.1 como base comum. Em uma rodada futura, testar a instrução de empates isolada sobre B.1 antes de combiná-la com C.1. Manter os controles de saída com várias colunas, abstenção e custo nos três conjuntos. Validar a hipótese em um esquema clínico independente.
