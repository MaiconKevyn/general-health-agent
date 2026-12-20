# Descoberta de esquema e valores em português

O [protocolo](protocol.md) fixa a comparação com D.1-DuckDB. O experimento usa uma resposta nova do GPT-6 Luna por pergunta e variante, sem exemplos do especialista. O modelo recebe o mesmo esquema e os mesmos candidatos de D.1, mais os blocos abaixo. A validação de grafia e o avaliador de resultado SQL continuam os mesmos. Todas as perguntas são respondíveis.

## Resultados nas 400 perguntas

[Métricas por nível](metrics.csv) · [Desfechos pareados sem texto](paired.csv) · [Tokens, latência e custo](usage.csv) · [Hashes e contagens](receipts.json)

**E.1 obteve o maior número de resultados aceitos.** A diferença de 15 perguntas equivale a 3,75 pontos percentuais em relação ao controle histórico. Em 32 perguntas E.1 acertou onde D.1 havia errado. Em 17 aconteceu o inverso. Das 15 respostas líquidas a mais, 14 vêm dos níveis médio e difícil. Oito dessas 14 vêm do nível difícil.

| Variante | Aceitos | Taxa | Exatos | CM médio | Ganhos / perdas | Δ p.p. | p de Holm | US$ est. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| D.1 com séries | 252 | 63,00% | 250 | 40,43% | — | — | — | 0,2349 |
| E.1 Perfil | **267** | **66,75%** | **263** | 41,29% | 32 / 17 | +3,75 | 0,222 | 0,3776 |
| E.2 Relações | 256 | 64,00% | 253 | 42,72% | 21 / 17 | +1,00 | 1,000 | 0,2606 |
| E.3 Valores | 253 | 63,25% | 248 | 41,04% | 24 / 23 | +0,25 | 1,000 | 0,2432 |
| E.4 Tempo | 258 | 64,50% | 255 | 39,74% | 23 / 17 | +1,50 | 1,000 | 0,2593 |
| E.5 União | 255 | 63,75% | 250 | **43,10%** | 24 / 21 | +0,75 | 1,000 | 0,4083 |

Cada nível contém 100 perguntas. As contagens abaixo também são percentuais.

| Nível | D.1 | E.1 | E.2 | E.3 | E.4 | E.5 |
|---|---:|---:|---:|---:|---:|---:|
| Fácil | 86 | 86 | 84 | 86 | 84 | 84 |
| Médio | 58 | 64 | 59 | 61 | 61 | 62 |
| Difícil | 52 | 60 | 55 | 51 | 55 | 55 |
| Muito difícil | 56 | 57 | 58 | 55 | 58 | 54 |

O avaliador v3.2 permite projeções com colunas adicionais. Com a mesma aridade e as normalizações do modo exato, E.1 conserva 13 acertos líquidos a mais (30 ganhos e 17 perdas). E.5 empata com D.1 nesse critério apesar de obter o maior CM. A semelhança média de componentes mede uma propriedade diferente da concordância do resultado. Nenhum dos dois critérios garante equivalência semântica.

O teste exato bilateral de McNemar de E.1 contra D.1 produziu p = 0,0444 antes da correção e p = 0,2219 após Holm. Nenhum dos cinco contrastes passou o limiar de 5% após ajuste. O conjunto é de desenvolvimento, há perguntas relacionadas e uma única resposta por condição. A coleta do controle foi anterior à das variantes. A melhor posição observada de E.1 justifica replicação independente. Ainda não demonstra melhora geral.

### Diagnóstico exploratório

- Todos os seis métodos acertaram as mesmas 202 perguntas e erraram as mesmas 98. Nos outros 100 casos houve pelo menos uma discordância. O saldo agregado pode ocultar perdas para usuários específicos.
- A descoberta levou 3,50 s no banco local e produziu perfis de 123 colunas, 19 relações candidatas e evidências sobre quatro datas. E.3 encontrou de um a quatro candidatos adicionais em 206 perguntas. Nesse grupo, D.1 acertou 117 e E.3 acertou 118. Nas 194 sem candidatos, ambos acertaram 135. A presença de candidatos depende da pergunta, portanto os grupos não são intercambiáveis.
- Em análise posterior dos SQLs executados, identificamos 41 perguntas nas quais a referência usava a data de saída sem usar a data de entrada e D.1 fez o inverso. D.1 acertou 2 dessas 41. E.4 acertou 4 e manteve a divergência de campos em 39. Essa seleção depende do erro do controle e serve para diagnóstico local. A cronologia observada é insuficiente para determinar a convenção institucional. Nenhuma preferência por campo foi incorporada ao agente.

Das 2.000 novas respostas, 1.974 tiveram execução concluída, incluindo 163 reaproveitamentos de SQL idêntico por pergunta. Houve 1.269 acertos exatos, 20 aceites com colunas extras, 685 divergências, oito abstenções indevidas e 18 falhas (13 de vinculação, quatro de operação sem suporte e uma de validação). Nenhum estouro de tempo nos cinco braços novos. A validação de grafia não mudou previsões. As 400 perguntas por braço permanecem no denominador.

Foram 2.000 IDs de resposta distintos na camada padrão, com 586,84 s de coleta em lote. O custo estimado das novas gerações foi de US$ 1,5490 pelas [tarifas históricas](../2026-12-20-variability/README.md), sem cobrar novamente o controle. E.1 usou em média 4.631 tokens de entrada por pergunta e E.5 usou 5.518, ante 1.897 de D.1. Os tempos por chamada em `usage.csv` excluem a execução local. A estimativa não substitui a fatura.

## Intervenções

| Braço | Evidência adicional | Limitação |
|---|---|---|
| E.1 | Para cada coluna elegível, número de valores distintos, proporção nula, concentração no valor mais frequente e formato textual predominante. | Perfil de amostra, sem atribuir significado ou unidade ao campo. |
| E.2 | Chaves primárias, relações candidatas, cobertura de valores distintos e sinais de repetição da origem. | Sobreposição não garante que dois códigos representam a mesma entidade. |
| E.3 | Busca em vocabulários maiores, ignorando acentos e separadores, com aproximação para palavras longas. | O modelo recebe os candidatos, inclusive ambiguidades. A seleção pode trazer resultados irrelevantes. |
| E.4 | Limites anuais das datas tipadas e proporções anteriores, iguais ou posteriores em pares de colunas da mesma tabela. | A ordem de eventos não define qual data a instituição usa para um indicador. |
| E.5 | União exata dos quatro blocos, em uma só chamada. | Mais tokens e possíveis conflitos entre evidências. |

O [módulo geral](../../healthbench/linking/discovery.py) funciona com conexões SQLite e DuckDB. O único componente que conhece as tabelas autorizadas é o [adaptador histórico](../../research/sihrd9.py). A lista determina acesso e os catálogos liberados para recuperação de valores. Nenhuma tabela recebe regras de interpretação. A geração lê arquivos preparados contendo somente pergunta e evidências, além do esquema comum. As referências ficam no avaliador. A exposição das evidências é limitada a metadados agregados e valores de catálogos autorizados. Os filtros não garantem anonimização.

Os perfis usam até 20 mil linhas por tabela ou 50 mil nos catálogos públicos. São as primeiras linhas disponíveis, sem garantia de amostragem aleatória ou de ordem entre versões. A indicação de completude acompanha cada perfil. E.2 procura chaves declaradas de uma coluna ou colunas únicas sem nulos observadas integralmente em pelo menos 20 linhas. Chaves compostas são listadas separadamente. Candidatos de mesmo nome exigem cobertura de pelo menos 50% quando ela pode ser calculada. Com nomes diferentes exigimos alvo completo, ao menos 50 valores distintos de origem e cobertura de 97%, evitando coincidências em intervalos inteiros densos. A ausência de repetição em uma amostra não estabelece unicidade.

E.3 consulta sequências de até seis palavras e preserva os zeros à esquerda. Para palavras alfabéticas com seis ou mais caracteres, a aproximação exige prefixo comum de três caracteres, diferença de tamanho de até um e similaridade de ao menos 0,88. Há no máximo 12 candidatos, sem cortar um grupo de chaves normalizadas iguais. E.4 usa agregação sobre todas as linhas para datas tipadas, até 12 pares por tabela e pelo menos dez pares não nulos. Só os anos extremos e proporções entram no contexto.

## Reproduzir

O verificador das contagens, pares, CM e contrastes requer apenas a biblioteca padrão.

```bash
python3 -m research.discovery_tables
```

Para outra medição são necessários o ambiente de D.1, os mesmos arquivos autorizados do [estudo brasileiro](../2026-12-20-sihrd9/README.md), o lote privado D.1 com as duas políticas de execução e o ambiente do especialista para a auditoria. Configure `base` para esse lote. Os comandos partem da raiz com a venv do General Health Agent ativa. A fase de coleta exige autorização para transmitir a pergunta, esquema e evidências ao provedor. Não copie os arquivos privados para o Git.

```bash
set -e
source_dir="$(cd ../../text-to-sql-chatbot && pwd)"
db="$PWD/../../databases/sihrd9.duckdb"
: "${base:?defina base com o diretório da rodada D.1 original}"
mkdir -p runs
out=$(mktemp -d "$PWD/runs/e-luna-XXXXXXXX")
(cd "$source_dir" && DATABASE_PATH="$db" .venv/bin/python -m eval.run_eval --validar) > "$out/audit.log"
python -m pip install --no-deps --target "$out/deps" duckdb==1.5.5 PyYAML==6.0.3 sqlparse==0.6.1
export PYTHONPATH="$out/deps${PYTHONPATH:+:$PYTHONPATH}"
python -m healthbench.cm --prepare
python -m research.discovery prepare --out "$out" --base "$base" --source "$source_dir" --db "$db"
```

Somente o próximo comando consome a API. A ordem intercala variantes por pergunta com semente fixa. A retomada no mesmo diretório ignora previsões já gravadas e verifica sua identidade.

```bash
python -m research.discovery generate --out "$out" --workers 20
```

A pontuação é local. Para acompanhar a geração em andamento, o comando de pontuação aceita `--follow`. A validação de grafia ocorre antes da execução. A mesma consulta final na mesma pergunta pode usar a pontuação já calculada em outro braço E após execução concluída. A geração e o custo continuam independentes. Não reutilizamos execuções com falhas. Cada pergunta tem seu próprio cache. Limite de 30 segundos, 100 mil linhas e 32 MB de resultado, oito threads, 20 GB de memória e 8 GB temporários.

```bash
python -m research.discovery score --out "$out" --base "$base" --source "$source_dir" --db "$db"
python -m research.discovery_freeze --out "$out" --base "$base" --source "$source_dir"
```

A exportação verifica hashes e IDs e escreve em `$out/aggregates`. Outra geração pode produzir SQL diferente. Conferir os arquivos derivados não equivale a repetir a inferência. O controle histórico e os braços novos não foram executados simultaneamente. Houve outros processos na máquina durante a rodada, inclusive experimentos locais. Não interprete diferenças de tempo como efeito causal.

## Verificações de generalidade

Os testes em `tests/test_discovery.py` criam tabelas temporárias, trocam nomes entre domínios e exercitam SQLite e DuckDB. Verificam chaves simples e compostas, datas, colisões, busca aproximada, catálogo de 5 mil códigos, ausência de literais privados no contexto, recusa, proteção contra escrita e uma única chamada simulada por pergunta. A inspeção de imports e literais ajuda a detectar acoplamento com a avaliação. Ela não substitui validação de desempenho em outros domínios.

Em uma verificação local adicional, montamos os cinco contextos nas 1.034 perguntas do Spider dev (20 bancos, 80 tabelas) e nas 500 do BIRD Mini-Dev (11 bancos, 75 tabelas). Para cada questão, com as tabelas físicas usadas localmente como vocabulários, E.5 foi igual à união dos quatro blocos e pôde ser serializada em JSON. Essa verificação não chamou o provedor, não gerou SQL e não mediu acurácia nessas bases.
