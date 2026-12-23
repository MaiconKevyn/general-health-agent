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

Das 55 correções clínicas, 52 envolvem duas colunas de títulos de diagnósticos ou procedimentos. Todos os oito ganhos no BIRD vêm de uma coluna. Não há base para afirmar que o agente aprendeu regras de negócio nem que a checagem de unicidade supera uma comparação textual simples. A contribuição mais defensável é quantificar a dependência de EX das convenções de armazenamento e da normalização do avaliador e mostrar como uma grafia incompatível pode ocultar um erro temporal. O resultado nulo do controle é central para essa interpretação.

## Pacote mínimo que eu defenderia

| Prioridade | Decisão antes de submeter | Quando parar |
|---|---|---|
| Congelamento concluído | D.1 e o controle usam o mesmo SQL bruto de C.3 por pergunta. As três condições compartilham uma geração. | Manter os arquivos de cada estudo e o escore original, inclusive falhas. |
| Transferência entre esquemas concluída | [C.3 melhorou sobre A](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/resultados-transferencia.md). O [efeito adicional de D.1](resultados-d1-transferencia.md) foi zero no protocolo original e positivo na sensibilidade que preserva caixa. | Reportar os dois modos com denominadores e famílias. A família de benchmarks comum e os valores embaralhados limitam a validade externa. |
| Controle simples concluído | NOCASE coincidiu com D.1 no desenvolvimento. Os três acertos extras externos desapareceram ao reexecutar as falhas. | Não reivindicar superioridade da unicidade. Nenhuma comparação externa verificada tinha grafias ambíguas. |
| Revisão técnica concluída | A [auditoria nos três esquemas](revisao-semantica.md) identificou 32 FN, oito FP e seis contraexemplos entre os 350 acertos booleanos. | Distinguir no artigo discordância de resultado, hipótese semântica e divergência em cenário sintético. Manter o escore congelado. |
| Análise computacional | [Robustez semântica](robustez-semantica.md) do D.1 congelado em oito intervenções por esquema. | Preservar o escore original, contar perguntas distintas e relatar a sensibilidade ao protocolo. |
| Trabalho futuro | [Revisão clínica independente](../experiments/2026-12-20-clinical-review/README.md). | Retomar somente com avaliadores qualificados. Não alegar segurança assistencial a partir de concordância de SQL. |
| Variação entre gerações | [Três rodadas clínicas de D.1](variabilidade-geracoes.md), com as mesmas perguntas e o contraste pareado com C.3. | Relatar dispersão entre rodadas, mudanças por pergunta e intervalos condicionais por família. Não extrapolar para outros modelos ou hospitais. |
| Obrigatória para envio | Confirmar autoria, afiliações, originalidade, licença e termos de envio dos dados ao provedor, decisão institucional de ética ou justificativa aplicável e consentimento quando pertinente. | Conferir os requisitos da chamada separadamente da descrição do tratamento de dados na seção 5.4. |

## Decisão editorial

A [última replicação](resultado-segundo-modelo.md) cobre os cinco conjuntos com um segundo modelo do mesmo provedor. Encerramos a coleta. O estudo continua limitado por uma única rodada do mini, pelos padrões de inferência de cada modelo e pela família EHRSQL compartilhada. O próximo trabalho é editorial. Um estudo com outro provedor, por exemplo Gemini no Google Cloud, requer verificar equivalência do contrato de saída e autorização para o novo fluxo de dados.

Manter no texto principal o controle A, a melhor configuração anterior pertinente e o par C.3r/D.1. Condensar a ablação B.1/B.2 e o desenho fatorial em uma tabela ou parágrafo. Preservar os resultados completos no material de reprodução. Preferir o termo “mesmo agente em esquemas SQLite distintos” a uma alegação ampla sobre qualquer banco ou aprendizagem autônoma de regras clínicas. Incluir efeitos negativos, cobertura de dicionários, limites de caixa ASCII, timeouts e o custo de acesso a colunas fora do perfil inicial.

Manter a meta de artigo regular com escopo metodológico. A avaliação externa e o teste de robustez usam benchmarks. A falta de validação clínica limita as conclusões. A seção 5.4 descreve o uso dos dados e da API. O [guia do manuscrito](../paper/README.md#conferência-antes-do-envio) reúne as verificações para submissão, incluindo os dados de autoria ainda em aberto.
