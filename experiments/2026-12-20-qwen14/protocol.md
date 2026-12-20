# Piloto local do Qwen2.5-Coder 14B no SIHRD9

Plano anterior à geração. Base `2ee785864e2bb9ac65c52caeaf4bc3b973e34258`, Python 3.14.6, ambiente de D.1, DuckDB 1.5.5, PyYAML 6.0.3, sqlparse 0.6.1. Usar os [arquivos e hashes](../2026-12-20-sihrd9/inputs.sha256) e o [banco](../2026-12-20-sihrd9/database.sha256) do estudo anterior. Reexecutar a auditoria integral de v3.2 primeiro. Os resultados anteriores do Luna já são conhecidos. Não há teste confirmatório nem conjunto cego.

Pergunta exploratória. Mantendo os pesos, a pergunta, o esquema e a avaliação, muda a aceitação do SQL do generalista em comparação com o zero-shot adaptado da [Figura 2 de Fonseca et al.](https://sol.sbc.org.br/index.php/sbbd/article/view/43992/43755)? Hipótese de que instruções de saída e recuperação de valores ajudem parte das perguntas, com possíveis perdas por recusa, projeção ou interpretação.

## Amostra e ordem

Amostragem uniforme sem reposição entre as 400 perguntas de desenvolvimento, cinco por nível. Usar Python random.Random(42), sample em ordem de manifesto para fácil, média, difícil e muito difícil, em sequência. Ordinais a partir de zero.

| Nível | Ordinais sorteados |
|---|---|
| Fácil | 311, 50, 3, 324, 90 |
| Média | 89, 81, 43, 292, 33 |
| Difícil | 332, 340, 253, 38, 270 |
| Muito difícil | 354, 109, 108, 147, 233 |

Alternar os níveis. Rotacionar a ordem das quatro gerações a cada pergunta para equilibrar a posição de cada variante. Uma conversa independente e uma geração por variante e pergunta. Sem exemplos, relógio, gabaritos, IDs, níveis ou histórico no prompt. Em caso de falha de transporte, retomar somente pedidos sem resposta salva. Não regenerar erros do modelo.

## Condições

Ollama local 0.40.24, Apple M4 Pro, 48 GiB unificados. Qwen2.5-Coder-14B-Instruct Q4_K_M, manifesto SHA-256 `9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849`. Temperatura 0, semente 42, contexto 8.192, até 1.536 tokens de saída. Uma requisição por vez. Pergunta em português e instruções em inglês, com o mesmo DDL das 22 tabelas autorizadas. A adaptação explicita DuckDB. O estudo da UFMG usou NF4, GPU NVIDIA e outros dados.

1. **UFMG adaptado** solicita SQL puro com esquema no sistema e pergunta do usuário. Remover somente espaços externos e uma eventual cerca Markdown que envolva a resposta inteira. Registrar uso de cerca.
2. **Controle JSON** mantém o zero-shot e troca a instrução de saída e o formato para o objeto SQL do agente. Esse controle é nosso.
3. **A** usa as instruções de esquema do General Health Agent e o mesmo contrato estruturado.
4. **C.3** acrescenta instruções de resposta, projeção e ranking, com recuperação dos 17 catálogos públicos quando houver candidatos.
5. **D.1** aplica a validação local de grafia à previsão de C.3 sem nova inferência. Nenhum ajuste no D.1 congelado.

## Medidas

Desfecho principal de D.1 versus UFMG adaptado por pergunta, usando a aceitação SQL de v3.2 sobre todas as 20. Incluir divergências, abstenções indevidas, falhas, saídas inválidas e truncadas no denominador. Usar o [executor do SIHRD9](../../research/sihrd9_score.py) com séries internas habilitadas para todos, leitura local, 30 segundos por SQL, oito threads, limite de 100 mil linhas, 20 GB de memória e 8 GB temporários. Reaproveitar execuções idênticas na mesma pergunta. Medir também modo exato após normalização do avaliador, CM-DAVINT v1, ganhos, perdas, execução, latência, tokens e custo de API. CM zero para ausência de SQL ou geração inválida. Não pontuar texto narrativo. Os controles ajudam a interpretar diferenças entre sistemas, sem identificar efeitos causais isolados de cada mecanismo.
