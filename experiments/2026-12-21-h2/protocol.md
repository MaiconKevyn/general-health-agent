# H.2 · Protocolo anterior à geração

Base `feabc36534e087710b5db920373818aed76ab447`. Desenvolvimento nas [seis amostras fixas](../2026-12-21-samples/README.md) de 100. Mesmas fontes, perfis, relógios opcionais, definições autorizadas, dicionário, avaliadores e dependências de [H.1](../2026-12-21-h1/protocol.md). Conferir manifestos, hashes das entradas e auditorias das referências antes de gerar. Registrar os hashes da implementação e das rotas antes da primeira resposta. Usar uma pasta nova em runs/. D.1 continua congelado.

## Hipótese e mecanismo

A ativação condicional pode reduzir regressões de H.1 fora do alvo sem perder os ganhos temporais. Um seletor determinístico procura sinais de tempo em português ou inglês, descartando algumas expressões de idade. Sem sinal, manter o planejador original. Com sinal, analisar tabelas físicas do DDL e procurar duas colunas temporais distintas na mesma relação por tipo, nome, formato ISO no perfil ou definição aprovada. Priorizar relações mencionadas por prefixo lexical. Se nenhuma for mencionada, considerar todas. Na dúvida estrutural ou sem concorrência, usar o controle. Não inferir o evento correto a partir da ordem das colunas.

Na ativação, usar integralmente H.1. Caso contrário, usar o planejador original de F.3 com a mesma evidência, incluindo o dicionário de F.6 somente onde já disponível. Não enviar decisão de rota, históricos, identificação, rótulo, referência, dificuldade ou métricas ao modelo. A geração não recebe a classificação posterior de H.1. Uma nova chamada por pergunta mesmo quando o prompt é idêntico a um anterior. GPT-6 Luna padrão, store=false, sem reparo, amostragem padrão, até 24 chamadas simultâneas e ordem intercalada com semente 202612212. Salvar cada resposta e retomar pendências. Pontuar em leitura, até seis trabalhadores SQLite e uma fila DuckDB com os limites de H.1. A concorrência pode alterar o tempo de execução.

## Análise

Contrastes pareados principais por conjunto contra H.1 e contra o controle documentalmente equivalente (F.6 no SIHRD9 e F.3 nos demais). Doze testes bilaterais exatos de McNemar em EX com ajuste de Holm a 5%. Incluir também F.3 histórico no SIHRD9 como contraste descritivo que altera a documentação. EX sobre respondíveis com abstenções e falhas no denominador. CM-DAVINT v1, exatidão estrita no SIHRD9, execução, erros, recusas e tentativas nas irrespondíveis, ganhos, perdas, latência e consumo à tarifa histórica. Relatar o subconjunto das 11 falhas previamente inspecionadas como diagnóstico exploratório.

Separar a nova medição de uma simulação pareada com previsões congeladas. Aplicar a rota prévia às respostas anteriores de H.1 ou do controle com o mesmo contexto. Ela não estima de forma independente o desempenho futuro. Comparar trocas quando o prompt se repete. Uma coleta por condição, famílias compartilhadas, seleção de desenvolvimento e mudanças do provedor limitam a interpretação. Aceite não comprova equivalência semântica.
