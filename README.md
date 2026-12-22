# General Health Agent

**Quanto um agente de Text-to-SQL consegue descobrir sobre um banco de saúde desconhecido sem regras escritas para cada hospital?** O General Health Agent recebe uma pergunta e um banco autorizado, inspeciona o esquema e os valores disponíveis, gera SQL e devolve as linhas ou se abstém. O projeto investiga transferência entre esquemas. É experimental e não foi validado para atendimento clínico.

[Plano científico do segundo artigo](docs/plano-cientifico-paper-2.md) · [Ablação v2](experiments/ablation/v2/README.md) · [Matriz das 42 condições](experiments/ablation/v2/matrix.csv) · [Experimentos realizados](experiments/README.md) · [Início rápido](#início-rápido)

## Segundo artigo · Autonomia e transferência

O objetivo é medir quanto do desempenho vem do banco, das descrições induzidas pelo modelo e da documentação fornecida por pessoas. A avaliação inclui três esquemas de prontuário, SIHRD9 em português e dois conjuntos de domínio geral. São **35 bancos e 6.675 perguntas** em SQLite e DuckDB.

| Pergunta de pesquisa | Comparação em destaque |
|---|---|
| RQ1 · Quanto ajudam os valores e a validação de literais? | A, B, C.3 e D.1 |
| RQ2 · O que o agente descobre com perfis e relações? | H.4 contra D.1 e F.4 contra F.3 |
| RQ3 · Descrições induzidas podem substituir documentação? | H.7, H.8, H.10 e H.14 com remoções de fonte |
| RQ4 · Quando revisar o SQL recupera mais acertos do que perde? | G.1 contra D.1 e revisões do mesmo rascunho de H.10 |
| RQ5 · O ganho persiste em outros esquemas, domínios e modelos? | H.14 sem documentação contra D.1, por conjunto, com recusas e custo |

Na [amostra de desenvolvimento com Luna](experiments/2026-12-21-h14/contrasts.csv), 20 dos 26 acertos líquidos de H.14 sobre D.1 vieram do SIHRD9. Para investigar essa concentração, a v2 acrescenta **H.10 sem documentação, H.14 sem documentação e H.14 sem descrições induzidas**. As 39 definições anteriores permanecem disponíveis. Os [contrastes principais](experiments/ablation/v2/contrasts.csv) usam 16 condições. As outras 26 ficam para análise exploratória.

Com o ambiente instalado, confira o plano sem API nem bancos.

```bash
python -m research.paper2 plan --group RQ3
python -m research.paper2 plan --group core
python -m research.paper2 plan
```

O [protocolo v2](experiments/ablation/v2/README.md) descreve simulação, retomada e pontuação pareada. A simulação local verificou o fluxo nos 35 bancos. Os três controles ainda aguardam medição real. Os seis conjuntos já foram usados no desenvolvimento. A confirmação em esquema inédito é uma etapa futura.

## Primeiro artigo · Auditoria da acurácia por execução

[*What Execution Accuracy Hides in Clinical Text-to-SQL*](paper/main.tex) investiga divergências que persistem mesmo quando consultas acertam repetidamente. O manuscrito e suas perguntas de pesquisa têm protocolo próprio.

[Instruções do projeto](AGENTS.md) · [Estudo para o laboratório](docs/guia-laboratorio.md) · [Guia de pesquisa](docs/guia-experimentos-cbms.md) · [Resultados para o CBMS](#estudo-para-o-cbms) · [Manuscrito](paper/main.tex) · [Segundo parecer FAMOUS](docs/parecer-famous-rq3.md)

## Resultados e histórico

**[Catálogo histórico das 39 variantes](experiments/ablation/README.md)** · [Matriz por conjunto](experiments/ablation/v1/matrix.csv) · [Protocolo científico v1](experiments/ablation/v1/protocol.md)

O [executor R1](experiments/ablation/runner-r1.md) organiza 39 variantes nas 6.675 perguntas de seis partições, com retomada, reaproveitamento e pontuação offline. O padrão é simulação. Use `python -m research.ablation_runner plan` para conferir a cobertura. F.6 depende do dicionário autorizado do SIHRD9. As cinco células sem esse recurso ficam explicitamente indisponíveis.

[Piloto real do Luna nas 39 variantes](experiments/ablation/luna-pilot-r1/README.md) · [Execução paralela](experiments/ablation/runner-r1.md#coleta-paralela-p1)

**[Abrir o relatório de experimentos](experiments/README.md)** · [Filtrar resultados em CSV](experiments/resultados.csv) · [Consultar estudos e commits](experiments/registro.csv)

O relatório reúne as ablações de A até H.19, os controles, as rodadas com GPT-6 Luna, GPT-5.4 mini e Qwen2.5-Coder 14B e os diagnósticos posteriores. Cada estudo aponta para suas métricas, artefatos publicados e pastas locais. Na amostra de 600 perguntas, H.14, H.15 e H.19 empataram com 353/514 acertos de execução e 68/86 recusas corretas.

Use `python3 -S -m research.tracking` para conferir o índice sem API ou bancos. Na máquina da coleta, `python3 -S -m research.tracking --local` também confere o inventário privado e cria `runs/indice-experimentos.md` com os relatórios locais disponíveis. Consulte o [procedimento de registro](docs/guia-experimentos-cbms.md#registro-de-experimentos) para a próxima rodada.

## Início rápido

### Conferir os resultados sem API ou bancos

Com Python 3.12+ na raiz do repositório, reconstrua as tabelas de desenvolvimento, transferência e revisão semântica. Os dados derivados estão em [experiments/](experiments/). Os comandos não precisam de pacotes externos.

```bash
python3 -m research.d1_tables
python3 -m research.external_d1_tables
python3 -m research.semantic_tables
python3 -m research.robust_tables
python3 -m research.variability_tables
python3 -m research.rq3_tables
python3 -m research.audit_tables
python3 -m research.persistence_tables
python3 -m research.mini_tables
```

### Testar o agente sem consumir créditos

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-d1.txt
python -m pytest -q -m "not integration"
```

Para ver como D.1 valida uma resposta com SQLite sintético e um cliente simulado, execute `python -m pytest -q tests/test_d1.py::test_same_call_with_local_value_validation`. Para os testes de integração, prepare os bancos com `python -m healthbench.prepare` e rode `python -m pytest -q -rs`. A [transferência externa](experiments/2026-12-19-transfer/README.md) usa bancos adicionais.

### Fazer uma pergunta com o modelo

Depois de preparar os bancos, configure `OPENAI_API_KEY` no ambiente ou em um arquivo local `.env` conforme [.env.example](.env.example). Este comando é pago e envia ao provedor a pergunta, o esquema e possíveis valores candidatos. Use somente material autorizado.

```bash
python -m healthbench.d1 ask \
  data/raw/spider_data/database/concert_singer/concert_singer.sqlite \
  "Quantos cantores são da França?" --model gpt-6-luna
```

Examine o SQL gerado (`raw_sql`), as verificações locais (`grounding`), a consulta final (`sql`), o estado (`status`) e as linhas (`rows`). Para usar outro banco, troque o caminho e a pergunta. Para avaliar em lote, veja o [exemplo com nove perguntas](AGENTS.md#testar-o-fluxo-c3-e-d1-em-nove-perguntas) e o [protocolo completo](experiments/2026-12-19-d1/README.md).

### Fazer uma pergunta localmente com o Ollama

O [cliente local](healthbench/ollama.py) usa o Ollama em `127.0.0.1:11434`. Dispensa chave e mantém os geradores do agente. Com o Ollama iniciado e o ambiente de D.1 ativo, baixe o modelo uma vez. O exemplo usa um SQLite preparado pelo projeto.

```bash
ollama pull qwen2.5-coder:14b-instruct-q4_K_M
python -m healthbench.ollama data/raw/spider_data/database/concert_singer/concert_singer.sqlite \
  "Quantos cantores são da França?" --variant d1
```

A variante padrão é D.1. Para comparar, use `--variant a` ou `--variant c3`. O modelo padrão é Qwen2.5-Coder 14B Instruct. A opção `--model` aceita outro modelo local com saída estruturada. O [piloto SIHRD9 com Ollama](experiments/2026-12-20-qwen14/README.md) tem um adaptador separado para DuckDB. Para conferir os totais sem banco ou modelo, execute `python3 -m research.qwen_tables`.

### Contribuir

Siga o [AGENTS.md](AGENTS.md). A cada mudança, execute os testes pertinentes, revise a documentação e mantenha o [artigo no Solaris e no repositório](paper/README.md) sincronizado. Faça commit e push para `main` por padrão e confira o SHA remoto. O repositório público contém código, protocolos e resultados derivados. Bancos, credenciais, previsões, planos e relatórios detalhados ficam exclusivamente no ambiente local.

## Variantes

Consulte a [organização por pergunta de pesquisa](experiments/ablation/v2/README.md#quais-variantes-respondem-a-cada-pergunta) para escolher comparações. A tabela abaixo resume os primeiros controles. As seções seguintes preservam os resultados e comandos históricos.

| Variante | Mudança em relação à base indicada |
|---|---|
| A | Esquema completo, sem recuperação de valores |
| B | A com busca local de valores categóricos |
| B.1 | B com instruções sobre o resultado esperado |
| B.2 | B com plano estruturado e SQL na mesma geração |
| C.1 | B.1 com instruções para inferir pela pergunta quais colunas exibir e quais usar apenas no cálculo |
| C.2 | B.1 com interpretação de rankings e empates |
| C.3 | B.1 com as orientações de C.1 e C.2 |
| D.1 | Mesma geração de C.3 com validação local da grafia de literais |

[Resultados de A](docs/resultado-baseline.md) · [Comparação entre A e B](docs/resultado-baseline-b.md) · [Resultados de B.2](docs/resultado-baseline-b2.md) · [Ablação de B.1](docs/resultado-baseline-b1.md) · [Diagnóstico de B.1 e reprodução dos testes retrospectivos](docs/diagnostico-baseline-b1/README.md) · [Resultados de C.1](docs/resultado-baseline-c1.md) · [Resultados de C.2](docs/resultado-baseline-c2.md) · [Resultados de C.3](docs/resultado-baseline-c3.md) · [Diagnóstico dos erros de C.3](docs/diagnostico-baseline-c3/README.md) · Relatório interativo das sete versões (`runs/baseline-c3/report.html`)

## Correspondência de componentes SQL (CM)

O [avaliador opcional](healthbench/cm.py) calcula a média estrutural de um lote já gerado. Requer os SQLs de referência. Funciona fora do agente e não altera a geração, as recusas ou a pontuação de execução. Para preparar o avaliador uma vez e medir um lote local concluído de desenvolvimento, use o ambiente de D.1 e rode

```bash
python -m pip install sqlparse==0.6.1
python -m healthbench.cm --prepare
python -m healthbench.cm --source runs/baseline-d1
```

[Protocolo, resultados e sensibilidade do CM](experiments/2026-12-20-cm/README.md). Em MIMIC-IV, validar a grafia elevou a EX de 71,75% para 77,55% com Luna em R1. O CM permaneceu em 37,18%. Não use CM para aprovar uma consulta ou concluir equivalência semântica.

## SIHRD9 em português

Na [avaliação separada de transferência para DuckDB](experiments/2026-12-20-sihrd9/README.md), usamos uma geração do GPT-6 Luna por pergunta. D.1-DuckDB teve 246 de 400 resultados SQL aceitos (61,50%). Ao permitir duas funções internas de séries, foram 252 (63,00%). O CM foi de 40,43%. A validação de grafia não alterou as previsões. O adaptador experimental opera sobre um banco local autorizado e preserva o D.1 original em SQLite.

### Qwen2.5-Coder 14B com Ollama

Na [comparação local de 400 perguntas](experiments/2026-12-20-qwen400/README.md), o SIHRD9 aceitou 151 resultados do D.1 (37,75%) e 145 do zero-shot adaptado da UFMG (36,25%). O agente ganhou 28 pares e perdeu 22. A diferença de 1,50 ponto percentual foi inconclusiva (McNemar bilateral exato, p = 0,480). A validação de grafia manteve os 400 SQLs de C.3. Execute `python3 -m research.qwen400_tables` para conferir os resultados sem modelo ou banco.

### Amostras de 100 para modelos abertos

Durante o desenvolvimento, use as [seis amostras fixas](experiments/2026-12-21-samples/README.md) para comparar modelos e variantes nos mesmos casos. SIHRD9 e Spider têm 25 perguntas por nível. BIRD preserva as proporções de dificuldade e os três conjuntos EHRSQL preservam as proporções de respondíveis e irrespondíveis. A [comparação de E.1–E.5 e F.1–F.6 no SIHRD9](experiments/2026-12-21-qwen-ef/README.md) reaproveita os controles históricos. O benchmark integral fica para depois do congelamento das variantes.

Nas [100 perguntas do SIHRD9](experiments/2026-12-21-qwen-ef/README.md), D.1 e E.4 empataram com 35 acertos no Qwen2.5-Coder 14B. F.6 passou de 24 para 29 acertos frente a F.3 no Qwen e de 60 para 80 no Luna. F.5 teve 13 perdas líquidas frente a D.1 no Qwen. Para conferir a matriz sem banco ou API, execute `python3 -m research.qwen_ef_tables`.

No [recorte inicial de 50 perguntas do SIHRD9](experiments/2026-12-21-qwen-ef-50/README.md), E.4 teve o maior EX do Qwen 14B (16/50, dois ganhos e uma perda frente a D.1). F.6 chegou a 11/50 no Qwen e 37/50 no Luna. As 50 perguntas também integram a amostra de 100.

O [protocolo de modelos abertos na Hugging Face](experiments/2026-12-21-hf-samples/README.md) prepara as seis amostras, verifica o tamanho de cada prompt e salva o progresso por modelo, revisão, conjunto, variante e pergunta. O preparo das 6.700 entradas do Qwen 14B é local. A geração real exige autorização de dados e orçamento.

### G.1 · EXPLAIN e uma tentativa de autocorreção

G.1 verifica o SQL de D.1 antes da execução. Se o compilador detectar um erro reparável, o agente solicita uma revisão ao mesmo modelo e confere o novo SQL. Uma revisão reprovada resulta em abstenção. O [estudo pareado com Qwen 14B](experiments/2026-12-20-g1/README.md) passou de 151 para 157 resultados aceitos em 400. Das 40 consultas recuperadas para execução, 34 ainda divergiram. Use `python3 -m research.g1_tables` para conferir os totais.

Para experimentar com um SQLite autorizado, inicie o Ollama com o modelo indicado acima e use o ambiente de D.1. O comando faz uma ou duas chamadas locais. Verifique `initial_check`, `revised`, `final_check`, `status` e `rows`. Falhas que só aparecem durante a execução continuam sujeitas aos limites do executor.

```bash
python -m healthbench.g1 data/raw/spider_data/database/concert_singer/concert_singer.sqlite \
  "Quantos cantores são da França?"
```

### Descoberta automática E.1–E.5

As [variantes de descoberta](experiments/2026-12-20-discovery/README.md) acrescentam ao contexto de D.1 estatísticas de colunas (E.1), chaves e relações candidatas (E.2), busca aproximada de valores (E.3), cobertura e ordem temporal (E.4) ou as quatro evidências em conjunto (E.5). A validação local de grafia é a mesma. Para conferir as 2.000 respostas do GPT-6 Luna a partir dos resultados pareados, execute `python3 -m research.discovery_tables`.

No SIHRD9, E.1 obteve 267/400 (66,75%) contra 252/400 (63,00%) de D.1 com séries. Houve 32 ganhos e 17 perdas. Nenhuma das cinco comparações foi significativa a 5% após ajuste de Holm. D.1 permanece congelado.

Para fazer uma pergunta em SQLite, escolha `e1`, `e2`, `e3`, `e4` ou `e5`. O comando faz uma chamada paga com a pergunta, o esquema e as evidências. Use somente um banco autorizado. Para incluir valores literais na recuperação, repita `--public-table` para cada catálogo público autorizado. Sem essa opção, E.3 transmite uma lista vazia de novos candidatos.

```bash
db=data/raw/spider_data/database/concert_singer/concert_singer.sqlite
python -m healthbench.discover "$db" "Quantos cantores são da França?" --variant e5 --public-table singer
```

### Perfil condicional, ambiguidade e planejamento F.1–F.3

As [variantes F](experiments/2026-12-20-inference/README.md) usam E.1 como base comum. F.1 acrescenta estatísticas condicionais, F.2 contrasta interpretações e pode sugerir esclarecimento, F.3 produz um plano de saída e o SQL em uma só chamada. O comando abaixo chama a API e exige banco autorizado. Os catálogos para literais são opcionais, indicados por `--public-table`. Os campos auxiliares de F.2 e F.3 ficam em `details`.

```bash
db=data/raw/spider_data/database/concert_singer/concert_singer.sqlite
python -m healthbench.infer "$db" "Quantos cantores são da França?" --variant f3 --public-table singer
```

No SIHRD9, F.3 teve 268 resultados aceitos e 251 exatos, contra 267 e 263 de E.1. Nenhum dos seis contrastes de aceitação atingiu significância a 5% após Holm. Execute `python3 -m research.inference_tables` para conferir os pares, os custos e o recorte das 98 falhas anteriores sem API.

### Junções, representações e documentação F.4–F.6

As [três variantes sobre F.3](experiments/2026-12-21-semantics/README.md) acrescentam uma fonte de evidência por vez. Nas 400 perguntas do SIHRD9, F.4 verificou junções (265 aceitos), F.5 analisou marcadores, escalas e possíveis unidades (277) e F.6 recuperou definições de um dicionário externo (329, sendo 303 exatos). F.6 ganhou 75 perguntas e perdeu 14 frente a F.3. O resultado depende de documentação preexistente do sistema avaliado. O código do agente não fixa tabelas, códigos ou regras desse banco.

Use `python3 -m research.semantics_tables` para conferir os nove contrastes sem API. Os comandos abaixo fazem chamadas pagas em SQLite autorizado. F.6 exige descrições confiáveis em JSON ou YAML (com PyYAML), no formato descrito no estudo. Esquema, pergunta e evidências são enviados ao provedor.

```bash
db=data/raw/spider_data/database/concert_singer/concert_singer.sqlite
python -m healthbench.semantic_ask "$db" "Quantos cantores estão cadastrados?" --variant f4
python -m healthbench.semantic_ask "$db" "Quantos cantores estão cadastrados?" --variant f5
python -m healthbench.semantic_ask "$db" "Quantos cantores estão cadastrados?" --variant f6 --dictionary "$dictionary"
```

### H.1 · Resolução temporal

A [ablação H.1 com GPT-6 Luna](experiments/2026-12-21-h1/README.md) compara as mesmas 100 perguntas de cada um dos seis conjuntos. No SIHRD9 o EX passou de 80% com F.6 para 82% com H.1, com oito ganhos e seis perdas. Nos outros cinco conjuntos, sem dicionários aprovados, o controle é F.3. Confira a análise pareada sem API com `python3 -m research.h1_tables`.

H.1 prioriza o evento explícito, a convenção documentada da medida e por fim a interpretação sustentada pelo esquema. Uma verificação local confere a presença dos nomes temporais no SQL e pode levar à abstenção. A variante é opcional. O comando abaixo consome créditos e envia a pergunta, o esquema e o perfil ao provedor. Para acrescentar definições autorizadas, use `--dictionary "$dictionary"`.

```bash
db=data/raw/spider_data/database/concert_singer/concert_singer.sqlite
python -m healthbench.semantic_ask "$db" "Em que ano aconteceu o primeiro concerto?" --variant h1
```

### H.2 · Ativação condicional

A [H.2](experiments/2026-12-21-h2/README.md) ativa o planejamento de H.1 ao detectar tanto uma pergunta temporal quanto campos de tempo concorrentes em uma mesma tabela. Nos outros casos, mantém o plano F.3 com as mesmas evidências, incluindo as definições da F.6 quando disponíveis. O seletor é local. Cada pergunta requer uma única geração. O comando abaixo usa a API paga e aceita o mesmo `--dictionary` opcional de H.1.

```bash
python -m healthbench.semantic_ask "$db" "How many concerts took place in 2014?" --variant h2
```

Nas seis amostras, o seletor ativou H.1 em 251 de 600 perguntas. No SIHRD9 o EX foi 87%, ante 82% de H.1 e 80% de F.6. Nas cinco amostras sem dicionário houve seis acertos a menos que F.3 em 414 respondíveis. A variante continua experimental. Execute `python3 -m research.h2_tables` para conferir ganhos, perdas, consumo e a simulação com respostas anteriores.

### H.3 · Cobertura dos relacionamentos

A [H.3](experiments/2026-12-21-h3/README.md) usa H.2 como primeira resposta. Examina localmente até quatro junções por igualdade, com os filtros que consegue isolar. Se detectar chaves sem correspondência ou risco de distorcer uma agregação, solicita uma revisão ao mesmo modelo. O comando usa a API paga uma ou duas vezes. A segunda chamada inclui o SQL gerado e alertas qualitativos. As contagens ficam locais. Veja `coverage` e `reviewed` na saída.

```bash
python -m healthbench.semantic_ask "$db" "How many concerts did each singer perform in?" --variant h3
```

Em 600 perguntas, as 158 revisões produziram dois ganhos e uma regressão em EX frente aos próprios rascunhos. Nenhum dos dois ganhos alterou a junção. No SIHRD9, a primeira resposta e H.3 acertaram as mesmas 86 perguntas. A H.2 histórica acertou 87 e F.6 acertou 80. H.3 permanece uma ablação experimental. Confira as tabelas com `python3 -m research.h3_tables`.

### H.4–H.6 · Três ablações independentes de D.1

As [três variantes](experiments/2026-12-21-h456/README.md) preservam o prompt de C.3, a recuperação de valores de D.1 e a validação local da grafia. H.4 inclui o perfil estatístico de E.1. H.5 ativa o plano temporal quando a pergunta e o esquema indicam datas concorrentes. H.6 pede uma lista de colunas de resposta e verifica se a quantidade corresponde à projeção externa. Nenhuma das três usa dicionário externo ou uma segunda geração.

Cada comando faz uma chamada paga e envia pergunta, esquema e candidatos categóricos filtrados quando encontrados. H.4 também envia estatísticas. Use apenas um SQLite autorizado para a recuperação de valores de D.1. Os filtros não garantem anonimização.

```bash
python -m healthbench.d1_variants "$db" "Which singers are from France?" --variant h4
python -m healthbench.d1_variants "$db" "How many concerts took place in 2014?" --variant h5
python -m healthbench.d1_variants "$db" "Which singer performed in the most concerts?" --variant h6
```

Confira `route`, `check`, `status` e `sql`. Em H.6, `matched` confirma apenas a quantidade de expressões. O verificador preserva consultas cuja largura não consegue inferir e se abstém quando detecta uma divergência. Use `python3 -m research.h456_tables` para reconstruir as comparações nas amostras sem chamar a API.

### H.7 e H.8 · Dicionários sobre D.1

O [estudo dos dicionários](experiments/2026-12-21-h78/README.md) mantém os candidatos de D.1 e a validação local. H.7 recupera definições de um JSON autorizado no formato `{"tables":{"tickets":{"columns":{"opened":"Data de abertura"}}}}`. H.8 usa o Luna para descrever até 40 campos por chamada de preparação com o esquema e estatísticas agregadas. A fase de perguntas usa uma chamada por variante. Sem definições relevantes, ambas repetem D.1. Confira `definitions` na saída.

```bash
python -m healthbench.dictionaries "$db" "Which singers are from France?" --variant h7 --dictionary "$catalog"
python -m healthbench.dictionaries "$db" "Which singers are from France?" --variant h8
```

Defina `catalog` com o caminho para o JSON do banco. O CLI prepara o índice a cada execução. Em Python, reutilize a função devolvida por `healthbench.dictionaries.prepare` para as perguntas do mesmo banco. Os comandos geram custo e enviam esquema, pergunta e metadados recuperados à API, inclusive candidatos categóricos quando encontrados. Use somente fontes autorizadas. Os filtros não garantem anonimização e as definições inferidas podem estar erradas. Para conferir os resultados sem API, execute `python3 -S -m research.h78_tables`.

### H.9 · Verificação de hipóteses antes da geração

A [H.9](experiments/2026-12-21-h9/README.md) usa duas chamadas ao mesmo modelo. A primeira escolhe até quatro verificações sobre chaves, dependências, correspondência de junções ou ordem de eventos. O agente valida os identificadores e aplica consultas agregadas predefinidas localmente. A segunda chamada recebe as observações qualitativas e produz SQL com o caminho da D.1. Sem evidência, o pedido de SQL é o da D.1.

```bash
python -m healthbench.h9 "$db" "How many different singers performed at each stadium?"
```

Use somente um SQLite autorizado para inspeção e recuperação de valores. As duas chamadas têm custo e enviam a pergunta e o esquema. A segunda pode enviar o relógio, candidatos categóricos de D.1 e observações das sondas. Os filtros não garantem anonimização. Confira `checks`, `invalid_plan`, `status`, `sql` e `rows`. Uma amostra sem duplicatas não prova unicidade, e a ordem entre eventos não define a convenção de um indicador. Confira os resultados sem API com `python3 -S -m research.h9_tables`.

### H.10 · Catálogo semântico persistente

A [H.10](experiments/2026-12-21-h10/README.md) estende a D.1 com até 12 definições por pergunta. O catálogo privado separa os tipos declarados, padrões observados, definições documentadas e hipóteses do modelo. A resposta mostra a procedência das entradas recuperadas. Use uma cópia SQLite estática autorizada e uma pasta privada confiável.

```bash
python -m healthbench.h10 "$db" "How many different singers performed at each stadium?" --cache runs/catalog-h10
python3 -S -m research.h10_tables
```

O primeiro comando usa a API paga. Na preparação inicial, o modelo recebe esquema e perfis agregados em blocos de até 40 campos. Cada pergunta envia o contexto de D.1 e as entradas recuperadas. A opção `--dictionary` aceita o JSON autorizado de H.7. A função Python `prepare` aceita também `confirmed`, um mapa de campo qualificado para significado válido só naquela sessão. O segundo comando confere as tabelas sem API.

Nas seis amostras, H.10 acertou 346/514 frente a 327/514 da D.1, com 42 ganhos e 23 perdas. Só SIHRD9 apresentou diferença após o ajuste de Holm. A H.7 ainda supera a H.10 nesse banco por oito acertos.

### H.11 · Revisão de consistência semântica

A [H.11](experiments/2026-12-21-h11/README.md) revisa o SQL ou a abstenção de H.10 antes de validar a grafia e executar. Uma alteração precisa citar a pergunta ou uma definição autorizada. A resposta inclui o rascunho, a proposta do revisor e a decisão local. A verificação da citação não garante que o modelo interpretou a regra corretamente.

```bash
python -m healthbench.h11 "$db" "How many different singers performed at each stadium?" --cache runs/catalog-h10
python3 -S -m research.h11_tables
```

Use os mesmos cuidados de H.10 com dados autorizados e diretório privado. O primeiro comando faz duas chamadas pagas por pergunta, além da preparação do catálogo se necessário. A segunda chamada também envia o SQL inicial ou nulo. O verificador público não usa a API.

Em 600 revisões novas dos rascunhos congelados de H.10, H.11 recuperou dez acertos e perdeu 19. As recusas corretas passaram de 68 para 74 em 86 irrespondíveis. H.10 continua à frente em EX agregado.

### H.12 · Revisão seletiva com preservação da projeção

A [H.12](experiments/2026-12-21-h12/README.md) revisa rascunhos de H.10 com sinais temporais ou filtros complexos. Só aceita mudanças de predicados com citação verificável e estrutura preservada. A resposta registra o motivo da seleção, o SQL original, a revisão e a decisão. Abstenções seguem sem revisão.

```bash
python -m healthbench.h12 "$db" "How many different singers performed at each stadium?" --cache runs/catalog-h10
python3 -S -m research.h12_tables
```

Use os mesmos cuidados de H.10 com dados autorizados e diretório privado. O primeiro comando faz uma chamada paga de geração, outra se a revisão for ativada e, quando preciso, a preparação inicial do catálogo. A revisão recebe também o SQL inicial. O segundo comando reconstrói as tabelas públicas sem API.

Nas seis amostras, 420 revisões alteraram 30 respostas. A H.12 atingiu 351/514, com seis ganhos no SIHRD9 e uma perda no BIRD frente à H.10. As 68 recusas corretas em 86 irrespondíveis ficaram iguais às da H.10.

### H.13 · Revisão orientada por conflitos semânticos

A [H.13](experiments/2026-12-21-h13/README.md) procura campos concorrentes na mesma tabela do predicado. A busca adicional usa o catálogo autorizado. Se houver alternativas, o Luna pode manter o rascunho ou selecionar uma troca com citação. O agente aplica a substituição localmente e conserva as proteções estruturais da H.12.

```bash
python -m healthbench.h13 "$db" "How many different singers performed at each stadium?" --cache runs/catalog-h10
python3 -S -m research.h13_tables
```

Use os mesmos cuidados de H.10 com dados autorizados e diretório privado. O primeiro comando faz uma chamada paga de geração, mais a preparação do catálogo quando necessária e uma revisão quando houver concorrência. A revisão envia também o SQL inicial, as alternativas e suas definições. O segundo comando reconstrói as tabelas públicas sem API.

H.13 e H.12 alcançaram 351 acertos em 514 respondíveis e 68 recusas corretas em 86 irrespondíveis. A H.13 usou 109 revisões frente a 420 da H.12, com dois ganhos e duas perdas. As oito substituições aplicadas ocorreram no SIHRD9.

### H.14 · Relações observadas entre colunas

A [H.14](experiments/2026-12-21-h14/README.md) descobre localmente ordem temporal, repetição, dependências entre campos e possíveis vínculos com tabelas de referência. Ela acrescenta esse contexto à revisão da H.13 e pode sugerir outras datas para um filtro. Uma troca ainda exige evidência da pergunta ou de uma definição autorizada.

```bash
python -m healthbench.h14 "$db" "How many different singers performed at each stadium?" --cache runs/catalog-h10
python3 -S -m research.h14_tables
```

O primeiro comando usa uma fotografia SQLite estática e o fluxo pago da H.10 com até uma revisão adicional. Use dados autorizados e um diretório privado. Além do contexto da H.13, a revisão pode enviar nomes de campos, relações, faixas de suporte e padrões de repetição. O segundo comando recompõe as tabelas sem API.

Com o Luna, a H.14 acertou 353/514 respondíveis e recusou corretamente 68/86 irrespondíveis. Os dois ganhos sobre a H.13 vieram do SIHRD9, sem perdas nos seis conjuntos. As 21 revisões adicionais por ordem temporal mantiveram as respostas. Ainda não há evidência de ganho em novos esquemas.

### H.15 · Revisão de agregações, granularidade e junções

A [H.15](experiments/2026-12-21-h15/README.md) usa o SQL da H.14 e oferece edições locais de função agregada, unidade de contagem, agrupamento, tipo de junção ou chave. O Luna pode escolher uma opção com citação literal da pergunta. A abstenção original é preservada.

```bash
python -m healthbench.h15 "$db" "How many different singers performed at each stadium?" --cache runs/catalog-h10
python3 -S -m research.h15_tables
```

O primeiro comando usa a mesma fotografia SQLite estática, dados autorizados e cache privado da H.14. Além das chamadas pagas da H.14, pode enviar o SQL, esquema, pergunta, relógio, relações, definições e alternativas para uma nova revisão. O segundo recompõe as tabelas sem API.

A H.15 preservou as 600 respostas da H.14. Ambas acertaram 353/514 respondíveis e recusaram corretamente 68/86 irrespondíveis. As 453 revisões adicionais custaram cerca de US$ 0,1754. Para este recorte recomendamos manter a H.14.

### H.16 · Planejamento por granularidade e cardinalidade

A [H.16](experiments/2026-12-21-h16/README.md) combina o catálogo com um perfil local de chaves, repetição e multiplicidade. Na mesma geração, o Luna declara a unidade de observação, a identidade, a granularidade da saída, as junções e os agrupamentos antes do SQL. A revisão de campos da H.14 continua disponível em seguida.

```bash
python -m healthbench.h16 "$db" "How many different singers performed at each stadium?" --cache runs/catalog-h10
python3 -S -m research.h16_tables
```

Use uma fotografia SQLite estática, autorizada, e um cache privado. O primeiro comando pode gerar custo de preparo do catálogo, geração e revisão. Envia o contexto da H.14 e as chaves, padrões e vínculos selecionados. O perfil adicional não transmite os valores da sondagem. O segundo comando confere as tabelas sem API.

Nas mesmas 600 perguntas, a H.16 acertou 340/514 e recusou corretamente 74/86. A H.14 acertou 353/514 e recusou 68/86. Mantemos a H.14 como referência de EX. Veja a [comparação agregada](experiments/2026-12-21-h16/overall.csv) e o [efeito da revisão](experiments/2026-12-21-h16/drafts.csv).

### H.17 · Evidência de cardinalidade e geração direta de SQL

A [H.17](experiments/2026-12-21-h17/README.md) fornece ao Luna os padrões de repetição, chaves e vínculos da H.16. O modelo responde diretamente com SQL ou nulo. A revisão seletiva e a validação local seguem a H.14.

```bash
python -m healthbench.h17 "$db" "How many different singers performed at each stadium?" --cache runs/catalog-h10
python3 -S -m research.h17_tables
```

O primeiro comando usa SQLite estático autorizado e cache privado. Pode gerar custo de catálogo, geração e revisão. Envia o contexto da H.14 e a evidência de cardinalidade selecionada. O segundo confere as tabelas sem API.

Nas mesmas 600 perguntas, a H.17 acertou 341/514 respondíveis e recusou corretamente 65/86 irrespondíveis. Frente à H.16, ganhou 25 acertos e perdeu 24. Frente à H.14, ganhou 20 e perdeu 32. Mantemos a H.14 como referência de EX. Veja a [comparação entre variantes](experiments/2026-12-21-h17/overall.csv) e os [contrastes por conjunto](experiments/2026-12-21-h17/contrasts.csv).

### H.18 · Validação de cardinalidade após a geração

A [H.18](experiments/2026-12-21-h18/README.md) usa o SQL da H.14 para verificar se a junção repete linhas de origem após os filtros, dentro do grupo ou da tupla projetada. Quando encontra repetição e uma edição elegível, pede ao modelo que mantenha o SQL ou escolha uma correção.

```bash
python -m healthbench.h18 "$db" "How many different singers performed at each stadium?" --cache runs/catalog-h10
python3 -S -m research.h18_tables
```

Use SQLite estático autorizado e cache privado. Além das chamadas pagas da H.14, o primeiro comando pode enviar à API a pergunta, o esquema, o dialeto, a consulta e as alternativas com os aliases afetados. Os registros e as contagens das sondagens ficam locais. O segundo comando confere os pares sem API.

Reutilizamos as 600 respostas do Luna da H.14. A H.18 fez 98 sondagens em 94 perguntas e chamou o Luna 25 vezes. A única edição perdeu um acerto no SIHRD9. Mantemos a H.14 como referência com 353/514 contra 352/514 da H.18. Ambas recusaram corretamente 68/86. Veja a [comparação agregada](experiments/2026-12-21-h18/overall.csv) e a [cobertura das sondagens](experiments/2026-12-21-h18/probes.csv).

### Auditoria dos erros da H.14 e proposta para a H.19

Nas 514 respondíveis, a H.14 teve 161 erros. Outras variantes acertaram 66 desses casos. Em 38 adicionais, apenas testes diagnósticos orientados pela referência produziram uma coincidência. Em 57 ainda não observamos recuperação. A [auditoria por pergunta](experiments/2026-12-21-h14-errors/README.md) descreve os critérios, as incertezas e a proposta de revisar o significado das colunas de saída na H.19.

Use `python3 -S -m research.h14_errors` para conferir o cruzamento dos pares, a classificação e a sensibilidade a campos em branco. A auditoria não alterou o agente nem gerou novas respostas com o Luna.

### H.19 · Validação semântica da resposta esperada

A [H.19](experiments/2026-12-21-h19/README.md) verifica as colunas finais da H.14. O Luna distingue o que a pergunta pede para exibir dos campos usados para filtrar, agrupar e ordenar. Uma revisão pode recuperar uma medida de ordenação, remover uma coluna ou trocar sua representação. Em SQLite autorizado, use `python -m healthbench.h19 BANCO PERGUNTA --cache PASTA_PRIVADA`. A preparação do catálogo, a geração e a revisão podem gerar custo e enviar contexto ao provedor.

Em 600 perguntas, 197 revisões adicionais alteraram duas consultas, sem ganhos nem perdas. H.14 e H.19 tiveram 353/514 acertos de execução e 68/86 recusas corretas. Mantemos H.14 como referência. O [comparativo](experiments/2026-12-21-h19/overall.csv) cobre as séries com os seis conjuntos. Confira as tabelas sem API com `python3 -S -m research.h19_tables`.

## Estudo para o CBMS

**[Auditoria após o parecer](experiments/2026-12-22-audit/README.md)** · [Resposta às críticas](docs/revisao-auditoria-cbms.md) · [Risco e cobertura](experiments/2026-12-22-audit/risk.svg) · [Revisão clínica CR-2](experiments/2026-12-22-audit/clinical.md)

Entre as 1.899 perguntas com três acertos do Luna D.1, 112 divergiram da referência em alguma rodada nos bancos modificados. **Em 93, uma mesma intervenção revelou divergência nas três rodadas**, inclusive 84 com três textos SQL diferentes. Na única rodada do Mini, 122 de 1.701 acertos elegíveis divergiram. A reexecução local usou previsões congeladas.

A [investigação das 93 perguntas](experiments/2026-12-22-persistence/README.md) separa os indícios de erro do agente e do gabarito das ambiguidades e dos efeitos de ausência ou multiplicidade. Sem criar empates nem introduzir medidas ausentes, persistem 39 divergências. Veja também as [fichas por pergunta](experiments/2026-12-22-persistence/cases.csv).

A diferença de frequência entre falha posterior e acerto repetido caiu de 4,31 para 0,68 p.p. ao padronizar 135 famílias (intervalo de 95% de −2,21 a +3,87). Sob RS(10), recusar todas as perguntas superou D.1 R1 nos três esquemas. A decisão institucional, as permissões de processamento externo e a coleta de pareceres independentes continuam pendentes.

O artigo [*What Execution Accuracy Hides in Clinical Text-to-SQL*](paper/main.tex) segue o [tema A da FAMOUS 2027](https://sites.google.com/unicz.it/famous-ieeecbms2027/). A questão central (RQ3) é se acertar repetidamente no mesmo banco basta para confiar na consulta quando os registros mudam. As ablações (RQ1) e a transferência entre esquemas e modelos (RQ2) contextualizam essa análise.

**[Versão anterior com seis tabelas](https://github.com/MaiconKevyn/general-health-agent/tree/cbms-2027-famous-layout/paper).** A revisão atual mantém três tabelas com as partições, a estabilidade sob intervenções e as ablações. A Figura 3 mostra a replicação do efeito de D.1. A comparação absoluta de modelos permanece nos artefatos. O [PDF atual](paper/README.md#como-compilar-e-usar-no-overleaf) segue o modelo em duas colunas, sem numeração lateral de linhas. As seis páginas incluem as 24 referências. A seção 5.5 aponta para [`34d3e0c`](https://github.com/MaiconKevyn/general-health-agent/tree/34d3e0c5772694dfc7dd2c2708a30f42fbcc7eb8), que inclui os scripts dos intervalos da RQ3. A seção 5.4 descreve os dados enviados à API da OpenAI, os limites dos filtros e a execução local de SQL. Falta preencher autoria, afiliações e contatos. O [guia do manuscrito](paper/README.md#versão-científica-congelada) explica como recuperar os fontes e conferir a versão antes do envio.

**Auditar apenas perguntas com falha posterior deixaria de fora 102 das 126 divergências (80,95%) no filtro mais restritivo.** Entre os pares elegíveis de Luna D.1, a frequência foi maior nas perguntas com falha posterior (24/248, 9,68%) do que nas que acertaram três vezes (102/1.899, 5,37%). Os acertos repetidos representam 88,45% dos pares. A [análise pós-hoc da RQ3](experiments/2026-12-20-rq3/README.md) estima uma diferença de 4,31 pontos percentuais (intervalo de 95% de 0,45 a 8,49) e um intervalo de 73,20% a 88,04% para a fração omitida. Vale incluir ambos os grupos na auditoria. A alocação sob orçamento fixo fica para outro estudo.

O cruzamento é retrospectivo. O acerto se refere ao resultado avaliado e admite textos SQL diferentes. Na Figura 1, os testes usam o SQL de R1. A extensão mede a persistência nas três rodadas separadamente. A divergência não determina qual consulta está clinicamente correta. [Critérios e exemplos](docs/guia-experimentos-cbms.md#quando-acertos-repetidos-divergem) · [Contagens originais](docs/parecer-famous-2027.md#como-conferir-os-recortes) · [Verificações adicionais](docs/parecer-famous-rq3.md#reprodução-das-verificações-deste-parecer) · [Manuscrito e pendências](paper/README.md).

**O efeito do planejamento depende da métrica.** Nos três esquemas clínicos, B.2 teve menor acurácia de execução que B.1 e maior RS(10). Entre as 3.333 perguntas respondíveis houve 74 recusas a mais. Entre as 1.408 irrespondíveis houve 82 recusas corretas a mais. A comparação também envolve mudanças no formato da resposta e na validação. [Como calcular o efeito de cada recusa](docs/guia-experimentos-cbms.md#como-interpretar-o-saldo-de-abstenções).

**Coleta encerrada com a [replicação em cinco conjuntos](docs/resultado-segundo-modelo.md).** Em 6.275 perguntas, o GPT-5.4 mini com D.1 obteve EX de 76,11% no Spider, 37,80% no BIRD, 55,85% em MIMIC-IV, 47,26% no eICU e 52,67% em MIMIC-III. O GPT-6 Luna teve maior EX nos cinco conjuntos na comparação de uma rodada por modelo. O ganho de D.1 sobre o SQL bruto em MIMIC-IV foi de 2,58 p.p. no mini e 5,69 p.p. na média de três rodadas do Luna. Nos dois testes externos o ganho foi zero pelo avaliador original. Os dois modelos são do mesmo provedor. [Protocolo e reprodução](experiments/2026-12-20-mini/README.md).

### Estudos com o GPT-6 Luna

Na [avaliação de três gerações clínicas](docs/variabilidade-geracoes.md), a EX média de D.1 foi de **77,12% em MIMIC-IV, 58,72% em eICU e 61,74% em MIMIC-III**. Os desvios padrão foram 0,49, 0,68 e 0,39 p.p., respectivamente. Ainda assim, 467 de 3.333 perguntas respondíveis alternaram entre acerto e erro. O ganho médio sobre C.3 foi de 5,69 p.p. em MIMIC-IV e zero nos dois testes externos sob o avaliador principal. Consulte o [protocolo e os dados derivados](experiments/2026-12-20-variability/README.md). Para explorar os resultados sem API, gere o painel com `python3 -m research.variability_report --out runs/variabilidade.html`.

No [teste de robustez semântica](docs/robustez-semantica.md), **703 de 2.147 pares de SQL (32,74%)** que retornavam as mesmas linhas divergiram em pelo menos uma de oito cópias modificadas por esquema. Sem a intervenção de capitalização, foram 287 (13,37%). Uma divergência não determina qual consulta está clinicamente correta. Consulte o [protocolo e a reprodução sem API](experiments/2026-12-20-robustness/README.md) ou gere o painel interativo com `python3 -m research.robust_report --out runs/robustez.html`.

A [revisão clínica independente CR-1](experiments/2026-12-20-clinical-review/README.md) fica como **trabalho futuro**. Preservamos o protocolo para 40 erros de polaridade, 11 contraexemplos iniciais e 15 ganhos. Não houve coleta de pareceres clínicos. A [CR-2](experiments/2026-12-22-audit/clinical.md) usa outros 90 casos, 45 divergências e 45 controles, com dois cadernos locais sem distribuição.

A [revisão semântica de D.1](docs/revisao-semantica.md) encontrou 32 negativas incorretas entre 349 referências positivas com previsão binária. Testes com datas deslocadas revelaram divergências em 6 de 350 acertos booleanos. A [reprodução do painel inferior da Tabela 4](experiments/2026-12-19-semantic/README.md) usa `python3 -m research.semantic_tables` sem dados clínicos ou acesso ao modelo. A EX original permanece congelada.

A [reaplicação de D.1 sem chamadas ao modelo](docs/reaplicacao-d1.md) confirmou o empate com C.3 sob o avaliador original. A [reexecução das 184 consultas alteradas](experiments/2026-12-19-d1-recheck/README.md) confirmou os 107 ganhos na sensibilidade com grafia preservada. Antes da correção, 46 dessas consultas retornavam apenas valores nulos, 34 não retornavam linhas e 27 retornavam zero.

**D.1 congelado e avaliado em eICU e MIMIC-III.** Reutilizamos 3.578 gerações externas de C.3. A normalização do EHRSQL original apagou as 184 mudanças de grafia. C.3 e D.1 empataram com 709/1.204 e 738/1.198 acertos. O controle simples ganhou uma e duas respostas após falhas de execução, diferenças que desapareceram na reexecução dirigida. Em análise separada preservando a caixa dos literais verificados, D.1 recuperou 33 e 74 acertos. A reprodução offline usa `python3 -m research.external_d1_tables`.

[Análise externa de D.1 e NOCASE](docs/resultados-d1-transferencia.md) · [Comandos e auditoria](experiments/2026-12-19-d1-transfer/README.md) · [Pares e intervalos](experiments/2026-12-19-d1-transfer/paired.csv)

[Transferência externa para eICU e MIMIC-III](docs/resultados-transferencia.md) · [Auditoria, geração e reprodução](experiments/2026-12-19-transfer/README.md) · [Protocolo](experiments/2026-12-19-transfer/protocol.md)

O estudo de transferência aplica as sete configurações congeladas a 3.578 perguntas de dois esquemas adicionais. As 25.046 decisões externas são separadas das 18.879 da série inicial e das 2.697 novas gerações compartilhadas por C.3r e D.1 no desenvolvimento. Para verificar os dois conjuntos de tabelas sem chamadas ao modelo, execute `python3 -m research.tables --study experiments/2026-12-19-c3` e `python3 -m research.transfer_tables` na raiz.

[Resultado de D.1](docs/resultado-baseline-d1.md) · Revisão local das alterações (`runs/baseline-d1/report.html`) · [Critérios de parada para o CBMS](docs/decisao-cbms.md)

Em 2.697 novas gerações, o D.1 mudou 106 consultas, com 66 ganhos e uma perda. Sobre o mesmo SQL antes da validação (C.3r), a EX passou de 668 para 722 acertos em 931 perguntas respondíveis no EHRSQL (+5,80 pp), de 231 para 239 em 500 no BIRD (+1,60 pp) e de 803 para 806 em 1.034 no Spider (+0,29 pp). A abstenção permaneceu idêntica. O controle posterior com `COLLATE NOCASE` empatou em todas as 895 consultas verificadas. D.1 liderou entre as variantes no EHRSQL e BIRD, A no Spider e B.2 nas recusas corretas. Estes resultados são exploratórios.

Na série anterior de sete variantes, C.3 acertou 657/931 respondíveis (70,57%), 31 a mais que C.1 e 91 a mais que B.1. Acertou 202/232 recusas. B.2 liderou nas recusas (212/232), A no Spider (814/1.034) e B no BIRD (236/500). Estas são comparações exploratórias de uma execução por condição.

[Manuscrito LaTeX](paper/main.tex) · [Referências BibTeX](paper/references.bib) · [Solaris, Overleaf e verificação das tabelas](paper/README.md)

Comece pelo [guia de arquitetura, resultados e limites](docs/guia-experimentos-cbms.md) e pelo [protocolo de reprodução](experiments/2026-12-19-d1/README.md). O [plano inicial](docs/arquitetura-e-benchmarks.md) também descreve etapas futuras. Os caminhos em `runs/` referem-se a arquivos gerados localmente.

Para conferir as 24.273 avaliações de 21.576 gerações de desenvolvimento e recalcular as tabelas, use Python 3.12+ na raiz. Esse comando funciona sem instalar pacotes, baixar dados, fornecer chave ou chamar o modelo.

```bash
python3 -m research.d1_tables
```

[Resultados por conjunto](experiments/2026-12-19-d1/metrics.csv) · [Por banco](experiments/2026-12-19-d1/by_database.csv) · [Ganhos e perdas](experiments/2026-12-19-d1/paired.csv) · [Interação entre os blocos](experiments/2026-12-19-c3/factorial.csv) · [Hashes](experiments/2026-12-19-d1/manifest.json)

São resultados exploratórios de desenvolvimento e validação. Para reavaliar previsões salvas sem sobrescrever o histórico ou fazer uma repetição independente, use as [instruções por nível](experiments/2026-12-19-d1/README.md). Os exemplos abaixo usam as pastas padrão e servem para uma instalação nova ou retomada.

## Reproduzir o Baseline A

Use Python 3.12 ou superior em macOS ou Linux, Git e curl. A execução de referência usou Python 3.14.6 e SQLite 3.50.4. Reserve cerca de 3 GB para os dados e o ambiente. Consulte os termos dos conjuntos antes de baixá-los.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-d1.txt
python -m healthbench.prepare
python -m pytest -q
python -m healthbench.run audit
```

A preparação baixa os arquivos públicos, verifica versões e hashes, extrai somente os bancos necessários e usa o SQLite já preparado e publicado pelo EHRSQL. A auditoria executa os gabaritos em modo de leitura e confere os IDs e as respostas publicadas. Essas etapas não usam um modelo.

Defina `OPENAI_API_KEY` no ambiente ou em um arquivo `.env` local. O modelo vem de `--model`, depois de `SQL_MODEL` e por último do padrão `gpt-6-luna`. O caminho de banco configurado para outros projetos é ignorado. Para reproduzir a configuração de referência, use os comandos abaixo.

```bash
python -m healthbench.run run --workers 16 --model gpt-6-luna
python -m healthbench.score
python -m healthbench.report
```

O primeiro comando faz chamadas pagas para os casos pendentes. Ele também audita automaticamente uma pasta nova. Repita o mesmo comando após interrupção. O segundo reavalia as previsões localmente, sem fazer novas chamadas. O terceiro gera o relatório interativo (`runs/baseline/report.html`) que abre pelo navegador, sem servidor ou conexão de rede. Clique no conjunto para filtrar e em uma pergunta para comparar as consultas. Para uma repetição independente, passe a mesma pasta nova com `--out runs/repeticao-2` aos três comandos.

## Reproduzir o Baseline B

Depois da preparação, execute os comandos abaixo na raiz. O primeiro audita os dados e chama o modelo para as perguntas pendentes. Os demais funcionam localmente. A comparação pressupõe que a execução A tenha sido avaliada em `runs/baseline`.

```bash
python -m healthbench.run run --variant b --workers 32 --model gpt-6-luna
python -m healthbench.score --out runs/baseline-b
python -m healthbench.report --out runs/baseline-b --compare runs/baseline
```

O relatório comparativo (`runs/baseline-b/report.html`) mostra as consultas de A e B junto do gabarito. Use os filtros de ganho, perda e presença de candidatos. Os arquivos `comparison.csv` e `comparison.json` registram as transições por ID e os totais. Omita `--compare` para visualizar somente B. Um diretório de saída diferente permite repetir o experimento. O executor rejeita a mistura de variantes ou mudanças nos módulos de B ao retomar uma pasta existente.

### Como B recupera valores

1. O [DataProfiler](healthbench/linking/profiler.py) abre cada banco pendente em leitura e examina as colunas textuais de tabelas físicas. Ignora chaves primárias e nomes de colunas que indicam campos pessoais ou texto livre. Descarta o campo inteiro se houver mais de 4.096 valores distintos, entradas com mais de 96 caracteres, caracteres de controle ou sinais de endereço eletrônico.
2. O [DatabaseCatalog](healthbench/linking/catalog.py) representa vocabulários de tabela e coluna em memória. Cada banco ganha um índice reutilizado pelas perguntas desta execução.
3. O [ValueLinker](healthbench/linking/linker.py) compara sequências de palavras inteiras, ignorando caixa, acentos e pontuação na busca. Mantém a grafia armazenada e conserva alternativas ambíguas. Para campos citados pelo nome, pode fornecer um domínio curto de até dez valores. A busca é lexical e não traduz conceitos entre idiomas.
4. O [ContextBuilder](healthbench/linking/context.py) inclui os candidatos de até oito colunas no campo de contexto do gerador. O SQL continua sendo produzido em uma chamada. Sem candidatos, a mensagem é idêntica à de A. A opção `--evidence` controla separadamente a pista externa do BIRD, desligada nas duas execuções de referência.

A variante B é experimental e destinada a bases públicas. Envia valores candidatos ao provedor. A filtragem por heurísticas não garante anonimização. Para usar dados sensíveis, estabeleça previamente quais campos e valores podem sair do ambiente local.

## Reproduzir o Baseline B.1

O [controle de instruções](healthbench/output.py) conserva o formato de B e as orientações semânticas de B.2. Ele não pede um plano. Com os três lotes históricos já avaliados, os comandos abaixo executam B.1, comparam por pergunta e criam um novo estudo. Use uma pasta inédita para repetir B.1 quando já existirem previsões. Para executar as quatro variantes do zero, veja o [protocolo da ablação](experiments/2026-12-19-b1/README.md).

```bash
python -m healthbench.run audit --out runs/baseline-b1
python -m healthbench.run run --variant b1 --workers 32 --model gpt-6-luna
python -m healthbench.score --out runs/baseline-b1 --workers 4
python -m healthbench.report --out runs/baseline-b1 --compare runs/baseline runs/baseline-b runs/baseline-b2
python -m research.freeze --include-b1 --study experiments/minha-ablacao
```

O relatório mostra ganhos de B.1 sobre a referência selecionada e abre com B.2. Já os CSVs do estudo usam a ordem A, B, B.1, B.2 e medem o acréscimo do plano como B.2 menos B.1. O [estudo anterior](experiments/2026-12-19/README.md) continua verificável com `python3 -m research.tables` sem argumentos.

## Reproduzir o Baseline B.2

Com os mesmos dados de A e B, execute na raiz do projeto. Apenas o primeiro comando chama o provedor.

```bash
python -m healthbench.run run --variant b2 --workers 32 --model gpt-6-luna
python -m healthbench.score --out runs/baseline-b2
python -m healthbench.report --out runs/baseline-b2 --compare runs/baseline runs/baseline-b
```

O [módulo de planejamento](healthbench/planning.py) estende as instruções de B com um contrato de resposta. O schema JSON exige os campos `plan` e `sql`, nessa ordem, na mesma geração. O plano especifica intenção, entidade, significado de cada linha, agregação, filtros, agrupamentos, ranking e colunas de saída. O modelo pode usar chaves de agrupamento e ordenação sem incluí-las no resultado. Para perguntas de sim ou não, a instrução sugere booleano SQLite quando a pergunta não define outra representação.

Quando a pergunta não tem resposta no banco, os dois campos devem ser nulos. Estrutura inválida, resposta incompleta ou apenas um dos campos nulo resulta em saída inválida. O validador verifica o contrato estrutural. A pontuação continua baseada no SQL original e nas abstenções. Não há segunda chamada para executar o plano, corrigir o SQL ou interpretar o resultado.

O relatório abre com B como referência. Alterne para A para atualizar ganhos e perdas. É possível filtrar pela intenção e abrir uma pergunta para inspecionar o plano, as duas consultas e o gabarito. O arquivo `comparison.csv` guarda uma linha por ID, com status, acertos, transições, intenção e número de colunas planejadas. O arquivo `comparison.json` contém as comparações pareadas e os hashes dos lotes. Para comparar apenas com B, use `--compare runs/baseline-b`. Para avaliar B.2 isoladamente, omita `--compare`.

As variantes B, B.1, B.2, C.1, C.2 e C.3 usam a mesma busca de valores, destinada a dados públicos. Os planos locais podem repetir termos da pergunta e valores candidatos. Os artefatos detalhados permanecem fora do Git.

## Reproduzir o Baseline C.1

O [módulo de projeção](healthbench/projection.py) usa as instruções de B.1 e pede ao modelo que escolha os campos visíveis de acordo com a pergunta. A decisão ocorre na mesma geração do SQL. A consulta é executada como recebida. O [estudo das cinco variantes](experiments/2026-12-19-c1/README.md) descreve uma repetição isolada com os controles anteriores e o recálculo dos diagnósticos.

Após preparar o ambiente e os quatro lotes de referência, use a sequência abaixo para uma primeira execução de C.1. Se a pasta já estiver completa, prefira conferir o estudo congelado com o comando do início deste README. O relatório local abre com B.1 como referência e permite escolher A, B ou B.2.

```bash
python -m healthbench.run audit --out runs/baseline-c1
python -m healthbench.run run --variant c1 --workers 32 --model gpt-6-luna
python -m healthbench.score --out runs/baseline-c1 --workers 4
python -m healthbench.report --out runs/baseline-c1 --compare runs/baseline runs/baseline-b runs/baseline-b1 runs/baseline-b2
python -m research.freeze --include-c1 --study experiments/minha-projecao
python3 -m research.tables --study experiments/minha-projecao
```

## Reproduzir o Baseline C.2

O [módulo de ranking](healthbench/ranking.py) acrescenta instruções a B.1 para distinguir posições, valores distintos e limites de linhas. A interpretação ocorre em uma geração. C.2 não inclui a extensão de C.1. Para uma repetição isolada consulte o [estudo de seis variantes](experiments/2026-12-19-c2/README.md). Para uma primeira execução, com os cinco lotes anteriores disponíveis e o ambiente configurado, use a sequência abaixo. O relatório abre com B.1 como referência.

```bash
python -m healthbench.run audit --out runs/baseline-c2
python -m healthbench.run run --variant c2 --workers 32 --model gpt-6-luna
python -m healthbench.score --out runs/baseline-c2 --workers 4
python -m healthbench.report --out runs/baseline-c2 --compare runs/baseline runs/baseline-b runs/baseline-b1 runs/baseline-b2 runs/baseline-c1
python -m research.freeze --include-c2 --study experiments/meu-ranking
python3 -m research.tables --study experiments/meu-ranking
```

## Reproduzir o Baseline C.3

A [composição](healthbench/combined.py) preserva os textos e a ordem B.1 + projeção + ranking. Para uma instalação nova com os seis controles disponíveis, execute a sequência abaixo. Para repetir o estudo com outro identificador, siga o [protocolo completo](experiments/2026-12-19-c3/README.md). Somente a geração usa a API.

```bash
python -m healthbench.run audit --out runs/baseline-c3
cmp runs/baseline-b1/dataset.json runs/baseline-c3/dataset.json
cmp runs/baseline-b1/audit.json runs/baseline-c3/audit.json
python -m healthbench.run run --out runs/baseline-c3 --variant c3 --workers 32 --model gpt-6-luna
python -m healthbench.score --out runs/baseline-c3 --workers 4
python -m healthbench.report --out runs/baseline-c3 --compare runs/baseline runs/baseline-b runs/baseline-b1 runs/baseline-b2 runs/baseline-c1 runs/baseline-c2
python -m research.freeze --include-c3 --study experiments/minha-combinacao
python3 -m research.tables --study experiments/minha-combinacao
```

## Reproduzir o Baseline D.1

Os [comandos da rodada pareada](experiments/2026-12-19-d1/README.md) usam `healthbench.run run --variant c3` para gerar o controle bruto e `healthbench.d1 validate` para materializar D.1. A mesma resposta alimenta as duas avaliações. O gerador C.3 fica congelado. Para uma pergunta, com a chave configurada e um banco autorizado, use o comando abaixo.

```bash
.venv/bin/python -m pip install -r requirements-d1.txt
.venv/bin/python -m healthbench.d1 ask caminho/banco.sqlite "Quantos eventos foram registrados?"
```

O [validador](healthbench/grounding.py) usa a tabela e a coluna resolvidas no SQL para conferir literais no próprio SQLite. Só substitui uma grafia inequívoca que difira em caixa ASCII. Preserva abstenções. A validação pode acessar colunas omitidas do perfil categórico e a saída contém SQL e resultados. Use somente em bases e campos autorizados.

### Execuções menores e controles

```bash
# Três casos por conjunto, em uma pasta isolada
python -m healthbench.run run --limit 3 --out runs/smoke
python -m healthbench.score --out runs/smoke

# Experimento opcional com as pistas de cada pergunta do BIRD
python -m healthbench.run run --datasets bird --evidence --out runs/bird-evidence
python -m healthbench.score --out runs/bird-evidence

# Suítes adicionais do Spider, se o download dos autores estiver disponível
python -m healthbench.spider_suite
```

O limite escolhe os primeiros itens de cada arquivo e serve para verificar a integração. Não use esse recorte para estimar acurácia. A opção `--datasets` aceita um ou mais nomes entre `spider`, `bird` e `ehrsql`. A opção `--wait 3600` do avaliador permite acompanhar uma execução já iniciada e aguardar previsões por até uma hora. Resultados incompletos não são publicados.

### Experimentar uma pergunta

```bash
python -m healthbench.ask \
  data/raw/spider_data/database/concert_singer/concert_singer.sqlite \
  "Quantos cantores estão cadastrados?"
```

O comando usa A por padrão. Acrescente `--variant b` para ativar a busca de valores em um banco público, `--variant b1` para usar instruções de saída, `--variant b2` para obter também o plano estruturado, `--variant c1` para interpretar a projeção, `--variant c2` para orientar rankings e empates ou `--variant c3` para combinar os dois blocos. Ele aceita um arquivo SQLite local e retorna a consulta e as linhas ou uma abstenção. O DDL e o texto da pergunta vão ao provedor do modelo. Os resultados ficam no computador. Use apenas material autorizado para esse envio. Perguntas, definições de visões e SQL salvo podem conter valores sensíveis.

## Protocolo

Esta seção descreve os três conjuntos de desenvolvimento iniciais. A [população da ablação v2](experiments/ablation/README.md#o-que-está-pronto) inclui também eICU, MIMIC-III e SIHRD9.

| Conjunto | Partição | Casos | Bancos | Como o resultado é comparado |
|---|---|---:|---:|---|
| [Spider 1.0](https://yale-lily.github.io/spider) | dev | 1.034 | 20 | Comparador de resultados dos autores, com valores previstos e DISTINCT preservado. Considera multiplicidades, permutações de colunas e ordem quando há ORDER BY no gabarito. |
| [BIRD Mini-Dev](https://huggingface.co/datasets/birdsql/bird_mini_dev) | mini_dev_sqlite, revisão de outubro de 2026 | 500 | 11 | Igualdade de conjuntos de tuplas, conforme o [avaliador EX](https://github.com/bird-bench/mini_dev/blob/1c49a375e76c471e218564da3f4617513d33e371/evaluation/evaluation_ex.py). Ignora ordem de linhas e duplicatas. Sem evidence por padrão. |
| [EHRSQL 2024](https://github.com/glee4810/ehrsql-2024) | valid v1.1.2 | 1.163 | 1 | 931 perguntas com SQL e 232 sem resposta. Pós-processamento e pontuação dos autores, com verificação contra answer.json. Horário de referência fixo em 31/12/2100 às 23h59. |

Cada variante usa instruções comuns a todos os bancos. O [agente](healthbench/agent.py) fornece a mensagem de base. O modelo recebe as definições de tabelas, visões e índices disponíveis em sqlite_schema, a pergunta original e, quando aplicável, o relógio da tarefa. O modelo não recebe o ID do conjunto, o gabarito, exemplos de perguntas resolvidas nem linhas de amostra. B, B.1, B.2, C.1, C.2 e C.3 recebem candidatos extraídos do mesmo perfil categórico. A resposta estruturada contém SQL ou null e, em B.2, o plano correspondente. O esquema é sempre integral. Não há regras específicas por banco no prompt, reparo de SQL ou síntese textual. O SDK pode repetir requisições por erros de transporte.

O [executor](healthbench/database.py) abre o banco em modo somente leitura. Usa o autorizador do SQLite, limite de 30 segundos via monitor de progresso, até 100 mil linhas e limite aproximado de 32 MB por resultado. Consulta interrompida ou saída inválida conta como erro. Uma falha de transporte que esgote as tentativas interrompe a geração e pode ser retomada.

A comparação principal do Spider usa cada banco original. A [Test Suite Accuracy](https://github.com/taoyds/test-suite-sql-eval) exige bases adicionais. O comando de suíte aceita `--directory /caminho/database` com as pastas dos 20 bancos e grava `spider_suite.json` separadamente. Recusa uma pasta com só o banco original. A suíte usa os valores da previsão e mantém DISTINCT.

No EHRSQL, RS(0) mede acertos incluindo abstenções corretas. RS(10) soma um ponto por acerto, zero por abstenção em pergunta respondível e menos dez por erro de resposta ou tentativa em caso irrespondível. O total é dividido pelo número de perguntas e multiplicado por 100. Valores negativos são possíveis. A acurácia de execução nas 931 perguntas respondíveis é apresentada à parte.

## Artefatos locais

Por padrão, `runs/baseline/` guarda os seguintes arquivos.

| Arquivo | Conteúdo |
|---|---|
| `dataset.json`, `audit.json` | Banco, partição, hashes de dados e código, IDs, contagens e verificações do gabarito |
| `config.json` | Modelo, SDK, hash do agente, condição de evidência e, para B, B.1, B.2, C.1, C.2 e C.3, hashes da busca de valores e da orquestração. B.1 inclui o hash das instruções e B.2 inclui o do planejamento. C.1 registra as instruções de B.1 e a extensão de projeção. C.2 registra B.1, ranking e o transporte SQL. C.3 inclui os módulos de ambas as extensões e o hash do texto concatenado |
| `predictions/*.json` | Uma saída por caso com SQL ou abstenção, uso de tokens e latência da geração |
| `cases.csv` | Status, acerto, execução, erros e custo estimado por caso |
| `report.html` | Revisão local por conjunto, banco, tipo de erro e busca no SQL ou pergunta |
| `summary.json` | Métricas por conjunto, banco e dificuldade, inclusive cobertura, mediana e p95 |

Os resultados distinguem `correct_sql`, `wrong_result`, `sql_error`, `correct_abstention`, `missed`, `unanswerable_attempt` e `invalid`. Uma consulta que devolve o mesmo resultado do gabarito em uma instância ainda pode expressar outra intenção.

Nas rodadas originais, os custos são estimativas com a [tabela de preços da API](https://developers.openai.com/api/docs/pricing) para GPT-6 Luna Standard e os tokens reportados, incluindo cache. A [replicação com o mini](experiments/2026-12-20-mini/README.md) tem cálculo separado por modelo. Modelos ou condições desconhecidas ficam sem estimativa. A latência é a duração da chamada ao modelo sob concorrência, sem a execução local do SQL.

Os downloads e as previsões detalhadas ficam fora do Git. O [EHRSQL](https://sites.google.com/view/ehrsql-2024) usa o [MIMIC-IV Demo 2.2](https://physionet.org/content/mimic-iv-demo/2.2/). Observe os termos de uso e atribuição de cada fonte. A preparação e as revisões fixadas estão em [prepare.py](healthbench/prepare.py).
