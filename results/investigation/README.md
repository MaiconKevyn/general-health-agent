# O que mudou quando Luna pôde investigar?

**Triagem de 23 de dezembro de 2026.** Nas quatro bases de saúde, a investigação recuperou dois acertos e perdeu um frente ao controle com o mesmo plano. A média das diferenças de acurácia de execução (EX) foi **+0,31 ponto percentual** (IC de 95% de −0,69 a +1,44). O saldo permite manter a hipótese em aberto. A amostra não demonstra uma vantagem consistente para incorporar o componente. D.1 continua como referência.

[Protocolo anterior às chamadas](https://github.com/MaiconKevyn/general-health-agent/blob/5f4e9dd98b1fd68c5d446bc476c18813e5bd11cf/docs/investigation-v1.md) · [Pares](../outcomes/investigation.csv) · [Cobertura](coverage.csv) · [Testes locais](probes.csv) · [Custo](usage.csv) · [Reprodução](../../docs/protocolo.md#investigação-dinâmica-nos-pares-históricos)

## Comparação pareada

Reutilizamos os dois SQLs, a ordem aleatória e a seleção de casos da [H.21 histórica](https://github.com/MaiconKevyn/general-health-agent/tree/77a579bc9ad3cceda5bd60b1c52e5c48109500f8/experiments/ablation/h21). A referência para empate foi H.14 sem documentação. As duas decisões receberam a mesma hipótese e os mesmos campos escolhidos por Luna. Apenas uma recebeu o sinal observado. As chamadas foram independentes e o controle foi solicitado primeiro. A comparação mede o valor adicional de mostrar a observação depois de planejar o teste. Nenhum braço podia escrever uma terceira consulta.

Esta tabela conta acertos entre respondíveis. G e P são ganhos e perdas de investigation-v1 frente ao controle. A coluna Pares inclui as divergências encaminhadas ao juiz, inclusive duas irrespondíveis. As outras 511 perguntas conservaram a saída da base em ambos os braços.

| Conjunto | Respondíveis | Pares | D.1 | H.14 sem doc. | H.21 | Controle | Com observação | G | P |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 100 | 29 | 51 | 54 | 54 | 54 | 55 | 1 | 0 |
| MIMIC-IV | 80 | 16 | 63 | 64 | 65 | 65 | 64 | 0 | 1 |
| eICU | 67 | 14 | 40 | 42 | 44 | 44 | 44 | 0 | 0 |
| MIMIC-III | 67 | 11 | 39 | 42 | 40 | 40 | 41 | 1 | 0 |
| **Saúde** | **314** | **70** | **193** | **202** | **203** | **203** | **204** | **2** | **1** |
| Spider | 100 | 4 | 79 | 80 | 79 | 79 | 79 | 0 | 0 |
| BIRD | 100 | 15 | 55 | 49 | 53 | 54 | 54 | 0 | 0 |
| **Seis conjuntos** | **514** | **89** | **327** | **331** | **335** | **336** | **337** | **2** | **1** |

O cálculo principal dá peso igual a cada conjunto de saúde e usa 10.000 reamostragens pareadas por família nos três EHR e por pergunta no SIHRD9. A diferença entre os dois totais de saúde é um acerto em 314. Nos três EHR houve um ganho e uma perda. Uma passagem por condição não permite atribuir uma troca individual à observação com segurança.

Nos dois braços houve 68 recusas corretas em 86 irrespondíveis e 18 tentativas. Entre as respondíveis houve 13 recusas indevidas e seis falhas de SQL, das quais sete recusas e duas falhas em saúde. As mesmas falhas já existiam na base. A regra de encaminhamento conserva as recusas e só compara SQLs executáveis. Por desenho, esta triagem não testa melhora na abstenção.

## Onde a informação poderia ajudar

- **Disponibilidade.** Das 89 investigações, 87 concluíram. Duas esgotaram o limite de 30 segundos, uma em eICU e uma em SIHRD9. As duas permaneceram na análise. Em 33 testes todas as contagens ficaram abaixo de cinco e foram ocultadas. Nos demais 54 pelo menos uma faixa foi informada. A supressão também cobre zero e não equivale à ausência de informação.
- **Limite da escolha.** Das 68 divergências respondíveis de saúde, 27 não tinham nenhuma opção aceita, sete tinham duas e só 34 tinham exatamente uma. Nessas 34, o controle escolheu a opção aceita em 23 e o braço com observação em 24. Nos 27 erros compartilhados, nem um seletor perfeito poderia recuperar um acerto.
- **Escolhas.** Cada braço escolheu D.1 em 25 dos 89 pares. Os SQLs escolhidos diferiram entre os braços em oito perguntas. Cinco trocaram uma resposta incorreta por outra incorreta. A comparação de filtros em SIHRD9 registrou um ganho. As verificações de junção registraram um ganho em MIMIC-III e uma perda em MIMIC-IV. Na perda, todas as contagens estavam ocultas. As categorias foram escolhidas pelo modelo e não foram sorteadas. Os resultados não demonstram superioridade de uma ferramenta.
- **Comparadores secundários.** Contra D.1, a configuração completa ganhou 20 e perdeu nove acertos em saúde (+3,55 pontos em média, IC de +0,08 a +7,15). Dez dos 11 acertos líquidos já apareciam no controle. O ganho frente a D.1 inclui outra candidata e o processo de seleção. Contra H.21, a investigação ganhou três e perdeu dois (+0,31 ponto, IC de −1,13 a +1,85). O controle histórico não recebeu o plano compartilhado.

## Custo, integridade e limites

Usamos `gpt-6-luna` padrão em 267 chamadas confirmadas, 89 por etapa. O planejamento custou US$ 0,035184375, o controle US$ 0,025339550 e a decisão com observação US$ 0,027566725. O adicional estimado por tokens foi **US$ 0,088090650** ante o limite de US$ 0,25. A latência mediana por chamada foi 3,46 s e o percentil 95 foi 8,00 s. A execução local das investigações acumulou 168,09 s, com paralelismo. O custo de uma implantação desde o início incluiria gerar as candidatas.

O verificador conferiu o selo do diário histórico, a ordem dos lados, os pedidos, os retornos e o custo. As 1.200 notas dos braços novos vieram da consulta histórica efetivamente escolhida. A reconstrução inclui os três comparadores, totalizando 3.000 registros. O campo `refused` segue o arquivo histórico e marca recusas corretas. Para recusas indevidas, usar `status` igual a `missed` ou `abstained`. Em `probes.csv`, a linha `all` de cada conjunto já soma as ferramentas.

- Auditoria prévia `11b9073a00d05115c25a1b57722192a6286e7607b33fd6ef8e55fcd15425c646`
- Selo de geração `6d181808c37f5359c5e2c6a1142cd5e50646a1568c625283a426504a8fe1a18c`

A amostra contém 34 bancos conhecidos e foi usada no desenvolvimento. A concordância com o resultado de referência não estabelece equivalência semântica, validade clínica ou transferência para uma instituição inédita. A P9.1 não foi ampliada.
