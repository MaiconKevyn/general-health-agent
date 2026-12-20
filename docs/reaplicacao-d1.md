# O que D.1 corrige nas previsões de C.3

[Protocolo e reprodução](../experiments/2026-12-19-d1-recheck/README.md) · [Primeira rodada](resultados-d1-transferencia.md) · [Resultados pareados da repetição](../experiments/2026-12-19-d1-recheck/reproduced/paired.csv) · [Campos](../experiments/2026-12-19-d1-recheck/fields.csv) · [Artigo](../paper/main.tex)

**D.1 empatou com C.3 em todas as 3.578 perguntas pelo avaliador original.** A regra que converte todo o SQL para minúsculas também corrige a grafia em C.3. A diferença aparece ao preservar a caixa dos literais verificados nas previsões, mantendo as referências originais. Nesse cenário, C.3 perde 107 acertos e D.1 conserva o resultado. O ganho de D.1 é relativo a esse C.3 alterado.

## Repetição local

Reaplicamos a versão congelada de D.1 nas mesmas gerações de C.3 de eICU e MIMIC-III, nas partições test integrais do EHRSQL original v1.5.0. Conferimos hashes, IDs e rótulos e reexecutamos as 2.402 referências com resultados compatíveis com a auditoria. As 1.176 perguntas irrespondíveis permaneceram na avaliação. Usamos o mesmo agente, sem ajustar prompts, gerar novos SQLs por LLM ou pagar por novas chamadas. O custo adicional de inferência foi US$ 0.

| Avaliação | Banco | EX de C.3 | EX de D.1 | Ganhos | Perdas | Δ em pp e IC de 95% |
|---|---|---:|---:|---:|---:|---:|
| Original | eICU | 709/1.204 (58,89%) | 709/1.204 (58,89%) | 0 | 0 | 0,00 [0,00 a 0,00] |
| Original | MIMIC-III | 738/1.198 (61,60%) | 738/1.198 (61,60%) | 0 | 0 | 0,00 [0,00 a 0,00] |
| Caixa preservada | eICU | 676/1.204 (56,15%) | 709/1.204 (58,89%) | 33 | 0 | +2,74 [1,57 a 4,05] |
| Caixa preservada | MIMIC-III | 664/1.198 (55,43%) | 738/1.198 (61,60%) | 74 | 0 | +6,18 [3,98 a 8,71] |

As duas rodadas concordaram em todos os pares de acerto e erro para C.3 e D.1 nos dois modos. Os intervalos usam 10.000 reamostragens de famílias de perguntas por banco. O intervalo nulo reflete a identidade dos SQLs efetivos na amostra. A repetição não mede variação entre gerações. As recusas corretas continuaram em 439/588 e 452/588, com 68 e 13 recusas indevidas, respectivamente.

## As 184 consultas alteradas

D.1 substituiu 196 literais em 184 consultas. O pós-processamento oficial eliminou todas as diferenças. Na sensibilidade, a proteção contra mudanças na diretiva de ano manteve 23 edições sob a normalização original. Outras duas eram tentativas em perguntas irrespondíveis. Restaram 159 pares respondíveis com SQL efetivamente distinto.

| Desfecho na sensibilidade | eICU | MIMIC-III |
|---|---:|---:|
| Consultas editadas antes do avaliador | 64 | 120 |
| Neutralizadas pela proteção de ano | 8 | 15 |
| Tentativas em irrespondíveis | 1 | 1 |
| Respondíveis com alteração efetiva | 55 | 104 |
| Erro corrigido | 33 | 74 |
| Acerto perdido | 0 | 0 |
| Acerto mantido | 1 | 5 |
| Erro mantido | 21 | 25 |

No eICU, 12 dos 33 ganhos envolveram nomes de exames (`lab.labname`) e seis envolveram rótulos de entradas e saídas (`intakeoutput.celllabel`). Nove das 13 perguntas com alteração efetiva apenas em `diagnosis.diagnosisname` permaneceram erradas. No MIMIC-III, 44 dos 74 ganhos envolveram `d_items.label`, dez envolveram vias de administração e 15 envolveram títulos de diagnósticos. Entre os 55 casos efetivos de `d_items.label`, 11 continuaram incorretos. Corrigir o literal é insuficiente para garantir o restante da consulta. Os campos são agrupamentos descritivos, sem atribuição causal de erros a colunas.

## Reexecução independente das consultas editadas

Para as 184 perguntas editadas, executamos [346 instruções distintas dentro de cada pergunta](../experiments/2026-12-19-d1-recheck/edits.csv) sem recorrer à pontuação histórica, com limite de 60 segundos. As mesmas 107 perguntas voltaram a passar de erro para acerto no modo de sensibilidade. As respostas iniciais de C.3 nesses casos se distribuíram assim.

| Forma do resultado antes de D.1 | eICU | MIMIC-III | Total |
|---|---:|---:|---:|
| Apenas valores nulos | 14 | 32 | 46 |
| Nenhuma linha | 9 | 25 | 34 |
| Zero numérico escalar | 10 | 17 | 27 |

Um zero pode ser uma contagem ou um booleano falso. Em cinco recuperações, D.1 transformou um resultado composto só de nulos em zero, que coincidia com a referência. Rejeitar automaticamente toda resposta zero eliminaria acertos.

**Falhas de execução.** Nenhum acerto virou erro. Na reexecução independente, um erro de resultado no eICU virou falha de execução com D.1. A primeira rodada tinha três transições desse tipo, a repetição integral teve uma. A categoria de falha variou sob carga. Os registros não distinguem todas as causas. As falhas continuam no denominador.

**Controle simples.** Na Tabela VII preservamos o NOCASE da primeira rodada (710 e 740 acertos no modo original). Com o mesmo protocolo repetido, o controle obteve 709 e 739. Os três acertos adicionais da primeira rodada desapareceram ao reexecutar também os SQLs originais em um [diagnóstico dirigido](../experiments/2026-12-19-d1-transfer/replay.csv). Não observamos evidência estável de superioridade de uma estratégia sobre a outra.

As bases usam valores embaralhados, e os testes compartilham famílias de perguntas. Acerto por execução em uma instância não demonstra equivalência semântica nem validação clínica. A principal evidência é a dependência do resultado em relação à normalização do avaliador.
