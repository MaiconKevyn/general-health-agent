# H.20 · Quais hipóteses poderiam ter mudado o resultado?

[Protocolo](protocol.md) · [183 diagnósticos](inventory.csv) · [Cobertura e risco](coverage.csv) · [Grupos](groups.csv) · [Causas](causes.csv) · [Sondas](probes.csv) · [250 alternativas](trials.csv) · [Recibos](receipts.json) · [Decisão para a H.21](../../../docs/plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2)

**O principal limite foi o conjunto de alternativas disponíveis.** Entre os 183 erros da H.14 sem documentação, apenas nove admitiram uma troca de campo proposta pela H.20 que reproduziu o resultado de referência. Todos ocorreram no SIHRD9. A verificação local excluiu sete dessas nove trocas antes da revisão. A única alteração proposta pelo Luna teria perdido um acerto.

A auditoria de 22 de dezembro de 2026 usou a [rodada congelada](../h20/README.md) de 600 perguntas com Luna e a mesma fotografia dos bancos. São 514 respondíveis, com 331 acertos e 183 erros. As 86 irrespondíveis ficaram fora deste diagnóstico. Não houve geração, custo de API ou alteração do agente. A H.20 medida teve zero ganhos e zero perdas frente à H.14 sem documentação. **Todos os resultados alternativos abaixo são diagnósticos retrospectivos.** Escolher pelo gabarito seria inviável no uso do agente.

## Em que etapa a hipótese se perdeu?

Contamos uma vez cada pergunta, pela etapa mais avançada atingida por qualquer uma de suas opções. A hipótese que levou à revisão pode ser diferente daquela que teria corrigido a resposta.

| Etapa mais avançada | Erros | Acertos de controle |
|---|---:|---:|
| Nenhuma alternativa gerada | 124 | 262 |
| Alternativas fora da gramática das sondas | 13 | 16 |
| Menos de cinco linhas para o campo alternativo | 24 | 22 |
| Suporte suficiente, mas menos de cinco divergências | 6 | 7 |
| Pelo menos uma alternativa chegou ao Luna | 16 | 24 |
| **Total** | **183** | **331** |

Dos 124 sem opção, 88 tinham campo de filtro identificável, mas o detector não propôs um concorrente. Em 22 o analisador não vinculou um campo físico de predicado pelas regras da H.14. Outros 13 eram recusas e um não pôde ser analisado. Esses rótulos descrevem a busca atual. Não estabelecem que inexista uma interpretação alternativa.

Testamos as 250 trocas, individualmente, nas perguntas com alternativas. Mantivemos os demais trechos de SQL e o avaliador de cada conjunto. Houve 119 trocas em 59 erros e 131 trocas em 69 acertos. Duas execuções alternativas falharam no BIRD, ambas em erros da base. As 196 consultas da H.20 original avaliavam apenas os filtros em prefixos. As 250 desta auditoria testam os SQLs alternativos completos, inclusive os 54 fora daquela gramática.

| Conjunto | Erros | Com opção | Revistos | Com troca que acerta | Após sondas | Com acerto em D.1 ou H.8 |
|---|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 46 | 30 | 13 | 9 | 2 | 4 |
| MIMIC-IV | 16 | 3 | 0 | 0 | 0 | 6 |
| eICU | 25 | 0 | 0 | 0 | 0 | 5 |
| MIMIC-III | 25 | 4 | 0 | 0 | 0 | 4 |
| Spider | 20 | 0 | 0 | 0 | 0 | 1 |
| BIRD | 51 | 22 | 3 | 0 | 0 | 11 |
| **Total** | **183** | **59** | **16** | **9** | **2** | **31** |

Oito das nove trocas que acertaram mudaram a data do evento. Quatro não atingiram o suporte mínimo e três não distinguiram cinco linhas no prefixo. Isso mostra que o teste local perdeu alternativas úteis. Não identifica isoladamente o efeito da ordem física, do limite de linhas ou da retirada de outros filtros e junções. O fato de uma data reproduzir a referência não demonstra que a política institucional possa ser deduzida do banco.

Das duas trocas úteis que sobreviveram, apenas uma tinha um termo distintivo na pergunta inteira segundo o vocabulário do validador. A presença desse termo não garante que o usuário tenha pedido aquele campo. O modelo preservou o rascunho nos 16 erros revistos. Em contraste, 56 dos 331 acertos tinham uma troca prejudicial, 21 ainda depois das sondas e seis com pista lexical. Na única proposta vetada, a execução da alternativa divergiu da referência. Relaxar a citação, mantendo as decisões registradas, teria custado um acerto.

## Causas prováveis

Usamos uma causa primária por erro. Dos 183 casos, 164 executaram e divergiram, 13 eram recusas indevidas e seis falharam. Para 75 casos com SQL final e status idênticos aos da H.14 completa preservamos a [classificação histórica](../../2026-12-21-h14-errors/README.md). Para 108 saídas diferentes registramos [novas anotações](annotations.csv) por comparação estrutural com a referência e o estado da execução. Marcamos 62 dessas 108 como múltiplas ou incertas. As quatro falhas do BIRD duraram cerca de 30 s no diário original, compatíveis com o limite local. A atribuição é exploratória, sem adjudicação independente ou cega. Uma divergência de formato não estabelece erro de entendimento.

| Grupo | Seis conjuntos | Saúde | Três EHR |
|---|---:|---:|---:|
| População e tempo | 39 | 33 | 9 |
| Junções e unidade de contagem | 30 | 14 | 11 |
| Colunas e rótulos da resposta | 28 | 23 | 9 |
| Valores e ausência | 28 | 7 | 6 |
| Fonte ou medida | 15 | 12 | 10 |
| Recusa indevida | 13 | 7 | 7 |
| Escala, tipo e precisão | 11 | 9 | 7 |
| Ranking e empates | 8 | 3 | 3 |
| Falha de execução | 6 | 2 | 2 |
| Atribuição indeterminada | 5 | 2 | 2 |
| **Total** | **183** | **112** | **66** |

Os filtros e datas concentram 24 dos 46 erros no SIHRD9. Nos EHR, junções, unidade de contagem, fonte da medida e projeção somam 30 dos 66 erros. Já o BIRD concentra 19 dos 28 casos de valores ou ausência. Uma correção focada em um único padrão pode ter pouco alcance fora do banco que a motivou.

## Implicações para a H.21

Na comparação posterior de previsões salvas sem documentação, D.1 acertou 26 dos 183 erros e H.8 acertou 21. A união inclui 31, com 19 em saúde e 15 nos três EHR. Nenhum desses 31 coincide com as nove oportunidades do replay das trocas. Ao mesmo tempo, D.1 errou 30 acertos da base e H.8 errou 25. A união dos riscos cobre 43 casos. A H.14 completa também acertou 31 erros, mas são conjuntos diferentes. Essas comparações misturam diferenças de contexto e de geração.

Recomendamos testar primeiro a seleção entre a H.14 sem documentação e D.1. A H.8 acrescenta apenas cinco oportunidades exclusivas no conjunto total. Reservá-la para uma ablação de diversidade. A [proposta registrada](../../../docs/plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2) exige um controle de repetição com custo comparável, preservação de recusas e ganho fora de SIHRD9. A H.21 permanece sem implementação ou medição.

## Conferência

O [verificador](../../../research/h20_audit.py) lê os resultados públicos, verifica os hashes e reconstitui as tabelas. Em `coverage.csv`, `baseline_hit=0` identifica erros e `1` identifica acertos. As colunas `flip` contam perguntas com ao menos uma mudança de acerto para erro ou vice-versa. `review_flip` e `cue_flip` restringem as opções às que passaram pelas sondas e às que também têm pista lexical. `union_flip` combina D.1 e H.8. `any_flip` inclui também as trocas da H.20. As colunas `options` e `reviewed` contam alternativas. [Rotas](routes.csv) e [detalhes](details.csv) usam posições na amostra. `proposal` identifica a posição da opção original proposta, com zero para nenhuma. O marcador de incerteza em branco indica anotação herdada, sem reavaliação da certeza.

```bash
python3 -S -m research.h20_audit
```

O [replay privado](../../../research/h20_replay.py) exige os insumos, o ambiente e o vetor `args` do [procedimento da H.20](../h20/README.md#conferência-e-retomada). A auditoria original fica em `runs/h20-audit-20261222/`. Use uma pasta nova em repetições. Os comandos abaixo não chamam modelos. Os arquivos intermediários incluem perguntas, SQL e referências e devem permanecer privados. A emissão dos derivados requer as anotações publicadas.

```bash
run="$PWD/runs/h20-luna-20261222"
audit=$(mktemp -d "$PWD/runs/h20-audit-XXXXXXXX")
python -m research.h20_replay "${args[@]}" --run "$run" --out "$audit"
python -m research.h20_audit --replay "$audit" --run "$run" --h10 "$PWD/runs/h10-luna-20261221"
```
