# Investigation-v3 · Detecção de erros compartilhados

**Fase A encerrada em 23 de dezembro de 2026.** Com as mesmas 70 vagas de revisão em saúde, a v3 encaminhou 33 dos 97 erros compartilhados. O controle estrutural encaminhou 31 e a H.21 encaminhou 27. A v3 expôs 28 decisões corretas da v1, ante 31 na H.21. Cumpriu o critério de triagem para discutir a fase B. Os empates no corte e o resultado conjunto dos seis conjuntos de desenvolvimento limitam essa evidência. A fase B permanece sem autorização. Nenhuma resposta mudou.

[Protocolo congelado antes das chamadas](https://github.com/MaiconKevyn/general-health-agent/blob/4b35ac87fe579d555706311c0c99cf231f2e6241/docs/investigation-v3a.md) · [Código da pontuação antes do vínculo às notas](https://github.com/MaiconKevyn/general-health-agent/tree/20f2c04deb2fac0922ad488cc1d4acee26f73dd7/ablation) · [Reprodução](../../docs/protocolo.md#detecção-de-erros-compartilhados-na-fase-a)

## Qual era o alvo?

Uma pergunta respondível em que nenhum dos dois resultados históricos, H.14 sem documentação e D.1, foi aceito pelo avaliador. Esse alvo inclui erros SQL e recusas indevidas. Todas as perguntas, inclusive as irrespondíveis, concorreram pelas vagas antes do vínculo com as notas. A H.21 priorizava divergências para escolher entre consultas. Aqui usamos seu encaminhamento como referência histórica de cobertura.

Luna interpretou cada pergunta usando apenas nomes do esquema declarado, dialeto e relógio disponível. O controle comparou os requisitos extraídos com as estruturas dos dois SQLs. A v3 usou os mesmos requisitos e acrescentou verificações agregadas locais de até 4.096 linhas de entrada. Ambos ordenaram as perguntas pelo risco da alternativa menos suspeita, em seguida pela soma e pelo desempate fixado no protocolo. A revisão não recebeu notas ou identificadores de perguntas.

## Comparação principal em saúde

| Método | Erros detectados | Precisão na fila | Cobertura dos 97 | Dos 70 antes excluídos | Falsos positivos | Acertos da v1 expostos |
|---|---:|---:|---:|---:|---:|---:|
| H.21 | 27 | 38,6% | 27,8% | 0 | 43 | 31 |
| Controle estrutural | 31 | 44,3% | 32,0% | 19 | 39 | 32 |
| v3 com observações | 33 | 47,1% | 34,0% | 20 | 37 | 28 |

Dos 37 falsos positivos da v3, em 26 ambas as alternativas já acertavam. Outros cinco tinham uma alternativa correta e seis eram irrespondíveis. Um falso positivo é um encaminhamento fora do alvo. Um acerto exposto é uma decisão correta da v1 que entraria na fila. Nenhum método encaminhou uma das 68 recusas corretas da v1. A v1 conserva 204 acertos em 314 respondíveis de saúde e 68 recusas corretas em 86 irrespondíveis. Não medimos melhoria em EX.

### Onde estão os vinte erros novos?

- Dos 59 erros fora da revisão com resultados iguais ou SQL idêntico, a v3 encontrou 18. Foram 17 entre 58 pares com resultados iguais e um no par com SQL idêntico.
- Dos três erros compartilhados com falha local de execução, encontrou dois. Deixou de fora os sete com abstenção e o caso estruturalmente não classificado.
- Dos 27 erros já encaminhados pela H.21, manteve 13 e deixou de fora 14. O saldo foi de seis detecções adicionais. Ao todo, 64 erros de saúde permaneceram fora da fila.

### Quanto acrescentou a observação?

O controle já recuperava 19 dos 70 erros antes excluídos. A v3 e o controle coincidiram em 63 das 70 vagas. Entre as sete entradas novas da v3 havia três erros compartilhados. Entre as sete saídas havia um. O saldo foi de mais dois erros detectados e quatro decisões corretas a menos em risco.

Na [inspeção retrospectiva dos sinais](signals.csv), os testes mudaram a pontuação de 40 perguntas de saúde. Três entradas novas na fila apresentavam ausência de linhas após filtros e quatro apresentavam variação em campo omitido. Essas entradas continham dois e um erros compartilhados, respectivamente. Um conjunto vazio pode ser correto. Observar variação não estabelece o significado do campo.

| Saúde | Erros existentes | H.21 | Controle | v3 | Vagas v3 | Antes excluídos que a v3 encontrou |
|---|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 44 | 18 | 18 | 19 | 30 | 8 |
| MIMIC-IV | 11 | 2 | 3 | 3 | 13 | 3 |
| eICU | 21 | 6 | 3 | 3 | 11 | 1 |
| MIMIC-III | 21 | 1 | 7 | 8 | 16 | 8 |

As vagas foram distribuídas por prioridade entre as 400 perguntas. MIMIC-III respondeu por sete detecções adicionais frente à H.21. O eICU perdeu três. Essa variação não permite inferir vantagem uniforme entre bancos.

## Sensibilidade e seis conjuntos

A v3 tinha 60 perguntas acima do corte de saúde e 42 empatadas pelas últimas dez vagas. Entre as empatadas, 14 eram alvos. Desempates possíveis permitiriam de 29 a 39 detecções, com média de 32,33 sob sorteio uniforme. Para o controle, os limites são 25 e 41, com média de 31,33. Esses limites descrevem o desempate. Não são intervalos de confiança. No alerta absoluto de três pontos nos dois lados, a v3 detectou 19 erros em 44 alertas e o controle, 14 em 35.

Com uma nova ordenação conjunta das 600 perguntas e 89 vagas, a v3 e o controle localizaram **34 de 157** erros cada, ante 31 da H.21. As respectivas contagens de decisões corretas expostas foram 47, 46 e 40. A v3 detectou 16 erros no SIHRD9, três no MIMIC-IV, três no eICU, sete no MIMIC-III, dois no Spider e três no BIRD. As duas ordenações têm limites diferentes e não são aditivas.

A amostra já orientou o desenho, houve apenas uma geração por pergunta e a interpretação do esquema pode falhar. A triagem não comprova transferência, equivalência semântica ou validade clínica. D.1 permanece a referência científica.

## Reuso, falhas e custo

Reutilizamos os pares, a ordem, as rotas e os [desfechos históricos](../outcomes/investigation.csv). Os planos da v1 continham informações sobre as consultas, incompatíveis com a interpretação independente. As 600 interpretações de gpt-6-luna foram compartilhadas entre os dois braços. Não houve chamadas de correção nem entregas sem confirmação.

- Foram aceitos 585 planos. Doze respostas atingiram o limite de saída e três não passaram na validação. Os 15 casos receberam prioridade mínima nos dois braços. Oito eram alvos, dois deles em saúde.
- Das 664 solicitações locais, 107 reutilizaram uma verificação idêntica. Das 557 verificações distintas, 541 terminaram com sucesso e 16 falharam. Houve oito interrupções do DuckDB, cinco erros operacionais do SQLite e três rejeições de consulta. Conservaram-se os sinais estruturais quando não havia observação disponível. Pelo menos uma verificação teve sucesso em 353 perguntas, 211 delas em saúde.
- Foram registrados 522.642 tokens de entrada e 329.943 de saída, com custo incremental estimado de **US$ 0,22062185** dentro do teto de US$ 0,45. As 400 perguntas de saúde custaram US$ 0,15422370, cerca de US$ 0,00467 por erro localizado pela v3. O processamento local e a geração histórica estão excluídos. As duas políticas compartilham todo o custo do modelo.

[Posições e prioridades](positions.csv) · [Métricas por conjunto](metrics.csv) · [Rotas da H.21](routes.csv) · [Trocas pareadas](paired.csv) · [Empates](cutoffs.csv) · [Consumo e falhas](usage.csv)

A posição é ordinal dentro da amostra. O desempate público registra apenas a ordem relativa dos pedidos. A coluna de rotas é usada na análise posterior. Registros privados preservam os pedidos, verificações e decisões.

| Registro | SHA-256 |
|---|---|
| Auditoria | `2c981bad9c38057ccecabb114d29cdd916aa170a75a828e8adee18d20b94b788` |
| Geração | `2d7f692e56ee922b9c1e1ae6d1d6d9d06d45785ab46edf4b3c776f69f03c98d4` |
| Diagnósticos antes das notas | `c200ac833999fed80fb9cd96a1c72979b5a8832b16091a8f7e4a6c8f3148453d` |
