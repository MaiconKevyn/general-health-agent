# Qwen e Luna no SIHRD9 com 100 perguntas

A rodada local prevê 1.100 gerações do Qwen2.5-Coder 14B em 11 variantes. A análise pareada será publicada após concluir e verificar a avaliação.

## Como interpretar

O [desenho inicial](protocol.md) previa 400 perguntas. Por tempo de execução, o [recorte](sample.md) foi definido durante a geração, após 25 perguntas completas e antes da pontuação das novas respostas. Mantivemos as primeiras 13 fáceis, 13 médias, 12 difíceis e 12 muito difíceis na ordem intercalada do manifesto. Antes da pontuação ampliamos o grupo para [100 perguntas](sample100.md), sorteando mais 12 fáceis, 12 médias, 13 difíceis e 13 muito difíceis entre as restantes. O prefixo pode concentrar temas. Cada pergunta vale um ponto percentual no total. A amostra é de desenvolvimento e não permite estimar diretamente o resultado das 400.

O avaliador v3.2 mede **EX** pela aceitação dos resultados do SQL. Inclui igualdade após normalização, colunas adicionais aceitas e conversões de séries. Todas as perguntas são respondíveis. Erros e abstenções permanecem no denominador. **CM** é a média de CM-DAVINT v1, com zero quando não há SQL. A concordância de resultados ou de componentes não prova equivalência semântica. A análise se limita a este recorte do SIHRD9 e ao seu avaliador.

Reaproveitamos por posição os controles históricos do [Qwen](../2026-12-20-qwen400/README.md) e do Luna e os resultados de [E.1–E.5](../2026-12-20-discovery/README.md), [F.1–F.3](../2026-12-20-inference/README.md) e [F.4–F.6](../2026-12-21-semantics/README.md) do Luna. Uma geração por combinação, com as mesmas perguntas, instruções da variante e evidências. O código valida os hashes dos contextos, o esquema e a ordem. Apenas a execução do Qwen nas 11 variantes é nova. A validação de grafia é local em todas as variantes. Não usamos a autocorreção G.1. D.1 do Qwen usou Ollama 0.40.24 e a rodada nova usou 0.40.25 com os mesmos pesos. Provedor, data e decodificação também diferem entre modelos.

A auditoria conferiu as 400 referências. Uma pergunta do recorte coincide com um exemplo do sistema de origem. O agente não recebeu os exemplos. F.6 usa definições externas do dicionário desse sistema, cuja elaboração pode ter relação com o desenvolvimento das perguntas. Seu efeito mede o uso de documentação disponível. Não se pode atribuí-lo à descoberta autônoma de regras de negócio.

## Conferir sem modelo, banco ou dados privados

Após o fechamento da coleta, na raiz, execute `python3 -m research.qwen_ef_tables`. O verificador cruza os desfechos novos com os estudos históricos e reconstrói os quatro CSVs abaixo. A verificação não executa o SQL.

- Matriz pareada em `matrix.csv` com EX, CM, acertos exatos, variação sobre D.1 do mesmo modelo e acertos comuns e exclusivos por nível.
- Métricas em `metrics.csv` com contagens, cobertura, abstenções, erros e transições relativas a D.1.
- Contrastes em `contrasts.csv` com McNemar bilateral exato e ajuste de Holm em duas famílias exploratórias. Uma reúne 11 comparações do Qwen com D.1 e a outra reúne três comparações com F.3. Dependências entre perguntas e a escolha do recorte limitam a interpretação.
- Uso em `usage.csv` com tempos, tokens, falhas de formato, truncamentos e reaproveitamento de SQL idêntico executado com sucesso na mesma pergunta. Os hashes em `receipt.json` identificam os registros locais.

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
  python -m research.qwen_ef_sample "$stage" --size 100 --out "$out" --source "$src" --db "$db" --base "$base" --e "$e" --f "$f" --f456 "$h"
done
```

A coleta original começou com `research.qwen_ef`. O módulo `research.qwen_ef_sample` restringe a mesma ordem e o mesmo gerador à amostra registrada, permitindo reproduzir o recorte diretamente. Para retomar uma etapa interrompida, repita apenas essa etapa e as seguintes com os mesmos caminhos. Preserve as previsões anteriores. Uma semente fixa não garante identidade entre execuções. Perguntas, banco, SQL, planos, perfis e relatórios detalhados ficam locais. Este experimento em DuckDB é separado do manuscrito sobre SQLite.
