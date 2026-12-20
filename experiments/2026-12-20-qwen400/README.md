# Qwen2.5-Coder 14B no SIHRD9 v3.2

[Protocolo anterior à geração](protocol.md) · [Métricas por nível](metrics.csv) · [Desfechos por pergunta](outcomes.csv) · [Tempos e tokens](performance.csv) · [Hashes da rodada](receipt.json)

## Resultado das 400 perguntas

**D.1 teve seis resultados aceitos a mais em 400.** A vantagem observada foi de 1,50 ponto percentual. O teste de McNemar bilateral exato deu p = 0,480. Os dados não estabelecem superioridade nem equivalência. Os dois métodos acertaram 123 perguntas em comum, só o agente acertou 28, só o zero-shot acertou 22 e ambos erraram 227.

| Condição | EX | CM | Exatos | Executados | Fácil | Média | Difícil | Muito difícil |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Zero-shot adaptado da UFMG | 145/400 (36,25%) | 46,16% | 143 | 318 | 73 | 38 | 25 | 9 |
| General Health Agent D.1 | 151/400 (37,75%) | 45,08% | 145 | 312 | 77 | 41 | 25 | 8 |

Cada nível tem 100 perguntas. Os ganhos líquidos vieram das fáceis (+4) e médias (+3). Nas difíceis houve oito ganhos e oito perdas. Nas muito difíceis houve três ganhos e quatro perdas. O modo exato reduziu a diferença total para 0,50 ponto percentual (36,25% contra 35,75%). O avaliador aceitou seis resultados com colunas extras para D.1 e dois para o zero-shot. Não houve aceites por conversão de séries nem abstenções.

A validação de grafia foi dispensada em 289 previsões e manteve as outras 111. Os resultados de C.3 coincidiram com os de D.1 em todas as perguntas. A vantagem observada já existia antes dessa validação. Como verificação posterior, os SQLs extraídos nas duas condições coincidiram com os do [piloto](../2026-12-20-qwen14/README.md) nas 20 perguntas geradas novamente.

### Falhas e desempenho local

O agente teve 161 resultados divergentes após execução e 88 falhas, incluindo dois limites de tempo. O zero-shot teve 173 divergências e 82 falhas, incluindo uma resposta truncada a 1.536 tokens. Das 296 respostas zero-shot entre delimitadores Markdown, 74 foram aceitas após a extração prevista. As demais 103 respostas completas vieram sem delimitadores.

O DuckDB registrou 78 erros de resolução (`BinderException`) para o agente e 72 para o zero-shot. Em um diagnóstico posterior com `EXPLAIN` sobre os mesmos SQLs em leitura, 66 e 56, respectivamente, faziam referência a uma coluna ou tabela ausente naquele ponto da consulta. Para reproduzir a contagem, selecionar as primeiras linhas dos erros com `does not have a column named` ou com `Referenced column` ou `Referenced table` e `not found`. Nenhuma consulta foi corrigida ou repontuada. Uma próxima avaliação poderia medir o efeito de validar essas referências antes de devolver o SQL.

As 800 chamadas locais somaram 7.129,7 segundos (1 h 58 min 50 s), 1.274.091 tokens de entrada e 107.519 de saída. A mediana foi de 5,15 s para o zero-shot e 5,35 s para C.3. O Ollama indicou outro modelo em uso na GPU durante parte da rodada. Os tempos refletem essa carga compartilhada. Não houve cobrança de API.

## Leitura dos resultados

O [zero-shot de Fonseca et al.](https://sol.sbc.org.br/index.php/sbbd/article/view/43992/43755) inspirou o controle `zero`. Adaptamos a instrução da Figura 2 ao DuckDB e mantivemos o esquema completo no sistema e a pergunta em português na mensagem do usuário. A versão local usa Q4_K_M no Mac em outro banco. A comparação mede a diferença entre os dois sistemas locais com o mesmo modelo. O formato de resposta, a posição do esquema e as instruções também diferem entre os dois. Não se pode isolar a contribuição da recuperação só com esse contraste.

A variante `c3` mostra o resultado antes da validação de grafia. A variante `d1` aplica o validador congelado à mesma previsão sobre um espelho SQLite dos catálogos públicos. O analisador de grafia usa o dialeto SQLite, o que pode limitar a cobertura sobre SQL do DuckDB. O agente obteve candidatos para 86 perguntas. Os exemplos do agente especializado não entraram nos prompts, inclusive no caso que se sobrepõe a um desses exemplos.

- **EX** é a fração de resultados aceitos no SIHRD9 v3.2. O modo exato exige o mesmo número de colunas após normalização. O avaliador também pode aceitar colunas adicionais e converter séries. Execução inclui consultas que retornaram resultados divergentes. Os erros, as abstenções e as saídas inválidas contam no denominador de EX. O acordo neste banco não estabelece equivalência semântica.
- **CM** é a média do [CM-DAVINT v1](../2026-12-20-cm/README.md) calculado sobre os SQLs extraídos, com zero na ausência de SQL. É sensível à forma de escrita da consulta.
- **Pares** usam a posição do manifesto a partir de zero. As colunas `only_agent` e `only_zero` mostram ganhos e perdas em relação a `zero`. A comparação com C.3 isola o efeito da validação na mesma resposta. O valor de p é exploratório. Há perguntas relacionadas, uma única rodada e exposição prévia ao conjunto de desenvolvimento.
- **Tempo** soma as durações das requisições locais. A velocidade divide os tokens de saída pelo tempo de decodificação. Auditoria, preparação, validação e execução dos SQLs ficam fora dessas medidas. Os campos de geração de D.1 ficam vazios para evitar dupla contagem.

## Reconstrução sem banco ou modelo

```bash
python3 -m research.qwen400_tables
```

O comando valida o alinhamento dos 1.200 desfechos, reconstrói as tabelas e confere os CSVs. A conferência não executa novamente as consultas.

## Nova rodada local

Na raiz do projeto, usar o ambiente de D.1, o Ollama do protocolo e uma cópia autorizada do banco e do avaliador. Ajustar os caminhos locais. A auditoria no Mac foi retomada do início após uma interrupção, com seis threads e limites de 12 GB de memória e 8 GB temporários. O cálculo de EX usa os limites do protocolo. Os dados e as previsões privadas permanecem em `runs/`.

```bash
set -e
source .venv/bin/activate
model=qwen2.5-coder:14b-instruct-q4_K_M
ollama pull "$model"
src="$(cd ../../text-to-sql-chatbot && pwd)"
db="$PWD/../../databases/sihrd9.duckdb"
mkdir -p runs
out=$(mktemp -d "$PWD/runs/qwen400-XXXXXXXX")
(cd "$src" && DATABASE_PATH="$db" .venv/bin/python -m eval.run_eval --validar) > "$out/audit.log"
python -m pip install --no-deps --target "$out/deps" duckdb==1.5.5 PyYAML==6.0.3 sqlparse==0.6.1
export PYTHONPATH="$out/deps${PYTHONPATH:+:$PYTHONPATH}"
python -m healthbench.cm --prepare
python -m research.qwen400 prepare --out "$out" --source "$src" --db "$db"
python -m research.qwen400 generate --out "$out" --source "$src" --db "$db"
ollama stop "$model"
python -m research.qwen400 score --out "$out" --source "$src" --db "$db"
```

A versão do servidor e o identificador dos pesos são conferidos antes da geração. Uma interrupção em `generate` ou `score` permite repetir a mesma etapa no mesmo diretório. O código preserva respostas salvas e verifica o protocolo e as entradas. Para medir novamente desde o início, usar outra pasta. A semente fixa não garante previsões idênticas.
