# Investigation-v3 · Fase A de detecção

**RQ4.** Nas mesmas 600 perguntas da H.21, observações locais melhoram a prioridade dada aos pares em que nenhuma candidata acerta? A triagem anterior atingiu 27 desses 97 erros em saúde. O desenho é exploratório e foi motivado por esses totais conhecidos. Nenhuma proposta de correção, mudança de resposta, coleta integral ou avaliação clínica.

## Entradas e custo

Autenticar a ordem, a fotografia, o relógio e os pares H.14 sem documentação e D.1 do arquivo local da H.21. Incluir todas as posições, mesmo SQLs idênticos, concordâncias, falhas e abstenções. Reaproveitar os pares, a rota e as notas históricas. Os planos das investigações anteriores viam os SQLs e não servem como interpretação independente.

Uma única chamada a gpt-6-luna por posição com pergunta, nomes declarados de tabelas e colunas autorizadas, dialeto e relógio disponível. Não enviar consultas, resultados, valores amostrados, identificadores de casos, dicas, julgamentos, famílias ou gabaritos. Perguntas podem conter valores. Armazenamento desativado no pedido. Até 1.536 tokens de saída. Estimativa incremental de US$ 0,24 a 0,36 e teto conjunto de US$ 0,45. Reservar o custo em trânsito e interromper em caso de entrega incerta. Selar as respostas antes das análises locais.

## Dois diagnósticos locais

Compartilhar o mesmo plano por pergunta. Luna indica suporte, operação, unidade, medida, tempo, filtros, agrupamento e denominador. Exigir trecho literal, descartar campos fora do esquema e registrar essas perdas. Em resposta inválida, manter o par com prioridade mínima. Campos sugeridos são hipóteses. Não inferir convenções institucionais de frequências.

- **Controle estrutural.** Examinar cada SQL normalizado. Somar três por operação ausente, dois por medida ou denominador ausente, dois por tempo ausente, até três por campos de restrição ausentes, dois por agrupamento ausente, dois por contagem de entidades sem distinção ou grupo e um pela chave ausente nessa contagem. Adicionar dois se o plano sinaliza falta de suporte. Consulta não analisável recebe um. Para recusa usar três, um ou zero conforme suporte claro, ambíguo ou ausente.
- **Investigação.** Somar somente sinais observados. Até uma consulta de leitura por alternativa com escopo disponível, no máximo três campos da lista autorizada e 4.096 linhas após junções e filtros, antes de agregar. Limite de cinco segundos por consulta. Reusar o mesmo agregado na mesma fotografia e consulta. Sinais de repetição de unidade em contagem distinta omitida valem três, variação em campo omitido e nulos em chave contada valem dois cada. Repetição em junção agregada, nulos em denominador, medida inteiramente nula e ausência de linhas sob filtros fora de contagem ou existência valem um cada. Cada sinal conta uma vez por lado. Falta de escopo, falha ou limite preservam o controle. Nenhum sinal isolado comprova erro.
- **Prioridade.** Ordenar pelo menor risco entre as alternativas e depois pela soma, ambos decrescentes. Desempate pelo SHA-256 do pedido em ordem crescente, estável na ordem original. Não usar a rota histórica, a identidade do conjunto ou notas para calcular os riscos. Selar os diagnósticos antes do vínculo às notas.

## Análise e decisão

Fixar o mesmo número de vagas da H.21. Ordenar em conjunto as 400 posições de saúde e avaliar as primeiras 70, inclusive irrespondíveis. Para os seis conjuntos, ordenar as 600 posições e avaliar as primeiras 89. Relatar as contribuições de cada conjunto, o empate no corte e a sensibilidade ao desempate. Não usar cotas específicas por banco. Medir também o alerta absoluto com risco mínimo de três nos dois lados.

O alvo é uma pergunta respondível sem nenhum resultado aceito entre as duas candidatas, incluindo falhas e recusas indevidas. Relatar precisão entre encaminhamentos, cobertura de todos os erros compartilhados e dos excluídos da revisão, falsos positivos, acertos e recusas corretas da v1 expostos, falhas e custo. A H.21 é uma referência de encaminhamento para escolha, não um detector originalmente treinado para esse alvo. Avaliar ganhos e perdas de detecção entre os braços na mesma pergunta. As respostas da v1 ficam inalteradas. Não interpretar alertas como ganhos de EX.

Só considerar discutir a fase B se a investigação alcançar mais erros em saúde que o controle e que a H.21, sem expor mais decisões corretas da v1 que a H.21 no mesmo orçamento. Caso contrário encerrar esta candidata na fase A. Nenhum resultado autoriza nova coleta. A regra de promoção do projeto exige evidência integral de EX e recusas. Continuam necessárias famílias e uma fonte inéditas para confirmar transferência.
