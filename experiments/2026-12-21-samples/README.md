# Amostras fixas para desenvolvimento com modelos abertos

Durante o desenvolvimento, comparar as variantes nos mesmos 100 casos de cada conjunto. A seleção usa apenas posição e estrato. O agente recebe a pergunta, o esquema, o relógio quando aplicável e as evidências da variante. Não recebe ID, classe de dificuldade, resposta de referência, resultado do avaliador ou identificação da amostra.

| Conjunto e partição | População | Amostra de desenvolvimento | Fora da amostra |
|---|---:|---|---:|
| SIHRD9 v3.2 | 400 | 25 fáceis, 25 médias, 25 difíceis, 25 muito difíceis | 300 |
| Spider 1.0 dev | 1.034 | 25 easy, 25 medium, 25 hard, 25 extra | 934 |
| BIRD Mini-Dev SQLite | 500 | 2 simple, 6 moderate, 92 challenging | 400 |
| EHRSQL 2024 validação, MIMIC-IV | 1.163 | 80 respondíveis, 20 irrespondíveis | 1.063 |
| EHRSQL teste, eICU | 1.792 | 67 respondíveis, 33 irrespondíveis | 1.692 |
| EHRSQL teste, MIMIC-III | 1.786 | 67 respondíveis, 33 irrespondíveis | 1.686 |
| **Total** | **6.675** | **600** | **6.075** |

### Escolha dos estratos

- No SIHRD9 mantivemos o [prefixo de 50 perguntas](../2026-12-21-qwen-ef/sample.md) já em processamento. Acrescentamos 12 fáceis, 12 médias, 13 difíceis e 13 muito difíceis por sorteio entre as restantes, antes da avaliação das novas respostas. Só a segunda metade é aleatória.
- Em Spider, usamos a classificação de `Evaluator.eval_hardness` do avaliador fixado, aplicada à árvore SQL anotada em `dev.json`. A população tem 248, 446, 174 e 166 itens nos quatro níveis. O recorte dá peso igual aos níveis e cobre 19 dos 20 bancos. Sua EX bruta não estima diretamente a EX de desenvolvimento.
- Em BIRD, a versão local tem apenas 8 simples, 32 moderadas e 460 desafiadoras. Preservamos a proporção por arredondamento e cobrimos os 11 bancos. Dois exemplos simples não sustentam uma comparação isolada. Não usamos as pistas externas do BIRD.
- Nos três conjuntos clínicos preservamos a proporção de respondíveis e irrespondíveis arredondada para 100. EX e CM usam apenas respondíveis. Falhas e recusas indevidas permanecem no denominador. Nas irrespondíveis, separar abstenções corretas, tentativas e falhas de formato. Não equiparar a possibilidade de resposta a uma dificuldade.

O [seletor](../../research/sample100.py) ordena as posições de cada estrato pelo SHA-256 dos bytes UTF-8 de `gha-20261221-v1/{conjunto}/{estrato}/{posição}`, com posição decimal a partir de zero. Seleciona as primeiras posições até a cota, sem reposição, e intercala os estratos. O SIHRD9 começa pela sequência preservada e retoma a alternância no nível difícil. Os [hashes](samples.json) fixam a população, os estratos e a ordem de cada seleção. Os arquivos com as posições e os identificadores individuais são privados.

### Conferir a seleção

Use o ambiente e os dados autorizados do projeto, incluindo os [dados externos](../2026-12-19-transfer/README.md) e a [origem do SIHRD9](../2026-12-20-sihrd9/README.md). PyYAML 6.0.3 é necessário para esse manifesto. O comando verifica as seis seleções e grava somente posições e chaves em uma pasta privada, sem chamar modelos.

```bash
source .venv/bin/activate
mkdir -p runs
selection=$(mktemp -d "$PWD/runs/selection-XXXXXXXX")
python -m research.sample_sets --source ../../text-to-sql-chatbot --out "$selection"
```

### Avaliar um modelo local

O [estudo do Qwen no SIHRD9](../2026-12-21-qwen-ef/README.md) usa o adaptador DuckDB. Para SQLite, use uma pasta por combinação de modelo, conjunto e variante. A etapa `generate` exige a etiqueta exata do modelo já instalado no Ollama, com suporte ao esquema JSON. A auditoria e a pontuação não fazem inferência.

```bash
set -e
source .venv/bin/activate
python -m healthbench.cm --prepare
out=$(mktemp -d "$PWD/runs/local-sample-XXXXXXXX")
for stage in audit generate score
do
  python -m research.sample_local "$stage" --dataset spider --variant d1 \
    --model qwen2.5-coder:14b-instruct-q4_K_M --out "$out"
done
```

Conjuntos SQLite disponíveis em `--dataset` são `spider`, `bird`, `ehrsql`, `eicu` e `mimic_iii`. O adaptador admite `d1`, `e1` a `e5` e `f1` a `f5`. D.1 usa o vinculador original. E e F usam o perfil sem tabelas declaradas públicas. Considere essa diferença de contexto ao comparar as variantes. F.6 depende de um dicionário aprovado para o respectivo banco e fica fora desse comando. A janela do adaptador é de 8.192 tokens, com até 1.536 de saída. Um prompt no limite interrompe a rodada para revisão. Uma mudança de contexto requer outro protocolo.

A auditoria dos conjuntos de desenvolvimento usa as referências locais. Para os dois testes externos, exige o registro integral validado do estudo de transferência. Retome uma etapa com os mesmos parâmetros e pasta. Confira `outcomes.json` por posição na amostra e `summary.json` por condição. Preserve esses artefatos em `runs/`. As únicas gerações solicitadas nesta etapa são as do SIHRD9. As cinco amostras SQLite foram preparadas e auditadas.

### Avaliação final

Depois de escolher e congelar as variantes, executar o benchmark completo. Relatar separadamente o conjunto integral, as 100 usadas para ajuste e o complemento de cada partição. O complemento pode compartilhar famílias e já houve avaliações históricas. Portanto, não o tratar como teste cego. Para uma confirmação independente, reservar uma nova partição antes de qualquer ajuste. Preservar os resultados congelados do artigo, cujos experimentos não usaram estas seleções.
