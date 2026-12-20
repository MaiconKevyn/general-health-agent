# CR-1 · Revisão clínica independente de consultas SQL

Versão de 20/12/2026. Plano definido antes de receber pareceres humanos. Uso da coordenação. Entregar a cada avaliador somente seu formulário e as [instruções neutras](avaliador.md). O plano contém a composição da amostra.

## Pergunta e limites

Em que medida a consulta avaliada e a consulta de referência representam a intenção clínica de cada pergunta? A unidade é a pergunta, avaliada uma vez por pessoa. Julgar a adequação de cada SQL, sem presumir que o gabarito seja clinicamente correto. Duas consultas podem ser defensáveis mesmo com resultados diferentes. A revisão é retrospectiva, dirigida e independente da pontuação congelada. Não estima a taxa de erros na população, a segurança clínica ou o efeito causal da validação.

## Amostra fixa

Fonte em [estudo semântico](../2026-12-19-semantic/README.md), commit de origem `da554e4`. Seleção a partir de `cases.csv`, com manifesto e anotações verificados. Não substituir perguntas difíceis, repetir casos ou escolher novas perguntas após os pareceres.

| Esquema | Negativas incorretas | Positivas incorretas | Contraexemplos booleanos | Outros contraexemplos | Ganhos | Total |
|---|---:|---:|---:|---:|---:|---:|
| MIMIC-IV | 5 | 6 | 1 | 2 | 5 | 19 |
| eICU | 18 | 2 | 3 | 1 | 5 | 29 |
| MIMIC-III | 9 | 0 | 2 | 2 | 5 | 18 |
| Total | 32 | 8 | 6 | 5 | 15 | 66 |

Os 40 erros de polaridade estão em `fn` ou `fp`. A única perda de desenvolvimento já está em `fp`. Os 11 contraexemplos têm `test=witness` e são contados uma única vez, mesmo se divergiram nas duas cópias. Os 15 ganhos são exclusivamente os casos amostrados com `gain` em `strata`. Não usar todas as transições de ganho. Os grupos são disjuntos.

Em todos os estratos, mostrar a referência e o SQL efetivo de D.1 após o processamento principal do respectivo avaliador. A pergunta sobre ganhos é se o SQL final é defensável, sem revelar a versão anterior. A seleção dos ganhos usa C.3r em MIMIC-IV e a sensibilidade à caixa nos esquemas externos. A revisão dos contraexemplos julga a lógica sem revelar o desfecho das datas deslocadas. Não há nova geração, execução dos pares para produzir diagnósticos ou exposição de resultados durante a leitura. Acertos estáveis fora da seleção não fazem parte desta rodada.

## Responsabilidades e cegamento

1. A coordenação confere a autorização de uso e acesso aos materiais e a decisão institucional aplicável antes da distribuição. Registra em ambiente restrito as qualificações, conflitos, exposição anterior à análise, versão dos pacotes e datas. Não coletar nomes no formulário.
2. Designar dois avaliadores independentes com experiência clínica e capacidade de interpretar SQL e perguntas em inglês. Preferir profissionais fora do desenvolvimento, sem acesso prévio aos rótulos. Declarar vínculo e conflitos antes de começar. Reservar um terceiro avaliador qualificado para desempate. Conflito que comprometa a independência requer substituição antes da distribuição.
3. A coordenação guarda a chave separadamente. A ordem das 66 perguntas e os códigos aleatórios diferem entre os cadernos. A referência ocupa A em 33 perguntas e B nas demais, com posições invertidas entre os dois leitores para cada caso. A posição não é previsível pelo código. Guardar os pacotes e suas somas para reprodução da alocação. Não regenerar a chave após distribuir.
4. O HTML contém somente código aleatório, pergunta, relógio fixo, catálogo de tabelas e colunas, SQLs A e B e campos neutros. Apresentar as mesmas opções a todos. Ocultar banco nominal, gabarito, versão do agente, estrato, pontuação, rótulos da IA, resultados, justificativas, SQL anterior e identidade dos demais avaliadores. Os nomes das tabelas, o relógio, os padrões de sintaxe e o conteúdo podem sugerir a origem. Não prometer cegamento perfeito. A coordenação conhece a chave.
5. A apresentação padroniza palavras-chave e espaços com conferência da árvore SQL antes da substituição dos IDs. O símbolo P1 substitui o identificador do paciente na pergunta e nas duas consultas, apenas dentro do item. Não é uma garantia de anonimização. A base e as saídas reais não acompanham os pacotes. Não publicar os HTMLs gerados, a chave, respostas ou dados pessoais.

## Coleta

- Antes dos casos reais, usar somente o exemplo fictício para praticar o bloqueio, as escolhas, o salvamento e a retomada. Resolver dúvidas sobre a rubrica antes da coleta. Não sugerir uma resposta esperada. O treino não entra na análise.
- Cada avaliador trabalha sozinho nos 66 casos. Sugerir três sessões de 22 com pausas livres. Sem buscar soluções, usar IA, executar SQL, consultar o artigo ou discutir casos. A coordenação registra desvios, interrupções e dúvidas de procedimento em separado.
- Na fase 1, registrar o que seria necessário para responder e classificar a clareza da pergunta. Depois de confirmar, a interpretação fica bloqueada na interface. Na fase 2, avaliar A e B separadamente, o possível impacto, a principal divergência, a confiança, o reconhecimento prévio e a justificativa. A interface é local e não impede inspeção do arquivo ou reinício. O bloqueio é procedimental.
- Em ambiguidade, avaliar cada consulta frente a leituras clínicas razoáveis registradas antes de vê-las. Não penalizar apenas por outra redação ou estratégia. Uma consulta adequada deve preservar população, evento, unidade, tempo, agregação e informação ausente relevantes. Marcar indeterminada se o julgamento depender de convenção ou metadado indisponível. Justificar cada escolha.
- Exigir 66 registros por pessoa. Devolver lacunas ao próprio avaliador sem revelar resultados. Distinguir “indeterminada” de campo ausente. Se houver desistência, documentar, manter os arquivos restritos e não completar respostas por inferência. Obter outro caderno independente completo antes da análise primária. Registrar quem foi substituído e por quê.

## Análise fixada antes da coleta

Preservar os dois JSON finais originais com SHA-256 e horário de recebimento. Somente após receber ambos, conferir correspondência ao caderno e alinhar por chave privada, invertendo as posições A/B conforme o item. Não calcular concordância comparando diretamente as letras.

| Referência | D.1 | Classe nominal |
|---|---|---|
| Adequada | Adequada | Ambas adequadas |
| Adequada | Inadequada | Somente referência |
| Inadequada | Adequada | Somente D.1 |
| Inadequada | Inadequada | Nenhuma adequada |
| Qualquer avaliação indeterminada | Em qualquer lado | Indeterminada |

O desfecho primário é a concordância bruta dos dois avaliadores sobre as cinco classes antes da adjudicação, com numerador e denominador. Mostrar também matriz 5 × 5 (linhas R1, colunas R2, células ausentes valem zero) e kappa nominal de Cohen. Usar `κ = (Po − Pe)/(1 − Pe)`, com `Pe` dado pela soma dos produtos das proporções marginais. Se `Pe = 1` ou o grupo for vazio, relatar kappa indefinido. A classe indeterminada permanece no denominador. Como sensibilidade, excluir casos em que qualquer leitor declarou exposição. Descrever por estrato as classificações e o número de casos, sem extrapolar. Comparar os motivos clínicos e a avaliação da referência separadamente da EX.

## Adjudicação e encerramento

- Congelar a concordância inicial. Encaminhar ao terceiro leitor toda discordância na adequação de qualquer lado, impacto, clareza ou motivo, e qualquer caso com baixa confiança, exposição ou indeterminação de adequação. Não revelar o motivo do encaminhamento, pareceres prévios ou origens. Ele recebe um novo caderno cego apenas com os itens sinalizados.
- Depois da terceira leitura, alinhar posições pela chave. Nos casos encaminhados, usar a classe majoritária entre leitores sem exposição se houver pelo menos dois votos coincidentes. Se não houver maioria, manter “sem consenso” distinto de “indeterminada”. Em casos não sinalizados, conservar a classe comum. Manter motivos divergentes visíveis apenas no registro restrito da coordenação. Qualquer discussão posterior é qualitativa e não altera os votos originais.
- Registrar os números recebidos, incompletos, reconhecidos, encaminhados e sem consenso, com a classe final e os desvios de protocolo. Publicar somente agregados revisados pela coordenação após verificar privacidade e termos de uso. Manter a análise técnica anterior e a EX congeladas. Não declarar validação clínica antes do encerramento. Aplicar o prazo de retenção e a política de descarte acordados com a instituição.
