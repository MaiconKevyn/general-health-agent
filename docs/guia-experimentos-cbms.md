# CBMS 2027 · Autonomia e transferência entre bancos de saúde

[Plano de experimentos](plano-cientifico-paper-2.md#plano-de-experimentos-para-o-cbms-2027) · [Artigo principal](../paper/generalization/main.tex) · [Fontes e compilação](../paper/generalization/README.md) · [Fluxo do projeto e Solaris](../AGENTS.md)

## Prioridade científica

A pergunta é quanto o agente consegue descobrir ao conectar um banco autorizado sem regras locais. Registrar separadamente a evidência disponível no rascunho, a origem das alternativas, a fonte citada para cada mudança e a decisão do validador. Uma relação observada pode sugerir outro campo. H.14 exige apoio na pergunta ou em uma definição autorizada para trocá-lo. A [ablação v2](../experiments/ablation/v2/README.md) preserva as 39 condições históricas e acrescenta dois controles sem documentação e um sem indução. Dos 42 braços, 16 compõem o grupo principal. Os [contrastes](../experiments/ablation/v2/contrasts.csv) definem a direção das diferenças e em quais conjuntos se aplicam.

1. **RQ3 · Origem do conhecimento.** Em SIHRD9, Spider e BIRD, comparar H.14 sem documentação com H.14 sem indução. Medir também cada remoção contra a cadeia completa. Aplicar a restrição desde a construção do catálogo até a revisão.
2. **RQ5 · Transferência.** Comparar a cadeia sem documentação com D.1 em cada conjunto. Nos três EHR a versão completa já satisfaz essa restrição. Apresentar a média dos quatro conjuntos de saúde e a sensibilidade sem SIHRD9. Reservar um banco inédito para avaliar o primeiro contato.
3. **RQ1, RQ2 e RQ4 · Mecanismos.** Usar as comparações de esquema, valores, relações e revisão para explicar ganhos, perdas, recusas e custos. Distinguir a revisão de um rascunho compartilhado de uma nova geração.

A [verificação local H.20](../experiments/ablation/h20/README.md) usa o mesmo braço sem documentação como entrada. Confira os derivados com `python3 -S -m research.h20_tables`. Ela permanece fora das 42 condições congeladas. Registre toda proposta, critério e decisão no [diário do Paper 2](plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2).

A [auditoria da H.20](../experiments/ablation/h20-audit/README.md) verifica o alcance das opções individuais em erros e acertos. Rode `python3 -S -m research.h20_audit` para conferir os derivados. A seleção retrospectiva por gabarito é exclusiva do diagnóstico. A [H.21](../experiments/ablation/h21/README.md) seleciona entre as saídas históricas da H.14 sem documentação e da D.1. As duas etapas privadas separam a comparação local da chamada do revisor. O verificador público `python3 -S -m research.h21_tables` reconstrói os resultados pareados sem consultas ou inferência. Esta extensão continua fora da matriz.

A seleção prioritária combina RQ3 e RQ5 em nove condições com suas dependências. O comando abaixo apenas lê o desenho. As 50.593 previsões planejadas são por repetição e modelo. Antes de qualquer coleta, registrar commit, autorizações, auditoria das referências, custo máximo e escopo. Manter em pastas separadas a simulação, o piloto histórico e cada repetição real.

```bash
python -m research.paper2 plan --variants c3 d1 h7 h8 h10 h10_nodoc h14 h14_nodoc h14_noind
```

A [revisão dirigida](revisao-literatura-paper-2.md) compara as séries históricas e documenta as diferenças de partição, modelo, treinamento, pistas e avaliador. Identificar o denominador de cada métrica. Em MIMIC-III, por exemplo, EX exclui as irrespondíveis e a acurácia global inclui as recusas corretas. Separar esses resultados das 600 perguntas de desenvolvimento e da P9.1. A coleta integral varia as fontes e mantém fixa a regra de autorização da H.14.

Para acompanhar a [coleta P9.1](../experiments/ablation/v2/luna-full/README.md), use `python3 -S -m research.priority9_status runs/luna-priority9-20261222/real`. O comando lê contadores do diário privado sem abrir o provedor. Uma pergunta só entra como completa quando todas as condições aplicáveis tiverem previsões. A pontuação começa depois do fechamento da geração. Na [retomada da P9.1](../experiments/ablation/v2/luna-full/README.md#retomada-após-timeout), o monitor distingue pedidos em aberto, tentativas históricas sem confirmação e custo das respostas disponíveis. Após a [segunda retomada](../experiments/ablation/v2/luna-full/README.md#segunda-retomada), `remaining_timeout_retries` informa quantos reenvios ainda estão disponíveis para o lote e `reserved_usd` informa a reserva acumulada dentro do orçamento. Separe as pausas do tempo ativo ao estimar o prazo.

## Reprodução dos controles de fonte

A [medição de desenvolvimento](../experiments/ablation/v2/luna-sample/README.md) compara os três controles com D.1, H.10 e H.14 na ordem dos pares originais. Use `python3 -S -m research.source_control_tables` para reconstruir as tabelas sem API ou banco. A [planilha de contrastes](../experiments/ablation/v2/luna-sample/contrasts.csv) usa a nova condição menos o comparador. A [tabela por pergunta científica](../experiments/ablation/v2/luna-sample/questions.csv) segue a direção de cada hipótese da v2.

Para medir o efeito de retirar a documentação, filtre por SIHRD9, Spider ou BIRD. Para transferência, use as seis partições e dê peso igual a cada conjunto no resumo de saúde. Nos três EHR os resultados sem documentação de H.10 e H.14 vêm do estudo anterior. Não os trate como novas gerações. A coleta integral, a revisão independente e o teste com banco inédito continuam separados desta medição.

## Protocolos históricos e reprodução

O [guia das versões anteriores](reproducao-historica.md) reúne os comandos originais, as explicações das variantes e os resultados de avaliação usados pelo primeiro artigo.

[Comece pelo guia do laboratório](guia-laboratorio.md) · [Estudo de D.1](../experiments/2026-12-19-d1/README.md) · [Resultados D.1](resultado-baseline-d1.md) · [Critérios de parada](decisao-cbms.md) · [Estudo de C.3](../experiments/2026-12-19-c3/README.md) · [Sete variantes](resultado-baseline-c3.md) · [Estudo de C.2](../experiments/2026-12-19-c2/README.md) · [Seis variantes](resultado-baseline-c2.md) · [Estudo de C.1](../experiments/2026-12-19-c1/README.md) · [Cinco variantes](resultado-baseline-c1.md) · [Reprodução da ablação](../experiments/2026-12-19-b1/README.md) · [Comparação das quatro variantes](resultado-baseline-b1.md) · [Plano inicial](arquitetura-e-benchmarks.md) · [Resultados A](resultado-baseline.md) · [B](resultado-baseline-b.md) · [B.2](resultado-baseline-b2.md)

As seções seguintes conservam os estudos com suas versões e numeração de origem. Use a v2 e o plano acima para preparar o próximo estudo. O piloto R1 e a execução paralela P1 têm contratos próprios.

## Ablação integral com o executor R1

O [guia do executor R1](../experiments/ablation/runner-r1.md) descreve a verificação dos 35 bancos, a simulação local, o limite de chamadas, a retomada e a importação de respostas de outro lote compatível. Use `check --scope full` para conferir a população e `generate --scope per-db` em simulação antes de qualquer coleta. O diário e os resumos permanecem privados. Registre os derivados permitidos em estudo próprio após a coleta.

O [piloto operacional do Luna](../experiments/ablation/luna-pilot-r1/README.md) usa uma pergunta por banco para estimar recursos. Na [coleta paralela P1](../experiments/ablation/runner-r1.md#coleta-paralela-p1), mantenha o núcleo R1 e registre o total de trabalhadores, os reaproveitamentos e os limites. Evite escolher variantes pela acurácia desse piloto.

Consulte o [catálogo v1](../experiments/ablation/README.md) antes de escolher um controle. Ele fixa 39 definições com código e hipóteses. A [matriz](../experiments/ablation/v1/matrix.csv) separa as 234 combinações por conjunto, incluindo as que precisam de adaptações, documentação externa ou tratamento como repetição. Os resultados históricos permanecem vinculados aos protocolos de origem. A matriz inclui os cinco conjuntos SQLite e o SIHRD9 em DuckDB.

1. Verifique a versão, as referências e a ordem dos casos com os [comandos de auditoria](../experiments/ablation/README.md#verificação). Preserve os 100 itens de desenvolvimento por conjunto como estrato identificável e registre o complemento separadamente.
2. Fixe o executor e as escolhas do [plano de análise](../experiments/ablation/v1/protocol.md) antes de coletar. Ao mudar uma intervenção, crie outra versão e guarde a anterior. Identifique as revisões que partem da mesma geração, sem cobrar ou contar o rascunho duas vezes.
3. Registre para cada lote a versão e seu hash, o modelo, o conjunto, a repetição, a entrada reutilizada, o avaliador, a cobertura, o custo e o caminho privado. Teste a retomada com cliente simulado. Publique apenas derivados permitidos e registre cada estudo conforme o fluxo abaixo.

## Registro de experimentos

O [relatório geral](../experiments/README.md) abre com a comparação por conjunto nas seis amostras. O [registro](../experiments/registro.csv) tem uma entrada por estudo. Uma pasta pode reunir várias variantes ou reaproveitar previsões anteriores. O [CSV de resultados](../experiments/resultados.csv) separa estudo, etapa, modelo, variante, conjunto, modo do avaliador e repetição. EX é recalculada em porcentagem pelos acertos e respondíveis de cada linha. CM mantém a precisão publicada. O arquivo inclui resultados principais e sensibilidades registradas por modo. Para dificuldade, subgrupos, custo e latência, abra as tabelas originais pelo índice.

### O que fica salvo

- **Git** guarda as fontes, protocolos, resultados derivados e evidências de cada estudo. O campo `commit_resultado` identifica a revisão do primeiro arquivo listado em `arquivos`. Não representa necessariamente o código anterior à coleta. Consulte o protocolo ou recibo para essa revisão.
- **Máquina de coleta** guarda bancos, respostas, SQL, pontuações e relatórios detalhados. Os caminhos de `pastas_locais` são relativos a `runs/`. Na série H, procure `<conjunto>/jobs.json`, a resposta por posição e o diretório `scores/`. A posição privada começa em zero e o par público em um. H.3 usa `h3-paired.csv` para o resultado final. Os outros estudos H usam `paired.csv`. Estudos com revisão também dependem dos rascunhos indicados no protocolo.
- **Exemplo de consulta** — para H.19, abra o [relatório](../experiments/2026-12-21-h19/README.md), filtre `arm=h19` nas [métricas](../experiments/2026-12-21-h19/metrics.csv) e use `dataset` e `pair` nos [pares](../experiments/2026-12-21-h19/paired.csv). Na máquina original, abra `runs/h19-luna-20261221/relatorio.html`. O HTML e as previsões permanecem privados.

### Conferência e atualização

1. Registre o protocolo antes da coleta e use um diretório privado novo. Ao retomar, conserve a pasta e os parâmetros da mesma rodada. Exporte somente derivados sem conteúdo clínico. Registre no estudo as tentativas parciais, repetições e etapas que reutilizaram respostas.
2. Inclua a pasta em `experiments/registro.csv`. Separe variantes, pastas e nomes de arquivo por espaço. Use a primeira coluna para o nome exato do diretório. Quando houver uma pasta por variante, mantenha a mesma ordem. Para um novo resultado publicado junto do índice, deixe o commit vazio até existir uma revisão que contenha o arquivo. Para recuperar o SHA depois, use `git log -1 --format=%H -- experiments/PASTA/metrics.csv`, adaptando o caminho ao arquivo principal.
3. Para uma nova matriz cumulativa, atualize o verificador importado como `latest` em [research/tracking.py](../research/tracking.py), os destaques do relatório e a descrição no README. Para um novo formato de arquivos, registre como conferir os artefatos em [research/tracking_local.py](../research/tracking_local.py). Não copie respostas para o índice.
4. Execute os comandos abaixo. Revise o diff do índice, do CSV e da documentação. Preserve os estudos anteriores e publique apenas os arquivos autorizados.

```bash
python3 -S -m research.tracking --write
python3 -S -m research.tracking
python -m pytest -q tests/test_tracking.py
```

Na máquina da coleta, `python3 -S -m research.tracking --local` cria `runs/indice-experimentos.md`. A verificação adicional confere os pares e os hashes dos arquivos listados nos manifestos da série H. Nos estudos anteriores confere contagens, arquivos de referência ou cópias de métricas conforme o formato disponível. Não reexecuta consultas, não valida todos os bancos e não cria backup. Uma cópia pública do repositório pode passar pela verificação do índice sem ter acesso aos arquivos locais.

## Perguntas da FAMOUS 2027

Esta numeração é histórica. As três perguntas abaixo organizam os estudos de confiabilidade. Na v2, RQ3 trata da origem das descrições. Os protocolos individuais registram quais contrastes e expectativas antecederam cada coleta.

| Pergunta | Comparação | Limite da conclusão |
|---|---|---|
| RQ1. O que muda ao recuperar valores, orientar a resposta e exigir um plano? | Tabelas 1 e 3. A e B isolam a inclusão dos valores. B.1 e B.2 comparam duas formas de responder. B.1, C.1, C.2 e C.3 formam o fatorial de projeção e ranking. | Exigir o plano também muda o formato de saída. Cada prompt usa uma geração distinta. Apenas o subconjunto de projeção e ranking é fatorial. |
| RQ2. Quais ganhos se repetem em outros esquemas e com outro modelo? | Tabela 3 e Figura 3. A e C.3 no eICU e MIMIC-III, com recorte por sobreposição de templates. C.3 e D.1 compartilham a resposta em cada rodada. | O Mini repete a validação e o controle simples. Uma rodada permite examinar intervenções, sem medir a estabilidade do Mini. |
| RQ3. Que falhas a EX pode ocultar? | Tabela 2 e Figuras 1–3. Repetir a geração com o banco fixo, trocar a normalização com as previsões fixas e intervir nos dados com as consultas fixas. | A preservação de caixa é uma sensibilidade. A Figura 1 usa R1 e a extensão testa as três rodadas. Uma divergência não identifica qual SQL atende à intenção clínica. |

Para avaliar o planejamento explícito, compare B.2 com B.1 nas [métricas de desenvolvimento](../experiments/2026-12-19-d1/metrics.csv) e de [transferência](../experiments/2026-12-19-transfer/metrics.csv). Em MIMIC-IV, eICU e MIMIC-III, as diferenças em `correct_abstention` somam +82 entre 1.408 irrespondíveis. Em `missed`, somam +74 entre 3.333 respondíveis. São diferenças de contagem com denominadores distintos. A troca também modifica o contrato de saída e a validação. O [teste do contraste](../tests/test_paper_project.py) protege a comparação ao atualizar o texto.

## Transferência em português com SIHRD9

O [estudo SIHRD9 v3.2](../experiments/2026-12-20-sihrd9/README.md) avaliou uma geração por pergunta com o GPT-6 Luna e outras condições de execução. O esquema autorizado contém 22 tabelas em DuckDB. A recuperação consulta apenas 17 catálogos. A avaliação inicial aceitou 246/400 resultados e a sensibilidade com séries locais aceitou 252/400. O especialista obteve 390/400 na primeira rodada histórica. Com o mesmo número de colunas do gabarito e as normalizações do avaliador, as contagens foram 250/400 e 291/400, respectivamente, na comparação com séries. O critério de projeção afeta a diferença entre os sistemas.

O conjunto contém apenas perguntas respondíveis de desenvolvimento. O estudo de estabilidade com 6.275 perguntas em SQLite usa outro protocolo. Na v2, as 400 perguntas em português integram a população e devem aparecer separadamente.

### Descoberta de evidências em tempo de execução

O [estudo E.1–E.5](../experiments/2026-12-20-discovery/README.md) acrescentou perfil das colunas, relações candidatas, busca de valores, informação temporal ou a união dos quatro blocos. Cada variante recebeu as mesmas 400 perguntas e uma geração nova do GPT-6 Luna por pergunta. O adaptador autoriza tabelas e catálogos. A descoberta usa tipos, nomes, chaves e distribuições observadas, sem exemplos do especialista, regras por campo, respostas de referência ou metadados da avaliação.

E.1 atingiu 267/400 resultados aceitos e 263 exatos. D.1 histórico com séries atingiu 252 e 250. Os 32 ganhos e 17 regressões de E.1 produziram p = 0,222 com ajuste de Holm para os cinco contrastes. E.5 teve o maior CM (43,10%) e 255 aceites. Os resultados justificam replicar E.1 em novos esquemas antes de qualquer troca do controle congelado. A montagem dos contextos em 31 outros bancos foi verificada sem medir EX. Execute `python3 -m research.discovery_tables` para reconstruir os contrastes do SIHRD9.

### Estatísticas condicionais, ambiguidade e plano de saída

O [protocolo de F.1–F.3](../experiments/2026-12-20-inference/README.md) avaliou 1.200 novas gerações do GPT-6 Luna, com os mesmos dados de desenvolvimento e controles históricos. A partir de E.1 foram testados perfis entre colunas (257/400), comparação de interpretações (254/400) e plano estruturado (268/400). O gerador não recebeu exemplos nem definições específicas do SIHRD9. Em F.2 uma pergunta de esclarecimento não provoca uma segunda chamada. F.3 altera tanto instruções quanto formato.

F.3 ganhou 30 e perdeu 14 frente a D.1. Frente a E.1 ganhou 22 e perdeu 21. Com a mesma aridade da referência, E.1 liderou com 263 acertos contra 251 de F.3. Os seis contrastes de aceitação ficaram acima de 5% após Holm. A união dos acertos de F.1–F.3 cobriu 13 das 98 falhas comuns anteriores. Esse recorte selecionado por falha não mede transferência nem substitui a análise nas 400 perguntas. Verifique com `python3 -m research.inference_tables`. Os resultados seguem fora do protocolo congelado de estabilidade em SQLite.

### Evidências para o plano de F.3

O [estudo de F.4–F.6](../experiments/2026-12-21-semantics/README.md) separou os efeitos de três fontes de contexto no SIHRD9, com 400 perguntas por variante e uma geração GPT-6 Luna por pergunta. F.4 (junções) obteve 265 aceites, F.5 (representações numéricas e marcadores) 277 e F.6 (dicionário) 329. A verificação local `python3 -m research.semantics_tables` reconstrói os nove testes pareados contra D.1, E.1 e F.3. Após Holm, F.6 superou os três controles e F.5 superou D.1 a 5%. No modo exato, os totais foram 244, 261 e 303.

F.6 recuperou 41 das 85 falhas persistentes após F.1–F.3. Os três braços cobriram 50 delas em conjunto. A recuperação documental usa nomes e descrições existentes no esquema autorizado. O dicionário foi escrito para o sistema de origem e sua independência do desenvolvimento do benchmark é incerta. O resultado mede o uso de documentação externa. A implementação foi exercitada em outros esquemas, mas a acurácia de transferência ainda precisa ser medida. O manuscrito congelado trata da estabilidade em SQLite e permanece separado desta avaliação em DuckDB.

## Piloto com Qwen2.5-Coder 14B no Mac

O [piloto do Ollama](../experiments/2026-12-20-qwen14/README.md) usa 20 perguntas de desenvolvimento do SIHRD9, cinco por nível. Compara a adaptação do zero-shot de Fonseca et al., um controle de formato JSON e as variantes A, C.3 e D.1 do agente. O formato JSON foi acrescentado como controle local. A validação D.1 reutiliza a resposta de C.3. O histórico SQLite e os pesos do modelo do estudo principal permanecem intactos.

Cada pergunta vale cinco pontos percentuais no total e vinte pontos dentro de seu nível. Reportar ganhos e perdas por pergunta, distinguir a aceitação da igualdade de projeção e manter o protocolo local separado das tabelas do CBMS. A quantização e o banco diferem dos originais da UFMG. `python3 -m research.qwen_tables` reconstrói as tabelas do piloto sem reexecutar os SQLs.

## Comparação completa com Qwen2.5-Coder 14B

A [rodada no SIHRD9](../experiments/2026-12-20-qwen400/README.md) gerou novamente as 20 perguntas do piloto dentro das 400. Use somente a rodada completa para os totais. Foram duas chamadas por pergunta, uma para o zero-shot adaptado da UFMG e uma para C.3. D.1 reutilizou C.3 sem alterar SQL. A verificação `python3 -m research.qwen400_tables` reconstrói o pareamento e as métricas.

O agente teve seis aceites a mais em 400, com 28 ganhos e 22 perdas. A diferença caiu a dois no modo exato. O zero-shot teve CM maior e seis execuções a mais. Reportar os dois critérios de aceitação, as falhas e a incerteza. Este estudo exploratório de desenvolvimento usa DuckDB, outro modelo e outro avaliador. Mantê-lo separado do artigo sobre SQLite.

## Amostras de desenvolvimento para modelos abertos

A [seleção fixa](../experiments/2026-12-21-samples/README.md) contém 100 casos por conjunto, totalizando 600 dos 6.675 disponíveis quando se inclui o SIHRD9. Em SIHRD9, 50 perguntas vêm do prefixo da coleta inicial e outras 50 foram sorteadas até atingir 25 por nível. Os [contrastes E e F](../experiments/2026-12-21-qwen-ef/README.md) usam as mesmas posições para Qwen e Luna. Spider usa cotas iguais nos quatro níveis, BIRD preserva suas três proporções e EHRSQL separa EX de recusas. A auditoria não chama o modelo.

Fixar as variantes antes de medir o conjunto completo. Relatar amostra, complemento e total separadamente, com os denominadores de cada métrica. As amostras de eICU e MIMIC-III passam a integrar o desenvolvimento das novas variantes. O estudo de transferência anterior permanece congelado e o artigo em SQLite mantém as partições originais.

Na [matriz de 100 perguntas do SIHRD9](../experiments/2026-12-21-qwen-ef/matrix.csv), E.4 ganhou cinco e perdeu cinco frente a D.1 no Qwen (35 acertos em ambos). F.5 perdeu 13 pontos, único contraste com p ajustado abaixo de 0,05 após Holm (0,0487). Frente a F.3, F.6 recuperou sete acertos e perdeu dois no Qwen, contra 21 ganhos e uma perda no Luna. Essa diferença descritiva recomenda testar o mesmo contexto em cada modelo antes de escolher variantes. A [análise completa](../experiments/2026-12-21-qwen-ef/README.md) inclui CM, modo exato, custo local e limites. Use `python3 -m research.qwen_ef_tables` para conferir os derivados.

A [matriz das primeiras 50 perguntas](../experiments/2026-12-21-qwen-ef-50/README.md) usa 13 fáceis, 13 médias, 12 difíceis e 12 muito difíceis. Ao acrescentar documentação ao plano de F.3, F.6 ganhou quatro perguntas e perdeu duas no Qwen. No Luna foram 14 ganhos e nenhuma perda. Nenhum contraste planejado do Qwen atingiu 5% após Holm. Os casos são parte da amostra de 100. Não somar os denominadores nem tratar os resultados como replicações independentes.

A [matriz de modelos abertos](../experiments/2026-12-21-hf-samples/README.md) inclui os seis conjuntos e reserva F.6 para o SIHRD9. A janela passa para 12.288 em BF16 para preservar perguntas e evidências. Registre o tamanho da janela e a revisão do modelo. A velocidade do piloto sintético e a auditoria das entradas não medem EX ou CM. O estudo anterior com Ollama e o manuscrito congelado permanecem separados.

## G.1 com validação antes da execução

A [avaliação de G.1](../experiments/2026-12-20-g1/README.md) compara D.1 e autocorreção na mesma geração inicial. No SIHRD9, o Qwen2.5-Coder 14B acertou 151/400 antes e 157/400 depois, com seis ganhos e nenhuma perda. Houve 84 revisões adicionais e 45 abstenções finais, todas contadas como erro. Separar aumento de execução (40) de novos acertos (6). O diagnóstico posterior sobre a escolha da data usa referências e fica fora da pontuação.

O protocolo de uma chamada do manuscrito permanece congelado. G.1 admite uma segunda chamada e usa DuckDB nesta avaliação. O módulo `research.g1_tables` confere os resultados sem acessar perguntas, banco ou modelo.

## H.1 com resolução temporal

O [estudo de H.1](../experiments/2026-12-21-h1/README.md) compara o planejamento temporal a um controle com as mesmas evidências. No SIHRD9 há documentação prévia e o controle é F.6. Na ausência de dicionário em Spider, BIRD, MIMIC-IV, eICU e MIMIC-III, o controle é F.3. A intervenção altera o prompt, o plano e a verificação local, mantendo uma geração por condição. Não há substituição determinística de datas. Leia EX e CM sobre as respondíveis e as recusas corretas em separado. As amostras servem ao desenvolvimento e ficam fora das análises congeladas da FAMOUS.

No SIHRD9, H.1 recuperou seis das 11 perguntas que motivaram a hipótese. Entre as demais 89, teve dois ganhos e seis perdas frente a F.6. Cinco regressões ocorreram em perguntas nas quais o plano de H.1 não indicou papel temporal. Esse recorte é posterior à geração. Para testar se restringir a intervenção reduz perdas, seria necessário decidir a rota antes da geração com critérios independentes do resultado. Confira os contrastes com `python3 -m research.h1_tables`.

## H.2 com ativação condicional antes da geração

A [H.2](../experiments/2026-12-21-h2/README.md) implementa essa decisão em português e inglês. Seleciona H.1 em presença de sinal temporal na pergunta e duas ou mais colunas candidatas numa tabela plausível. Sem ativação, usa o mesmo prompt do controle. Os 600 resultados H.2 vêm de novas respostas do Luna. A [simulação separada](../experiments/2026-12-21-h2/replay.csv) aplica as mesmas decisões a respostas históricas.

No SIHRD9, H.2 teve nove ganhos e duas perdas contra F.6. Os nove ganhos ocorreram entre as 37 ativações. A simulação e a coleta nova tiveram o mesmo EX de 87% nesse banco, com duas trocas em cada direção. Em MIMIC-IV, houve um ganho e sete perdas frente a F.3. Nenhum dos 12 contrastes principais atingiu 5% após Holm. A variação observada com prompts idênticos motiva repetir as gerações antes de atribuir diferenças ao seletor. O protocolo de desenvolvimento permanece separado do artigo congelado.

## H.3 e a cobertura das junções propostas

A [H.3](../experiments/2026-12-21-h3/README.md) mede a cobertura depois de gerar o SQL. Uma sonda agrupa as linhas pelas chaves de cada lado da junção e conta perdas e multiplicações. As sondagens são locais, limitadas e independentes por par de tabelas. Um filtro legítimo pode excluir chaves. Outros filtros ou junções podem mudar a população da consulta. Por isso a falta de correspondência é um alerta e precisa ser interpretada à luz da pergunta.

Para medir o efeito da revisão, compare H.3 com o próprio rascunho H.2r. O lote teve 293 acertos antes da revisão e 294 depois, em 514 respondíveis. As 158 chamadas extras custaram cerca de US$ 0,12 pelas tarifas históricas. As duas recuperações ajustaram projeção e formato de duração. Uma consulta correta virou abstenção. Nenhum dos seis contrastes pareados indicou ganho significativo após Holm. O teste não separa o conteúdo do alerta do efeito de uma segunda geração.

No SIHRD9, foram 86 acertos antes e depois das 19 revisões. A comparação com os 87 acertos da H.2 histórica inclui a variação da primeira geração. Em BIRD, H.2 histórica, H.2r e H.3 tiveram 50, 43 e 44 acertos. Registre as três medições ao explicar regressões. Mantenha a H.3 como ablação de desenvolvimento separada do manuscrito congelado.

## H.4–H.6 sobre a mesma base de D.1

O [estudo H.4–H.6](../experiments/2026-12-21-h456/README.md) compara três intervenções independentes com os resultados históricos de D.1. As três recuperam candidatos categóricos com a política de D.1. Nos cinco conjuntos SQLite, F.3 e H.1–H.3 usavam apenas o perfil. No SIHRD9, F.6 e H.1–H.3 também recebiam documentação. Essas mudanças simultâneas limitam a interpretação dos contrastes secundários.

H.4 repete a combinação de E.1 no SIHRD9. H.5 usa o seletor temporal de H.2 com o DDL e a pergunta, sem perfil nem dicionário. Compare separadamente ativações e rotas desligadas. H.6 verifica a quantidade de colunas declaradas contra o SELECT externo. A comparação posterior com a largura do gabarito é apenas diagnóstica e não influencia a resposta.

Os [18 testes principais](../experiments/2026-12-21-h456/contrasts.csv) usam McNemar exato bilateral e correção de Holm. Leia ganhos e perdas por conjunto e confira recusas nas irrespondíveis. A soma de acertos serve apenas para conferência, pois o SIHRD9 admite colunas adicionais e os demais avaliadores têm suas próprias normalizações. O estudo é de desenvolvimento e permanece separado do artigo congelado.

## H.7 e H.8 sobre D.1

O [experimento de dicionários](../experiments/2026-12-21-h78/README.md) mantém a geração e a validação de D.1. H.7 acrescenta metadados externos. Separe a documentação local do SIHRD9, as descrições do BIRD, os nomes normalizados do Spider e as repetições de D.1 nos três EHRSQL. H.8 acrescenta hipóteses produzidas pelo Luna apenas com o esquema e estatísticas agregadas. Conte a preparação uma vez por banco e registre a cobertura por pergunta.

A comparação pareada encontrou 22 ganhos e uma perda de H.7 frente a D.1 no SIHRD9. H.8 empatou com D.1 nas 514 respondíveis, com 23 ganhos e 23 perdas. Confira EX, modo exato, CM, recusas e custos com `python3 -S -m research.h78_tables`. O estudo usa amostras de desenvolvimento e o adaptador DuckDB do SIHRD9. Preserve os resultados do manuscrito congelado nas cinco partições SQLite.

## H.9 sobre D.1

O [teste de hipóteses por pergunta](../experiments/2026-12-21-h9/README.md) usou o Luna para escolher até quatro sondagens locais e, em outra chamada, gerar o SQL a partir do contexto de D.1 e de observações qualitativas. O controle é a D.1 histórica, com os mesmos avaliadores. A segunda chamada repete o pedido de D.1 nas 272 perguntas sem observação. Nas outras 328, os achados descrevem amostras e não certificam regras de negócio.

H.9 teve 20 ganhos e 16 perdas nas 514 respondíveis. Nas 86 irrespondíveis, as recusas corretas passaram de 67 para 65. Os contrastes por conjunto foram inconclusivos após Holm. Confira os 600 pares e o consumo por etapa com `python3 -S -m research.h9_tables`. Mantenha esta análise de duas chamadas separada das ablações de geração única do manuscrito congelado.

## H.10 sobre D.1

O [estudo do catálogo persistente](../experiments/2026-12-21-h10/README.md) reaproveita os perfis de E.1 e as hipóteses congeladas de H.8. Onde há documentação de H.7, ela tem precedência para o mesmo campo. Cada nova pergunta gerou uma chamada ao Luna. O protocolo não recebeu confirmações de usuários. Os 34 catálogos privados e a recuperação em 581 das 600 perguntas foram conferidos antes da coleta.

H.10 teve 42 ganhos e 23 perdas frente a D.1 e recusou corretamente 68/86. No SIHRD9, passou de 51 para 64 aceites (63 exatos), abaixo dos 72 da H.7. Só o contraste com D.1 nesse conjunto passou pelo ajuste de Holm. Nos três EHRSQL, sem documentação externa, H.10 acertou 148/214, frente a 142/214 de D.1. A comparação não isola a contribuição da persistência. São resultados de desenvolvimento, separados das cinco partições do manuscrito. Confira os pares, custos e contrastes com `python3 -S -m research.h10_tables`.

## H.11 sobre H.10

O [estudo de consistência semântica](../experiments/2026-12-21-h11/README.md) reaproveita os 518 SQLs e as 82 abstenções da H.10, com uma nova revisão do Luna por pergunta. A revisão vê o contexto e a resposta inicial antes da validação de grafia. O avaliador fica separado. A H.11 alterou 74 consultas e introduziu 12 abstenções. EX caiu de 346 para 337 acertos em 514 respondíveis. As recusas corretas subiram de 68 para 74 em 86 irrespondíveis. Nenhum dos seis contrastes primários com H.10 atingiu 5% após Holm.

No SIHRD9 houve sete ganhos e duas perdas. Nos três EHRSQL houve um ganho e 13 perdas. Uma inspeção posterior identificou dez perdas entre as 11 revisões que acrescentaram expressões ao SELECT externo. Esse achado orienta a próxima hipótese. A série continua separada da avaliação do manuscrito. Confira as tabelas públicas com `python3 -S -m research.h11_tables`.

## H.12 sobre H.10

O [estudo da revisão seletiva](../experiments/2026-12-21-h12/README.md) manteve os rascunhos da H.10. Um seletor local acionou 297 revisões por sinais temporais e 123 por filtros complexos. A validação estrutural compara os blocos SELECT após remover WHERE, HAVING e QUALIFY. Consultas simples, abstenções e SQL não analisável foram preservados.

A H.12 acertou 351/514, frente a 346 da H.10 e 337 da H.11. Todos os seis ganhos sobre H.10 dependeram da mesma definição documental no SIHRD9. Houve uma perda no BIRD. Nenhum contraste primário atingiu 5% após Holm. A análise posterior de H.11 orientou a H.12 nessas mesmas amostras de desenvolvimento. O ganho precisa de replicação em outros esquemas e permanece separado do manuscrito. Confira os 133 contrastes e as decisões com `python3 -S -m research.h12_tables`.

## H.13 sobre H.12

O [estudo de conflitos entre campos](../experiments/2026-12-21-h13/README.md) usa os mesmos rascunhos iniciais de H.12. O detector inspeciona predicados e busca alternativas no catálogo. O Luna escolhe entre manter o rascunho ou substituir um campo com citação e verificação local. A H.13 recebeu 109 revisões novas e aplicou oito trocas. H.12 e H.13 acertaram 351/514, com dois ganhos e duas perdas da H.13. O custo estimado da revisão caiu 78,9% e o das duas etapas juntas caiu 26,8%.

Os cinco ganhos sobre o rascunho H.10 vieram do SIHRD9. A H.13 não mudou nenhum SQL nos três EHRSQL. Não houve revisão no eICU. A igualdade agregada não prova equivalência nem ganho de transferência. Mantemos a rodada de desenvolvimento separada do artigo. Confira os 139 contrastes com `python3 -S -m research.h13_tables`.

## H.14 sobre H.13

O [estudo de relações entre colunas](../experiments/2026-12-21-h14/README.md) verificou os mesmos 600 rascunhos da H.10 e preservou as alternativas da H.13. O agente analisou 34 bancos antes da revisão, sem usar a pergunta na descoberta. O Luna recebeu 130 pedidos de revisão. Nas 21 ativações novas por ordem temporal, manteve 18 acertos e três erros nos esquemas EHRSQL.

A H.14 alcançou 353/514 contra 351/514 da H.13, sem perda em EX e com as mesmas 68 recusas corretas em 86 irrespondíveis. Os dois ganhos ocorreram em casos do SIHRD9 já selecionados pela H.13. As revisões custaram cerca de US$ 0,0492 contra US$ 0,0357. Nenhum contraste primário foi significativo após Holm. Esta avaliação de desenvolvimento com revisão adicional fica separada das ablações de chamada única do artigo. Confira os 145 contrastes com `python3 -S -m research.h14_tables`.

## H.15 sobre H.14

O [estudo de revisão estrutural](../experiments/2026-12-21-h15/README.md) testa uma edição adicional sobre o SQL da H.14, antes da validação de grafia. O gerador local ofereceu 1.857 alternativas de agregação, granularidade e junção em 453 perguntas. O Luna manteve todas as respostas. As seis comparações primárias terminaram sem pares discordantes em EX (353/514) e sem mudança de recusas (68/86). O custo acumulado estimado subiu 46,6%.

Confira os 151 contrastes com `python3 -S -m research.h15_tables`. A análise posterior executa localmente as alternativas disponíveis nos erros da H.14 usando as referências para verificar coincidências. Ela fica separada da medição do agente. Esta ablação de desenvolvimento envolve chamadas adicionais e bancos DuckDB e SQLite, fora do protocolo do manuscrito congelado.

## H.16 sobre H.14

O [estudo de granularidade e cardinalidade](../experiments/2026-12-21-h16/README.md) faz 600 novas gerações com plano antes do SQL e reaplica a revisão seletiva da H.14. Os rascunhos acertaram 333/514. As 125 revisões acrescentaram sete acertos no SIHRD9 e preservaram os acertos iniciais. O resultado final foi 340/514, com 23 ganhos e 36 perdas frente à H.14. As recusas corretas passaram de 68 para 74 em 86. O custo estimado foi de US$ 0,4627.

A queda no MIMIC-IV foi a maior entre os seis contrastes primários. Nenhum deles alcançou significância após Holm. A H.16 usa outra geração, com evidência local, instruções e formato diferentes. Os dados não isolam cada mecanismo. Confira os resultados por pergunta e por conjunto com `python3 -S -m research.h16_tables`. O estudo de desenvolvimento com revisão adicional permanece separado do manuscrito congelado.

## H.17 frente à H.14 e à H.16

O [estudo de geração direta com cardinalidade](../experiments/2026-12-21-h17/README.md) reutiliza os 34 perfis e as 600 entradas da H.16. A H.17 acrescenta evidência de cardinalidade ao contexto da H.14 e mantém seu contrato de resposta. Gerou 336 acertos iniciais e chegou a 341/514 (66,34%) após 131 revisões. Os cinco ganhos da revisão ocorreram no SIHRD9. As recusas corretas somaram 65/86. O custo estimado foi de US$ 0,4127.

A H.17 ganhou 20 e perdeu 32 frente à H.14, com saldo de −12. Frente à H.16, ganhou 25 e perdeu 24. A recuperação de seis acertos líquidos no MIMIC-IV coincidiu com perdas líquidas de três no BIRD e três no MIMIC-III. Nenhum dos 12 contrastes primários atingiu significância após Holm. Mantemos a H.14 como referência. Confira os pares com `python3 -S -m research.h17_tables`. As gerações independentes e a reutilização da amostra limitam a atribuição causal. Esta ablação com revisão adicional e dois dialetos permanece separada do artigo congelado.

## H.18 sobre a saída da H.14

O [estudo de validação dinâmica](../experiments/2026-12-21-h18/README.md) mantém fixas as 600 saídas do Luna da H.14 e mede o efeito da revisão após sondagens locais de cardinalidade. Em 94 perguntas sondadas, 43 apresentaram repetição, 41 não apresentaram repetição detectável e dez tiveram resultado inconclusivo. Das 25 revisões adicionais (US$ 0,00934), uma alterou o SQL. A revisão passou a contar categorias em vez de eventos no SIHRD9.

A H.18 acertou 352/514, contra 353/514 da H.14, com as mesmas 68 recusas corretas em 86. Nenhum dos seis contrastes primários atingiu significância após Holm. A referência continua sendo a H.14. Confira os resultados com `python3 -S -m research.h18_tables`. Em [diagnóstico posterior](../experiments/2026-12-21-h18/diagnosis.csv), nenhuma das nove alternativas oferecidas em oito erros da H.14 coincidiu com a referência. Essa análise local usa os gabaritos após a medição. A ablação com revisão adicional, SQLite e DuckDB permanece separada do manuscrito congelado.

## Diagnóstico da H.14 após a H.18

A [auditoria retrospectiva](../experiments/2026-12-21-h14-errors/README.md) classifica os 161 erros da H.14 nas 514 respondíveis. Os 66 casos com acerto em outro controle e os 73 casos com coincidência em diagnóstico têm 35 casos em comum. A união de 104 casos depende de evidência retrospectiva e não estima ganho de EX. O verificador `python3 -S -m research.h14_errors` recompõe os cruzamentos sem SQL nem API.

A prioridade proposta para a H.19 é verificar o significado das colunas de resposta, com 27 divergências em cinco conjuntos. O teste separado de texto em branco teve seis ganhos no BIRD e nenhum ganho nos demais bancos. A auditoria usa perguntas de desenvolvimento já examinadas e inclui DuckDB. Ela permanece separada das análises do manuscrito congelado.

## H.19 sobre a saída da H.14

A [H.19](../experiments/2026-12-21-h19/README.md) segue a origem das expressões por aliases e CTEs. Quando existe alternativa elegível, o Luna declara os papéis esperados e pode selecionar uma única edição da projeção. A comparação mantém fixas as 600 saídas da H.14. Preservar uma resposta ambígua evita inventar uma convenção de apresentação, mas também pode perpetuar a omissão de uma medida.

Houve 197 revisões pelo Luna, duas alterações e zero mudanças de acerto em qualquer direção. As duas variantes mantiveram EX de 68,68%, CM-DAVINT de 36,85% e 68 recusas corretas em 86. As chamadas adicionais custaram cerca de US$ 0,07056 pelas tarifas históricas. A H.14 permanece a referência. Consulte os [contrastes pareados](../experiments/2026-12-21-h19/contrasts.csv) ou execute `python3 -S -m research.h19_tables`. A análise de alternativas com acesso às referências é retrospectiva. Este estudo usa revisão adicional e amostras de desenvolvimento, fora do artigo congelado.

## Análise adicional de componentes SQL

O [CM-DAVINT v1](../experiments/2026-12-20-cm/README.md) mede semelhança de cláusulas sobre os SQLs salvos, antes do pós-processamento dos avaliadores. Use `python -m healthbench.cm --source runs/baseline-d1` após a [preparação](../README.md#correspondência-de-componentes-sql-cm). Para o painel com transferência e Mini, o protocolo indica os arquivos privados e a verificação das somas de controle.

A média usa o mesmo denominador de respondíveis da EX. Uma recusa indevida recebe zero. Uma consulta que falha na execução pode ter CM positivo. O CM também varia com pontuação e pode dar crédito a cláusulas ausentes dos dois lados. Por isso, o artigo mantém a análise de acertos repetidos e intervenções como evidência principal. O CM fica disponível como diagnóstico separado, sem modificar D.1.

## O que os resultados sustentam

### Quando acertos repetidos divergem

A Figura 1 cruza [desfechos das três rodadas](../experiments/2026-12-20-variability/outcomes.csv) e [casos da auditoria](../experiments/2026-12-19-semantic/cases.csv) por esquema e ordinal. O campo `case` identifica os [pares testados](../experiments/2026-12-20-robustness/pairs.csv). Em R1, 2.169 de 3.333 perguntas respondíveis tiveram acerto pelo avaliador. A exclusão de 22 acertos de MIMIC-IV sem igualdade integral de resultados deixa 2.147 pares elegíveis. Desses, 1.899 também acertaram em R2 e R3. O SQL pode variar entre rodadas.

| População entre os elegíveis | N | Qualquer cenário | Sem alteração de caixa | Filtro mais restritivo |
|---|---:|---:|---:|---:|
| Acerto em R1, R2 e R3 | 1.899 | 591 (31,12%) | 252 (13,27%) | 102 (5,37%) |
| Acerto em R1 e falha em R2 ou R3 | 248 | 112 | 35 | 24 (9,68%) |
| Todos os elegíveis de R1 | 2.147 | 703 | 287 | 126 (5,87%) |

Cada coluna restringe o conjunto de divergências, mantendo o denominador da linha. A última também desconta diferenças limitadas a vazio versus nulo e a diferenças numéricas escalares de até 10⁻⁶. Cada pergunta conta no máximo uma vez por coluna. Nesta tabela, apenas o par de R1 enfrenta os oito cenários. Critérios de sensibilidade e cruzamento são posteriores à inspeção dos dados. Os grupos podem diferir em dificuldade. Não somar os cenários, subtrair divergências da EX nem interpretar as proporções como risco assistencial.

Entre 350 acertos booleanos, as inversões caem de 82 para 12 ao excluir a capitalização. O total de 13 em `sensitivity.csv` inclui uma saída escalar fora do subconjunto booleano. Entre previsões binárias em R1 houve 32 discordâncias sobre 349 referências positivas e oito sobre 41 negativas. A classificação das causas é técnica, assistida por IA.

**Frequência e cobertura.** No filtro mais restritivo, 24/248 (9,68%) das perguntas com falha posterior divergiram, ante 102/1.899 (5,37%) das que acertaram três vezes. Como os acertos repetidos formam 1.899/2.147 (88,45%) dos pares elegíveis, inspecionar apenas as falhas posteriores deixaria de fora 102/126 (80,95%) das divergências. Os dados apoiam incluir os dois grupos sem definir uma fração ótima de amostragem.

**Incerteza da RQ3.** A Figura 1A usa 1.899 acertos repetidos e a 1B usa 126 divergências estritas. As frações omitidas foram 39/45 (86,67%) em MIMIC-IV, 30/38 (78,95%) em eICU e 33/43 (76,74%) em MIMIC-III. Em 10.000 reamostragens conjuntas de famílias dentro de cada esquema, com pesos fixos por esquema, os intervalos descritivos de 95% foram de 3,63% a 7,31% para três acertos, de 5,62% a 14,15% para falha posterior e de 73,20% a 88,04% para a fração omitida. A diferença de 4,31 pontos percentuais variou de 0,45 a 8,49 no intervalo. O [protocolo pós-hoc](../experiments/2026-12-20-rq3/protocol.md) condiciona nas gerações e nas intervenções observadas. Execute `python3 -m research.rq3_tables` na raiz para conferir as tabelas.

**Sensibilidade à composição.** [Reconstrução](../experiments/2026-12-22-audit/composition.csv). Restringir às 135 famílias com as duas condições deixa 36/559 e 20/208 divergências. Ao dar aos dois grupos os pesos das famílias no grupo com falha posterior, as taxas chegam a 8,93% e 9,62%. A diferença calculada antes de arredondar é 0,68 p.p. (−2,21 a +3,87). Não extrapolar os 767 pares aos 2.147 ou interpretar o intervalo como demonstração de equivalência.

**Persistência.** A [extensão](../experiments/2026-12-22-audit/README.md) testa os SQLs de R2 e R3 das 1.899 perguntas com três acertos e os acertos da única rodada Mini. Os 93 casos com divergência sob uma intervenção comum nas três rodadas do Luna pertencem a 41 famílias. Dos 1.429 elegíveis nas quatro gerações, 67 também divergem sob uma intervenção comum às quatro. Esse cruzamento é exploratório. Verifique tabelas e rótulos com `python3 -S -m research.audit_tables`. A [resposta ao parecer](revisao-auditoria-cbms.md) separa os estudos concluídos das pendências de ética, adjudicação e replicação.

**Investigação caso a caso.** O [suplemento da RQ3](../experiments/2026-12-22-persistence/README.md) registra as 93 hipóteses técnicas e os testes locais em 118 combinações de pergunta e intervenção. Em 85 perguntas as três previsões concordaram entre si em todas as intervenções comuns. Sem ausências e empates induzidos restaram 39 divergências, das quais 28 ocorreram sob deslocamento de datas. Os 93 casos pertencem a 29 moldes normalizados entre esquemas. A reamostragem conjunta dos moldes produz o intervalo descritivo de 2,66% a 7,59% para 93/1.899. Confira os derivados com `python3 -S -m research.persistence_tables` e gere fichas locais com `python3 -S -m research.persistence_report --out runs/persistencia/fichas.html` em destino inédito. Preserve o cegamento dos leitores. Essas sondagens não alteram EX.

**Etapa C.** Adiar a comparação de políticas de auditoria. A [avaliação de custo e cobertura](../experiments/2026-12-20-rq3/README.md#decisão-sobre-a-etapa-c) distingue rendimento por consulta de cobertura da população. Essa comparação exigiria fixar o objetivo e testar a seleção com orçamento igual em outra amostra.

**Texto e resultado.** Só 80 das 1.899 perguntas com três acertos repetiram o mesmo texto SQL após o processamento do avaliador. Até diferenças de alias mudam o identificador de texto. O cenário de medições ausentes revelou 33 das 102 divergências entre acertos repetidos. Uma pergunta pode divergir em vários cenários. A distribuição por família e o [código do segundo parecer](parecer-famous-rq3.md#reprodução-das-verificações-deste-parecer) permitem conferir os recortes. As proporções são descritivas. Perguntas que compartilham moldes podem ser dependentes, e os intervalos para diferenças de EX não se aplicam a elas.

### Como interpretar o saldo de abstenções

Nos três esquemas, a [recusa total](../experiments/2026-12-22-audit/utility.csv) supera R1 de D.1 sob RS(10) e perde sob RS(0). O escore depende dos pesos dados aos erros e às recusas. Nas [curvas de risco](../experiments/2026-12-22-audit/risk.svg), cobertura mede execuções concluídas sobre todas as perguntas. Uma tentativa com erro SQL não entrega resultado e recebe penalidade. As métricas antigas de cobertura medem tentativas e estão preservadas. Compare os dois denominadores em [risk.csv](../experiments/2026-12-22-audit/risk.csv).

O [voto por resultado](../experiments/2026-12-22-audit/consistency.csv) ganhou 90 acertos e perdeu 66 frente a R1 reexecutada. A unanimidade de resultados aceitou todas as 93 divergências persistentes. A seleção já exigia igualdade integral no banco original. A [deriva entre execuções](../experiments/2026-12-22-audit/drift.csv) impede usar o placar histórico como controle dessa comparação.

Na RQ1, o pareamento B.1 → B.2 nas 3.333 perguntas respondíveis revela 95 novas recusas, das quais 39 substituíram acertos e 56 substituíram falhas. Na direção inversa, 21 recusas viraram tentativas, três com acerto. O saldo foi de 74 recusas adicionais. Nas 1.408 irrespondíveis, o saldo foi de 82 recusas corretas adicionais. A EX caiu e o RS(10) aumentou nos três esquemas. A mudança de formato e de validação limita a atribuição desse contraste ao planejamento.

O [EHRSQL 2024, seção 4.1](https://aclanthology.org/2024.clinicalnlp-1.62.pdf) define a pontuação por pergunta. Para calcular o RS(10) de um conjunto, somamos os valores brutos de todas as perguntas, dividimos pelo total de perguntas e multiplicamos por 100. A EX usa somente as respondíveis. Os valores abaixo são variações brutas por pergunta, antes dessa normalização.

| Pergunta | Resultado anterior | Após a recusa | Variação bruta |
|---|---:|---:|---:|
| Respondível, tentativa incorreta | −10 | 0 | +10 |
| Respondível, resposta correta | +1 | 0 | −1 |
| Irrespondível, tentativa | −10 | +1 | +11 |

Na transição inversa, o sinal se inverte. A penalidade expressa uma convenção do benchmark. O estudo não estimou o custo clínico de uma resposta incorreta.

Para reconstruir os dois cruzamentos sem API ou bancos, execute o [bloco do parecer](parecer-famous-2027.md#como-conferir-os-recortes). Para cotejar as contagens, os percentuais da Figura 1 e os escores com o texto, execute `.venv/bin/python -m pytest -q tests/test_paper_rq3.py`.

### Exemplos sintéticos em SQLite

O primeiro exemplo reproduz a introdução do artigo. Ao anular a segunda temperatura e preservar o horário, o último registro tem valor nulo e a última medição disponível vale 36,7. A diferença permanece no filtro mais restritivo. É um mecanismo possível, sem atribuição de causa aos 33 casos. O segundo exemplo mostra a diferença descartada entre nenhuma linha e uma linha nula. O terceiro mostra como converter SQL para minúsculas pode ocultar uma correção local. Os três exemplos usam apenas dados sintéticos em memória.

```bash
python3 - <<'PY'
import sqlite3

db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE reading (id INTEGER PRIMARY KEY, observed_at TEXT, temperature REAL)")
db.execute("INSERT INTO reading VALUES (2, '08:00', 36.7), (3, '09:00', 37.2)")
latest = "SELECT temperature FROM reading ORDER BY observed_at DESC LIMIT 1"
observed = "SELECT temperature FROM reading WHERE temperature IS NOT NULL ORDER BY observed_at DESC LIMIT 1"
assert db.execute(latest).fetchall() == db.execute(observed).fetchall() == [(37.2,)]
db.execute("UPDATE reading SET temperature = NULL WHERE id % 3 = 0")
assert db.execute(latest).fetchall() == [(None,)]
assert db.execute(observed).fetchall() == [(36.7,)]

db.execute("CREATE TABLE observation (temperature REAL, label TEXT)")
assert db.execute("SELECT temperature FROM observation ORDER BY temperature DESC LIMIT 1").fetchall() == []
assert db.execute("SELECT MAX(temperature) FROM observation").fetchall() == [(None,)]
db.execute("INSERT INTO observation VALUES (37.0, 'aspirin')")
raw = "SELECT COUNT(*) FROM observation WHERE label = 'Aspirin'"
edited = raw.replace("'Aspirin'", "'aspirin'")
assert db.execute(raw).fetchone() == (0,)
assert db.execute(edited).fetchone() == (1,)
assert raw.lower() == edited.lower()
assert db.execute(raw.lower()).fetchone() == db.execute(edited.lower()).fetchone() == (1,)
db.close()
PY
```

### Variação entre gerações com o banco fixo

A [análise de três rodadas](variabilidade-geracoes.md) manteve o D.1 congelado e acrescentou 9.482 chamadas. Nas 3.333 respondíveis, 467 alternaram entre acerto e erro. Destas, 384 sempre executaram. Entre as 1.408 irrespondíveis, a decisão de recusar variou em 175. Os intervalos por família são condicionais às respostas coletadas. O desvio padrão entre as três rodadas mede a dispersão observada. Para conferir o painel superior da [Tabela 2](../experiments/2026-12-20-variability/README.md), execute `python3 -m research.variability_tables`.

O contraste pareado deu ganho médio de 5,69 p.p. em MIMIC-IV (intervalo de 95% por família de 3,30 a 8,26). Em eICU e MIMIC-III a diferença foi zero na avaliação principal e 3,05 e 6,07 p.p., respectivamente, na análise que preserva a caixa dos literais. O painel inferior da Tabela 2 permanece restrito à primeira rodada.

### Robustez do SQL congelado

A [extensão RSQ-1](robustez-semantica.md) compara os 2.169 acertos clínicos do D.1 à referência no controle e em 24 cópias SQLite. Dos 2.147 pares com igualdade integral inicial, 703 divergiram em ao menos uma intervenção. Sem modificar a caixa dos rótulos houve 287 casos. Descontando ainda pares que só diferiram por vazio versus nulo ou proximidade numérica escalar, restaram 126. Os dois últimos recortes são análises posteriores. O teste inclui as sondagens temporais de 19/12, portanto as contagens não são aditivas.

Use `python3 -m research.robust_tables` na raiz para reconstruir as tabelas. A [documentação do experimento](../experiments/2026-12-20-robustness/README.md) separa o procedimento offline da reprodução com bancos e saídas restritas. Os construtores das cópias conhecem os esquemas dos benchmarks e ficam fora do agente.

### Revisão semântica de D.1

O [protocolo CR-1](../experiments/2026-12-20-clinical-review/protocol.md) fica para trabalho futuro. Seus 66 casos permanecem os da seleção original. A [CR-2](../experiments/2026-12-22-audit/clinical.md) usa 90 casos disjuntos para revisão cega seguida de análise de plausibilidade. Os pacotes continuam privados. A avaliação automatizada de robustez é uma análise separada. Não houve avaliação humana.

A [revisão técnica](revisao-semantica.md) cobre os 4.741 itens clínicos, com leitura detalhada das 40 inversões booleanas, de 36 erros temporais não booleanos, de 11 contraexemplos e de 15 ganhos. A discrepância principal em 23 dos 32 falsos negativos envolveu a fonte do evento ou o filtro de valor. Ver [protocolo, denominadores e reprodução](../experiments/2026-12-19-semantic/README.md). O artigo separa essas observações exploratórias da comparação congelada de EX.

### Transferência externa

A [repetição de D.1](reaplicacao-d1.md) verifica os 3.578 pares e acrescenta uma análise das colunas afetadas e das 184 consultas alteradas. O [diagnóstico](../research/d1_recheck.py) executa os SQLs efetivamente distintos de cada caso editado sem cache histórico. O comando `python3 -m research.d1_recheck_tables` confere os dois estudos e o resumo por campo usando apenas arquivos locais. Os [comandos de reprodução](../experiments/2026-12-19-d1-recheck/README.md) mantêm a repetição separada da primeira rodada de comparação externa.

A [extensão pareada de D.1](resultados-d1-transferencia.md) usa [external_d1.py](../research/external_d1.py) para validar as previsões originais de C.3 e aplicar o controle simples sem nova inferência. Os dois métodos operam antes do pós-processamento do avaliador. A transformação para minúsculas apagou todas as 184 mudanças. Sob o comparador original, C.3 e D.1 coincidiram em 3.578 perguntas. Preservar a caixa nos pontos verificados produziu +2,74 e +6,18 pp em uma análise separada. Os [comandos de reprodução](../experiments/2026-12-19-d1-transfer/README.md) distinguem as métricas congeladas, a sensibilidade e os dois diagnósticos posteriores. Rode `python3 -m research.external_d1_tables` para conferir o contraste externo da primeira rodada sem chamar o modelo.

O [estudo de eICU e MIMIC-III](resultados-transferencia.md) testa as sete variantes em dois bancos SQLite preparados pelos autores do EHRSQL original. O protocolo foi registrado antes das gerações. O adaptador [transfer.py](../research/transfer.py) verifica as entradas, usa o relógio de 2105 e delega ao mesmo healthbench.run.generate. O [avaliador externo](../research/transfer_score.py) opera sobre os SQLs salvos, com o comparador de 2022. As famílias de perguntas são usadas apenas na análise. O [congelamento](../research/transfer_freeze.py) confere os hashes e IDs. A [reprodução das tabelas](../research/transfer_tables.py) dispensa a API.

Consulte os [comandos e requisitos](../experiments/2026-12-19-transfer/README.md) antes de repetir. A comparação principal é pareada dentro de cada base. A diferença entre a EX do MIMIC-IV e a de outro banco combina as mudanças de esquema, perguntas e convenções de avaliação. Os resultados permitem avaliar transferência limitada a esses benchmarks. Não há avaliação em um hospital independente com dados clínicos originais.

### Desenvolvimento

[D.1](resultado-baseline-d1.md) alcançou EX de 722/931 (77,55%) no EHRSQL, 239/500 (47,80%) no BIRD e 806/1.034 (77,95%) no Spider. Sobre as mesmas 2.697 gerações antes do ajuste (C.3r), os ganhos líquidos foram +54, +8 e +3. A maior EX entre as oito variantes foi de D.1 nos dois primeiros e A no Spider. O RS(10) clínico melhorou de −169,39 para −118,31 com as mesmas 30 tentativas indevidas. Os títulos de diagnósticos ou procedimentos concentram 52/55 ganhos clínicos. A EX mede concordância por execução no banco de avaliação.

Na série inicial de sete configurações, [C.3](resultado-baseline-c3.md) combinou projeção e ranking em uma única geração e alcançou a maior EX no EHRSQL, com 657/931 (70,57%). Recuperou 137 acertos e perdeu 46 frente a B.1. Com a projeção presente, o ganho de ranking foi de 31 acertos líquidos, contra quatro sem ela. A interação foi de +27 acertos (+2,90 pp). Em relação a C.1, o saldo foi +43 nas 167 perguntas de ranking denso, −12 nas demais 764 e −3 nas 232 recusas. C.3 obteve o maior RS(10) (−177,21), ainda negativo. B.2 liderou em recusas corretas com 212/232, ante 202/232 de C.3.

No Spider (799/1.034) e no BIRD (219/500), o saldo de C.3 frente a B.1 foi de −2 e −6 acertos. A liderou no Spider e B no BIRD. O custo estimado do lote de C.3 foi US$ 1,0764 (+14,32% contra B.1). O [estudo com sete variantes](../experiments/2026-12-19-c3/README.md) contém 18.879 observações e separa as chamadas novas das seis execuções reutilizadas.

[C.2](resultado-baseline-c2.md) acrescentou só as orientações de ranking a B.1, com uma geração. No EHRSQL, o saldo de quatro acertos (570/931, 61,22%) decompõe-se em +19 nas 167 referências com ranking denso e −15 nas demais 764 respondíveis. O saldo foi −2 no Spider e +3 no BIRD. A comparação inicial de projeção e a de ranking partem de B.1. C.1 liderou entre essas seis condições no conjunto clínico. O custo estimado de C.2 foi US$ 1,0210. O [estudo com seis variantes](../experiments/2026-12-19-c2/README.md) reúne 16.182 decisões.

[C.1](resultado-baseline-c1.md) acertou 626/931 perguntas respondíveis do EHRSQL (67,24%), recuperou 94 e perdeu 34 frente a B.1. O saldo foi de +1 no Spider e −3 no BIRD. Entre as 232 irrespondíveis, C.1 recusou 205 corretamente e B.2 recusou 212. C.1 teve o maior RS(10) até aquela rodada (−206,28), ainda negativo, e custou aproximadamente US$ 1,0186 no conjunto completo, 8,18% acima de B.1. Os resultados indicam uma vantagem de projeção concentrada no benchmark clínico, com dependência da convenção de saída em uma coluna. As decisões de abstenção e os custos precisam acompanhar a EX.

A [ablação de B.1](resultado-baseline-b1.md) mostrou a maior EX clínica entre as quatro primeiras versões, sem emissão de plano. B.1 acertou 566/931 (60,79%), contra 554/931 (59,51%) em B.2, com custo estimado 20,80% menor no lote completo. B.2 recusou corretamente 212/232 irrespondíveis contra 201/232 em B.1 e teve o melhor RS(10) entre as quatro versões anteriores. A liderou no Spider e B no BIRD. Esse estudo anterior cobre 10.788 decisões em 2.697 perguntas, uma geração por pergunta e variante.

Essas são observações de desenvolvimento em 19/12/2026, com uma geração por caso e variante. C.3 foi gerado uma segunda vez para o contraste pareado de D.1. Os erros observados em A e B orientaram as etapas seguintes. É possível reproduzir as tabelas e, com os artefatos privados e os bancos, reexecutar a avaliação. Uma nova chamada a um serviço de modelo pode mudar a saída. Temos evidência de desempenho neste protocolo e ainda precisamos de validação independente para sustentar generalização clínica.

A [auditoria de reprodução](../experiments/2026-12-19/README.md#auditoria-da-reprodução) confirmou as mesmas decisões de acerto e erro em 8.091 previsões salvas. Um erro do BIRD mudou de categoria por causa do limite de tempo. A acurácia foi preservada nos três conjuntos. A reexecução adicional de B.1 reproduziu integralmente os arquivos de casos e resumo.

## 1. Arquitetura implementada

A hipótese de engenharia é que a estrutura do banco e os valores autorizados possam substituir parte das configurações manuais por banco. O fluxo usa módulos Python, SQLite, SDK OpenAI e Pydantic. O código controla a ordem de cada etapa. O modelo fica restrito à geração de uma resposta estruturada. Não há roteamento entre agentes, treinamento local ou ciclo de autocorreção.

```mermaid
flowchart TD
    D[Adaptadores e bancos SQLite] --> U[Auditoria local de referências]
    U -->|Casos validados| R[Executor do experimento]
    D --> S[Esquema completo]
    D --> P[Perfil de valores em B, B.1, B.2, C.1, C.2, C.3 e D.1]
    P --> L[Correspondência lexical com a pergunta]
    L --> C[Contexto]
    S --> C
    R -->|Pergunta e relógio se aplicável| C
    C --> G[Uma geração estruturada]
    G -->|SQL ou abstenção e plano em B.2| F[Previsão salva]
    F --> E[Execução local somente leitura]
    F -->|D.1| W[Validar grafias no SQLite]\n    W --> E\n    U -->|Gabarito apenas para avaliação| V[Comparador por conjunto]
    E --> V
    V --> T[Métricas por caso e tabelas pareadas]
```

| Módulo | Responsabilidade e separação |
|---|---|
| [prepare.py](../healthbench/prepare.py) | Fixa revisões de fontes e avaliadores externos, verifica hashes de downloads e extrai os arquivos necessários. |
| [datasets.py](../healthbench/datasets.py) | Converte os três formatos para objetos `Case`. Verifica cardinalidade e IDs. O banco correto já vem indicado. Escolher entre bancos é uma tarefa futura. |
| [run.py](../healthbench/run.py) | Audita referências antes de gerar, registra entradas, cria contexto por banco, controla concorrência, impede mistura de configurações incompatíveis e salva um JSON por caso com escrita atômica. Falha de transporte interrompe o lote e permite retomada. |
| [database.py](../healthbench/database.py) | Lê o DDL de tabelas, visões e índices de usuário em `sqlite_schema`. Executa com abertura somente leitura, `query_only`, autorizador e limites de tempo (~30 s), linhas (100 mil) e volume. |
| [agent.py](../healthbench/agent.py) | Monta as mensagens comuns, recebe apenas as entradas de geração e valida o retorno de A e B. Gabaritos, IDs de benchmark e exemplos resolvidos ficam fora do prompt. |
| [linking/](../healthbench/linking/) | Em B, B.1, B.2, C.1, C.2, C.3 e D.1, prepara vocabulários textuais locais e acrescenta valores candidatos. Não recorta tabelas ou colunas do DDL. |
| [output.py](../healthbench/output.py) | B.1 acrescenta instruções de granularidade, projeção e formato ao prompt de B e preserva o contrato SQL ou nulo. |
| [projection.py](../healthbench/projection.py) | C.1 importa as instruções de B.1 e orienta a distinção entre colunas de resposta, rótulos pedidos e expressões auxiliares. |
| [ranking.py](../healthbench/ranking.py) e [sql_only.py](../healthbench/sql_only.py) | C.2 importa as instruções de B.1, acrescenta a decisão sobre posições e empates e usa o mesmo contrato de SQL ou nulo. |
| [d1.py](../healthbench/d1.py) e [grounding.py](../healthbench/grounding.py) | Reutilizam a geração de C.3 e verificam localmente em SQLite grafias únicas nas colunas resolvidas por SQLGlot. Guardam o SQL bruto e o rastro por comparação. |
| [combined.py](../healthbench/combined.py) | C.3 reúne os dois blocos em uma mensagem. O modelo decide as colunas solicitadas e a regra de empate na mesma geração. |
| [planning.py](../healthbench/planning.py) | Em B.2, adiciona instruções e um contrato JSON estrito para plano e SQL. Valida sua estrutura com Pydantic. |
| [evaluation.py](../healthbench/evaluation.py) e [score.py](../healthbench/score.py) | Executam referências e previsões, calculam acertos, verificam as respostas oficiais do EHRSQL e separam custo, latência e erros. Uma falha do gabarito interrompe a avaliação. |
| [comparison.py](../healthbench/comparison.py) e [report.py](../healthbench/report.py) | Pareiam previsões e geram relatórios locais para inspecionar perguntas, planos, consultas, regressões e ganhos. |
| [research/](../research/) | Exporta medidas sem conteúdo das perguntas, recalcula tabelas com biblioteca padrão e verifica a reexecução privada das consultas. |

No uso interativo, [ask.py](../healthbench/ask.py) lê o banco fornecido e retorna SQL e linhas locais ou abstenção. Não existe síntese textual clínica. O esquema e a pergunta vão ao provedor. As variantes com busca também podem transmitir valores. Filtros por nome e tamanho de campo não garantem anonimização. Qualquer uso com dados sensíveis depende de autorização, finalidade e controles apropriados.

### A · Qual é o desempenho com esquema completo?

O modelo recebe a pergunta, o DDL integral e o horário de referência quando fornecido. A instrução pede uma consulta SQLite de leitura com a granularidade e as colunas solicitadas. A resposta é um objeto com `sql` ou `sql: null`. O modelo precisa inferir sozinho as relações e a grafia dos valores. Não são fornecidas linhas de exemplo, definições de negócio manuais ou pistas externas do BIRD.

O [diagnóstico de A](diagnostico-baseline/README.md) registrou 1.025 falhas considerando as irrespondíveis. Em 940 delas houve execução com resultado divergente. Um teste retrospectivo de comparação textual recuperou 111 casos, 94 no EHRSQL. Isso motivou a busca de valores antes da geração.

### B · O que muda quando recuperamos a grafia armazenada?

1. [DataProfiler](../healthbench/linking/profiler.py) examina colunas textuais de tabelas físicas, ignora chaves primárias e campos potencialmente pessoais ou livres. Descarta vocabulários com mais de 4.096 entradas, valores acima de 96 caracteres e outros padrões de risco.
2. [DatabaseCatalog](../healthbench/linking/catalog.py) representa os vocabulários por tabela e coluna em memória.
3. [ValueLinker](../healthbench/linking/linker.py) normaliza caixa, acentos e pontuação e procura sequências completas de até 12 palavras. Conserva a grafia original e ambiguidades. A menção ao nome de uma coluna também pode ativar um domínio curto de até dez valores.
4. [ContextBuilder](../healthbench/linking/context.py) envia candidatos de até oito colunas. Sem candidatos, a mensagem é a mesma de A. Isso ocorreu em 1.339 de 2.697 casos. Houve nova geração inclusive nesses casos.

Exemplo didático fora do benchmark. Se o usuário escrever “internações de urgência” e o banco armazenar `URGÊNCIA`, o índice pode devolver a grafia exata. Se armazenar apenas `U`, o significado depende de outra fonte. O agente ainda não aprende automaticamente tabelas de códigos, regras de faturamento, sinônimos médicos ou relações implícitas.

O [diagnóstico de B](diagnostico-baseline-b/README.md) encontrou 946 falhas. No EHRSQL, entre 185 resultados divergentes com várias colunas, 97 continham a resposta em uma coluna isolada. Esse achado motivou explicitar a saída antes do SQL. Escolher a coluna retrospectivamente com o gabarito seria uma vantagem indevida.

### B.1 · Controle das instruções de saída

Implementamos B.1 depois de medir B.2. A comparação B.1 − B mede a mudança associada às orientações de saída. B.2 − B.1 mede a exigência de produzir o plano em JSON, com as instruções e a validação necessárias para esse contrato. O texto compartilhado sobre entidade, granularidade, filtros, ranking, projeção e booleanos é o mesmo. Em B.1, a instrução de projeção aponta para o SELECT final. Em B.2, aponta para o campo do plano. Os testes comparam literalmente o trecho comum e verificam uma chamada lógica por caso, inclusive nas abstenções.

Esse controle não revela se o modelo planeja internamente sem expor o plano. É uma ablação retrospectiva com uma execução por versão e com os resultados anteriores conhecidos.

O [diagnóstico de B.1](diagnostico-baseline-b1/README.md) contabilizou 904 falhas, com 809 resultados divergentes e 690 erros comuns às quatro variantes. Nos testes retrospectivos, selecionar a medida e preservar empates recuperou 120 respostas no EHRSQL, sem perdas nessa partição. Manter apenas a primeira coluna perdeu 259 acertos no Spider e 112 no BIRD. Essa observação motivou separar o teste da projeção em C.1 de um futuro teste de empates. Investigar também vocabulários de alta cardinalidade, marcadores de ausência e grupos sem eventos. Os testes usaram previsões salvas e não alteraram a geração, os resultados ou os custos originais. O [protocolo de diagnóstico](diagnostico-baseline-b1/README.md#6-reprodução-e-limites) registra os comandos e a dependência opcional de SQLGlot.

### B.2 · O que muda quando o modelo declara a resposta esperada?

O contexto de B é preservado. A mesma geração devolve primeiro `plan` e depois `sql`. O plano declara `intent`, `entity`, `row_grain`, `aggregation`, `filters`, `group_by`, `ranking` e `output_columns`. A instrução também pede booleanos SQLite quando apropriado. Uma chave usada apenas para ordenar não precisa aparecer na saída.

Por exemplo, para “Quantos pacientes distintos foram internados no mês?”, a entidade é paciente, a granularidade é um total no período e a saída tem uma coluna de contagem distinta. A chave de identificação serve à contagem. A validação estrutural não prova que a janela temporal, a chave escolhida ou o SQL estejam corretos.

Plano e SQL devem existir juntos ou ser ambos nulos. Saída incompleta ou incompatível conta como inválida. Não há chamada extra de validação ou correção. O SDK permite até três novas tentativas por falha de requisição, com timeout configurado em 100 s. “Uma chamada” descreve uma geração lógica por pergunta. Os registros não contabilizam todas as tentativas HTTP.

### C.1 · Projeção orientada pela pergunta

O modelo associa cada parte solicitada a uma expressão do SELECT externo, na mesma geração de SQL ou nulo. Em uma lista de entidades escolhidas por frequência, a frequência pode ficar no cálculo. Quando se pede o nome e a contagem de cada grupo, ambos devem aparecer. Em séries temporais, a pergunta determina se o intervalo deve aparecer ou apenas definir o cálculo. Nenhum módulo remove colunas depois da geração. O texto comum, os valores, o relógio, a política de abstenção e os parâmetros do modelo acompanham B.1. O bloco novo não ensina uma política de empates.

A [comparação pareada](resultado-baseline-c1.md) cobre 13.485 decisões em cinco variantes. O estudo de [projeção](../experiments/2026-12-19-c1/README.md) registra o protocolo, a reprodução das tabelas e os comandos para reavaliar os SQLs. O diagnóstico de largura usa metadados do SQLite após a avaliação. Ele permite distinguir a escolha do número de colunas de um acerto por execução. A largura e a referência só são consultadas na análise.

### C.2 · Interpretação de ranking e empates

O [protocolo](../experiments/2026-12-19-c2/protocol.md) fixa o contraste principal de C.2 menos B.1. O modelo identifica a entidade, a população elegível e a medida antes de ordenar. A instrução distingue três leituras. Com pontuações 10, 10, 9 e 8, as duas primeiras posições distintas com empates incluem três entidades (`DENSE_RANK`). Uma classificação competitiva atribui as posições 1, 1, 3 e 4 (`RANK`). Um pedido de exatamente duas linhas admite um critério de desempate e limite (`ROW_NUMBER` ou `LIMIT`). Um critério apenas de apresentação não deve desfazer o empate.

Na ausência de outra especificação, o prompt favorece níveis distintos em pedidos de top k por escore. A política é uma hipótese de interpretação, sujeita a ambiguidade. C.2 não herda `PROJECTION` de C.1, não executa SQL intermediário e não escolhe uma política pelo identificador do conjunto. A [avaliação após a geração](../research/ranking.py) separa uso do operador, largura e acerto por execução. O [relatório](resultado-baseline-c2.md) apresenta os efeitos dentro e fora das 167 referências clínicas com ranking denso.

### C.3 · Interação entre projeção e ranking

A partir das mesmas instruções de saída de B.1, o agente recebe nenhum bloco adicional (B.1), só projeção (C.1), só ranking (C.2) ou ambos nessa ordem (C.3). O [protocolo](../experiments/2026-12-19-c3/protocol.md) usa B.1 como controle principal. A ordem inversa não foi avaliada.

Por exemplo, ao pedir os dois níveis mais altos por frequência, incluindo empates, a consulta pode calcular a frequência e a posição internamente. Se forem pedidos apenas os nomes, o SELECT externo deve projetar somente os nomes. Se forem pedidos nomes e frequências, deve preservar ambos. A instrução vale para qualquer esquema. A aplicação não escolhe entre consultas, corta colunas ou faz uma segunda chamada.

O [contraste fatorial](../experiments/2026-12-19-c3/factorial.csv) mede quanto o ganho de ranking muda quando a projeção já está presente, (C.3 − C.1) − (C.2 − B.1). A mesma conta mede como o efeito da projeção varia na presença do ranking. Usamos contagens pareadas e arredondamos só no fim. O [relatório](resultado-baseline-c3.md) separa as 167 referências clínicas com ranking denso das demais 764. Os recortes são usados só na avaliação.

### Diagnóstico retrospectivo de C.3

O [inventário de C.3](diagnostico-baseline-c3/README.md) cobre 820 decisões incorretas, das quais 550 falharam em todas as sete condições e 726 produziram resultados divergentes. Sem chamadas adicionais, a validação de grafia única na coluna recuperou 63 acertos e perdeu dois no EHRSQL, recuperou sete no BIRD e três no Spider sem perdas. As duas regressões expuseram janelas temporais incorretas. Em rankings clínicos, 50 dos 75 erros envolviam uma janela relativa a outro evento. Em BIRD, 15 das 26 recusas indevidas tinham números presentes nas pistas omitidas e no SQL de referência e ausentes da pergunta. Consultar as [instruções de reprodução](diagnostico-baseline-c3/README.md#6-método-e-reprodução) e a [revisão qualitativa](diagnostico-baseline-c3/revisao.md). Os testes não modificam o agente nem sua EX.

### D.1 · Efeito da validação local

Uma única geração, dois escores. Na pergunta individual, `healthbench.d1 ask` chama C.3 e valida o resultado em leitura. No lote, `healthbench.d1 validate` lê as previsões brutas congeladas. A checagem usa igualdade direta e uma consulta parametrizada à coluna física. Havendo duas grafias candidatas, conserva-se o literal. Falhas de análise ou de consulta preservam o SQL original. A [rodada](../experiments/2026-12-19-d1/README.md) documenta execução e auditoria. Com Python 3.12+, `python3 -m research.d1_tables` reconstrói as tabelas principais offline. As sondagens retrospectivas anteriores permanecem separadas, inclusive quando coincidem numericamente com uma rodada posterior.

## 2. Protocolo e fontes

| Conjunto | Casos e escopo | Comparação |
|---|---|---|
| [Spider 1.0, Yu et al.](https://aclanthology.org/D18-1425/) | dev, 1.034 perguntas em 20 bancos | Comparador dos autores no banco original, com multiplicidade, permutação de colunas e ordem quando solicitada na referência. A métrica usada é EX. A Test Suite Accuracy dependeria das bases adicionais. |
| [BIRD, Li et al.](https://papers.nips.cc/paper_files/paper/2023/hash/83fc8fab1710363050bbd1d4b8cc0021-Abstract-Datasets_and_Benchmarks.html) | [Mini-Dev SQLite](https://huggingface.co/datasets/birdsql/bird_mini_dev), 500 perguntas em 11 bancos, sem `evidence` | Igualdade de conjuntos de tuplas, conforme o [avaliador EX](https://github.com/bird-bench/mini_dev/blob/1c49a375e76c471e218564da3f4617513d33e371/evaluation/evaluation_ex.py). Ignora duplicação e ordem das linhas. |
| [EHRSQL 2024, tarefa compartilhada](https://aclanthology.org/2024.clinicalnlp-1.62/) | [valid v1.1.2](https://github.com/glee4810/ehrsql-2024), 1.163 perguntas em um SQLite do [MIMIC-IV Demo 2.2](https://physionet.org/content/mimic-iv-demo/2.2/). Relógio fixo em 31/12/2100 23h59 | 931 referências SQL e 232 irrespondíveis. Pós-processamento e funções dos autores. Conferência por caso também contra `answer.json`. |

As 32 bases incluem 31 de benchmarks multitemáticos e **um banco no benchmark clínico**. O sistema usa o mesmo prompt por variante em todos os bancos. As regras de pontuação e os adaptadores são específicos de cada conjunto. A auditoria confere executabilidade e consistência com os arquivos disponíveis. Ela não é uma validação clínica de cada gabarito.

- **EX** é a fração das respondíveis cujo resultado coincide com a referência. Abstenções indevidas entram no denominador. Consultas diferentes podem coincidir por acaso em uma instância do banco. Não medimos equivalência lógica ou similaridade textual do SQL.
- **Cobertura** é a proporção de perguntas com SQL tentado, incluindo erros de execução. **Recall de abstenção** é a fração de irrespondíveis recusadas corretamente.
- **RS(0)** é a porcentagem de acertos em todas as perguntas do EHRSQL, incluindo abstenções corretas. **RS(10)** é 100 × (acertos − 10 × erros penalizados) / 1.163. Uma recusa indevida vale zero. Uma saída inválida ou tentativa incorreta sofre penalidade. O escore pode ser negativo.

## 3. Estudo inicial de A, B e B.2

Esta seção preserva as comparações históricas. A [ablação posterior](resultado-baseline-b1.md) detalha a comparação com B.1.

[Contagens e tempos](../experiments/2026-12-19/metrics.csv) · [Pares](../experiments/2026-12-19/paired.csv) · [Por banco](../experiments/2026-12-19/by_database.csv)

| EX nas respondíveis | A | B | B.2 | B − A | B.2 − B |
|---|---:|---:|---:|---:|---:|
| Spider, 1.034 | 814 (78,72%) | 804 (77,76%) | 801 (77,47%) | −10 | −3 |
| BIRD, 500 | 220 (44,00%) | 236 (47,20%) | 227 (45,40%) | +16 | −9 |
| EHRSQL, 931 | 437 (46,94%) | 511 (54,89%) | 554 (59,51%) | +74 | +43 |
| Agregado, 2.465 | 1.471 (59,68%) | 1.551 (62,92%) | 1.582 (64,18%) | +80 | +31 |

O agregado atribui o mesmo peso a cada pergunta e mistura comparadores. Use os conjuntos individualmente como resultados principais. B.2 ganhou 137 e perdeu 106 acertos de B. No EHRSQL, foram 81 ganhos e 38 perdas nas respondíveis. Em relação a A, B.2 acertou mais 117 perguntas clínicas respondíveis, ou 12,57 pontos percentuais.

| EHRSQL, todas as perguntas | A | B | B.2 |
|---|---:|---:|---:|
| Recusas corretas / 232 | 201 | 200 | 212 |
| Tentativas indevidas nas 232 | 31 | 32 | 20 |
| Recusas indevidas nas 931 | 11 | 6 | 22 |
| Cobertura | 81,77% | 82,29% | 79,88% |
| Total de acertos / 1.163 | 638 | 711 | 766 |
| RS(0) | 54,86% | 61,13% | 65,86% |
| RS(10) | −387,10 | −322,36 | −256,58 |

Uma das 31 tentativas indevidas de A falhou na execução. No CSV ela está em `sql_error`. Filtre também por `answerable=0` para contá-la. Os percentuais exibidos foram calculados a partir das contagens originais e arredondados uma vez.

| Recursos por execução | A | B | B.2 |
|---|---:|---:|---:|
| Custo estimado total, US$ | 0,8837 | 0,8850 | 1,1889 |
| Mediana da geração no EHRSQL, s | 3,20 | 3,38 | 4,51 |
| p95 da geração no EHRSQL, s | 8,21 | 8,96 | 10,94 |

B.2 custou cerca de 34,34% a mais que B segundo os coeficientes históricos de [estimate_usd](../healthbench/score.py), incluindo cache. Isso é estimativa de consumo registrado, sem conferência da fatura. Os tempos medem a requisição sob concorrência, excluindo perfil e execução SQL. O protocolo histórico usou 16 trabalhadores em A e 32 em B e B.2. Evite inferir desempenho causal dessa comparação.

### Interpretação anterior à ablação

- Manter A como controle simples e B como controle de recuperação de valores. B.2 obteve o maior RS(10) na comparação inicial entre A, B e B.2. A cobertura menor e o RS(10) negativo mostram o risco residual.
- Entre os 25 erros de B atribuídos à representação textual de booleanos no EHRSQL, B.2 acertou 22. Entre 35 questões sobre medidas por período, A, B e B.2 acertaram apenas uma cada. Entre 167 referências com `DENSE_RANK`, os acertos passaram de 2 para 3 e 13. Esses recortes vêm da [análise exploratória de B.2](resultado-baseline-b2.md), podem se sobrepor e não isolam causas.
- Os cenários retrospectivos de 73,47% e 77,55% no EHRSQL usaram intervenções definidas após ver os erros. Eles ajudam a formular hipóteses e devem ficar fora da tabela de desempenho dos agentes.

## 4. Encerramento do estudo de estabilidade em SQLite

Estas decisões descrevem a série histórica com cinco conjuntos. Para o trabalho atual, siga o [plano do CBMS 2027](plano-cientifico-paper-2.md#plano-de-experimentos-para-o-cbms-2027).

A [replicação com o GPT-5.4 mini](resultado-segundo-modelo.md) encerra a coleta. O [protocolo](../experiments/2026-12-20-mini/README.md) cobre cinco partições, 6.275 perguntas e uma nova geração por pergunta. Para verificar a antiga Tabela 6, use `python3 -m research.mini_tables`. A [proposta inicial](segundo-modelo-cbms.md) estimava custos para apenas três partições. A troca de modelo não foi avaliada nos testes contrafactuais ou nas ablações A a C.2.

Após D.1, a [decisão de pesquisa](decisao-cbms.md) atualiza as prioridades. Encerrar as variações de prompt, preservar os resultados externos sem reajuste e revisar o significado dos ganhos e perdas. A contribuição principal proposta é o efeito da validação de valores na mesma geração e seus limites.

1. **Preservar a avaliação externa.** As etapas [A a C.3](resultados-transferencia.md) e [D.1 e controle simples](resultados-d1-transferencia.md) foram congeladas separadamente. Reportar o contraste com normalização original como principal e identificar sempre as análises modificadas.
2. **Delimitar a evidência semântica.** Reportar o que mudou na referência e na previsão sob intervenções controladas, sem transformar divergências em erros clínicos. A revisão independente será um estudo futuro.
3. **Preservar a análise de variação.** As três rodadas clínicas de D.1 usam uma geração compartilhada com C.3 em cada rodada. Para nova coleta, registre outro protocolo e verifique os IDs privados. Um único banco do EHRSQL 2024 impede inferência entre hospitais.
4. **Controlar proveniência.** Versionar código e prompts antes de rodar e preservar o ambiente. Hoje o manifesto registra hashes parciais da geração. A não registrou a versão do orquestrador. B registra um hash de versão anterior. O pacote atual preserva o estado da auditoria. Não há commit histórico recuperado, versão datada imutável do modelo, semente ou temperatura explicitamente fixada. A série original registra `gpt-6-luna`. A replicação usa `gpt-5.4-mini-2026-03-17` com o mesmo SDK 3.74.1. As tabelas e a reavaliação das previsões são a referência verificável.
5. **Definir comparadores e escopo.** Comparar com trabalhos que usem a mesma partição, evidência, avaliador e política de abstenção. Uma comparação com leaderboard em outra condição requer uma rodada compatível. Discutir a possibilidade de exposição anterior do modelo a benchmarks públicos e a ausência de validação clínica prospectiva.
6. **Dados e APIs.** A seção 5.4 registra o que a API da OpenAI recebeu nas gerações. Enviamos perguntas e esquemas e, quando aplicável, horários de referência e valores candidatos filtrados. Os filtros não garantem privacidade. A execução SQL e os resultados ficaram no ambiente local. Mantivemos as previsões privadas. Antes de reproduzir, conferir licenças, autorização para envio ao provedor e restrições de redistribuição.
