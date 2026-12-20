# Quanto varia o D.1 quando repetimos a geração?

[Protocolo e reprodução](../experiments/2026-12-20-variability/README.md) · [Resultados por rodada](../experiments/2026-12-20-variability/metrics.csv) · [Tabela X](../paper/main.tex)

Repetimos a geração duas vezes em cada uma das 4.741 perguntas clínicas. Com a rodada original, são **14.223 respostas com IDs de provedor distintos**. O desvio padrão da acurácia de execução (EX) de D.1 ficou entre 0,39 e 0,68 ponto percentual. Ainda assim, **467 das 3.333 respondíveis (14,01%)** passaram de acerto para erro ou de erro para acerto em pelo menos uma rodada.

## Como isolamos a variação

A rodada original (R1) usa C.3r do EHRSQL 2024 valid e C.3 dos testes externos do EHRSQL v1.5.0. A geração de desenvolvimento anterior a C.3r motivou o desenho de D.1 e ficou fora da série. R2 e R3 são novas coletas simultâneas em ordens distintas. Os três conjuntos mantêm as mesmas perguntas, bancos, relógios, instruções, recuperação, modelo e validação local. Os resultados históricos permaneceram congelados.

A cada geração, pontuamos o SQL antes (C.3) e depois (D.1) de validar a grafia de literais. Cada rodada continua avaliando uma única resposta por pergunta. Não há votação ou escolha da melhor consulta. O teste [contrafactual anterior](robustez-semantica.md) mantinha o SQL e modificava os dados. Aqui os dados ficaram fixos e repetimos a geração.

## 1. Resultado agregado e variação individual

| Esquema | R1 | R2 | R3 | Média | DP (p.p.) | Amplitude (p.p.) | Acerto variável |
|---|---:|---:|---:|---:|---:|---:|---:|
| MIMIC-IV | 77,55% | 76,58% | 77,23% | 77,12% | 0,49 | 0,97 | 116/931 |
| eICU | 58,89% | 59,30% | 57,97% | 58,72% | 0,68 | 1,33 | 176/1.204 |
| MIMIC-III | 61,60% | 62,19% | 61,44% | 61,74% | 0,39 | 0,75 | 175/1.198 |

O denominador inclui todas as respondíveis, inclusive recusas indevidas e erros de execução. A amplitude é a diferença entre a maior e a menor EX. O desvio padrão é amostral, com divisor dois. Calculamos os dois antes do arredondamento. Os totais conjuntos contam perguntas para descrever a frequência de mudança e não substituem a comparação separada por esquema.

| Esquema · critério | 0/3 | 1/3 | 2/3 | 3/3 | Variáveis | Proporção |
|---|---:|---:|---:|---:|---:|---:|
| MIMIC-IV · EX | 157 | 52 | 64 | 658 | 116 | 12,46% |
| MIMIC-IV · Recusa | 24 | 5 | 10 | 193 | 15 | 6,47% |
| eICU · EX | 414 | 73 | 103 | 614 | 176 | 14,62% |
| eICU · Recusa | 105 | 42 | 42 | 399 | 84 | 14,29% |
| MIMIC-III · EX | 376 | 72 | 103 | 647 | 175 | 14,61% |
| MIMIC-III · Recusa | 96 | 36 | 40 | 416 | 76 | 12,93% |

Nas linhas EX, um sucesso significa que o resultado coincidiu com a referência. Nas linhas de recusa, significa que o agente se absteve em uma pergunta irrespondível. Os grupos de um e dois sucessos formam a coluna de perguntas variáveis. Um item com zero sucessos pode ter produzido três erros diferentes.

Em 3.192 respondíveis, a forma efetivamente avaliada de D.1 mudou, contando também transições entre SQL e abstenção. Mudança textual por si só não demonstra alteração semântica. Entre as 467 perguntas com acerto variável, 384 tiveram execução bem-sucedida nas três rodadas, 53 registraram erro SQL e 30 tiveram recusa indevida em pelo menos uma geração. Nesta coleta os dois últimos grupos não se sobrepuseram. Uma falha de execução pode depender do SQL gerado ou da carga do computador.

## 2. A comparação pareada entre C.3 e D.1

Cada célula de rodada informa quantas perguntas D.1 recuperou e quantas perdeu em relação à geração bruta correspondente. O intervalo reamostra as famílias mantendo o pareamento entre versões e entre gerações.

| Esquema · avaliação | R1 | R2 | R3 | Ganho médio (p.p.) | Intervalo de 95% (p.p.) |
|---|---:|---:|---:|---:|---:|
| MIMIC-IV · principal | +55 / −1 | +54 / −2 | +56 / −3 | 5,69 | 3,30 a 8,26 |
| eICU · principal | +0 / −0 | +0 / −0 | +0 / −0 | 0,00 | 0,00 a 0,00 |
| eICU · caixa preservada | +33 / −0 | +42 / −1 | +36 / −0 | 3,05 | 1,81 a 4,48 |
| MIMIC-III · principal | +0 / −0 | +0 / −0 | +0 / −0 | 0,00 | 0,00 a 0,00 |
| MIMIC-III · caixa preservada | +74 / −0 | +71 / −0 | +73 / −0 | 6,07 | 3,93 a 8,70 |

Em MIMIC-IV, C.3 obteve 71,43% em média e D.1 chegou a 77,12%. O ganho ficou entre 5,59 e 5,80 p.p. (DP de 0,11 p.p.). A validação recuperou 77 perguntas distintas em alguma rodada. Destas, 29 melhoraram em todas, 30 em duas e 18 em uma. As seis perdas somadas nas três rodadas foram divergências de resultado após execução bem-sucedida.

Nos avaliadores externos principais, a normalização de caixa neutralizou as edições. C.3 e D.1 tiveram os mesmos resultados nas três rodadas. Ao preservar caixa, o ganho continuou positivo em todas. Houve uma perda no eICU em R2. A consulta validada executou, mas deixou de corresponder ao resultado de referência. Em ambos os esquemas, a média de D.1 permaneceu igual nos dois modos. A mudança no contraste vem do desempenho de C.3.

A análise alternativa preserva caixa ASCII nos locais conferidos pelo validador. Mantém a referência fixa e restaura o avaliador original se a reversão dos literais falhar. Os ganhos desse recorte não devem ser atribuídos ao avaliador publicado. Em quatro casos entre as 14.223 gerações, a validação local preservou o SQL após uma falha de processamento (três no eICU em R1 e um no MIMIC-IV em R2). As reavaliações com preservação parcial de caixa usaram o processamento padrão nos casos registrados em `case_fallback`. O controle simples NOCASE foi avaliado no estudo anterior e ficou fora das duas novas coletas.

## 3. O que acontece se considerarmos apenas as duas coletas novas?

| Esquema · critério | Melhoraram | Pioraram | Mudaram | Proporção | Com falha SQL | Mesmo SQL efetivo |
|---|---:|---:|---:|---:|---:|---:|
| MIMIC-IV · EX | 44 | 38 | 82 | 8,81% | 8 | 0 |
| MIMIC-IV · Recusa | 4 | 10 | 14 | 6,03% | 0 | 0 |
| eICU · EX | 49 | 65 | 114 | 9,47% | 10 | 0 |
| eICU · Recusa | 28 | 30 | 58 | 9,86% | 1 | 0 |
| MIMIC-III · EX | 53 | 62 | 115 | 9,60% | 12 | 0 |
| MIMIC-III · Recusa | 30 | 20 | 50 | 8,50% | 0 | 0 |

De R2 para R3, 311 respondíveis mudaram de acerto para erro ou vice-versa. Em 30 dessas trocas houve erro SQL e em todas as 311 mudou o SQL efetivo ou a decisão de se abster. Essa comparação reduz a dependência da rodada já conhecida. A soma das transições nos três pares possíveis contaria cada pergunta variável duas vezes.

## 4. Abstenção, cobertura e falhas

| Rodada | Acertos EX | Recusas indevidas | Recusas corretas | Tentativas executadas em irrespondíveis | Falhas SQL | Cobertura | RS(10) |
|---|---:|---:|---:|---:|---:|---:|---:|
| MIMIC-IV · R1 | 722 | 9 | 202 | 30 | 0 | 81,86% | -118,31 |
| MIMIC-IV · R2 | 713 | 9 | 204 | 27 | 10 | 81,69% | -124,94 |
| MIMIC-IV · R3 | 719 | 8 | 198 | 34 | 4 | 82,29% | -125,80 |
| eICU · R1 | 709 | 68 | 439 | 148 | 27 | 71,71% | -257,37 |
| eICU · R2 | 714 | 62 | 443 | 144 | 24 | 71,82% | -255,19 |
| eICU · R3 | 698 | 59 | 441 | 147 | 36 | 72,10% | -267,91 |
| MIMIC-III · R1 | 738 | 13 | 452 | 134 | 51 | 73,96% | -259,80 |
| MIMIC-III · R2 | 745 | 14 | 451 | 136 | 45 | 73,96% | -255,54 |
| MIMIC-III · R3 | 736 | 11 | 461 | 124 | 56 | 73,57% | -256,61 |

A decisão de gerar SQL ou se abster é tomada antes de D.1. Em 175 de 1.408 perguntas irrespondíveis (12,43%), essa decisão variou entre gerações. A cobertura inclui toda tentativa de SQL, inclusive as que falharam. Falhas SQL abrangem os dois tipos de pergunta e aparecem separadas das tentativas executadas com sucesso em irrespondíveis. RS(10) é a medida de confiabilidade do protocolo EHRSQL, usada aqui também como medida suplementar nos testes externos.

## 5. Incerteza e limites

| Esquema | Famílias | EX média, intervalo de 95% (%) | Acerto variável, intervalo de 95% (%) |
|---|---:|---:|---:|
| MIMIC-IV | 134 | 72,27 a 81,70 | 9,65 a 15,48 |
| eICU | 165 | 53,28 a 64,04 | 11,81 a 17,61 |
| MIMIC-III | 167 | 55,93 a 67,50 | 11,94 a 17,47 |

Os [intervalos por família](../experiments/2026-12-20-variability/intervals.csv) descrevem a sensibilidade à composição das perguntas. Fizemos 10.000 sorteios com reposição de famílias completas por esquema, mantendo todas as perguntas e as três respostas de cada pergunta juntas. Calculamos percentis de 2,5% e 97,5% com interpolação linear. Uma família maior contribui com mais perguntas.

O desvio padrão entre rodadas descreve apenas três observações. Não estimamos com precisão a distribuição das próximas gerações. IDs distintos confirmam respostas separadas. Não permitem verificar a independência estatística do provedor. Modelo remoto, amostragem e infraestrutura podem variar. A avaliação local começou com quatro trabalhadores e continuou com oito após 963 pontuações. Retivemos as falhas, sem reexecutar seletivamente casos difíceis para elevar a EX. Os dados são adaptações de benchmarks e a revisão clínica independente permanece como trabalho futuro.

## 6. Custo e reprodução

As 9.482 chamadas adicionais custaram cerca de **US$ 3,60** nas tarifas históricas. A estimativa anterior de US$ 4,76 usava duas vezes o custo de R1. A proporção de tokens de entrada lidos do cache passou de 0,37% em R1 para 50,44% nas novas chamadas. O custo é contabilizado uma vez por resposta, sem cobrança de geração para D.1. O número de tokens de entrada e de colunas recuperadas permaneceu igual por pergunta nas três rodadas. Os tempos refletem execução concorrente. Veja o [registro de uso](../experiments/2026-12-20-variability/usage.csv).

## Conclusão para o artigo

A vantagem de D.1 em MIMIC-IV persistiu nas duas gerações novas. Nos dois testes externos, a conclusão depende do processamento dos literais. Já a variação por pergunta permaneceu visível nos três esquemas. Por exemplo, entre R2 e R3 no eICU, o saldo foi de 16 acertos a menos. Esse saldo combina 49 perguntas recuperadas com 65 perdidas.

A próxima prioridade metodológica é investigar as 384 mudanças de acerto em consultas que sempre executaram, separando alterações de filtro, tempo e agregação. As 947 perguntas sem nenhum acerto nas três rodadas formam outro grupo para estudar limitações recorrentes. Essas análises ainda não estabelecem correção clínica nem ganhos de uma nova versão.
