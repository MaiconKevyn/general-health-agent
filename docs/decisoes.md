# Decisões

Uma entrada por decisão, da mais nova para a mais antiga: o que foi decidido, com que evidência e com que limite. O [diário completo até 22 de dezembro](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/docs/plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2) traz hipóteses e protocolos de cada estudo.

## 23 de dezembro de 2026 · Encerramento da correção seletiva

**RQ4.** A [fase B](../results/protection/README.md) reutilizou as prioridades da fase A. Em saúde, as duas filas encaminharam exatamente as mesmas propostas executáveis. A proteção impediu todos os ganhos e todas as perdas do controle permissivo. As correções úteis e as regressões ocorreram em pares que concordavam na execução.

**Decisão.** Encerrar a configuração e conservar o código para reprodução. O protegido falhou no critério de recuperação e o permissivo perdeu acertos. A fase A permanece um resultado de detecção. Nenhuma nova coleta autorizada. D.1 continua como referência e a escolha de uma fonte de saúde inédita com avaliação independente continua em planejamento para RQ5.

## 23 de dezembro de 2026 · Fase B antes das chamadas

**RQ4.** [Protocolo de correção seletiva](investigation-v3b.md). Recuperar erros compartilhados por H.14 sem documentação e D.1 preservando a resposta da v1 nos demais casos. Contrastar proteção com aceitação permissiva e fila observada com fila estrutural. Nas 600 posições da H.21, usar a união das duas ordenações em saúde e no conjunto completo. Exigir recuperação, saldo médio positivo de EX, nenhuma perda de acerto em saúde e recusas corretas preservadas. Uma proposta compartilhada por posição selecionada. Estimativa de US$ 0,06 a 0,10 com Luna, teto de US$ 0,15. Somente a triagem está autorizada.

## 23 de dezembro de 2026 · V3 atende ao critério de detecção em saúde

**RQ4.** A [fase A com Luna](../results/detection/README.md) encontrou mais erros compartilhados que os dois comparadores em saúde, expondo menos acertos da v1 que a H.21. O controle estrutural já recuperava a maioria dos casos novos. A diferença depende do desempate. A fila conjunta dos seis conjuntos mostrou empate com o controle e maior exposição de acertos que a H.21.

**Decisão.** Encerrar a fase A com resultado favorável para discutir a hipótese de correção. Manter a detecção experimental e D.1 como referência. Nenhuma resposta foi corrigida. A fase B não está autorizada. O teste em fonte inédita continua pendente.

## 23 de dezembro de 2026 · Fase A da v3 antes das chamadas

**RQ4.** [Protocolo de detecção](investigation-v3a.md). Hipótese de que observar os dados após interpretar a pergunta independentemente aumente a cobertura de erros compartilhados frente ao controle estrutural e à H.21. Mesmas 600 perguntas e 70 vagas de revisão em saúde. Exigir mais detecções que os dois comparadores sem aumentar a exposição de decisões corretas da v1 frente à H.21. Custo previsto de US$ 0,24 a 0,36, teto de US$ 0,45 com Luna. Somente fase A autorizada.

## 23 de dezembro de 2026 · Encerrar a v2 sem ampliar a coleta

**RQ4.** A [triagem da terceira consulta](../results/reconstruction/README.md) terminou. O braço com observação e o controle recuperaram o mesmo erro de SIHRD9. A v2 perdeu um acerto em SIHRD9 e outro em MIMIC-IV. No segundo caso as duas alternativas originais já acertavam. O controle também perdeu um acerto em SIHRD9 e ficou empatado com a v1 em saúde.

**Decisão.** O saldo da v2 ficou abaixo do mínimo previsto no protocolo. Retirar esta versão da seleção, manter o código para reprodução e conservar D.1 como referência. Não há evidência de que a observação ajude na reconstrução. O intervalo ainda comporta ganhos e perdas. A próxima decisão continua sendo a fonte inédita para RQ5, com referências independentes e sem coleta autorizada.

## 23 de dezembro de 2026 · Terceira consulta antes das chamadas

**RQ4.** [Protocolo da v2](investigation-v2.md). Uma alternativa justificada pode recuperar os erros compartilhados com saldo positivo de EX sobre a v1. Medir separadamente a contribuição de mostrar a observação na reconstrução. Usar as 600 perguntas da H.21, 89 pares elegíveis e controle com o mesmo plano. Estimativa adicional de US$ 0,09 a 0,18 com Luna, teto de US$ 0,25. Encerrar sem saldo positivo ou com queda acima de um ponto nas recusas corretas. Triagem autorizada, sem decisão de adoção.

## 23 de dezembro de 2026 · A observação não demonstrou ganho consistente

**RQ4.** [Triagem pareada com Luna](../results/investigation/README.md). O saldo foi positivo em saúde, com recusas preservadas por construção. O intervalo do efeito inclui zero. O controle com o mesmo plano já concentra quase toda a vantagem sobre D.1. Em 27 das 68 divergências respondíveis de saúde, nenhuma das duas candidatas acertava. A capacidade de reescrever uma consulta não foi avaliada.

**Decisão.** Encerrar a triagem sem adoção ou extensão automática. A hipótese permanece aberta. A investigação só seleciona entre dois SQLs e fica disponível para reprodução. Manter D.1 como referência, o padrão de execução e a próxima decisão de RQ5 sobre um banco inédito.

## 23 de dezembro de 2026 · Investigação dinâmica antes das chamadas

**RQ4.** [Protocolo da triagem](investigation-v1.md). Reaproveitar as duas candidatas e a triagem da H.21 nas 600 perguntas. Comparar os julgamentos de Luna com e sem acesso ao resultado do mesmo plano. Hipótese de ganho médio em saúde sem perda superior a um ponto nas recusas corretas. Orçamento adicional previsto de US$ 0,11 a 0,17, limitado a US$ 0,25. A triagem não autoriza outra população nem substitui a referência.

## 23 de dezembro de 2026 · D.1 continua como referência

**Decisão de RQ5.** A [comparação integral](../results/selection/README.md) fechou com 20.025 notas e custo adicional estimado de US$ 1,49. A seleção ganhou 121 acertos e perdeu 131 frente a D.1 nas respondíveis de saúde. A diferença média de EX foi de −0,49 ponto (IC de 95% de −1,47 a +0,46). Sem SIHRD9, foi de −0,23 ponto (−1,32 a +0,87). Os dois intervalos incluem zero. As recusas corretas aumentaram em 32, as indevidas aumentaram em dez e houve oito falhas a menos em saúde. O ganho de EX exigido pela [regra](protocolo.md#regra-de-decisão) não se confirmou. Manter D.1 como referência de pesquisa e preservar o padrão de execução `h10_nodoc`.

**O que explica o saldo.** O rascunho sem candidatos perdeu 21 acertos líquidos em saúde. A revisão recuperou 11 e uma recusa correta, sem perdas. Apenas eICU ganhou em EX entre os quatro conjuntos de saúde. As decisões individuais no contexto de H.10 não demonstraram vantagem conjunta sobre D.1. Os candidatos continuam na D.1 congelada. A correção sobre D.1 com candidatos não foi medida.

**Próxima decisão de RQ5, em planejamento.** Escolher uma fonte de saúde inédita e responsáveis independentes pelas referências. A hipótese é que D.1 se transfere sem regras locais. Congelar a versão, o comparador, as famílias e os limiares antes de acessar os resultados. Registrar acertos, recusas, falhas e esforço humano de conexão. Custo a estimar após definir população, permissões e modelo. Nenhuma coleta adicional autorizada.

## 23 de dezembro de 2026 · Protocolo da seleção integral, antes das notas

**RQ5.** A combinação sem catálogo supera D.1 em bancos conhecidos sem documentação externa? Comparar `selected-v1` com `d1` nas 6.675 perguntas da P9.1, incluindo as 600 de desenvolvimento. Uma passagem com `gpt-6-luna` nos seis conjuntos, autorizada pelo autor com teto de US$ 2,00. Estimativa de US$ 1,50 a 1,60. Configuração do agente congelada em `a01b16d`.

- **Decisão principal.** Usar a [regra registrada](protocolo.md#regra-de-decisão). A média de EX nos quatro conjuntos de saúde tem pesos iguais. Exigir limite inferior do intervalo de 95% acima de zero e perda de no máximo um ponto percentual nas recusas corretas agrupadas. Usar as 10.000 reamostragens pareadas por família do relatório, sem arredondar antes de decidir. Mostrar também os três EHR sem SIHRD9 e os seis resultados individuais.
- **Diagnóstico.** Guardar `selected-draft`, o SQL da seleção com grafia local antes da revisão. Compará-lo com D.1 e comparar a revisão com esse mesmo rascunho. Não fazer outra geração para o diagnóstico. Reportar perdas, recusas indevidas, falhas, chamadas e custo. Essas comparações não substituem a principal.
- **Reuso.** Preservar a D.1 da P9.1. Para o primeiro pedido da seleção, buscar a mesma pergunta e o mesmo pedido de C.3, depois da coleta integral de correção e valores. Preservar também revisões idênticas se disponíveis. Pagar apenas o restante. Para SQL idêntico na mesma pergunta, priorizar a nota de D.1, depois as demais notas da P9.1 e da coleta integral anterior. Nunca expor notas ao agente.
- **Limite.** Os conjuntos já orientaram a seleção. Um banco inédito com famílias e referências independentes continua necessário para confirmar transferência.

## 23 de dezembro de 2026 · Correção e valores na população integral

A pontuação terminou. Reconstruímos os [20.025 desfechos](../results/outcomes/full-repair.csv) do diário local sem divergência de conteúdo. Cada uma das 6.675 perguntas recebeu uma nota em cada uma das três condições. A referência H.10 sem documentação coincidiu com a P9.1 em todas as perguntas. A coleta consumiu 3.024 chamadas novas de Luna, com custo estimado de US$ 1,74 ante o teto de US$ 2,30. A conferência não chamou o modelo.

Os [pares por conjunto](../results/contrasts.csv) e os [efeitos em saúde](../results/effects.csv) seguem o [critério registrado antes das notas](#coleta-integral-da-correção-e-dos-valores-registrada-antes-dos-resultados). EX é a média das diferenças nos quatro conjuntos de saúde com pesos iguais e intervalo de 95%. As recusas corretas usam as 1.408 perguntas sem resposta.

| Componente | Contraste | EX, pontos | Recusas corretas, pontos | Decisão |
|---|---|---:|---:|---|
| Correção após execução | `repair` − `h10_nodoc` | +0,36 (0,16 a 0,60) | +0,14 | Fica |
| Valores candidatos | `h10_nodoc` − `cpt_noval` | +1,02 (0,19 a 1,88) | −1,14 | Sai |

- **Correção.** Com o mesmo rascunho, os acertos em saúde passaram de 2.454 para 2.466 em 3.733 perguntas. Foram dois ganhos no SIHRD9, quatro no MIMIC-IV, um no eICU e cinco no MIMIC-III. As recusas corretas passaram de 1.137 para 1.139 e as indevidas de 121 para 122. Nenhum acerto anterior se perdeu. Nos seis conjuntos, 372 perguntas (5,6%) exigiram uma chamada extra. Das 349 decisões iniciais erradas revisadas, 17 passaram a corretas, incluindo duas recusas.
- **Valores candidatos.** Enviar os candidatos ganhou 126 acertos e perdeu 82 em saúde. O saldo foi positivo no MIMIC-IV e no MIMIC-III, negativo no eICU e no SIHRD9. Nas recusas corretas foram 18 ganhos e 34 perdas. A perda líquida de 16 excedeu o máximo de 14. Retirar os candidatos recuperou essas 16 recusas, mas custou 44 acertos líquidos e elevou as recusas indevidas de 121 para 150. A retirada segue a regra apesar desse custo.
- **Falhas.** Em saúde, H.10 sem documentação teve 53 erros de execução ou avaliação, contra 37 com correção e 64 sem candidatos. As falhas nas respondíveis contam como erro em EX. Não houve falha de geração.

**Seleção.** A opção explícita [`selected-v1`](../healthbench/config.py) mantém instruções de saída, grafia local de literais e uma correção após execução. A evidência das instruções vem da amostra. Os contrastes integrais de correção e valores usaram H.10 com catálogo. Não se pode somar os efeitos nem inferir o desempenho conjunto. O padrão `h10_nodoc` e as condições históricas permanecem inalterados.

**Estimativa anterior à autorização de RQ5.** Testar se `selected-v1` supera D.1 nas mesmas 6.675 perguntas com Luna pela [regra de decisão](protocolo.md#regra-de-decisão). A estimativa inicial de US$ 1,75 (cerca de 2.650 rascunhos e 370 revisões) pressupõe reaproveitar D.1 e os pedidos de C.3 idênticos por pergunta. É preciso verificar esse reuso e o orçamento antes de coletar. Naquela versão, `--reuse` buscava apenas a candidata H.10. A [medição concluída](../results/selection/README.md) usou o reuso ampliado.

## 23 de dezembro de 2026 · Resultados integrais da P9.1

O [registro do protocolo e da auditoria](https://github.com/MaiconKevyn/general-health-agent/blob/a2df9aac5ed7ea9b7911e19c12899955a020c825/docs/plano-cientifico-paper-2.md) preserva a decisão da coleta integral. A [P9.1](../results/p91/README.md) fechou com 50.593 notas em nove condições e 48 células aplicáveis. As 37.191 chamadas confirmadas custaram US$ 15,04 estimados. Duas tentativas anteriores expiraram e o custo delas é desconhecido. As seis máscaras de desenvolvimento, os selos de geração e pontuação e os 42 contrastes coincidiram com o protocolo congelado. Os 25.589 pares distintos de pergunta e consulta não apresentaram notas conflitantes.

A [exportação](../results/outcomes/full.csv) tem 67.163 desfechos. Inclui mais 13.350 notas dos controles locais CPT.NI e CPT.NOGROUND e 3.220 votos verificados pelos três hashes. A reconstrução independente com SQLite 3.50.4, 312 avaliações locais de consultas sem nota e nenhuma chamada ao modelo reproduziu o arquivo integral byte a byte. As 1.800 linhas da [triagem](../results/outcomes/triage.csv) também foram reproduzidas com a regra de desempate descrita abaixo. Os intervalos de 95% a seguir usam a média dos quatro conjuntos de saúde, exceto no voto.

| Componente | Contraste | EX, pontos | Recusas corretas, pontos | Decisão |
|---|---|---:|---:|---|
| Grafia de literais | D.1 − C.3 | +1,45 (0,81 a 2,15) | 0,00 | Fica |
| Descrições induzidas | H.10 sem doc. − D.1 | +0,55 (−0,61 a 1,71) | +3,34 | Sai |
| Catálogo com proveniência | H.10 sem doc. − H.8 | +0,26 (−0,82 a 1,37) | +2,27 | Sai |
| Voto, em MIMIC-III e SIHRD9 | voto − H.10 sem doc. | +1,17 (−0,01 a 2,36) | −1,36 | Sai |

- **Grafia.** Todo o ganho em saúde vem do MIMIC-IV, com 58 ganhos e 4 perdas. No SIHRD9, no eICU e no MIMIC-III a regra não mudou nenhuma nota.
- **Descrições e catálogo.** Os dois intervalos de EX incluem zero. Em saúde, H.10 sem documentação ganhou 204 e perdeu 171 frente a D.1. Houve 47 recusas corretas a mais em 1.408, mas as recusas indevidas passaram de 77 para 121 em 3.733. O critério exige benefício em EX. Se a recusa correta for prioridade, é preciso uma hipótese nova, com critério escrito antes de medir.
- **Voto.** Falha nos dois critérios da [regra congelada](protocolo.md#voto-congelado). No MIMIC-III, 33 ganhos e 29 perdas, com 458 recusas corretas contra 466 de 588. No SIHRD9, 12 ganhos e 4 perdas. No Spider, 7 ganhos e 8 perdas. Contra D.1, a média de confirmação foi +1,63 ponto (0,09 a 3,19). Esse comparador é secundário.
- **Dicionário externo.** No SIHRD9, com o dicionário e sem indução são 312 acertos em 400. Com indução e sem o dicionário são 256, e sem nenhum dos dois, 261. As descrições induzidas não substituem o dicionário.
- **Revisão com citação.** Sem dicionário não mudou nenhuma nota. Com dicionário, no SIHRD9, foi de 304 para 311. Continua fora do agente sem dicionário.

**Ruído.** Nos três EHR, D.1, H.7 e o rascunho sem indução enviam o mesmo pedido. Entre esses três sorteios a média variou até 0,8 ponto em acertos e 0,85 ponto em recusas. Essas variações ilustram a incerteza entre gerações. Três sorteios não estabelecem um limite de significância.

**Código.** Os componentes recusados continuam no agente até a medição da combinação que sobra.

**Limite.** Todos os conjuntos já foram usados no desenvolvimento e há uma geração por condição. A correção e os valores foram medidos sobre a candidata com catálogo, e levar essas decisões para D.1 é uma suposição.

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

Uma consulta do SIHRD9 levou 20 s em uma execução e passou de 30 s na outra, o que criava uma perda falsa para a correção, que nem tinha sido acionada. O executor passa a dar uma única nota por consulta e pergunta. A regra foi criada depois de ver o resultado e mudou só essa nota: sem ela, a correção teria +0,12 ponto (−0,75 a 1,09). A verificação final da P9.1 está registrada acima.

### Coleta integral da correção e dos valores, registrada antes dos resultados

Autorizada pelo autor com teto de US$ 2,30, com `gpt-6-luna`, nas 6.675 perguntas dos seis conjuntos.

- **Condições.** `h10_nodoc`, `repair` e `cpt_noval`. O rascunho da candidata e as descrições induzidas vêm da P9.1. São pagos só os pedidos novos: as revisões e as perguntas em que retirar os valores muda o pedido.
- **Reaproveitamento.** Uma resposta só é reaproveitada se o pedido for idêntico e da mesma pergunta. Se um rascunho da candidata não for encontrado, o executor para em vez de pagar.
- **Pontuação.** Só depois que a P9.1 fechar. A consulta da candidata recebe a nota da P9.1, para não haver duas notas para a mesma consulta.
- **Critério.** A [regra de decisão](protocolo.md#regra-de-decisão), sem mudança. A correção fica se o intervalo do ganho médio em saúde ficar acima de zero e as recusas não caírem mais de 1 ponto. Os valores ficam sob o mesmo critério, com `h10_nodoc` contra `cpt_noval`. Se o intervalo incluir zero, o componente sai.
- **Limites.** A população inclui as 600 perguntas da triagem, então não é confirmação independente. Os pedidos novos são sorteios próprios e não reaproveitam a triagem.

**Registro anterior à pontuação, em 23 de dezembro.** 20.025 respostas, 3.024 chamadas pagas, US$ 1,74 e nenhuma falha de geração. A P9.1 forneceu 6.675 rascunhos e 60 induções. As consultas da candidata são iguais às da P9.1 nas 6.675 perguntas. A correção foi acionada em 372 perguntas e mudou a consulta em 74. Retirar os valores mudou a consulta final em 2.081. A [decisão após a pontuação](#23-de-dezembro-de-2026--correção-e-valores-na-população-integral) está no início deste diário.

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
