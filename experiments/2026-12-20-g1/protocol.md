# G.1 · Revisão de SQL após EXPLAIN

Protocolo anterior à geração. Base `6ddbd8a9b52fd3d8baf98f3572aeea445a3b9c08`, ambiente de D.1, Python 3.14.6, DuckDB 1.5.5, PyYAML 6.0.3, sqlparse 0.6.1. Usar o [manifesto e avaliador](../2026-12-20-sihrd9/inputs.sha256) e [banco](../2026-12-20-sihrd9/database.sha256) do SIHRD9 v3.2. Auditar novamente as 400 referências. Conjunto de desenvolvimento em português com 100 itens por nível. A [rodada anterior](../2026-12-20-qwen400/README.md) motivou a intervenção e seus resultados já são conhecidos. Estudo exploratório em um banco, sem teste cego.

## Hipótese e comparação

O diagnóstico do compilador pode recuperar parte dos erros de resolução. Uma consulta corrigida pode compilar e continuar errada. Uma rejeição indevida também pode remover um acerto. Comparar G.1 com D.1-DuckDB na mesma geração inicial. Repetir as 400 chamadas C.3 do agente, em ordem intercalada por nível como antes, uma por vez, sem repetir o zero-shot histórico. Aplicar a mesma validação de grafia de D.1 a todas. A pontuação de D.1 será medida de novo e separada do valor histórico de 151/400.

Usar Ollama local 0.40.24 e Qwen2.5-Coder 14B Instruct Q4_K_M, SHA-256 `9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849`, contexto 8.192, limite de 1.536 tokens por saída, temperatura 0 e semente 42 em ambas as etapas. Mesma pergunta, DDL de 22 tabelas e possíveis candidatos dos 17 catálogos públicos. Nenhum exemplo, gabarito, ID, nível, família, resultado da avaliação ou linha de internação no prompt.

## Decisão de G.1

1. Em leitura, conferir os limites e a política do executor SIHRD9 e usar EXPLAIN sem ANALYZE. Preservar sem nova geração as consultas aprovadas. Abstenções e saídas inválidas da primeira chamada não são regeneradas. Bloqueios por segurança e esgotamento do orçamento local não geram chamadas.
2. Somente diante de um erro de compilação reparável, fazer uma chamada adicional com o mesmo modelo e contrato, o contexto original, SQL anterior, diagnóstico limitado e, quando identificáveis, tabelas do esquema que possuem a coluna citada. Nenhuma execução sobre as linhas ou comparação com a referência para decidir se corrige.
3. Aplicar a mesma validação de grafia à revisão e repetir a verificação local. Abster-se se a revisão falhar ou for recusada. Sem novas tentativas por erro do modelo ou divergência de resultado. Retomar somente requisições sem resposta salva. Congelar previsões antes da avaliação.

## Desfechos

Primário de EX do avaliador v3.2 em todas as 400 perguntas, incluindo abstenções e falhas no denominador. Informar ganhos e perdas por pergunta, diferença em pontos percentuais e teste de McNemar bilateral exato apenas no total. O teste é descritivo, pois pode haver dependência entre perguntas. Relatar também resultados por nível, modo exato normalizado, colunas extras, séries, CM-DAVINT v1 sobre o SQL devolvido (zero sem SQL), execução, falhas, abstenções, tempo, tokens e chamadas. Distinguir revisões solicitadas, aprovadas pelo compilador, executadas e aceitas pelo avaliador.

Pontuar com o [executor histórico](../../research/sihrd9_score.py) em leitura, séries locais habilitadas, 8 threads, 20 GB, 8 GB temporários, 30 s por consulta, 100 mil linhas e 32 MB. Reutilizar o desfecho de SQL idêntico dentro do mesmo par. Manter os dados, textos e previsões em pastas privadas. Não alterar o D.1 congelado ou o manuscrito SQLite para incorporar este estudo de DuckDB.
