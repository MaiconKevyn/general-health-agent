# Como saber se o agente entendeu a pergunta?

Guia de estudo e roteiro para apresentar *What Execution Accuracy Hides in Clinical Text-to-SQL* ao laboratório. Comece pelas seções 1 e 2. Depois acompanhe o caminho de uma pergunta na seção 3. Para ensaiar uma apresentação de 12 minutos, use a seção 7. O inventário no fim serve para consulta.

**Abertura de 30 segundos para o laboratório**

> Text-to-SQL é transformar uma pergunta em linguagem natural em uma consulta SQL. Construímos um agente que lê a estrutura de um banco e tenta responder sem regras escritas para aquele hospital. Depois investigamos se acertar a resposta várias vezes é uma boa garantia de que ele entendeu a pergunta. Para testar isso, mantivemos as consultas fixas e mudamos os dados.

**Vocabulário básico.** SQLite é o sistema que executa as consultas. SQL é a linguagem que descreve quais dados buscar. EHR é a sigla em inglês para prontuário eletrônico. RQ identifica uma pergunta de pesquisa do artigo. Um *baseline* é uma configuração de referência usada para medir o efeito de uma mudança.

## 1. Comece com um caso que o grupo consegue resolver

Imagine uma tabela de observações com dois registros. Pergunte ao grupo **“Qual é a última temperatura disponível?”**

| Horário | Temperatura |
|---|---:|
| 08h00 | 36,7 °C |
| 09h00 | 37,2 °C |

Duas pessoas escrevem SQL diferente. Uma busca o registro mais recente. A outra busca a medição mais recente que tenha valor. As duas obtêm 37,2 °C. O avaliador dá um acerto para cada uma.

Agora mantenha o registro das 09h00, mas apague apenas a temperatura. Antes de revelar o resultado, peça ao grupo que aposte se as consultas continuam concordando.

**Demonstração reproduzível.** Cole o bloco inteiro em um terminal com Python 3. O exemplo é sintético, roda em memória e dispensa API e dados clínicos.

```bash
python3 - <<'PY'
import sqlite3

db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE leitura (hora TEXT PRIMARY KEY, temperatura REAL)")
db.executemany("INSERT INTO leitura VALUES (?, ?)", [("08:00", 36.7), ("09:00", 37.2)])
registro = "SELECT temperatura FROM leitura ORDER BY hora DESC LIMIT 1"
medicao = "SELECT temperatura FROM leitura WHERE temperatura IS NOT NULL ORDER BY hora DESC LIMIT 1"

def comparar():
    return tuple(db.execute(sql).fetchone()[0] for sql in (registro, medicao))

print("Antes", comparar())
assert comparar() == (37.2, 37.2)
db.execute("UPDATE leitura SET temperatura = NULL WHERE hora = '09:00'")
print("Depois", comparar())
assert comparar() == (None, 36.7)
db.close()
PY
```

A primeira consulta devolve uma linha com `NULL`. A segunda devolve 36,7 °C. Se a pergunta fosse “o que consta no último registro?”, a primeira seria adequada. A intenção muda qual consulta escolher. **Uma igualdade de resultados em um banco pode esconder uma diferença de significado.** Esse é o problema central do artigo.

O projeto começou com um objetivo de engenharia. Queríamos trocar de banco sem reescrever o agente para cada hospital, como seria necessário com regras específicas do DATASUS. O agente recebe a pergunta e um SQLite já escolhido, descobre a estrutura e propõe uma consulta ou se abstém. O estudo investiga até onde isso funciona e como reconhecer falhas que uma média de acertos esconde. Ele não descobre sozinho definições institucionais ausentes do banco.

## 2. O que são os cinco conjuntos e os 34 bancos?

Pense em uma prova. O **benchmark** fornece as questões, as referências e as regras de correção. Uma **partição** é o recorte usado da prova. O **banco** contém os registros sobre os quais o SQL roda. O **esquema** descreve tabelas, colunas, tipos e relações. O gabarito fica com o avaliador. O banco já vem indicado em cada caso.

| Partição usada | Bancos | Respondíveis | Irrespondíveis | Total | Papel no estudo |
|---|---:|---:|---:|---:|---|
| Spider 1.0, desenvolvimento | 20 | 1.034 | 0 | 1.034 | Verificar se mudanças úteis na saúde também ajudam em outros domínios |
| BIRD Mini-Dev, SQLite | 11 | 500 | 0 | 500 | Testar vocabulários, filtros e cálculos sem fornecer as dicas externas |
| EHRSQL 2024 v1.1.2, validação, MIMIC-IV | 1 | 931 | 232 | 1.163 | Desenvolver o agente em perguntas clínicas e testar quando recusar |
| EHRSQL original v1.5.0, teste, eICU | 1 | 1.204 | 588 | 1.792 | Transferir o agente para uma organização diferente dos eventos de UTI |
| EHRSQL original v1.5.0, teste, MIMIC-III | 1 | 1.198 | 588 | 1.786 | Medir transferência para um esquema relacionado ao MIMIC-IV |
| **Total** | **34** | **4.867** | **1.408** | **6.275** | **4.741 perguntas nos três esquemas clínicos** |

São 6.275 perguntas, não pacientes ou chamadas de API. Uma pergunta pode ser repetida em várias variantes e rodadas. Os primeiros três conjuntos orientaram o desenvolvimento. Os dois últimos foram usados para transferência. O DATASUS motivou a pergunta de engenharia e ficou fora das medições.

### Por que cada fonte importa?

- **[Spider](https://yale-lily.github.io/spider).** Separar cantores, shows e estádios exige escolher tabelas e caminhos de junção. É um controle para generalização entre domínios. Uma regra desenhada para eventos clínicos pode prejudicar esse tipo de consulta.
- **[BIRD Mini-Dev](https://github.com/bird-bench/mini_dev).** Pode ser necessário interpretar códigos ou definições de negócio. O arquivo traz dicas chamadas `evidence`. O experimento as omitiu para testar o que o agente conseguia inferir da pergunta e do banco. Por isso a EX não é diretamente comparável à de sistemas que recebem essas dicas. Mesmo com bancos como `thrombosis_prediction`, o conjunto é multidomínio.
- **[EHRSQL 2024](https://github.com/glee4810/ehrsql-2024) sobre [MIMIC-IV Demo v2.2](https://physionet.org/content/mimic-iv-demo/2.2/).** A demonstração pública deriva de registros desidentificados de 100 pacientes. O SQLite adaptado tem 17 tabelas. Para encontrar um exame, por exemplo, pode ser preciso associar o dicionário `d_labitems` aos resultados em `labevents`. É aqui que desenvolvemos as instruções clínicas e examinamos os erros.
- **[EHRSQL original](https://github.com/glee4810/EHRSQL/tree/01241a3c55bda895561c76923251ea2421d2e892) sobre [eICU](https://physionet.org/content/eicu-crd/2.0/).** A fonte de origem reúne UTIs de diferentes centros. O SQLite do benchmark tem 10 tabelas, entre elas `patient`, `lab` e `medication`. É um teste útil para saber se o agente consegue deixar de depender dos nomes e relações da família MIMIC.
- **EHRSQL original sobre [MIMIC-III](https://physionet.org/content/mimiciii/1.4/).** O SQLite tem 17 tabelas. Há estruturas familiares, como `ADMISSIONS` e `LABEVENTS`, e diferenças como `INPUTEVENTS_CV`. A proximidade entre esquemas ajuda a interpretar por que alguns ganhos se transferem.

Os dois últimos arquivos têm valores de pacientes embaralhados pelos autores do benchmark. Usamos essas versões distribuídas pelo EHRSQL. Os links da PhysioNet identificam a origem. Substituir os arquivos pelos bancos completos ou por eICU Demo mudaria o experimento. Há também modelos de pergunta compartilhados entre partições. O estudo mede transferência entre esquemas de benchmark, sem validar uso em hospitais.

## 3. Siga uma pergunta pelo código

Exemplo inventado para o quadro branco. O banco tem `dose(internacao, medicamento, horario)`. A pergunta é “Quais internações têm registro de Aspirin?”. A grafia armazenada é `aspirin`. O agente precisa reconhecer tanto a coluna a exibir quanto o valor do filtro.

| Etapa | O que acontece no exemplo | Onde conferir |
|---|---|---|
| 1. Adaptar | O adaptador separa a pergunta, o arquivo SQLite e o relógio do benchmark. A referência segue para a avaliação. | [Conjuntos iniciais](../healthbench/datasets.py) e [transferência](../research/transfer.py) |
| 2. Ler o esquema | O sistema lê as definições de tabelas, visões e índices. O modelo vê o esquema completo e precisa associar “internações” a `internacao`. Isso é *schema linking*. | [Banco e execução](../healthbench/database.py) |
| 3. Buscar valores | O código local associa “Aspirin” a uma grafia candidata em `medicamento`. Isso é *value linking*. | [Contexto](../healthbench/linking/context.py) e [busca](../healthbench/linking/linker.py) |
| 4. Gerar | C.3 orienta o modelo a devolver apenas a coluna pedida, sem repetir uma internação com várias doses. A saída contém SQL ou uma recusa explícita. | [Instruções combinadas](../healthbench/combined.py) |
| 5. Conferir a grafia | Se o SQL ainda usa `'Aspirin'`, D.1 procura uma única grafia compatível no banco. Se encontrar apenas `'aspirin'`, troca o literal. | [Validação](../healthbench/grounding.py) |
| 6. Executar e avaliar | Uma conexão de leitura executa o SQL. No benchmark, o avaliador compara a saída com a referência segundo as regras do conjunto. | [Fluxo D.1](../healthbench/d1.py) e [avaliação](../healthbench/evaluation.py) |

Após a validação, uma consulta possível seleciona cada internação uma única vez.

```sql
SELECT DISTINCT internacao
FROM dose
WHERE medicamento = 'aspirin'
```

Agora troque a pergunta por “Por que o médico escolheu esse medicamento?”. As três colunas não registram intenção. A resposta adequada é a abstenção. Uma consulta que retorna zero linhas, uma linha com `NULL` e uma recusa explícita são três eventos diferentes.

**Onde está a parte genérica?** A função [`ask` de D.1](../healthbench/d1.py) encadeia recuperação, geração, validação e execução em Python. Na troca de banco, o mesmo código lê as novas tabelas e valores. O modelo decide quais relações usar. Em outro banco, a medicação pode estar ligada à internação por uma tabela intermediária. Encontrar essa ligação passa a fazer parte da tarefa. Os adaptadores e avaliadores conhecem regras de cada benchmark e ficam fora desse caminho de geração.

**O que sai da máquina?** A API recebe pergunta, esquema e, conforme o caso, horário de referência e valores candidatos filtrados. Os resultados SQL ficam locais. O filtro exclui prováveis identificadores, campos livres e vocabulários grandes. Envia até dez grafias por coluna em até oito colunas. Isso não garante anonimização. O gerador não recebe IDs de avaliação, gabaritos ou métricas. O relógio para expressões relativas é fixado em 31 de dezembro às 23h59 de 2100 no MIMIC-IV e de 2105 na transferência.

## 4. Como isolamos o efeito das mudanças?

Cada variante usa uma geração por pergunta por rodada. D.1 reutiliza a geração de C.3. As siglas descrevem a construção das variantes. Historicamente B.2 veio antes de B.1, criado depois para isolar o efeito do plano.

| Variante | O que muda | Pergunta que o contraste responde |
|---|---|---|
| A | Esquema completo e instruções básicas | Qual é o ponto de partida sem valores recuperados? |
| B | A mais valores candidatos | Ver grafias do banco ajuda a filtrar? |
| B.1 | B mais instruções sobre formato, granularidade e resultado | O agente sabe o que devolver, por exemplo uma linha por internação? |
| B.2 | Orientações de resposta e plano estruturado junto com o SQL | Explicitar o plano melhora a decisão? Mudam também o formato e a validação da saída. |
| C.1 | B.1 mais projeção | Uma coluna usada na ordenação precisa aparecer no resultado? |
| C.2 | B.1 mais ranking e empates | “Os três primeiros” e “os três maiores valores distintos” pedem a mesma coisa? |
| C.3 | B.1 mais projeção e ranking | O efeito de combinar as duas instruções é aditivo? |
| D.1 | Validação local sobre o SQL de C.3 | Quanto a correção da grafia muda a execução com a geração fixa? |

É um estudo de ablação parcial. Só B.1, C.1, C.2 e C.3 formam um desenho fatorial 2 × 2 completo. No MIMIC-IV, a projeção sozinha elevou EX de 60,79% para 67,24%. Ranking sozinho levou a 61,22%. Juntos atingiram 70,57%. A interação exploratória foi +2,90 pontos percentuais. Os erros vistos durante o desenvolvimento ajudaram a escolher esses blocos. Só uma ordem das instruções foi testada.

D.1 analisa o SQL com SQLGlot e verifica igualdades simples entre coluna e texto. Se houver duas grafias compatíveis ou nenhum valor correspondente, preserva o literal. O limite é de 16 buscas e dois segundos por pergunta. Não altera uma recusa nem conserta uma junção ou janela temporal errada. O controle simples usa comparação sem distinguir maiúsculas de minúsculas nos mesmos locais. Nos dados avaliados não houve evidência de vantagem da regra de unicidade sobre esse controle.

## 5. Como ler os resultados sem misturar experimentos?

**EX** é a porcentagem de perguntas respondíveis cuja execução concorda com a referência. Uma recusa indevida ou um erro SQL continua no denominador. Para as irrespondíveis, conte as recusas corretas separadamente. No MIMIC-IV, Luna D.1 acertou 722 de 931 respondíveis (77,55%) e recusou 202 de 232 irrespondíveis (87,07%). Dividir 722 por 1.163 responderia a outra pergunta.

O cálculo da concordância depende do avaliador. Spider considera a ordem quando o gabarito contém `ORDER BY`. BIRD compara conjuntos de linhas e ignora duplicatas. EHRSQL 2024 aplica seu pós-processamento. O EHRSQL original converte o SQL para minúsculas e compara representações ordenadas das primeiras 100 linhas. Por isso comparamos variantes dentro de cada partição e evitamos uma EX global.

### RQ1. Orientar a resposta ou exigir um plano?

No desenvolvimento, B ganhou 121 perguntas do MIMIC-IV e perdeu 47 contra A. No Spider, ganhou 25 e perdeu 35. Recuperar valores pode ajudar em um conjunto e atrapalhar em outro.

Comparando B.2 com B.1 nos três esquemas clínicos, o plano trouxe 82 recusas corretas adicionais e também 74 recusas indevidas adicionais. A EX caiu nos três. Já o indicador de confiabilidade RS(10) subiu nos três. Ele soma um ponto por acerto ou recusa correta, desconta dez por tentativa incorreta e atribui zero à recusa indevida. O escore é a soma multiplicada por 100 e dividida pelo total de perguntas. Uma política mais cautelosa pode melhorar esse escore mesmo respondendo menos perguntas. Esses pesos são convencionais e não medem risco clínico.

### RQ2. Os ganhos se repetem fora do desenvolvimento?

| Partição | A | C.3 inicial | C.3 usado para D.1 | D.1 Luna R1 | D.1 GPT-5.4 mini |
|---|---:|---:|---:|---:|---:|
| Spider | 78,72% | 77,27% | 77,66% | 77,95% | 76,11% |
| BIRD | 44,00% | 43,80% | 46,20% | 47,80% | 37,80% |
| MIMIC-IV | 46,94% | 70,57% | 71,75% | 77,55% | 55,85% |
| eICU | 46,01% | 58,89% | 58,89% | 58,89% | 47,26% |
| MIMIC-III | 47,08% | 61,60% | 61,60% | 61,60% | 52,67% |

Todas as colunas anteriores à última usam GPT-6 Luna. Para medir o efeito das instruções, compare A e C.3 inicial. Para isolar a correção local, compare “C.3 usado para D.1” com “D.1 Luna R1”. Houve uma nova geração de C.3 nos três primeiros conjuntos. Nos dois externos reaproveitamos o SQL inicial. O Mini repetiu o contraste de validação uma vez, sem repetir toda a ablação.

- **Transferência das instruções.** De A a C.3, os ganhos foram +12,87 pontos em eICU e +14,52 em MIMIC-III. No recorte de perguntas sem molde compartilhado com MIMIC-IV, os ganhos caíram para +4,42 e +6,57. Uma parte do desempenho pode depender da familiaridade com a estrutura da pergunta.
- **Validação local.** Em MIMIC-IV, Luna passou de 668 a 722 acertos na primeira rodada. Ganhou 55 e perdeu um, saldo de 54 sobre 931 (+5,80 pontos). O Mini ganhou 27 e perdeu três, saldo de 24 (+2,58 pontos). Nos dois esquemas externos, o avaliador já transformava `'Aspirin'` e `'aspirin'` na mesma grafia. O ganho medido foi zero. Preservar a caixa nas previsões elegíveis mudou o contraste médio de Luna para +3,05 e +6,07 pontos em eICU e MIMIC-III. Essa análise de sensibilidade muda a avaliação.
- **Custo.** Nos cinco conjuntos, a geração de Luna R1 foi estimada em US$ 2,85 e a do Mini em US$ 6,07 pelas tarifas históricas. Essa comparação cobre os lotes avaliados, sem somar o desenvolvimento. Os dois modelos são do mesmo provedor.

Fontes para conferir a tabela e os contrastes — [desenvolvimento](../experiments/2026-12-19-d1/metrics.csv), [transferência](../experiments/2026-12-19-transfer/metrics.csv), [validação nos dois modelos](../experiments/2026-12-20-mini/metrics.csv), [ganhos e perdas](../experiments/2026-12-20-mini/paired.csv) e [uso](../experiments/2026-12-20-mini/usage.csv).

## 6. RQ3. O que a média esconde?

Essa parte é o centro da apresentação. Separe três perguntas experimentais.

| O que variamos? | O que ficou fixo? | O que descobrimos? |
|---|---|---|
| Geramos novamente com Luna, três rodadas no total | Dados, perguntas, modelo e configuração | 467 das 3.333 respondíveis clínicas alternaram entre acerto e erro. A dispersão da EX por esquema foi de apenas 0,39 a 0,68 ponto percentual de desvio padrão. |
| Mudamos o tratamento de maiúsculas no avaliador | Previsões externas e referências originais | A avaliação pode ocultar a diferença que a correção local pretendia medir. |
| Alteramos os registros em cópias SQLite | SQL da primeira rodada, SQL de referência e relógio | Duas consultas inicialmente concordantes podem reagir de maneiras diferentes. |

### Como chegamos aos 102 casos da Figura 1?

1. Luna D.1 acertou **2.169** das 3.333 respondíveis clínicas na primeira rodada. Descartamos 22 acertos que dependiam da normalização. Restaram **2.147** pares também iguais na comparação integral de linhas, incluindo repetições.
2. Criamos oito cópias de cada banco clínico. Deslocamos datas em 1, 30 ou 365 dias, mudamos a caixa de rótulos, anulamos medições, criamos empates de horário, duplicamos observações ou copiamos observações para a internação seguinte. Aplicamos uma intervenção por cópia. Cada par rodou nas oito cópias do seu próprio banco. Isso produziu **17.176 comparações** sem novas gerações.
3. Contamos cada pergunta uma vez se as consultas divergiram pelos dois critérios, com confirmação em nova execução. Foram 703 pares. Sem a intervenção de maiúsculas, restaram 287. Descontando também diferenças limitadas a vazio versus nulo ou valores escalares com distância de até 0,000001, restaram **126**.
4. Cruzamos esse resultado com as três rodadas no banco original. Dos 2.147 pares, **1.899** tiveram acerto nas três. Os outros **248** falharam em pelo menos uma rodada posterior. Somente o par da primeira rodada foi submetido às intervenções.

| Grupo de perguntas | Pares | Divergências no filtro mais restritivo | Frequência |
|---|---:|---:|---:|
| Acertou nas três rodadas | 1.899 | 102 | 5,37% |
| Acertou na primeira e falhou depois | 248 | 24 | 9,68% |
| Total | 2.147 | 126 | 5,87% |

**Pergunta para a plateia.** Se você só pudesse revisar uma pergunta, em qual grupo procuraria divergências? O segundo apresentou maior frequência. Mas auditar apenas esse grupo cobriria 24 de 126 casos. O primeiro é muito maior. Foi nele que encontramos **102 de 126 divergências (80,95%)**. Os 80,95% medem a parcela das divergências que passaria despercebida. A frequência entre os acertos repetidos foi 5,37%.

O cruzamento e os filtros são exploratórios. O intervalo de 95% para 80,95% foi de 73,20% a 88,04%, por reamostragem de famílias de perguntas dentro de cada esquema. Isso ajuda a considerar que perguntas geradas pelo mesmo molde podem ser parecidas. As [contagens](../experiments/2026-12-20-rq3/counts.csv) e os [intervalos](../experiments/2026-12-20-rq3/intervals.csv) são reproduzíveis a partir dos resultados salvos.

**Limite da conclusão.** Uma divergência localiza um caso a investigar. Pode haver erro na previsão, na referência ou uma situação artificial criada pela intervenção. O teste não diz sozinho qual SQL é adequado clinicamente. A [revisão técnica](revisao-semantica.md) também encontrou 32 falsos negativos e oito falsos positivos frente às referências booleanas entre 390 previsões binárias. A revisão clínica independente ficou para trabalho futuro.

## 7. Como apresentar em 12 minutos

| Tempo | Mostrar | Mensagem para falar |
|---|---|---|
| 0–2 min | Exemplo das duas temperaturas | “Se os dois SQLs acertaram, o que ainda precisamos testar?” |
| 2–4 min | Tabela 1 do artigo | “Usamos 31 bancos dos conjuntos gerais e três esquemas clínicos. Cada pergunta já indicava o banco.” |
| 4–6 min | Tabela 2 e exemplo do medicamento | “O esquema indica onde procurar. Os valores ajudam a escrever o filtro. D.1 verifica a grafia sem chamar o modelo de novo.” |
| 6–8 min | Tabelas 5 e 6 | “O ganho das instruções se transferiu parcialmente. O ganho da correção dependeu das regras do avaliador.” |
| 8–11 min | Figuras 2 e 1, nessa ordem | “A média ficou estável, mas as perguntas mudaram. Mesmo entre os acertos repetidos encontramos divergências.” |
| 11–12 min | Retomar a temperatura | “Eu incluiria acertos estáveis e instáveis na auditoria. Ainda precisamos identificar qual interpretação faz sentido em cada caso.” |

### Perguntas para ensaiar sem consultar as tabelas

1. Por que 34 bancos não significam 34 hospitais? Por que 6.275 perguntas não são o denominador da EX clínica?
2. Qual é a diferença entre sugerir um valor antes da geração e validar o SQL depois? Quando D.1 preserva uma grafia?
3. Por que calcular 77,55 menos 70,57 atribuiria um ganho incorreto a D.1?
4. Como um grupo com menor frequência pode conter a maioria das divergências?
5. Por que não chamamos as 102 divergências de erros médicos comprovados?

**Gabarito curto.** 1. Há bancos de muitos domínios e somente 3.333 perguntas clínicas respondíveis. 2. B sugere candidatos, D.1 verifica uma igualdade já escrita e evita escolher quando há ambiguidade. 3. O ponto de partida pareado é 71,75%, da mesma geração. 4. O grupo com acertos repetidos tem 1.899 perguntas contra 248. 5. O teste evidencia SQLs com comportamentos diferentes em dados modificados. Estabelecer a interpretação correta requer evidência adicional.

### Como conferir o que foi medido

Na raiz do repositório, execute estes comandos com Python 3.12 ou posterior. Eles usam resultados derivados, sem bancos clínicos, chamadas pagas ou chave de API.

```bash
python3 -m research.mini_tables
python3 -m research.variability_tables
python3 -m research.robust_tables
python3 -m research.rq3_tables
```

Para observar o fluxo D.1 em SQLite sintético com cliente simulado e dependências instaladas, execute `python -m pytest -q tests/test_d1.py::test_same_call_with_local_value_validation`. Reconstruir tabelas, reexecutar SQL e pedir novas gerações são níveis de reprodução distintos. O [guia de experimentos](guia-experimentos-cbms.md) detalha os protocolos.

## 8. Inventário dos 34 bancos

Use esta lista para responder perguntas sobre a composição dos conjuntos. Cada linha indica um arquivo SQLite. A descrição resume o domínio pelas tabelas locais. A escolha dos bancos segue as partições publicadas. Não selecionamos individualmente os que favoreceram o agente. As quantidades de perguntas dos conjuntos gerais estão em [resultados por banco](../experiments/2026-12-19/by_database.csv).

### Spider 1.0 · 20 bancos e 1.034 perguntas

| Banco | Tabelas | Perguntas | O que relaciona |
|---|---:|---:|---|
| `battle_death` | 3 | 16 | Batalhas, navios e mortes |
| `car_1` | 6 | 92 | Fabricantes, modelos e características dos veículos |
| `concert_singer` | 4 | 45 | Cantores, shows e estádios |
| `course_teach` | 3 | 30 | Professores, cursos e distribuição das aulas |
| `cre_Doc_Template_Mgt` | 4 | 84 | Modelos, documentos e parágrafos |
| `dog_kennels` | 8 | 82 | Cães, raças, tratamentos e cobranças |
| `employee_hire_evaluation` | 4 | 38 | Funcionários, lojas, contratações e avaliações |
| `flight_2` | 3 | 80 | Companhias aéreas, aeroportos e voos |
| `museum_visit` | 3 | 18 | Museus, visitantes e visitas |
| `network_1` | 3 | 56 | Alunos, amizades e relações de interesse |
| `orchestra` | 4 | 40 | Regentes, orquestras e apresentações |
| `pets_1` | 3 | 42 | Estudantes e animais de estimação |
| `poker_player` | 2 | 40 | Pessoas e desempenho no pôquer |
| `real_estate_properties` | 5 | 4 | Imóveis, tipos e características |
| `singer` | 2 | 30 | Cantores e canções |
| `student_transcripts_tracking` | 11 | 78 | Alunos, programas, disciplinas e históricos |
| `tvshow` | 3 | 62 | Canais, séries e desenhos animados |
| `voter_1` | 3 | 15 | Participantes, votos e regiões |
| `world_1` | 3 | 120 | Cidades, países e idiomas |
| `wta_1` | 3 | 62 | Tenistas, partidas e rankings |

### BIRD Mini-Dev · 11 bancos e 500 perguntas

| Banco | Tabelas | Perguntas | O que relaciona |
|---|---:|---:|---|
| `california_schools` | 3 | 49 | Escolas, programas de alimentação e notas do SAT |
| `card_games` | 6 | 69 | Cartas, coleções, traduções e formatos permitidos |
| `codebase_community` | 8 | 31 | Publicações, comentários, usuários e distintivos |
| `debit_card_specializing` | 5 | 14 | Clientes, postos, produtos e transações |
| `european_football_2` | 7 | 31 | Jogadores, times, ligas e jogos |
| `financial` | 8 | 46 | Contas, clientes, empréstimos e transações |
| `formula_1` | 13 | 55 | Pilotos, circuitos, construtores e resultados |
| `student_club` | 8 | 37 | Estudantes, eventos, presença e orçamento |
| `superhero` | 10 | 50 | Heróis, atributos e poderes |
| `thrombosis_prediction` | 3 | 86 | Pacientes, exames e medições laboratoriais |
| `toxicology` | 4 | 32 | Moléculas, átomos e ligações |

### EHRSQL · 3 bancos e 4.741 perguntas

| Banco | Tabelas | Perguntas | Exemplo de estrutura no arquivo adaptado |
|---|---:|---:|---|
| `mimic_iv` | 17 | 1.163 | `admissions`, `labevents`, `inputevents` |
| `eicu` | 10 | 1.792 | `patient`, `lab`, `medication` |
| `mimic_iii` | 17 | 1.786 | `ADMISSIONS`, `LABEVENTS`, `INPUTEVENTS_CV` |

**Exercício final.** Escolha dois bancos clínicos e desenhe no quadro como responderia a uma pergunta sobre a última medição. Qual coluna guarda o horário? Como se identifica a internação? O que fazer se houver empate ou valor ausente? Quando as regras não estão representadas no esquema, é preciso explicitar a definição da pergunta antes de julgar as consultas.
