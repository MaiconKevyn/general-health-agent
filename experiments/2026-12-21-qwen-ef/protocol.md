# E.1–E.5 e F.1–F.6 com Qwen2.5-Coder 14B no SIHRD9

Protocolo anterior à geração. Base `3fb6a9ae4149af97386525febe96dcc88f1bd422`. Python 3.14.6, ambiente de D.1, DuckDB 1.5.5, PyYAML 6.0.3 e sqlparse 0.6.1. Conferir o [manifesto, referências e avaliador](../2026-12-20-sihrd9/inputs.sha256), o [banco](../2026-12-20-sihrd9/database.sha256) e os 400 gabaritos antes da coleta. Desenvolvimento em português, 100 perguntas respondíveis por nível, sem conjunto cego. Os resultados anteriores motivaram o desenho.

## Hipótese e controles

Medir se os efeitos das variantes observados no GPT-6 Luna aparecem com o Qwen. Em especial, avaliar se a documentação de F.6 ajuda em relação ao plano sem documentação de F.3 e se há perdas com contexto mais longo. Reutilizar os contextos por pergunta com os hashes dos estudos do Luna, o mesmo esquema, prompts, contratos JSON e pós-processamento. Não incluir previsões anteriores, exemplos, IDs, níveis, famílias, perguntas de referência adicionais ou dados do avaliador no prompt. Conferir alinhamento e separar a geração da pontuação.

- [E.1–E.5](../2026-12-20-discovery/protocol.md) mantêm a geração C.3 e variam as evidências de perfil, relações, valores, cobertura temporal ou sua combinação.
- [F.1–F.3](../2026-12-20-inference/protocol.md) investigam contrastes, interpretações alternativas e plano analítico.
- [F.4–F.6](../2026-12-21-semantics/protocol.md) mantêm o plano de F.3 e acrescentam relações, representações ou definições de um dicionário externo aprovado. F.6 conta com informação adicional do domínio.
- Usar [D.1 do Qwen](../2026-12-20-qwen400/README.md) e D.1 do Luna como controles históricos respectivos. As 11 condições do Luna também são históricas. Sem autocorreção G.1 em qualquer condição.

## Execução

Ollama local 0.40.25 no Mac M4 Pro, Qwen2.5-Coder 14B Instruct Q4_K_M, manifesto `9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849`. Os pesos e as opções são os mesmos de D.1, que usou Ollama 0.40.24. Temperatura 0, semente 42, janela de 8.192 e até 1.536 tokens gerados. Uma requisição independente por combinação, uma por vez. Intercalar as quatro dificuldades na ordem do manifesto e permutar as 11 variantes dentro de cada pergunta com Python random.Random(20261221). Total de 4.400 chamadas. Retomar apenas respostas ausentes. Não repetir erros do modelo. Manter respostas e planos em pasta privada.

Aplicar uma vez a validação local de grafia D.1 sobre os mesmos catálogos públicos. Executar em DuckDB somente leitura com séries locais autorizadas, oito threads, 20 GB de memória, 8 GB temporários, 30 s, 100 mil linhas e 32 MB por consulta. Reutilizar resultados de SQL idêntico executado com sucesso dentro de uma pergunta. Sem revisão guiada pelo gabarito.

## Medidas

Primária de aceitação SQL sobre as 400 perguntas pelo avaliador v3.2, incluindo falhas de formato, truncamentos, bloqueios, erros de execução e abstenções no denominador. Separar modo exato normalizado, colunas extras, séries, cobertura, falhas, abstenções e CM-DAVINT v1, com zero sem SQL. Relatar por nível, custo de API, latência e tokens.

Comparar por pergunta. Contar ganhos, perdas e diferenças em pontos percentuais. Teste bilateral exato de McNemar e ajuste de Holm nas 11 comparações do Qwen com D.1 e, em família separada, nas três comparações de F.4–F.6 com F.3. Descrever para cada variante a diferença entre modelos e o ganho em relação ao respectivo D.1. Não inferir superioridade geral ou equivalência semântica. As perguntas podem ter dependências, há uma geração por condição e os provedores e datas diferem.
