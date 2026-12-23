# Literatura · técnica publicada, componente e o que mudamos

Revisão dirigida de 22 de dezembro de 2026 · Paper 2 · Resultados congelados até [8753a5e](https://github.com/MaiconKevyn/general-health-agent/tree/8753a5e). A rodada P9.1 em andamento fica fora da análise.

[Projeto](projeto.md) · [Manuscrito e fontes](../paper/generalization/README.md) · [Protocolo P9.1](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/ablation/v2/luna-full/protocol.md)

**Conclusão.** Há evidência de que o agente resolve tarefas em esquemas distintos sem treino supervisionado específico por banco. O melhor argumento científico é medir quando uma fonte ajuda a formular o SQL e quando há respaldo para modificar uma consulta. A superioridade de desempenho, o pioneirismo da arquitetura e a transferência prospectiva continuam em aberto.

## Como foi feita a comparação

Busca dirigida em artigos e repositórios de EHRSQL, MIMIC, eICU, SIH/SUS, Spider e BIRD, acompanhada de busca por trabalhos sobre inferência de metadados, proveniência, revisão de SQL e seleção de candidatos. A revisão verificou nos artigos a partição, o denominador, a disponibilidade de evidência e o treinamento. Alguns antecedentes estão disponíveis como preprints. A busca não é uma revisão sistemática nem comprova ineditismo. Os resultados publicados por terceiros não foram reexecutados.

As comparações externas usam as séries históricas de D.1 com Luna nas partições integrais. Para H.14 e seus controles, esta revisão considera 100 perguntas de desenvolvimento por conjunto. EX é a fração de consultas aceitas sobre as respondíveis, incluindo falhas e abstenções indevidas. Em conjuntos com perguntas irrespondíveis, a acurácia global abaixo inclui recusas corretas. F1 de execução, F1 de respondibilidade e o escore de confiabilidade RS(10) medem propriedades diferentes.

## 1. MIMIC-IV · EHRSQL 2024

A [descrição oficial da tarefa, tabela 1](https://aclanthology.org/2024.clinicalnlp-1.62.pdf) separa validação, com 1.163 perguntas, de teste, com 1.167. Para comparar com [nossa D.1](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-19-d1/metrics.csv), a referência é a validação dos [experimentos de Jo et al., tabelas 1, 2 e 4](https://aclanthology.org/2024.clinicalnlp-1.61.pdf). O valor de desenvolvimento do PLUQ é reportado pelos autores fora do placar oficial. Há diferenças de modelo, treino, filtragem e possivelmente revisão do benchmark.

| Sistema na validação | RS(0) | RS(10) |
|---|---:|---:|
| GPT-4 Turbo Preview com quatro exemplos, Jo et al. | 63,52 | −301,22 |
| General Health Agent D.1, Luna | 79,45 | −118,31 |
| Flan-T5-base ajustado, Jo et al. | 82,11 | 70,94 |
| PLUQ, GPT-3.5 ajustado com filtragem, Jo et al. | 90,37 | 88,65 |

Nossa D.1 acertou 722/931 respondíveis e recusou corretamente 202/232 irrespondíveis. Os 924 acertos rendem 79,45 em RS(0). As 200 respostas SQL divergentes e 30 tentativas indevidas recebem penalidade dez. As nove abstenções indevidas valem zero. Assim, RS(10) = 100 × (924 − 10 × 230) / 1.163 = −118,31. Mesmo uma política que recusasse corretamente todas as 30 tentativas indevidas, mantendo os demais resultados, ainda teria RS(10) negativo. Decidir se a pergunta é respondível resolve apenas parte da exposição ao erro. Esse último cálculo é diagnóstico contrafactual.

O maior ganho em pontos percentuais de D.1 sobre C.3r nesse lote foi a validação local de literais sobre o próprio rascunho C.3r. Os acertos passaram de 668 para 722, ganho de 5,80 pp com [intervalo por famílias de 3,43 a 8,50 pp](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-19-d1/clinical_bootstrap.csv). Em eICU e MIMIC-III, a avaliação original normalizou diferenças de caixa e a D.1 manteve os resultados da C.3. Ver [sensibilidade à normalização](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-19-d1-transfer/README.md).

## 2. MIMIC-III e eICU · EHRSQL original

**Comparação mais próxima em arquitetura.** [Qian et al., EHRNavigator, figura 3 e métodos](https://www.nature.com/articles/s44401-026-00149-1) usam o teste MIMIC-III com 1.198 respondíveis e 588 irrespondíveis. O artigo informa acurácia na partição completa e recusas corretas no subconjunto irrespondível. A versão exata dos arquivos e o código do avaliador não foram igualados.

| Sistema | Acurácia nos 1.786 | Recusas corretas nas 588 |
|---|---:|---:|
| D.1 com Luna | 66,63% | 76,87% |
| EHRNavigator com GPT-4o | 79,3% | 87,8% |
| EHRNavigator com Claude Opus 4.8 | 84,3% | — |

Nossa acurácia global é (738 + 452) / 1.786. Os 61,60% de EX consideram somente as 1.198 respondíveis. O desnível global de 12,67 a 17,67 pp reúne diferenças entre modelo, acesso, estratégia e avaliação. EHRNavigator também testa uma instituição externa, o que torna sua evidência de primeiro contato particularmente relevante.

**Referência supervisionada.** [Lee et al., NeurIPS 2022, tabela 5](https://arxiv.org/pdf/2301.07695#page=9) ajustaram T5 em cada tarefa com famílias de perguntas presentes nos diferentes conjuntos. Usamos a linha T5 com limiar por percentil. Nossos [testes completos](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-19-d1-transfer/metrics.csv) usam a [v1.5.0, com revisões posteriores](https://github.com/glee4810/EHRSQL). O contraste é histórico.

| Teste | F1 respondibilidade D.1 / T5 | F1 execução D.1 / T5 | EX nas respondíveis D.1 / recall de execução T5 |
|---|---:|---:|---:|
| MIMIC-III | 94,09 / 91,4 | 58,59 / 89,9 | 61,60 / 91,1 |
| eICU | 91,28 / 90,8 | 56,97 / 89,5 | 58,89 / 91,6 |

A classificação de respondibilidade se aproxima do sistema supervisionado. A escolha do SQL ainda fica distante. O F1 de respondibilidade não exige acertar o SQL. Ele também não equivale à taxa de recusas corretas.

**Mesmo modelo.** [Park et al., SQLConsensus, preprint, seção 5 e tabela 7](https://arxiv.org/pdf/2612.05176#page=18) registram 29,62% no MIMIC-III e 28,40% no eICU para a consulta inicial do GPT-6 Luna. Usam geração sem raciocínio, valores recuperados via OmniSQL e cinco segundos de execução. A tarefa central é estimar confiança. O tratamento de itens sem SQL na tabela não é suficientemente detalhado para igualar os denominadores. Dividir apenas nossos SQLs corretos por todas as perguntas, atribuindo zero a toda recusa, resulta em 41,32% e 39,56%. É uma sensibilidade aritmética, sem evidência de superioridade controlada.

**Generalização por família.** Os [pares anteriores](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-19-d1-transfer/paired.csv) separam famílias pelo texto normalizado do molde em relação ao MIMIC-IV. Em eICU a D.1 acertou 506/819 (61,78%) em moldes coincidentes e 203/385 (52,73%) nos demais. No MIMIC-III foram 524/848 (61,79%) e 214/350 (61,14%). A diferença é heterogênea. Moldes textualmente diferentes podem ser paráfrases e misturar dificuldades distintas.

## 3. Controles gerais e SIHRD9

| Conjunto | D.1 completa | Referência publicada | Limite |
|---|---:|---|---|
| Spider 1.0 dev | 806/1.034, 77,95% | [Gao et al., DAIL-SQL, tabela 12](https://arxiv.org/pdf/2308.15363), 83,1% com GPT-4 e 83,6% com autoconsistência | Nosso EX usa a instância original. Comparar com dev, sem importar números de teste nem de test-suite. |
| BIRD Mini-Dev SQLite | 239/500, 47,80% | [Pei et al., ROSE, tabela 3](https://aclanthology.org/2026.acl-long.257.pdf#page=6), EX de GPT-4o 52,20% e OpenSearch-SQL 69,37% | A tabela reúne previsões públicas. Usamos zero pistas por pergunta. Versões, entradas e avaliadores podem diferir. |
| SIHRD9 v3.2 | 246/400 inicialmente, 252/400 permitindo séries, 250/400 no modo exato com séries | [Fonseca et al., SBBD 2026](https://doi.org/10.5753/sbbd.2026.249246), 27,5% no DATASUS | O trabalho brasileiro usa outro conjunto de perguntas e ambiente. Não há diferença de desempenho diretamente atribuível ao agente. |

No [teste local com Qwen2.5-Coder 14B](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-20-qwen400/README.md), comparamos na mesma base a adaptação do zero-shot da UFMG com D.1. Foram 145 contra 151 acertos, 28 ganhos e 22 perdas, McNemar bilateral p = 0,480. No critério de projeção exata a diferença cai para dois acertos. A adaptação local não é uma reprodução da coleta brasileira. O [teste de Luna no SIHRD9](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-20-sihrd9/README.md) também mostra por que a política sobre colunas extras precisa ser explicitada.

**O contraste interno mais informativo no Brasil.** Nas mesmas 400 perguntas, o [planejador F.3 e sua versão F.6 com dicionário](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-21-semantics/README.md) passaram de 268/400 para 329/400 (67,00% para 82,25%), com 75 ganhos e 14 perdas. O McNemar bilateral ajustado por Holm para nove contrastes de aceitação foi inferior a 0,001. Com projeção exata, os acertos passaram de 251 para 303. O [protocolo](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-21-semantics/protocol.md) restringiu a recuperação a definições de tabelas e colunas e reconhece que o dicionário foi criado para o sistema. Sua independência em relação às perguntas não foi demonstrada. Essa é evidência de utilidade da documentação nesse ambiente.

## 4. Mapa de precedentes arquiteturais

| Componente do projeto | Precedente verificado | Implicação para a contribuição |
|---|---|---|
| Descoberta, descrição e indexação de esquema clínico | [EHRNavigator, métodos](https://www.nature.com/articles/s44401-026-00149-1) explora tabelas, produz e guarda descrições, recupera por similaridade e executa SQL. | Não reivindicar pioneirismo em descoberta sem mapeamento manual ou em memória de esquema clínico. |
| Vínculo com valores, seleção do esquema e geração assistida | [CHESS](https://arxiv.org/abs/2405.16755) combina recuperação de contexto, seleção de esquema, geração e testes. | Esses componentes têm precedentes fortes. |
| Comparar descrições originais, humanas e geradas | [Wretblad et al., tabela 3](https://arxiv.org/pdf/2408.04691) já variam a origem das descrições no BIRD. | A comparação entre tipos de descrição isoladamente tem precedente. |
| Perfilamento, hipóteses, limites de confiança e origem de metadados | [Rosetta, preprint](https://arxiv.org/abs/2608.07946) usa observações locais para verificar propostas e reter sua proveniência. | Ter um catálogo com origem explícita, por si só, não estabelece novidade. |
| Correção seletiva apoiada por evidências | [MIRA, preprint](https://arxiv.org/abs/2608.06950) verifica itens de memória de correção contra o banco. [RubikSQL-HB, preprint, tabela 2](https://arxiv.org/pdf/2611.32772) distingue acesso a conhecimento, autorização de revisão e revisão por risco. | São comparadores importantes para delimitar o que a política de H.14 acrescenta. RubikSQL-HB usa cinco candidatos e pistas por pergunta numa versão limpa do BIRD Mini-Dev. |
| Exploração local e escolha entre consultas | [ReFoRCE](https://arxiv.org/abs/2502.00675) explora colunas e refina consultas. [CHASE-SQL](https://proceedings.iclr.cc/paper_files/paper/2025/hash/974ff7b5bf08dbf9400b5d599a39c77f-Abstract-Conference.html) compara candidatos em pares. | H.20 e H.21 testam variantes desses princípios, com controles locais próprios. |

### Trilha de engenharia separada

A [implementação experimental](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/healthbench_lab/README.md) adapta a seleção de esquema de [CHESS](https://arxiv.org/abs/2405.16755) com vínculos lexicais e chaves declaradas. A revisão após execução toma [ReFoRCE](https://arxiv.org/abs/2502.00675) como precedente, com uma única revisão. A proposta de abstenção usa concordância de resultados e estrutura inspirada em [SQLConsensus](https://arxiv.org/abs/2612.05176) e separa a utilidade de recusar do acerto SQL. [PLUQ](https://aclanthology.org/2024.clinicalnlp-1.61/) utiliza treinamento e filtragem. G.1 apenas testa compilação com [EXPLAIN](https://sqlite.org/eqp.html). Esses mecanismos diferem da decomposição e autocorreção de [DIN-SQL](https://arxiv.org/abs/2304.11015) e da revisão local de filtros de H.14. Os testes sintéticos dos protótipos não demonstram ganho em benchmark.

### Qual é a diferença que merece investigação?

A [H.14](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/healthbench/h14.py) usa relações empíricas para propor alternativas. A [decisão herdada da H.13](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/healthbench/h13.py) verifica a origem e a citação antes de aceitar uma troca local de campo. O agente pode usar uma descrição induzida para rascunhar ou sugerir alternativas. Uma hipótese induzida ou uma relação observada, isoladamente, não autoriza a troca. É preciso apoio na pergunta ou em uma definição autorizada. A validação restringe o local alterado e protege a projeção e as junções. A existência de uma citação não certifica a correção semântica.

Em um exemplo sintético, as datas de entrada precedem as de alta. A ordem sugere que os campos têm papéis distintos. Para o indicador “internações de julho”, essa observação não determina se a instituição contabiliza o ingresso, a alta ou a competência administrativa. O mecanismo que merece avaliação é a decisão de permitir que uma fonte sugira uma alternativa sem lhe conceder sozinha autoridade para substituir o campo já escolhido.

## 5. O que os resultados internos sustentam

| SIHRD9, mesmas 100 perguntas | Sem dicionário | Com dicionário |
|---|---:|---:|
| H.10, antes da revisão | 54 | 64 |
| H.14, depois da revisão | 54 | 71 |
| Mudança no mesmo rascunho em cada coluna | 0 | +7 |

[Controles de fonte](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/ablation/v2/luna-sample/questions.csv) e [decisões da revisão](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-21-h14/decisions.csv). Com o dicionário, o rascunho ganhou 13 acertos e perdeu três em relação à condição sem dicionário. Após a revisão, foram 20 ganhos e três perdas. Os 17 pontos de diferença final se dividem em dez entre rascunhos e sete no saldo das revisões. A troca de fonte também muda recuperação e geração. A decomposição é descritiva e não identifica sozinha o efeito causal de exigir uma citação.

* Em 600 perguntas, a H.14 acionou 130 revisões. As 11 mudanças aceitas citaram o dicionário do SIHRD9. Sete corrigiram erros, duas mantiveram acertos e duas mantiveram erros. Nenhum SQL foi alterado nos outros cinco conjuntos.
* No SIHRD9, [H.7 com dicionário](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-21-h78/README.md) acertou 72/100. H.14 acertou 71, com cinco ganhos e seis perdas frente à H.7. H.14 sem indução acertou 73. A consulta ao dicionário é um controle forte e a revisão não demonstrou superioridade sobre ele.
* Nas 314 respondíveis de saúde, H.14 sem documentação acertou 202 contra 193 da D.1. Os saldos foram +3 no SIHRD9, +1 no MIMIC-IV, +2 no eICU e +3 no MIMIC-III. A média simples das diferenças por conjunto foi +2,93 pp. Nos três EHR, os seis acertos adicionais já estavam presentes na H.10. Comparando H.14 com uma nova geração sem indução, os saldos foram +5, −3 e +2 nos três EHR, respectivamente. A remoção da fonte também altera o rascunho.
* Os [resultados exploratórios](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/ablation/h21/README.md) da H.20 e H.21 chegaram a 202 e 203 acertos em saúde, respectivamente, preservando 68 recusas em 86. A única rodada de desenvolvimento não demonstra transferência para uma instituição nova.

**Formulação defensável para o Paper 2.** O estudo mede como a origem das descrições de campos afeta tanto a geração inicial quanto a decisão de corrigir consultas em bancos de saúde. Na amostra, a revisão corrigiu erros onde havia uma definição local explícita. Os ganhos sem documentação nos três EHR surgiram antes da revisão.

**Limite de identificação.** As nove condições da [P9.1](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/ablation/v2/luna-full/protocol.md) permitem comparar as fontes, medir alterações no mesmo rascunho e localizar ganhos por esquema. Para atribuir um efeito especificamente à regra de autorização seria preciso manter rascunhos, alternativas e votos fixos e variar somente a exigência da fonte. Esse contraste não está na P9.1. Mesmo uma nova execução integral cobre esquemas já explorados. O teste prospectivo em instituição inédita e a avaliação humana independente permanecem fora desta comparação.

## Componentes que podemos isolar

A seleção abaixo liga intervenções publicadas à [matriz de desenvolvimento](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/ablation/components/README.md). Os trabalhos usam modelos, populações e orçamentos diferentes. A unidade de comparação interna é a mesma pergunta com o mesmo avaliador.

| Precedente | O que os autores testaram | Como adaptar e qual efeito conseguimos medir |
|---|---|---|
| [DIN-SQL, §5.6 e tabela 5](https://proceedings.neurips.cc/paper_files/paper/2023/file/72223cc66f63ca1aa59edaec1b3670e6-Paper-Conference.pdf#page=10) | Retiram módulos de vínculo com o esquema, classificação e autocorreção na validação de Spider. | B − A isola candidatos de valores. B.2 − B.1 testa planejamento em uma geração. G.1 − D.1 restringe reparos a erros de compilação. Nenhum desses contrastes replica o classificador de dificuldade. |
| [CHESS, §4.3 e tabela 4](https://arxiv.org/pdf/2405.16755#page=8) | Variam recuperação de contexto, seleção de tabelas e revisão. Comparam a recuperação seletiva com o fornecimento de contexto menos seletivo. | Preservar o esquema e retirar só os candidatos em CPT.NOVAL. Manter a validação local. Em CPT.NOGROUND conservar os candidatos e desligar a validação. H.14 − H.10 testa revisão. Redução do esquema não está isolada nesses pares. |
| [Wretblad et al., tabela 3](https://arxiv.org/pdf/2408.04691#page=8) | Comparam descrições originais, curadas e geradas no BIRD. | H.7 e H.8 comparam fontes simples. Na cadeia com catálogo, retirar cada fonte antes de construir o índice. CPT.NI e CPT.NONE completam o desenho nas duas etapas e permitem detectar redundância entre fontes. |
| [EHRNavigator, métodos](https://www.nature.com/articles/s44401-026-00149-1) | Exploram tabelas clínicas e reutilizam descrições na recuperação de contexto. | Registrar proveniência e custo de preparação do catálogo H.10 por fotografia e condição. H.10 − D.1 inclui várias mudanças. Esse contraste não identifica o efeito isolado da persistência. |
| [Jo et al., PLUQ, tabelas 3 e 4](https://aclanthology.org/2024.clinicalnlp-1.61.pdf#page=6) | Avaliam instruções e filtros de incerteza e execução para perguntas irrespondíveis no EHRSQL 2024. | Separar as 86 irrespondíveis, registrando recusas novas e perdidas a cada remoção. EXPLAIN verifica compilação. Não estima se a pergunta é respondível. |
| [CHASE-SQL, tabelas 4 e 5](https://proceedings.iclr.cc/paper_files/paper/2025/file/974ff7b5bf08dbf9400b5d599a39c77f-Paper-Conference.pdf#page=7) | Separam geração de candidatos e escolha por um seletor treinado com pares. | H.21 escolhe entre dois SQL já produzidos por D.1 e H.14 sem documentação. Comparar a escolha com cada entrada, quantificar trocas e custos. A política com Luna difere do seletor treinado. |

A contribuição a investigar é se a mesma evidência que ajuda a gerar o SQL também justifica alterar um filtro e se o ganho persiste sem documentação em esquemas clínicos distintos. A amostra atual permite descrever essa interação. Ela não estabelece superioridade sobre esses trabalhos.
