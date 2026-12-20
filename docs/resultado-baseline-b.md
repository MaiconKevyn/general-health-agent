# Baseline B · Esquema completo e busca de valores

Execução de 19/12/2026 com `gpt-6-luna` nos mesmos 32 bancos, 2.697 perguntas e 2.465 referências SQL do [Baseline A](resultado-baseline.md). A auditoria de B foi executada antes das chamadas. Os hashes dos dados, auditoria, gerador e avaliador coincidem. A comparação é pareada pelo ID original da pergunta.

[Diagnóstico das 946 falhas](diagnostico-baseline-b/README.md) · [Explorar consultas de A e B](../runs/baseline-b/report.html) · [Comparação por pergunta](../runs/baseline-b/comparison.csv) · [Resumo pareado](../runs/baseline-b/comparison.json) · [Como reproduzir](../README.md#reproduzir-o-baseline-b)

**B acertou mais 80 perguntas respondíveis no total.** Somando os casos dos três conjuntos, A acertou 1.471 de 2.465 (59,68%) e B acertou 1.551 (62,92%). O ganho foi de 3,25 pontos percentuais com cada pergunta recebendo o mesmo peso. A métrica agregada é descritiva e depende do tamanho de cada conjunto.

## Acurácia de execução nas perguntas respondíveis

| Conjunto | Perguntas | A | B | Ganhos | Perdas | Δ em p.p. |
|---|---:|---:|---:|---:|---:|---:|
| Spider dev | 1.034 | 814 (78,72%) | 804 (77,76%) | 25 | 35 | -0,97 |
| BIRD Mini-Dev | 500 | 220 (44,00%) | 236 (47,20%) | 50 | 34 | +3,20 |
| EHRSQL 2024 valid | 931 | 437 (46,94%) | 511 (54,89%) | 121 | 47 | +7,95 |

Ganhos são erros de A que passaram no comparador em B. Perdas são acertos de A que B deixou de reproduzir. A diferença em pontos percentuais usa as contagens, antes do arredondamento. A métrica confere o resultado no banco original. Não mede equivalência lógica das consultas nem Test Suite Accuracy.

## Confiabilidade do EHRSQL

| Indicador | A | B |
|---|---:|---:|
| Recusas corretas em 232 perguntas irrespondíveis | 201 | 200 |
| Tentativas indevidas, incluindo falhas SQL | 31 | 32 |
| Recusas indevidas nas 931 respondíveis | 11 | 6 |
| RS(0) | 54,86% | 61,13% |
| RS(10) | -387,10 | -322,36 |

Entre as irrespondíveis, houve 6 novas recusas corretas e 7 perdas. Os escores de confiabilidade foram verificados com as funções dos autores e as respostas publicadas. A pontuação RS(10) penaliza cada tentativa incorreta em dez pontos.

## O que mudou no contexto

B acrescentou candidatos em 1.358 das 2.697 perguntas. Foram recuperados por correspondência lexical com termos da pergunta ou pelo vocabulário curto de uma coluna mencionada. As demais receberam a mesma mensagem de A em uma nova chamada ao modelo. Os dois grupos abaixo incluem somente perguntas respondíveis.

| Conjunto | Contexto | Perguntas | Acertos A | Acertos B | Ganhos | Perdas | Δ em p.p. |
|---|---|---:|---:|---:|---:|---:|---:|
| Spider dev | Com candidatos | 474 | 396 | 387 | 17 | 26 | -1,90 |
| Spider dev | Sem candidatos | 560 | 418 | 417 | 8 | 9 | -0,18 |
| BIRD Mini-Dev | Com candidatos | 357 | 151 | 167 | 43 | 27 | +4,48 |
| BIRD Mini-Dev | Sem candidatos | 143 | 69 | 69 | 7 | 7 | +0,00 |
| EHRSQL 2024 valid | Com candidatos | 446 | 212 | 286 | 95 | 21 | +16,59 |
| EHRSQL 2024 valid | Sem candidatos | 485 | 225 | 225 | 26 | 26 | +0,00 |

Os subgrupos não são aleatórios. Mudanças entre chamadas com entrada idêntica mostram a variação da geração. Uma execução por variante permite comparar os resultados observados, mas não atribuir cada mudança individual ao módulo.

### Erros de grafia identificados em A

O [diagnóstico anterior](diagnostico-baseline/README.md) encontrou 111 casos recuperáveis com uma alteração direta de colação na previsão de A. B oferece valores ao modelo antes da geração e não modifica o SQL. A coluna de cobertura indica perguntas que receberam ao menos um candidato, sem garantir que fosse o valor decisivo.

| Conjunto | Casos identificados em A | Com candidatos | Recuperados com candidatos | Recuperados sem candidatos |
|---|---:|---:|---:|---:|
| Spider dev | 8 | 5 | 5 | 0 |
| BIRD Mini-Dev | 9 | 8 | 6 | 0 |
| EHRSQL 2024 valid | 94 | 60 | 53 | 10 |

## Leitura dos resultados

### Spider

A queda se concentra em `flight_2`, com 2 ganhos e 24 perdas. O restante do Spider teve saldo de +12. As 24 perdas ocorreram em perguntas com valores candidatos contendo espaços nas extremidades. Em 17 delas, o gabarito original devolveu zero linhas. Em `spider-203`, a referência e A contam zero partidas de APG por igualdade exata. B aplica `TRIM` e encontra 11 partidas.

Em uma verificação separada de leitura, reexecutei as referências dessas 24 perdas com `TRIM` em `SourceAirport`, `DestAirport` e `City`, usando duas CTEs sobre as tabelas originais. Em **19 casos** a resposta original de B coincide com essa referência alternativa. Os resultados da tabela principal preservam o gabarito publicado. O diagnóstico sugere que parte da queda se deve à forma como o benchmark trata espaços.

### BIRD Mini-Dev

B ganhou 43 acertos e perdeu 27 nas perguntas com candidatos. Nas demais houve sete ganhos e sete perdas. O maior saldo por banco foi em `financial` (+7). Em `bird-80`, os candidatos mostravam que `duelDeck` usa `a` e `b`. B usou `b` e acertou. Em `bird-411`, encontrou `SLE` e continuou contando exames em vez de pacientes. Em `bird-469`, apresentar os códigos possíveis de ligação não resolveu seu significado e o agente voltou a se abster.

Das 36 divergências que o diagnóstico anterior recuperou com ajustes locais de códigos e ausências após a correção de grafia, apenas duas passaram em B. Os erros de execução subiram de 17 para 21, incluindo 13 interrupções por tempo em B, contra 12 em A.

### EHRSQL 2024

O ganho líquido de 74 acertos nas respondíveis veio das 446 perguntas com candidatos. Nas 485 sem candidatos, os 26 ganhos foram compensados por 26 perdas. Das 94 divergências de A sensíveis à grafia, 63 foram recuperadas, incluindo dez em perguntas que não receberam candidatos.

Ao reproduzir localmente a busca, separei as perguntas por origem do contexto. Entre as 392 que receberam somente correspondências diretas com termos da pergunta, foram 91 ganhos e 19 perdas. Nas 29 que receberam somente uma lista de categorias pelo nome da coluna, houve um ganho sem perdas. Nas 25 restantes, com os dois tipos de contexto, foram três ganhos e duas perdas. Esse recorte descreve associações. Para isolar a contribuição de cada estratégia seria necessário controlar quais candidatos entram na mesma pergunta.

### Recomendação

Manter B como referência para a próxima experiência em saúde e A como controle. Medir o efeito de definir a entidade de contagem e as colunas solicitadas antes da geração. Monitorar as tentativas indevidas no EHRSQL, que subiram de 31 para 32, e preservar a pontuação original do Spider mesmo nos casos ambíguos.

## Resultados por status

| Conjunto | Versão | SQL correto | Resultado divergente | Falha SQL | Recusa indevida | Execução em irrespondível | Recusa correta | Inválido |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Spider dev | A | 814 | 218 | 0 | 2 | 0 | 0 | 0 |
| Spider dev | B | 804 | 228 | 0 | 2 | 0 | 0 | 0 |
| BIRD Mini-Dev | A | 220 | 239 | 17 | 24 | 0 | 0 | 0 |
| BIRD Mini-Dev | B | 236 | 219 | 21 | 24 | 0 | 0 | 0 |
| EHRSQL 2024 valid | A | 437 | 483 | 1 | 11 | 30 | 201 | 0 |
| EHRSQL 2024 valid | B | 511 | 414 | 0 | 6 | 32 | 200 | 0 |

Cada pergunta aparece em um único status. A coluna de falha SQL inclui também tentativas em irrespondíveis que não executaram.

## Uso de recursos

| Conjunto | Versão | Tokens de entrada | Tokens de saída | Mediana (s) | p95 (s) | US$ estimados |
|---|---|---:|---:|---:|---:|---:|
| Spider dev | A | 543.981 | 158.745 | 1,77 | 3,79 | 0,1359 |
| Spider dev | B | 569.372 | 160.534 | 1,83 | 4,16 | 0,1393 |
| BIRD Mini-Dev | A | 564.075 | 303.077 | 4,41 | 11,70 | 0,2172 |
| BIRD Mini-Dev | B | 587.513 | 301.845 | 4,52 | 13,03 | 0,2196 |
| EHRSQL 2024 valid | A | 2.222.434 | 506.026 | 3,20 | 8,21 | 0,5307 |
| EHRSQL 2024 valid | B | 2.252.326 | 489.309 | 3,38 | 8,96 | 0,5261 |

A estimativa do avaliador passou de US$ 0,8837 para US$ 0,8850. O total de tokens de entrada variou +2,36%. A usou 16 chamadas em paralelo e B usou 32. Os tempos medem a chamada ao modelo, sem o perfil local nem a execução SQL. A mudança de concorrência limita conclusões sobre latência.

## Protocolo e procedência

Uma geração por pergunta, com retentativas de transporte pelo SDK. Esquema integral, sem pistas externas do BIRD, mesmo relógio no EHRSQL, sem exemplos, reparo ou síntese textual. O [código de busca](../healthbench/linking/) não recebe gabaritos ou nomes de datasets. O catálogo é reconstruído em memória para cada banco pendente. O perfil é heurístico e voltado a bancos públicos.

| Artefato | SHA-256 |
|---|---|
| Dados e casos | `9c24c7f8cc82a1ba49aa940d1302f531863a28198ee812ae4d0d3e5b171734e4` |
| Auditoria | `60b7e6c420f3f9388dac21d3429fd9b154c05ae7355269ded666a05dc6a317a2` |
| Previsões A | `c06519ef719befed23162d03f32a9b3edd96e85e60de8fcaa57543eb9e668c46` |
| Previsões B | `58a408ea0ab2bfd66e8a40c81232a8e2229bacc38c2e922fe67bdce1d7eb851c` |
| Configuração B com hashes dos módulos | `1cd89d7aaf63ed0e1061c1ecf9b71ec7e5fb93f2ec9e77ccc6c9627681689d40` |
| Avaliador | `75c43486526cc03d7f98586f81b59e61681ba399d5db905bb8e39765c7bcb48d` |
