# H.21 · Seleção entre duas consultas completas

[Protocolo](protocol.md) · [Métricas](metrics.csv) · [Contrastes pareados](contrasts.csv) · [Cobertura](coverage.csv) · [Motivos das trocas](issues.csv) · [Pares](paired.csv) · [Consumo](usage.csv) · [Recibos](receipts.json)

## Resultado com GPT-6 Luna

Nas mesmas 100 perguntas de desenvolvimento por conjunto, reutilizamos as duas gerações anteriores e coletamos decisões novas. Após selar as escolhas, atribuímos a cada pergunta a avaliação histórica do SQL escolhido. Os acertos abaixo são de execução (EX) sobre respondíveis. Ganhos e perdas comparam H.21 com H.14 sem documentação, que coincide com H.20 nesta amostra.

| Conjunto | Respondíveis | D.1 | H.14 completa | H.14 sem doc. | H.21 | Ganhos | Perdas |
|---|---:|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 100 | 51 | 71 | 54 | 54 | 0 | 0 |
| EHRSQL (MIMIC-IV) | 80 | 63 | 64 | 64 | 65 | 2 | 1 |
| eICU | 67 | 40 | 42 | 42 | 44 | 2 | 0 |
| MIMIC-III | 67 | 39 | 42 | 42 | 40 | 1 | 3 |
| **Saúde** | **314** | **193** | **219** | **202** | **203** | **5** | **4** |
| BIRD | 100 | 55 | 54 | 49 | 53 | 5 | 1 |
| Spider | 100 | 79 | 80 | 80 | 79 | 0 | 1 |
| **Seis conjuntos** | **514** | **327** | **353** | **331** | **335** | **10** | **6** |

Em saúde, EX passou de 64,33% para 64,65%. Os três EHR passaram de 148 para 149 em 214. A H.21 ficou 17 acertos atrás da H.14 completa no SIHRD9 e obteve 53/100 na avaliação estrita desse conjunto. Sem SIHRD9, acertou 281/414. No total, EX passou de 64,40% para 65,18% e CM de 36,94% para 36,97%. A H.21 executou 495 consultas, recusou 13 respondíveis e teve seis falhas. Nas 86 irrespondíveis manteve as mesmas 68 recusas corretas e 18 tentativas. Contra D.1 ganhou 24 e perdeu 16. Contra H.14 completa e H.19 ganhou 15 e perdeu 33 em cada contraste.

**O que chegou ao seletor.** A triagem preservou a base em 511 casos, por recusa em um dos braços (87), SQL idêntico (61), resultados iguais (353), erro local de execução (8), falha de análise (1) ou diferença estrutural não classificada (1). Entre 89 revisões, houve 37 empates, 28 escolhas da base e 24 trocas para D.1. Duas revisões envolveram irrespondíveis e nenhuma delas levou a troca.

Das 26 oportunidades de recuperação e 30 riscos de regressão observados retrospectivamente, 22 e 27 chegaram ao revisor. Das 24 trocas, dez corrigiram erros, seis introduziram erros, sete mantiveram erros e uma manteve o acerto. Das cinco trocas atribuídas a projeção pelo revisor, uma ganhou e três perderam, duas delas em MIMIC-III. Essas categorias descrevem a justificativa do voto e não estabelecem causalidade.

**Custo.** As 89 chamadas adicionais consumiram 79.336 tokens de entrada e 44.915 de saída, cerca de US$ 0,031 pelas tarifas históricas. A mediana foi de 3,84 s por revisão e o percentil 95 foi de 9,39 s. As durações acumuladas foram 464,49 s locais e 390,91 s de API, com paralelismo na coleta. Para estimar uma rodada desde o início, somamos a preparação do catálogo (US$ 0,037), H.14 sem documentação (US$ 0,378), D.1 (US$ 0,286) e a seleção. O total estimado é US$ 0,733, ante US$ 0,415 para a base com preparo.

**Interpretação.** O saldo de um acerto em saúde atende ao critério direcional, com melhora em dois esquemas e regressão em MIMIC-III. O ganho líquido de BIRD sozinho equivale ao saldo dos seis conjuntos. Uma rodada de desenvolvimento não demonstra transferência. O [plano do paper 2](../../../docs/plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2) registra o controle pendente com duas gerações da H.14 sem documentação para separar o efeito da segunda geração do efeito de usar fontes diferentes.

## Como funciona

A hipótese é que dois caminhos de geração sem documentação externa podem produzir interpretações diferentes da mesma pergunta. A [H.14 sem documentação](../v2/luna-sample/README.md) usa descrições induzidas e revisão seletiva. D.1 usa os candidatos de valor e confere a grafia dos literais. A H.21 escolhe entre os dois SQLs finais, com preferência pela H.14 sem documentação em caso de empate. É uma extensão experimental fora das 42 condições da v2.

A [comparação local](../../../research/h21_local.py) conserva a base se houver recusa em algum braço, SQL idêntico, erro de análise ou execução, igualdade dos resultados ou divergência sem uma diferença estrutural reconhecida. A ordem importa se alguma consulta tiver ordenação externa. Nos demais casos comparamos as linhas com multiplicidade. A igualdade observada numa instância não estabelece equivalência semântica. O teste de divergência usa os resultados locais antes da normalização das métricas.

O [seletor](../../../research/h21.py) recebe as alternativas em ordem sorteada com semente 20261223. O provedor vê a pergunta, o dialeto, o relógio quando aplicável, os dois SQLs e um resumo com tipos declarados, ordenação, classes de cardinalidade e categorias de diferença. Não recebe a identidade das variantes, gabaritos, resultados do avaliador, definições externas ou linhas retornadas. A pergunta e os SQLs podem incluir valores. A filtragem não garante anonimização.

A validação confere opção, categoria detectada e trecho literal da pergunta. Conferir que a frase existe não comprova que a escolha esteja semanticamente correta. O modelo pode empatar e não pode escrever um novo SQL. A função reutilizável `research.h21.choose_sql` recebe os dois SQLs, o esquema declarado, um executor de leitura com limites e o cliente do modelo. A rodada usa as mesmas etapas separadas pelo diário privado.

## Como conferir e reproduzir

O [verificador](../../../research/h21_tables.py) reconstrói os resultados pelos pares históricos e decisões publicadas com a biblioteca padrão, sem abrir bancos ou chamar a API. Ele confere a posição de cada voto e o resultado herdado do braço selecionado. Os motivos em `issues.csv` são categorias indicadas pelo revisor nas trocas de respondíveis. A coluna `a` de `paired.csv` indica a posição sorteada da primeira opção, registrada localmente. As colunas `opportunities` e `risks` de `coverage.csv` contam os erros que D.1 acertou e os acertos que D.1 perdeu entre as respondíveis que chegaram à revisão. Nenhum desses rótulos entra no seletor.

```bash
python3 -S -m research.h21_tables
```

Para repetir em ambiente privado, use o [ambiente e os insumos da H.20](../h20/README.md#conferência-e-retomada), incluindo o vetor `args`. Também são necessários os arquivos D.1 em `runs/baseline-d1/predictions`, `runs/d1-transfer-2026-12-19/validated` e a geração do SIHRD9 em `$base`. Ambos os diários abaixo são novos. O [primeiro comando Python](../../../research/h21_prepare.py) executa consultas locais e registra a comparação. O [segundo](../../../research/h21_sample.py) simula apenas as decisões do revisor.

```bash
local_run=$(mktemp -d "$PWD/runs/h21-local-XXXXXXXX")
sim=$(mktemp -d "$PWD/runs/h21-sim-XXXXXXXX")
python -m research.h21_prepare "${args[@]}" --out "$local_run"
python -m research.h21_sample --local "$local_run" --out "$sim"
```

Uma coleta autorizada usa `--model gpt-6-luna` no segundo comando e um destino exclusivo. Para retomar, repita a mesma etapa com os mesmos parâmetros e o mesmo destino. O diário salva as tentativas individualmente e bloqueia reenvio cego após uma entrega incerta. A execução medida usa `runs/h21-luna-20261222-local/journal.sqlite` e `runs/h21-luna-20261222/journal.sqlite`. Para reconstruir os derivados de uma geração real selada, execute o comando abaixo. Revise os derivados em `results/` antes de publicar. Registros privados permanecem fora do Git.

```bash
python -m research.h21_tables --export "$PWD/runs/h21-luna-20261222" \
  --local "$PWD/runs/h21-luna-20261222-local" \
  --source "$PWD/../../text-to-sql-chatbot" --base "$PWD/runs/sih-luna-Unl7NQXX"
```
