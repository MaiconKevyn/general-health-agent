# Seleção integral contra D.1

**Decisão de 23 de dezembro de 2026.** Manter D.1 como referência. A combinação `selected-v1` recusou corretamente mais perguntas, mas não demonstrou o ganho médio de acurácia de execução (EX) exigido pelo [protocolo anterior às notas](https://github.com/MaiconKevyn/general-health-agent/blob/07819f4b2feb1756339e6533265104d2bc93590f/docs/decisoes.md). A comparação não estabelece superioridade de D.1 nem equivalência entre as duas configurações.

## Comparação pareada

A D.1 da [P9.1](../p91/README.md) aplica instruções de saída e validação local de grafia ao rascunho de C.3 com candidatos de valores. O rascunho da seleção (`selected-draft`) retira os candidatos e mantém a grafia. A seleção completa (`selected-v1`) pode revisar esse mesmo rascunho uma vez após erro SQL, resultado vazio ou composto apenas de nulos. Nenhuma condição usa documentação externa ou catálogo induzido.

A tabela mostra acertos nas respondíveis. Ganhos e perdas comparam a seleção final com D.1 por pergunta. A última coluna registra recusas corretas, de D.1 para a seleção final. O traço indica ausência de irrespondíveis.

| Conjunto | Respondíveis | D.1 | Rascunho | Final | Ganhos | Perdas | Recusas corretas |
|---|---:|---:|---:|---:|---:|---:|---|
| SIHRD9 | 400 | 261 | 255 | 256 | 6 | 11 | — |
| MIMIC-IV | 931 | 712 | 696 | 701 | 37 | 48 | 200 → 204 de 232 |
| eICU | 1.204 | 702 | 722 | 725 | 43 | 20 | 435 → 455 de 588 |
| MIMIC-III | 1.198 | 746 | 727 | 729 | 35 | 52 | 455 → 463 de 588 |
| **Saúde** | **3.733** | **2.421** | **2.400** | **2.411** | **121** | **131** | **1.090 → 1.122 de 1.408** |
| Spider | 1.034 | 800 | 821 | 822 | 30 | 8 | — |
| BIRD | 500 | 231 | 217 | 222 | 29 | 38 | — |

O saldo dos seis conjuntos foi de três acertos a mais em 5.267 respondíveis. Spider contribuiu com 22, BIRD perdeu nove e saúde perdeu dez. Em saúde, apenas eICU melhorou em EX. As recusas corretas aumentaram em todos os três EHR. Houve 44 ganhos e 12 perdas, reduzindo as tentativas em irrespondíveis de 318 para 286.

## Critério e diagnóstico

A decisão usa a média das diferenças de EX, com peso igual para cada conjunto de saúde. Por isso o efeito principal difere do saldo de dez acertos dividido por 3.733. Os intervalos de 95% vêm de 10.000 reamostragens pareadas, por família em cada EHR e por pergunta no SIHRD9. As recusas corretas usam todas as 1.408 irrespondíveis agrupadas.

| Comparação | Efeito em EX, p.p. | IC de 95%, p.p. | Recusas corretas, p.p. |
|---|---:|---:|---:|
| Final − D.1, quatro conjuntos de saúde | −0,49 | −1,47 a +0,46 | +2,27 |
| Final − D.1, sem SIHRD9 | −0,23 | −1,32 a +0,87 | +2,27 |
| Rascunho − D.1, saúde | −0,79 | −1,76 a +0,15 | +2,20 |
| Final − rascunho, saúde | +0,30 | +0,12 a +0,52 | +0,07 |

- **Remoção dos candidatos.** O rascunho ganhou 113 acertos e perdeu 134 em saúde. Ganhou 31 recusas corretas líquidas. Quando o pedido mudou, houve outra geração. O contraste inclui essa variação.
- **Revisão do mesmo rascunho.** Recuperou 11 acertos e uma recusa correta em saúde, sem perder acertos. Nos seis conjuntos, alterou 84 consultas em 452 revisões e corrigiu 18 das 413 decisões iniciais erradas revisadas. Este resultado não mede a revisão sobre D.1 com candidatos.
- **Recusas indevidas e falhas.** Em saúde, as recusas indevidas foram 77 em D.1, 86 no rascunho e 87 na seleção final. As falhas de execução ou avaliação foram 58, 65 e 50, respectivamente, incluindo uma irrespondível em cada condição. Nos seis conjuntos foram 76, 85 e 63 falhas. Nas respondíveis, falhas e recusas indevidas contam como erro.
- **Limite.** Uma passagem por condição com Luna. Os seis conjuntos já influenciaram o desenvolvimento. O intervalo não mede a variação entre gerações. Aceitação pelo avaliador não estabelece equivalência semântica, validade clínica ou transferência para um hospital inédito.

## Custo incremental e conferência

A [contabilidade por conjunto](usage.csv) registra 4.023 rascunhos de C.3 e 99 de CPT.NOVAL com a mesma pergunta e pedido idêntico. As 6.675 previsões e notas de D.1 vieram da P9.1. As 3.005 chamadas adicionais com `gpt-6-luna` tiveram resposta confirmada. Os 2.553 novos rascunhos custaram US$ 1,2590 e as 452 revisões, US$ 0,2290. O custo estimado pelos tokens foi **US$ 1,4881** de um teto de US$ 2,00. Esse é o custo adicional da comparação com reuso. A mediana por chamada nova foi de 3,67 s e o percentil 95 de 11,83 s, incluindo espera local.

Em 20.025 notas, 16.252 vieram da P9.1, 248 da coleta anterior, 1.708 repetiram uma nota da própria comparação e 1.817 precisaram de avaliação local. A identidade da nota exige a mesma posição, consulta e marca de invalidez. A reconstrução a partir do diário coincidiu byte a byte com os [desfechos públicos](../outcomes/selection.csv). A publicação não inclui perguntas, consultas ou linhas dos bancos.

Para conferir os [pares](../contrasts.csv), [efeitos](../effects.csv) e o painel, use `python3 -S -m ablation.report`. As linhas desta coleta usam `run=selection`. Com os diários privados, o [procedimento de auditoria](../../docs/protocolo.md#comparação-integral-da-seleção) também confere a origem das respostas, os gatilhos de revisão e o custo.
