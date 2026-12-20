# Transferência para SIHRD9 v3.2

Protocolo registrado antes da geração. Base do General Health Agent `f078d0f04750427d6c2b51fcf02900a947728803`. Avaliador de `text-to-sql-chatbot` em `4e9e6527d4bdf91969534f1cc2476262652e9521`. Usar Python 3.14.6, ambiente de D.1, DuckDB 1.5.5, PyYAML 6.0.3 e sqlparse 0.6.1. A base e as previsões são privadas.

Uma geração GPT-6 Luna por pergunta em 400 questões SQL de desenvolvimento em português, 100 por nível, na ordem do manifesto. As seis perguntas marcadas como reserva fazem parte do lote histórico de 400. Sem perguntas irrespondíveis. Conferir as 400 referências contra o snapshot antes de gerar. As perguntas e os resultados do agente especializado já eram conhecidos. Esta rodada mede transferência exploratória, sem teste confirmatório nem ajuste dos prompts.

- **C.3-DuckDB** usa a geração C.3 com a troca literal de SQLite para DuckDB nas instruções e o DDL das 22 tabelas analíticas descoberto localmente. Sem relógio, descrições de negócio, exemplos ou regras de domínio. O vinculador original recebe somente catálogos públicos de códigos e geografia. Nenhum valor das tabelas de internações, procedimentos realizados ou hospitais é usado na recuperação. Os arquivos do avaliador, gabaritos, IDs e metadados de dificuldade ficam fora da geração.
- **D.1-DuckDB** aplica à mesma geração a validação local de grafia congelada sobre um espelho SQLite dos mesmos catálogos. O analisador de D.1 continua usando o dialeto SQLite e pode não reconhecer sintaxe DuckDB. A execução de ambas as variantes usa o DuckDB original, somente leitura, sem acesso externo, com teto de 30 segundos e 100 mil linhas. Os baselines SQLite permanecem inalterados.
- **Desfecho primário** é a fração das 400 respostas cujo resultado SQL é aceito pelo avaliador v3.2 (`result_ok`). Inclui recusas indevidas, erros e limites no denominador. Medir também modo exato do avaliador, colunas extras, CM-DAVINT v1, cobertura, latência, tokens e custo estimado. Sem avaliação de síntese textual. A aceitação admite colunas extras e normalizações por caso. Não equivale à correção semântica.
- **Contrastes** por pergunta e nível. Hipótese exploratória de maior dificuldade nas perguntas complexas e efeito pequeno da validação. Contar ganhos e perdas de D.1-DuckDB contra C.3-DuckDB. Comparar descritivamente à primeira rodada histórica Luna do especialista e contextualizar com as três rodadas. Diferenças de contexto, agentes, tentativas e épocas impedem atribuição causal.

## Entradas congeladas

Os [arquivos de avaliação](inputs.sha256) e o [banco](database.sha256) estão identificados por SHA-256.

## Execução e sensibilidade

A auditoria executou os 400 gabaritos e confirmou os resultados de `gold_v32.json`. Uma pergunta também aparece nos exemplos do agente especializado. Os 400 itens entram na análise. Os exemplos não são enviados pelo generalista. A configuração de oito chamadas concorrentes usa a camada padrão. Em 86 perguntas, a recuperação forneceu candidatos de catálogos de códigos ou geografia.

O primeiro teste de execução local usou quatro threads e 4 GB. Uma consulta precisou de cerca de 11 GB temporários. Reiniciamos a pontuação desde o início com oito threads como no especialista, 20 GB de memória e 8 GB de espaço temporário. Os 65 resultados concluídos antes da mudança mantiveram o mesmo status. Não repetimos a geração.

A primeira política de execução bloqueia qualquer função tabular. A inspeção após a geração encontrou 11 consultas que pedem apenas séries locais com `range` ou `generate_series`. Como análise adicional, antes de executá-las, definimos permitir apenas essas duas funções tabulares internas sem qualificação, mantendo todas as demais restrições. Reaproveitamos os resultados das consultas não afetadas. Nenhum SQL foi reescrito para corresponder à referência. O resultado inicial será apresentado junto à sensibilidade.

Para comparação retrospectiva do CM por nível, a rodada 1 do especialista vem de `eval/results/terra_luna_400/rodada_flex/run/relatorio.jsonl` (SHA-256 `030d34c5e4d4eb6583991264b36c8387764205098dbce937c56f8fe269268dc8`). Conferimos ID, pergunta, nível e aceitação com o manifesto e o CSV. O especialista usou Flex e pode fazer reparos e síntese, por isso latência e custo por pergunta não são um contraste controlado.

## Resultados

| Nível | n | Geral inicial | Geral com séries | Geral exato¹ | CM geral | Especialista R1 | Especialista exato¹ | CM especialista |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Fácil | 100 | 86 | 86 | 86 | 62,05% | 100 | 95 | 69,04% |
| Média | 100 | 57 | 58 | 56 | 43,86% | 98 | 75 | 55,29% |
| Difícil | 100 | 52 | 52 | 52 | 26,81% | 97 | 59 | 38,01% |
| Muito difícil | 100 | 51 | 56 | 56 | 29,00% | 95 | 62 | 30,47% |
| **Total** | **400** | **246** | **252** | **250** | **40,43%** | **390** | **291** | **48,20%** |

¹ O modo exato do avaliador conserva o número de colunas, permite realinhamento e aplica as normalizações do benchmark. A coluna geral exato usa a análise com séries. Os demais números, salvo CM, são contagens de perguntas. Fontes disponíveis em [avaliação inicial](metrics.csv), [sensibilidade](series.csv), [especialista](specialist_r1.csv) e [uso do modelo](summary.json).

A política inicial aceitou 246/400 (61,50%). Executar as 11 consultas com séries locais recuperou seis resultados e deixou cinco divergentes, chegando a 252/400 (63,00%). Dos 394 SQLs que executaram, 250 tiveram correspondência exata, dois foram aceitos com colunas extras e 142 retornaram resultados divergentes. Houve três abstenções indevidas, dois limites de tempo e um erro de resolução de SQL.

C.3-DuckDB e D.1-DuckDB tiveram resultados idênticos em todas as perguntas. O validador não editou nenhuma previsão. Em 292 casos ele pulou a validação e em 108 terminou sem alteração. Isso limita a inferência sobre sua utilidade em português. Na revisão de erros observamos diferenças entre datas de internação e alta, pontuação de códigos CID e tratamento de valores monetários. Estes exemplos não quantificam a frequência das causas.

Na política com séries, os agentes acertaram juntos 246 casos. Em seis apenas o generalista acertou, em 144 apenas o especialista e em quatro ambos erraram. O especialista teve 390/400 (97,50%) na primeira rodada e 1.177/1.200 (98,08%) nas três. A diferença de aceitação com R1 foi de 34,50 pontos percentuais. No modo exato a diferença caiu para 10,25 pontos (62,50% e 72,75%). Isso ocorre porque a avaliação aceitou 99 respostas do especialista e duas do generalista com colunas adicionais. Sem a pergunta presente nos exemplos, as contagens de aceitação são 252 e 389 sobre 399.

As 400 respostas vieram de 400 IDs distintos. Houve 758.931 tokens de entrada, dos quais 757.731 de gravação em cache, e 280.090 de saída. A estimativa histórica foi de US$ 0,2349 no total, sem duplicar o custo de C.3 para D.1. A geração durou 325,37 segundos, mediana de 5,16 s por pergunta e percentil 95 de 14,04 s. Não há medição de resposta narrativa ou validação para uso assistencial.

## Reprodução

O [adaptador](../../research/sihrd9.py) é exclusivo deste estudo. Mantenha os projetos em diretórios separados e use apenas uma cópia autorizada do banco. A consulta ao modelo transmite perguntas, esquema e candidatos de vocabulários públicos. A pontuação local usa o [executor](../../research/sihrd9_score.py) e o avaliador independente identificado pelo hash. Para conferir o banco antes da geração, use o ambiente do especialista, configurado para a mesma cópia de `sihrd9.duckdb`. Os comandos abaixo partem da raiz do General Health Agent e pressupõem o ambiente de D.1 ativo.

```bash
set -e
source_dir="$(cd ../../text-to-sql-chatbot && pwd)"
db="$PWD/../../databases/sihrd9.duckdb"
mkdir -p runs
out=$(mktemp -d "$PWD/runs/sih-luna-XXXXXXXX")
(cd "$source_dir" && DATABASE_PATH="$db" .venv/bin/python -m eval.run_eval --validar) > "$out/audit.log"
python -m pip install --no-deps --target "$out/deps" duckdb==1.5.5 PyYAML==6.0.3 sqlparse==0.6.1
export PYTHONPATH="$out/deps${PYTHONPATH:+:$PYTHONPATH}"
python -m healthbench.cm --prepare
python -m research.sihrd9 prepare --db "$db" --source "$source_dir" --out "$out"
```

Apenas o próximo comando usa a API e gera custo. Ele aceita retomada no mesmo destino e preserva as respostas já gravadas.

```bash
python -m research.sihrd9 generate --db "$db" --source "$source_dir" --out "$out" --workers 8
```

Com as respostas completas, faça a avaliação local. A primeira etapa grava `metrics.csv` e `summary.json`. A segunda grava `series/metrics.csv`. A contagem de consultas afetadas é específica desta geração histórica. Uma nova coleta deve receber outro protocolo.

```bash
python -m research.sihrd9 score --db "$db" --source "$source_dir" --out "$out"
python -m research.sihrd9_score --db "$db" --source "$source_dir" --out "$out"
```

Cada resultado individual permanece no diretório privado. A métrica [CM-DAVINT](../2026-12-20-cm/README.md) compara as consultas originais em DuckDB sem conversão de dialeto ou limpeza dos pontos e vírgulas. Sua extração heurística pode perder estruturas do dialeto. Os custos são estimativas pelos [preços históricos do projeto](../2026-12-20-variability/README.md). O tempo de geração é medido por requisição, sem incluir a execução local.
