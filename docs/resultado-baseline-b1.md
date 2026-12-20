# B.1 · O que acrescenta exigir um plano explícito?

[Reprodução](../experiments/2026-12-19-b1/README.md) · [Tabelas](../experiments/2026-12-19-b1/metrics.csv) · [Comparações por pergunta](../experiments/2026-12-19-b1/paired.csv) · [Explorar o relatório local](../runs/baseline-b1/report.html) · [Diagnóstico das 904 falhas](diagnostico-baseline-b1/README.md) · [Artigo](../paper/main.tex)

**No EHRSQL, B.1 acertou 12 perguntas respondíveis a mais que B.2 e custou menos. B.2 evitou 11 tentativas indevidas adicionais.** A exigência de um plano explícito não mostrou ganho de EX clínica neste lote. B.1 é o controle indicado para a próxima evolução de acurácia e custo. Manter B.2 permite acompanhar o comportamento de abstenção com penalidade alta.

## O que foi isolado

B.1 utiliza o esquema integral, o recuperador de B e as orientações de B.2 sobre entidade, granularidade, projeção, agrupamento, agregação, filtros, ranking e booleanos. A saída estruturada de B.1 tem apenas o campo `sql`, que aceita nulo. O [gerador de B.1](../healthbench/output.py) não solicita o plano. O [gerador de B.2](../healthbench/planning.py) pede também os oito campos do plano e valida o par. Cada versão faz uma geração lógica por pergunta.

B.1 menos B estima a mudança associada ao conjunto de instruções de saída. B.2 menos B.1 compara a exigência de emitir o plano, incluindo as instruções de formato e a validação adicional. Não é possível observar eventual planejamento interno em B.1. Também não isolamos a instrução de booleanos do restante do texto.

## Acurácia de execução

| EX | N | A | B | B.1 | B.2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Spider | 1.034 | 814 (78,72%) | 804 (77,76%) | 801 (77,47%) | 801 (77,47%) |
| BIRD Mini-Dev | 500 | 220 (44,00%) | 236 (47,20%) | 225 (45,00%) | 227 (45,40%) |
| EHRSQL | 931 | 437 (46,94%) | 511 (54,89%) | 566 (60,79%) | 554 (59,51%) |
| Total por pergunta | 2.465 | 1.471 (59,68%) | 1.551 (62,92%) | 1.592 (64,58%) | 1.582 (64,18%) |

Cada pergunta respondível tem o mesmo peso na última linha. Os comparadores variam por conjunto. Os deltas usam as contagens originais, antes do arredondamento. A liderou no Spider, B no BIRD e B.1 no EHRSQL.

- **B.1 contra B.** No EHRSQL, as instruções de saída coincidiram com 55 acertos líquidos adicionais (+5,91 pontos percentuais). No BIRD e no Spider houve perdas de 11 e três acertos. O saldo nas 2.465 respondíveis foi de +41.
- **B.2 contra B.1.** Exigir o plano coincidiu com −12 acertos no EHRSQL (−1,29 ponto percentual), +2 no BIRD (+0,40) e empate no Spider. O saldo de −10 representa −0,41 ponto percentual no agregado.
- **B.1 contra A.** O ganho clínico chegou a 129 acertos (+13,86 pontos percentuais). O agregado subiu 121 acertos (+4,91 pontos percentuais).

## Comparações pareadas

Cada célula mostra ganhos / perdas (saldo) da primeira variante em relação à segunda. A tabela considera apenas as perguntas respondíveis. O relatório interativo abre com B.1 avaliado contra B.2, o sentido inverso da última linha.

| Comparação | Spider | BIRD | EHRSQL | Total |
| --- | ---: | ---: | ---: | ---: |
| B.1 − A | 26 / 39 (-13) | 48 / 43 (+5) | 164 / 35 (+129) | 238 / 117 (+121) |
| B.1 − B | 13 / 16 (-3) | 35 / 46 (-11) | 89 / 34 (+55) | 137 / 96 (+41) |
| B.2 − B.1 | 15 / 15 (+0) | 33 / 31 (+2) | 42 / 54 (-12) | 90 / 100 (-10) |

O empate no Spider oculta 30 trocas de acerto. O saldo de dois no BIRD envolve 64 trocas. No EHRSQL, dos 54 acertos de B.1 perdidos por B.2, 47 passaram a resultados divergentes, seis viraram recusas e um sofreu erro de execução.

### As duas versões corrigem os mesmos erros?

Cada dígito indica acerto (1) ou erro (0) na ordem B, B.1, B.2. Por exemplo, 010 significa acerto exclusivo de B.1 entre as três condições com recuperação de valores.

| B / B.1 / B.2 | Spider | BIRD | EHRSQL respondíveis | EHRSQL irrespondíveis |
| --- | ---: | ---: | ---: | ---: |
| 000 | 207 | 216 | 306 | 15 |
| 001 | 10 | 13 | 25 | 12 |
| 010 | 4 | 11 | 33 | 1 |
| 011 | 9 | 24 | 56 | 4 |
| 100 | 11 | 26 | 17 | 1 |
| 101 | 5 | 20 | 17 | 3 |
| 110 | 11 | 20 | 21 | 3 |
| 111 | 777 | 170 | 456 | 193 |

Entre as 420 perguntas respondíveis que B errou no EHRSQL, B.1 e B.2 corrigiram as mesmas 56. Outras 33 foram corrigidas somente por B.1 e 25 somente por B.2. Restaram 306 erros comuns. Isso delimita o ganho observado sem atribuir cada mudança individual ao formato do plano.

## Confiabilidade clínica

| EHRSQL valid | A | B | B.1 | B.2 |
| --- | ---: | ---: | ---: | ---: |
| SQL correto | 437 | 511 | 566 | 554 |
| Recusas corretas em 232 | 201 | 200 | 201 | 212 |
| Tentativas indevidas em 232 | 31 | 32 | 31 | 20 |
| Recusas indevidas em 931 | 11 | 6 | 11 | 22 |
| Cobertura | 81,77% | 82,29% | 81,77% | 79,88% |
| RS(0) | 54,86% | 61,13% | 65,95% | 65,86% |
| RS(10) | -387,10 | -322,36 | -265,09 | -256,58 |

Nas 232 irrespondíveis, B.2 ganhou 15 recusas corretas e perdeu quatro em relação a B.1. A vantagem de 11 quase compensou a perda de 12 respostas SQL. B.1 terminou com 767 acertos em 1.163 perguntas e B.2 com 766. A cobertura caiu 1,89 ponto percentual de B.1 para B.2.

A penalidade muda a ordenação. B.1 teve 385 erros penalizados (354 nas respondíveis e 31 nas irrespondíveis). B.2 teve 375 (355 e 20). A diferença RS(λ) de B.2 menos B.1 é 100 × (10λ − 1) / 1.163. Há empate em λ = 0,1. Em λ = 10, B.2 supera B.1 em 8,51 unidades. Os dois escores continuam negativos. Essa relação descreve os custos da métrica no conjunto observado e não estima risco clínico.

## Diagnósticos retrospectivos do EHRSQL

| Recorte | Casos | A | B | B.1 | B.2 |
|---|---:|---:|---:|---:|---:|
| Erros de B corrigíveis por conversão booleana | 25 | 6 | 0 | 21 | 22 |
| Medidas por período | 35 | 1 | 1 | 3 | 1 |
| Referência com DENSE_RANK | 167 | 2 | 3 | 16 | 13 |

Os 21 casos de booleanos corrigidos por B.1 também foram corrigidos por B.2. É consistente com uma contribuição das orientações comuns. O controle específico de booleanos ainda não foi testado. Essas [fatias diagnósticas](../experiments/2026-12-19-b1/clinical-subsets.csv) podem se sobrepor e foram escolhidas a partir das análises anteriores. Não representam uma validação independente. O desempenho baixo em medidas por período e rankings persiste nas duas versões.

## Custo e tempo

| Variante | Tokens de entrada | Tokens de saída | US$ estimados | Mediana EHRSQL (s) | p95 EHRSQL (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 3.330.490 | 967.848 | 0,8837 | 3,20 | 8,21 |
| B | 3.409.211 | 951.688 | 0,8850 | 3,38 | 8,96 |
| B.1 | 3.678.911 | 998.628 | 0,9416 | 3,16 | 8,82 |
| B.2 | 4.372.040 | 1.319.568 | 1,1889 | 4,51 | 10,94 |

A estimativa de B.1 para as 2.697 perguntas foi 20,80% menor que a de B.2 e 6,39% maior que a de B. Os valores usam os coeficientes históricos do avaliador e tokens registrados, incluindo cache. Não correspondem a uma fatura auditada. A latência mede a chamada ao modelo, sem a preparação do perfil nem a execução local de SQL. B, B.1 e B.2 usaram 32 trabalhadores e A usou 16.

## Escopo da evidência

Em 19/12/2026 fizemos 2.697 novas gerações de B.1 com `gpt-6-luna`. As 8.091 previsões de A, B e B.2 foram reutilizadas. Banco, gabaritos, código de recuperação, contagem de colunas candidatas por pergunta e avaliador foram conferidos. A auditoria precedeu as novas chamadas. Não usamos pistas externas do BIRD. A segunda pontuação local de B.1 reproduziu `cases.csv` e `summary.json` byte a byte. Ela não é uma segunda geração.

A ablação foi desenhada após observar B.2. Temos uma amostra de geração por configuração, partições de desenvolvimento e validação e somente um esquema no EHRSQL. Flutuação entre chamadas e mudanças do serviço podem afetar os contrastes. Antes de afirmar superioridade, repetir de forma pareada em dados intocados e, idealmente, em outro esquema clínico. Nenhuma variante padrão foi alterada.
