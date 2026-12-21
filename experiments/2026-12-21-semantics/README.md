# Junções, representações e documentação no SIHRD9

[Protocolo anterior à coleta](protocol.md) · [Resultados por nível](metrics.csv) · [Comparações pareadas](contrasts.csv) · [Desfechos sem texto](paired.csv) · [Consumo](usage.csv) · [Hashes](receipts.json)

## Resultados nas 400 perguntas

**F.6 liderou nos quatro níveis com documentação externa.** Obteve 329 resultados aceitos e 303 exatos. Frente ao mesmo planejador sem o dicionário (F.3), o saldo foi de 61 aceites e 52 acertos exatos. No modo exato, o saldo resulta de 68 ganhos e 16 perdas. A maior diferença em aceitação apareceu no nível difícil, com 26 ganhos e quatro perdas. Das 14 regressões de aceitação no total, 11 foram divergências de resultado e três falhas de execução.

| Variante | Aceitos | Taxa | Exatos | CM | Fácil | Média | Difícil | Muito difícil | US$ est. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| D.1 · Grafia | 252 | 63,00% | 250 | 40,43% | 86 | 58 | 52 | 56 | 0,2349 |
| E.1 · Perfil | 267 | 66,75% | 263 | 41,29% | 86 | 64 | 60 | 57 | 0,3776 |
| F.3 · Plano | 268 | 67,00% | 251 | 43,95% | 85 | 63 | 58 | 62 | 0,3916 |
| F.4 · Junções | 265 | 66,25% | 244 | 43,47% | 86 | 60 | 61 | 58 | 0,4310 |
| F.5 · Representações | 277 | 69,25% | 261 | 44,87% | 86 | 67 | 65 | 59 | 0,4770 |
| F.6 · Dicionário | 329 | 82,25% | 303 | 45,35% | 94 | 81 | 80 | 74 | 0,3920 |

O avaliador v3.2 aceita projeções adicionais. O modo exato exige a mesma quantidade de colunas depois da normalização. CM-DAVINT mede componentes do SQL. Nenhuma dessas medidas garante equivalência semântica. As colunas de dificuldade indicam o número de acertos em 100 perguntas.

Cada célula abaixo mostra ganhos / perdas, diferença em pontos percentuais e p ajustado. Aplicamos McNemar exato bilateral e a correção de Holm em uma família de nove testes de aceitação nas 400 perguntas.

| Variante | vs. D.1 | vs. E.1 | vs. F.3 |
|---|---:|---:|---:|
| F.4 · Junções | 35 / 22 (+3,25 p.p., p = 0,556) | 26 / 28 (-0,50 p.p., p = 1,000) | 16 / 19 (-0,75 p.p., p = 1,000) |
| F.5 · Representações | 47 / 22 (+6,25 p.p., p = 0,021) | 37 / 27 (+2,50 p.p., p = 0,972) | 28 / 19 (+2,25 p.p., p = 0,972) |
| F.6 · Dicionário | 89 / 12 (+19,25 p.p., p < 0,001) | 77 / 15 (+15,50 p.p., p < 0,001) | 75 / 14 (+15,25 p.p., p < 0,001) |

As três diferenças de F.6 atingiram o limiar de 5% após ajuste. Sem documentação, F.5 obteve o maior total de aceites. Sua vantagem atingiu esse limiar apenas contra D.1. F.5 perdeu três acertos líquidos no nível muito difícil contra F.3 e terminou com dois acertos exatos a menos que E.1 no conjunto completo. F.4 perdeu três aceites líquidos e sete acertos exatos contra F.3. Não há evidência aqui para incorporar F.4 por padrão.

Este é um estudo de desenvolvimento com perguntas relacionadas, uma geração por condição e controles históricos. A dependência entre itens, a variabilidade de geração e mudanças do provedor limitam a interpretação dos testes. Os p ajustados se referem à aceitação total. Os outros desfechos são descritivos. A transferência para um banco com documentação criada independentemente continua em aberto.

## Falhas anteriores

Das 98 falhas comuns a D.1 e E.1–E.5, F.4 recuperou 13, F.5 recuperou 22 e F.6 recuperou 51 (40 exatas). As três novas variantes juntas cobriram 61 das 98. Das 85 que persistiram após F.1–F.3, os novos braços recuperaram respectivamente quatro, 14 e 41 (34 exatas em F.6). Ao menos um dos três acertou 50 dessas 85. Restam **35 perguntas sem acerto em todo o histórico de D.1, E.1–E.5 e F.1–F.6**.

Na classificação qualitativa local das 98 falhas, feita antes desta coleta, F.6 recuperou 18 das 37 perguntas sobre data do evento, nove das dez sobre significado dos códigos, seis das sete sobre definição de indicadores e 14 das 19 sobre projeção, ranking e empates. A definição do papel temporal foi recuperada nas 37 perguntas. F.6 referenciou a data de saída em 21 delas e F.3 em nenhuma. Fora desse grupo ainda houve 57 ganhos e 14 perdas de F.6 frente a F.3. Nenhum dos três novos braços recuperou as nove falhas de cobertura geográfica. Os grupos são exploratórios, sem adjudicação independente. Os rótulos privados não entram na geração nem nas tabelas por pergunta.

F.5 acertou os quatro casos classificados como precisão monetária e os cinco de ausência ou validade. Nas 400 perguntas, F.5 acertou 18 que F.6 perdeu, e F.6 acertou 70 que F.5 perdeu. Essa complementaridade sugere testar um planejador que receba as duas fontes. Somar acertos depois de ver o gabarito não estima o desempenho de uma combinação executável.

## Execução e consumo

| Variante | Executadas | Exatas | Colunas extras | Divergências | Abstenções | Tempo excedido | Outras falhas | Mediana | P95 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| D.1 · Grafia | 394 | 250 | 2 | 142 | 3 | 2 | 1 | 5,16 s | 14,04 s |
| E.1 · Perfil | 398 | 263 | 4 | 131 | 1 | 0 | 1 | 4,71 s | 14,41 s |
| F.3 · Plano | 396 | 251 | 17 | 128 | 3 | 0 | 1 | 5,43 s | 13,97 s |
| F.4 · Junções | 395 | 244 | 21 | 130 | 4 | 0 | 1 | 6,13 s | 16,32 s |
| F.5 · Representações | 394 | 261 | 16 | 117 | 3 | 0 | 3 | 7,15 s | 17,07 s |
| F.6 · Dicionário | 394 | 303 | 26 | 65 | 2 | 0 | 4 | 5,68 s | 14,52 s |

As 1.200 gerações na camada padrão tiveram IDs distintos e formato válido. O lote levou 458,91 segundos com até 20 chamadas concorrentes e custou aproximadamente US$ 1,30 às tarifas históricas, excluindo os controles. Mediana e P95 medem o tempo por requisição. O computador também executava outro experimento, o que pode influenciar latência e falhas por limites de recursos. Abstenções e falhas permanecem no denominador.

A pontuação local levou 692 segundos até a última consulta. Houve 1.183 resultados executados, com 90 reutilizações locais de consultas idênticas. As oito falhas restantes além das nove recusas foram três de resolução de nomes ou tipos, duas de análise sintática e três de operação não implementada. A validação de grafia não alterou as previsões. O exportador recalculou o CM de cada nova previsão.

## O que cada variante recebe

Usamos o plano de [F.3](../2026-12-20-inference/README.md), a recuperação e os perfis de E.1 e a validação local de grafia de D.1. Cada variante acrescenta uma evidência em separado. Não há combinação entre elas. O GPT-6 Luna recebe esquema, pergunta e evidências em uma chamada, sem exemplos, segunda tentativa semântica, gabaritos ou resultados do avaliador. A avaliação local preserva a política de séries de D.1 em DuckDB. Os três controles históricos foram conferidos por posição, pergunta, hashes e desfechos. Todos os braços usam as mesmas 400 perguntas respondíveis de desenvolvimento, 100 por nível.

- **F.4, junções.** Para os pares candidatos de E.2, calcula qual fração das linhas de origem com chave não nula teria correspondência e qual fração das chaves de destino seria alcançada. Sinaliza amostra incompleta, nomes diferentes, domínio pequeno, possibilidade de perda ou multiplicação de linhas. Registra pares declarados em chaves estrangeiras. Neste banco encontrou 19 candidatos e nenhum par declarado. A coincidência de valores não comprova uma relação semântica.
- **F.5, representações.** Procura padrões de preenchimento frequente, como strings vazias e dígitos repetidos, entre os seis valores mais comuns. Exige 20 ocorrências e 2% dos não nulos. Zero pode ser válido. Estima a escala de um a seis dígitos que cobre 99% das frações, com pelo menos 20 valores fracionários. Compara distribuições condicionais de campos numéricos de nomes relacionados, com grupos de pelo menos 20 linhas. Encontrou 33 campos com possíveis marcadores, dez com escala estimada e quatro pares condicionais. O perfil não determina a unidade de medida.
- **F.6, dicionário.** Recupera até 12 definições de tabelas e colunas existentes no esquema autorizado. Ordena pelo peso lexical de termos da pergunta com BM25 sobre prefixos e dá preferência a campos de data e hora quando identifica uma expressão temporal. O extrator ignora seções de regras, exemplos, junções e consultas. Revisamos as 74 descrições elegíveis após filtragem e conferimos cada trecho enviado. Houve ao menos uma definição em 399 perguntas e 12 em 334.

Os [perfis](../../healthbench/linking/semantics.py) usam as primeiras 20 mil linhas ou, para destinos públicos em F.4, até 50 mil. A ordem física pode enviesar a amostra. Os perfis contêm estatísticas e padrões. O contexto comum pode incluir literais de catálogos públicos autorizados. As linhas das internações ficam locais. Os filtros de texto não garantem privacidade nem impedem toda instrução maliciosa. Use apenas fontes confiáveis autorizadas para o provedor.

A [recuperação documental](../../healthbench/linking/documentation.py) é genérica. Para F.6 o adaptador fornece o dicionário previamente escrito para o sistema de origem (`knowledge/sihrd9.yaml`, última alteração no commit `453ac65`, SHA-256 no protocolo). Suas definições incluem convenções de negócio que não se deduzem unicamente dos valores observados. Mesmo sem sobreposição literal com as perguntas, o dicionário e o benchmark podem refletir as mesmas escolhas de projeto. Esse braço mede o uso de documentação disponível. Ele não demonstra descoberta autônoma das convenções.

## Transferência da implementação

Os [testes](../../tests/test_semantics_f.py) exercitam os perfis em SQLite e DuckDB, esquemas sem relação entre si, autorização de tabelas, abstenção e bloqueio de escrita. Também serializamos os novos blocos localmente em 20 bancos Spider dev (80 tabelas, 1.034 perguntas) e 11 BIRD Mini-Dev (75 tabelas, 500 perguntas). Para verificar a interface de F.6 foram usadas descrições sintéticas de tabelas. Essa verificação não mede acurácia em outro banco.

O [comando SQLite](../../healthbench/semantic_ask.py) aceita `--variant f4`, `f5` ou `f6`. Somente F.6 exige `--dictionary`. Exemplo de formato JSON com um esquema fictício, também aceito em YAML com PyYAML instalado.

```json
{"tables":{"orders":{"description":"Orders placed by customers.","columns":{"closed":{"desc":"Date of settlement."}}}}}
```

## Reprodução

Apenas com a biblioteca padrão, confira as tabelas publicadas, os controles, os nove testes e o consumo agregado.

```bash
python3 -m research.semantics_tables
```

A repetição com inferência requer os [arquivos privados e o ambiente do estudo brasileiro](../2026-12-20-sihrd9/README.md), autorização para envio dos contextos, o dicionário e os três lotes privados anteriores. Ative a venv de D.1 na raiz. Defina `base` para D.1 com séries, `prev` para E e `first` para F.1–F.3. Use uma pasta nova. A primeira auditoria sem limite de memória foi interrompida. A preparação usou a auditoria completa feita na mesma máquina para o mesmo snapshot, com seis threads, limite de 20 GB e até 12 GB temporários. O log das 400 referências coincidiu byte a byte com o da rodada anterior. O bloco abaixo repete essa auditoria com os mesmos limites.

```bash
set -e
source_dir="$(cd ../../text-to-sql-chatbot && pwd)"
db="$PWD/../../databases/sihrd9.duckdb"
: "${base:?defina D.1}" "${prev:?defina E}" "${first:?defina F.1 a F.3}"
mkdir -p runs
out=$(mktemp -d "$PWD/runs/f456-luna-XXXXXXXX")
(cd "$source_dir" && DATABASE_PATH="$db" .venv/bin/python - --validar <<'PY'
from eval import run_eval
from src.db import Database
class BoundedDatabase(Database):
    def __init__(self):
        super().__init__(threads=6)
        self._con.execute("SET memory_limit='20GB'")
        self._con.execute("SET max_temp_directory_size='12GB'")
run_eval.Database = BoundedDatabase
raise SystemExit(run_eval.main())
PY
) > "$out/audit.log"
python -m pip install --no-deps --target "$out/deps" duckdb==1.5.5 PyYAML==6.0.3 sqlparse==0.6.1
export PYTHONPATH="$out/deps${PYTHONPATH:+:$PYTHONPATH}"
python -m healthbench.cm --prepare
python -m research.semantics prepare --out "$out" --base "$base" --prev "$prev" --first "$first" --source "$source_dir" --db "$db"
```

Revise localmente os blocos de evidência e as definições antes da geração. Somente o comando seguinte chama a API. A ordem de submissão intercala variantes por pergunta com semente fixa. Repita o mesmo comando para retomar uma coleta interrompida.

```bash
python -m research.semantics generate --out "$out" --workers 20
```

A pontuação usa oito threads, 20 GB de memória e até 8 GB temporários. Limites por SQL de 30 segundos, 100 mil linhas e 32 MB de resultado. Para acompanhar a coleta, acrescente `--follow` a `score`. Somente execuções concluídas de SQL idêntico para a mesma pergunta podem ser reaproveitadas entre os três novos braços.

```bash
python -m research.semantics score --out "$out" --base "$base" --source "$source_dir" --db "$db"
python -m research.semantics_freeze --out "$out" --base "$base" --prev "$prev" --first "$first" --source "$source_dir"
```

O exportador valida os registros privados e grava derivados em `$out/aggregates`. Cada linha de `paired.csv` corresponde a uma posição do manifesto. As colunas `common98` e `common85` indicam falhas históricas, e `definitions` conta definições recuperadas. A análise pública não contém perguntas, SQL, planos, textos do dicionário nem linhas do banco. O custo estimado usa as [tarifas históricas](../2026-12-20-variability/README.md). O estudo em DuckDB é independente do manuscrito congelado em SQLite.
