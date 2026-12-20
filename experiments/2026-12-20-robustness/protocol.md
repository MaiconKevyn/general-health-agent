# Robustez semântica do SQL congelado · RSQ-1

Plano local de 20/12/2026, anterior à execução desta extensão exploratória. Commit de origem 135099176370e620c13d0d4002935595d5562134. Incorporamos a sondagem anterior conhecida, sem considerá-la uma replicação independente. A revisão clínica CR-1 fica para trabalho futuro. Não há pareceres humanos.

## Pergunta e unidade

Quantos acertos por execução do D.1 deixam de coincidir com a referência em pelo menos uma instância modificada? Hipótese direcional de trabalho: ampliar as perguntas e intervenções revela divergências além das 11 já observadas. Usar todos os 2.169 acertos respondíveis (722 MIMIC-IV validação EHRSQL 2024, 709 eICU e 738 MIMIC-III testes EHRSQL v1.5.0). A seleção vem do manifesto semântico de 19/12 e da avaliação principal de cada conjunto. Conferir hashes das fontes, SQL efetivo, alinhamento e resposta original de referência. Fixar SQL de ambos os lados, pergunta, relógio e processamento. Sem regeneração, reajuste de literais ou mudança de EX. Custo incremental de API zero.

## Intervenções independentes

Criar uma nova cópia SQLite do original para cada cenário e esquema. Usar o original em leitura como controle. Nunca acumular intervenções. Adaptar apenas a construção das cópias ao esquema, fora do agente.

| Nome | Alteração |
|---|---|
| day1, day30, day365 | Subtrair respectivamente 1, 30 ou 365 dias de todos os TIMESTAMP. Manter hora e intervalos. Um dia testa proximidade de fronteiras. |
| upper | Maiúsculas ASCII em rótulos clínicos de diagnósticos, procedimentos ou tratamentos, exames, itens, medicamentos, vias e origem ou tipo de admissão. Preservar IDs. |
| missing | Apagar medidas numéricas em linhas com chave divisível por três. Usar apenas campos anuláveis de sinais vitais e, nos MIMIC, medições de laboratório e saídas. |
| ties | Fazer coincidir horários de observação no primeiro horário do mesmo dia, mesma internação de UTI e mesmo item quando aplicável. Altera horários além de produzir empates. |
| duplicate | Duplicar uma vez observações com chave divisível por cinco, usando nova chave. |
| episode | Copiar a primeira observação por item de cada passagem pela UTI para o início da próxima passagem da mesma pessoa, se posterior. Usar as chaves de destino e nova chave do evento. |

Nos três últimos cenários, usar apenas observações sem cobrança direta em chartevents ou vitalperiodic. Preservar declarações de esquema, cardinalidade nas atualizações, chaves e ligações das novas linhas. Conferir integridade física, comparar alterações esperadas com as realizadas e hashes originais. Os esquemas publicados já apresentam incompatibilidades de chaves estrangeiras (inclusive referências polimórficas de custos), portanto validar as novas ligações explicitamente. Não inferir plausibilidade clínica das cópias.

## Desfechos

Exigir acerto pelo avaliador original e igualdade integral original (multiconjunto de tuplas serializadas, sem truncamento ou arredondamento). Excluir do denominador primário os 22 acertos por normalização já identificados e qualquer falha ou deriva no controle. Registrar esses itens separadamente. Contraexemplo exige divergência no avaliador e nas linhas integrais na mesma cópia. Confirmar por segunda execução de cada par discordante na mesma instância e exigir os mesmos resultados integrais e escores. Falha, instabilidade ou divergência exclusiva de formato não são contraexemplos confirmados. Preservar as falhas, sem substituir por novas tentativas seletivas.

Reportar por esquema e cenário o número de pares válidos, com mudança em algum lado e com contraexemplo. Por pergunta usar a união dos contraexemplos sobre as elegíveis. Classificar os demais em concordância nos oito cenários ou inconclusivo. Mostrar também a análise de casos completos, sobreposição com os 11 contraexemplos prévios, inversões binárias, vazio versus nulo, ausência versus informação, diferenças puramente numéricas escalares até 0,000001 e demais divergências. Comparar com o subconjunto de acertos booleanos originais e com a seleção anterior. Sem somar contagens sobrepostas ou converter diferenças sintéticas em taxa clínica ou novo placar. Não testar a capacidade do agente de se adaptar a dados alterados. A amostra é condicional ao acerto original e as perguntas compartilham moldes.

Inspeção estrutural anterior ao teste: 104 linhas de chartevents no MIMIC-III não associam simultaneamente paciente, internação e UTI a icustays. Não duplicar ou transportar essas linhas. Ao transportar, exigir início da UTI seguinte posterior também ao horário da observação copiada. Em empates, agrupar também por paciente e admissão nos MIMIC. Na execução, conferir o controle e repetir pares divergentes em conexão nova. Guardar resumos por pergunta sem conteúdo clínico. Registrar tanto o universo inicialmente pontuado quanto o de igualdade integral.
