# Baseline A · Esquema completo

Execução local de 19/12/2026 com `gpt-6-luna`, 16 chamadas concorrentes, 32 bancos SQLite e 2.697 perguntas originais. Cada pergunta teve uma previsão estruturada. A única informação contextual adicional no EHRSQL foi o relógio fixo da tarefa. O BIRD foi executado sem a pista `evidence`. Não houve exemplos, busca de valores, reparo ou síntese em linguagem natural.

Os 2.465 SQLs de referência executaram sem erro. No EHRSQL, a auditoria também confirmou os 232 casos sem resposta e verificou cada referência contra o arquivo de respostas dos autores. A auditoria garante reprodutibilidade de execução. Ambiguidades dos enunciados e erros conceituais nos gabaritos continuam possíveis.

## Resultados

| Conjunto | Perguntas | SQLs executados | SQLs corretos | Perguntas respondíveis | EX nas respondíveis |
|---|---:|---:|---:|---:|---:|
| Spider dev | 1.034 | 1.032 | 814 | 1.034 | 78,72% |
| BIRD Mini-Dev | 500 | 459 | 220 | 500 | 44,00% |
| EHRSQL valid | 1.163 | 950 | 437 | 931 | 46,94% |

A coluna de execução inclui tentativas indevidas em casos sem resposta. EX é a fração de resultados aceitos pelo comparador entre perguntas respondíveis. No Spider, EX usa os bancos originais e preserva DISTINCT. A cota de download das bases adicionais impediu medir Test Suite Accuracy. Os números são por partição de desenvolvimento ou validação, sem submissão aos rankings.

### Confiabilidade no EHRSQL

O modelo acertou 201 das 232 abstenções esperadas (86,64%) e tentou responder 31 perguntas sem resposta. Somando acertos de SQL e abstenções corretas, foram **638 de 1.163**. O RS(0) foi **54,86%** e o RS(10) foi **-387,10**. A penalidade de dez pontos por tentativa errada torna possível uma pontuação negativa. O cálculo foi conferido com as funções de pontuação oficiais e o arquivo de respostas publicado.

### Divergências

| Conjunto | Resultado diferente | Erro de execução | Abstenção indevida | SQL executado em pergunta irrespondível | Saída inválida |
|---|---:|---:|---:|---:|---:|
| Spider dev | 218 | 0 | 2 | 0 | 0 |
| BIRD Mini-Dev | 239 | 17 | 24 | 0 | 0 |
| EHRSQL valid | 483 | 1 | 11 | 30 | 0 |

As colunas são mutuamente exclusivas. Uma tentativa indevida que falha na execução entra em erro de execução. Interrupções pelo limite de 30 segundos no SQLite foram 0 no Spider, 12 no BIRD e 0 no EHRSQL.

### BIRD por dificuldade

| Grupo | Perguntas | SQLs executados | SQLs corretos | Perguntas respondíveis | EX nas respondíveis |
|---|---:|---:|---:|---:|---:|
| simple | 8 | 7 | 4 | 8 | 50,00% |
| moderate | 32 | 30 | 12 | 32 | 37,50% |
| challenging | 460 | 422 | 204 | 460 | 44,35% |

### Três casos para revisar

- **spider-22** pede o número de shows em cada estádio. O gabarito usa uma junção interna e retorna cinco estádios. O modelo usa uma junção à esquerda e inclui quatro estádios adicionais com zero shows. A diferença de interpretação foi contabilizada como erro.
- **bird-0** compara a proporção máxima de elegibilidade para alimentação gratuita. O modelo selecionou a taxa disponível e obteve `0.904907975460123`. A referência dividiu as contagens e obteve `0.9049079754601227`. A igualdade exata do BIRD marcou divergência. O protocolo original foi mantido.

- **ehrsql-776a4927e962a0f0d91d35e7** pede a via de administração de um medicamento. A previsão mudou maiúsculas e minúsculas no nome e incluiu dose e unidade além da via. Executou sem erro e não encontrou registros. A referência encontrou uma via. É um exemplo de como um resultado vazio pode esconder uma falha na escolha do filtro.

O SQLite publicado pelo EHRSQL contém a visão `patient_treatment_response`, que referencia `p.hadm_id` em uma tabela sem essa coluna. Mantive o esquema integral. A única falha de execução do EHRSQL ocorreu ao usar essa visão em uma pergunta sem resposta.

## Tempo e uso

| Conjunto | Mediana | p95 | Tokens de entrada | Tokens de saída | US$ estimados |
|---|---:|---:|---:|---:|---:|
| Spider dev | 1,77 s | 3,79 s | 543.981 | 158.745 | 0,1359 |
| BIRD Mini-Dev | 4,41 s | 11,70 s | 564.075 | 303.077 | 0,2172 |
| EHRSQL valid | 3,20 s | 8,21 s | 2.222.434 | 506.026 | 0,5307 |

As latências são das chamadas ao modelo. O custo estimado total de **US$ 0,8837** usa a [tabela de preços do GPT-6 Luna Standard](https://developers.openai.com/api/docs/pricing) e os tokens reportados pela API, incluindo leituras e gravações de cache. É uma estimativa de uso, sujeita a diferenças de faturamento.

## Como conferir

Consulte o [protocolo de reprodução](../README.md) e o [diagnóstico das 1.025 falhas](diagnostico-baseline/README.md). Os artefatos completos ficam localmente em `runs/baseline/`. O [relatório interativo](../runs/baseline/report.html) permite inspecionar as perguntas e o SQL. Os hashes abaixo identificam os arquivos da execução. Para identificar o lote de previsões, o avaliador concatena os hashes hexadecimais dos JSONs na ordem dos casos e calcula o SHA-256 dessa sequência.

| Artefato | SHA-256 |
|---|---|
| Agente | `37ab47e3750939e3f260670102302e5a7734f5599902cd50622cdd9db3f4e95c` |
| Inventário de dados e casos | `9c24c7f8cc82a1ba49aa940d1302f531863a28198ee812ae4d0d3e5b171734e4` |
| Auditoria | `60b7e6c420f3f9388dac21d3429fd9b154c05ae7355269ded666a05dc6a317a2` |
| Previsões | `c06519ef719befed23162d03f32a9b3edd96e85e60de8fcaa57543eb9e668c46` |
| Avaliador | `75c43486526cc03d7f98586f81b59e61681ba399d5db905bb8e39765c7bcb48d` |
