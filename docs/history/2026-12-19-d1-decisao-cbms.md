# CBMS 2027 · Quando encerrar as variações

**Recomendação de pesquisa — encerrar o desenvolvimento exploratório no D.1.** O projeto já permite responder a perguntas sobre recuperação lexical, planejamento explícito, projeção, empates, validação de grafia e abstenção. Outra versão escolhida pelo melhor resultado em EHRSQL valid ampliaria a seleção sobre o mesmo conjunto. A prioridade agora é verificar se a conclusão sobrevive a controles difíceis.

## O que a conferência pede

A [chamada oficial do CBMS 2027](https://2027.cbms-conference.org/call-for-papers) inclui informática em saúde, IA confiável e avaliação de sistemas. Para artigo regular, pede pesquisa original concluída com resultados substanciais. O PDF em inglês deve usar o formato IEEE de duas colunas. Seis páginas incluem referências, figuras e anexos, com até duas adicionais pagas. Revisão simples-cega exige nomes e afiliações. A chamada não estabelece um número mínimo de variantes, repetições ou uma meta de acurácia. Trabalhos preliminares cabem na categoria curta de até quatro páginas. Submissão anunciada para 20 de janeiro de 2027 às 23h59 AoE. Revalidar antes do envio.

As recomendações seguintes são critérios internos para uma submissão defensável. Não estimam probabilidade de aceitação.

## Contribuição a defender

**Quanto a validação local de grafias acrescenta à consulta de um agente de geração única em bases clínicas, e em que situações esse aumento de EX esconde erros semânticos?** O par C.3r e D.1 compartilha uma resposta real por pergunta. Isso separa a mudança local da variação do gerador. O desenho permite identificar erros introduzidos pela intervenção, custo de acesso ao banco e quais famílias concentram o ganho.

- A [apresentação de Moraes et al. no CBMS 2026](https://easychair.org/smart-slide/slide/GRms) descreve um agente específico para SIH-RD e um controle com o mesmo modelo. Citar a publicação final, quando identificada, e delimitar a contribuição nova. Explicitar qualquer reutilização de código, dados e texto. Os percentuais de um conjunto de 120 questões em português não servem como comparação direta neste estudo.
- [Xu et al., COLING 2025](https://aclanthology.org/2025.coling-main.289/) já abordam identificação e correção de erros de valores. [Tian e Zhang, ACL Findings 2026](https://aclanthology.org/2026.findings-acl.1286/) estudam consultas auxiliares e verificação por regras. Evitar reivindicar pioneirismo na consulta de valores. Nosso teste restringe a intervenção a literais com grafia única e mede seu efeito pareado, sem nova inferência do modelo.
- O [EHRSQL 2024](https://aclanthology.org/2024.clinicalnlp-1.62/) enfatiza decisões confiáveis. Relatar EX, cobertura, falsas tentativas e RS separadamente. Com D.1, a política de abstenção é idêntica por construção. Uma melhora em RS por mais SQLs corretos não demonstra melhora em reconhecer perguntas sem resposta.

## Evidência para parar

Das 55 correções clínicas, 52 envolvem duas colunas de títulos de diagnósticos ou procedimentos. Todos os oito ganhos no BIRD vêm de uma coluna. Não há base para afirmar que o agente aprendeu regras de negócio nem que a checagem de unicidade supera uma comparação textual simples. A contribuição mais defensável é quantificar a sensibilidade de EX às convenções de armazenamento, identificar quando uma correção de grafia revela um erro temporal e testar a transferência desse efeito. O resultado nulo do controle é central para essa interpretação.

## Pacote mínimo que eu defenderia

| Prioridade | Decisão antes de submeter | Quando parar |
|---|---|---|
| Essencial | Congelar C.3 e D.1 e preservar todos os resultados, inclusive negativos. Fixar um desfecho primário e separar comparações exploratórias. | Uma comparação causalmente interpretável da etapa local nos mesmos SQLs, com ganhos, perdas, cobertura e incerteza. |
| Essencial para alegar transferência | Concluir a [avaliação externa já iniciada](../experiments/2026-12-19-transfer/README.md) em eICU e MIMIC-III. O protocolo atual vai de A a C.3. Registrar separadamente a aplicação de D.1 aos SQLs de C.3 antes de observar seus efeitos externos. | Avaliar os dois esquemas sem reajuste. Reportar por banco, por família compartilhada ou distinta e verificar dependência de convenções. A mesma família de benchmarks e os valores embaralhados impedem inferir eficácia hospitalar. |
| Controle de simplicidade concluído, exploratório | [O controle com igualdade sem distinção de caixa](resultado-baseline-d1.md) teve o mesmo status nas 895 consultas reexecutadas. Apenas três comparações eram ambíguas. | Encerrar o contraste de desenvolvimento. Não há superioridade observada da verificação de unicidade. Repetir este controle na avaliação externa sem reajustar a regra. |
| Essencial para interpretar risco | Revisão independente das perdas e amostra estratificada dos ganhos e casos mantidos por alguém com domínio clínico e SQL, com regra escrita para ambiguidades, desacordos e respostas vazias. | Classificar se a semântica melhorou, piorou ou continua inconclusiva. Um ganho de EX por coincidência precisa ser explicitado. |
| Desejável | Se houver orçamento, completar três gerações independentes do par focal por conjunto. Já há duas gerações de C.3 no desenvolvimento, mas a primeira orientou a hipótese e o teste retrospectivo não é uma réplica confirmatória. | Aplicar o validador congelado uma vez a cada saída, sem duplicar chamadas. Mostrar variação e preservar o agrupamento por pergunta. Não repetir toda a grade de prompts. |
| Obrigatória para envio | Confirmar autoria, afiliações, originalidade, licença e termos de envio dos dados ao provedor, decisão institucional de ética ou justificativa aplicável e consentimento quando pertinente. | Remover os marcadores provisórios somente quando essas informações estiverem documentadas. |

## Decisão editorial

Manter no texto principal o controle A, a melhor configuração anterior pertinente e o par C.3r/D.1. Condensar a ablação B.1/B.2 e o desenho fatorial em uma tabela ou parágrafo. Preservar os resultados completos no material de reprodução. Preferir o termo “mesmo agente em esquemas SQLite distintos” a uma alegação ampla sobre qualquer banco ou aprendizagem autônoma de regras clínicas. Incluir efeitos negativos, cobertura de dicionários, limites de caixa ASCII, timeouts e o custo de acesso a colunas fora do perfil inicial.

Eu priorizaria o artigo regular após as verificações essenciais, mesmo que o efeito externo seja nulo. Um limite bem demonstrado pode sustentar uma contribuição empírica. Se a avaliação externa e a revisão dos erros não forem viáveis, reduzir a alegação ao estudo de desenvolvimento em um esquema clínico e reconsiderar o formato curto. O manuscrito atual continua um rascunho.
