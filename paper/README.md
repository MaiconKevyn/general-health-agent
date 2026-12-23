# Manuscrito para a FAMOUS no IEEE CBMS 2027

## Extensão da RQ3 após o parecer

A [análise de mecanismos](../experiments/2026-12-22-persistence/README.md) examina 93 perguntas e 118 comparações. A seção 4.1 informa a persistência antes e depois das exclusões e o intervalo por molde global. A seção 5.1 traz exemplos de nulos no gabarito e zeros nas previsões. A interpretação dos casos é técnica e retrospectiva. As hipóteses permanecem fora da coleta cega e da pontuação.

O [estudo de 22 de dezembro](../experiments/2026-12-22-audit/README.md) mantém as contagens históricas da Figura 1 e da Tabela 2. A seção 4.1 acrescenta o teste de persistência em R2 e R3 e a rodada única do Mini. A seção 5 distingue a participação de cada grupo entre as divergências da taxa de divergência padronizada por família. Inclui a recusa total e a [comparação entre voto por texto e por resultado](../experiments/2026-12-22-audit/consistency.csv) com o mesmo orçamento de geração. Veja a [matriz de evidências e pendências](../docs/revisao-auditoria-cbms.md).

A seção 5.4 explicita que o enquadramento institucional e as permissões para processamento externo ainda carecem de confirmação. Antes de submeter, registrar a determinação real, revisar a redação e completar a autoria. A preparação local da [CR-2](../experiments/2026-12-22-audit/clinical.md) não constitui avaliação humana.

## Revisão com três tabelas

A versão de trabalho mantém as partições (Tabela 1), a estabilidade e as intervenções (Tabela 2) e a ablação por conjunto (Tabela 3). Os rótulos da ablação identificam a mudança de cada variante. As seções de métodos e resultados descrevem as configurações, as recusas e os erros de polaridade. A Figura 3 mostra a replicação do efeito da validação de grafia em cada modelo. A comparação absoluta entre modelos fica nos [resultados da replicação](../docs/resultado-segundo-modelo.md).

Os [trechos históricos](history/2026-12-20-layout-excerpts.tex) preservam as antigas Tabelas 2, 4 e 6 e o parágrafo de comparação para os testes. O corte é editorial, independente de significância estatística. O [CM](../experiments/2026-12-20-cm/README.md) é um diagnóstico retrospectivo separado do estudo principal.

## Versão científica congelada

**Referência para o layout.** A tag [`cbms-2027-famous-layout`](https://github.com/MaiconKevyn/general-health-agent/tree/cbms-2027-famous-layout/paper) preserva os dois fontes de [`6fe481a`](https://github.com/MaiconKevyn/general-health-agent/tree/6fe481a0c7d62e87fd00ef177be7e99402473a0b/paper). O PDF tem seis páginas Letter, duas colunas, fonte de 10 pt e margens sem números de linha. O texto e os resultados permanecem congelados. Os campos de autoria e afiliação continuam provisórios.

Ao preencher a autoria, compare os fontes com essa tag e verifique novamente a paginação. Os nomes e as afiliações podem alterar a altura do cabeçalho. Mantenha as tags anteriores para reconstruir o histórico.

### Histórico dos resultados

A tag [`cbms-2027-famous-final`](https://github.com/MaiconKevyn/general-health-agent/tree/cbms-2027-famous-final/paper) preserva a versão de seis páginas anterior à revisão da seção 5.4, com as 24 referências. O texto dessa tag difere do manuscrito de [`34d3e0c`](https://github.com/MaiconKevyn/general-health-agent/tree/34d3e0c5772694dfc7dd2c2708a30f42fbcc7eb8) apenas pela inclusão do identificador do commit na seção 5.5. Esse commit contém os protocolos, os desfechos derivados e os scripts de reprodução, inclusive [`research.rq3_tables`](../research/rq3_tables.py). O comando `python3 -m research.rq3_tables` reconstrói os intervalos pós-hoc sem API. Reexecutar o SQL exige os bancos e as previsões privadas.

Na [versão atual](main.tex), a seção 5.4 (*Ethics, data handling and API use*) descreve os dados, o contexto enviado à API da OpenAI, os limites dos filtros e o processamento local. A redação atual explicita a pendência de confirmação institucional. O PDF atual tem seis páginas, três tabelas, três figuras e 24 referências. A bibliografia permanece idêntica à da tag. A revisão de 22 de dezembro preserva os resultados históricos e acrescenta a extensão acima.

Para obter o **PDF e o ZIP atuais**, siga as [instruções de compilação](#como-compilar-e-usar-no-overleaf). Para recuperar os fontes do layout congelado e compará-los com a versão de trabalho, execute na raiz do repositório. O último comando mostra os cortes da revisão em relação à tag.

```bash
tag=cbms-2027-famous-layout
git fetch origin tag "$tag"
mkdir -p runs
git archive --format=zip --output="runs/$tag.zip" "$tag:paper" main.tex references.bib
git diff "$tag" -- paper/main.tex paper/references.bib
```

**Autoria.** Preencher nomes, afiliações e contatos com os dados confirmados. Preservar a tag histórica e recompilar para conferir as seis páginas após a alteração.

## Formato e histórico

A tag anterior [`cbms-2027-famous-scientific-freeze`](https://github.com/MaiconKevyn/general-health-agent/tree/cbms-2027-famous-scientific-freeze/paper) preserva o texto, a bibliografia e os resultados usados no artigo. Em relação à [versão 6451bfe](https://github.com/MaiconKevyn/general-health-agent/tree/6451bfe67086d8bde2cd107404352929eb7680cc/paper), a única alteração no manuscrito foi a primeira frase do resumo. Ela distingue a concordância repetida com a referência da repetição da mesma consulta SQL.

A versão atual preserva os resultados da tag anterior. Na etapa A, a Figura 1 separa os denominadores, a Figura 2 contrasta ganhos e perdas e a Figura 3 distingue os modelos por círculos e quadrados. Na versão congelada, as Tabelas 2 a 6 agrupavam configurações, painéis e comparações. Na etapa B, o resumo, o método e a discussão incorporam [intervalos pós-hoc e frações por esquema](../experiments/2026-12-20-rq3/README.md) calculados com os mesmos desfechos. A comparação de políticas de auditoria fica fora desta versão.

O [manuscrito em inglês](main.tex) segue o [modelo IEEE SPS v1.1 de 02/11/2026](https://www.overleaf.com/latex/templates/ieee-signal-processing-society-conference-and-workshop-template/xdqvgfmfghwj) escolhido para esta versão. A classe `ieeeconf` usa `IEEEtran` internamente. O comando `\documentclass[10pt]{ieeeconf}` segue o exemplo fornecido. Ele seleciona o modo padrão (`cameraready`), com duas colunas em papel Letter, autoria visível e sem numeração lateral de linhas. Na tag de layout, a única mudança no LaTeX em relação à [versão anterior](https://github.com/MaiconKevyn/general-health-agent/tree/8c2779af043d6abf5a6730ec3c1e11755c58d492/paper) foi remover a opção `singleanonymous`. A [orientação de submissão do CBMS](https://2027.cbms-conference.org/copia-di-journal-special-issue) pede duas colunas IEEE e revisão simples-cega.

O bloco `filecontents*` incorpora [a classe v1.1](https://github.com/Tallented-Code-bot/CS302-project/blob/d55e89a36d6df90cf9f1412e15414dfc6595dc79/src/ieeeconf.cls) sem modificações, com licença LPPL 1.3c conforme a página do modelo. O Solaris compila o texto em uma pasta isolada. O próprio LaTeX extrai `ieeeconf.cls` nessa pasta. Edite título, autoria e afiliações abaixo de `\documentclass[10pt]{ieeeconf}`. Importe o ZIP em um projeto vazio para evitar conflitos com outras versões de `ieeeconf.cls`.

O arquivo [references.bib](references.bib) é a fonte da bibliografia. As três figuras e as três tabelas permanecem em LaTeX. A [chamada do CBMS 2027](https://2027.cbms-conference.org/call-for-papers) pede PDF IEEE em duas colunas, revisão simples-cega com nomes e afiliações e discussão ética. O limite regular é de seis páginas, incluindo referências, com até duas adicionais pagas. A versão atual tem seis páginas e 24 referências. O [parecer científico](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/revisao-cientifica-cbms.md) documenta a revisão anterior.

A seção *Code and reproducibility* aponta para o [repositório público](https://github.com/MaiconKevyn/general-health-agent). A reconstrução das tabelas usa os desfechos derivados. Para executar as consultas novamente, siga as instruções de acesso aos bancos e às previsões de cada estudo. A cada mudança, siga o [procedimento de revisão do artigo](../AGENTS.md#artigo-do-cbms-em-toda-mudança).

O [parecer crítico da FAMOUS](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/parecer-famous-2027.md) avalia o texto de `ecb4146` e prioriza as mudanças antes da submissão. A revisão atual incorpora os dois cruzamentos exploratórios sem modificar os resultados congelados. O [commit a575eee](https://github.com/MaiconKevyn/general-health-agent/tree/a575eee783b72a4c5eaf8fb4491db917d85188f2) fixa os dados e o procedimento que antecedem a revisão. A [versão avaliada](https://github.com/MaiconKevyn/general-health-agent/tree/ecb4146ca762624c853179fa0cf6510823254060/paper) preserva o texto e a bibliografia anteriores.

O [segundo parecer simulado](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/parecer-famous-rq3.md) examina a [versão 147866b](https://github.com/MaiconKevyn/general-health-agent/tree/147866b6df1ed90c08c950b4fc6bf15a879a5df6/paper). A revisão final distingue acerto repetido de SQL idêntico no resumo e na seção 4.1. A seção 5.1 compara frequência dentro de cada grupo com a cobertura da auditoria e retoma o [exemplo sintético da introdução](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/guia-experimentos-cbms.md#exemplos-sintéticos-em-sqlite). O [commit 6ab7d8b](https://github.com/MaiconKevyn/general-health-agent/tree/6ab7d8b8ed89b703319a9f1cc47728f7ac547c48) reúne os dois pareceres com o código para verificar as análises retrospectivas. A distribuição detalhada por texto SQL, família e intervenção fica no segundo parecer.

A revisão de escrita científica sobre a [versão bafb90d](https://github.com/MaiconKevyn/general-health-agent/tree/bafb90d978033a67269775e60c754e6cc226e0cb/paper) preservou os estudos congelados. O resumo explicita o limiar numérico da RQ3. A seção 3.2 descreve como C.1 infere as colunas pela pergunta e a 3.4 separa a variação de EX entre rodadas das mudanças por pergunta. A seção 5.2 distingue os três [efeitos brutos de uma recusa no RS(10)](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/guia-experimentos-cbms.md#como-interpretar-o-saldo-de-abstenções). A conclusão relaciona a cobertura da auditoria, a normalização do avaliador e a comparação entre B.1 e B.2. Os comandos abaixo verificam as contagens e a pontuação a partir dos desfechos registrados.

## O que a revisão para a FAMOUS avalia

[*What Execution Accuracy Hides in Clinical Text-to-SQL*](main.tex) segue o [tema A da trilha](https://sites.google.com/unicz.it/famous-ieeecbms2027/), dedicado a falhas, resultados negativos e replicação. As [três perguntas](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/guia-experimentos-cbms.md#perguntas-da-famous-2027) organizam retrospectivamente os mesmos resultados. *Failure analysis and discussion* separa observações de hipóteses e propõe práticas de avaliação.

| Elemento atual | Evidência e interpretação |
|---|---|
| 1 · Partições | [Inventário](../experiments/2026-12-20-mini/metrics.csv) e [divisão externa](../experiments/2026-12-19-transfer/protocol.md). EX usa todas as respondíveis, inclusive as recusadas. |
| Métodos · Configurações | [Geração e recuperação](../healthbench/), [planejamento](../healthbench/planning.py), [combinação](../healthbench/combined.py) e [validação](../healthbench/grounding.py). B.2 é um ramo separado. |
| 2 · Estabilidade e intervenções | [Rodadas](../experiments/2026-12-20-variability/variation.csv), [trocas](../experiments/2026-12-20-variability/stability.csv), [cenários](../experiments/2026-12-20-robustness/scenarios.csv) e [sensibilidade](../experiments/2026-12-20-robustness/sensitivity.csv). A parte inferior usa 2.147 pares de R1 com igualdade integral inicial. Os cenários se sobrepõem. |
| Texto · Abstenção e polaridade | [Recusas e perdas de resposta](../experiments/2026-12-20-mini/metrics.csv) e [previsões binárias](../experiments/2026-12-19-semantic/boolean.csv). A análise de polaridade usa Luna R1. |
| 3 · Ablações | [C.3 inicial](../experiments/2026-12-19-c3/metrics.csv), [fatorial](../experiments/2026-12-19-c3/factorial.csv) e [transferência](../experiments/2026-12-19-transfer/metrics.csv). Percentuais arredondados a partir das contagens. |
| Arquivo · Modelos | [Métricas](../experiments/2026-12-20-mini/metrics.csv), [pares](../experiments/2026-12-20-mini/paired.csv) e [perdas](../experiments/2026-12-20-mini/transitions.csv). Os ganhos e perdas da antiga Tabela 6 comparam Mini D.1 com Luna D.1 R1. No desenvolvimento, o controle da validação é C.3r, uma nova geração. |
| Figura 1 · Acertos repetidos | [Cruzamento posterior](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/parecer-famous-2027.md#como-conferir-os-recortes) dos [desfechos por rodada](../experiments/2026-12-20-variability/outcomes.csv) com os [pares do primeiro SQL](../experiments/2026-12-20-robustness/pairs.csv). A usa 1.899 perguntas com três acertos. B divide as 126 divergências estritas em 102 acertos repetidos e 24 falhas posteriores. Ver [contagens](../experiments/2026-12-20-rq3/counts.csv) e [intervalos](../experiments/2026-12-20-rq3/intervals.csv). |
| Figura 2 · Ganhos e perdas | [Trocas de R2 para R3](../experiments/2026-12-20-variability/switches.csv) só nas respondíveis com Luna D.1. |
| Figura 3 · Efeito de D.1 | Intervalos por família para [Luna, três rodadas](../experiments/2026-12-20-variability/intervals.csv) e [Mini, uma rodada](../experiments/2026-12-20-mini/intervals.csv). Os intervalos de cada modelo medem a variação entre famílias. |

Os [testes da revisão](../tests/test_famous.py) conferem o desenho, as partições, os números reorganizados e as figuras. Os testes conferem os resultados mantidos e verificam os painéis retirados na cópia histórica. Os testes das tabelas substituídas em `test_manuscript.py`, `test_d1.py` e `test_external_d1.py` conferem o manuscrito arquivado. Os [testes adicionais](../tests/test_paper_rq3.py) conferem o cruzamento de acertos e intervenções, as inversões booleanas e as transições de recusa entre B.1 e B.2 com RS(10). O [guia](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/guia-experimentos-cbms.md#quando-acertos-repetidos-divergem) traz as populações, os critérios e dois exemplos sintéticos reproduzíveis.

A RQ3 abre os resultados. O resumo e a Figura 1 destacam os acertos repetidos. As referências novas incluem [SpotIt](https://proceedings.iclr.cc/paper_files/paper/2026/hash/70e692da44c19710386648694e2b899b-Abstract-Conference.html), [SCARE](https://proceedings.mlr.press/v297/lee26b.html), [SQLStructEval](https://aclanthology.org/2026.findings-aacl.122/) e a [auditoria de anotações](https://arxiv.org/abs/2601.08778). Os resultados dessa auditoria sobre Spider 2.0-Snow não foram extrapolados para Spider 1.0.

## Como manter o texto sincronizado

A cópia de edição fica no Solaris. A cópia no repositório serve para revisão e reprodução. Não há sincronização automática. Antes de editar, confira eventuais alterações no Solaris e no repositório. Em caso de diferença, reconcilie as versões antes de continuar. Preserve as edições manuais e confira o texto novamente depois de salvar.

```bash
solaris="$HOME/Library/Mobile Documents/com~apple~CloudDocs/Solaris/Papers/Towards Database-Agnostic Text-to-SQL Agents for Healthcare: Evaluating Dynamic Value Linking, Structured Planning and Reliable Abstention"
diff -u paper/main.tex "$solaris/main.tex"
diff -u paper/references.bib "$solaris/references.bib"
python3 -m research.tables --study experiments/2026-12-19-c3
python3 -m research.d1_tables
python3 -m research.transfer_tables
python3 -m research.external_d1_tables
python3 -m research.d1_recheck_tables
python3 -m research.semantic_tables
python3 -m research.robust_tables
python3 -m research.variability_tables
python3 -m research.rq3_tables
python3 -m research.audit_tables
python3 -m research.persistence_tables
.venv/bin/python -m pytest -q tests/test_audit.py
python3 -m research.mini_tables
.venv/bin/python -m pytest -q tests/test_robustness.py tests/test_variability.py tests/test_paper_project.py tests/test_famous.py tests/test_paper_rq3.py tests/test_rq3_tables.py tests/test_mini.py
.venv/bin/python -m pytest -q tests/test_semantic.py tests/test_d1_recheck.py tests/test_external_d1.py tests/test_manuscript.py tests/test_c3_diagnosis.py tests/test_d1.py
```

## Como compilar e usar no Overleaf

Mantenha `main.tex` e `references.bib` na mesma pasta no Solaris, no repositório e no Overleaf. O Solaris 0.4.70 ou posterior leva os dois arquivos para a pasta de compilação. O manuscrito usa `\bibliography{references}` com o estilo `IEEEtran`. Edite as referências somente em `references.bib` e sincronize os dois arquivos após cada alteração.

Com Tectonic no PATH, [o script](build.py) verifica a compilação com BibTeX e a ordem das citações. Ele gera `runs/paper-build/main.pdf` e `runs/paper-build/overleaf.zip` sem reescrever os arquivos de origem. O `.bbl` gerado fica apenas na pasta temporária.

```bash
python3 paper/build.py --out runs/paper-build
cmp paper/main.tex "$solaris/main.tex"
cmp paper/references.bib "$solaris/references.bib"
```

A primeira compilação pode baixar os arquivos da distribuição TeX. PDF e ZIP ficam fora do Git. Para importar no Overleaf, envie o ZIP como projeto, mantenha `main.tex` na raiz e use XeLaTeX com BibTeX. Confira se o PDF tem seis páginas, 24 referências e margens sem números de linha.

## Histórico das onze tabelas

A numeração a seguir pertence à [versão anterior à FAMOUS](history/2026-12-20-mini.tex), preservada integralmente a partir de `bc20304`. Use esta seção ao consultar os relatórios originais.

A Tabela XI compara o GPT-5.4 mini com a primeira rodada do Luna nas cinco partições. Ver [resultados](../docs/resultado-segundo-modelo.md), [EX e abstenção](../experiments/2026-12-20-mini/metrics.csv), [pares](../experiments/2026-12-20-mini/paired.csv), [transições](../experiments/2026-12-20-mini/transitions.csv) e [uso](../experiments/2026-12-20-mini/usage.csv). Os [intervalos clínicos](../experiments/2026-12-20-mini/intervals.csv) usam a média por pergunta das três rodadas do Luna. As Tabelas I a X continuam descrevendo somente o Luna. A [versão anterior](https://github.com/MaiconKevyn/general-health-agent/blob/8a2f303c602d5904279208d2592e4b58c6ef7a4a/paper/main.tex) preserva a revisão prévia.

A [revisão clínica CR-1](../experiments/2026-12-20-clinical-review/protocol.md) é trabalho futuro. O artigo não apresenta pareceres humanos. Os 11 contraexemplos da seleção de 66 casos correspondem à sondagem inicial, anterior à ampliação do teste.

A Tabela VIII descreve somente a [auditoria semântica inicial](../experiments/2026-12-19-semantic/README.md). Consulte os [casos](../experiments/2026-12-19-semantic/cases.csv), os [rótulos](../experiments/2026-12-19-semantic/review.tsv), os [testes](../tests/test_semantic.py) e a [versão arquivada](history/2026-12-19-semantic.tex). Os denominadores de FN e FP excluem resultados sem previsão binária.

A Tabela X e o resumo de variabilidade usam as [métricas de três rodadas](../experiments/2026-12-20-variability/metrics.csv), os [desvios entre rodadas](../experiments/2026-12-20-variability/variation.csv), a [estabilidade por pergunta](../experiments/2026-12-20-variability/stability.csv) e os [intervalos por família](../experiments/2026-12-20-variability/intervals.csv). R1 mantém os resultados das Tabelas V e VII. No estudo original essas rodadas não entraram nos testes contrafactuais. A extensão de 22 de dezembro avalia R2 e R3 separadamente. Veja o [protocolo de reprodução](../experiments/2026-12-20-variability/README.md).

A Tabela IX descreve a [extensão com oito cenários](../experiments/2026-12-20-robustness/README.md). Cada cenário usa [scenarios.csv](../experiments/2026-12-20-robustness/scenarios.csv). As uniões usam [summary.csv](../experiments/2026-12-20-robustness/summary.csv) e [sensitivity.csv](../experiments/2026-12-20-robustness/sensitivity.csv). A seleção anterior está contida na nova execução. Não somar os dois estudos nem alterar a EX.

A Tabela VII mantém as contagens da primeira rodada de D.1. Os ganhos e perdas foram verificados na [repetição](../experiments/2026-12-19-d1-recheck/reproduced/paired.csv). A [análise dos campos e resultados anteriores à correção](../experiments/2026-12-19-d1-recheck/fields.csv) e as [reexecuções das consultas editadas](../experiments/2026-12-19-d1-recheck/edits.csv) fundamentam a interpretação. A [versão anterior à repetição](history/2026-12-19-d1-transfer.tex) preserva a análise original.

A seção de transferência e a Tabela VI usam as [métricas externas](../experiments/2026-12-19-transfer/metrics.csv), os [contrastes pareados e intervalos](../experiments/2026-12-19-transfer/paired.csv) e os [recortes por família](../experiments/2026-12-19-transfer/templates.csv). A verificação de `python3 -m research.transfer_tables` é independente da de `research.tables`. O [protocolo](../experiments/2026-12-19-transfer/protocol.md) antecede as chamadas. O [relatório](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/resultados-transferencia.md) separa os novos resultados do desenvolvimento.

### Experimentos de desenvolvimento

| Trecho | Evidência |
|---|---|
| Tabela VII, resumo e discussão | [EX externa por modo](../experiments/2026-12-19-d1-transfer/metrics.csv), [intervalos e famílias](../experiments/2026-12-19-d1-transfer/paired.csv), [atividade do validador](../experiments/2026-12-19-d1-transfer/validation.csv), [reexecução das falhas](../experiments/2026-12-19-d1-transfer/replay.csv) e [verificação do formato de ano](../experiments/2026-12-19-d1-transfer/year_pairs.csv). O modo Preserve altera o avaliador das previsões. |
| Tabela V e resumo de D.1 | [EX e RS](../experiments/2026-12-19-d1/metrics.csv), [alterações e tempos](../experiments/2026-12-19-d1/validation.csv), [famílias](../experiments/2026-12-19-d1/clinical_bootstrap.csv), [campos alterados](../experiments/2026-12-19-d1/fields.csv) e [controle retrospectivo](../experiments/2026-12-19-d1/nocase.csv). Uma geração compartilhada por C.3r e D.1. |
| Tabelas I e III | [Métricas por conjunto](../experiments/2026-12-19-c3/metrics.csv) com percentuais calculados a partir das contagens sem arredondamento intermediário |
| Tabela II, ganhos e regressões | [Pares](../experiments/2026-12-19-c3/paired.csv) e [decisões originais](../experiments/2026-12-19-c3/outcomes.csv) por conjunto e ordinal |
| Sobreposição dos acertos de B, B.1, B.2, C.1, C.2 e C.3 | [Padrões pareados](../experiments/2026-12-19-c3/patterns.csv) |
| Análise posterior de um banco do BIRD | [Resultados por banco](../experiments/2026-12-19-c3/by_database.csv), filtrando `thrombosis_prediction` em B.1 e C.3 |
| Perguntas com e sem candidatos | [Análise de B](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/resultado-baseline-b.md) |
| Booleanos, projeção e medidas por período | [Recortes da ablação](../experiments/2026-12-19-c1/clinical-subsets.csv) e [Análise retrospectiva de B.2](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/resultado-baseline-b2.md) |
| Método C.1 e comparação de projeção | [Prompt](../healthbench/projection.py), [protocolo](../experiments/2026-12-19-c1/protocol.md), [recortes](../experiments/2026-12-19-c1/clinical-subsets.csv) e [largura observada](../experiments/2026-12-19-c1/projection-width.csv). Os números sobre a largura de C.1 usam o estudo anterior, com contraste C.1 menos B.1. |
| Diagnóstico histórico de C.2 | [Diagnóstico por variante](../experiments/2026-12-19-c2/ranking.csv), [subconjuntos de EHRSQL](../experiments/2026-12-19-c2/clinical-subsets.csv), [protocolo](../experiments/2026-12-19-c2/protocol.md) e [instrução de ranking](../healthbench/ranking.py). Os ganhos e perdas do suplemento comparam C.2 com B.1. |
| Tabela IV e resultados de C.3 | [Diagnóstico das sete variantes](../experiments/2026-12-19-c3/ranking.csv) e [recortes clínicos](../experiments/2026-12-19-c3/clinical-subsets.csv). Os ganhos e perdas deste segundo arquivo comparam C.3 com B.1. |
| Interação entre os blocos | [Composição](../healthbench/combined.py), [protocolo](../experiments/2026-12-19-c3/protocol.md) e [contrastes fatoriais](../experiments/2026-12-19-c3/factorial.csv). A linha de EHRSQL com `answerable=1` corresponde à EX clínica. |
| Discussão, erros residuais de B.1 | [Classificação](../docs/diagnostico-baseline-b1/grupos.csv), [intervenções](../docs/diagnostico-baseline-b1/intervencoes.csv) e [método retrospectivo](../docs/diagnostico-baseline-b1/README.md). A combinação de medida e empates em todas as consultas executadas usa a linha `rank_metric_all`. |
| Discussão, erros residuais de C.3 | [Grupos](../docs/diagnostico-baseline-c3/grupos.csv), [recortes](../docs/diagnostico-baseline-c3/recortes.csv), [testes locais](../docs/diagnostico-baseline-c3/intervencoes.csv) e [revisão](../docs/diagnostico-baseline-c3/revisao.md). As sondagens são posteriores à geração. |
| Versões, reexecução e divergência de timeout | [Primeiro estudo](../experiments/2026-12-19/README.md), [ablação de planejamento](../experiments/2026-12-19-b1/README.md), [protocolo de C.1](../experiments/2026-12-19-c1/README.md), [estudo de ranking](../experiments/2026-12-19-c2/README.md) e [manifesto com sete variantes](../experiments/2026-12-19-c3/manifest.json) |

Os [testes do manuscrito](../tests/test_manuscript.py), os [testes de D.1](../tests/test_d1.py) e os [testes externos de D.1](../tests/test_external_d1.py) cobrem as sete primeiras tabelas. Para as demais, execute também os testes de semântica, robustez e variabilidade acima. Os [testes do projeto](../tests/test_paper_project.py) verificam as citações e o contraste direto B.2 menos B.1. As frases, os recortes exploratórios e a fidelidade das referências precisam de revisão humana. Ao incorporar novas rodadas, atualize também os testes, a origem de cada resultado e as seções que citam números. Mantenha a distinção entre resultados medidos e planos futuros.

A [versão anterior ao diagnóstico](history/2026-12-19-c3.tex) preserva o manuscrito do estudo congelado. Para validar os hashes históricos de C.3 com a versão atual do artigo, use o comando a seguir na raiz.

```bash
sed 's|  paper/main.tex$|  paper/history/2026-12-19-c3.tex|' experiments/2026-12-19-c3/supplements.sha256 | shasum -a 256 -c -
```

O [manuscrito congelado com D.1](history/2026-12-19-d1.tex) preserva a versão de seis páginas da rodada. O [diagnóstico anterior a D.1](history/2026-12-19-diagnostico-c3.tex) conserva a versão da análise dos erros de C.3. Os [testes de D.1](../tests/test_d1.py) verificam também a quinta tabela.

```bash
sed -e 's|  paper/main.tex$|  paper/history/2026-12-19-diagnostico-c3.tex|' -e 's|  tests/test_manuscript.py$|  paper/history/2026-12-19-c3-tests.py.txt|' docs/diagnostico-baseline-c3/SHA256SUMS | shasum -a 256 -c -
```

A [versão anterior à aplicação externa do D.1](history/2026-12-19-transfer.tex) e a [versão com a Tabela VII](history/2026-12-19-d1-transfer.tex) foram preservadas. O texto de decisão de desenvolvimento e o teste antigo de C.3 foram recuperados do pacote original e verificados pelos hashes históricos. Os dois manifestos de D.1 incluem hashes dos arquivos de teste anteriores à reorganização. O bloco abaixo usa o Git para ler somente aqueles dois arquivos históricos em uma pasta temporária. Verifica todos os demais arquivos nas cópias locais indicadas, sem alterar os manifestos nem o checkout.

```bash
(
  set -e
  anterior=$(mktemp -d)
  git archive bc20304531e45cdf11458896d352fd49493baf07 tests/test_d1.py tests/test_external_d1.py | tar -x -C "$anterior"
  for estudo in 2026-12-19-d1 2026-12-19-d1-transfer; do
    sed -e "s|  tests/|  $anterior/tests/|" \
        -e 's|  docs/decisao-cbms.md$|  docs/history/2026-12-19-d1-decisao-cbms.md|' \
        "experiments/$estudo/supplements.sha256" | shasum -a 256 -c -
  done
  rm "$anterior/tests/test_d1.py" "$anterior/tests/test_external_d1.py"
  rmdir "$anterior/tests" "$anterior"
)
```

## Conferência antes do envio

- Seguir os [critérios de parada e avaliação externa](../docs/decisao-cbms.md). Manter a adjudicação clínica independente como trabalho futuro.
- Confirmar autoria, ordem, afiliações e contatos. Substituir o marcador de rascunho apenas com dados confirmados.
- Conferir os termos de uso dos dados, o envio de contexto ao provedor e a declaração de assistência de IA. A seção 5.4 descreve o procedimento técnico. A [chamada do CBMS](https://2027.cbms-conference.org/call-for-papers) também pede que os autores expliquem o enquadramento ético do estudo. A retirada da nota provisória não resolve esse requisito.
- A ablação de B.1 foi executada depois de B.2. As falhas observadas em B.1 orientaram a formulação de C.1 e C.2. C.3 reúne os blocos de C.1 e C.2 sobre B.1, na ordem projeção e ranking. Uma única ordem foi testada. Preservar o caráter exploratório dessa análise.
- Conferir referências, formato, paginação e requisitos vigentes antes de submeter.
