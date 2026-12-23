# Investigation-v3 · Fase B com Luna

**A proteção vetou todas as propostas.** Em saúde, impediu uma regressão e três correções que o avaliador aceitaria. A política permissiva ganhou dois acertos líquidos, mas perdeu um acerto anterior. Nenhum braço satisfez o [critério definido antes da geração](../../docs/investigation-v3b.md). Encerramos esta configuração sem incorporá-la ao agente. D.1 continua como referência científica.

## O que foi comparado

Usamos as mesmas 600 posições da H.21, 100 por conjunto. Recuperamos as duas consultas históricas, a decisão da [v1](../investigation/README.md), os requisitos independentes, as observações agregadas e as prioridades congeladas da [fase A](../detection/README.md). As correções da v2 usaram outras entradas. O ponto de partida de todos os braços foi a v1.

- A fila **estrutural** priorizou divergências entre requisitos e estruturas das consultas. A fila **com observações** incorporou sinais dos dados. Ambas aplicaram a mesma proteção, que exigia evidência do defeito, uma alteração localizada, redução da suspeita e ausência de novos conflitos.
- O controle **permissivo** usou a fila com observações e aceitou cada consulta nova executável dentro dos limites locais. Todos os braços receberam as mesmas propostas por pergunta. A seleção foi a única diferença entre as duas políticas protegidas.
- Luna pôde manter a decisão ou propor uma consulta. O pedido omitiu as notas, o gabarito, a prioridade e a política de destino. Selamos a geração, registramos o veto ou a autorização antes da comparação com a referência e pontuamos cada proposta uma vez. Nos demais casos conservamos a decisão anterior.

## Análise principal em saúde

Cada fila tinha 70 vagas entre 400 perguntas. As filas compartilharam 63 posições. As 11 propostas executáveis vieram dessas posições em comum. Nenhuma das 14 posições exclusivas de uma fila levou a uma proposta. A diferença de cobertura da fase A não se traduziu em correções adicionais.

| Política | Erros compartilhados na fila | Trocas | Ganhos | Perdas | Acertos em respondíveis | Recusas corretas |
|---|---:|---:|---:|---:|---:|---:|
| v1 preservada | — | 0 | — | — | 204/314 | 68/86 |
| Estrutural com proteção | 31 | 0 | 0 | 0 | 204/314 | 68/86 |
| Observações com proteção | 33 | 0 | 0 | 0 | 204/314 | 68/86 |
| Observações permissiva | 33 | 11 | 3 | 1 | 206/314 | 68/86 |

O permissivo corrigiu 3 dos 33 erros compartilhados na fila, de um total de 97 nas 400 perguntas. As outras sete trocas além dos três ganhos e da perda mantiveram a classificação de acerto. A diferença média de EX frente à v1 foi **+0,75 ponto percentual** com peso igual por conjunto de saúde. O intervalo de 95% vai de −0,54 a +2,14 pontos, com 10.000 reamostragens pareadas por família nos três EHR e por pergunta no SIHRD9. A variação agregada de 2/314 é +0,64 ponto. O ganho médio permanece incerto.

Todas as políticas mantiveram 18 tentativas nas irrespondíveis e sete recusas indevidas em saúde. Nenhuma recusa correta entrou nas filas de saúde. A proteção manteve os dois erros de execução da v1. O permissivo reduziu esse total para um ao trocar um erro de execução por um resultado incorreto.

## Análise secundária nos seis conjuntos

A seleção de 89 posições entre 600 foi independente da seleção de 70 entre 400. As duas filas de 89 compartilharam 73 posições e cada uma alcançou 34 dos 157 erros compartilhados. O estrutural recebeu 14 propostas executáveis e a fila com observações recebeu 15. Nos dois braços protegidos a resposta final coincidiu com a v1 em todas as posições. O permissivo recuperou três erros compartilhados e perdeu dois acertos.

| Conjunto | v1 e ambos os protegidos | Permissivo | Ganhos | Perdas | Recusas corretas em todos os braços |
|---|---:|---:|---:|---:|---:|
| SIHRD9 | 55/100 | 55/100 | 0 | 0 | — |
| MIMIC-IV | 64/80 | 64/80 | 1 | 1 | 16/20 |
| eICU | 44/67 | 44/67 | 0 | 0 | 26/33 |
| MIMIC-III | 41/67 | 43/67 | 2 | 0 | 26/33 |
| Spider | 79/100 | 78/100 | 0 | 1 | — |
| BIRD Mini-Dev | 54/100 | 54/100 | 0 | 0 | — |
| **Total** | **337/514** | **338/514** | **3** | **2** | **68/86** |

Houve 13 recusas indevidas nos seis conjuntos. A v1 e os protegidos tiveram seis erros de execução e o permissivo teve cinco. Os resultados dos quatro conjuntos de saúde coincidiram nas duas análises, embora as vagas fossem diferentes. As populações se sobrepõem e não podem ser somadas.

## Diagnóstico dos vetos

Das 112 respostas de Luna, 97 mantiveram a consulta e 15 propuseram SQL novo. Todas as propostas executaram. A [primeira condição de veto](decisions.csv) separou os seguintes casos.

| Motivo | Vetos | Ganhos impedidos | Perdas evitadas |
|---|---:|---:|---:|
| Sem escopo para a verificação local da consulta original | 5 | 2 | 1 |
| Requisitos sem suporte suficiente | 4 | 1 | 0 |
| Resultado sem mudança | 4 | 0 | 0 |
| Edição fora do escopo permitido | 2 | 0 | 1 |

A falta de escopo para um teste agregado não indica falha na execução da consulta. Em MIMIC-III esse veto impediu ganhos em uma operação e em um evento temporal. Em Spider evitou uma perda em uma junção. Em MIMIC-IV o suporte insuficiente impediu um ganho em filtro e a restrição da edição evitou uma perda de granularidade.

Na [análise exploratória posterior](impact.csv), os cinco casos com alteração de acerto vieram de pares que retornavam resultados iguais e ficavam fora da revisão da H.21. Nos três ganhos, ambas as respostas anteriores estavam erradas e a fase A indicava ambiguidade. Nas duas perdas, ambas estavam corretas e o suporte parecia claro. O campo de suporte descreve a interpretação da pergunta. Ele não demonstrou capacidade de validar a correção proposta. Esses cinco casos não justificam inverter a regra depois de conhecer os resultados.

## Custo e reprodução

A união das quatro filas teve 112 posições distintas, das quais 77 vieram da união das duas filas de saúde e 105 da união das filas dos seis conjuntos. Reutilizamos uma única resposta por posição. Foram 112 chamadas confirmadas a `gpt-6-luna`, sem truncamento. O [consumo registrado](usage.csv) corresponde a **US$ 0,0498458** incrementais, abaixo do teto de US$ 0,15. O cálculo usa tokens e tarifas do executor. Exclui as coletas anteriores. Para avaliar C, seis verificações agregadas foram novas, duas vieram da fase A, duas dispensaram consultas adicionais e cinco pararam por falta de escopo anterior.

Em [runs.csv](../runs.csv) atribuímos todo o custo da união a `protection`. A linha `protection-health` reutiliza as mesmas chamadas. Os arquivos de [saúde](../outcomes/protection-health.csv) e dos [seis conjuntos](../outcomes/protection.csv) têm respectivamente 1.600 e 2.400 linhas, incluindo a v1 e os três braços. Veja [cobertura e trocas](coverage.csv), [efeito da proteção](blocked.csv), [contrastes](../contrasts.csv), [efeitos médios em saúde](../effects.csv) e [reprodução](../../docs/protocolo.md#correção-seletiva-na-fase-b).

| Registro privado autenticado | SHA-256 |
|---|---|
| Auditoria | `b7ba0cb432e2d9c156fd25e3afb1d2852277e5f892136860bf960bb795e11513` |
| Geração | `80c346e0bf3c4a13529233c927518c1df1dd5d28760ccf826a46a9add0bab269` |
| Decisões e pontuação | `1fbf4fe9f8f5d8892660668bd8ba11c8f3cffa482e75315caffda1b9d3fad8fb` |

A verificação local reconstruiu as decisões e conferiu as tabelas sem repetir inferência. Trata-se de uma triagem de desenvolvimento com uma passagem por posição selecionada em esquemas conhecidos. A concordância com o avaliador não estabelece equivalência semântica, validade clínica ou transferência para um banco novo.
