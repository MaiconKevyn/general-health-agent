# CBMS 2027 · Quanto um agente de Text-to-SQL consegue inferir de um banco de saúde?

**Escopo do Paper 2 · 17 contrastes e 4 controles.** [Exploração paralela do agente](../healthbench_lab/README.md) · [Valores e saída](../experiments/ablation/components/rq1.md) · [Decisão do catálogo](../experiments/ablation/components/catalog.md) · [Painel](painel-agente.html)

**Protocolo ativo** · [Matriz por componente](../experiments/ablation/components/README.md) · [Resultados disponíveis e pendentes](../experiments/ablation/components/matrix.csv) · [Interações](../experiments/ablation/components/interactions.csv)

Usar os mesmos 100 casos de cada um dos seis conjuntos, inclusive SIHRD9, com uma passagem de Luna por condição aplicável. Esta decisão substitui as propostas de ampliar a coleta ou repetir gerações no desenvolvimento. A rodada integral P9.1 permanece separada.

[Protocolo executável](../experiments/ablation/v2/README.md) · [Contrastes por pergunta de pesquisa](../experiments/ablation/v2/contrasts.csv) · [Matriz de variantes](../experiments/ablation/v2/matrix.csv) · [Manuscrito principal](../paper/generalization/main.tex)

**Título de trabalho** *How Much Can Text-to-SQL Agents Infer from Healthcare Databases? A Cross-Schema Study of Semantic Evidence, Provenance and Selective Revision*

**Pergunta central** — Ao conectar um banco de saúde, que evidências ajudam o agente a escolher um campo no primeiro SQL e quais justificam substituí-lo durante a revisão? Quanto do desempenho se mantém em outros esquemas sem documentação externa?

Estudamos a origem do conhecimento usado para gerar e revisar o SQL. Autoadaptação significa construir um catálogo a partir das fontes permitidas, sem ajuste de pesos nem código semântico por instituição. Mediremos também o trabalho humano de integração. A unidade experimental é a mesma pergunta, na mesma fotografia do banco, com o mesmo modelo e repetição. Alteramos as evidências ou o procedimento de revisão. Mantemos código, instruções da variante e critérios de decisão comuns entre bancos. Adaptadores cuidam de permissões, relógio, dialeto e avaliação.

## Como a literatura delimita a contribuição

A [revisão dirigida dos seis conjuntos](revisao-literatura-paper-2.md) identifica precedentes para explorar esquemas clínicos (EHRNavigator), variar descrições (Wretblad et al.), verificar metadados (Rosetta) e controlar revisões (MIRA e RubikSQL-HB). A contribuição em teste é medir, na mesma pergunta, como a origem da evidência se relaciona com o desempenho antes e depois da revisão e se os ganhos persistem entre esquemas de saúde sem documentação. As comparações publicadas servem para interpretar magnitudes e limitações. Diferenças de modelo, treino, partição, evidências e avaliador impedem estabelecer um ranking.

Uma relação entre datas pode sugerir um campo alternativo. Em H.14, a troca exige também uma citação válida da pergunta ou de uma definição autorizada. Essa verificação comprova a presença do texto citado. A interpretação da regra local requer avaliação independente. O efeito de remover uma fonte inclui a mudança nas alternativas que podem ser justificadas.

## O que motivou a hipótese

Nas [600 perguntas de desenvolvimento com Luna](../experiments/2026-12-21-h14/metrics.csv), 514 eram respondíveis e 86 irrespondíveis. Os [pares observados](../experiments/2026-12-21-h14/contrasts.csv) mostram onde o ganho se concentrou.

| Variante histórica | EX | Recusas corretas | SIHRD9 | Três EHR | Spider e BIRD |
|---|---:|---:|---:|---:|---:|
| D.1 | 327/514 | 67/86 | 51/100 | 142/214 | 134/200 |
| H.10 | 346/514 | 68/86 | 64/100 | 148/214 | 134/200 |
| H.14 | 353/514 | 68/86 | 71/100 | 148/214 | 134/200 |

H.14 ganhou 49 acertos e perdeu 23 frente a D.1. Dos 26 acertos líquidos, 20 vieram do SIHRD9. Spider ganhou um e BIRD perdeu um. Os sete acertos líquidos de H.14 sobre H.10 vieram do SIHRD9, onde H.7, com dicionário, já acertava 72/100. Isso motiva testar se a documentação explica parte do ganho. A amostra orientou escolhas de arquitetura e não serve para confirmar a hipótese.

## Medição dos três controles na mesma amostra

A [rodada de 22 de dezembro](../experiments/ablation/v2/luna-sample/README.md) reuniu 1.200 previsões novas e 600 reusos identificados. A [tabela de contrastes](../experiments/ablation/v2/luna-sample/questions.csv) preserva a direção dos efeitos do plano.

- **RQ3.** No SIHRD9, manter apenas as descrições induzidas produziu 54 acertos contra 73 com apenas as definições externas. São dois ganhos e 21 perdas. Em Spider o saldo foi +1 e em BIRD foi zero. A documentação varia de rótulos de coluna a um dicionário local. Os ganhos dependem do conjunto.
- **RQ4.** Sem documentação, as 95 revisões dos novos rascunhos preservaram todas as consultas. Sem indução, houve dez edições aceitas, todas no SIHRD9. A autorização para editar um campo depende da pergunta ou de apoio documental. Na próxima avaliação, distinguir a qualidade da descrição da capacidade de usá-la na validação.
- **RQ5.** Em saúde, H.14 sem documentação ganhou 24 e perdeu 15 frente a D.1. O ganho médio por conjunto foi +2,93 pontos percentuais. A comparação nos cinco conjuntos restantes após excluir SIHRD9 e incluir os controles gerais teve 25 ganhos e 24 perdas. Nos três EHR a H.14 sem indução perdeu quatro acertos líquidos frente à completa. O total de recusas ficou igual, com cinco ganhos e cinco perdas.

Os resultados sugerem testar se uma evidência observada e verificável pode apoiar uma decisão sem confundir correlação com regra institucional. A prioridade é medir em novos esquemas a cadeia com a política de revisão congelada e auditar as divergências. Qualquer mudança de política deve receber outra versão. Os números acima não substituem o teste em banco inédito.

## Diário de decisões do Paper 2

Registrar aqui cada próximo passo sugerido, a pergunta que ele responde, a hipótese, o comparador, os dados, o critério, o custo e o estado. Ao concluir, vincular os artefatos e revisar o original do manuscrito no Solaris e o espelho no Git. Registrar uma hipótese não autoriza sua execução.

### 22 de dezembro de 2026 · RQ3 e RQ5 · H.20 concluída

**Hipótese.** Testar no próprio banco se duas interpretações selecionam linhas diferentes pode recuperar acertos sem consultar definições externas. A H.20 adicionou revisão seletiva sobre as mesmas 600 saídas de H.14 sem documentação. A H.14 completa mede a distância para o desempenho com todas as fontes. O [protocolo](../experiments/ablation/h20/protocol.md) exigia ganho líquido em saúde e preservação de recusas.

**Decisão.** Manter a H.20 como diagnóstico fora da v2. Foram 202/314 acertos em saúde, iguais aos do controle restrito, contra 219/314 na H.14 completa. As 40 revisões custaram cerca de US$ 0,0052 adicionais e não alteraram as previsões. O [relatório](../experiments/ablation/h20/README.md) separa baixa cobertura de erros, exigência de citação e efeito das fontes. O [manuscrito](../paper/generalization/main.tex) incorpora o resultado sem acrescentar tabela.

### 22 de dezembro de 2026 · RQ3 e RQ4 · Cobertura da H.20 auditada

**Hipótese.** O conjunto de campos candidatos pode excluir a solução antes da revisão. Na [auditoria dos 183 erros e 331 acertos](../experiments/ablation/h20-audit/README.md), executamos as 250 substituições individualmente, sem chamadas de API. Só nove erros tiveram uma troca que coincidiu com a referência, todos no SIHRD9. As sondas preservaram duas dessas opções. A única proposta rejeitada teria perdido um acerto. A auditoria independente e cega da intenção do usuário continua pendente. Os rótulos de causa desta análise são provisórios.

**Decisão.** Preservar a validação da H.20 para reprodução. Não reduzir o limiar ou remover a citação com base no replay. Em 15 dos 66 erros nos EHR, D.1 ou H.8 já tinha uma resposta aceita, enquanto nenhuma troca de campo da H.20 acertou nesses bancos. Isso justifica estudar alternativas que possam mudar outras partes da consulta. O artigo registra a cobertura e o risco de regressão.

### 22 dez 2026 · H.21 medida · RQ3 e RQ5 · Escolha entre consultas completas sem documentação

**Hipótese.** Comparar duas consultas produzidas com evidências diferentes permite corrigir decisões de fonte, junção, granularidade e projeção que uma troca de campo não alcança. A H.14 sem documentação fornece a resposta padrão. D.1 fornece uma alternativa gerada sem glossas. Entre os 183 erros, D.1 acertou 26 e errou 30 dos 331 acertos da base. Acrescentar H.8 elevaria a cobertura para 31 erros e a exposição para 43 acertos. Estes são limites observados por seleção retrospectiva, sem estimativa de ganho líquido.

1. **Gerar e isolar.** Congelar a política e os prompts antes de medir. Usar os mesmos bancos, modelo, orçamento por chamada e amostra de 600 perguntas com os três EHR compartilhados. Reutilizar apenas saídas de origem comprovada. Remover documentação em todas as etapas. Não usar rótulos de causa, identidade da variante, IDs, gabaritos ou pontuações na decisão.
2. **Comparar.** Preservar recusas da base nesta primeira intervenção. Quando ambos produzirem SQL, confrontar localmente as árvores e os resultados dentro dos limites de leitura. Separar divergências de fonte, vínculo, população, agregação e colunas de saída. Concordância não prova correção. Em caso de erro da alternativa, empate ou ausência de evidência discriminante, preservar a base.
3. **Selecionar.** Apenas em divergências, apresentar as duas consultas em ordem aleatória reproduzível ao revisor, com pergunta e sinais categóricos autorizados de esquema e cardinalidade. Permitir escolher uma consulta existente ou manter a base. Exigir uma restrição explícita da pergunta ou uma incompatibilidade estrutural verificável para trocar. Não escolher pela simples existência de linhas, por maioria ou por convenção não declarada. Manter execuções e linhas locais.
4. **Isolar o efeito.** Comparar a seleção com a H.14 sem documentação e com D.1 sozinha. Como controle de orçamento, repetir H.14 sem documentação e usar o mesmo seletor entre os dois rascunhos completos, registrando chamadas, tokens e latência. Separar a revisão interna de H.14 do custo do seletor. Reservar H.8 para uma ablação adicional. Se a repetição igualar o efeito, não atribuir o ganho à diversidade de fontes.
5. **Decidir.** Exigir ganho líquido nas 314 respondíveis de saúde, saldo positivo também nos três EHR juntos e em pelo menos dois esquemas de saúde, sem reduzir as 68 recusas corretas em 86. Informar ganhos, perdas, falhas, cobertura, CM, custo incremental e total. Relatar separadamente a sensibilidade sem SIHRD9 e os controles gerais. A promoção à matriz ainda exige protocolo próprio e confirmação em banco e famílias inéditos.

**Resultado.** A [seleção medida](../experiments/ablation/h21/README.md) atingiu os critérios direcionais na amostra de desenvolvimento. Em saúde, passou de 202 para 203 em 314, com cinco ganhos e quatro perdas. Nos três EHR juntos passou de 148 para 149 em 214. EHRSQL ganhou um acerto e eICU ganhou dois. MIMIC-III perdeu dois e SIHRD9 permaneceu em 54. As 68 recusas corretas foram preservadas. Dos quatro acertos líquidos no total, BIRD contribuiu com quatro, Spider perdeu um e saúde ganhou um. Reutilizar as duas gerações exigiu 89 novas chamadas ao Luna, estimadas em US$ 0,031. Com os dois caminhos de geração e preparo, o custo estimado seria US$ 0,733.

**Decisão.** Manter as 42 condições da v2 intactas. Um acerto líquido em saúde numa amostra já explorada não justifica promover a H.21. Duas das três perdas em MIMIC-III ocorreram em trocas que o revisor classificou como projeção. Auditar essas trocas sem criar exceções por banco.

**Próximo controle, ainda sem coleta.** Testar se a diversidade das fontes acrescenta algo à segunda geração. Reutilizar a base e repetir a H.14 sem documentação com o catálogo congelado nas mesmas 600 perguntas. Aplicar a mesma seleção, limitando ambos os braços a duas consultas e uma decisão por divergência. Registrar a revisão interna, o custo e a latência, pois os dois geradores têm custos diferentes. A preços históricos, estimamos US$ 0,38 pela nova geração com revisões internas e cerca de US$ 0,03 pelo seletor se a taxa de divergências se repetir. Exigir vantagem da H.21 sobre essa repetição em saúde e nos EHR, sem perda de recusas, antes de investigar transferência em esquemas inéditos. Em caso de empate, o efeito da diversidade segue em aberto.

### 22 de dezembro de 2026 · RQ3 e RQ5 · Coleta integral P9.1 iniciada

**Decisão.** Executar [nove condições na população integral](../experiments/ablation/v2/luna-full/README.md) com uma nova geração de Luna e novos catálogos. Nenhuma previsão das 600 perguntas de desenvolvimento ou dos baselines integrais entra no novo lote. Manter as dependências internas de geração da v2. O controle adicional da H.21 permanece fora desta coleta.

**Hipótese e análise.** Aplicar E1 e E2 abaixo para medir a contribuição das fontes e a diferença de EX sem documentação em relação a D.1. Examinar ganhos e perdas por banco, média simples em saúde, sensibilidade sem SIHRD9 e recusas nas irrespondíveis. Separar as 600 perguntas de desenvolvimento das 6.075 restantes. As conclusões se limitam a esquemas conhecidos.

**Escopo e custo.** Uma repetição de 50.593 previsões aplicáveis, até 24 chamadas simultâneas, estimativa inicial de US$ 17,50 e limite de US$ 21 em tokens. O [protocolo](../experiments/ablation/v2/luna-full/protocol.md) fixa interrupção e retomada. Publicar os resultados após verificar a integridade dos pares e da pontuação.

**Retomada operacional.** A primeira execução parou com 31.605 previsões salvas e uma única entrega incerta após 23.228 tentativas. Após autorização específica, o executor [repetiu esse pedido uma vez](../experiments/ablation/v2/luna-full/README.md#retomada-após-timeout) e recebeu a resposta. O diário preserva os registros anteriores, o evento de recuperação e a segunda tentativa. A reserva para a cobrança desconhecida da primeira tentativa é US$ 0,625 dentro do teto de US$ 21. Manter o tempo de pausa separado e reportar a diferença entre tentativas e respostas. Os contrastes e a população permanecem os mesmos.

**Segunda retomada.** A API interrompeu outra etapa após 37.750 previsões. A [autorização adicional](../experiments/ablation/v2/luna-full/README.md#segunda-retomada) abrange três reenvios no lote, incluindo o pedido pendente. Só um timeout da API autoriza uso dos demais. Preservar o teto de US$ 21, reservar US$ 0,625 por entrega incerta repetida e manter uma única resposta por etapa. Os contrastes, os dados, a ordem por pergunta, o modelo e os critérios de avaliação permanecem inalterados.

### 22 de dezembro de 2026 · RQ3 e RQ5 · Posicionamento após a revisão da literatura

**Decisão editorial.** Após o início da P9.1, revisamos o [manuscrito](../paper/generalization/main.tex) à luz da [literatura](revisao-literatura-paper-2.md) e dos [pares de desenvolvimento](../experiments/ablation/v2/luna-sample/questions.csv). Não usamos resultados parciais da coleta. Permanecem fixos os braços, a ordem dos contrastes, os desfechos e o orçamento. Custo incremental de inferência de US$ 0.

**Leitura dos resultados.** No SIHRD9, a diferença com e sem dicionário passou de dez acertos líquidos no rascunho (13 ganhos, três perdas) para 17 após a revisão (20 ganhos, três perdas). H.7 acertou 72 contra 71 de H.14. Nos três EHR os seis acertos líquidos adicionais sobre D.1 já estavam no rascunho. Relatar o saldo por etapa e banco. As duas condições de fonte geram rascunhos próprios. Essas diferenças não isolam o valor da exigência de citação.

### 22 de dezembro de 2026 · RQ4 · Proposta separada sobre a exigência de citação

**Hipótese e contraste.** Exigir apoio explícito pode evitar mais regressões do que correções. Comparar a decisão atual com uma decisão que dispensa apenas a verificação da citação. Fixar rascunhos, candidatos, ordem, votos originais e salvaguardas estruturais. O efeito estimado é o da validação sobre propostas já feitas sob as instruções originais.

**Dados e critério.** Verificar primeiro se os registros autorizados das 600 perguntas preservam propostas aceitas e rejeitadas antes da validação. Sem registros suficientes, declarar o contraste inviável. Não reconstruir votos ausentes. Contar propostas elegíveis, decisões discordantes, ganhos e perdas por esquema, com sensibilidade à projeção estrita no SIHRD9 e revisão independente do significado. Exigir saldo favorável à verificação, intervalo pareado de 95% acima de zero e concordância da revisão independente para sustentar benefício nesta amostra. Sem discordâncias ou com incerteza excessiva, manter a questão em aberto.

**Estado e custo.** Proposta exploratória posterior ao início da P9.1, fora da matriz congelada. Nenhuma coleta ou reavaliação autorizada por esta entrada. US$ 0 de API se os registros bastarem para análise local. Tempo de auditoria e avaliação humana a estimar.

### 22 de dezembro de 2026 · RQ1–RQ5 · Da ablação à escolha do agente

**Estado.** Auditoria do desenho após a geração da P9.1, durante a pontuação, sem consultar acertos parciais. As propostas abaixo são exploratórias. Preservar os desfechos e comparadores registrados na [P9.1](../experiments/ablation/v2/luna-full/protocol.md). A [v2](../experiments/ablation/v2/README.md) reúne 42 condições. As 16 centrais cobrem os 17 [contrastes](../experiments/ablation/v2/contrasts.csv). As nove da P9.1 permitem 11 deles, contando cada linha do protocolo uma vez, antes da divisão por conjunto.

| Pergunta | Cobertura P9.1 | O que fica fora desta rodada |
|---|---:|---|
| RQ1 · Valores e instruções | 1/3 | B contra A e C.3 contra B. A validação D.1 sobre o mesmo C.3 está coberta. |
| RQ2 · Perfis e vínculos | 0/2 | H.4 contra D.1 e F.4 contra F.3. |
| RQ3 · Fontes | 5/5 | Nos conjuntos documentados falta a condição sem as duas fontes para estimar sua interação. |
| RQ4 · Revisão | 2/4 | G.1 contra D.1 e H.14 contra H.13. Este último muda relações e opções de revisão em conjunto. |
| RQ5 · Transferência | 3/3 | A confirmação em esquema inédito pertence a E5. |

**Hipótese 1 · O ganho da revisão depende da documentação (RQ3 e RQ4).** Após validar os pares, calcular por pergunta a diferença entre os efeitos de revisar com e sem documentação, mantendo a indução ativa. Em SIHRD9, Spider e BIRD, estimar em pontos percentuais `(H.14 − H.10) − (H.14 sem documentação − H.10 sem documentação)`. Incluir todos os itens respondíveis, inclusive os sem revisão. Usar o pareamento das quatro decisões e os intervalos por grupos do plano. Examinar ativações, ganhos e perdas. Cada par compartilha o rascunho, mas os dois pares podem partir de SQLs diferentes. O contraste mede a interação no procedimento inteiro. A exigência de citação continua fixa. Nos três EHR só existe a condição sem documentação.

**Hipótese 2 · Uma solução mais simples pode preservar o ganho (RQ3 e RQ5).** Comparar, como análise adicional, H.14 com H.7 nos conjuntos documentados e H.14 sem documentação com H.8 e D.1 nos seis conjuntos, respeitando as equivalências da matriz. Separar os cenários de acesso. Os [pares de desenvolvimento](../experiments/2026-12-21-h14/contrasts.csv) no SIHRD9 mostram sete ganhos e nenhuma perda contra H.10, mas cinco ganhos e seis perdas contra H.7. Superar o próprio rascunho é insuficiente para selecionar o sistema completo.

**Hipótese 3 · A indução pode complementar ou repetir a documentação (RQ3).** Para separar esse efeito, manter a mesma cadeia de H.10 e H.14 e cruzar documentação presente ou ausente com indução presente ou ausente. Em SIHRD9, Spider e BIRD falta o par sem ambas as fontes. D.1 também muda a construção do contexto e não preenche essa célula. Se essa interação for decisiva para a escolha, uma repetição do par ausente nos três conjuntos exigiria 1.934 rascunhos novos e revisões condicionais. Nos três EHR a documentação já está ausente. Avaliar o ganho da indução dentro de cada condição de acesso e a diferença entre esses ganhos onde houver os quatro pares de rascunho e revisão.

**Seleção proposta.** Usar as 600 perguntas de desenvolvimento para escolher uma configuração comum por cenário, sem escolher um vencedor por banco. Antes de comparar finalistas, fixar a lista de componentes e dependências, o ganho mínimo relevante, as margens admissíveis de perda por banco e de recusas corretas e os limites de custo e latência. Entre os elegíveis, priorizar a média de EX com peso igual nos quatro conjuntos de saúde, conferir a estabilidade sem SIHRD9 e preferir a solução mais simples diante de ganhos incertos. Mostrar também os dois controles gerais. As 6.075 perguntas restantes permitem verificar estabilidade retrospectiva. Não constituem teste cego.

**Confirmação proposta (RQ1–RQ5).** Congelar a candidata e a alternativa simples. Comparar com D.1 e retirar um componente por vez da candidata, mantendo os demais quando possível. Se a remoção inviabilizar outra etapa, declarar o bloco avaliado. Para interações prioritárias, comparar os dois componentes juntos, cada um sozinho e ambos ausentes sobre a mesma base. Comparar custos quando houver chamadas adicionais. Reservar a confirmação de transferência para E5. Restringir a conclusão às combinações testadas.

**Viabilidade e custo.** Analisar pares já pontuados custa US$ 0 de API. O [executor](../research/paper2.py) registra o rascunho sem indução como etapa interna. Verificar integridade e aplicar a mesma validação de literais e avaliação em estudo separado antes de usá-lo como controle. Essa etapa não é uma previsão já pontuada de H.10.

Completar os 16 braços acrescentaria 46.725 previsões aplicáveis se houver reuso integral compatível das nove condições. Isso não equivale ao número de chamadas nem resolve a seleção por si só. Priorizar lacunas relevantes para a candidata. Orçar novas gerações e repetições após definir os finalistas. Nenhuma extensão, reavaliação ou coleta foi autorizada por esta entrada.

### 22 de dezembro de 2026 · RQ1–RQ5 · Amostra única e matriz por componente

**Decisão e dados.** Fixar [100 posições por conjunto](../experiments/2026-12-21-samples/README.md) com uma execução por condição e conjunto, sem sorteio novo ou replicações. SIHRD9, MIMIC-IV, eICU e MIMIC-III formam o núcleo. Spider e BIRD medem a extensão para outros domínios. A P9.1 mantém protocolo e artefatos próprios. Arquivar propostas anteriores de repetição, inclusive o controle de diversidade de H.21.

**Evidência reconstruída, US$ 0 de API.** O [relatório de componentes](../experiments/ablation/components/README.md) recupera 64 de 78 contrastes por conjunto a partir dos derivados de desenvolvimento e descreve 154 pares exploratórios. RQ3 e RQ5 têm todos os pares v2. A interação entre documentação e revisão foi de +7 pontos no SIHRD9 e zero em Spider e BIRD. Em saúde sem documentação observamos 24 ganhos e 15 perdas contra D.1. Na amostra, a revisão sem documentação não registrou ganhos ou perdas de EX em nenhum conjunto. Priorizar a comparação de H.10 sem documentação com H.8 e D.1 e verificar o custo incremental da revisão H.14 com os registros disponíveis, sem novas chamadas. Nos EHR usar os braços originais. A [revisão metodológica](revisao-literatura-paper-2.md#componentes-que-podemos-isolar) mostra os precedentes e os limites das adaptações.

| Hipótese e controle | Trabalho na amostra | Critério de decisão | Custo previsto e estado |
|---|---|---|---|
| RQ1 · Valores e instruções melhoram a saída antes da validação | Recuperar C.3 e D.1 do SIHRD9 em pares com o mesmo SQL, depois A e B | Separar B − A, C.3 − B e D.1 − C.3, inclusive projeção estrita | Importador a implementar, sem API. A e B existem, 200 gerações pendentes |
| RQ2 · Relações reduzem erros de junção | F.4 − F.3 nos cinco conjuntos SQLite | Conferir o contexto comum e avaliar ganhos, perdas e erros de multiplicidade | F.4 existe, 500 gerações pendentes com reuso compatível |
| RQ4 · Reparar apenas falhas de compilação preserva acertos | G.1 − D.1 no mesmo C.3 dos seis conjuntos | Separar compilações recuperadas de ganhos em EX e perdas de recusas | G.1 existe, 600 verificações locais e até 600 reparos pendentes |
| RQ3 · As fontes se complementam antes e depois de revisar | Expor o rascunho CPT.NI nos seis conjuntos. Criar CPT.NONE sem ambas as fontes nos três documentados | Medir ambas − só documentação − só indução + nenhuma em cada etapa | Implementação pendente. Sem API para rascunhos válidos, mais 300 gerações e até 300 revisões |
| RQ1–RQ5 · O ganho persiste após combinar componentes | Congelar uma finalista comum por acesso, comparar com D.1 e alternativa simples, desligar um mecanismo por vez, inclusive CPT.NOVAL e CPT.NOGROUND | Priorizar EX média de saúde e conferir sinal sem SIHRD9. Verificar recusas por conjunto e custo. Resolver empates pela simplicidade | Proposta. Até 600 rascunhos por nova entrada e revisões acionadas. Reuso local quando só mudar a validação final |

**Limites da decisão.** Os custos contam chamadas adicionais sob reuso validado. Reorçar em dólares após conferir os tokens e antes de autorizar a coleta. Registrar proveniência e falhas por par. Não promover mecanismos por ganho isolado no SIHRD9. A amostra já foi explorada e a incerteza entre gerações fica sem estimativa. Validar transferência em dados independentes continua fora desta etapa.

### 22 de dezembro de 2026 · RQ1–RQ5 · Acompanhamento da ablação

**Hipótese de trabalho.** Tornar visíveis, por componente, as fontes disponíveis e as decisões do agente ajuda a distinguir ganhos autônomos de ganhos dependentes de documentação. O painel organiza evidência existente. Ele não é uma nova condição experimental.

**Comparação e dados.** O [protótipo HTML](painel-agente.html) mostra o percurso de H.10 para H.14, com e sem acesso a descrições externas, oito casos públicos e 64 das 78 células v2 na amostra de 600. A P9.1 é acompanhada por captura separada. A [proposta técnica](acompanhamento-agente.md) distingue a fase de um diário da atividade real do processo.

**Critério e estado.** Manter contagens idênticas às fontes, distinguir código disponível, medição válida e decisão de adoção e mostrar pendências sem preencher efeitos fictícios. Conferir a rastreabilidade por pergunta sem enviar conteúdo do banco. Prévia navegável concluída, leitura automática pendente da escolha da visualização. Custo adicional previsto de US$ 0 em inferência. Sem coleta nova ou alteração nas variantes.

### 22 de dezembro de 2026 · RQ1–RQ5 · Critério de encerramento do desenvolvimento

**Direção.** A [sequência proposta de sete etapas](acompanhamento-agente.md#quando-terminamos) substitui a prioridade anterior de rastrear chamadas. Fechar uma questão requer registrar a evidência, a decisão e seus limites. O painel acompanha a conclusão do protocolo e da comparação de revisão sem documentação. A próxima decisão é a do catálogo.

**Hipótese e comparação.** O catálogo H.10 pode melhorar a descrição simples H.8 sem regras institucionais. Na mesma amostra de seis conjuntos, os [pares registrados](../experiments/ablation/components/matrix.csv) permitem conferir a comparação em saúde. Sem documentação, H.10 e H.14 têm zero mudanças pareadas de EX e recusas. Logo, os pares de H.14 sem documentação contra H.8 também descrevem H.10 nesses desfechos. Foram 18 ganhos e 14 perdas em 314 respondíveis e 68 contra 64 recusas corretas em 86 irrespondíveis. A vantagem é exploratória. A H.14 documentada permanece uma condição distinta.

**Critério, custo e estado.** Proposta de limitar o ciclo aos 17 contrastes registrados e quatro controles CPT, com uma única rodada de remoção dos componentes elegíveis da finalista. Julgar a configuração comum contra D.1 e H.8 por EX média em saúde, sensibilidade sem SIHRD9, recusas e simplicidade. Encerrar mesmo com resultado negativo. Confirmação externa em estudo separado. US$ 0 de API para a revisão de evidência existente. Custos das lacunas permanecem os da fila anterior e nenhuma coleta nova foi iniciada.

### 22 de dezembro de 2026 · RQ3 e RQ5 · Escopo fechado e escolha do catálogo

**Decisão.** Fechar o desenvolvimento nos 17 contrastes v2 e quatro controles CPT.NI, CPT.NONE, CPT.NOVAL e CPT.NOGROUND. Manter **H.10 sem documentação** como candidata de desenvolvimento. Conservar D.1 e H.8 como controles simples. Atribuição isolada da vantagem às fontes permanece pendente. O [painel](painel-agente.html) separa a decisão da implementação e dos resultados. Registrar cada marco no Solaris durante o desenvolvimento.

**Hipótese e comparação.** O catálogo com proveniência pode melhorar a resposta frente à indução simples. A [comparação direta verificada](../experiments/ablation/components/catalog.md) reutiliza 600 perguntas, uma passagem por condição e conjunto. Na saúde, os 202 acertos contra 198 de H.8 e 193 de D.1 vêm acompanhados de 68 recusas corretas contra 64 e 67. O ganho médio de EX contra H.8 foi +1,43 ponto e +1,91 sem SIHRD9. Os quatro acertos líquidos vieram de MIMIC-III. Reportar também o recuo em eICU contra H.8 e em BIRD contra D.1. Custo adicional de análise de US$ 0 em API. Seleção exploratória, sem afirmar superioridade em esquemas inéditos.

**Próxima decisão · RQ1.** Verificar se os candidatos, as instruções e a validação acrescentam acertos no SIHRD9. Conferir primeiro a origem de C.3 e D.1 e a compatibilidade das 100 posições. Avaliar B − A, C.3 − B e D.1 − C.3 com projeção estrita, ganhos e perdas. Auditoria pendente sem chamada ao modelo. Para as lacunas A e B estão previstas 200 gerações sob reuso compatível, sujeitas a orçamento e autorização próprios.

### 22 de dezembro de 2026 · RQ1 · Valores e instruções de saída

**Hipótese e comparação.** Recuperar valores, especificar a saída e conferir a grafia podem elevar a EX sem sacrificar recusas. Os [18 contrastes por conjunto](../experiments/ablation/components/rq1.md) cobrem as 600 posições. Recuperamos o SQL de entrada de D.1 no SIHRD9 pelo lote histórico original. Medimos apenas A e B com Luna no SIHRD9, 200 chamadas confirmadas e US$ 0,08691 estimados sob o teto autorizado de US$ 0,25. O painel passa a 67 de 78 células.

**Decisão.** Manter na candidata o pacote de instruções (+33 acertos em saúde e +5 recusas) e a validação local (+5 acertos em saúde, recusas constantes). A queda de quatro em SIHRD9 com instruções cai para um acerto em projeção estrita. D.1 não editou o SQL nesse conjunto. A contribuição dos candidatos é inconclusiva (+9 acertos, −11 recusas). Examinar CPT.NOVAL e CPT.NOGROUND na finalista, sem regras por conjunto. Uma passagem limita a atribuição de diferenças entre gerações.

**Próxima decisão · RQ2.** Testar se perfis e cobertura de relações melhoram a seleção de campos e as junções. Comparar H.4 − D.1 nos seis conjuntos e F.4 − F.3 no SIHRD9, conferindo o contrato de F.3 nos cinco SQLite antes de completar as lacunas. Usar a mesma amostra, EX média em saúde com e sem SIHRD9, ganhos, perdas, falhas e recusas por conjunto. Conferir mecanismos sem usar os desfechos na geração. Auditoria pendente a US$ 0 em API. Cinco amostras de F.4 exigem 500 gerações se F.3 for compatível. Reorçar antes da coleta, ainda sem autorização.

### 22 de dezembro de 2026 · RQ2 e RQ4 · Separar desenvolvimento do agente e fechamento do artigo

**Decisão do Paper 2.** Os 17 contrastes e os quatro controles CPT delimitam o artigo. A trilha exploratória continua em paralelo. As [tabelas da RQ1](../experiments/ablation/components/rq1.md) já incluem o par histórico original de C.3 e D.1 no SIHRD9, sem importar uma repetição da P9.1.

**RQ2 encerrada com limite.** A hipótese era que perfis e cobertura ajudariam a selecionar campos e junções. Na [matriz](../experiments/ablation/components/matrix.csv), H.4 contra D.1 em saúde ganhou 20 e perdeu 15, com +1,50 p.p. em média (+1,00 nos três EHR). Perdeu uma recusa correta líquida em eICU e outra no MIMIC-III. O saldo não justifica acrescentar uma etapa separada de perfil. F.3 acertou 276/514, contra 327/514 de D.1, mas venceu no SIHRD9 (60 contra 51). F.4 contra F.3 teve três ganhos e quatro perdas apenas nesse conjunto. Suspender as 500 gerações SQLite, preservando os cinco pares como ausentes e a contribuição das relações como inconclusiva. [Fontes e limites](../experiments/ablation/components/README.md#rq2--perfis-e-relações). Reanálise dos agregados, US$ 0 em API.

**Próxima decisão do artigo · RQ4.** Determinar se há SQL bruto compatível e falhas elegíveis para G.1 − D.1 nas mesmas 600 posições. Primeiro verificar identidade e compilação local, US$ 0 de API. Só orçar uma revisão por falha elegível, no máximo 600, após verificar os rascunhos. Exigir mais acertos de EX sem perda de recusas para recomendar o reparo. Nenhuma coleta autorizada por esta decisão.

**P9.1 · RQ3 e RQ5.** Geração concluída, pontuação ainda aberta na verificação. O [leitor](../research/priority9_review.py) recusa resultados parciais. Após os selos e o relatório, conferir as posições, as fontes e os pares nos 6.675 itens, nos 600 de desenvolvimento e nos 6.075 restantes. Preservar o contraste registrado H.14 sem documentação − D.1, a média dos quatro conjuntos de saúde e a sensibilidade nos três EHR. Comparar o par D.1 − C.3 no SIHRD9 como repetição separada. Sem inferência adicional. O complemento já foi explorado.

**Trilha exploratória · protocolo próprio.** [Implementação e limites](../healthbench_lab/README.md). Testes com cliente simulado e SQLite sintético, US$ 0 em API. Ainda sem avaliação em banco real. Para uma futura comparação, congelar modelo, snapshot autorizado, família, limiar e orçamento antes de acessar desfechos. Não incluir estas condições na matriz v2.

| Hipótese | Comparação e dados | Critério antes de promover | Custo por pergunta, fora a indução |
|---|---|---|---|
| RQ2 · reduzir contexto ajuda em esquemas largos | `focus-v1` contra H.10 sem documentação e controle de formato, nos cinco SQLite de desenvolvimento | Reduzir entrada preservando chaves e recusas, melhorar EX média nos EHR e divulgar regressões em BIRD e Spider | Uma geração por condição, seleção local |
| RQ4 · a execução sinaliza erros recuperáveis | `repair-v1` contra o próprio rascunho nos SQLite, separar erro, vazio e NULL | Mais ganhos que perdas sem piorar recusas, examinar respostas vazias válidas | Uma geração e no máximo uma revisão |
| RQ4 · concordância permite reduzir risco | `confidence-v1` contra o mesmo primeiro SQL, recusa total e acordo só de execução nos EHR, calibração em famílias separadas | Melhorar RS(10) com cobertura explícita, verificar EX, recusas e precisão em famílias reservadas | Uma geração e até duas verificações adicionais |

### 23 de dezembro de 2026 · P9.1 encerrada · RQ3 e RQ5

**Evidência.** O [relatório integral](../experiments/ablation/v2/luna-full/README.md) documenta 50.593 previsões verificadas, uma passagem de Luna, 37.191 chamadas confirmadas e US$ 15,04 estimados. Duas tentativas incertas mantêm US$ 1,25 de reserva dentro dos US$ 21. Os [pares](../experiments/ablation/v2/luna-full/contrasts.csv) separam as 600 posições de desenvolvimento e as 6.075 restantes. As duas partes vêm de bases conhecidas.

**RQ3.** A hipótese de que descrições induzidas substituem o dicionário não encontrou apoio no SIHRD9. A troca de fonte na H.14 produziu 11 ganhos e 67 perdas. Com a indução ativa, disponibilizar o dicionário acrescentou 48 acertos líquidos no rascunho e sete na revisão. No BIRD o saldo da documentação foi +5 e no Spider foi zero. No SIHRD9, D.1 e C.3 tiveram os mesmos 261 acertos nesta repetição.

**RQ5.** Contra D.1, H.14 sem documentação teve 204 ganhos e 171 perdas nas 3.733 respondíveis de saúde. A [média por conjunto](../experiments/ablation/v2/luna-full/rq5.csv) foi +0,55 p.p. em saúde e +1,15 nos três EHR (intervalo exploratório por família de +0,15 a +2,17). Houve empate líquido no eICU e queda de 1,25 p.p. no SIHRD9. As 47 recusas corretas adicionais vieram acompanhadas de 44 recusas indevidas adicionais em saúde.

**Decisão.** Relatar dependência documental no SIHRD9 e efeitos heterogêneos nas bases conhecidas. O ganho da revisão sobre o próprio rascunho concentrou-se no SIHRD9 documentado. Sem documentação, H.14 não ganhou nem perdeu acertos frente a H.10. Preservar H.10 sem documentação como candidata de desenvolvimento e H.14 como referência da rodada integral. A P9.1 não confirma transferência prospectiva e não autoriza outra coleta. O [artigo](../paper/generalization/main.tex) separa a Tabela III dos estudos de desenvolvimento.

## Perguntas e decisões científicas

| Pergunta | Comparação principal | O que faria mudar a conclusão |
|---|---|---|
| **RQ1** Quanto acrescentam valores, instruções e validação local ao esquema? | B contra A, C.3 contra B, D.1 contra o mesmo C.3 bruto | Se só C.3 melhorar, atribuir a diferença ao pacote de instruções. Comparar com o avaliador sensível à caixa para interpretar D.1. |
| **RQ2** Perfis e relações observáveis ajudam a escolher medidas e junções? | H.4 contra D.1 com os mesmos candidatos, F.4 contra F.3 com o mesmo planejamento | Examinar as questões com junções e perdas de linhas. Um perfil pode sugerir cardinalidade sem estabelecer a unidade de análise. |
| **RQ3** Como varia o desempenho ao trocar ou retirar fontes de descrição no rascunho e na revisão? | H.14 sem documentação contra H.14 sem indução. Medir também cada remoção contra H.14 completa, H.10 com e sem documentação e H.8 contra H.7 | Separar o efeito de retirar uma fonte do efeito de trocar de fonte. Se o ganho ficar restrito ao dicionário local, reportar dependência documental. |
| **RQ4** Quando a revisão corrige mais respostas do que estraga? | G.1 contra D.1, H.14 contra H.10 e H.13, e H.14 sem documentação contra H.10 sem documentação | Contar mudanças, ganhos, perdas e custo tanto no total quanto nos acionamentos. O ganho contra H.13 inclui mudanças nas alternativas de revisão. |
| **RQ5** O efeito sem documentação persiste entre esquemas e domínios com Luna? | H.14 sem documentação contra D.1 nos seis conjuntos. Onde a documentação existe, mostrar também H.14 completa contra D.1 | Mostrar resultados por banco e sem SIHRD9. Um ganho concentrado em um banco sustenta uma conclusão local. Replicar em novos esquemas e outro modelo antes de ampliar a alegação. |

**Prioridade para o artigo** — RQ3 e RQ5 sustentam a contribuição sobre autonomia e transferência. RQ1, RQ2 e RQ4 explicam o mecanismo e os limites. Os [16 braços principais](../experiments/ablation/v2/README.md) incluem comparadores e rascunhos compartilhados. As outras 26 variações permanecem reproduzíveis para diagnóstico e suplemento. O número de variantes não constitui evidência independente.

## Que conhecimento o agente recebe?

Os níveis descrevem recursos disponíveis. Algumas variantes seguem caminhos paralelos. L3 e L4 permitem comparar duas fontes alternativas.

| Nível | Evidência ou intervenção | Exemplos |
|---|---|---|
| L0 | Pergunta, esquema, dialeto e relógio aplicável | A |
| L1 | Valores candidatos, especificação de saída e validação de literais | B, C.3, D.1 |
| L2 | Perfil, cardinalidade, ordem temporal e cobertura observada | E, F.4, H.4 |
| L3 | Descrições induzidas pelo modelo com esquema e perfil | H.8, H.10 sem documentação |
| L4 | Documentação externa autorizada | H.7, F.6 no SIHRD9 |
| L5 | Catálogo com tipos, observações, descrições e proveniência | H.10 completa quando há documentação |
| L6 | Revisão seletiva com as fontes permitidas no respectivo braço | H.14 e seus controles |

Exemplo sintético. Duas datas ordenadas sugerem início e término. A ordem sozinha não determina qual data rege um indicador mensal. Classificar a evidência como declarada, observada, induzida ou documentada. Para afirmar que uma regra de negócio foi recuperada, exigir definição independente e casos em que as interpretações levam a respostas diferentes. Uma coincidência de execução é insuficiente. Quando faltarem evidências para resolver a ambiguidade, auditar também a decisão de se abster.

## Protocolo de análise proposto

1. **Separar populações.** Usar as 600 perguntas de desenvolvimento. A P9.1 inclui também o complemento de 6.075, que já foi explorado. Mostrar MIMIC-IV, eICU, MIMIC-III e SIHRD9 individualmente. Spider e BIRD são referências de domínio geral. O SIHRD9 também difere em idioma, motor e avaliador. Evitar atribuir a uma dessas dimensões um efeito observado em um único conjunto.
2. **Fixar o desfecho.** EX inclui todas as respondíveis, inclusive falhas e abstenções indevidas. Reportar recusas corretas e tentativas nas irrespondíveis, cobertura, falhas e CM estrutural separadamente. Todos os itens irrespondíveis pertencem aos três EHR sem documentação. O efeito de retirar documentação sobre recusas é inestimável nesta população. Não preencher denominadores vazios com zero.
3. **Priorizar efeitos pareados.** Em RQ5, estimar a diferença de EX sem documentação contra D.1 por conjunto e a média com peso igual entre os quatro conjuntos de saúde. Exibir a sensibilidade sem SIHRD9. Em RQ3, estimar a diferença entre as duas fontes separadamente em cada conjunto documentado. Mostrar numeradores, denominadores, ganhos, perdas e diferenças em pontos percentuais. Distinguir reuso de uma previsão de uma geração independente.
4. **Quantificar incerteza antes de concluir.** Para o artigo, planejar intervalos de 95% com reamostragem pareada por família onde identificável e por banco nos conjuntos com vários bancos. Preservar famílias compartilhadas entre esquemas. Quando só houver um banco e faltarem grupos identificáveis, limitar a inferência ao conjunto observado. Se houver testes de superioridade, fixar previamente a família de contrastes e corrigir por Holm. Para alegar substituição, definir e justificar uma margem de não inferioridade antes de uma coleta independente. Ausência de significância não demonstra equivalência.
5. **Investigar erros e custo.** Auditar ganhos, regressões e uma amostra de acertos estáveis com critérios independentes, incluindo duplicação, granularidade, entidade, datas e literais. Separar custo de preparação por banco, custo marginal por pergunta, latência, revisões e custo com rascunhos. Identificar correções guiadas pelo gabarito apenas como diagnósticos. Registrar estabilidade por repetição e modelo.
6. **Testar transferência prospectiva.** Congelar o código, os contrastes, as fontes autorizadas e o orçamento antes de selecionar um esquema de saúde ainda não usado no desenvolvimento. Validar referências separadamente. Registrar a intervenção humana necessária para conectar o banco. Qualquer regra ou ajuste específico retira a condição do teste de autonomia. Replicar os contrastes centrais em modelo aberto com protocolo e custo próprios.

## Plano de experimentos para o CBMS 2027

**Estado em 23 de dezembro de 2026.** A [v2 em c2e87cd](https://github.com/MaiconKevyn/general-health-agent/tree/c2e87cd05f786be949fca8103df3b65aa230a369/experiments/ablation/v2) implementa as condições e os contrastes. A amostra de desenvolvimento inclui os três controles medidos. A [P9.1](../experiments/ablation/v2/luna-full/protocol.md) terminou com nove condições. Os [resultados integrais](../experiments/ablation/v2/luna-full/README.md) foram conferidos no diário selado. O [piloto de custo](../experiments/history/luna-pilot-r1/README.md) usa R1. Este plano propõe a ordem de trabalho. Não autoriza coleta, uso de API ou transferência de dados.

### 1. Delimitar a população e as fontes

| Partição da [população congelada](../experiments/ablation/v1/population.json) | Bancos | Respondíveis | Irrespondíveis | Documentação externa disponível |
|---|---:|---:|---:|---|
| SIHRD9 v3.2 | 1 | 400 | 0 | Dicionário autorizado |
| EHRSQL 2024 · MIMIC-IV Demo, validação | 1 | 931 | 232 | Nenhuma |
| EHRSQL · eICU, teste | 1 | 1.204 | 588 | Nenhuma |
| EHRSQL · MIMIC-III, teste | 1 | 1.198 | 588 | Nenhuma |
| Spider dev | 20 | 1.034 | 0 | Rótulos de colunas |
| BIRD Mini-Dev | 11 | 500 | 0 | Descrições de campos, sem dicas por pergunta |
| **Total** | **35** | **5.267** | **1.408** | |

SIHRD9 é o único banco de saúde com documentação externa nesta matriz. Ele usa português e DuckDB. Os demais usam SQLite. Retirar o dicionário preserva o acesso autorizado aos 17 catálogos públicos de vocabulário como dados. Registrar a disponibilidade de cada fonte, sua cobertura por campo e o que chegou ao modelo. Separar documentação ausente, informação disponível mas não recuperada e definição recuperada mas ignorada.

Os seis conjuntos servem à comparação retrospectiva. Na [auditoria de famílias](../experiments/2026-12-22-audit/development.csv), 1.037 das 3.119 respondíveis do complemento EHR compartilham família com a amostra de desenvolvimento no próprio esquema. Separar famílias vistas e inéditas onde houver identificação. Excluir do contexto do agente IDs, famílias, respostas, consultas de referência e informações da avaliação.

### 2. Escopos integrais históricos da v2

A tabela registra os totais integrais do executor para reprodução histórica. Os comandos abaixo não selecionam a amostra de desenvolvimento.

| Escopo | Condições | Previsões aplicáveis | Finalidade |
|---|---:|---:|---|
| **Prioritário** | **9** | **50.593** | Fonte de conhecimento e transferência. Permite também examinar H.14 contra o próprio rascunho. |
| Principal da v2, grupo `core` | 16 | 97.318 | Todos os 17 contrastes das cinco perguntas. |
| Completo | 42 | 264.593 | Mais 26 condições exploratórias para diagnóstico. |

Para conferir apenas o tamanho dos escopos no [ambiente do executor](../experiments/ablation/runner-r1.md#preparação-e-simulação), sem abrir bancos ou chamar modelos, use os comandos abaixo.

```bash
python -m research.paper2 plan --variants c3 d1 h7 h8 h10 h10_nodoc h14 h14_nodoc h14_noind
python -m research.paper2 plan --group core
python -m research.paper2 plan
```

A matriz completa reserva 252 combinações entre condição e conjunto. Há 11 inaplicáveis, incluindo F.6 nos cinco conjuntos SQLite e os dois controles sem documentação nos três EHR. H.7 nesses EHR repete D.1 e H.4 no SIHRD9 repete E.1. Identificar as repetições sem contar evidência independente. As 264.593 previsões excluem 15.757 posições inaplicáveis. Previsões não equivalem a chamadas.

Antes de coletar, registrar em estudo próprio o commit, ambiente, versões dos dados e avaliadores, hashes, escopo, política de falhas, ordem dos pedidos, limites de tentativas, custo máximo e permissões por fonte. Auditar as referências e a separação entre geração e avaliação. Verificar se nenhuma máscara deixa uma descrição no catálogo, no índice, no rascunho ou na revisão. Interromper diante de exposição indevida, divergência de hashes ou orçamento esgotado. Manter lotes incompletos identificados, sem extrapolar resultados.

Para a próxima etapa, usar somente as posições fixas de desenvolvimento e uma passagem por condição e conjunto. A P9.1 permanece separada.

### 3. Avaliar os contrastes na amostra

**E1 · Origem do conhecimento (RQ3).** Estimar, em cada conjunto documentado, EX de `h14_nodoc` menos EX de `h14_noind`. O primeiro conserva descrições induzidas e o segundo conserva definições externas. Comparar também H.14 completa contra cada remoção, H.10 contra `h10_nodoc` e H.8 contra H.7. Usar os sinais de [contrasts.csv](../experiments/ablation/v2/contrasts.csv). Nos três EHR, `h14_noind` fica sem ambas as fontes de descrição. Ali é possível estimar o acréscimo da indução. Nos bancos documentados falta a célula sem ambas as fontes. A v2 não identifica a interação de um fatorial completo. A troca de fonte pode alterar a recuperação e a autorização para revisar, além do texto lido pelo modelo.

**E2 · Transferência (RQ5).** Para cada conjunto, subtrair EX de D.1 da EX de H.14 sem documentação. Usar `h14_nodoc` no SIHRD9, Spider e BIRD e `h14` nos três EHR. A média simples dos quatro efeitos em saúde é o resumo principal. Mostrar separadamente os três EHR, cada domínio de controle e o contraste adicional com toda a documentação disponível. Um saldo positivo restrito ao SIHRD9 limita a conclusão a esse contexto. Publicar também qualquer queda de recusas corretas e aumento de tentativas nas irrespondíveis.

**E3 · Mecanismos (RQ1, RQ2, RQ4).** Usar a matriz por componente e completar somente lacunas autorizadas. D.1 reaproveita C.3. H.14 e `h14_nodoc` revisam respectivamente H.10 e `h10_nodoc`. O braço `h14_noind` produz seu próprio rascunho interno. Separar conflitos detectados, revisões acionadas, mudanças propostas, vetos, correções e regressões. Uma relação observada pode sugerir uma alternativa. Em H.14, a troca precisa de apoio explícito da pergunta ou de uma definição autorizada. Comparar no total e, como diagnóstico, nos casos ativados. Registrar chamadas adicionais sem debitar duas vezes o mesmo rascunho.

### 4. Verificar significado e transferência prospectiva

**E4 · Auditoria independente.** Proposta de amostragem para congelar antes da coleta. Sortear até 20 perguntas por conjunto de saúde, cinco em cada estrato de RQ5 (ganho, perda, acerto estável, erro estável). Censar estratos menores sem repor casos de outro estrato. Selecionar ainda até dez irrespondíveis por EHR, divididas igualmente entre recusa e tentativa do agente sem documentação. Registrar semente, tamanhos e frações. Analisar separadamente as divergências de RQ3 no SIHRD9 com o mesmo desenho e deduplicar perguntas na leitura. Reportar por estrato, sem transformar essa amostra balanceada em prevalência global.

Dois revisores, sem rótulos de variante ou pontuação, registram primeiro a entidade, a unidade de contagem, o evento temporal, a multiplicidade das junções e a regra de abstenção com base em fontes independentes. Depois examinam as descrições, evidências e consultas em ordem aleatória. Classificar cada escolha como sustentada, contradita ou indeterminável. Medir a fração sustentada entre decisões determináveis e reportar a fração indeterminável, recusas, discordâncias e adjudicação em separado. Usar exemplos sintéticos discriminantes quando duas leituras coincidirem no banco. Preservar a EX original. Sem revisão independente, limitar as conclusões à concordância com a referência.

**E5 · Banco inédito.** Antes de abrir o próximo esquema, definir critérios de inclusão, permissões e um conjunto de perguntas e famílias independentes com avaliadores externos ao desenvolvimento. Incluir perguntas irrespondíveis e convenções locais com definições verificáveis. Definir o tamanho pelo número esperado de pares discordantes e pela precisão desejada. Congelar o método e reservar o banco até o teste. Medir tempo até a primeira resposta, tempo humano, intervenções, alterações no adaptador e qualquer mapeamento manual. Comparar D.1 e a cadeia sem documentação na primeira conexão. Se houver dicionário, repetir o contraste de fontes de E1 em condições isoladas. Manter o gabarito inacessível até concluir as previsões. Separar toda adaptação guiada pelos erros em uma nova fase de desenvolvimento. Um banco adicional oferece uma replicação localizada. Sem ele, apresentar apenas a comparação nos esquemas conhecidos.

**Comparador externo.** A [revisão dirigida](revisao-literatura-paper-2.md) registra quais métricas têm denominadores compatíveis. O [EHRNavigator](https://doi.org/10.1038/s44401-026-00149-1) já explora esquemas clínicos sem mapeamento manual. A contribuição em teste é medir o efeito da origem das descrições na geração e na revisão do SQL. Antes de alegar vantagem sobre outro agente, verificar se há implementação e licença compatíveis, igualar partição, fontes, modelo, orçamento, formato de resposta e avaliador. Registrar qualquer comparação adicional em protocolo próprio. Resultados publicados em outro cenário servem para contextualização.

### 5. Preparar resultados e decidir o formato

- **Tabela principal.** Por conjunto, apresentar EX pareada, ganhos, perdas, intervalos, cobertura, falhas e recusas com denominadores. No SIHRD9, apresentar também projeção exata. Manter os avaliadores originais e identificar sensibilidades separadamente.
- **Figura de proveniência.** Mostrar quanto cada fonte muda a decisão antes e depois da revisão, com veto, erros introduzidos e custo. Separar a evidência prospectiva da retrospectiva.
- **Custo e viabilidade.** Orçar preparação por banco, indução, rascunhos, revisões e novas tentativas com tarifas datadas. Reportar custo por pergunta para um lote de tamanho N como custo de preparação dividido por N mais custo marginal médio. Medir latência mediana e p95, tempo humano e limites de acesso. Não extrapolar o piloto de R1 sem conferir o perfil da v2.
- **Reprodução e privacidade.** Publicar somente protocolos, hashes autorizados, código e agregados revisados. Manter em ambiente privado dados, perguntas, previsões, planos gerados, catálogos e diários. Registrar versão, condições de uso e enquadramento ético de cada fonte antes de coletar.

**Cronograma proposto e condicionado às autorizações.** A [chamada do CBMS 2027](https://2027.cbms-conference.org/call-for-papers) prevê artigo regular de seis páginas em inglês no formato IEEE em duas colunas, incluindo figuras e referências. A [trilha THALAMUS](https://sites.google.com/uniupo.it/thalamus/call-for-papers) é a primeira opção pelo foco em agentes e dados de saúde. A trilha principal também é compatível. Selecionar uma única trilha. O [prazo oficial de submissão](https://2027.cbms-conference.org/copia-di-journal-special-issue) é 20 de janeiro de 2027 às 23h59 AoE.

| Janela proposta | Entrega e decisão |
|---|---|
| 22–26 dez. | Acompanhar a P9.1 congelada. Conferir permissões, ética, autores e revisores. Reservar o banco inédito. |
| 27 dez.–4 jan. | Após o fechamento da P9.1, verificar integridade e pareamento para E1 e E2. Limitar E3 aos mecanismos observáveis nas nove condições. |
| 5–11 jan. | Conduzir E4 e, se os pré-requisitos forem atendidos, E5. Registrar lacunas sem adaptar o método ao teste. |
| 12–16 jan. | Fechar análise pareada, incerteza, efeitos negativos, custos e limitações. Revisar alegações à luz das evidências disponíveis. |
| 17–20 jan. | Revisar autoria e afiliações, originalidade, declaração de uso de IA, aprovação ética ou dispensa justificada e consentimento aplicável. Conferir PDF e referências. |

Se houver apenas resultados preliminares suficientes para sustentar uma contribuição delimitada, avaliar o formato curto de até quatro páginas. Se faltarem permissões, evidência mínima ou condições éticas, adiar a submissão. O sistema permanece experimental e sem validação assistencial.
