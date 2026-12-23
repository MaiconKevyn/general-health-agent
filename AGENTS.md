# Instruções do General Health Agent

When a user message starts with `/make-mr`, use the personal `make-mr` skill and treat the rest of the message as the author's notes for the merge request description.

## Objetivo e critérios de aceitação

Desenvolver um agente de Text-to-SQL capaz de se adaptar a bancos de saúde desconhecidos com mínima configuração humana. Dada uma pergunta e uma fonte autorizada, descobrir o esquema, os valores e as relações pertinentes, produzir SQL e linhas ou se abster. O agente é experimental e não foi validado para decisões assistenciais.

- **Generalização.** Não codifique regras por hospital, tabela, valor ou benchmark no agente. Isole autorização, dialeto, relógio, acesso e normalização em adaptadores e avaliadores. O agente de referência usa SQLite. O SIHRD9 usa um adaptador DuckDB com escopo próprio. Nunca passe gabaritos, IDs, famílias, dicas do avaliador ou resultados de avaliação à geração, à indução ou à revisão.
- **Proveniência.** Distinga esquema declarado, perfil e relações observados, descrições induzidas e documentação externa autorizada. Identifique a origem de cada afirmação. Um padrão de datas não define uma convenção institucional. Quando faltar evidência, preserve a opção de abstenção. Registre toda intervenção humana na conexão de uma nova fonte.
- **Modularidade.** Separe introspecção e recuperação (`healthbench/linking/`), geração, revisão, validação local (`grounding.py`), execução em leitura (`database.py`) e avaliação. Preserve limites de execução, escopo e isolamento de catálogos por fotografia e condição.
- **Comparabilidade.** D.1 está congelado e valida a grafia na única geração de C.3. H.10 sem documentação é candidata. H.14 é controle de revisão e permanece como referência do protocolo P9.1. Preserve históricos, prompts, hashes e definições. Dê outro identificador e protocolo a mudanças de contexto, fontes, formato, modelo, número de chamadas ou métrica. Teste o comportamento em esquemas diferentes.
- **Evidência.** Compare por pergunta e conjunto. Relate ganhos, perdas, recusas, falhas e custo. Distinga execução, concordância com a referência, equivalência semântica e validade clínica. Identifique hipóteses, simulações, reuso e medições. Nunca apresente correção orientada pelo gabarito como melhoria medida.
- **Entrega.** Toda mudança inclui testes pertinentes, revisão do README, do [guia do CBMS](docs/guia-experimentos-cbms.md), do [plano experimental](docs/plano-cientifico-paper-2.md) e do manuscrito principal, commit, push e verificação remota.

## Painel do projeto durante o desenvolvimento

**Escopo fechado do Paper 2.** Usar os [17 contrastes](experiments/ablation/v2/contrasts.csv) e os quatro controles CPT.NI, CPT.NONE, CPT.NOVAL e CPT.NOGROUND. Uma amostra fixa de 100 perguntas por conjunto, incluindo SIHRD9, uma passagem por condição aplicável com Luna. O catálogo histórico de variantes continua disponível.

**Desenvolvimento contínuo do agente.** A [trilha exploratória](healthbench_lab/README.md) segue em paralelo. Manter os módulos novos fora do manifesto congelado de `healthbench/`. Isolar condições, caches, protocolos, custos e resultados. Uma hipótese pode avançar em código e testes sintéticos sem alterar o artigo ou a matriz científica. Coleta real requer autorização específica.

**Painel ativo no Solaris** — `$HOME/Library/Mobile Documents/com~apple~CloudDocs/Solaris/General Agent/04 - Painel do agente.html`

- Antes de trabalhar, confira a etapa atual na aba Projeto, o GOAL, o [diário](docs/plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2) e o [HTML versionado](docs/painel-agente.html). Compare as cópias e preserve edições concorrentes.
- Atualize o painel **durante a tarefa**, ao iniciar uma etapa, obter evidência conferida, encontrar um bloqueio ou fechar uma decisão. Não espere o commit final. Em `stages`, registre o que está em análise, o que já foi feito, a conclusão e uma única próxima decisão até encerrar o ciclo. Check verde em Projeto exige conclusão justificada, inclusive negativa. Mantenha implementação, execução e evidência científica separadas. Não use telemetria individual como progresso.
- A cada marco científico, edite apenas o estado e o texto necessários na versão pública e execute `python3 -S -m research.panel_sync` e `python3 -S -m research.panel_sync --check`. O utilitário incorpora os CSV públicos, calcula a cobertura, preserva a captura privada local e recusa diferenças manuais não conciliadas. `--previews` valida as seis abas e gera as prévias a partir do HTML público com Node e Playwright. Se o Solaris estiver indisponível, mantenha o HTML público atualizado e relate a pendência. A opção “Atualizar projeto a cada 60 s” recarrega a aba Projeto aberta no navegador. A execução integral e seus contadores são separados.
- Registre a decisão científica no diário e sua consequência no GOAL, mantendo as referências da aba Técnicas alinhadas aos trabalhos originais e aos manuscritos em `$HOME/Library/Mobile Documents/com~apple~CloudDocs/Solaris/Papers`. Identifique técnica publicada, adaptação local e limite do resultado. Evite duplicar estados e contagens em guias. Revisar documentação e artigo não exige reescrevê-los quando o contrato e os resultados não mudaram. Para manutenção interna sem efeito científico, registre os testes junto ao código. Confira o painel com `python -m pytest -q tests/test_trace_preview.py`, valide suas abas e atualize as prévias afetadas no Solaris. Nunca publique capturas privadas ou dados brutos.

## Prioridade científica e controle de escopo

O [protocolo ativo](experiments/ablation/components/README.md) usa Luna e a mesma amostra fixa de 100 perguntas em cada um dos seis conjuntos, inclusive SIHRD9, com uma passagem por condição aplicável. Antes de qualquer nova coleta, confira `python3 -S -m research.component_ablation`. A P9.1 e os totais integrais abaixo são históricos e não ampliam o escopo da amostra.

A [ablação v2](experiments/ablation/v2/README.md) tem 42 condições, incluindo 16 centrais. Use a direção e as populações de [contrasts.csv](experiments/ablation/v2/contrasts.csv). A origem do conhecimento (RQ3) e a transferência sem documentação (RQ5) são prioritárias. RQ1, RQ2 e RQ4 investigam os mecanismos. Mantenha a v1 como histórico.

- Ao sugerir próximos passos, registre-os na mesma tarefa no [diário de decisões do Paper 2](docs/plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2). Identifique a pergunta de pesquisa, hipótese, comparação, dados, critério de decisão, custo previsto e estado. Após a medição, vincule o relatório, registre a decisão e atualize o manuscrito no Solaris e no Git. Uma proposta registrada não autoriza coleta.

- Remova a fonte antes de criar catálogo, índice, rascunho e revisão. Preserve as dependências de geração. Nos três EHR sem documentação, H.14 completa já é o braço sem documentação. Não duplique essas observações nem trate células inaplicáveis como erro.
- As 600 perguntas e o complemento de 6.075 pertencem a conjuntos já explorados. Para confirmar transferência, preserve um esquema e famílias inéditos, congele o método antes de conhecer os resultados e mantenha a referência independente.
- O plano não autoriza coleta. Se a tarefa for apenas editorial ou de planejamento, limite-se a ler artefatos, conferir contratos e compilar o manuscrito. Não rode simulações, consultas, geração ou nova pontuação quando o usuário excluir experimentos. Para coleta real, obtenha autorização para dados, modelo, escopo e orçamento. A estimativa de R1 não cobre a v2.

Com o [ambiente do executor](experiments/ablation/runner-r1.md#preparação-e-simulação), confira o tamanho da seleção prioritária de nove condições ou do grupo de 16 sem iniciar coleta.

```bash
python -m research.paper2 plan --variants c3 d1 h7 h8 h10 h10_nodoc h14 h14_nodoc h14_noind
python -m research.paper2 plan --group core
```

## Ambiente e testes

Execute os blocos na raiz, em macOS ou Linux, com Python 3.12+ (referência 3.14.6), Git e curl. Reutilize `.venv` se já existir. O arquivo de D.1 inclui o ambiente congelado e SQLGlot.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-d1.txt
python -m pip install duckdb==1.5.5 PyYAML==6.0.3  # adaptador SIHRD9 e testes do projeto
python -m pytest -q -m "not integration"
python -m pytest -q tests/test_d1.py::test_same_call_with_local_value_validation
```

O teste específico usa SQLite sintético e um cliente simulado. Para testar integrações, confirme os termos dos dados e prepare os arquivos públicos. A transferência usa preparação própria, descrita [no protocolo externo](experiments/2026-12-19-transfer/README.md).

```bash
python -m healthbench.prepare
python -m pytest -q -rs
```

Os testes não exigem geração paga. Confira os motivos de testes pulados. Para mudanças Python, rode também `ruff check healthbench healthbench_lab research tests` e `ruff format --check healthbench healthbench_lab research tests` com Ruff instalado como ferramenta de desenvolvimento. Evite reformatar fontes congeladas sem versionar a mudança.

## Perguntas ao agente

Os comandos abaixo chamam o provedor e podem gerar custo. Configure `OPENAI_API_KEY` no ambiente ou em `.env` local conforme `.env.example`. Não sobrescreva um `.env` existente. O modelo de referência é `gpt-6-luna`. Registre uma troca explícita via `--model`. Pergunta, esquema, relógio opcional e, conforme a variante, valores candidatos saem do computador. Use apenas dados autorizados. Os filtros não garantem anonimização.

```bash
db=data/raw/spider_data/database/concert_singer/concert_singer.sqlite
python -m healthbench.ask "$db" "Quantos cantores estão cadastrados?" --variant a
python -m healthbench.d1 ask "$db" "Quantos cantores são da França?" --model gpt-6-luna
```

O exemplo usa um banco instalado por `healthbench.prepare`. Substitua o caminho e a pergunta para testar outro SQLite. `healthbench.ask` aceita `a b b1 b2 c1 c2 c3`. D.1 tem comando próprio. Confira `status` (`executed` ou `abstained`), `sql` e `rows` quando houver execução. D.1 também retorna `raw_sql` e `grounding`. Não interprete resultado vazio ou NULL automaticamente como “não”.

## Avaliação e reprodução

### Conferir os resultados já publicados

Sem baixar bancos, instalar SDK ou usar chave, execute na raiz. Os verificadores reconstroem tabelas a partir dos artefatos congelados. Não reexecutam as consultas.

```bash
python3 -m research.tables
python3 -m research.tables --study experiments/2026-12-19-c3
python3 -m research.d1_tables
python3 -m research.transfer_tables
python3 -m research.external_d1_tables
python3 -m research.d1_recheck_tables
python3 -m research.semantic_tables
python3 -m research.robust_tables
python3 -m research.variability_tables
python3 -m research.mini_tables
```

### Testar o fluxo C.3 e D.1 em nove perguntas

Após preparar os bancos, use uma pasta inédita. O exemplo seleciona três itens de cada conjunto (Spider, BIRD Mini-Dev e EHRSQL 2024). Apenas `healthbench.run run` chama o modelo. Interrompa em caso de erro na auditoria. Use as mesmas opções e a mesma pasta para retomar o lote.

```bash
mkdir -p runs
root=$(mktemp -d runs/smoke-d1.XXXXXXXX)
raw="$root/baseline-d1-raw"
out="$root/baseline-d1"
python -m healthbench.run audit --limit 3 --out "$raw" &&
python -m healthbench.run run --variant c3 --limit 3 --workers 2 --model gpt-6-luna --out "$raw" &&
python -m healthbench.d1 validate --source "$raw" --out "$out" &&
python -m healthbench.score --out "$raw" --workers 2 &&
python -m healthbench.score --out "$out" --workers 2 &&
python -m healthbench.report --out "$out"
```

Confira `summary.json` e `cases.csv` de cada pasta e `report.html` local. Para reavaliar previsões completas existentes, comece em `validate` apontando `raw` para C.3 e `out` para um destino novo. Preserve os resultados originais ao repetir a pontuação. O recorte de nove perguntas verifica integração e não estima acurácia.

### Medir uma variante

Para o projeto atual, siga o [plano do CBMS](docs/plano-cientifico-paper-2.md#plano-de-experimentos-para-o-cbms-2027) e o [executor v2](experiments/ablation/v2/README.md). A verificação em nove perguntas acima cobre apenas o fluxo C.3 e D.1. Use os protocolos históricos abaixo quando reproduzir essas condições.

1. Antes de medir, registre commit, dependências, dados, hashes, partições, parâmetros, hipóteses, controle e critérios em `experiments/<estudo>`. Use pastas inéditas em `runs/`. Audite as referências antes de gerar. Não edite protocolos, resultados ou hashes históricos para fazer um teste passar.
2. Para o lote completo e o relatório pareado, siga [D.1 em desenvolvimento](experiments/2026-12-19-d1/README.md). Para eICU e MIMIC-III, siga [transferência](experiments/2026-12-19-transfer/README.md) e [D.1 externo](experiments/2026-12-19-d1-transfer/README.md). Use a mesma geração para C.3, D.1 e controle simples. Não misture a normalização original com a sensibilidade à caixa.
3. Confira alinhamento dos IDs e completude. Informe EX como acertos de execução sobre respondíveis, com abstenções indevidas no denominador. Nas irrespondíveis, informe recusas corretas e tentativas. Registre falhas, cobertura, custos, latência, variação e limitações. Analise perdas, falsos negativos, tempo e coincidências conforme a [auditoria semântica](experiments/2026-12-19-semantic/README.md).
4. Preserve resultados derivados sem conteúdo clínico, comandos e evidências reproduzíveis. Atualize `README.md`, o guia e a documentação do estudo. Não declare um resultado como reproduzido se apenas conferiu tabelas.

## Artigo do CBMS em toda mudança

O artigo principal é **Towards Self-Adapting Text-to-SQL Agents for Healthcare — Autonomous Schema Discovery, Semantic Grounding and Cross-Database Generalization**. Edite o original no Solaris e mantenha o [espelho do Git](paper/generalization/main.tex) sincronizado. Consulte o [guia do manuscrito](paper/generalization/README.md). Preserve os outros manuscritos e seus arquivos de reprodução.

```bash
solaris="$HOME/Library/Mobile Documents/com~apple~CloudDocs/Solaris/Papers/Towards Self-Adapting Text-to-SQL Agents for Healthcare — Autonomous Schema Discovery, Semantic Grounding and Cross-Database Generalization"
paper=paper/generalization
for file in main.tex references.bib; do
  git diff HEAD -- "$paper/$file"
  diff -u "$paper/$file" "$solaris/$file"
done
```

- Antes de editar, compare os dois arquivos com a última versão do Git, reconcilie diferenças e preserve edições manuais. Revise o texto integral a cada mudança, inclusive efeitos sobre a reprodução. Atualize resumo, método, tabelas, discussão, limitações, ética e conclusão conforme necessário. Registre na entrega a justificativa se o texto permanecer igual.
- Mantenha separados resultados históricos, protocolo proposto e medições novas. Só incorpore resultados com fontes verificadas. Não preencha autoria, aprovação institucional ou avaliação independente por suposição.
- Após editar, sincronize o par `main.tex` e `references.bib` entre as duas pastas e confira com `cmp`. Sem acesso ao Solaris, atualize o espelho e informe a pendência. Preserve o formato IEEE em duas colunas, `\bibliography{references}` e o estilo `IEEEtran`. Edite referências apenas no BibTeX. Não incorpore o `.bbl`.
- Execute os testes do guia e, com Tectonic disponível, compile o artigo selecionado explicitamente. Confira citações, paginação, legibilidade e o conteúdo do ZIP.

```bash
python3 paper/build.py --paper generalization --out runs/paper-generalization
cmp "$paper/main.tex" "$solaris/main.tex"
cmp "$paper/references.bib" "$solaris/references.bib"
```

## Commit e push obrigatórios

Ao concluir cada mudança, faça commit e push para `main` por padrão, salvo orientação explícita diferente do usuário. Não deixe mudanças concluídas somente no computador.

1. Verifique `git status -sb`, a branch atual, o destino de `origin` e `git fetch origin`. Preserve trabalho concorrente, resolva divergências sem apagar histórico e nunca force o push.
2. Revise os arquivos e selecione explicitamente os da tarefa com `git add -- <caminhos>`. O repositório é público. Não publique credenciais, `.env`, dados brutos, bancos, logs, perguntas reais, previsões, planos de consulta, relatórios privados ou conteúdo identificável. Preserve `data/` e `runs/` fora do Git. Revise licenças e privacidade dos derivados.
3. Na `main`, após os testes e a revisão do artigo, confira o diff e publique com uma mensagem específica. Adapte a mensagem e a branch se necessário.

```bash
git diff --cached --stat
git diff --cached --check
git diff --cached
git commit -m "Descreva a mudança e sua finalidade"
git push -u origin main
git status -sb
git rev-parse HEAD
git ls-remote origin refs/heads/main
```

Confirme que o SHA remoto coincide com o local. Informe o commit, o destino, os testes e as pendências. Se o envio falhar, preserve o commit e relate o motivo. Nunca declare um push sem verificá-lo.
