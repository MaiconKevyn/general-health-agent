# Quando o SQL devolve uma resposta plausível, mas consulta o evento errado

Revisão técnica de D.1 em 19 de dezembro de 2026. Usamos a validação do EHRSQL 2024 em MIMIC-IV e os testes do EHRSQL v1.5.0 em eICU e MIMIC-III. Reutilizamos as gerações congeladas, com custo incremental de API de US$ 0. [Protocolo e reprodução](../experiments/2026-12-19-semantic/README.md) · [Anotações por caso](../experiments/2026-12-19-semantic/review.tsv) · [Artigo, Tabela VIII](../paper/main.tex)

**O problema mais frequente entre as negativas incorretas foi a escolha da fonte do evento.** Por exemplo, uma prescrição pode existir sem registro de administração. Procurar na tabela de prescrições responde a uma pergunta diferente. Em outros casos, duas consultas deram a mesma resposta no banco original e respostas opostas ao deslocar as datas. A igualdade de resultados em um banco é evidência limitada de que o SQL expressa a intenção da pergunta.

## O que conta como falso negativo

Identificamos perguntas booleanas pelo predicado externo do SQL de referência e pela saída escalar 0 ou 1. Só contamos como falso negativo (FN) a previsão numérica 0 quando a referência devolveu 1. O falso positivo (FP) tem a direção oposta. Um resultado vazio, um valor nulo, uma contagem sem predicado ou uma recusa exige interpretação própria. As taxas abaixo usam como denominador referências da polaridade indicada **com previsão binária**.

| Esquema | Referências booleanas | Sem previsão binária | FN / positivas | FP / negativas | Acertos booleanos com contraexemplo |
|---|---:|---:|---:|---:|---:|
| MIMIC-IV | 124 | 6 | 5/97 (5,15%) | 6/21 | 1/107 |
| eICU | 147 | 14 | 18/124 (14,52%) | 2/9 | 3/113 |
| MIMIC-III | 146 | 7 | 9/128 (7,03%) | 0/11 | 2/130 |
| Total descritivo | 417 | 27 | **32/349 (9,17%)** | **8/41** | **6/350** |

Das 417 referências, 367 eram positivas e 50 negativas. Houve 317 verdadeiros positivos e 33 verdadeiros negativos. As 27 saídas fora da matriz incluem 20 recusas, cinco erros de execução e dois resultados nulos. Entre elas havia 18 referências positivas. A restrição a perguntas explícitas de existência (`COUNT(*) > 0`) preserva 31 dos 32 FN, sobre 325 positivas com previsão binária. O denominador de negativos é pequeno, especialmente por esquema. As perguntas compartilham moldes e não constituem pacientes independentes. Estas taxas descrevem concordância com SQL de referência, sem interpretação diagnóstica.

## Por que o agente disse “não”

Cada divergência de polaridade recebeu uma categoria principal após leitura da pergunta e dos dois SQLs. Uma mesma consulta pode ter erros adicionais. Os rótulos são hipóteses técnicas de um assistente de IA, sem adjudicação clínica independente.

| Divergência principal nos FN | MIMIC-IV | eICU | MIMIC-III | Total | Exemplo de distinção |
|---|---:|---:|---:|---:|---|
| Fonte do evento | 2 | 7 | 4 | 13 | Saída registrada em tabela própria ou em observações gerais |
| Valor ou filtro | 2 | 7 | 1 | 10 | Espaço no lugar de hífen, título parcial exigido como valor exato |
| Tempo | 1 | 3 | 4 | 8 | Seis períodos civis versus móveis e dois limites de intervalo |
| Ordem | 0 | 1 | 0 | 1 | Seleção do evento na sequência |
| Total | 5 | 18 | 9 | 32 | |

Fonte e valor respondem juntos por 23/32 FN. No eICU esses grupos empatam. Corrigir apenas maiúsculas e minúsculas não resolve nem a escolha da tabela nem a exigência de um rótulo incompatível. Nos oito FP, quatro discrepâncias principais eram de calendário, três de episódio de internação e uma de agregação. Consulte a [distribuição por mecanismo](../experiments/2026-12-19-semantic/mechanisms.csv).

## Quanto o tempo explica

**Teste dirigido após a leitura.** Em 13 divergências booleanas selecionadas, alteramos somente o critério temporal na previsão com apoio da referência. Nove FN e quatro FP voltaram a coincidir. O nono FN (`e621`) tinha como discrepância principal a fonte. Mesmo após o ajuste, a previsão consultava cobranças em vez de exames. Esse caso mostra por que não somamos 13 acertos à EX. Em `v442`, a única perda de MIMIC-IV frente a C.3r, corrigir a grafia permitiu localizar um evento no intervalo errado. Trocar os últimos doze meses pelo ano civil anterior recuperou a resposta de referência.

**Amostra separada.** Inspecionamos 12 erros não booleanos com marca temporal por esquema. Dos 36, cinco tinham como problema principal a âncora do intervalo e quatro o calendário. Os demais envolviam projeção (8), fonte (7), valor (5), precisão numérica (4), agregação (2) ou internação (1). As quatro durações de `e46`, `e48`, `e135` e `m414` diferiam em até 0,000001 na unidade retornada. Uma tolerância numérica elimina a diferença observada nesses casos, mas as consultas ainda podem divergir em outros dados. A amostra balanceada por esquema não estima a prevalência global.

## Quando o acerto depende dos dados

Criamos duas cópias temporárias independentes por esquema e subtraímos 30 ou 365 dias de todos os campos TIMESTAMP, preservando horário, valores ausentes e intervalos. Mantivemos relógio, pergunta e consultas fixos. Assim um evento pode cruzar o limite de um mês sem mudar a ordem dos eventos. Foram 772 comparações pareadas válidas, duas por pergunta. Cada pergunta entra uma única vez na contagem de contraexemplos.

| Caso | O que ocorreu em pelo menos uma cópia | Interpretação |
|---|---|---|
| `v446` | Referência 1, previsão 0 | Ambas retornavam 0 originalmente. Origem da admissão e janela diferiam. |
| `e567`, `e583`, `m545` | Referência 0, previsão 1 | Limites de tempo diferentes passaram a incluir eventos distintos. |
| `m557` | Referência 0, previsão 1 | Tipo e origem da admissão foram usados como indicadores diferentes. |
| `e100` | Referência NULL, previsão 0 | Uma comparação sem a medida necessária ficou indefinida. A verificação de existência devolveu “não”. |
| `v391`, `v394`, `e472`, `m437`, `m523` | Nenhuma linha na referência, uma linha nula na previsão | Escolher a primeira linha ordenada e calcular um extremo diferem quando o conjunto está vazio. |

Em **6/350 acertos booleanos** houve divergência, cinco com inversão e uma com ausência de informação. Nos 36 acertos temporais não booleanos amostrados, cinco divergiram somente por vazio versus nulo. O impacto para quem recebe a resposta depende de como a aplicação trata ausência. Um contraexemplo demonstra comportamento diferente entre consultas nas cópias sintéticas. A intenção pode continuar ambígua. Passar nos dois testes também não prova equivalência.

Revisamos ainda [15 ganhos selecionados](../experiments/2026-12-19-semantic/gains.tsv), cinco por esquema. Sete pareceram compatíveis, cinco apresentaram diferenças residuais e três ficaram incertos. Por exemplo, `m507` usa a última internação na UTI mesmo que já tenha terminado. No desenvolvimento o contraste é C.3r versus D.1. Nos externos a seleção usa a análise de sensibilidade à caixa. **O empate original de C.3 e D.1 em ambos os esquemas externos permanece.**

## Cobertura e limites

| Esquema | Acertos / respondíveis | Recusas indevidas | Tentativas em irrespondíveis | Divergências estáveis com referência informativa | Sem linhas | Só nulos |
|---|---:|---:|---:|---:|---:|---:|
| MIMIC-IV | 722/931 | 9 | 30 | 198 | 15 | 25 |
| eICU | 709/1.204 | 68 | 149 | 398 | 31 | 43 |
| MIMIC-III | 738/1.198 | 13 | 136 | 397 | 60 | 57 |

Dos 4.741 itens originais, 1.408 eram irrespondíveis. As 315 tentativas nesse grupo incluem três falhas SQL. Reexecutamos as 3.333 referências disponíveis. Nas respondíveis houve 90 recusas, 75 erros de SQL e 3.168 previsões inicialmente executáveis. Quatro destas falharam na repetição (`v872`, `e1153`, `e1154`, `m973`). Todas eram divergências originais. Os outros 3.164 itens mantiveram o desfecho, com 2.169 acertos e 995 divergências. Em 993 divergências a referência tinha informação, em 106 a previsão retornou zero linhas e em 125 retornou apenas nulos. Não somamos esses sinais aos FN.

Em 22 acertos de MIMIC-IV as linhas brutas diferiram, mas coincidiam após a normalização do avaliador, que arredonda números para três casas. A rechecagem mostrou uma linha de cada lado nos 22 casos. A limitação do avaliador às primeiras 100 linhas não explica esses acertos. Eles foram mantidos separados dos contraexemplos.

## Prioridade para o artigo

O [protocolo de revisão cega CR-1](../experiments/2026-12-20-clinical-review/protocol.md) operacionaliza a etapa de 66 casos. Os acertos estáveis adicionais sugeridos abaixo ficam para uma amostra futura separada. A revisão humana permanece pendente.

Preservar D.1 congelado. A próxima verificação de maior valor é uma segunda leitura independente por alguém com experiência clínica e SQL. Apresentar pergunta e consultas em ordem aleatória, ocultar a variante e o escore, permitir “ambas plausíveis”, “nenhuma” e “indeterminado”, medir concordância antes de deliberar. Começar pelos 40 erros de polaridade, pelos 11 contraexemplos e pelos 15 ganhos. Incluir respostas estáveis sem contraexemplo para avaliar o viés de seleção. Em estudos futuros, testar separadamente a seleção da fonte do evento, a definição do intervalo e a distinção entre dado ausente e negativa em perguntas ainda não inspecionadas.
