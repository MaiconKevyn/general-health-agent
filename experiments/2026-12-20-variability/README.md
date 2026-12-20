# VG-1 · Variabilidade de D.1 em três gerações clínicas

[Resultados e análise](../../docs/variabilidade-geracoes.md) · [Protocolo anterior às chamadas](protocol.md) · [Ambiente](environment.txt) · [Entradas](preflight.sha256)

O estudo usa uma rodada anterior e duas novas em cada uma das 4.741 perguntas clínicas. A unidade de análise continua sendo a pergunta. Há 3.333 respondíveis e 1.408 irrespondíveis. As três chamadas por pergunta servem exclusivamente à avaliação. O agente continua fazendo uma chamada por pergunta, sem votação ou seleção do melhor resultado.

## Reprodução pública

Na raiz do projeto, use Python 3.12 ou posterior. Os comandos seguintes funcionam sem bancos, chave, SDK ou rede.

```bash
python3 -m research.variability_tables
shasum -a 256 -c experiments/2026-12-20-variability/supplements.sha256
python3 -m research.variability_report --out runs/variabilidade.html
```

O verificador reconstrói as estatísticas a partir dos desfechos por pergunta, confere os rótulos históricos e verifica os hashes. O painel HTML só contém dados agregados e exige um caminho novo. O arquivo público não contém perguntas, SQL, linhas de resultados, identificadores de pacientes nem IDs de resposta do provedor. A verificação pública não pode certificar novamente a unicidade desses IDs nem a geração original.

| Arquivo | Unidade e conteúdo |
|---|---|
| [outcomes.csv](outcomes.csv) | Uma linha por esquema, posição da pergunta e rodada. `family` segue a numeração dos estudos anteriores. O zero indica irrespondível. |
| [usage.csv](usage.csv) | Chamadas, tokens e custo único por esquema e rodada. Nas tarifas históricas do projeto, cada milhão custa US$ 0,10 para entrada comum, 0,01 para cache lido, 0,125 para escrita curta, 0,25 para escrita longa e 0,50 para saída. `long_write` é parte de `written`. Estimativa a partir das respostas salvas, sem conciliação com a fatura. |
| [metrics.csv](metrics.csv) | Métricas por esquema, avaliação, variante e rodada. EX, cobertura, abstenção, RS, erros, tokens, tempo e custo estimado. O custo se repete por variante e avaliação. Somar apenas uma delas. |
| [paired.csv](paired.csv) | Ganhos e perdas de D.1 ante C.3 na mesma geração. `changed` é o total de consultas alteradas antes da normalização. `local_failure` soma orçamento esgotado e falha de validação. `case_fallback` registra a impossibilidade de restaurar caixa em ao menos uma condição externa. |
| [variation.csv](variation.csv) | Média, desvio padrão amostral, mínimo, máximo e amplitude das três medidas, calculados antes do arredondamento. `gain` usa diferenças pareadas em pontos percentuais. `decline` é a proporção de recusas corretas entre as irrespondíveis. |
| [stability.csv](stability.csv) | Perguntas acertadas em zero, uma, duas ou três rodadas. Sucesso significa resultado correto em respondíveis ou recusa correta em irrespondíveis. |
| [switches.csv](switches.csv) | Mudanças na correção de D.1 entre cada par de rodadas. `with_sql_error` conta mudanças com falha de execução em uma delas. `same_effective` conta mudanças com texto SQL idêntico após o processamento. |
| [consistency.csv](consistency.csv) | Variação em respondíveis, presença de falhas, abstenções, edições e frequência de ganhos de D.1. `all_executed` identifica mudanças de acerto com execução bem-sucedida nas três rodadas. |
| [intervals.csv](intervals.csv) | Intervalos percentis de 95% para EX média, ganho médio e percentual de respondíveis com acerto variável, condicionados às três gerações. |
| [manifest.json](manifest.json) | Impressões digitais e recibo agregado das respostas. |

Em `outcomes.csv`, `raw_id`, `d1_id` e `effective_id` numeram textos distintos de SQL, em ordem de primeira ocorrência, **somente dentro da mesma pergunta e coluna**. Zero marca ausência de consulta. As três colunas representam a geração bruta, o SQL validado e a forma de D.1 após a normalização principal. Variação textual não implica mudança de significado. Os campos `case_c3` e `case_d1` aplicam o procedimento de preservação de caixa dos dois testes externos. Não há esse recorte em MIMIC-IV. Os estados seguem o [avaliador](../../healthbench/score.py). Erro SQL é uma tentativa malsucedida. Resposta inválida não dá crédito por recusa.

## Fontes e execução privada

A execução original partiu do commit `b45d360`. O commit `4ab8870` registra o protocolo de geração, o lançador e os hashes antes de coletar resultados. Use o commit de publicação do estudo para reproduzir todas as etapas. O SDK e a configuração estão congelados. O modelo remoto não tem snapshot imutável documentado. Novas respostas, tempos, custos, hashes e possivelmente escores podem mudar.

1. Reconstitua o [ambiente](../../requirements-d1.txt), os bancos, os avaliadores e os artefatos privados originais de [D.1](../2026-12-19-d1/README.md), [transferência](../2026-12-19-transfer/README.md) e [validação externa](../2026-12-19-d1-transfer/README.md). A primeira rodada usa `runs/baseline-d1-raw`, `runs/baseline-d1`, `runs/transfer-2026-12-19` e `runs/d1-transfer-2026-12-19/validated`. Uma nova geração nesses diretórios não substitui as originais.
2. Confira as condições de uso de dados e provedor e defina `OPENAI_API_KEY` no ambiente privado. Somente `variability_generate` faz chamadas pagas. Cada fila produz uma resposta por pergunta. Não juntar os dois diretórios.
3. Execute da raiz. O destino de exportação deve ser inédito. Preserve os originais.

```bash
set -eu
umask 077
py=.venv/bin/python
study=experiments/2026-12-20-variability
shasum -a 256 -c "$study/preflight.sha256"
mkdir -p runs
out=$(mktemp -d runs/variability.XXXXXXXX)
"$py" -u -m research.variability_generate --out "$out" --rep 2 --workers 48 > "$out/r2.log" 2>&1 &
p2=$!
"$py" -u -m research.variability_generate --out "$out" --rep 3 --workers 48 > "$out/r3.log" 2>&1 &
p3=$!
wait "$p2"
wait "$p3"
"$py" -u -m research.variability_score --out "$out" --workers 8
"$py" -m research.variability_freeze --out "$out" --study "$out/derived"
python3 -m research.variability_tables --study "$out/derived"
```

A execução publicada sobrepôs geração e avaliação com `--follow 5400`. Começamos com quatro trabalhadores de avaliação e retomamos com oito após 963 avaliações salvas (482 em R2 e 481 em R3). O processo de avaliação encerrou os trabalhos em andamento antes da retomada. Nenhuma chamada ao modelo foi interrompida nessa mudança. As consultas mantiveram os limites de 30 e 60 segundos. Carga local e concorrência podem alterar falhas de execução. O procedimento sequencial acima usa os mesmos insumos, com outra distribuição de carga.

Para retomar, use o mesmo `out` e repita o comando da etapa correspondente. A geração pula previsões já armazenadas e a avaliação verifica a impressão digital da origem de cada caso salvo. Para reconstruir apenas os derivados privados, execute `variability_freeze` sobre o diretório concluído com um destino novo. Para repetir a pontuação sem geração, copie para uma pasta nova apenas os subdiretórios `r2` e `r3` com `audit.json`, `dataset.json`, `config.json` e `predictions/` de cada um.

## Desenho estatístico

- A geração usa `healthbench.run.generate` com a variante `c3`. O sorteio de ordem usa `20261220 + número da rodada` e não define a semente do modelo. C.3 e D.1 recebem crédito sobre uma única resposta compartilhada. O agente não recebe famílias, saídas de referência ou rótulos de correção.
- R1 preserva os resultados originais. Em R2 e R3, o código usa `healthbench.grounding.apply` e os mesmos avaliadores de desenvolvimento e transferência. Consultas efetivas iguais na mesma rodada e pergunta compartilham a avaliação. Não há cache de resultados entre rodadas.
- Para cada medida com três valores, o desvio padrão amostral usa divisor dois. A instabilidade é a fração de perguntas com um ou dois acertos. Cada família contribui com todas as suas perguntas e as três gerações em cada sorteio. O bootstrap usa o número de famílias do esquema, com reposição, e divide as contagens pela quantidade de perguntas sorteadas ou por três vezes essa quantidade para a EX. Não há reamostragem independente de chamadas.
- Os intervalos descrevem sensibilidade às famílias representadas nos benchmarks. A série conhecida influenciou a escolha de avaliar a variação. A comparação R2 × R3 restringe a análise às novas coletas. Não há seleção de prompt, modelo ou rodada a partir desses resultados.
