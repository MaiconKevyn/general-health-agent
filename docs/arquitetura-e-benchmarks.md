# Um agente de Text-to-SQL para bancos desconhecidos

Proposta de arquitetura e protocolo experimental • 19 de dezembro de 2026

> Documento de planejamento original. O [guia do estudo](guia-experimentos-cbms.md) registra o que foi implementado e medido. Até B.2 o agente usa SQLite, esquema integral e uma única geração. B adiciona vocabulários textuais, B.1 controla as instruções de saída e B.2 exige o plano estruturado. DuckDB e as demais extensões propostas aqui continuam fora do experimento.

**Decisão recomendada.** Começar com um único agente, um catálogo gerado por conexão e um avaliador independente. O código e o prompt de sistema permanecem idênticos ao mudar de base. O agente recebe o dialeto e consulta evidências do banco autorizado em tempo de execução. O primeiro teste de generalização é conectar um banco novo sem editar código, prompt, exemplos ou um dicionário manual.

O escopo inicial é uma conexão relacional por sessão, com SQLite e DuckDB. Separar a escolha do banco da escolha de tabelas dentro dele. Em benchmarks que informam o banco, usar essa informação. Descobrir qual banco consultar entre várias fontes é outro experimento.

## O que o SIHRD9 ensina

Examinei a árvore de trabalho local de `text-to-sql-chatbot` na branch `feature/decision_engine`, com mudanças locais sobre `f166a49`. O código já tem um fluxo útil de geração, validação, execução, reparo e síntese. As dependências do SIH estão em várias etapas.

| Onde olhar no projeto de origem | O que generalizar |
|---|---|
| `src/config.py` e `src/agent.py`, em `SQL_SYSTEM_PROMPT` | Remover o papel de especialista no SIH e o caminho fixo do dicionário. Obter dialeto e período da conexão e do catálogo. |
| `src/schema_context.py` e `src/sql_context.py` | O padrão configurado é `full`. Os modos opcionais escolhem perfis predefinidos. Substituir os grupos de tabelas e regras por relações descobertas. |
| `src/value_linker.py`, em `link_values` | A busca consulta CID, procedimentos e municípios. Descobrir pares código–descrição relevantes e pesquisar apenas nos campos permitidos. |
| `src/llm.py` e `src/agent.py`, em `execute_plan` | Trocar `esclarecer_geografia` por uma pergunta de esclarecimento com opções derivadas da ambiguidade real. Preservar os filtros confirmados. |
| `src/db.py` e `eval/scoring.py` | Isolar a execução por dialeto. Manter os testes locais de resultado e rodar também o avaliador de cada benchmark. O comparador local aceita colunas extras em alguns casos. |

### Um teste pequeno que muda a escolha de arquitetura

Consultei somente metadados e agregados, em modo de leitura. O arquivo local tem **37 tabelas, 20 chaves primárias, nenhuma chave estrangeira declarada e nenhum comentário de tabela ou coluna**. O dicionário `knowledge/sihrd9.yaml` separa 22 tabelas analíticas de 15 de estágio, contém 28 regras, cinco exemplos e 18 entradas de junção. Uma das 18 é uma proibição.

Dentro das 22 tabelas já selecionadas pelo dicionário, liguei cada coluna a chaves primárias simples de mesmo nome em outras tabelas. Dos 17 pares candidatos, **13 coincidiram com os 17 relacionamentos positivos**. A heurística perdeu as duas relações geográficas, o diagnóstico principal e a relação composta município–ano. Ela também propôs a junção expressamente proibida. Os demais pares ausentes do dicionário não foram classificados como erros. Este teste usa um inventário previamente delimitado e mede uma heurística em uma base, sem LLM.

| Evidência local | Consequência para o agente |
|---|---|
| A igualdade entre `internacao.ESPEC` e `especialidade.ESPEC` encontra 211.821.677 de 211.824.495 linhas, ou 99,9987%. O código 2 recebe o rótulo Cardiologia na dimensão e Obstétrico no dicionário da internação. | Cobertura alta e uma chave única não comprovam que dois campos representam o mesmo conceito. Registrar a incompatibilidade no catálogo e bloquear essa junção. |
| Em 2024, pelo ano de saída, há 14.029.795 internações, 620.490 óbitos e nenhum desses óbitos com `CID_MORTE` preenchido fora dos marcadores vazio e `0000`. | O agente pode contar óbitos. Para causas de óbito naquele ano, deve explicar a ausência de informação. Um resultado vazio não demonstra ausência de eventos. |

O significado de `ESPEC`, os marcadores e a convenção de usar a saída vêm do dicionário local. As contagens foram verificadas no DuckDB. O segundo exemplo exige observar a qualidade do campo **dentro do período e da população da pergunta**.

<details>
<summary>SQL de auditoria dos dois exemplos</summary>

A primeira consulta reproduz deliberadamente a associação incorreta para medir a cobertura. Não deve ser usada para publicar resultados por especialidade.

```sql
SELECT count(*) AS linhas, count(e.ESPEC) AS correspondencias,
       max(e.DESCRICAO) FILTER (WHERE i.ESPEC = 2) AS rotulo_na_dimensao
FROM internacao i LEFT JOIN especialidade e ON i.ESPEC = e.ESPEC;

SELECT count(*) AS internacoes,
       count(*) FILTER (WHERE MORTE) AS obitos,
       count(*) FILTER (WHERE MORTE AND CID_MORTE IS NOT NULL
                        AND trim(CID_MORTE) NOT IN ('', '0000')) AS com_causa
FROM internacao
WHERE DT_SAIDA >= DATE '2024-01-01' AND DT_SAIDA < DATE '2025-01-01';
```

</details>

## Como construir o contexto

```mermaid
flowchart TD
    A["Conexão e permissões"] --> B["Inspeção do esquema e estatísticas"]
    D["Dicionários, métricas e documentação disponíveis"] --> C["Catálogo versionado por banco"]
    B --> C
    Q["Pergunta e filtros confirmados"] --> E["Localizar conceitos, valores, relações e regras"]
    C --> E
    E --> F{"Há evidência suficiente?"}
    F -->|Ambiguidade| G["Pedir a distinção que muda o resultado"]
    G -->|Resposta| Q
    F -->|Dados insuficientes| H["Explicar a limitação"]
    F -->|Sim| I["Plano com evidências e SQL no dialeto da conexão"]
    I --> J["Validar intenção, SQL e permissões"]
    J -->|Erro corrigível, uma tentativa| E
    J -->|Aprovado| K["Executar e conferir o resultado"]
    K --> L["Responder com unidade, recorte e limitações"]
```

### Na conexão

1. **Inspecionar.** Ler objetos permitidos, tipos, chaves simples e compostas, restrições, comentários e definições de visões. Identificar o dialeto pelo conector. Manter a autorização fora do modelo.
2. **Medir.** Priorizar estatísticas já existentes. Sob um orçamento, calcular cardinalidade, nulos, faixas de datas, unicidade e distribuição por período. Registrar amostra, data e população. Um máximo de dezembro não comprova cobertura anual.
3. **Propor relações.** Comparar tipos, nomes, descrições, sobreposição de valores, unicidade no destino e multiplicação de linhas. Considerar tabelas intermediárias e chaves compostas. Manter caminhos concorrentes quando representam papéis diferentes.
4. **Incorporar definições disponíveis.** Extrair métricas, unidades, filtros, vigência, códigos e exceções de documentação, visões e consultas aprovadas. Registrar a fonte de cada definição. SQL histórico indica uso e pode conter erros. Uma hipótese do modelo nunca vira regra oficial por repetição.
5. **Versionar.** Identificar cada catálogo por fonte, permissões, esquema e versão dos dados e documentos. Atualizar estatísticas mesmo quando só os dados mudarem. Invalidar as relações e regras afetadas.

Cada afirmação precisa de objeto, significado, escopo, origem e estado. Distinguir **declarado**, **observado**, **inferido** e **confirmado**. Uma restrição de acesso ou uma relação proibida prevalece sobre a similaridade. Se duas definições válidas mudarem o número, pedir esclarecimento. Uma preferência informada numa conversa vale para aquela sessão até ser formalizada.

### A cada pergunta

1. Identificar o que será contado, a unidade de análise, numerador, denominador, período, evento temporal, agrupamentos e filtros. Uma pergunta simples pode gerar plano e SQL na mesma chamada.
2. Fazer *schema linking* por nomes, descrições e busca semântica. Fazer *value linking* para encontrar como um valor está armazenado. Trazer também chaves, caminhos de junção, exceções, cobertura e regras das métricas candidatas. Em esquemas pequenos, começar com o catálogo completo e destacar o que é relevante.
3. Se faltar evidência, permitir consultas agregadas limitadas ou recuperação de mais documentação. Em um esquema grande, expandir a vizinhança das tabelas candidatas antes de desistir. Se dois caminhos plausíveis mudarem a resposta, mostrar a diferença ao usuário.
4. Conferir o plano contra a árvore sintática do SQL e o catálogo. Verificar filtros, granularidade após junções, data usada, denominador, unidade e restrições. Aplicar credenciais de leitura, objetos e funções permitidos, limites de tempo e recursos. Evitar enviar identificadores, texto clínico ou amostras individuais ao modelo e aos registros de execução.
5. Executar no motor de origem. Distinguir zero, nulo, corte de linhas e ausência de cobertura. Usar o resultado para preencher números e validar a explicação final. Registrar quais evidências sustentaram a escolha e qualquer reparo.

**Exemplo de transferência.** Para “Quantos pacientes diferentes tiveram alta no período?”, a [documentação de admissões do MIMIC-IV](https://mimic.mit.edu/docs/iv/modules/hosp/admissions.html) distingue o identificador da visita do identificador da pessoa. O plano pode contar `DISTINCT subject_id` com filtro em `dischtime`. No SIHRD9 local, `N_AIH` identifica a autorização e o catálogo não fornece chave estável de pessoa. A resposta deve explicar a limitação e oferecer a contagem de internações. A política comum exige uma chave da entidade solicitada. Os nomes físicos pertencem só aos respectivos catálogos.

## Alternativas e referências

| Estratégia | Quando usar e como testar |
|---|---|
| Esquema completo com um único gerador | Primeira referência. [Maamari et al.](https://arxiv.org/abs/2408.07702) mostram o risco de eliminar colunas úteis quando tudo cabe. Medir cache, custo e precisão antes de introduzir seleção. |
| Recuperação híbrida com grafo de relações | Recomendada quando o contexto cresce. [RAT-SQL](https://aclanthology.org/2020.acl-main.677/) representa relações entre pergunta e esquema. [CHESS](https://arxiv.org/abs/2405.16755) separa busca de valores, catálogo, seleção e geração. Comparar com o catálogo integral usando as mesmas evidências. |
| Exploração sob demanda | Útil com metadados fracos. [Companion Agents](https://arxiv.org/abs/2601.08838) estuda a mineração de relações e distribuições. Comparar o custo de pré-processar a base com o de investigar a cada pergunta. |
| Camada semântica curada e compilação de métricas | Forte candidata para indicadores recorrentes e auditáveis. [Kim et al.](https://arxiv.org/abs/2606.31041) usam definições curadas por banco. Avaliar essa vantagem de informação separadamente da descoberta automática. |

Começaria com uma única orquestração e ferramentas pequenas. Adiaria múltiplos agentes, ajuste fino e geração de vários SQLs até localizar nos erros um problema que justifique o custo. Os trabalhos recentes em arXiv servem como hipóteses de engenharia. A transferência para saúde precisa de avaliação própria.

## Quais benchmarks adotar

| Prioridade | Conjunto | O que mede e como integrar |
|---|---|---|
| 1 | [Spider 1.0](https://yale-lily.github.io/spider) | 10.181 perguntas em 200 bancos, distribuídos por 138 domínios no conjunto completo. Começar pelo desenvolvimento em SQLite. Usar a separação por banco e a avaliação por suítes de testes. |
| 1 | [BIRD Mini-Dev, versão SQLite com 500 casos](https://huggingface.co/datasets/birdsql/bird_mini_dev) | Valores reais, formatos irregulares e regras externas. Rodar com e sem a pista `evidence`. Ampliar depois para [BIRD dev revisado](https://huggingface.co/datasets/birdsql/bird_sql_dev_20251106). Há sobreposição entre Mini-Dev e dev. |
| 1 | [EHRSQL 2024](https://github.com/glee4810/ehrsql-2024) | MIMIC-IV Demo 2.2, perguntas temporais e casos sem resposta. Usar o pré-processamento oficial, inclusive deslocamento de datas e deduplicação, e o [escore de confiabilidade RS(10)](https://arxiv.org/abs/2405.06673). |
| 1 | [EHRSQL original](https://github.com/glee4810/EHRSQL) | MIMIC-III e eICU. Reservar eICU para transferência entre sistemas. As bases SQLite preparadas pelos autores têm valores embaralhados para avaliar SQL. A reconstrução com as fontes originais requer acesso credenciado. |
| 2 | [BIRD-Interact](https://github.com/bird-bench/BIRD-Interact) e [Mini-Interact](https://huggingface.co/datasets/birdsql/mini-interact) | Consulta à base de conhecimento, pedido de esclarecimento e recuperação de erros. Começar com SQLite e somente tarefas de leitura. Identificar esse recorte nos resultados. |
| 2 | [Dr.Spider](https://arxiv.org/abs/2301.08881) | Testar a mesma intenção antes e depois de perturbações do esquema, da pergunta ou do SQL. Ajuda a detectar dependência do nome físico. |
| 2 | [SParC](https://yale-lily.github.io/sparc) e [CoSQL](https://aclanthology.org/D19-1204/) | Conversas com filtros herdados e reformulações. Medir acerto por turno e por diálogo inteiro. |
| 3 | [SM3-Text-to-Query](https://github.com/jofulab/SM3-Text-to-Query) e [ClinSQL](https://aclanthology.org/2026.eacl-long.64/) | Usar a parte SQL do SM3 sobre dados sintéticos Synthea e, depois, as 633 tarefas do ClinSQL sobre MIMIC-IV 3.1 para coortes e filtros clínicos complexos. Confirmar acesso e versão dos dados. |
| 3 | [Spider 2.0-Lite](https://github.com/xlang-ai/Spider2) | Esquemas grandes, documentação e novos dialetos. O projeto lista 135 tarefas SQLite entre 547. Reportar a fatia local separadamente do conjunto com BigQuery e Snowflake. |

**Exemplo de vantagem externa.** No [primeiro caso do BIRD Mini-Dev SQLite](https://huggingface.co/datasets/birdsql/bird_mini_dev), a pista define o que significa excelência no SAT por meio de um corte de 1.500 pontos. A coluna disponível pode sugerir esse valor. A escolha do corte como definição de excelência é uma convenção. Comparar o desempenho com a pista entregue, com uma definição encontrada em documentação independente e sem definição permite distinguir recuperação de conhecimento de geração de SQL.

Para português, usar um recorte bilíngue pareado, com revisão de quem conheça o domínio. Manter os nomes físicos, literais do banco, intenção e gabarito. [Spider-PT](https://huggingface.co/datasets/Marchanjo/spider-pt) é um ponto de partida. Conferir alinhamento por caso e separar o efeito do idioma do efeito da troca de esquema.

## Protocolo para a primeira comparação

**Hipótese principal.** Medir cardinalidade, cobertura e domínio dos valores, e consultar regras com fonte, reduz respostas incorretas que executam sem erro em bancos inéditos. O risco é o agente parecer mais preciso apenas por responder menos perguntas.

| Variante | Informação disponível | Pergunta experimental |
|---|---|---|
| A | Pergunta, dialeto e esquema físico integral | O que o gerador consegue resolver diretamente? |
| B | A mais perfil dos dados, valores permitidos e relações candidatas | O que se aprende só com a conexão? |
| C | B mais documentos independentes da pergunta, com fonte e versão | Quanto depende de conhecimento de negócio? |
| D | Mesma informação de C, selecionada por busca e expansão de relações | A seleção preserva a resposta e reduz custo ou latência? |
| E | D mais checagem semântica e exploração limitada | Quais erros silenciosos desaparecem e quantas consultas corretas são bloqueadas? |

Em BIRD, cruzar cada variante com presença e ausência da pista quando aplicável. Nunca indexar as pistas das outras perguntas de avaliação como documentação. No SIHRD9, comparar o agente antigo, o novo com acesso às mesmas regras e o novo sem dicionário. Retirar exemplos sobrepostos e registrar as definições que precisaram de curadoria. Se um catálogo exceder a janela, registrar o caso e comparar C e D também no subconjunto em que ambos cabem.

### Ordem de execução

1. **Validar o avaliador antes das chamadas.** Fixar revisão dos arquivos, banco, relógio de referência, dialeto e avaliador. Executar cada SQL de referência disponível, conferir recusas e auditar amostra estratificada. Separar divergências no gabarito em uma versão interna, mantendo a pontuação oficial reproduzível. Há [erros documentados no BIRD](https://aclanthology.org/2024.acl-short.34/).
2. **Isolar o agente.** O adaptador entrega pergunta, conexão e recursos permitidos. Só o avaliador lê SQL esperado, resultado, rótulo de recusa e metadados de correção. Evitar que o agente tenha acesso ao diretório de gabaritos.
3. **Rodar A e B primeiro.** Usar Spider, BIRD Mini-Dev e EHRSQL 2024. Desenvolver em partições permitidas, congelar configuração e reservar bancos inteiros para teste. Descontaminar exemplos por similaridade e por estrutura de SQL. O fato de um esquema ser novo para o sistema não garante que seja inédito para o modelo pré-treinado.
4. **Adicionar uma capacidade por vez.** Fixar modelo, orçamento de chamadas, parâmetros e limites de reparo. Parear por pergunta e alternar a ordem. Registrar tempo de preparação separado do tempo por pergunta, inclusive com cache frio e quente.
5. **Medir transferência.** Rodar eICU sem ajustes específicos, reportando interseção de modelos de pergunta com MIMIC. Adicionar um banco de saúde independente e reservado, com perguntas originais em português, antes de afirmar generalização entre instituições. O SIHRD9 já orientou o projeto e serve como regressão.

### Como decidir se houve melhora

- **Consulta.** Execução bem-sucedida, resultado equivalente ao de referência e [Test Suite Accuracy](https://aclanthology.org/2020.emnlp-main.29/) onde houver bancos de teste. Coincidência numa instância isolada é evidência limitada. Não exigir texto SQL idêntico.
- **Decisão.** Medir cobertura, acurácia entre as respondidas, taxa de resposta indevida nas irrespondíveis e pedidos de esclarecimento úteis. Comparar erros com cobertura equivalente. Em conjuntos estáticos, uma pergunta de volta não conta como acerto de SQL.
- **Resposta final.** Avaliar separadamente valor, unidade, período, população, filtros e ressalvas. Criar rubrica própria para esse passo quando o benchmark só oferece SQL. Se o texto afirmar um filtro ausente da consulta, registrar erro mesmo com SQL executável.
- **Diagnóstico.** Medir recuperação de tabelas, colunas, valores, junções e regras em amostra anotada. Aceitar caminhos alternativos válidos. Classificar a primeira falha e registrar se a tentativa de reparo melhorou ou piorou o resultado.
- **Operação.** Reportar custo por resposta correta, latência mediana e p95, custo de construir e atualizar o catálogo, tempo de curadoria e chamadas por pergunta. Mostrar médias por banco e por pergunta, diferenças pareadas e incerteza por banco quando houver bancos suficientes.

**Critério de escolha.** Manter a solução mais simples que preserve a qualidade nos bancos reservados. Adotar seleção adaptativa se reduzir custo ou viabilizar esquemas maiores sem perda relevante de cobertura e acerto. Priorizar verificação se reduzir erros silenciosos sem elevar indevidamente as recusas. Os efeitos dessas variantes ainda precisam ser medidos.
