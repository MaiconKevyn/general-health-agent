# Decisões

Uma entrada por decisão, da mais nova para a mais antiga: o que foi decidido, com que evidência e com que limite. O [diário completo até 22 de dezembro](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/docs/plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2) traz hipóteses e protocolos de cada estudo.

## 23 de dezembro de 2026 · Triagem medida

### Triagem da correção e dos valores

Coleta autorizada com teto de US$ 1,20. Três configurações nas 600 perguntas da amostra, 1.800 respostas em 947 chamadas por US$ 0,54, sem falhas. Efeito médio em saúde com intervalo de 95%:

| Contraste | EX, pontos | Recusas corretas | Decisão |
|---|---:|---:|---|
| `repair` − `h10_nodoc` | +0,37 (0,00 a 1,15) | 68 de 86 nas duas | Segue aberta |
| `h10_nodoc` − `cpt_noval` | +2,49 (−0,68 a 5,89) | −4 de 86 | Segue aberta |

**Correção.** Atende ao critério da triagem por pouco: um acerto a mais em saúde, um no BIRD e nenhuma perda. Foi acionada em 35 perguntas e mudou a consulta em seis. Dos 25 resultados vazios ou nulos que estavam errados, recuperou um. O modelo quase sempre repete a mesma consulta. O ganho possível é pequeno.

**Valores candidatos.** Repetem o padrão de B − A: mais acertos e menos recusas corretas. A queda de 4,65 pontos passa do limite de 1 ponto, e o BIRD perde quatro acertos. O intervalo inclui zero. Se a população integral confirmar, os valores saem da candidata.

**Limite.** Amostra já explorada e uma geração por condição. Nas perguntas sem valor citado, as duas configurações fazem o mesmo pedido e o efeito é zero por construção.

### Consultas idênticas recebem uma nota só

Uma consulta do SIHRD9 levou 20 s em uma execução e passou de 30 s na outra, o que criava uma perda falsa para a correção, que nem tinha sido acionada. O executor passa a dar uma única nota por consulta e pergunta. A regra foi criada depois de ver o resultado e mudou só essa nota: sem ela, a correção teria +0,12 ponto (−0,75 a 1,09). Nos três conjuntos já fechados da P9.1 o problema não ocorre em 13.547 consultas.

### Coleta integral da correção e dos valores, registrada antes dos resultados

Autorizada pelo autor com teto de US$ 2,30, com `gpt-6-luna`, nas 6.675 perguntas dos seis conjuntos.

- **Condições.** `h10_nodoc`, `repair` e `cpt_noval`. O rascunho da candidata e as descrições induzidas vêm da P9.1. São pagos só os pedidos novos: as revisões e as perguntas em que retirar os valores muda o pedido.
- **Reaproveitamento.** Uma resposta só é reaproveitada se o pedido for idêntico e da mesma pergunta. Se um rascunho da candidata não for encontrado, o executor para em vez de pagar.
- **Pontuação.** Só depois que a P9.1 fechar. A consulta da candidata recebe a nota da P9.1, para não haver duas notas para a mesma consulta.
- **Critério.** A [regra de decisão](protocolo.md#regra-de-decisão), sem mudança. A correção fica se o intervalo do ganho médio em saúde ficar acima de zero e as recusas não caírem mais de 1 ponto. Os valores ficam sob o mesmo critério, com `h10_nodoc` contra `cpt_noval`. Se o intervalo incluir zero, o componente sai.
- **Limites.** A população inclui as 600 perguntas da triagem, então não é confirmação independente. Os pedidos novos são sorteios próprios e não reaproveitam a triagem.

**Coleta concluída em 23 de dezembro, sem notas.** 20.025 respostas, 3.024 chamadas pagas, US$ 1,74 e nenhuma falha. 6.735 respostas vieram da P9.1: 6.675 rascunhos e 60 induções. As consultas da candidata são iguais às da P9.1 nas 6.675 perguntas. A correção foi acionada em 372 perguntas e mudou a consulta em 74. Retirar os valores mudou a consulta final em 2.081. A pontuação aguarda a P9.1.

## 23 de dezembro de 2026 · Revisão da reorganização

A triagem e a P9.1 seguem separadas. Preservar os pedidos e as pastas das coletas. Conferir, sem novas chamadas, os seis pares de cada contraste da triagem, as populações da RQ3 e os selos da P9.1. A média que misturava três EHR sem dicionário ao contraste de origem foi retirada. Nesse contraste, SIHRD9 é o único conjunto de saúde aplicável. A conclusão científica sobre a origem continua em aberto.

A [confirmação do voto](protocolo.md#voto-congelado) tem três arquivos de escolhas verificados antes da análise. O controle secundário e as populações exploratórias permanecem separados da decisão. As famílias das perguntas respondíveis são obrigatórias nos três EHR. A exportação só prossegue com o diário íntegro e os resultados completos.

A [trilha de exploração](exploracao.md) recupera seleção de esquema e abstenção calibrada. G.1 usa o rascunho de D.1. A revisão após execução da triagem usa H.10. A próxima decisão científica aguarda o fechamento da P9.1. Nenhuma coleta adicional foi iniciada para esta revisão.

## 22 de dezembro de 2026

### Repositório reorganizado

Cada componente virou um campo da configuração. O código novo monta os mesmos pedidos da P9.1 e chega aos mesmos SQLs finais em 90.703 conferências, sem divergência. Os avaliadores novos repetiram 740 de 740 notas em MIMIC-IV, eICU e BIRD. Spider, MIMIC-III e SIHRD9 serão conferidos quando a pontuação fechar. Os estudos anteriores ficam na tag [`paper2-pre-reorganizacao`](https://github.com/MaiconKevyn/general-health-agent/tree/paper2-pre-reorganizacao).

### CPT.NONE não precisa de coleta

Sem nenhuma descrição, o catálogo fica vazio e o pedido é idêntico ao de D.1 nas 6.675 perguntas. O contraste das descrições induzidas passa a ser H.10 sem documentação contra D.1. **Efeito:** 300 chamadas a menos. Nos três EHR, H.7 e o rascunho sem indução também repetem o pedido de D.1, o que dá três gerações do mesmo pedido em 4.741 perguntas para medir o ruído.

### Regra de voto congelada antes da confirmação

Vota-se entre gerações já pagas, sem documentação externa. Resultados iguais somam votos, erros não votam, recusa vale um voto e empate segue uma ordem fixa. A [regra](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/ablation/vote/protocol.md) foi publicada antes de abrir as notas de MIMIC-III, SIHRD9 e Spider, que servem de confirmação. BIRD, MIMIC-IV e eICU são exploratórios, porque acertos parciais já tinham sido vistos.

As escolhas foram gravadas sem ler notas. Resumos SHA-256: MIMIC-III `12dee304…90185`, Spider `f70fe646…d0f48`. SIHRD9 `7a5cfb45…c1e6b0`. No SIHRD9, a primeira tentativa caiu por uma falha interna do DuckDB, sem gravar nada, e a repetição usou um processo em vez de dois. Das 1.127 consultas distintas, 82 não executaram e não votam. **Limite:** as escolhas de MIMIC-III e Spider usaram o SQLite 3.53.4 e as notas usam o 3.50.4.

### A versão do SQLite muda notas

Das 4.500 notas de BIRD na P9.1, 108 são erros por tempo no limite de 30 s. As duas consultas que examinei terminam em cerca de 1 s no SQLite 3.53.4. O limite atinge todas as condições, mas não necessariamente por igual. **Decisão:** manter a P9.1 como está, declarar a versão no artigo e gravá-la em toda coleta nova.

### RQ2 encerrada

Perfil das colunas (H.4 − D.1) ganhou 20 e perdeu 15 em saúde na amostra, com duas recusas corretas a menos. Fora da candidata. Cobertura de junções (F.4 − F.3) só foi medida no SIHRD9, com três ganhos e quatro perdas. Suspensa, sem as 500 gerações restantes.

### RQ1 na amostra

Instruções de saída somaram 33 acertos e cinco recusas corretas em saúde. Grafia somou cinco acertos, sem chamada extra. As duas ficam. Valores candidatos somaram nove acertos e perderam 11 recusas corretas. Em aberto até a medição sem valores. [Relatório](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/ablation/components/rq1.md).

### Revisão com citação fora da candidata

Sem dicionário, H.14 não mudou nenhum acerto em relação a H.10. Com dicionário, somou sete acertos no SIHRD9, mas não superou H.7, que apenas acrescenta o dicionário à base. O resultado negativo vai para o artigo.

### Alternativas descartadas

H.20 (sondas locais) não alterou nenhuma previsão em 40 revisões. H.21 (escolha entre duas consultas) somou um acerto em 314. Nenhuma entra na candidata.
