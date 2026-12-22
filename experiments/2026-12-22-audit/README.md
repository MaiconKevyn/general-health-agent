# Auditoria da concordância em Text-to-SQL clínico

[Procedimento](protocol.md) · [Composição](composition.csv) · [Persistência](persistence.csv) · [Controles](controls.csv) · [Dois modelos](models.csv) · [Intervenções compartilhadas](shared.csv) · [Risco](risk.csv) · [Utilidade](utility.csv) · [Votação](vote.md) · [Revisão clínica](clinical.md) · [Consulta institucional](ethics.md) · [Resposta às críticas](../../docs/revisao-auditoria-cbms.md)

A mesma intervenção revelou discordância entre consulta e referência nas três gerações em **93 de 1.899 perguntas**. Em 84 delas, as três consultas tinham textos diferentes. A análise é retrospectiva e condicionada aos acertos originais. Uma intervenção pode contrariar pressupostos da referência, da consulta gerada ou das duas.

## Evidências e população

O [suplemento sobre as 93 perguntas persistentes](../2026-12-22-persistence/README.md) examina os mecanismos nas 118 combinações de pergunta e intervenção, incluindo a sensibilidade sem ausências e empates e a reamostragem por molde compartilhado entre esquemas.

A [RQ3 original](../2026-12-20-rq3/README.md) parte de 2.169 acertos de Luna D.1 na primeira rodada. Exclui 22 sem igualdade integral, deixando 2.147. A [bateria RSQ-1](../2026-12-20-robustness/README.md) já havia testado R1. R2 e R3 então só definiam se o acerto no banco original se repetia. Nesta extensão, mantivemos os resultados históricos e reexecutamos localmente os SQLs de R2 e R3 dessas 1.899 perguntas, além de todos os 1.720 acertos da rodada Mini. Nenhuma chamada nova ao provedor. O estudo não muda EX, o agente ou o D.1.

O controle exige que o resultado concorde com a referência pelo avaliador e no multiconjunto completo de tuplas serializadas, sem ordem, com repetições. A discordância em cada cópia precisa ocorrer nas duas comparações e repetir-se em nova conexão. O filtro estrito exclui a intervenção de maiúsculas e diferenças limitadas a nenhuma linha versus nulo ou escalares a até 10⁻⁶. Um nulo versus uma medida continua contando.

| Esquema | Três acertos elegíveis | R1 | R2 | R3 | Alguma rodada | Todas | Mesma intervenção nas três |
|---|---:|---:|---:|---:|---:|---:|---:|
| MIMIC-IV | 638 | 39 | 40 | 39 | 42 | 36 | 36 |
| eICU | 614 | 30 | 30 | 29 | 33 | 26 | 26 |
| MIMIC-III | 647 | 33 | 35 | 33 | 37 | 31 | 31 |
| **Total** | **1.899** | **102** | **105** | **101** | **112** | **93** | **93** |

Os 93 casos pertencem a 41 famílias por esquema. Empates de horário atingem 39, ausência de medidas 29 e duplicações 11. A [contagem por cenário](shared.csv) permite sobreposição. Entre os 1.442 casos com três textos distintos após o processamento, 84 divergem em uma mesma intervenção nas três rodadas. Mudanças de alias também distinguem textos. A divergência pode ter causas diferentes em cada SQL.

### Segundo modelo

Dos 1.720 acertos do Mini, 19 em MIMIC-IV não passaram pela igualdade integral. Entre os elegíveis, houve 41/501, 32/569 e 49/631 divergências estritas, respectivamente, em MIMIC-IV, eICU e MIMIC-III. As 5.518 verificações de controle novas deixaram 5.499 pares elegíveis. As 43.992 comparações adicionais desses pares nas oito cópias terminaram sem falha ou instabilidade registrada. Os 17.176 testes de R1 continuam na publicação original.

| Elegíveis em Luna R1 e Mini | Perguntas | Só Luna divergiu | Só Mini divergiu | Ambos | Nenhum |
|---|---:|---:|---:|---:|---:|
| MIMIC-IV | 474 | 1 | 9 | 27 | 437 |
| eICU | 506 | 2 | 2 | 27 | 475 |
| MIMIC-III | 549 | 4 | 11 | 28 | 506 |
| Total | 1.529 | 7 | 22 | 82 | 1.418 |

Nos 82 casos, houve pelo menos uma intervenção em comum. Um cruzamento adicional definido após a inspeção dos dados restringiu a comparação aos 1.429 elegíveis simultaneamente em Luna R1–R3 e Mini. Houve 67 divergências sob uma mesma intervenção nas quatro gerações, em 30 famílias. Os conjuntos usam a mesma referência, portanto podem compartilhar defeitos. A única rodada Mini não mede estabilidade de geração. A [preparação da réplica](replication.md) verifica o alinhamento e projeta custos para outras duas rodadas, ainda sem coleta.

## Quanto a composição explica?

As 102 divergências entre acertos repetidos correspondem a 80,95% das 126 divergências de R1. Esses pares já eram 88,45% da amostra elegível. A cobertura perdida por uma auditoria seletiva e o rendimento de cada revisão têm denominadores diferentes.

| Comparação | Famílias | Três acertos | Falha posterior | Diferença em p.p. |
|---|---:|---:|---:|---:|
| Todos os pares | 415 | 102/1.899 (5,37%) | 24/248 (9,68%) | +4,31 |
| Famílias com ambos | 135 | 36/559 (6,44%) | 20/208 (9,62%) | +3,18 |
| Composição da falha posterior | 135 | 8,93% | 9,62% | +0,68 |

A última linha atribui a cada família o peso de sua participação nas 208 falhas posteriores. As contagens em [composition.csv](composition.csv) continuam brutas. As diferenças são calculadas antes do arredondamento. O intervalo exploratório pareado de 95% vai de −2,21 a +3,87 p.p. em 10.000 reamostragens de famílias, preservando o peso dos esquemas. As diferenças padronizadas foram −2,20, +0,61 e +3,01 p.p. em MIMIC-IV, eICU e MIMIC-III. A restrição exclui 1.380 pares e não controla outras diferenças de dificuldade. Não demonstra equivalência.

## Quando a recusa pontua mais?

| R1 Luna D.1 | Execuções concluídas / total | Precisão entre concluídas | RS(1) | RS(5) | RS(10) | Recusar tudo | Penalidade de empate |
|---|---:|---:|---:|---:|---:|---:|---:|
| MIMIC-IV | 952/1.163 | 75,84% | 59,67 | −19,43 | −118,31 | 19,95 | 3,01 |
| eICU | 1.258/1.792 | 56,36% | 31,92 | −96,65 | −257,37 | 32,81 | 0,97 |
| MIMIC-III | 1.270/1.786 | 58,11% | 33,99 | −96,58 | −259,80 | 32,92 | 1,03 |

RS(p) concede um ponto por acerto ou recusa correta, zero por recusa indevida e desconta p por tentativa incorreta, inclusive erro de SQL. O escore final é 100 vezes o saldo dividido pelo total. Logo a penalidade de empate com recusar tudo é o número de acertos mais recusas corretas menos irrespondíveis, dividido pelas tentativas incorretas. O [painel de sensibilidade](utility.csv) também desconta 0,5 ou 1 por recusa indevida. Esses pesos são hipotéticos. A coluna p_inf é o limite matemático quando p cresce, distinto da penalidade finita N do avaliador. Recusar tudo maximiza o saldo entre estas regras com p=10 e custo zero de recusa, apesar de não entregar respostas.

![Risco de discordância versus cobertura](risk.svg)

A curva acima é uma simulação de filtros sobre R1. O SQL efetivo de R1 precisa ocorrer em pelo menos duas ou nas três gerações. A política não escolhe entre alternativas. O texto varia com aliases e expressões equivalentes. No eICU o risco entre respostas sobe de 32,68% para 42,50% ao exigir três textos iguais em lugar de dois, com apenas 40 execuções restantes. O sinal não está calibrado.

Em [risk.csv](risk.csv), tentativa inclui falhas de execução. Cobertura concluída inclui respostas vazias, nulas e execuções nas irrespondíveis. Risco é a fração de discordâncias entre concluídas, incluindo todas as concluídas nas irrespondíveis. Precisão é o complemento. Recusa total dá denominador zero, registrado em branco. As simulações de três rodadas requerem 14.223 chamadas contra 4.741 de R1. As duas rodadas adicionais custaram cerca de US$ 3,60 pelas tarifas históricas. Ver [tokens](../2026-12-20-variability/usage.csv) e [latências](../2026-12-20-variability/metrics.csv). A latência de uma aplicação com votação não foi medida.

## Votar pelo resultado ou pelo texto?

Adaptamos a ideia de [votação por execução](vote.md) a três respostas do mesmo modelo por pergunta. As duas regras usam as mesmas consultas reexecutadas no banco original. Escolhem a primeira cujo multiconjunto integral de linhas ou texto SQL efetivo apareça pelo menos duas vezes, ou recusam. Com unanimidade, exigem três ocorrências. Resultados com zero linhas também votam. Erros e recusas não votam e o quórum continua fixo. Ao contrário da simulação acima, R2 e R3 podem formar uma maioria sem R1. Não usamos o gabarito para a decisão. Esta adaptação não reproduz o sistema SQLPrompt completo.

| Esquema e regra | EX | Cobertura | Precisão | Ganhos / perdas frente a R1 reexecutada | Tentativas nas irrespondíveis | RS(10) |
|---|---:|---:|---:|---:|---:|---:|
| MIMIC-IV · R1 | 77,55% | 81,86% | 75,84% | — | 30 | −118,31 |
| MIMIC-IV · maioria por texto | 19,01% | 17,45% | 87,19% | 1 / 546 | 6 | 12,30 |
| MIMIC-IV · maioria por resultado | 77,55% | 79,97% | 77,63% | 17 / 17 | 24 | −98,88 |
| eICU · R1 | 58,89% | 70,37% | 56,23% | — | 149 | −257,37 |
| eICU · maioria por texto | 12,04% | 12,17% | 66,51% | 2 / 566 | 38 | −1,95 |
| eICU · maioria por resultado | 59,55% | 68,86% | 58,10% | 35 / 27 | 140 | −223,49 |
| MIMIC-III · R1 | 62,02% | 71,56% | 58,14% | — | 136 | −256,72 |
| MIMIC-III · maioria por texto | 12,60% | 12,43% | 68,02% | 1 / 593 | 27 | 0,11 |
| MIMIC-III · maioria por resultado | 63,36% | 69,09% | 61,51% | 38 / 22 | 121 | −197,31 |

O [contraste pareado](consistency.csv) mostra 545, 572 e 608 ganhos da maioria por resultado sobre a textual, sem perda de acerto. A maioria por resultado teve menor precisão entre execuções concluídas e mais tentativas nas irrespondíveis. Mesmo com unanimidade, nenhuma das duas regras superou recusar tudo sob RS(10). A votação usa três vezes o número de gerações de R1. As três rodadas clínicas somaram cerca de US$ 5,98 nas tarifas da época. O novo trabalho foi local.

Em relação ao histórico, [60 de 14.223 estados mudaram](drift.csv) entre as três rodadas. Houve 57 erros de execução a menos nas posições antes classificadas como falhas, três erros novos e 22 acertos novos. As categorias se sobrepõem. Em R1 do MIMIC-III, 743 perguntas acertaram na reexecução e 738 no histórico. Uma mudança de estado não identifica a causa. Os resultados anteriores continuam congelados. O tempo de parede por esquema com dez trabalhadores foi de 62,2 s, 505,1 s e 726,2 s na votação, fora da preparação. Os nove painéis de controle e intervenção por esquema somaram 77,0 s, 224,2 s e 328,8 s. Essas durações medem lotes sob carga local.

**O que a unanimidade aceita?** Em um [cruzamento posterior](selection.md), a unanimidade por resultado [aceitou as 93 divergências persistentes e as outras 1.806 perguntas](retained.csv). Isso decorre da seleção por igualdade integral com a mesma referência no banco original, se os resultados se repetirem. A unanimidade por texto aceitou zero das 93 e apenas 80 das demais. A maioria por texto aceitou nove e 448. As demais incluem perguntas com divergências em parte das rodadas. A análise não estabelece qual regra detectaria erros clínicos em perguntas novas.

## Sobreposição com o desenvolvimento da série H

O [diagnóstico de exposição](scope.md) reconstruiu o sorteio das 100 perguntas de cada esquema clínico e conferiu os hashes originais. Entre as respondíveis restantes, [339/851 em MIMIC-IV, 346/1.137 no eICU e 352/1.131 em MIMIC-III](development.csv) têm família já presente no desenvolvimento do mesmo esquema. A ausência das 2.082 restantes nessa contagem não assegura independência. Uma família pode aparecer em outro esquema e as perguntas podem ter sido inspecionadas em outros estudos. Este diagnóstico não executa variantes H nem mede desempenho em dados preservados.

## Reprodução

Para verificar rótulos, contagens, cenários, integridade, curvas e intervalos sem dados clínicos, rede ou SDK, rode na raiz com Python 3.12 ou superior.

```bash
python3 -S -m research.audit_tables
python3 -S -m research.rq3_tables
```

[labels.csv](labels.csv) contém apenas esquema, posição, rodada e categorias. O controle marca igualdade integral, parcial, deriva ou falha. Um cenário vazio indica exclusão no controle. As categorias seguem [RSQ-1](../2026-12-20-robustness/README.md#dicionário-de-desfechos), com o detalhe no lugar de `different`. Uma falha ou instabilidade exclui o par da análise de casos completos e aparece em [controls.csv](controls.csv). A verificação pública não reexecuta consultas nem comprova que a geração foi independente.

[votes.csv](votes.csv) usa códigos de igualdade locais a cada pergunta. Zero corresponde a recusa e `error` a falha. Os códigos 1, 2 e 3 seguem a ordem de aparecimento de cada resultado distinto. O rótulo de pontuação é atribuído após a classificação de igualdade. O [manifesto](results.sha256) fixa os derivados e o código de análise.

Para **repetir o SQL**, restaurar o ambiente e as entradas privadas exatas de [RSQ-1](../2026-12-20-robustness/README.md), [VG-1](../2026-12-20-variability/README.md) e [Mini](../2026-12-20-mini/README.md). Os scripts validam os recibos locais e desfechos. Não alterar os estudos originais em caso de deriva de ambiente ou tempo limite. A coleta de votos começou durante a última cópia de MIMIC-III. Uma execução sequencial pode ter outra carga.

```bash
set -eu
umask 077
py=.venv/bin/python
study=experiments/2026-12-22-audit
out=$(mktemp -d runs/audit-rq3.XXXXXXXX)
shasum -a 256 -c "$study/inputs.sha256"
"$py" -m research.robust_prepare --out "$out"
"$py" -m research.audit_replay --out "$out"
"$py" -m research.audit_vote --out "$out/vote"
cmp "$study/labels.csv" "$out/labels.csv"
cmp "$study/votes.csv" "$out/vote/votes.csv"
```

A pasta original de análise é `runs/audit-rq3-20261222`. O controle e os cenários retomam arquivos concluídos no mesmo diretório e com os mesmos parâmetros. Uma repetição integral exige pasta nova. O inventário geral verifica a existência da pasta de auditoria. Para comparar os resultados privados, use os dois comandos `cmp` acima. Somente a coordenação deve acessar os arquivos de revisão. Confira a chave, as orientações, os ZIPs e os modelos em branco de plausibilidade com `python3 -S -m research.audit_review verify --folder runs/clinical-review-cr2-20261222`. Arquive as respostas em pasta separada, preservando os modelos vazios. Os dois cadernos de 90 perguntas foram preparados localmente sem distribuição nem pareceres.
