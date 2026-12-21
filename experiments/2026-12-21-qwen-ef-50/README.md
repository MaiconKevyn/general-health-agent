# Qwen e Luna nas primeiras 50 perguntas intercaladas do SIHRD9

**E.4 teve o maior EX do Qwen, com um acerto líquido a mais que D.1.** Houve dois ganhos e uma perda. Nenhum dos 11 contrastes com D.1 nem dos três com F.3 atingiu 5% após Holm. Os dados não estabelecem superioridade ou equivalência. Os ganhos e perdas na tabela usam D.1 do respectivo modelo como referência.

| Variante | EX Qwen | CM Qwen | Exatos Qwen | Ganhos/perdas Qwen | EX Luna | CM Luna | Exatos Luna | Ganhos/perdas Luna |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| D.1 · Controle | 15/50 (30%) | 48,01% | 13 | — | 19/50 (38%) | 38,63% | 19 | — |
| E.1 · Perfil | 14/50 (28%) | 48,84% | 13 | 1/2 | 20/50 (40%) | 39,34% | 20 | 4/3 |
| E.2 · Relações | 14/50 (28%) | 47,61% | 13 | 0/1 | 21/50 (42%) | 43,70% | 20 | 4/2 |
| E.3 · Valores | 14/50 (28%) | 46,56% | 12 | 1/2 | 19/50 (38%) | 40,21% | 19 | 3/3 |
| E.4 · Tempo | 16/50 (32%) | 46,54% | 15 | 2/1 | 22/50 (44%) | 39,76% | 21 | 4/1 |
| E.5 · Combinação | 13/50 (26%) | 48,69% | 12 | 1/3 | 19/50 (38%) | 42,06% | 19 | 3/3 |
| F.1 · Contrastes | 14/50 (28%) | 46,42% | 13 | 2/3 | 19/50 (38%) | 39,70% | 18 | 3/3 |
| F.2 · Ambiguidade | 13/50 (26%) | 43,09% | 13 | 2/4 | 19/50 (38%) | 40,39% | 19 | 2/2 |
| F.3 · Plano | 9/50 (18%) | 42,10% | 9 | 1/7 | 23/50 (46%) | 46,06% | 18 | 5/1 |
| F.4 · Junções | 12/50 (24%) | 42,41% | 12 | 0/3 | 24/50 (48%) | 46,75% | 19 | 6/1 |
| F.5 · Representações | 9/50 (18%) | 44,29% | 9 | 1/7 | 26/50 (52%) | 48,88% | 23 | 8/1 |
| F.6 · Dicionário | 11/50 (22%) | 44,30% | 11 | 2/6 | 37/50 (74%) | 49,49% | 33 | 18/0 |

## O efeito do plano e da documentação

No Qwen, a mudança de D.1 para F.3 reduziu o total de 15 para 9 acertos. F.6 acrescentou o dicionário ao plano de F.3 e chegou a 11, com quatro ganhos e duas perdas frente a F.3 (p ajustado = 1). Frente a D.1, cinco das seis perdas de F.6 foram consultas que executaram e retornaram resultados divergentes. A outra foi um erro de conversão. F.6 não teve truncamentos.

No Luna, os mesmos três totais foram 19, 23 e 37. F.6 ganhou 14 e perdeu zero frente a F.3. Em F.6, os modelos acertaram dez perguntas em comum, apenas o Qwen acertou uma, apenas o Luna acertou 27 e ambos falharam em 12. Entre as 12 muito difíceis, os resultados foram 0/12 e 9/12, respectivamente. O efeito observado com o Luna merece investigação por modelo. O recorte não isola o efeito de quantização, instruções ou capacidade de planejamento.

O maior CM do Qwen veio de E.1 (48,84%), que acertou duas perguntas a menos que E.4 (CM de 46,54%). E.5 chegou a 47 execuções, mas 34 divergiram. A avaliação por componentes e a cobertura de execução respondem a perguntas diferentes da aceitação de resultados.

## Operação local

Foram 550 respostas em 13.330,66 segundos de geração acumulada (3 h 42 min, mediana de 24,10 s). O Ollama registrou 2.551.976 tokens de entrada, 80.064 de saída e um máximo de 6.338 tokens de entrada por chamada. O custo incremental de API foi zero. O tempo não inclui a preparação ou a pontuação. Houve cinco truncamentos na mesma pergunta e oito abstenções, todas em F.2.

A pontuação das 550 respostas começou ao concluir o recorte, em uma cópia privada verificada por hash. Durou cerca de quatro minutos em paralelo à geração da extensão. Foram 453 execuções concluídas, incluindo 187 reutilizações de SQL idêntico na mesma pergunta, 89 falhas (incluindo dois limites de tempo) e oito abstenções. Dos 139 resultados aceitos, 132 foram exatos e sete tinham colunas adicionais. A etapa de validação local manteve todos os SQLs. Os tempos e eventuais limites de execução podem depender da carga da máquina.

## Como interpretar

O [desenho inicial](../2026-12-21-qwen-ef/protocol.md) previa 400 perguntas. Por tempo de execução, o [recorte](../2026-12-21-qwen-ef/sample.md) foi definido durante a geração, após 25 perguntas completas e antes da pontuação das novas respostas. Mantivemos as primeiras 13 fáceis, 13 médias, 12 difíceis e 12 muito difíceis na ordem intercalada do manifesto. A [extensão para 100 perguntas](../2026-12-21-qwen-ef/sample100.md) contém essas mesmas 50. Os dois recortes se sobrepõem e devem ser analisados separadamente. O prefixo pode concentrar temas. Cada pergunta vale dois pontos percentuais no total. A amostra é de desenvolvimento e não permite estimar diretamente o resultado das 400.

O avaliador v3.2 mede **EX** pela aceitação dos resultados do SQL. Inclui igualdade após normalização, colunas adicionais aceitas e conversões de séries. Todas as perguntas são respondíveis. Erros e abstenções permanecem no denominador. **CM** é a média de CM-DAVINT v1, com zero quando não há SQL. A concordância de resultados ou de componentes não prova equivalência semântica. A análise se limita a este recorte do SIHRD9 e ao seu avaliador.

Reaproveitamos por posição os controles históricos do [Qwen](../2026-12-20-qwen400/README.md) e do Luna e os resultados de [E.1–E.5](../2026-12-20-discovery/README.md), [F.1–F.3](../2026-12-20-inference/README.md) e [F.4–F.6](../2026-12-21-semantics/README.md) do Luna. Uma geração por combinação, com as mesmas perguntas, instruções da variante e evidências. O código valida os hashes dos contextos, o esquema e a ordem. Apenas a execução do Qwen nas 11 variantes é nova. A validação de grafia é local em todas as variantes. Não usamos a autocorreção G.1. D.1 do Qwen usou Ollama 0.40.24 e a rodada nova usou 0.40.25 com os mesmos pesos. Provedor, data e decodificação também diferem entre modelos.

A auditoria conferiu as 400 referências. Uma pergunta do recorte coincide com um exemplo do sistema de origem. O agente não recebeu os exemplos. F.6 usa definições externas do dicionário desse sistema, cuja elaboração pode ter relação com o desenvolvimento das perguntas. Seu efeito mede o uso de documentação disponível. Não se pode atribuí-lo à descoberta autônoma de regras de negócio.

## Conferir sem modelo, banco ou dados privados

Na raiz, execute `python3 -c "from research import qwen_ef_tables as t; t.verify(t.STUDY.with_name('2026-12-21-qwen-ef-50'))"`. O verificador cruza os [desfechos novos](outcomes.csv) com os estudos históricos e reconstrói os quatro CSVs abaixo. A verificação não executa o SQL.

- [Matriz pareada](matrix.csv) com EX, CM, acertos exatos, variação sobre D.1 do mesmo modelo e acertos comuns e exclusivos por nível.
- [Métricas](metrics.csv) com contagens, cobertura, abstenções, erros e transições relativas a D.1.
- [Contrastes](contrasts.csv) com McNemar bilateral exato e ajuste de Holm em duas famílias exploratórias. Uma reúne 11 comparações do Qwen com D.1 e a outra reúne três comparações com F.3. Dependências entre perguntas e a escolha do recorte limitam a interpretação.
- [Uso](usage.csv) com tempos, tokens, falhas de formato, truncamentos e reaproveitamento de SQL idêntico executado com sucesso na mesma pergunta. Os [hashes](receipt.json) identificam os registros locais.

## Medir novamente em ambiente autorizado

A nova medição requer os artefatos privados dos estudos anteriores, incluindo o catálogo local de D.1, os contextos congelados do Luna, o banco autorizado e o projeto do avaliador. Ajuste os caminhos. O comando de preparação confere os hashes e exige a mesma cópia do banco da preparação de D.1, incluindo tamanho e data de modificação. A auditoria no Mac usou seis threads, 20 GB de memória e 12 GB temporários. A pontuação segue os limites próprios do protocolo.

```bash
set -e
source .venv/bin/activate
model=qwen2.5-coder:14b-instruct-q4_K_M
ollama pull "$model"
src="$(cd ../../text-to-sql-chatbot && pwd)"
db="$PWD/../../databases/sihrd9.duckdb"
base="$PWD/runs/sih-luna-Unl7NQXX"
e="$PWD/runs/e-luna-ItSHUtAY"
f="$PWD/runs/f-luna-oc87ISeC"
h="$PWD/runs/f456-luna-fJuFN4fm"
out=$(mktemp -d "$PWD/runs/qwen-ef-XXXXXXXX")
(cd "$src" && DATABASE_PATH="$db" .venv/bin/python -m eval.run_eval --validar) > "$out/audit.log"
python -m pip install --no-deps --target "$out/deps" duckdb==1.5.5 PyYAML==6.0.3 sqlparse==0.6.1
export PYTHONPATH="$out/deps${PYTHONPATH:+:$PYTHONPATH}"
python -m healthbench.cm --prepare
for stage in prepare generate score
do
  python -m research.qwen_ef_sample "$stage" --size 50 --out "$out" --source "$src" --db "$db" --base "$base" --e "$e" --f "$f" --f456 "$h"
done
```

A coleta original começou com `research.qwen_ef`. O módulo `research.qwen_ef_sample` restringe a mesma ordem e o mesmo gerador ao prefixo registrado, permitindo reproduzir o recorte diretamente. Para retomar uma etapa interrompida, repita apenas essa etapa e as seguintes com os mesmos caminhos. Preserve as previsões anteriores. Uma semente fixa não garante identidade entre execuções. Perguntas, banco, SQL, planos, perfis e relatórios detalhados ficam locais. Este experimento em DuckDB é separado do manuscrito sobre SQLite.
