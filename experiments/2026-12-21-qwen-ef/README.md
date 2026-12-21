# Qwen e Luna no SIHRD9 com 100 perguntas

**Nenhuma das 11 variantes superou o EX de D.1 com o Qwen2.5-Coder 14B.** D.1 e E.4 acertaram 35 das 100 perguntas. E.4 recuperou cinco acertos e perdeu outros cinco. Com o GPT-6 Luna, F.6 teve o maior EX, com 80 acertos diante de 51 de D.1. As colunas de ganhos e perdas comparam cada variante a D.1 do próprio modelo nas mesmas perguntas.

| Variante | EX Qwen | CM Qwen | Exatos Qwen | Ganhos/perdas Qwen | EX Luna | CM Luna | Exatos Luna | Ganhos/perdas Luna |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| D.1 · Controle | 35% | 45,99% | 31 | — | 51% | 38,50% | 51 | — |
| E.1 · Perfil | 34% | 46,60% | 33 | 5/6 | 55% | 38,84% | 55 | 10/6 |
| E.2 · Relações | 33% | 45,99% | 31 | 3/5 | 54% | 42,31% | 53 | 7/4 |
| E.3 · Valores | 34% | 45,65% | 31 | 2/3 | 51% | 39,50% | 51 | 6/6 |
| E.4 · Tempo | 35% | 45,43% | 33 | 5/5 | 56% | 39,88% | 55 | 8/3 |
| E.5 · Combinação | 34% | 46,77% | 33 | 6/7 | 52% | 41,01% | 51 | 6/5 |
| F.1 · Contrastes | 32% | 46,39% | 31 | 5/8 | 54% | 39,68% | 53 | 8/5 |
| F.2 · Ambiguidade | 31% | 41,99% | 31 | 7/11 | 52% | 39,53% | 52 | 4/3 |
| F.3 · Plano | 24% | 43,40% | 24 | 5/16 | 60% | 44,90% | 53 | 12/3 |
| F.4 · Junções | 28% | 43,03% | 27 | 5/12 | 59% | 44,43% | 51 | 12/4 |
| F.5 · Representações | 22% | 43,95% | 22 | 3/16 | 63% | 44,95% | 58 | 15/3 |
| F.6 · Dicionário | 29% | 43,35% | 29 | 7/13 | 80% | 46,12% | 72 | 31/2 |

## O que mudou por pergunta

- **Planejamento e documentação.** No Qwen, F.3 perdeu 11 pontos percentuais frente a D.1. Ao acrescentar o dicionário ao plano, F.6 ganhou sete perguntas e perdeu duas frente a F.3 (+5 pontos, p ajustado = 0,539). No Luna, ganhou 21 e perdeu uma (+20 pontos). A diferença entre os efeitos é descritiva. O estudo não isolou o efeito da quantização nem testou formalmente a interação entre modelo e variante.
- **Dificuldade.** Em F.6, o Qwen acertou 18, 8, 3 e 0 perguntas em ordem crescente de dificuldade. O Luna acertou 22, 20, 19 e 19. Cada grupo tem 25 casos. Os dois modelos acertaram 27 perguntas em comum. Só o Qwen acertou duas, só o Luna acertou 53 e ambos erraram 18.
- **Resultado negativo.** F.5 caiu de 35 para 22 acertos no Qwen, com três ganhos e 16 perdas. Foi o único contraste do Qwen com p ajustado abaixo de 0,05 (McNemar bilateral exato com Holm, p = 0,0487). A seleção de desenvolvimento e a dependência entre perguntas tornam essa análise exploratória.
- **Métrica.** E.5 teve o maior CM do Qwen (46,77%), mas acertou 34 perguntas. D.1 e E.4 empataram em EX, com 31 e 33 resultados exatos, respectivamente. A similaridade dos componentes não determina se a resposta está correta.

## Custo, execução e integridade

As 1.100 respostas locais registraram 5.111.780 tokens de entrada e 174.250 de saída. A soma das latências foi de 7h34min55s, com mediana de 24,55 s por chamada. E.4 consumiu 1.356,7 s nas 100 chamadas e F.6 consumiu 3.624,0 s. O maior prompt registrou 6.340 tokens de uma janela de 8.192. Não houve cobrança de API nesta rodada. Energia e equipamento não foram contabilizados. Os resultados do Luna foram reaproveitados. A pontuação final levou aproximadamente 3min37s no relógio local.

O avaliador aceitou 336 respostas (325 exatas e 11 com colunas adicionais). Outras 544 executaram e divergiram. Houve 16 abstenções, todas em F.2, e 204 falhas. Entre as falhas houve 180 erros de resolução de nomes ou tipos do DuckDB, um limite de tempo e seis truncamentos no limite de 1.536 tokens. O validador de grafia não modificou nenhum SQL. A pontuação reutilizou 359 execuções idênticas dentro da mesma pergunta. Essas contagens cobrem as 11 condições e não representam perguntas independentes.

O processo foi retomado após a resposta 1.072 a partir dos arquivos salvos. Foram verificadas 1.100 combinações distintas de pergunta e variante. Na nova pontuação do [prefixo de 50 perguntas](../2026-12-21-qwen-ef-50/README.md), uma consulta de E.2 antes interrompida por tempo terminou com resultado divergente. O EX e o CM do prefixo não mudaram. Os dois recortes compartilham essas 550 previsões.

## Como interpretar

O [desenho inicial](protocol.md) previa 400 perguntas. Por tempo de execução, o [recorte](sample.md) foi definido durante a geração, após 25 perguntas completas e antes da pontuação das novas respostas. Mantivemos as primeiras 13 fáceis, 13 médias, 12 difíceis e 12 muito difíceis na ordem intercalada do manifesto. Antes da pontuação ampliamos o grupo para [100 perguntas](sample100.md), sorteando mais 12 fáceis, 12 médias, 13 difíceis e 13 muito difíceis entre as restantes. O prefixo pode concentrar temas. Cada pergunta vale um ponto percentual no total. A amostra é de desenvolvimento e não permite estimar diretamente o resultado das 400.

O avaliador v3.2 mede **EX** pela aceitação dos resultados do SQL. Inclui igualdade após normalização, colunas adicionais aceitas e conversões de séries. Todas as perguntas são respondíveis. Erros e abstenções permanecem no denominador. **CM** é a média de CM-DAVINT v1, com zero quando não há SQL. A concordância de resultados ou de componentes não prova equivalência semântica. A análise se limita a este recorte do SIHRD9 e ao seu avaliador.

Reaproveitamos por posição os controles históricos do [Qwen](../2026-12-20-qwen400/README.md) e do Luna e os resultados de [E.1–E.5](../2026-12-20-discovery/README.md), [F.1–F.3](../2026-12-20-inference/README.md) e [F.4–F.6](../2026-12-21-semantics/README.md) do Luna. Uma geração por combinação, com as mesmas perguntas, instruções da variante e evidências. O código valida os hashes dos contextos, o esquema e a ordem. Apenas a execução do Qwen nas 11 variantes é nova. A validação de grafia é local em todas as variantes. Não usamos a autocorreção G.1. D.1 do Qwen usou Ollama 0.40.24 e a rodada nova usou 0.40.25 com os mesmos pesos. Provedor, data e decodificação também diferem entre modelos.

A auditoria conferiu as 400 referências. Uma pergunta do recorte coincide com um exemplo do sistema de origem. O agente não recebeu os exemplos. F.6 usa definições externas do dicionário desse sistema, cuja elaboração pode ter relação com o desenvolvimento das perguntas. Seu efeito mede o uso de documentação disponível. Não se pode atribuí-lo à descoberta autônoma de regras de negócio.

## Conferir sem modelo, banco ou dados privados

Na raiz, execute `python3 -m research.qwen_ef_tables`. O verificador cruza os [desfechos novos](outcomes.csv) com os estudos históricos e reconstrói os quatro CSVs abaixo. A verificação não executa o SQL.

- Matriz pareada em [matrix.csv](matrix.csv) com EX, CM, acertos exatos, variação sobre D.1 do mesmo modelo e acertos comuns e exclusivos por nível.
- Métricas em [metrics.csv](metrics.csv) com contagens, cobertura, abstenções, erros e transições relativas a D.1.
- Contrastes em [contrasts.csv](contrasts.csv) com McNemar bilateral exato e ajuste de Holm em duas famílias exploratórias. Uma reúne 11 comparações do Qwen com D.1 e a outra reúne três comparações com F.3. Dependências entre perguntas e a escolha do recorte limitam a interpretação.
- Uso em [usage.csv](usage.csv) com tempos, tokens, falhas de formato, truncamentos e reaproveitamento de SQL idêntico executado com sucesso na mesma pergunta. Os hashes em [receipt.json](receipt.json) identificam os registros locais.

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
