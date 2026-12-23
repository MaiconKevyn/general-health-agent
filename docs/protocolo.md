# Protocolo

## Dados

| Conjunto | Perguntas | Respondíveis | Uso |
|---|---:|---:|---|
| MIMIC-IV demo (EHRSQL 2024, validação) | 1.163 | 931 | Saúde |
| eICU (EHRSQL, teste) | 1.792 | 1.204 | Saúde |
| MIMIC-III (EHRSQL, teste) | 1.786 | 1.198 | Saúde |
| SIHRD9 v3.2 | 400 | 400 | Saúde, único com dicionário |
| Spider (dev) | 1.034 | 1.034 | Controle geral |
| BIRD Mini-Dev | 500 | 500 | Controle geral |

A amostra de triagem tem 100 perguntas fixas por conjunto. O SIHRD9 preserva um prefixo de 50 perguntas. As demais posições seguem amostragem estratificada por resumo criptográfico. Tudo já foi usado no desenvolvimento.

## Medidas

- **EX.** Respostas aceitas sobre as perguntas respondíveis. Falhas e recusas indevidas contam como erro. Cada conjunto usa o avaliador publicado.
- **Recusas corretas.** Sobre as perguntas sem resposta, sempre relatadas à parte.
- **Efeito em saúde.** Média das diferenças nos quatro conjuntos com peso igual. Para as decisões em [effects.csv](../results/effects.csv), as 10.000 reamostragens de famílias são independentes por conjunto. O [relatório da P9.1](../results/p91/README.md) inclui a análise complementar dos três EHR com famílias compartilhadas entre esquemas.

O avaliador de SIHRD9 aceita colunas extras. O tempo limite é 60 s em eICU e MIMIC-III e 30 s nos demais.

## Regra de decisão

1. **Triagem** nas 600 perguntas descarta o que claramente piora.
2. **Decisão** usa a população integral.
3. **Fica** se o intervalo do ganho médio em saúde ficar acima de zero e as recusas corretas não caírem mais de 1 ponto.
4. **Sai** se o intervalo incluir zero. Em dúvida, vence a versão mais simples.
5. A decisão entra em [decisoes.md](decisoes.md) com ganhos, perdas, recusas, custo e limite.

## O que o agente pode ver

- O agente nunca importa `evaluation/`. Um teste garante isso.
- Gabaritos, identificadores, famílias e notas nunca chegam à geração, à indução ou à revisão.
- Retirar uma fonte significa retirá-la antes de criar o índice.
- Só colunas de texto com poucos valores curtos fornecem valores. Chaves, identificadores, nomes e notas ficam de fora. No SIHRD9, só as tabelas de domínio públicas fornecem valores.

## Reprodutibilidade

- **SQLite 3.50.4.** A versão muda o resultado. Uma consulta do BIRD termina em 1 s na 3.53.4 e passa de 30 s na 3.50.4. O executor grava a versão e não mistura coletas de versões diferentes.
- `python -m ablation.replay` compara os pedidos do agente atual com os da P9.1, sem chamar o modelo.
- `--reuse <pasta>` aproveita, sem custo, as respostas da candidata em uma coleta já terminada. O pedido e a pergunta precisam ser os mesmos.
- Duas gerações do mesmo pedido divergem. Na C.3 do BIRD foram 45 e 53 acertos em 100.

## Como rodar

1. Registrar em [decisoes.md](decisoes.md) a pergunta, o contraste, o critério e o custo.
2. Obter autorização para a coleta, com valor máximo.
3. Gerar. A coleta pode ser interrompida e retomada na mesma pasta.

```bash
.venv/bin/python -m ablation.run generate --configs h10_nodoc repair --model gpt-6-luna --max-usd 0.50 --source ../sihrd9-projeto --db ../sihrd9.duckdb --out runs/repair
```

4. Repetir o comando com `score` no lugar de `generate`, e depois com `publish --name repair --protocol docs/decisoes.md`.
5. Atualizar tabelas e painel.

```bash
python3 -S -m ablation.report --write
```

As pastas em `runs/` guardam perguntas e SQL e nunca vão para o Git.

## Comparação integral da seleção

O [protocolo registrado antes das notas](https://github.com/MaiconKevyn/general-health-agent/blob/07819f4b2feb1756339e6533265104d2bc93590f/docs/decisoes.md) fixa a regra para `selected-v1` contra `d1`. O diagnóstico `selected-draft` guarda a versão anterior à correção, com o mesmo pedido e a mesma execução local do primeiro SQL. D.1 é a referência arquivada na P9.1.

O executor usa `--scope full --configs d1 selected-draft selected-v1 --model gpt-6-luna` com `--reuse` para a P9.1, `--reuse-repair` para a coleta integral anterior e uma única pasta privada de destino. Verificar primeiro os selos da P9.1, os dados e as versões. A ação `audit` funciona sem provedor. Reconstrói cada pedido de D.1 e verifica o SQL após a grafia. Registra também o hash do pedido da seleção e sua origem por posição. Uma mudança no pedido ou a ausência de uma resposta prevista para reuso interrompe a geração.

A ação `generate` exige autorização e orçamento. Reaproveita respostas por posição e pedido idêntico, com prioridade para o sorteio C.3 que originou D.1. Nas revisões, a identidade inclui o SQL e o sinal de execução. O teto é cumulativo na pasta e inclui reservas para pedidos em trânsito. Não repetir uma intenção sem resposta confirmada. Só após o fechamento da geração, usar `score` e então `publish`. Uma mesma consulta na mesma pergunta e com a mesma marca de invalidez mantém uma única nota.

Com os três diários completos, `python -m ablation.selection_review PASTA --reuse P91 --reuse-repair ANTERIOR` confere o reuso e emite os agregados de custo. O custo incremental inclui apenas as chamadas novas. A latência por chamada inclui a espera até o registro local. O percentil 95 usa a posição inteira imediatamente superior a 95% do total de chamadas ordenadas, ou a própria posição quando inteira.

## Populações e controles

O [arquivo de contrastes](../ablation/contrasts.csv) distingue as 17 comparações do artigo, as explorações históricas e os controles da candidata. O relatório compara perguntas dentro da mesma coleta. Usa o identificador exato de H.10 sem documentação e só recorre a H.10 quando o primeiro estiver ausente nos EHR históricos. Para D.1 usa a geração C.3 efetivamente validada, inclusive C.3r quando indicada.

- **RQ3.** A troca de fontes entre H.14 sem documentação e H.14 sem indução é aplicável a SIHRD9, Spider e BIRD. Mostrar os três resultados individuais. Só o primeiro é de saúde.
- **RQ5.** A média de saúde sem documentação junta o braço restrito do SIHRD9 ao H.14 dos três EHR. A sensibilidade usa apenas os EHR. A configuração completa usa H.14 em todos os quatro.
- **CPT.NI e CPT.NONE.** Recuperar o rascunho sem indução antes da revisão. Sem ambas as fontes, o pedido inicial foi idêntico ao de D.1. A equivalência do rascunho não estabelece o resultado de uma revisão.
- **CPT.NOVAL e CPT.NOGROUND.** Retirar os candidatos na triagem e na coleta integral, preservando o catálogo e a grafia local. Retirar a grafia no mesmo SQL bruto de H.10 sem documentação para isolar o pós-processamento.
- **Correção e seleção.** Em `full-repair`, `repair` revisa o rascunho de H.10 sem documentação uma vez se houver erro SQL, resultado vazio ou só nulos. A revisão recebe o SQL anterior e o sinal de execução, sem as linhas. A opção `selected-v1` combina essa revisão com instruções e grafia, sem catálogo, indução ou candidatos. Nenhum dos braços de `full-repair` mede essa combinação.
- **G.1.** Na mesma coleta, `c3 d1 g1` compartilham a geração. Após a grafia, só um erro de compilação admite uma revisão. Validar novamente antes de executar. Os seis pares com Luna continuam pendentes. A coleta de `repair` usa outro rascunho e outro gatilho.

A publicação lê as famílias dos três EHR no histórico congelado por posição original. É preciso dispor da tag `paper2-pre-reorganizacao` no Git. Uma família ausente em pergunta respondível bloqueia o cálculo. SIHRD9 usa a pergunta como unidade. A amostra histórica numera as perguntas dentro da seleção. As novas coletas usam a posição original mais um. Não juntar as duas numerações.

## Voto congelado

A [regra pré-registrada](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/ablation/vote/protocol.md) prevalece sobre a regra geral. A decisão compara o voto com H.10 sem documentação pela média de EX de MIMIC-III e SIHRD9, com peso igual. Exige limite inferior do intervalo acima de zero e perda de no máximo 1 p.p. nas recusas corretas do MIMIC-III. D.1 é um segundo comparador. Spider é secundário. BIRD, MIMIC-IV e eICU são exploratórios. O voto consome três a cinco gerações por pergunta, já pagas nesta rodada.

Após o fechamento integral, `python -m ablation.p91` exige a pasta do diário, `--inventory` (diretório com as máscaras por conjunto), `--votes`, `--source`, `--db` e `--part`. Usar SQLite 3.50.4 e uma pasta privada de partes. O verificador congelado confere protocolo, população, máscaras, chamadas, selos e relatório. Os três arquivos obrigatórios de voto devem corresponder aos hashes gravados antes da confirmação, à regra e ao diário. A exportação pode pontuar controles locais inéditos. Nenhum resultado parcial entra no painel. As partes precisam pertencer à mesma auditoria. Preservar o arquivo integral e registrar a coleta em `results/runs.csv` antes de reconstruir o painel.

## Investigação dinâmica nos pares históricos

[Protocolo congelado](investigation-v1.md) em `5f4e9dd`. Este estudo usa o diário local autenticado da H.21 anterior à seleção e as posições de desenvolvimento. Os registros da P9.1 nas mesmas posições são outras gerações. Os nomes `investigation-control` e `investigation-v1` em `PAIR_SELECTORS` exigem dois candidatos prontos. Não se aplicam a uma chamada de geração individual.

Sem chave, a conferência pública geral reconstrói os contrastes dos arquivos em `results/outcomes/`. Com os arquivos privados, defina `H21_LOCAL` como a pasta do diário H.21 local, `H21_PAIRED` como o CSV histórico `paired.csv`, e `OUT` como o diretório da coleta. A auditoria abaixo abre a coleta em leitura, verifica o selo, reconstrói os pedidos pelos hashes e as escolhas pelas respostas e compara os arquivos públicos. Não consulta um provedor nem executa SQL nos bancos do estudo.

~~~bash
python -m ablation.investigation_review --archive "$H21_LOCAL" --paired "$H21_PAIRED" --out "$OUT"
~~~

Na coleta original, com caminho novo em `OUT`, projeto de origem em `SOURCE` e banco DuckDB em `DB`, foram usados os passos abaixo. Somente `generate` faz inferência paga. Outra coleta exige autorização independente. O diário dá continuidade à mesma rodada sem repetir respostas salvas.

~~~bash
python -m ablation.investigate audit --archive "$H21_LOCAL" --source "$SOURCE" --db "$DB" --out "$OUT"
python -m ablation.investigate generate --archive "$H21_LOCAL" --source "$SOURCE" --db "$DB" --out "$OUT" --max-usd 0.25
python -m ablation.investigation_review --archive "$H21_LOCAL" --paired "$H21_PAIRED" --out "$OUT" --write
~~~

A exportação não sobrescreve resultados diferentes. O número da pergunta é a posição na amostra de cada conjunto. Usar o registro de coletas em `results/runs.csv` para incluir a exportação antes de reconstruir o painel com `python3 -S -m ablation.report --write`.

## Terceira consulta sobre a investigação v1

O [protocolo da v2](investigation-v2.md) foi congelado em `9e0842e`. As duas opções em [config.py](../healthbench/paired/config.py) operam em pares já investigados. Esse registro separado preserva o arquivo de configuração autenticado pela v1. Use o mesmo arquivo local da H.21, o diário da v1 em `V1`, a fonte do avaliador em `SOURCE`, o banco em `DB` e o diário da v2 em `OUT`. Os diários são privados.

Com a coleta já encerrada, o comando abaixo confere registros, custos, decisões e tabelas sem usar a API nem repetir os SQLs propostos.

```bash
python -m ablation.reconstruction_review verify --archive "$H21_LOCAL" --prior "$V1" --source "$SOURCE" --db "$DB" --out "$OUT"
```

Somente para outra coleta autorizada em pasta inédita, a sequência abaixo confere as entradas, gera as propostas e pontua as respostas. Apenas `generate` usa a API. Cada nova coleta precisa de um destino próprio para publicar resultados diferentes.

```bash
args=(--archive "$H21_LOCAL" --prior "$V1" --source "$SOURCE" --db "$DB" --out "$OUT")
python -m ablation.reconstruct audit "${args[@]}" &&
python -m ablation.reconstruct generate "${args[@]}" --max-usd 0.25 &&
python -m ablation.reconstruction_review score "${args[@]}"
```

## Detecção de erros compartilhados na fase A

O [protocolo da v3](investigation-v3a.md) foi congelado em `4b35ac8`. Os [dois diagnósticos](../healthbench/diagnosis/config.py) compartilham a mesma interpretação da pergunta. O estudo mede a prioridade para revisão e conserva todas as respostas anteriores. Por isso tem [tabelas próprias](../results/detection/README.md), separadas dos contrastes de EX em `results/runs.csv`.

Para conferir os resultados públicos a partir das posições anônimas, sem API, bases ou diário privado, use:

~~~bash
python3 -S -m ablation.detection_results
~~~

Para verificar a correspondência com a coleta, aponte `H21_LOCAL` para o arquivo local da H.21, `SOURCE` para o projeto do avaliador externo, `DB` para o banco DuckDB autorizado e `OUT` para o diário da fase A. A verificação reconstrói os pedidos e as prioridades, sem chamadas ao provedor nem repetição das observações.

~~~bash
args=(--archive "$H21_LOCAL" --source "$SOURCE" --db "$DB" --out "$OUT")
python -m ablation.detection_review verify "${args[@]}"
~~~

Somente para nova coleta autorizada, defina uma pasta inédita em `OUT` e reconstrua os argumentos. Apenas `generate` chama o provedor. A pontuação recusa substituir resultados públicos divergentes. Preserve cada coleta nova em destino próprio.

~~~bash
args=(--archive "$H21_LOCAL" --source "$SOURCE" --db "$DB" --out "$OUT")
python -m ablation.detect audit "${args[@]}" &&
python -m ablation.detect generate "${args[@]}" --max-usd 0.45 &&
python -m ablation.detection_review score "${args[@]}"
~~~

## Correção seletiva na fase B

O [protocolo](investigation-v3b.md) e a geração ficaram fixados em `f85ba12`. A pontuação ficou fixada em `e11dcde`. A [análise dos vetos](../results/protection/impact.csv) é posterior ao fechamento das decisões. As [três políticas](../healthbench/correction/config.py) usam o mesmo pedido por posição selecionada. O [relatório](../results/protection/README.md) separa as filas de saúde das filas dos seis conjuntos.

Aponte `H21_LOCAL` para o arquivo autenticado da H.21, `V1` e `V3A` para os diários da investigação inicial e da detecção, `SOURCE` e `DB` para o avaliador e a base do SIHRD9 e `OUT` para o diário concluído da fase B. A verificação usa as observações e notas já gravadas. As tabelas públicas podem ser conferidas pelo último comando sem esses diários.

~~~bash
args=(--archive "$H21_LOCAL" --phase-a "$V3A" --prior "$V1" --source "$SOURCE" --db "$DB" --out "$OUT")
python -m ablation.protection_review verify "${args[@]}"
python3 -S -m ablation.report
~~~

Para uma reprodução com nova autorização e pasta inédita, redefina `OUT` e reconstrua os argumentos. Apenas `generate` chama o provedor. A pontuação recusa sobrescrever tabelas divergentes. Preserve cada reprodução em espaço separado.

~~~bash
args=(--archive "$H21_LOCAL" --phase-a "$V3A" --prior "$V1" --source "$SOURCE" --db "$DB" --out "$OUT")
python -m ablation.protect audit "${args[@]}" &&
python -m ablation.protect generate "${args[@]}" --max-usd 0.15 &&
python -m ablation.protection_review score "${args[@]}"
~~~
