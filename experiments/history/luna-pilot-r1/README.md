# Piloto de custo e tempo do Luna com 16 chamadas simultâneas

**Uma repetição integral deve custar cerca de US$ 109 e levar 25 horas com o paralelismo testado**, se o consumo histórico e a concorrência efetiva se mantiverem. Essa é a estimativa de planejamento. O piloto custou aproximadamente US$ 0,38 pelos tokens informados. A rodada integral permanece por iniciar.

## Medição do piloto

Foram geradas e pontuadas 1.331 previsões em 35 perguntas, com 1.181 respostas distintas, incluindo 60 de preparação dos catálogos. Todas as tentativas foram confirmadas, sem respostas de formato inválido. As 35 perguntas eram respondíveis. A amostra não mede a capacidade de recusar perguntas irrespondíveis. Nenhuma das 35 verificações G.1 exigiu autocorreção, portanto a projeção pode subestimar esse componente.

| Medição | Resultado |
|---|---:|
| Tempo total, incluindo verificações e pontuação | 6 min 28 s |
| Coleta paralela, incluindo preparação de catálogos | 5 min 29 s |
| Pico de requisições simultâneas | 16 |
| Soma do tempo de rede registrado no cliente | 2.918,34 s |
| Mediana e P95 por chamada, incluindo espera pela gravação | 1,83 s e 6,52 s |
| Tokens de entrada e saída | 2.061.445 e 306.153 |
| Tokens de leitura e gravação de cache | 244.001 e 1.518.298 |
| Custo estimado, incluindo US$ 0,038 dos catálogos | US$ 0,375218 |

## Planejamento de uma repetição

| Método | Chamadas estimadas | Custo estimado | Geração paralela | Com pontuação local |
|---|---:|---:|---:|---:|
| Direta, ponderada por banco | 211.861 | US$ 83,78 | 16,7 h | 17,5 h |
| Com histórico de lotes maiores | 217.168 | US$ 109,27 | 23,9 h | 24,7 h |

A projeção com histórico é preferível porque um único caso representa cada esquema clínico no piloto e o custo de revisões depende da pergunta. Entre as duas projeções, a duração acumulada das chamadas vai de 157 a 224 horas. Para o cenário paralelo, usamos o fator observado de 9,40 (3.097,95 s acumulados incluindo espera local, divididos por 329,43 s de coleta). A concorrência média de rede foi 8,86. O pico de 16 não se sustentou até o fim, quando poucos bancos ainda tinham perguntas em processamento. A pontuação local acrescenta aproximadamente 48 minutos na extrapolação direta. Não executamos um segundo piloto sequencial.

| Conjunto | Perguntas integrais | Custo com histórico |
|---|---:|---:|
| Spider | 1.034 | US$ 7,47 |
| BIRD Mini-Dev | 500 | US$ 9,70 |
| EHRSQL MIMIC-IV | 1.163 | US$ 22,04 |
| eICU | 1.792 | US$ 29,13 |
| MIMIC-III | 1.786 | US$ 33,65 |
| SIHRD9 | 400 | US$ 7,30 |

Os totais usam valores sem arredondamento. Uma reserva de planejamento de 20% sobre o cenário com histórico levaria o orçamento a cerca de US$ 131 e o tempo a 30 horas. Essa margem é uma escolha operacional e não garante um teto. O executor limita tentativas, sem impor um limite em dólares.

## Desenho e rastreabilidade

Usamos o GPT-6 Luna no serviço padrão, com uma pergunta por banco. A regra foi escolher a primeira ocorrência na ordem congelada, sem usar o acerto. A seleção concentra 20 perguntas no Spider e 11 no BIRD. EHRSQL MIMIC-IV, eICU, MIMIC-III e SIHRD9 fornecem uma pergunta cada. O objetivo é testar o fluxo e estimar recursos. A amostra é inadequada para escolher a melhor variante ou medir transferência.

O [executor R1](../../ablation/runner-r1.md) no commit [6c07f83](https://github.com/MaiconKevyn/general-health-agent/tree/6c07f83759f0ac71acd1107ba75d170afc3febe3) recebeu um [agendador paralelo](../../../research/parallel_r1.py). Parâmetros do piloto em `research.parallel_r1` foram `--model gpt-6-luna --scope per-db --workers 16 --max-calls 1461 --rep 1`. A sequência de variantes dentro de cada pergunta segue R1. Perguntas diferentes podem avançar em ritmos diferentes. Uma única seção de código acessa os bancos e o diário de cada vez. A preparação do catálogo é compartilhada por fotografia do esquema. A pontuação ocorre depois do término das gerações.

A matriz inclui 39 variantes em seis conjuntos, com cinco células indisponíveis por falta do dicionário F.6 em SQLite. Há 254.050 previsões aplicáveis na rodada integral de 6.675 perguntas. O protocolo conserva as quatro repetições de controle. Rascunhos compartilhados e decisões locais não acrescentam chamadas. O diário de coleta e o resumo ficam em `runs/ablation-v1/luna-r1-pilot/`. Os horários e registros de operação são locais, em `runs/ablation-v1/luna-r1.*` e `runs/ablation-v1/luna-r1-score.log`. O inventário auditado está em `runs/ablation-v1/confirmed/inventory.json`.

## Como ler as projeções

- **Direta**. Em cada banco, multiplicamos o consumo e a duração observados por pergunta pelo número de itens da partição naquele banco. A preparação do catálogo entra uma vez. Os tamanhos vêm da [população](../../ablation/v1/population.json) e das contagens por banco dos [desfechos históricos](../../2026-12-19-c3/outcomes.csv).
- **Com histórico**. Substituímos 154 estimativas de variante e conjunto pelos consumos e durações de lotes maiores do Luna. Usamos A até C.3 nos [três conjuntos de desenvolvimento](../../2026-12-19-c3/outcomes.csv) e na [transferência](../../2026-12-19-transfer/outcomes.csv), as 100 perguntas por conjunto de H.1–H.19 e os controles F.3 de H.1 em SQLite. Somamos apenas a revisão de H.3, as duas etapas de H.9 e os dois estágios de H.16 e H.17. As demais células e os catálogos vêm do piloto. O histórico ajuda a estimar gatilhos raros de revisão, mas contém diferenças de contexto, cache e latência.
- O tempo de geração projetado é a soma ponderada da duração das chamadas dividida pelo paralelismo efetivo do piloto. A duração registrada por chamada inclui eventual espera pela gravação local. O fator efetivo é essa soma sem pesos no piloto dividida pelo tempo de relógio da coleta paralela. Somamos em separado o tempo local de pontuação ponderado. A preparação inicial e a exportação são custos fixos pequenos na projeção integral. As projeções pressupõem serviço estável, sem pausas de cota, e não constituem intervalos de confiança. O provedor aplica [limites de requisições e tokens](https://developers.openai.com/api/docs/guides/rate-limits).
- Os custos usam os tokens e o cache de cada resposta com as [tarifas padrão](https://developers.openai.com/api/docs/pricing) e a [função do projeto](../../../healthbench/score.py). A fatura pode diferir. As estimativas integrais são brutas para uma repetição. Para continuar a partir do piloto, o parâmetro `--reuse-from` pode recuperar os pedidos coincidentes. Confirmar o orçamento do lote antes de iniciá-lo.

[Consumo e desfechos por variante e conjunto](usage.csv) · [Projeções por conjunto](forecast.csv) · [Código de consolidação](../../../research/luna_pilot.py)

O CSV de consumo contém apenas totais agregados. `hits` conta acertos nas respondíveis e `refusals` conta recusas corretas nas irrespondíveis. `cm_sum` é a soma do CM-DAVINT em escala de 0 a 1 por respondível. `catalog` registra preparação compartilhada. Os campos com prefixo `full_` representam projeções. Execute `python -m research.luna_pilot` na raiz para recalcular a projeção a partir dos artefatos públicos sem chamar o modelo.
