# Parecer científico para o CBMS 2027

**Parecer anterior à replicação.** A recomendação de avaliar outro gerador foi atendida no [último estudo](resultado-segundo-modelo.md). As observações abaixo descrevem a versão original de dez tabelas.

20 de dezembro de 2026 · Revisão técnica assistida por IA, sem parecer de revisores do evento ou de especialistas clínicos.

[Manuscrito](../paper/main.tex) · [BibTeX](../paper/references.bib) · [Como compilar](../paper/README.md) · [Versão anterior](../paper/history/2026-12-20-variability.tex) · [Guia dos experimentos](guia-experimentos-cbms.md)

## Parecer

**Recomendo manter a candidatura a artigo regular e concluir as pendências antes do envio.** O enquadramento que considero mais convincente é o de avaliação de sistemas de consulta clínica. O mérito é mostrar como distinguir três fontes de divergência que uma única acurácia mistura. A novidade algorítmica dos componentes isolados é limitada. Uma submissão centrada em superioridade do agente teria uma objeção forte, pois o controle simples empatou no desenvolvimento e o ganho externo da validação foi zero pelo avaliador principal.

A [chamada do CBMS 2027](https://2027.cbms-conference.org/call-for-papers) inclui IA confiável, informática em saúde e métodos computacionais. O artigo regular deve relatar pesquisa original concluída, com resultados substanciais. O limite padrão de seis páginas já inclui referências e ilustrações. A revisão é simples-cega e o PDF deve identificar autores e afiliações. Verificar a chamada novamente antes do envio.

## Originalidade e trabalhos mais próximos

Foi uma leitura direcionada de trabalhos sobre EHRSQL, vinculação de valores, abstenção, avaliação por execução e sensibilidade das respostas. A busca incluiu ACL Anthology, NeurIPS, ICLR, PhysioNet e os repositórios dos benchmarks. Não fizemos revisão sistemática nem estabelecemos prioridade histórica.

| O que já existe | Onde o artigo se diferencia e até onde a evidência vai |
|---|---|
| [EHRSQL](https://papers.nips.cc/paper_files/paper/2022/hash/643e347250cf9289e5a2a6c1ed5ee42e-Abstract-Datasets_and_Benchmarks.html) e a [tarefa de 2024](https://aclanthology.org/2024.clinicalnlp-1.62/) já avaliam consultas clínicas e perguntas irrespondíveis. [AIRI](https://aclanthology.org/2024.clinicalnlp-1.43/) e [LTRC-IIITH](https://aclanthology.org/2024.clinicalnlp-1.66/) usam mecanismos explícitos de recusa. | Comparamos a abstenção direta na mesma família de instruções com e sem emissão de plano. O desfecho é o custo das recusas adicionais em perguntas respondíveis. Os dados de validação, o modelo e o tratamento de erros limitam comparações com o ranking da competição. |
| [ClinSQL](https://aclanthology.org/2026.eacl-long.64/) inclui critérios clínicos e raciocínio sobre coortes em MIMIC-IV. | O estudo mede concordância com consultas de referência em versões adaptadas. Só podemos chamar uma resposta de falso negativo no sentido da polaridade do resultado de referência. |
| [BRIDGE](https://aclanthology.org/2020.findings-emnlp.438/), [Xu et al.](https://aclanthology.org/2025.coling-main.289/) e [PV-SQL](https://aclanthology.org/2026.findings-acl.1286/) já usam conteúdo do banco, tratam erros de valor ou verificam restrições. | O contraste C.3/D.1 fixa cada geração e modifica apenas grafias elegíveis. O controle NOCASE é essencial para avaliar quanto a regra de unicidade realmente acrescenta. |
| [DIN-SQL](https://papers.nips.cc/paper_files/paper/2023/hash/72223cc66f63ca1aa59edaec1b3670e6-Abstract-Conference.html) decompõe o problema. [SQLPrompt](https://aclanthology.org/2023.findings-emnlp.39/) usa consistência na seleção de candidatos. | Mantemos uma geração por pergunta e rodada. As repetições medem variação por pergunta. Nenhum candidato é selecionado por votação ou por desempenho. |
| [Zhong et al.](https://aclanthology.org/2020.emnlp-main.29/) testam consultas em várias instâncias. [Dr.Spider](https://openreview.net/forum?id=Wc5bmZZU9cy) perturba entradas. [FLEX](https://aclanthology.org/2025.naacl-long.228/) reavalia erros de classificação da métrica EX. | Fixamos os dois SQLs, alteramos dados clínicos e distinguimos mudanças só da referência, só da previsão ou de ambas. As intervenções têm cobertura desigual. Uma divergência indica comportamentos diferentes e não decide qual consulta é clinicamente preferível. |

A contribuição defensável está no desenho conjunto e no diagnóstico dos avaliadores. O [código externo fixado](https://github.com/glee4810/EHRSQL/blob/01241a3c55bda895561c76923251ea2421d2e892/evaluate.py#L35) converte a consulta inteira para minúsculas. Essa transformação pode apagar justamente a intervenção em avaliação. O [repositório da versão externa](https://github.com/glee4810/EHRSQL/tree/01241a3c55bda895561c76923251ea2421d2e892) também explica por que valores embaralhados servem para testar SQL sem permitir inferência clínica.

## O que as comparações identificam

| Pergunta | O que mantivemos fixo | Resultado e interpretação |
|---|---|---|
| O plano ajuda a recusar? | B.1 e B.2 usam a mesma tarefa e o mesmo modelo, mas chamadas distintas. | B.2 teve 11, 39 e 32 recusas corretas adicionais em MIMIC-IV, eICU e MIMIC-III. Também deixou 11, 55 e 8 respondíveis adicionais sem resposta. São saldos de 82 e 74 sobre denominadores diferentes. Não é um saldo de oito benefícios. A mudança inclui contrato de saída e validação. |
| D.1 melhora a EX? | A mesma previsão é pontuada antes e depois de validar grafias. | Em três rodadas, ganho médio de 5,69 p.p. em MIMIC-IV, com intervalo por família de 3,30 a 8,26. Nos dois testes externos o ganho foi zero em cada rodada. Com caixa preservada, o ganho médio foi de 3,05 e 6,07 p.p. A EX de D.1 permaneceu fixa e a de C.3 diminuiu. [Análise pareada](variabilidade-geracoes.md). |
| A referência continua concordando quando os dados mudam? | Ambos os SQLs e o relógio ficam fixos. A seleção exige concordância integral original e exclui 22 casos normalizados. | Dos 2.147 pares, 703 divergiram em ao menos uma cópia. Em 399 de 543 divergências de capitalização, só a referência mudou. Sem essa intervenção, 287 divergiram. Descontando ainda vazio contra nulo e diferenças mínimas, restaram 126. São análises posteriores. [Contrafactuais](robustez-semantica.md). |
| A acurácia média representa a estabilidade individual? | Mesmas perguntas, bancos e configuração em três gerações, preservando a rodada histórica. | O desvio padrão entre rodadas ficou entre 0,39 e 0,68 p.p. Em 467 das 3.333 respondíveis o acerto variou, incluindo 384 com execução bem-sucedida nas três rodadas. No eICU, R2 para R3 teve 49 acertos recuperados e 65 perdidos. A queda líquida de 16 esconde 114 mudanças. [Transições](../experiments/2026-12-20-variability/switches.csv). |

## Objeções prováveis e tratamento no artigo

| Prioridade | Objeção que um parecerista pode levantar | Tratamento e risco remanescente |
|---|---|---|
| Alta | O sistema aprende regras de qualquer hospital? | A introdução define o escopo de *database-agnostic*. O banco já é escolhido e o agente recebe o esquema completo e um relógio. A recuperação não contém regras por hospital. Os adaptadores de benchmark e a construção das cópias são específicos. Não há teste de descoberta de regras institucionais, outros dialetos ou implantação. |
| Alta | Outra combinação de prompts com pouca novidade? | A introdução e a discussão dão prioridade aos três contrastes e aos resultados negativos. Em desenvolvimento, NOCASE reproduziu os desfechos de D.1. Não há evidência de vantagem da unicidade nos casos avaliados. Não se reivindica estado da arte. |
| Alta | A transferência mede repetição de templates? | Relatamos separadamente as perguntas com e sem coincidência textual de template. O ganho de C.3 sobre A cai de 16,85 para 4,42 p.p. no eICU e de 17,81 para 6,57 no MIMIC-III. Pode haver paráfrases e diferenças de dificuldade nos grupos. O conjunto clínico pertence à mesma família de benchmarks. [Análise de transferência](resultados-transferencia.md). |
| Alta | Os autores escolheram um avaliador favorável? | O original permanece primário. A preservação de caixa aparece como sensibilidade. O avaliador alternativo modifica o tratamento das previsões e mantém as referências fixas. D.1 foi estudado externamente depois da inspeção de C.3. |
| Alta | Divergências em cópias representam erros ou risco para pacientes? | A tabela contrafactual explicita a seleção e a sobreposição. Cópias sintéticas podem violar premissas do próprio gabarito. A revisão de polaridade é técnica, assistida por IA. A [revisão independente](../experiments/2026-12-20-clinical-review/README.md) segue futura. |
| Média | Os resultados são estatisticamente independentes? | Intervalos por famílias mantêm as três respostas juntas e condicionam-se às coletas. IDs diferentes não asseguram independência. Uma única geração por configuração inicial, carga local, escolhas posteriores ao desenvolvimento e um único modelo limitam a inferência. Os intervalos são descritivos e não corrigem comparações múltiplas. |
| Média | É possível reproduzir tudo? | As tabelas são reconstruídas sem API. A reexecução SQL depende de entradas e previsões privadas. O identificador do modelo não é um snapshot imutável. Os resultados de uma nova geração podem mudar. [Procedimentos](../paper/README.md). |
| Média | Dez tabelas diluem a mensagem em seis páginas? | Mantivemos os resultados para rastreabilidade e encurtamos os métodos. Se a identificação dos autores aumentar a paginação, priorizar as Tabelas V a X e resumir a ablação de desenvolvimento. Não reduzir a fonte ou margens do modelo IEEE. |

## Decisão editorial e pendências

1. **Manter o título nesta revisão** para preservar a identidade do projeto no Solaris. O risco é o leitor interpretar *reliable abstention* como garantia. Um título alternativo mais focado seria *How Scoring, Repeated Generation and Database Changes Affect Clinical Text-to-SQL Evaluation*.
2. **Antes de enviar**, confirmar autores, ordem, afiliações e contatos. Documentar aprovação, dispensa ou justificativa institucional, consentimento quando aplicável, licenças e autorização de processamento externo. Não inferir dispensa ética a partir da disponibilidade pública. A página do [MIMIC-IV Demo](https://physionet.org/content/mimic-iv-demo/2.2/) identifica o recurso e os créditos.
3. **Revisão humana final** dos métodos e afirmações, incluindo a assistência de IA na implementação, análise e escrita. O manuscrito contém agradecimento explícito seguindo a [orientação do IEEE](https://open.ieee.org/author-guidelines-for-artificial-intelligence-ai-generated-text/). Os autores precisam confirmar sua exatidão.
4. **Prioridade experimental**, se houver recursos adicionais, é avaliar o protocolo congelado fora da família EHRSQL ou com um segundo modelo. A repetição atual informa a variabilidade de uma configuração. Uma nova variante ajustada nos mesmos dados não resolve a objeção de validade externa.

O parecer não estima probabilidade de aceitação. Não houve revisão clínica, nova coleta do modelo nem alteração dos resultados congelados nesta etapa.
