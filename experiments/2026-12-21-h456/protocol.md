# H.4–H.6 · Protocolo anterior à geração

Base d04973055291ce473419625112a0b2ddb600fb05. Usar o ambiente de D.1 com DuckDB 1.5.5, SQLGlot 30.41.0 e o [protocolo de amostragem](../2026-12-21-samples/README.md) de H.3. Conferir o banco, as 600 posições, os relógios, as auditorias e os hashes dos módulos, das entradas e dos controles antes da coleta. Gravar em diretório novo e privado. Usar GPT-6 Luna padrão, store=false, uma geração por condição e pergunta (1.800), até 24 chamadas simultâneas, ordem intercalada por semente 20261221456. Preservar respostas individuais e retomar apenas as ausentes.

## Hipóteses independentes

Todos os braços usam a mensagem de C.3, a recuperação de valores categóricos e a validação local de grafia de D.1. No SIHRD9 usar o adaptador DuckDB de D.1 com séries locais, apenas os catálogos aprovados e o esquema original. Nenhum dicionário externo, exemplo, rótulo, ID, resultado do avaliador ou gabarito na geração.

- H.4 acrescenta apenas o perfil estatístico de E.1. Esperamos que o perfil ajude a escolher campos sem perder candidatos de D.1. Em SIHRD9 equivale conceitualmente a repetir E.1.
- H.5 acrescenta apenas o plano temporal, quando a pergunta e os campos do DDL indicarem datas concorrentes segundo o seletor de H.2 sem perfil ou documentação. Conferir a consistência do plano com o SQL como em H.1. Nos demais casos repetir D.1 sem alterar a chamada. Esperamos reduzir erros de evento preservando a projeção de C.3.
- H.6 acrescenta a lista ordenada dos campos solicitados antes do SQL na mesma resposta. Conferir localmente a quantidade de expressões externas quando determinada. Abster em divergência, preservar análise inconclusiva, sem cortar colunas com base na referência. Esperamos reduzir projeções excedentes observadas na família H.

## Avaliação

Contraste primário de cada variante contra D.1 histórico nas mesmas posições (18 testes bilaterais de McNemar exato, Holm a 5%). Outros contrastes por pergunta são exploratórios, inclusive F.3, F.6 quando disponível, H.1, H.2, H.2r e H.3. Não escolher acertos entre gerações. Pontuar em leitura com os mesmos avaliadores de H.3, seis trabalhadores SQLite e uma fila DuckDB. Relatar EX e CM-DAVINT nas respondíveis, incluindo erros e abstenções no denominador, modo exato no SIHRD9, cobertura, recusas corretas e tentativas nas irrespondíveis, custos estimados às tarifas históricas, latências, ativações e rejeições locais. Conferir os hashes de todos os pares antes de publicar apenas métricas derivadas.

Recortes por rota, largura do SELECT e regressões prévias são diagnósticos posteriores. Não usar a referência para modificar SQL. Há variação entre coletas, diferenças entre avaliadores e reutilização de perguntas de desenvolvimento. EX não atesta equivalência semântica nem transferência para hospitais reais.
