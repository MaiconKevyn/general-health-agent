# Replicação com GPT-5.4 mini em cinco conjuntos

[Protocolo e reprodução](../experiments/2026-12-20-mini/README.md) · [Resultados por pergunta](../experiments/2026-12-20-mini/outcomes.csv) · [Artigo, Tabela XI](../paper/main.tex)

**O ganho de D.1 em MIMIC-IV reapareceu com menor magnitude.** Nas mesmas respostas do GPT-5.4 mini, a validação recuperou 27 acertos e perdeu três. O ganho líquido foi de 2,58 pontos percentuais, frente à média de 5,69 do GPT-6 Luna. A normalização do avaliador externo voltou a apagar o efeito. O Luna acertou mais nos cinco conjuntos e apresentou menor custo estimado nesta coleta.

## Quanto mudou ao trocar o gerador?

Em 20/12/2026, geramos uma resposta com `gpt-5.4-mini-2026-03-17` para cada uma das 6.275 perguntas, com 6.275 IDs distintos e nenhuma resposta de formato inválido. Mantivemos 34 bancos, relógios, instruções C.3, recuperação, contrato de saída e D.1 congelados. O mini não participou das ablações anteriores. A referência é a rodada R1 de `gpt-6-luna`, com C.3r no desenvolvimento e C.3 externo. As comparações entre modelos usam D.1 em ambos. Ganho significa que só o mini acertou e perda que só o Luna acertou. EX é a porcentagem de acertos sobre todas as respondíveis, inclusive as recusadas.

| Conjunto | Respondíveis | Luna D.1 | Mini C.3 | Mini D.1 | Ganhos | Perdas | Diferença D.1 (p.p.) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Spider | 1.034 | 77,95% | 75,82% | 76,11% | 39 | 58 | −1,84 |
| BIRD Mini-Dev | 500 | 47,80% | 36,00% | 37,80% | 53 | 103 | −10,00 |
| MIMIC-IV | 931 | 77,55% | 53,28% | 55,85% | 29 | 231 | −21,70 |
| eICU | 1.204 | 58,89% | 47,26% | 47,26% | 63 | 203 | −11,63 |
| MIMIC-III | 1.198 | 61,60% | 52,67% | 52,67% | 82 | 189 | −8,93 |

As [transições](../experiments/2026-12-20-mini/transitions.csv) mostram o que a diferença líquida deixa de fora. Nas 3.333 respondíveis clínicas, o mini recuperou 174 acertos e perdeu 623. Dos 623, **519 (83,31%)** eram consultas executadas com resultado diferente da referência, 61 eram recusas e 43 falhas SQL. No sentido inverso, o mini recuperou 130 divergências de resultado, 20 recusas e 24 falhas SQL. Essa classificação descreve o desfecho observado. Não identifica a causa semântica de cada divergência.

Mesmo atribuindo acerto a todas as 77 falhas SQL do mini nas respondíveis clínicas, restariam déficits de 173, 121 e 78 acertos nos três esquemas, respectivamente. Essa conta posterior é um limite favorável ao mini, sem alterar os escores. No BIRD o mini tentou todas as perguntas e teve menos falhas SQL (13 contra 26), mas produziu 298 resultados divergentes contra 206 do Luna. No Spider, 56 das 58 perdas também foram divergências de resultado.

## Quanto mudou ao validar a mesma consulta?

Aqui o controle é o SQL bruto de cada modelo. Cada par apresenta ganhos e perdas após D.1. As diferenças são calculadas antes do arredondamento. A [tabela pareada](../experiments/2026-12-20-mini/paired.csv) separa os avaliadores.

| Conjunto e modo | Luna R1 ganhos/perdas | Δ Luna (p.p.) | Mini ganhos/perdas | Δ Mini (p.p.) |
|---|---:|---:|---:|---:|
| Spider | 3/0 | +0,29 | 3/0 | +0,29 |
| BIRD | 8/0 | +1,60 | 9/0 | +1,80 |
| MIMIC-IV | 55/1 | +5,80 | 27/3 | +2,58 |
| eICU original | 0/0 | 0,00 | 0/0 | 0,00 |
| eICU com caixa preservada | 33/0 | +2,74 | 46/2 | +3,65 |
| MIMIC-III original | 0/0 | 0,00 | 0/0 | 0,00 |
| MIMIC-III com caixa preservada | 74/0 | +6,18 | 46/1 | +3,76 |

- **MIMIC-IV.** O mini teve 63 consultas editadas, frente a 92 na primeira rodada do Luna. Todos os 27 ganhos envolveram títulos de diagnóstico ou procedimento (17 só de diagnóstico, oito só de procedimento e dois de ambos). Duas perdas envolveram o título de diagnóstico e uma o local de admissão. Encontrar uma grafia existente não assegura o significado correto.
- **eICU e MIMIC-III.** Mesmo com 103 e 80 consultas editadas, a conversão para minúsculas neutralizou as alterações. Ao preservar a caixa nos locais elegíveis das previsões, mantendo as referências fixas, C.3 perdeu 44 e 45 acertos líquidos e D.1 manteve a EX. A sensibilidade usou o modo original quando a restauração não foi verificável. O efeito positivo se deve à diferença de pontuação de C.3. Não há ganho externo pela regra principal.
- **Controle NOCASE.** Igualou os acertos de D.1 nos três esquemas clínicos e no Spider. No BIRD, acertou 192/500 contra 189/500. Os três acertos adicionais envolveram grafias ambíguas em `patient.diagnosis`. D.1 conserva o literal quando não há grafia única. Essa escolha custou 0,60 p.p. no BIRD. O resultado não estabelece que ignorar caixa seja sempre correto.

### Quanto o ganho difere entre modelos?

Os [intervalos por família](../experiments/2026-12-20-mini/intervals.csv) usam como referência a média de R1–R3 do Luna por pergunta e uma rodada do mini. Cada reamostragem mantém a família completa nos dois modelos. Foram 10.000 sorteios por esquema, com semente 20261221, peso por pergunta e percentis de 95%.

| Modo | Ganho do mini [intervalo] | Ganho médio do Luna | Diferença dos ganhos [intervalo], em p.p. |
|---|---:|---:|---:|
| MIMIC-IV original | 2,58 [1,07 a 4,33] | 5,69 | −3,11 [−4,65 a −1,72] |
| eICU com caixa preservada | 3,65 [2,16 a 5,28] | 3,05 | +0,61 [−0,09 a 1,31] |
| MIMIC-III com caixa preservada | 3,76 [1,95 a 6,00] | 6,07 | −2,31 [−3,66 a −1,06] |

Os intervalos externos originais são degenerados em zero por construção. Em eICU, a faixa de sensibilidade inclui zero para a diferença entre ganhos. Isso não demonstra equivalência. As estimativas são descritivas e condicionadas às gerações observadas. As rodadas ocorreram em momentos diferentes, com parâmetros de amostragem omitidos e possíveis diferenças nos padrões de inferência. Uma rodada do mini não mede sua variabilidade.

## Abstenção e cobertura

| Banco | Irrespondíveis | Recusas corretas Luna | Recusas corretas mini | Respondíveis recusadas Luna | Respondíveis recusadas mini |
|---|---:|---:|---:|---:|---:|
| MIMIC-IV | 232 | 202 | 167 | 9 | 80 |
| eICU | 588 | 439 | 234 | 68 | 13 |
| MIMIC-III | 588 | 452 | 291 | 13 | 28 |
| Total | 1.408 | 1.093 | 692 | 90 | 121 |

As recusas corretas passaram de 77,63% para 49,15%. No eICU, o mini recusou 55 respondíveis a menos, mas deixou de recusar 205 irrespondíveis em termos líquidos. Em MIMIC-IV, recusou mais respondíveis e menos irrespondíveis. D.1 não altera a decisão de tentar uma consulta. A revisão clínica independente continua futura.

## Custo, reprodução e decisão de encerramento

O [registro de uso](../experiments/2026-12-20-mini/usage.csv) contabiliza 11.923.783 tokens de entrada, incluindo 9.081.216 em cache, e 724.084 de saída. A estimativa é de **US$ 6,07** pelo [preço Standard do mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini), contra US$ 2,85 para o Luna R1 pelas tarifas históricas. A razão de 2,13 depende dos consumos e do cache observados. Não é uma comparação de faturas. O tempo de geração mediano por conjunto ficou entre 1,15 e 1,55 s no mini. A primeira centena usou 16 trabalhadores, o restante 48. Oito trabalhadores pontuaram localmente. A carga do computador pode afetar tempos limite.

**Encerramos a coleta deste artigo.** O segundo modelo preservou o formato da chamada e o provedor. Uma replicação com Gemini no Google Cloud investigaria a transferência entre provedores, com nova verificação de [saídas estruturadas](https://docs.cloud.google.com/gemini/platform/models/capabilities/control-generated-output), tratamento de recusas e autorização de dados. Não houve chamada ao Google Cloud. O estudo atual não sustenta independência de provedor, descoberta de regras institucionais ou segurança para uso assistencial. Antes da submissão faltam revisão dos autores, identificação e afiliações, condições de uso, ética e consentimento aplicáveis.
