# Diagnóstico do baseline A

**A maior oportunidade que se repete nos três conjuntos é conferir como os valores da pergunta estão armazenados no banco.** Apenas mudar a comparação de texto recuperou 111 respostas, das quais 94 no EHRSQL. A maior oportunidade específica do EHRSQL está em retornar exatamente o dado pedido e tratar empates. No BIRD, códigos e convenções de ausência explicam parte importante dos erros. No Spider, precisamos distinguir falha de interpretação de uma escolha plausível que diverge do gabarito.

Este diagnóstico usa as [previsões originais do baseline A](../resultado-baseline.md) com esquema completo, sem exemplos nem busca de valores e sem `evidence` no BIRD. As intervenções abaixo são testes retrospectivos sobre consultas já geradas. Não houve nova chamada ao modelo, mudança no agente ou alteração das notas oficiais da execução local.

## Onde ocorreram as falhas

| Conjunto | EX nas respondíveis | Resultado divergente | Erro SQL em respondível | Abstenção indevida | Tentativa em irrespondível | Total de falhas |
|---|---:|---:|---:|---:|---:|---:|
| Spider dev | 814/1.034 (78,72%) | 218 | 0 | 2 | — | 220 |
| BIRD Mini-Dev | 220/500 (44,00%) | 239 | 17 | 24 | — | 280 |
| EHRSQL 2024 valid | 437/931 (46,94%) | 483 | 0 | 11 | 31 | 525 |
| Total | | 940 | 17 | 37 | 31 | 1.025 |

**91,7% das falhas são consultas que executaram e retornaram um resultado diferente.** Um mecanismo que só reage a erros do SQLite alcançaria uma pequena parte do problema. As 31 tentativas indevidas incluem a única falha SQL do EHRSQL, causada por uma visão inválida da base. O relatório original classifica essa tentativa pelo erro de execução. Aqui ela fica na categoria de decisão de responder, sem dupla contagem.

### Como interpretar os números

- Conferi o inventário de dados e o hash das 2.697 previsões. Reexecutei os 940 pares de SQL divergentes em leitura com os comparadores do projeto. Todos continuaram divergentes. EX compara resultados no banco disponível. Coincidência de resultados não prova equivalência lógica das consultas nem valida a interpretação de negócio.
- Testei mudanças isoladas e cumulativas sobre previsões elegíveis, incluindo acertos de controle. Cada ganho corresponde a um erro que passou no mesmo comparador. Os testes foram escolhidos depois de observar os erros. Os ganhos não são estimativas em dados inéditos e não devem ser somados entre testes independentes.
- Revisei pergunta, consultas e resultados de [75 casos](revisao.csv), 25 por conjunto. A amostra corresponde aos primeiros 25 `wrong_result` de cada conjunto ordenados pelo SHA-256 de `baseline-a-review|` seguido do ID. A revisão atribui um tema principal por caso e registra sobreposições nas notas. Serve para interpretar os padrões, sem extrapolar percentuais.
- O [inventário das 1.025 falhas](erros.csv) contém os IDs para cruzar com o [relatório local](../../runs/baseline/report.html). Os campos de diagnóstico podem se sobrepor. Uma célula vazia indica ausência de sinal ou teste inaplicável. O grupo principal segue a prioridade descrita no fim deste documento. Não há dados de pacientes nas linhas do inventário.

### Temas da revisão qualitativa

| Tema predominante nos 25 casos de cada conjunto | Spider | BIRD | EHRSQL |
|---|---:|---:|---:|
| Valores e códigos | 2 | 7 | 10 |
| Colunas e formato da resposta | 4 | 3 | 5 |
| Empates | 5 | 0 | 3 |
| Entidade contada ou agrupada | 3 | 4 | 2 |
| Tabela ou coluna escolhida | 4 | 1 | 2 |
| População incluída na consulta | 4 | 1 | 0 |
| Filtros e janelas temporais | 1 | 5 | 2 |
| Tipos, unidades e ordenação | 2 | 4 | 1 |

## 1. Valores armazenados e comparações de texto

No SQLite, testei `COLLATE NOCASE` em igualdades com literais entre aspas simples contendo letras ASCII, preservando consultas que já indicavam uma colação. A mudança atingiu 852 consultas executáveis. Nenhum acerto anterior se perdeu nesse teste.

| Conjunto | Consultas afetadas | Erros recuperados | EX após o teste | Diferença |
|---|---:|---:|---:|---:|
| Spider | 265 | 8 | 822/1.034 = 79,50% | +0,77 p.p. |
| BIRD | 279 | 9 | 229/500 = 45,80% | +1,80 p.p. |
| EHRSQL | 308 | 94 | 531/931 = 57,04% | +10,10 p.p. |

Em `bird-80`, o agente usou `'B'` onde o banco usa `'b'`. A contagem passou de 0 para 213. No EHRSQL, **66 dos 94** resultados recuperados eram vazios ou consistiam em um único nulo. Isso sugere conferir o filtro antes de concluir que o dado inexiste. Um resultado vazio também pode ser legítimo.

Para generalizar, a primeira experiência deveria resolver o termo da pergunta para a grafia real da coluna, com consulta local e limitada aos valores candidatos. Preservar os identificadores e verificar colisões entre grafias evita fundir categorias distintas. A comparação do SQLite tem cobertura limitada para letras fora do ASCII.

## 2. EHRSQL 2024

O maior ganho medido combina valores, formato da resposta e empates. Reavaliei as 920 previsões SQL em perguntas respondíveis. Mantive as 11 abstenções como erros no denominador de 931. Nenhum dos 437 acertos originais se perdeu na sequência.

| Teste cumulativo | Acertos | Ganho na etapa | EX |
|---|---:|---:|---:|
| Baseline A | 437 | — | 46,94% |
| Igualdade sem distinguir maiúsculas | 531 | +94 | 57,04% |
| Também restringir à primeira coluna e converter booleanos textuais para 0 ou 1 | 633 | +102 | 67,99% |
| Também incluir empates nas primeiras posições | 684 | +51 | 73,47% |

**O resultado de 73,47% é um diagnóstico ajustado ao conjunto de validação.** O acréscimo de 247 acertos equivale a 26,53 pontos percentuais nas respondíveis. As regras de saída e ranking deste teste dependem do protocolo da tarefa. O agente genérico precisa receber essas convenções do contexto de avaliação ou inferi-las da pergunta.

### Projeção e tipo de resposta

Todos os 930 gabaritos não vazios têm uma coluna. Das 483 divergências, 163 retornaram mais de uma coluna. Em 85, selecionar uma coluna com ajuda do gabarito bastaria para reproduzir a resposta. Esse último número mede uma possibilidade retrospectiva, pois o agente não conhece o gabarito. Em 15 dos 34 erros do grupo `unit_average`, a segunda coluna continha a medida correta e a primeira trazia informação adicional.

Isoladamente, manter apenas a primeira coluna recuperou 61 casos. Converter textos como `Yes` e `False` em indicadores nas saídas de uma coluna recuperou 27. Há interações com os filtros de texto. Em `ehrsql-776a4927e962a0f0d91d35e7`, por exemplo, o filtro do medicamento falha por grafia e a resposta também inclui dose e unidade além da via solicitada.

### Empates, tempo e significado das tabelas

Dos 167 gabaritos com `DENSE_RANK`, o baseline acertou 2, absteve-se em 2 e errou os 163 restantes com SQL contendo `LIMIT`. Uma pergunta pelas primeiras posições pode exigir mais de N linhas quando há empates. Após os ajustes anteriores, testei classificar pela primeira métrica decrescente em consultas com contagem e limite entre 2 e 10, preservando todas as linhas até a posição N. Em 163 consultas modificadas, os acertos passaram de 60 para 111. A simples reescrita pelo analisador SQL sem alterar a regra não mudou o resultado. O critério de seleção do teste usa a previsão, sem consultar a presença de `DENSE_RANK` no gabarito.

Ainda restam 247 perguntas respondíveis incorretas após a sequência. Entre os temas para nova investigação estão restringir a janela antes de escolher o primeiro evento, distinguir prescrição de administração e mapear categorias de eventos. O grupo `time_filter_within` teve 21 acertos em 126 no baseline. Esses sinais podem se sobrepor aos testes acima.

### Decisão de responder

O agente recusou corretamente 201 de 232 perguntas irrespondíveis (86,64%) e tentou responder 31. Também recusou 11 respondíveis. O RS(0) original é 54,86% e o RS(10) é −387,10. Para uso clínico, acompanhar separadamente tentativas indevidas, abstenções e acertos de SQL. Incentivar o agente a sempre produzir SQL amplia o risco de respostas sem suporte nos dados.

## 3. BIRD Mini-Dev

**204 das 239 divergências usam exatamente o mesmo conjunto de tabelas físicas que o gabarito.** A seleção de colunas, valores, filtros e unidade de contagem continua em aberto mesmo com as tabelas corretas. A comparação usa as tabelas lidas pelo SQLite durante a preparação de cada consulta, inclusive as acessadas por visões.

| Banco | Falhas / perguntas | Sinal observado |
|---|---:|---|
| thrombosis_prediction | 62/86 | 16 abstenções, códigos e definição da população |
| superhero | 36/50 | Zeros e hífens usados como marcadores de ausência |
| card_games | 36/69 | Grafia de categorias e atributos armazenados como texto |
| california_schools | 33/49 | Indicadores, filtros e denominadores |
| toxicology | 27/32 | Códigos compactos e contagem de relações |

Testei convenções **específicas dessas bases** nas consultas salvas. Em `superhero`, tratei altura e peso zero e nome completo igual a hífen como ausentes. Em `toxicology`, troquei termos por códigos de ligação e de classificação. Em `thrombosis_prediction`, experimentei o mapeamento de quatro rótulos de admissão para `+` ou `-`. Esse último é uma hipótese local, sem validação independente da regra de negócio.

Com a comparação de texto, o total passou de **220 para 265/500 (53%, +9 p.p.)**, sem perdas observadas. Foram 9 recuperações pelo ajuste de grafia e outras 36 com as convenções locais. Dos 45 casos, 25 vieram de `superhero`, 13 de `toxicology`, 1 de `thrombosis_prediction` e 6 de outros bancos. A concentração indica que é preciso testar em bancos novos antes de atribuir o ganho à capacidade de generalização.

- **Conhecimento externo.** Das 24 abstenções, 22 estão em `thrombosis_prediction` e `toxicology`. Todas essas 22 perguntas possuem `evidence` no arquivo original, omitida no baseline. Vale comparar com e sem essa informação no mesmo lote. Ainda não medimos quantas seriam recuperadas. A distribuição dos valores permite detectar um marcador suspeito, mas seu significado precisa de evidência ou metadados.
- **Unidade de contagem.** Em `bird-493`, contar as duas orientações da mesma ligação resultou em 4,05 em vez de 2,02. Em `bird-411`, contar exames em vez de pessoas, restringir a severidade a 1 e comparar o diagnóstico por igualdade deram 25% frente a 57,14%. Há múltiplas decisões incorretas na mesma consulta.
- **Execução e comparador.** Dos 17 erros SQL, 12 atingiram o limite de 30 segundos, 3 envolveram JSON malformado e 2 foram de sintaxe. No teste de tolerância numérica absoluta e relativa de 10⁻⁹, apenas `bird-0` passou a coincidir. Alterar a tolerância teria pouco impacto no conjunto observado.

## 4. Spider dev

Em 182 de 218 divergências, as tabelas físicas coincidem. Aqui a escolha de quais entidades entram no resultado importa especialmente. Há também casos em que melhorar a nota comprometeria a fidelidade à pergunta.

| Verificação | Efeito observado | Leitura |
|---|---|---|
| Trocar junções à esquerda por internas em 65 previsões | 24 ganhos e 1 perda, saldo de +23 (+2,22 p.p.) | Resolver se entidades sem correspondência devem aparecer |
| Referência com `LIMIT 1` e previsão com várias linhas incluindo a esperada | 22 casos no grupo principal | Investigar empates e se a pergunta pede uma ou todas as respostas |
| Remover conversões numéricas simples | 11 ganhos em `car_1`, sem perdas | O gabarito pode comparar números como texto |
| Remover `SELECT DISTINCT` | 2 ganhos e 36 perdas | Uma regra global elimina acertos |
| Remover `DISTINCT` de contagens | 4 ganhos e 35 perdas | Escolher a entidade a contar antes de agregar |

Em `spider-22`, a pergunta pede os shows por estádio. A consulta do modelo inclui os quatro estádios sem shows e lista nove, enquanto a referência lista cinco. Em `spider-879`, quatro séries empatam em primeiro lugar e o gabarito só aceita uma. Essas divergências mostram por que uma regra fixa de empates pode prejudicar outro conjunto.

Em `spider-125`, a potência é texto nas 406 linhas. A comparação textual do gabarito conta 281 carros acima de 150, enquanto a conversão numérica conta 49. Em `spider-169`, a referência devolve o texto `'null'` como máximo e a previsão devolve 43,1. Manter o protocolo do benchmark e registrar separadamente os casos contestáveis permite avaliar a qualidade real da resposta.

## 5. Ordem recomendada para os experimentos

1. **Validar valores usados em filtros.** Manter esquema completo, modelo e comparador fixos. Medir primeiro a resolução de grafia, depois adicionar códigos e marcadores de ausência sustentados por metadados. Registrar acertos ganhos e perdidos por banco.
2. **Definir a resposta antes de gerar SQL.** Identificar a entidade, unidade de contagem, colunas solicitadas, tipo da resposta e política de empates. Separar as convenções do avaliador do núcleo genérico. É a maior oportunidade observada no EHRSQL depois da grafia.
3. **Isolar conhecimento externo no BIRD.** Executar uma comparação pareada com e sem `evidence`. Usar essa diferença para decidir quanto investir na descoberta de regras de negócio. Manter o resultado sem pistas como referência.
4. **Revisar cardinalidade, população, tempo e abstenção.** Verificar duplicação de entidades nas junções, grupos sem eventos e ordem dos filtros temporais. Medir RS e tentativas indevidas junto com EX no EHRSQL.

A seleção dinâmica de tabelas continua relevante para contextos grandes e custo. As altas taxas de coincidência de tabelas no Spider e BIRD reduzem sua prioridade como primeira intervenção de acurácia. No EHRSQL, 289 dos 437 acertos dispensaram ao menos uma tabela do gabarito. Caminhos equivalentes de junção tornam essa diferença um indicador fraco de erro quando usada sozinha. Reservar bases ou partições ainda não inspecionadas para verificar a generalização das escolhas feitas aqui.

## Apêndice · Classificação para auditoria

Cada falha aparece uma vez na tabela. Primeiro entram a decisão de responder e a execução. Depois vêm a mudança de grafia, os demais testes específicos de cada conjunto, a compatibilidade das colunas com a referência e os sinais de formato. Por último vêm as diferenças observáveis de linhas, colunas e tabelas. Assim, um resultado vazio recuperado ao corrigir grafia conta apenas em grafia. Os sinais restantes são sintomas, sem atribuição automática de causa.

| Grupo principal | Spider | BIRD | EHRSQL |
|---|---:|---:|---:|
| Tentativa em pergunta irrespondível | 0 | 0 | 31 |
| Abstenção indevida | 2 | 24 | 11 |
| Tempo excedido | 0 | 12 | 0 |
| Outras falhas SQL | 0 | 5 | 0 |
| Grafia de valores | 8 | 9 | 94 |
| Saída e interação com grafia | 0 | 0 | 102 |
| Empates após ajustes de saída e grafia | 0 | 0 | 51 |
| Códigos e ausências após ajuste de grafia | 0 | 36 | 0 |
| População da junção | 24 | 0 | 0 |
| Conversão numérica | 11 | 0 | 0 |
| Uma linha esperada entre várias retornadas | 22 | 0 | 0 |
| Subconjunto ou reordenação de colunas compatível | 9 | 5 | 25 |
| Outras diferenças de formato, ordem, repetição ou precisão | 9 | 2 | 1 |
| Resultado vazio ou nulo | 18 | 48 | 78 |
| Número de colunas divergente | 21 | 3 | 37 |
| Tabelas diferentes | 21 | 23 | 62 |
| Outros resultados divergentes | 75 | 113 | 33 |
| **Total** | **220** | **280** | **525** |
