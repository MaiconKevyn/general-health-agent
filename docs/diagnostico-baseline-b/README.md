# Diagnóstico do Baseline B

**O maior ganho observado está em definir a saída solicitada antes de gerar SQL.** No EHRSQL, 185 consultas divergentes devolveram várias colunas. Em 97 delas, uma das colunas já continha a resposta esperada. No BIRD, a prioridade é interpretar códigos e marcadores de ausência. No Spider, as maiores fontes de divergência são a população considerada, a interpretação de empates e as convenções dos gabaritos.

[Resultados A × B](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/resultado-baseline-b.md) · [Inventário de 946 falhas](erros.csv) · [36 casos revisados](revisao.csv) · [Consultas no relatório local](../../runs/baseline-b/report.html)

## 1. O que permaneceu e o que piorou

| Conjunto | Falhas em A | Recuperadas por B | Persistentes | Regressões | Falhas em B |
|---|---:|---:|---:|---:|---:|
| Spider dev | 220 | 25 | 195 | 35 | 230 |
| BIRD Mini-Dev | 280 | 50 | 230 | 34 | 264 |
| EHRSQL 2024 valid | 525 | 127 | 398 | 54 | 452 |
| **Total** | **1.025** | **202** | **823** | **123** | **946** |

Uma falha é persistente quando a pergunta foi incorreta nas duas versões, mesmo que o SQL ou a causa tenham mudado. Uma regressão é um acerto de A que B perdeu. Entre as 123 regressões, 44 ocorreram sem candidatos, com a mesma mensagem de entrada do baseline anterior. A variação entre gerações impede atribuir todas as mudanças ao recuperador de valores.

| Falha observada | Spider | BIRD | EHRSQL | Total |
|---|---:|---:|---:|---:|
| SQL executado com resultado divergente | 228 | 219 | 414 | 861 |
| Falha de execução | 0 | 21 | 0 | 21 |
| Recusa em pergunta respondível | 2 | 24 | 6 | 32 |
| Tentativa em pergunta irrespondível | 0 | 0 | 32 | 32 |

**91,0% das falhas produziram SQL executável com resultado divergente.** A auditoria conferiu os hashes das previsões A e B, os arquivos de dados, os módulos de busca e o avaliador. Reexecutei os 861 pares de consultas divergentes em leitura. Todos continuaram divergentes. Não houve nova geração pelo modelo.

Os testes abaixo alteram localmente uma consulta, o formato do resultado ou, quando indicado, a interpretação da referência. Foram considerados acertos de controle nas intervenções de aplicação geral. Cada resultado representa a execução de uma hipótese sobre as previsões congeladas. São dados de desenvolvimento e validação já inspecionados. As diferenças não são previsões de ganho em bases inéditas, e experiências independentes podem atingir a mesma pergunta.

## 2. EHRSQL 2024 · Colunas, grafia e empates

A versão B acertou **511 de 931 perguntas respondíveis (54,89%)**. A sequência abaixo reavalia as 925 previsões SQL respondíveis, mantendo as seis recusas como erros. A escolha das colunas nos testes usa a estrutura da previsão. As convenções foram definidas após examinar a tarefa.

| Teste cumulativo sobre B | Ganhos líquidos na etapa | Acertos | EX |
|---|---:|---:|---:|
| Original | — | 511 | 54,89% |
| Comparar igualdades de texto sem distinguir maiúsculas | +38 | 549 | 58,97% |
| Manter a primeira coluna e converter booleanos textuais para 0 ou 1 | +96 | 645 | 69,28% |
| Preferir a única expressão com SUM, AVG, MIN ou MAX quando houver várias colunas | +27 | 672 | 72,18% |
| Incluir empates nos rankings de frequência | +50 | 722 | 77,55% |

A sequência recuperou **211 respostas (+22,66 p.p.)** e preservou os 511 acertos originais. Ela depende do formato de saída do EHRSQL. Aplicar a regra de uma coluna em outros datasets descartaria campos pedidos pelo usuário. O objetivo de um agente genérico é identificar a entidade pedida, a medida e as colunas de saída, distinguindo-as das colunas usadas para agrupar ou ordenar.

### Quanto vem do formato

- Testadas isoladamente, a primeira coluna recuperou 63 respostas e a conversão de booleanos recuperou 25. As regras de projeção, conversão e preferência pela agregação, juntas e sem mexer na grafia nem no ranking, recuperaram **115**. O resultado seria 626/931 (67,24%). O ganho de 123 na tabela cumulativa inclui interações com grafia.
- Em 97 dos 185 erros com várias colunas, havia uma projeção exata. A resposta estava na primeira coluna em 60 casos e na segunda em 37. Esse teste de compatibilidade requer o gabarito. Manter a primeira coluna recuperou também três outras divergências, pois o comparador do EHRSQL faz seu próprio pós-processamento.
- Entre 35 perguntas do tipo `unit_average`, B acertou uma. A regra de agregação e formato levou a 25, e o ajuste de grafia levou a 28. O agente frequentemente inclui o dia, mês ou ano usado no agrupamento, além da medida esperada.

### Onde a busca de valores falha

Ajustar apenas a igualdade de `long_title` com `COLLATE NOCASE` recuperou **35 dos 38** casos sensíveis à grafia. Os outros 14 casos já corretos atingidos por esse teste permaneceram corretos. Os dicionários de diagnósticos e procedimentos têm respectivamente 106.308 e 85.254 títulos distintos. O [perfilador](../../healthbench/linking/profiler.py) aceita no máximo 4.096 valores por coluna e 96 caracteres por valor. Ambos os dicionários excedem os dois limites.

Das 38 perguntas recuperadas pela mudança de grafia, 33 não receberam candidato algum e cinco receberam candidatos insuficientes. Para o próximo teste, faz sentido buscar sob demanda no dicionário local, confirmar a grafia armazenada e verificar colisões. Enviar o dicionário inteiro ao modelo é desnecessário. Comparar tudo sem distinguir caixa também pode unir códigos distintos.

### Rankings e tempo

Das 167 referências que usam `DENSE_RANK`, B acertou três. As outras 164 previsões continham `LIMIT`, e 131 delas também retornaram várias colunas. Em `ehrsql-be30cf…`, por exemplo, o pedido é pelas cinco posições mais frequentes. Limitar o resultado a cinco linhas perde categorias empatadas.

Na etapa de ranking, a intervenção selecionou 167 previsões com contagem, ordenação decrescente e limite de 2 a 10. Substituí o limite por classificação densa pela primeira métrica, incluindo todas as posições até N. O critério usa o SQL previsto. Reescrever a sintaxe sem modificar o ranking não alterou nenhum desses resultados. No grupo definido pelas referências com `DENSE_RANK`, os acertos passaram de 3 para 60 após os ajustes de saída e grafia e para 110 após o tratamento de empates. Ainda restaram 57 erros nesse grupo.

Nas 126 perguntas com `time_filter_within`, os acertos passaram de 24 para 77 após a sequência. Esses grupos se sobrepõem. A revisão identificou diferenças entre última admissão e última admissão encerrada, tempo desde a entrada ou a saída e primeiro evento dentro da janela ou em todo o histórico.

### Confiabilidade

B recusou corretamente 200 de 232 perguntas irrespondíveis e tentou responder 32, das quais sete eram recusas corretas em A. Há solicitações de recomendações de dose, restrições por gênero, previsões futuras e gráficos. A ausência de evidência para recomendações clínicas merece um controle próprio. Entre as respondíveis, houve seis recusas indevidas. O RS(0) de B foi 61,13% e o RS(10) foi −322,36. A simulação de EX acima mantém as decisões de responder congeladas.

## 3. BIRD Mini-Dev · Significado dos valores e execução

B acertou **236 de 500 (47,20%)**. Das 219 divergências de resultado, 182 leram exatamente o mesmo conjunto de tabelas físicas da referência. Saber em qual tabela buscar ainda deixa em aberto o significado dos códigos, as unidades, a população e o denominador.

| Teste dirigido | Escopo | Acertos recuperados | Incremento no conjunto |
|---|---|---:|---:|
| Tratar marcadores de ausência como nulos | 50 casos de `superhero` | 24 | +4,80 p.p. |
| Comparar `element` sem distinguir caixa | 12 previsões em `toxicology` | 8 | +1,60 p.p. |
| Reescrever as subconsultas correlacionadas que excederam o tempo | 13 timeouts | 9 | +1,80 p.p. |

Os três testes atingiram perguntas distintas. Juntos dariam **277/500 (55,40%, +8,20 p.p.)** neste lote. Os dois primeiros preservaram os acertos anteriores que atingiram. A reescrita foi aplicada apenas aos timeouts. Uma política de repetição teria custo de latência e precisa ser avaliada fora desses casos.

- Em `superhero`, o teste usa uma visão temporária na própria consulta com `NULLIF` em altura e peso iguais a zero e nome completo igual a hífen. Das 37 falhas nesse banco, 24 passaram. Interpretar zero como ausência é uma hipótese específica desses campos. A escolha requer documentação ou validação do domínio.
- Em `thrombosis_prediction`, houve **59 falhas em 86 perguntas**. Os casos revisados incluem valor negativo registrado por diferentes códigos, internação representada por sinais e classificação de trombose por níveis. Em `bird-411`, identificar o texto `SLE` não resolveu o erro de contar exames em vez de pacientes. Em `bird-432`, o agente testou se admissão estava preenchida, mas a referência exige um código com prefixo positivo.
- Das 24 recusas indevidas, 14 ocorreram em `thrombosis_prediction` e oito em `toxicology`. Todas as 24 têm `evidence` no arquivo original. As pistas ficaram de fora de A e B. Disponibilidade de pista não garante recuperação. Rodar com e sem ela, separadamente, estimaria o valor desse conhecimento.
- Nas 21 falhas de execução houve 13 interrupções após 30 segundos, quatro erros de JSON, duas referências de coluna inválidas e duas falhas de sintaxe. As 13 consultas interrompidas tinham `EXISTS` correlacionado. Trocar a verificação positiva por `IN (SELECT ...)` preservando os filtros internos permitiu executar todas em menos de um segundo por consulta neste teste local. Nove passaram e quatro ainda divergiram. Um plano de execução caro pode ser detectado antes do timeout. Não se deve generalizar a reescrita a `NOT IN` com nulos.

## 4. Spider · Ambiguidade e qualidade da referência

B acertou **804 de 1.034 (77,76%)**. As tabelas físicas coincidiram em 194 das 228 divergências. Os testes a seguir são independentes.

| Alteração da previsão | Ganhos | Perdas | Interpretação |
|---|---:|---:|---|
| Trocar LEFT JOIN por JOIN em 67 previsões | 25 | 1 | Decidir quando preservar entidades sem ocorrências |
| Remover conversões numéricas simples | 13 | 0 | Em alguns casos a referência trata números como texto |
| Remover DISTINCT das contagens | 5 | 35 | Preservar a entidade de contagem |
| Remover SELECT DISTINCT | 2 | 35 | A multiplicidade pode fazer parte da resposta |
| Acrescentar LIMIT 1 em máximos, mínimos ou rankings sem limite | 4 | 11 | Empates exigem interpretação caso a caso |

A intervenção nas junções daria saldo de +24, ou **828/1.034 (80,08%, +2,32 p.p.)**. Em `spider-22`, o agente mantém estádios sem shows e a referência os exclui. Em `spider-924`, a mesma intervenção remove um acerto. Em outros 23 casos, a referência com `LIMIT 1` devolveu uma única linha que fazia parte de uma resposta mais ampla de B.

**Verificação da referência.** Em 19 das 35 regressões do Spider, remover espaços nos campos de cidade e aeroporto usados pela referência de `flight_2` foi suficiente para coincidir com B. Numa segunda verificação, ignorar a caixa em igualdades textuais da referência fez outras sete previsões coincidirem, quatro em `world_1` e três em `student_transcripts_tracking`. Em `spider-754`, por exemplo, a referência devolve zero países e B devolve 48. São sinais de possível problema de gabarito, sem reclassificação de nenhum caso. Em `spider-125`, remover a conversão numérica daria o resultado esperado pelo avaliador, com o risco de ordenar potências como texto.

## 5. O que priorizar antes de C

1. **Definir a forma da resposta e a entidade da contagem.** Testar primeiro as colunas a devolver, booleanos e unidade de agregação, mantendo a busca de B fixa. Depois testar separadamente a política de empates. É a maior oportunidade medida no domínio de saúde.
2. **Recuperar termos de dicionários grandes sob demanda.** Medir a cobertura dos títulos de alta cardinalidade, colisões e regressões. Manter o acesso limitado a campos autorizados.
3. **Separar regras externas de inferências sobre os dados.** Comparar o BIRD com e sem pistas, documentando origem, significado de códigos e valores ausentes. A melhoria em `superhero` se concentra em um único banco.
4. **Medir confiabilidade e custo em paralelo.** Acompanhar tentativas sem resposta, novas perdas e timeouts separadamente da EX. Reservar bancos ou partições inéditos para conferir a transferência dos ganhos.

## Apêndice · Como auditar a classificação

O [CSV](erros.csv) tem uma linha por falha, marcada como persistente ou regressão. Os testes podem se sobrepor. Para não somar a mesma pergunta duas vezes, a tabela usa uma classificação principal. Depois de recusas e falhas de execução, entram os testes de espaços, grafia, ajustes cumulativos de EHRSQL, regras locais do BIRD e intervenções no Spider. Em seguida vêm os sinais de projeção, formato, ranking, vazio, largura e tabelas. A verificação de caixa da referência refinou sete casos residuais. Nos campos de teste, verdadeiro significa que o comparador aceitou a variação e vazio indica teste sem aplicação ou sinal ausente.

| Grupo principal | Spider | BIRD | EHRSQL |
|---|---:|---:|---:|
| Tentativa indevida | 0 | 0 | 32 |
| Recusa indevida | 2 | 24 | 6 |
| Tempo excedido | 0 | 13 | 0 |
| Outra falha de execução | 0 | 8 | 0 |
| Espaços no gabarito | 19 | 0 | 0 |
| Grafia da referência | 7 | 0 | 0 |
| Grafia do filtro | 4 | 8 | 38 |
| Projeção, booleano e interações | 0 | 0 | 96 |
| Medida agregada | 0 | 0 | 27 |
| Empates após projeção | 0 | 0 | 50 |
| Código do evento | 0 | 0 | 3 |
| Marcadores de ausência | 0 | 24 | 0 |
| População da junção | 25 | 0 | 0 |
| Conversão numérica | 13 | 0 | 0 |
| Outra projeção compatível | 6 | 4 | 10 |
| Ordem, duplicação, texto ou precisão | 7 | 5 | 2 |
| Uma linha entre várias | 23 | 0 | 2 |
| Demais rankings | 0 | 0 | 54 |
| Vazio ou nulo | 17 | 36 | 35 |
| Largura divergente | 19 | 3 | 4 |
| Tabelas diferentes | 20 | 19 | 63 |
| Outros resultados | 68 | 120 | 30 |
| **Total** | **230** | **264** | **452** |

Em 218 casos, os testes não indicaram um grupo mais específico. Tabelas diferentes, largura divergente e resposta vazia também são sintomas que exigem interpretação. Por exemplo, no EHRSQL as tabelas diferem em 252 de 414 divergências e também em 342 de 511 acertos. Caminhos distintos de junção podem produzir a mesma resposta.

A [revisão qualitativa](revisao.csv) selecionou 12 casos por conjunto entre os 225 inicialmente residuais, antes da verificação adicional de grafia nas referências. A seleção usou os primeiros IDs ordenados pelo SHA-256 de `b-residual|` seguido do ID. Registrei um tema e uma observação por caso. A amostra ajudou a identificar diferenças de escala, data e hora, regras para códigos, contagem de pessoas e interpretações concorrentes. Não extrapolei a frequência observada para os demais casos.

As previsões de B verificadas têm SHA-256 agregado `58a408ea0ab2bfd66e8a40c81232a8e2229bacc38c2e922fe67bdce1d7eb851c`. O inventário não contém linhas clínicas. Os IDs permitem localizar as consultas originais no relatório interativo local.
