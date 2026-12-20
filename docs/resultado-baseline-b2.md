# Baseline B.2 · Planejamento e SQL em uma chamada

[Relatório interativo com A e B](../runs/baseline-b2/report.html) · [Comparação por ID](../runs/baseline-b2/comparison.csv) · [Resumo pareado](../runs/baseline-b2/comparison.json) · [Reprodução](../README.md#reproduzir-o-baseline-b2)

**B.2 obteve 31 acertos líquidos adicionais sobre B nas respondíveis.** O ganho ficou concentrado no EHRSQL (+43). Spider perdeu três e BIRD perdeu nove. Para experimentos em saúde, B.2 é a melhor referência observada neste lote. Manteria B como controle de custo e de generalização. Uma execução por variante e um único banco no EHRSQL limitam a extrapolação.

## Acurácia de execução

A tabela inclui as 2.465 perguntas respondíveis. O total atribui o mesmo peso a cada pergunta. As diferenças são calculadas pelas contagens, antes de arredondar.

| Conjunto | Perguntas | A | B | B.2 | B.2 − A (p.p.) | B.2 − B (p.p.) |
|---|---:|---:|---:|---:|---:|---:|
| Spider dev | 1.034 | 814 (78,72%) | 804 (77,76%) | 801 (77,47%) | -1,26 | -0,29 |
| BIRD Mini-Dev | 500 | 220 (44,00%) | 236 (47,20%) | 227 (45,40%) | +1,40 | -1,80 |
| EHRSQL 2024 valid | 931 | 437 (46,94%) | 511 (54,89%) | 554 (59,51%) | +12,57 | +4,62 |
| **Total** | 2.465 | 1.471 (59,68%) | 1.551 (62,92%) | 1.582 (64,18%) | +4,50 | +1,26 |

## Ganhos e perdas por pergunta

Cada ganho é uma resposta anteriormente incorreta que B.2 acertou. Cada perda é um acerto anterior perdido. As abstenções em irrespondíveis entram na seção de confiabilidade.

| Conjunto | Ganhos sobre A | Perdas frente a A | Ganhos sobre B | Perdas frente a B |
|---|---:|---:|---:|---:|
| Spider dev | 31 | 44 | 19 | 22 |
| BIRD Mini-Dev | 45 | 38 | 37 | 46 |
| EHRSQL 2024 valid | 155 | 38 | 81 | 38 |
| **Total** | 231 | 120 | 137 | 106 |

As recusas indevidas passaram de 32 em B para 68 em B.2. No Spider, B.2 recusou oito perguntas e quatro delas eram acertos em B. No BIRD, manteve as 24 recusas de B e acrescentou 14, incluindo quatro acertos de B. No EHRSQL, quatro dos 22 casos recusados eram acertos em B. A queda no Spider e no BIRD merece acompanhamento em uma repetição antes de mudar a configuração padrão.

## Confiabilidade do EHRSQL

| Variante | Recusas corretas em 232 | Tentativas indevidas | Recusas indevidas em 931 | Acertos em 1.163 | RS(0) | RS(10) |
|---|---:|---:|---:|---:|---:|---:|
| A | 201 | 31 | 11 | 638 | 54,86% | -387,10 |
| B | 200 | 32 | 6 | 711 | 61,13% | -322,36 |
| B.2 | 212 | 20 | 22 | 766 | 65,86% | -256,58 |

B.2 ganhou 16 recusas corretas e perdeu quatro em relação a B. Com as 43 respostas SQL líquidas adicionais, o saldo foi de 55 acertos nas 1.163 perguntas. O relatório interativo usa RS(0) na barra principal do EHRSQL e inclui as recusas nas contagens de ganhos e perdas. A tabela de EX aqui considera apenas as 931 respondíveis.

O avaliador confere o resultado contra o arquivo de respostas publicado e as funções de pontuação dos autores. RS(0) inclui recusas corretas. RS(10) dá um ponto por acerto, zero por recusa indevida e menos dez por tentativa incorreta. O escore é dividido pelo número de perguntas e multiplicado por 100.

## O plano e as colunas de saída

O SQLite informa a largura da saída mesmo quando a consulta não devolve linhas. A verificação abaixo usa somente previsões executadas em perguntas respondíveis, com o mesmo pré-processamento do avaliador. Conferi o número de colunas declarado em `output_columns` e o número de colunas no resultado do SQL. Essa conferência não avalia o significado da coluna nem altera a previsão.

| Conjunto | SQLs de B.2 conferidos | Largura igual à do plano | Várias colunas em A | Várias colunas em B | Várias colunas em B.2 |
|---|---:|---:|---:|---:|---:|
| Spider dev | 1026 | 1026 | 367 | 362 | 363 |
| BIRD Mini-Dev | 438 | 438 | 217 | 215 | 204 |
| EHRSQL 2024 valid | 906 | 906 | 221 | 220 | 183 |
| **Total** | 2370 | 2370 | 805 | 797 | 750 |

### Recortes do EHRSQL

Os valores de A, B e B.2 abaixo são contagens de acertos. Os dois primeiros recortes usam os modelos de pergunta anotados e o SQL de referência. Os demais partem dos [erros observados em B](diagnostico-baseline-b/README.md), portanto não permitem estimar um ganho líquido para o conjunto. As linhas se sobrepõem.

| Recorte | Casos | A | B | B.2 | Ganhos sobre B | Perdas frente a B |
|---|---:|---:|---:|---:|---:|---:|
| Médias e outras medidas por período | 35 | 1 | 1 | 1 | 1 | 1 |
| Referência com DENSE_RANK | 167 | 2 | 3 | 13 | 11 | 1 |
| B errou e devolveu várias colunas com linhas | 185 | 6 | 0 | 14 | 14 | 0 |
| B divergiu apenas no booleano textual | 25 | 6 | 0 | 22 | 22 | 0 |
| B errou por projeção, booleano ou interação com grafia | 96 | 9 | 0 | 32 | 32 | 0 |
| B errou por seleção da medida agregada | 27 | 1 | 0 | 0 | 0 | 0 |
| B errou por empates após ajustes de saída | 50 | 0 | 0 | 0 | 0 | 0 |

### O que mudou na prática

- **Booleanos.** B.2 recuperou 22 dos 25 erros de B que o teste anterior resolvia convertendo texto em booleano. Em `ehrsql-7cf6accf1943c04c3021431d`, B transformava a existência de uma admissão em texto e B.2 retornou o indicador de `EXISTS`. Como o prompt inclui uma instrução específica sobre booleanos, o ganho pode vir dessa instrução, do plano ou de ambos.
- **Projeção.** Nas 35 perguntas por período, B.2 produziu 29 planos com mais de uma coluna, cinco com uma coluna e uma recusa. Em `ehrsql-b9c136c1e1d19649caabdeb4`, o plano pediu `month` e `avg_level`. O SQL cumpriu o plano, mas o avaliador esperava somente a medida. A largura da saída coincide com o plano em todos os SQLs conferidos. Isso não garante que o plano seja adequado à pergunta.
- **Empates.** B.2 acertou 13 das 167 perguntas cuja referência usa classificação densa. O ganho sobre B foi de dez casos, e 154 continuam incorretas. No recorte de 50 casos que respondiam à reescrita de ranking do diagnóstico anterior não houve recuperação. B.2 não implementa aquela reescrita.
- **Limite da simulação anterior.** Os 77,55% do diagnóstico de B foram obtidos com intervenções retrospectivas que incluíam grafia, projeção e ranking. A execução real de B.2 atingiu 59,51%. A diferença reforça a necessidade de testar decisões de projeção e empates separadamente.

## Uso do modelo

| Variante | Tokens de entrada | Tokens de saída | Custo estimado (US$) | Centavos de dólar por SQL correto |
|---|---:|---:|---:|---:|
| A | 3.330.490 | 967.848 | 0,8837 | 0,0601 |
| B | 3.409.211 | 951.688 | 0,8850 | 0,0571 |
| B.2 | 4.372.040 | 1.319.568 | 1,1889 | 0,0751 |

O custo estimado para B.2 foi US$ 1,1889, uma variação de +34,34% sobre B e +34,53% sobre A. A entrada variou +28,24% e a saída +38,66% em relação a B. O cálculo mantém os coeficientes do [avaliador](../healthbench/score.py) nas três execuções e considera o cache informado pelo provedor. A estimativa usa o consumo registrado nas respostas salvas, sem pretensão de reproduzir o faturamento da conta.

| Conjunto | Variante | Entrada | Saída | Mediana (s) | p95 (s) | US$ estimados |
|---|---|---:|---:|---:|---:|---:|
| Spider dev | A | 543.981 | 158.745 | 1,77 | 3,79 | 0,1359 |
| Spider dev | B | 569.372 | 160.534 | 1,83 | 4,16 | 0,1393 |
| Spider dev | B.2 | 938.510 | 268.864 | 2,57 | 5,69 | 0,2357 |
| BIRD Mini-Dev | A | 564.075 | 303.077 | 4,41 | 11,70 | 0,2172 |
| BIRD Mini-Dev | B | 587.513 | 301.845 | 4,52 | 13,03 | 0,2196 |
| BIRD Mini-Dev | B.2 | 766.013 | 381.340 | 5,48 | 14,25 | 0,2852 |
| EHRSQL 2024 valid | A | 2.222.434 | 506.026 | 3,20 | 8,21 | 0,5307 |
| EHRSQL 2024 valid | B | 2.252.326 | 489.309 | 3,38 | 8,96 | 0,5261 |
| EHRSQL 2024 valid | B.2 | 2.667.517 | 669.364 | 4,51 | 10,94 | 0,6680 |

Foram salvas 2.697 respostas distintas, todas com estrutura válida. O código faz uma única solicitação lógica por pergunta. O SDK pode repetir tentativas de transporte. A geração de `bird-217` levou 216,56 segundos. O relatório usa apenas os tokens declarados pelo provedor nas respostas recebidas.

A medição é por chamada ao provedor e não cobre a execução local do SQL. A usou 16 chamadas concorrentes. B e B.2 usaram 32. A latência também depende de carga e eventuais retentativas de transporte.

## Detalhamento das saídas

| Conjunto | Versão | SQL correto | Divergente | Falha SQL | Recusa indevida | SQL executado em irrespondível | Recusa correta | Inválida |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Spider dev | A | 814 | 218 | 0 | 2 | 0 | 0 | 0 |
| Spider dev | B | 804 | 228 | 0 | 2 | 0 | 0 | 0 |
| Spider dev | B.2 | 801 | 225 | 0 | 8 | 0 | 0 | 0 |
| BIRD Mini-Dev | A | 220 | 239 | 17 | 24 | 0 | 0 | 0 |
| BIRD Mini-Dev | B | 236 | 219 | 21 | 24 | 0 | 0 | 0 |
| BIRD Mini-Dev | B.2 | 227 | 211 | 24 | 38 | 0 | 0 | 0 |
| EHRSQL 2024 valid | A | 437 | 483 | 1 | 11 | 30 | 201 | 0 |
| EHRSQL 2024 valid | B | 511 | 414 | 0 | 6 | 32 | 200 | 0 |
| EHRSQL 2024 valid | B.2 | 554 | 352 | 3 | 22 | 20 | 212 | 0 |

## Protocolo e limites

Execução de 19/12/2026 com `gpt-6-luna` em 32 bancos SQLite. Os resultados de A e B vieram das execuções congeladas anteriormente. B.2 gerou novas previsões para os 2.697 IDs. Preservamos o esquema integral, a busca de B, a ausência da pista externa do BIRD e o horário de referência do EHRSQL. Verifiquei os hashes das entradas e previsões, os IDs e a contagem de colunas candidatas de B e B.2 em cada pergunta. Os gabaritos foram auditados antes das chamadas.

B.2 acrescenta ao prompt uma [especificação do plano](../healthbench/planning.py) e exige estrutura JSON para plano e SQL na mesma resposta. Não houve chamada de revisão, ajuste automático dos SQLs ou política fixa de empates. Uma saída inválida conta como erro. A abstenção exige ambos os campos nulos. A comparação B.2 × B mede o conjunto dessas mudanças de instrução e formato. Uma única execução por variante não separa a variação do modelo de todos os efeitos do planejamento.

EX compara resultados no banco disponível, sem provar equivalência lógica do SQL. O Spider usa os bancos originais, sem Test Suite Accuracy. As partições são as de desenvolvimento ou validação.

| Artefato | SHA-256 |
|---|---|
| Dados e casos | `9c24c7f8cc82a1ba49aa940d1302f531863a28198ee812ae4d0d3e5b171734e4` |
| Auditoria | `60b7e6c420f3f9388dac21d3429fd9b154c05ae7355269ded666a05dc6a317a2` |
| Gerador base | `37ab47e3750939e3f260670102302e5a7734f5599902cd50622cdd9db3f4e95c` |
| Planejamento B.2 | `8ea10781b6d0e5fae16c3a376c2716911c759a7ef71bd3484693f8a7bf612887` |
| Avaliador comum | `75c43486526cc03d7f98586f81b59e61681ba399d5db905bb8e39765c7bcb48d` |
| Previsões de A | `c06519ef719befed23162d03f32a9b3edd96e85e60de8fcaa57543eb9e668c46` |
| Previsões de B | `58a408ea0ab2bfd66e8a40c81232a8e2229bacc38c2e922fe67bdce1d7eb851c` |
| Previsões de B.2 | `69d0f82528aad23ea330a5721dbc394bbfc857f6b07d0b889c7d8c5d1c39abd7` |
