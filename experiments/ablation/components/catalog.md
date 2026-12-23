# Decisão do catálogo · RQ3 e RQ5

**Manter H.10 sem documentação como candidata à combinação final.** Preservar D.1 e H.8 como controles. A decisão seleciona o sistema para desenvolvimento. A contribuição causal de cada fonte ainda está em aberto.

A comparação relê os mesmos 600 desfechos de desenvolvimento, com Luna e uma passagem por condição. As colunas abaixo contam respostas aceitas. O [CSV pareado](catalog.csv) inclui as três diferenças por conjunto, as perdas e as recusas. É uma leitura dos braços existentes para seleção, sem alterar os 17 contrastes registrados.

| Conjunto | Respondíveis | D.1 | H.8 | H.10 sem doc. | Ganhos / perdas sobre H.8 |
|---|---:|---:|---:|---:|---:|
| SIHRD9 | 100 | 51 | 54 | 54 | 4 / 4 |
| MIMIC-IV | 80 | 63 | 63 | 64 | 5 / 4 |
| eICU | 67 | 40 | 43 | 42 | 2 / 3 |
| MIMIC-III | 67 | 39 | 38 | 42 | 7 / 3 |
| **Saúde** | **314** | **193** | **198** | **202** | **18 / 14** |
| Spider | 100 | 79 | 79 | 80 | 2 / 1 |
| BIRD | 100 | 55 | 50 | 49 | 5 / 6 |

Nas 86 irrespondíveis, D.1 recusou corretamente 67, H.8 recusou 64 e H.10 recusou 68. Contra H.8, H.10 recuperou seis recusas e perdeu duas. Contra D.1, recuperou três e perdeu duas. Nenhum EHR perdeu saldo de recusas frente a esses controles.

## Por que levar a H.10 adiante

D.1 valida grafia no rascunho de C.3 com valores recuperados. H.8 acrescenta descrições induzidas pelo modelo. H.10 recupera entradas de um catálogo por fotografia do banco, distinguindo informação declarada, observada e induzida. Para o recorte autônomo, excluímos definições externas antes da indexação. Nos três EHR, H.10 já é o braço sem documentação.

- H.10 superou D.1 nos quatro conjuntos de saúde. Foram 24 ganhos e 15 perdas. A média dos deltas de EX, com peso igual por conjunto, foi +2,93 pontos percentuais e +2,90 sem SIHRD9.
- Frente a H.8, as mesmas médias foram +1,43 e +1,91 pontos. O saldo agregado de quatro acertos vem do MIMIC-III. Sem esse conjunto, o ganho de um no MIMIC-IV é anulado pela perda de um no eICU. O ganho de recusas dá apoio adicional à candidatura.
- A perda líquida de seis em BIRD frente a D.1 limita a alegação de generalização. Com uma geração por condição, essa comparação exploratória não estima variabilidade entre rodadas.
- O consumo histórico de geração nas 400 perguntas de saúde corresponde a aproximadamente US$ 0,244 para H.10 e US$ 0,224 para H.8, sem preparação. São lotes distintos. Não atribuir a diferença exclusivamente ao catálogo. Fontes de uso de [H.8](../../2026-12-21-h78/usage.csv), [H.10 nos EHR](../../2026-12-21-h10/usage.csv) e [H.10 sem documentação no SIHRD9](../v2/luna-sample/usage.csv).

## O que continua em aberto

No SIHRD9, H.10 com documentação obteve 64/100 contra 54/100 sem ela. Em BIRD, foram 54 contra 49. Em Spider, 80 nos dois braços. A documentação é uma condição de comparação. Não entra no agente autônomo escolhido. A comparação H.10 contra H.8 muda o contexto, a recuperação e a representação conjuntamente. CPT.NI e CPT.NONE permanecem previstos para atribuição das fontes. Mesmo esses controles não isolam a persistência do catálogo.

O próximo passo do [plano](../../../docs/acompanhamento-agente.md) é verificar o par original C.3 e D.1 no SIHRD9 antes de avaliar as instruções e os valores. A candidatura só será revista na combinação final ou se um erro invalidar os pares.

Para verificar, rode `python3 -S -m research.catalog_decision`. O [verificador](../../../research/catalog_decision.py) usa os recibos e alinha as posições da [amostra](../../2026-12-21-samples/README.md) por conjunto. Lê diretamente os resultados de H.10, H.8 e D.1. Não infere acertos a partir de H.14, não executa SQL e não solicita inferência. Use `--write` apenas para regenerar o CSV após revisão das fontes.
