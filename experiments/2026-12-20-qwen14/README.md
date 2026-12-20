# Qwen2.5-Coder 14B no SIHRD9

[Protocolo anterior à geração](protocol.md) · [Conjunto e hashes](../2026-12-20-sihrd9/README.md) · [Resultados por pergunta](outcomes.csv) · [Comparação](metrics.csv) · [Tempos](performance.csv)

## Resultados observados

O generalista D.1 e o zero-shot adaptado da UFMG empataram em **7/20 (35%)**. Acertaram seis perguntas em comum, cada um acertou uma que o outro errou e ambos erraram as outras doze. A amostra de desenvolvimento tem cinco perguntas por nível. Não permite concluir superioridade ou equivalência entre as abordagens.

| Condição | Aceitas | Exatas | Executadas | CM médio | Fácil | Média | Difícil | Muito difícil |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Zero-shot adaptado da UFMG | 7 | 7 | 17 | 43,06% | 4 | 1 | 2 | 0 |
| Controle JSON | 7 | 6 | 16 | 44,35% | 4 | 1 | 1 | 1 |
| Agente A | 7 | 7 | 15 | 37,47% | 4 | 1 | 1 | 1 |
| Agente C.3 | 7 | 7 | 15 | 40,55% | 4 | 1 | 1 | 1 |
| Agente D.1 | 7 | 7 | 15 | 40,55% | 4 | 1 | 1 | 1 |

As últimas quatro colunas contam aceites em cinco perguntas. Todas as falhas de execução foram erros de resolução de referências no DuckDB (`BinderException`). Não houve abstenções. Na condição de SQL livre, 14 respostas vieram entre delimitadores Markdown. Após remover os delimitadores como previsto, três dessas respostas foram aceitas.

Na terceira pergunta, apenas o zero-shot livre acertou. O agente usou uma data da internação sem incluir na consulta a tabela que a continha. Na 16ª, o zero-shot livre ordenou pelo percentual acumulado e o agente ordenou pela frequência, como pedia a referência. O controle JSON e a variante A já acertaram as mesmas sete perguntas que C.3 e D.1. Não há evidência neste piloto para atribuir o acerto adicional à recuperação ou à validação de valores. Houve candidatos em cinco perguntas. A validação D.1 foi dispensada em 13 casos e manteve o SQL nos demais sete.

As 80 gerações locais terminaram normalmente, com 117.838 tokens de entrada e 8.506 de saída. Os pedidos somaram 463,9 s, com mediana de 4,02 s e taxa de decodificação de 21,6 tokens/s. O Ollama informou 10,27 GB alocados na GPU do M4 Pro. Não houve cobrança de API. O [registro de hashes](receipt.json) identifica a geração, as respostas privadas e os módulos usados para pontuar.

## Como interpretar

O [estudo de Fonseca et al.](https://sol.sbc.org.br/index.php/sbbd/article/view/43992/43755) descreve a seleção dos modelos na seção 4.1 e o prompt zero-shot na seção 4.2. Recriamos a abordagem com esquema completo, instruções em inglês, pergunta em português e retorno SQL. O prompt cita DuckDB. Usamos os mesmos pesos do Ollama em todas as condições. Os valores medidos aqui pertencem a este piloto, em outras perguntas, outro banco e outra quantização.

- `zero` é a adaptação. `json` troca o contrato de saída, inclusive a instrução para emitir um objeto. Ambos mantêm o esquema na mensagem de sistema. Em `a` o esquema e a pergunta estão juntos na mensagem do usuário.
- `a` e `c3` usam as mensagens do agente com o dialeto DuckDB. Apenas `c3` recebe candidatos dos catálogos quando disponíveis. A diferença inclui também instruções de projeção e ranking.
- `d1` herda o SQL de `c3` e verifica grafia localmente. Os campos de geração de `d1` ficam vazios para evitar duplicação de custos.
- `accepted` segue o avaliador SIHRD9 v3.2, que pode aceitar colunas extras. `exact` exige a mesma quantidade de colunas e mantém as normalizações do avaliador. `executed` inclui resultados divergentes. `failed` reúne falhas de execução, bloqueios e saídas inválidas, sem as abstenções. Cada uma das 20 perguntas tem referência SQL. Um resultado aceito não comprova equivalência semântica.
- CM é a média do [CM-DAVINT](../2026-12-20-cm/README.md). Mantivemos a pontuação no texto do SQL sem remover pontos e vírgulas. A métrica é sensível à formatação.
- A latência é o tempo de cada pedido local até a resposta. A velocidade divide os tokens gerados pela soma dos tempos de decodificação. Tempos de preparação, validação, execução e auditoria estão fora dessa razão. O cache do prompt, o aquecimento e a carga do computador podem variar.

## Conferir sem modelo ou banco

```bash
python3 -m research.qwen_tables
```

O comando reconstrói métricas e tempos a partir de 100 desfechos sem textos. A posição 0–19 segue a ordem intercalada do protocolo. As verificações não reexecutam os SQLs.

## Repetir localmente

Usar o ambiente de D.1 na raiz e uma cópia autorizada do SIHRD9. O projeto do avaliador deve ter os arquivos da versão 3.2, o ambiente e o caminho do banco configurados. Ajustar os dois caminhos conforme necessário. O servidor [Ollama](https://docs.ollama.com/api/chat) deve estar ativo em 127.0.0.1:11434. A preparação baixa os pesos e os fontes da métrica. Nenhuma pergunta vai para um serviço de inferência externo.

```bash
set -e
source .venv/bin/activate
model=qwen2.5-coder:14b-instruct-q4_K_M
ollama pull "$model"
src="$(cd ../../text-to-sql-chatbot && pwd)"
db="$PWD/../../databases/sihrd9.duckdb"
mkdir -p runs
out=$(mktemp -d "$PWD/runs/qwen14-XXXXXXXX")
(cd "$src" && DATABASE_PATH="$db" .venv/bin/python -m eval.run_eval --validar) > "$out/audit.log"
python -m pip install --no-deps --target "$out/deps" duckdb==1.5.5 PyYAML==6.0.3 sqlparse==0.6.1
export PYTHONPATH="$out/deps${PYTHONPATH:+:$PYTHONPATH}"
python -m healthbench.cm --prepare
python -m research.qwen_pilot prepare --out "$out" --source "$src" --db "$db"
python -m research.qwen_pilot generate --out "$out" --source "$src" --db "$db"
ollama stop "$model"
python -m research.qwen_pilot score --out "$out" --source "$src" --db "$db"
```

Para retomar uma geração interrompida, usar o mesmo destino e repetir apenas `generate`, depois descarregar e pontuar. Os arquivos em `runs/` contêm material privado e devem ficar fora do Git. O identificador do modelo é conferido localmente durante a rodada. Uma atualização de pesos exige um novo protocolo. O controle de semente e temperatura não garante saída idêntica entre plataformas e versões.
