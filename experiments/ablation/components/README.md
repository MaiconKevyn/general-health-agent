# Ablação por componente · Paper 2

[Valores e saída · RQ1](rq1.md) · [Decisão do catálogo · H.10 sem documentação](catalog.md) · [Comparação direta](catalog.csv)

**Combinação final em aberto** — Qual combinação comum aos bancos melhora o SQL em saúde com pouca configuração local? Primeiro medir a contribuição de cada mecanismo. Depois retirar um componente por vez da combinação escolhida.

**[Efeitos por conjunto](effects.md)** · [Pares e recusas](matrix.csv) · [Interações](interactions.csv) · [Literatura e adaptações](../../../docs/revisao-literatura-paper-2.md#componentes-que-podemos-isolar) · [Decisões e custos](../../../docs/plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2)

## Protocolo ativo

Uma passagem com **gpt-6-luna** por condição aplicável e conjunto, nas [mesmas posições e estratos](../../2026-12-21-samples/README.md). Cada variante recebe os mesmos 100 casos por conjunto. Reusar a observação elegível antes de gerar. Um componente pode fazer várias chamadas internas. Nunca escolher entre repetições pelo desempenho. Nenhuma coleta está implícita nesta matriz.

| Conjunto | Respondíveis | Irrespondíveis | Recorte fixo |
|---|---:|---:|---|
| SIHRD9 v3.2 · DuckDB | 100 | 0 | 25 por dificuldade, primeiras 50 preservadas |
| EHRSQL 2024 · MIMIC-IV | 80 | 20 | validação |
| EHRSQL · eICU | 67 | 33 | teste |
| EHRSQL · MIMIC-III | 67 | 33 | teste |
| Spider dev | 100 | 0 | 25 por dificuldade, 19 bancos |
| BIRD Mini-Dev | 100 | 0 | 2 simples, 6 moderadas, 92 difíceis |
| **Total** | **514** | **86** | **600 perguntas, 314 respondíveis em saúde** |

Os cinco últimos conjuntos usam SQLite. SIHRD9, Spider e BIRD têm documentação de tipos diferentes. Os três EHR não têm documentação externa, portanto H.14 já equivale ao braço sem documentação. A seleção estratificada e o prefixo do SIHRD9 limitam a extrapolação. Todos os conjuntos já orientaram decisões de desenvolvimento.

## O que conseguimos medir

Das **17 comparações v2**, 15 têm todos os conjuntos aplicáveis, uma tem parte e uma aguarda Luna. Cada célula é um contraste em um conjunto. Há **67 de 78** células com desfechos pareados. A direção é sempre intervenção menos controle. Uma comparação de sistemas pode mudar vários mecanismos juntos.

| RQ e componente | Intervenção − controle | Disponíveis | Interpretação ou lacuna |
|---|---|---:|---|
| 1 · Valores | B − A | 6/6 | +9 acertos em saúde, −11 recusas corretas |
| 1 · Saída | C.3 − B | 6/6 | +33 acertos em saúde, −4 no SIHRD9 |
| 1 · Grafia | D.1 − C.3 | 6/6 | +5 acertos em saúde no mesmo SQL de entrada. Nenhuma edição no SIHRD9 |
| 2 · Perfil | H.4 − D.1 | 6/6 | Mantém candidatos. H.4 repete a intervenção E.1 no SIHRD9 com outra geração |
| 2 · Relações | F.4 − F.3 | 1/6 | Cobertura e multiplicação nos joins. Só medido no SIHRD9 |
| 3 · Descrições simples | H.8 − H.7 | 3/3 | Induzidas contra externas em bases documentadas |
| 3 · Documentação no rascunho | H.10 − H.10 sem doc. | 3/3 | Retirada antes de indexar |
| 3 · Documentação na cadeia | H.14 − H.14 sem doc. | 3/3 | Inclui mudança nas edições permitidas |
| 3 · Indução | H.14 − H.14 sem indução | 6/6 | Mantém as outras fontes disponíveis |
| 3 · Origem | H.14 sem doc. − H.14 sem indução | 3/3 | Troca a fonte de descrição |
| 4 · Compilação | G.1 − D.1 | 0/6 | EXPLAIN e até um reparo, histórico com Qwen |
| 4 · Revisão | H.14 − H.10 | 6/6 | Mesmo rascunho |
| 4 · Alternativas | H.14 − H.13 | 6/6 | Relações e ampliação do conjunto de alternativas juntas |
| 4 · Revisão sem doc. | H.14 sem doc. − H.10 sem doc. | 3/3 | Mesmo rascunho restrito |
| 5 · Sistema sem doc. | H.14 sem doc. − D.1 | 3/3 | Fontes documentadas com máscara |
| 5 · Sistema nos EHR | H.14 − D.1 | 3/3 | Esquemas originalmente sem dicionário |
| 5 · Sistema completo | H.14 − D.1 | 3/3 | Com documentação disponível |

Os [contrastes registrados](../v2/contrasts.csv) têm `family=v2`. As **154 células exploratórias** ajudam a decompor instruções (B.1–C.3), descoberta (E/F), planejamento (H.1–H.6, H.9, H.16–H.17), descrições simples, revisão (H.11–H.19), sondagem e seleção (H.20–H.21). As comparações E/F restritas ao SIHRD9 não demonstram transferência. Consulte as [definições](../v1/variants.csv), [máscaras](../v2/README.md) e o [seletor](../h21/README.md). Não somar efeitos nem tratar as células como observações independentes.

## O que os resultados sugerem

- **Sistema sem documentação.** Em saúde, 202/314 contra 193/314 de D.1, com 24 ganhos e 15 perdas. A média dos quatro deltas de EX é +2,93 pontos percentuais e a média sem SIHRD9 é +2,90. Recusas corretas passaram de 67 para 68 em 86. Em BIRD há perda de 6 pontos. O resultado agregado esconde essa regressão.
- **Revisão.** No SIHRD9, (71 − 64) − (54 − 54) = +7 pontos para a interação documentação × revisão. Nos demais conjuntos documentados, zero. H.7 sozinha chega a 72/100 no SIHRD9. O ganho sobre D.1 não basta para preferir a cadeia mais cara.
- **Candidata sem documentação.** Priorizar o rascunho de H.10 sem documentação (H.10 original nos EHR) como alternativa à cadeia revisada. A revisão sem documentação teve zero ganhos e zero perdas de EX nos seis conjuntos, com as mesmas recusas corretas nos EHR. Isso permite testar se a cadeia mais curta mantém o desempenho a menor custo. Comparar também com H.8 e D.1 antes de escolher.
- **Instruções.** No desenho projeção × ranking, C.3 − C.1 − C.2 + B.1 vale +8,75 pontos no MIMIC-IV e −7,46 no eICU. Os sinais opostos motivam testar componentes juntos. Os dois fatoriais em [interactions.csv](interactions.csv) são descritivos, com uma observação histórica por braço e item.

## RQ2 · Perfis e relações

Os [resultados por braço](../../2026-12-21-h456/metrics.csv) dão 276/514 em F.3 (53,70%) e 327/514 em D.1 (63,62%). F.3 supera D.1 no próprio SIHRD9, 60 contra 51. Nesse conjunto F.4 teve três ganhos e quatro perdas contra F.3. Não extrapolar um saldo de −1 para os demais esquemas. Os cinco pares SQLite têm retorno incerto para a escolha da candidata, que usa outro gerador. A comparação permanece cadastrada e inconclusiva.

Nos quatro conjuntos de saúde, H.4 contra D.1 teve 20 ganhos e 15 perdas, com média de +1,50 p.p. por conjunto (+1,00 sem SIHRD9). As recusas corretas caíram de 67 para 65 em 86. Nos respondíveis houve cinco falhas em H.4 e quatro em D.1. Spider ganhou um acerto líquido e BIRD perdeu um. Não promover uma etapa separada de perfil por esse resultado. O perfil usado na indução de H.10 é parte de outra cadeia.

## Fila de execução e implementação

| Ordem | Já existe? | Trabalho na amostra | Custo incremental em chamadas ao modelo |
|---|---|---|---|
| 0 · Integridade | Resultados históricos | Concluída pelo lote original de C.3 e D.1 do SIHRD9, sem P9.1 | 0 |
| 1 · Valores e saída | A e B no executor | [Concluída](rq1.md) com 100 posições no SIHRD9 | 200 gerações, US$ 0,087 estimados |
| 2 · Relacionamentos | F.4 no executor | Suspensa nos cinco SQLite. Preservar as lacunas e retirar a alegação de transferência das relações | 0 na fila ativa, 500 gerações retiradas |
| 3 · Compilação | G.1 no executor | Aplicar ao mesmo C.3 bruto de D.1 nos seis conjuntos. Validar dialeto, erro de compilação e limite de um reparo | 600 verificações locais, 0–600 reparos |
| 4 · Indução antes de revisar | **CPT.NI a implementar** | Expor e avaliar o estágio interno `h14_noind/draft` como H.10 sem indução, preservando a validação de literais. Examinar os seis conjuntos | 0 se os rascunhos e contratos forem recuperáveis |
| 5 · Interação das fontes | **CPT.NONE a implementar** | Retirar documentação e indução antes do catálogo. Salvar rascunho e revisão do mesmo SQL em SIHRD9, Spider e BIRD. Nos EHR reutilizar CPT.NI e H.14 sem indução | 300 gerações e até 300 revisões |
| 6 · Combinação final | **Controles a implementar** | Fixar a configuração e retirar um componente por vez. CPT.NOVAL retira candidatos do rascunho sem documentação, mantendo as outras fontes. CPT.NOGROUND desliga só o ajuste local no mesmo SQL. Manter o restante da cadeia e medir o resultado final | Até 600 rascunhos por mudança de entrada, mais revisões acionadas. Pós-processamento final local custa zero chamadas |

Os quatro controles CPT fazem parte do escopo fechado. A implementação continua pendente. A ordem 3 começa com a auditoria dos rascunhos e pode exigir **até 600 reparos** se todos os controles coincidirem. Nenhuma chamada autorizada por esta fila. O custo em dólares depende dos tokens e do cache. Se faltar o SQL original ou mudar o contrato, bloquear o par, registrar a lacuna e reorçar antes da coleta. A revisão pode ficar sem edição admissível na ausência de definições. Esse comportamento faz parte da intervenção.

**Fatorial de fontes.** Em cada etapa (rascunho e resultado final) calcular ambas − só documentação − só indução + nenhuma. O contraste usa a mesma base do catálogo. D.1 muda o contexto e não substitui a célula sem fontes. O agente nunca recebe gabaritos, IDs, estratos, decisões anteriores do avaliador ou regras específicas de um banco.

## Como decidir

Usar EX sobre as respondíveis com falhas e recusas indevidas no denominador. Divulgar ganhos, perdas, recusas corretas, tentativas, falhas, cobertura, projeção estrita no SIHRD9, chamadas, tokens, latência e esforço humano. O CSV cobre os desfechos pareados. Consultar os relatórios originais para as métricas operacionais disponíveis. EX não atesta equivalência semântica nem validade clínica.

Critério de seleção para desenvolvimento. Comparar a configuração comum a D.1 e à melhor alternativa simples sob o mesmo acesso (H.8 sem documentação, H.7 ou H.8 com documentação). Exigir saldo médio positivo nos quatro conjuntos de saúde e nos três EHR, publicar o pior delta e investigar toda queda de recusas corretas por conjunto antes de promover. Entre alternativas empatadas, preferir a de menor custo e menor configuração. Retirar cada componente da finalista e repetir o contraste nas mesmas posições, sem escolher uma variante diferente por banco. Se a contribuição não persistir, preferir a cadeia simples. A seleção na amostra é exploratória. A confirmação requer um esquema e famílias inéditos.

## Verificação sem inferência

Na raiz do projeto, execute `python3 -S -m research.component_ablation`. O [verificador](../../../research/component_ablation.py) confere os recibos e reconstrói o painel de efeitos e os dois CSV em memória. Use `--write` apenas para atualizá-los após revisão das entradas. Ele não acessa bancos, APIs ou previsões privadas.

O [registro por pergunta](../v2/luna-sample/paired.csv) e a [cadeia histórica](../h21/paired.csv) remontam aos [controles originais](../../2026-12-21-h456/controls.csv). `observed_control` registra C.3r quando D.1 usou essa geração e `draft` identifica o rascunho de H.3. No SIHRD9 o [importador antigo](../../../research/h456_controls.py) atribuiu a saída de D.1 a C.3. O [importador da RQ1](../../../research/rq1_sihrd9.py) recupera a geração original e confere os pares antes da inclusão na matriz. Células pendentes ficam sem números. Recusas ficam vazias onde não há irrespondíveis. Os pares são históricos e podem envolver lotes de datas diferentes. A amostra não estima a variabilidade entre gerações.

Para importar novos pares, exigir identidade de posição, fotografia, pergunta, modelo, instruções comuns, adaptador, avaliação, fontes autorizadas e geração compartilhada quando exigida. Registrar origem e hashes. Não completar com outra repetição, misturar Qwen com Luna ou acrescentar novamente os 600 casos de P9.1. Preservar o relatório histórico separadamente.
