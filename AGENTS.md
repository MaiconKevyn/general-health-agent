# Instruções do General Health Agent

When a user message starts with `/make-mr`, use the personal `make-mr` skill and treat the rest of the message as the author's notes for the merge request description.

## Objetivo e critérios de aceitação

Construir e avaliar um agente de Text-to-SQL que receba uma pergunta e um banco SQLite autorizado, descubra o esquema e os valores relevantes em tempo de execução e devolva SQL e linhas ou uma abstenção. O foco é a transferência entre esquemas clínicos. O projeto é experimental e não foi validado para decisões assistenciais.

- **Generalização.** Mantenha o agente independente de tabelas, valores, hospitais e benchmarks específicos. Regras dos conjuntos, relógio e normalização pertencem aos adaptadores e avaliadores. Nunca forneça gabaritos, IDs de casos, famílias ou resultados do avaliador à geração.
- **Modularidade.** Separe introspecção e recuperação (`healthbench/linking/`), geração, validação local (`grounding.py`), execução em leitura (`database.py`) e avaliação. Preserve os limites de execução e a possibilidade de abstenção.
- **Comparabilidade.** D.1 está congelado. Usa a única geração de C.3 e valida a grafia de literais localmente. Preserve os baselines e atribua outro nome e protocolo a mudanças de prompt, contexto, formato, modelo, número de chamadas ou métrica. Teste o comportamento em esquemas diferentes.
- **Evidência.** Compare por pergunta e por conjunto. Relate ganhos e perdas, inclusive efeitos negativos e custo. Distinga execução correta, abstenção e equivalência semântica. Marque hipóteses, simulações, replay e novas medições. Nunca apresente uma correção guiada pelo gabarito como melhoria medida do agente.
- **Entrega.** Toda mudança inclui testes pertinentes, revisão do README, do [guia do CBMS](docs/guia-experimentos-cbms.md) e do artigo, commit, push e verificação remota.

## Ambiente e testes

Execute os blocos na raiz, em macOS ou Linux, com Python 3.12+ (referência 3.14.6), Git e curl. Reutilize `.venv` se já existir. O arquivo de D.1 inclui o ambiente congelado e SQLGlot.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-d1.txt
python -m pytest -q -m "not integration"
python -m pytest -q tests/test_d1.py::test_same_call_with_local_value_validation
```

O teste específico usa SQLite sintético e um cliente simulado. Para testar integrações, confirme os termos dos dados e prepare os arquivos públicos. A transferência usa preparação própria, descrita [no protocolo externo](experiments/2026-12-19-transfer/README.md).

```bash
python -m healthbench.prepare
python -m pytest -q -rs
```

Os testes não exigem geração paga. Confira os motivos de testes pulados. Para mudanças Python, rode também `ruff check healthbench research tests` e `ruff format --check healthbench research tests` com Ruff instalado como ferramenta de desenvolvimento. Evite reformatar fontes congeladas sem versionar a mudança.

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

1. Antes de medir, registre commit, dependências, dados, hashes, partições, parâmetros, hipóteses, controle e critérios em `experiments/<estudo>`. Use pastas inéditas em `runs/`. Audite as referências antes de gerar. Não edite protocolos, resultados ou hashes históricos para fazer um teste passar.
2. Para o lote completo e o relatório pareado, siga [D.1 em desenvolvimento](experiments/2026-12-19-d1/README.md). Para eICU e MIMIC-III, siga [transferência](experiments/2026-12-19-transfer/README.md) e [D.1 externo](experiments/2026-12-19-d1-transfer/README.md). Use a mesma geração para C.3, D.1 e controle simples. Não misture a normalização original com a sensibilidade à caixa.
3. Confira alinhamento dos IDs e completude. Informe EX como acertos de execução sobre respondíveis, com abstenções indevidas no denominador. Nas irrespondíveis, informe recusas corretas e tentativas. Registre falhas, cobertura, custos, latência, variação e limitações. Analise perdas, falsos negativos, tempo e coincidências conforme a [auditoria semântica](experiments/2026-12-19-semantic/README.md).
4. Preserve resultados derivados sem conteúdo clínico, comandos e evidências reproduzíveis. Atualize `README.md`, o guia e a documentação do estudo. Não declare um resultado como reproduzido se apenas conferiu tabelas.

## Artigo do CBMS em toda mudança

Sempre revise o manuscrito completo e mantenha as duas cópias atualizadas na mesma tarefa. O original de edição fica no Solaris. Consulte [paper/README.md](paper/README.md). Antes de editar, compare `main.tex` e `references.bib` nos dois locais com a última versão do Git.

```bash
solaris="$HOME/Library/Mobile Documents/com~apple~CloudDocs/Solaris/Papers/Towards Database-Agnostic Text-to-SQL Agents for Healthcare: Evaluating Dynamic Value Linking, Structured Planning and Reliable Abstention"
diff -u paper/main.tex "$solaris/main.tex"
diff -u paper/references.bib "$solaris/references.bib"
```

- Reconcilie diferenças preservando edições manuais. Atualize resumo, métodos, tabelas, discussão, limitações, ética e conclusão conforme o impacto. Mudanças operacionais podem afetar a reprodução. Se nada no texto precisar mudar, registre a revisão e a justificativa na entrega. Sem acesso ao Solaris, atualize o repositório e informe a pendência de sincronização.
- Após editar qualquer um dos dois arquivos, sincronize o par entre `paper/` e `$solaris/`. Mantenha `main.tex` e `references.bib` na mesma pasta em ambos os locais e confira os dois com `cmp`. O Solaris e o Overleaf usam `\bibliography{references}` com o estilo `IEEEtran`. Edite as referências somente em `references.bib`. Não incorpore o conteúdo do `.bbl` em `main.tex`.
- Preserve o formato IEEE, confira a paginação e citações, preserve versões usadas nos estudos e execute os testes do manuscrito indicados em `paper/README.md`. Com Tectonic disponível, valide também a compilação.

```bash
python3 paper/build.py --out runs/paper-build
cmp paper/main.tex "$solaris/main.tex"
cmp paper/references.bib "$solaris/references.bib"
```

## Commit e push obrigatórios

Ao concluir cada mudança, faça commit e push para `main` por padrão, salvo orientação explícita diferente do usuário. Não deixe mudanças concluídas somente no computador.

1. Verifique `git status -sb`, a branch atual, o destino de `origin` e `git fetch origin`. Preserve trabalho concorrente, resolva divergências sem apagar histórico e nunca force o push.
2. Revise os arquivos e selecione explicitamente os da tarefa com `git add -- <caminhos>`. O repositório é público. Não publique credenciais, `.env`, dados brutos, bancos, logs, perguntas reais, previsões, planos, relatórios privados ou conteúdo identificável. Preserve `data/` e `runs/` fora do Git. Revise licenças e privacidade dos derivados.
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
