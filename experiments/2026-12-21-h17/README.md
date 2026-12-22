# H.17 | Evidência de cardinalidade e geração direta de SQL

[Protocolo anterior à coleta](protocol.md) · [Comparação agregada](overall.csv) · [Métricas por conjunto](metrics.csv) · [Contrastes](contrasts.csv) · [Pares](paired.csv) · [Rascunhos](drafts.csv) · [Ativação](routes.csv) · [Decisões](decisions.csv) · [Intervenções](issues.csv) · [Consumo](usage.csv) · [Hashes](receipts.json)

**Mantemos a H.14 como referência.** A H.17 acertou 341 das 514 respondíveis (66,34%). Ganhou 20 e perdeu 32 frente à H.14. Frente à H.16, o saldo de um acerto esconde 25 ganhos e 24 perdas, além de nove recusas corretas perdidas nas irrespondíveis.

## O que mudou

A [H.17](../../healthbench/h17.py) testa se o Luna aproveita melhor as chaves, a repetição de valores e a multiplicidade observada quando pode devolver diretamente SQL ou nulo. Em um banco SQLite novo, o agente constrói o [perfil local](../../healthbench/linking/cardinality.py) e seleciona até seis chaves primárias, doze padrões de campos e oito vínculos por pergunta. A amostragem de até 2.048 linhas por tabela pode omitir repetições. A multiplicidade observada é uma pista, sem garantia de validade para todos os registros ou filtros.

- Em relação à [H.14](../2026-12-21-h14/README.md), a única adição à entrada da geração é a evidência de cardinalidade. Preservamos o pedido de SQL, os candidatos, o catálogo, o relógio, o dialeto e o contrato de resposta.
- Em relação à [H.16](../2026-12-21-h16/README.md), preservamos a mensagem de usuário, retirando as instruções e o formato que exigiam um plano explícito. Reutilizamos os 34 perfis privados e as 600 entradas com hashes idênticos. Conferimos a seleção de evidência em cada caso.
- O GPT-6 Luna gerou 600 novos rascunhos. A revisão seletiva da H.14 avaliou alternativas de campo nos predicados. Mantivemos a validação de grafia e os avaliadores por conjunto. Pontuamos o rascunho e a saída final, reutilizando a pontuação dentro do par quando o SQL permaneceu igual. Os controles vêm das rodadas anteriores.

## Comparação pareada

São 100 perguntas por conjunto. Os números nas colunas de variantes são acertos de execução. EX inclui falhas e recusas indevidas no denominador de respondíveis. Os pares de ganhos e perdas mostram como a H.17 mudou o resultado frente a cada controle.

| Conjunto | Respondíveis | D.1 | H.14 e H.15 | H.16 | H.17 | EX H.17 | vs. H.14 | vs. H.16 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 100 | 51 | 71 | 72 | 72 | 72,00% | +4 / −3 | +2 / −2 |
| Spider | 100 | 79 | 80 | 78 | 79 | 79,00% | +1 / −2 | +1 / 0 |
| BIRD Mini-Dev | 100 | 55 | 54 | 52 | 49 | 49,00% | +4 / −9 | +5 / −8 |
| EHRSQL 2024 · MIMIC-IV | 80 | 63 | 64 | 57 | 63 | 78,75% | +6 / −7 | +8 / −2 |
| EHRSQL · eICU | 67 | 40 | 42 | 42 | 42 | 62,69% | +3 / −3 | +4 / −4 |
| EHRSQL · MIMIC-III | 67 | 39 | 42 | 39 | 36 | 53,73% | +2 / −8 | +5 / −8 |
| **Total** | **514** | **327** | **353** | **340** | **341** | **66,34%** | **+20 / −32** | **+25 / −24** |

Os 12 contrastes primários usaram McNemar exato bilateral por conjunto com correção de Holm em uma única família. Todos os valores de p ajustados foram 1. A ausência de significância a 5% não demonstra equivalência. Os agregados e os demais contrastes são descritivos. Há 163 contrastes por conjunto e 21 séries comuns aos seis conjuntos, incluindo o rascunho histórico H.2r. O CM fica em branco quando falta a medida por pergunta. Frente à D.1, a H.17 ganhou 43 e perdeu 29.

No SIHRD9 (DuckDB), a H.17 teve 70 resultados exatos e dois aceitos com colunas extras, como a H.16. A H.14 tinha 70 exatos e um com colunas extras. Entre as 11 falhas iniciais da série F, a H.17 acertou três contra quatro da H.14 e quatro da H.16. Nos três esquemas EHRSQL, a H.17 acertou 141/214, frente a 148 da H.14 e 138 da H.16. Os cinco conjuntos além do SIHRD9 usam SQLite.

| Variante | EX | CM-DAVINT | Recusas indevidas | Falhas em respondíveis | Recusas corretas | Tentativas em irrespondíveis | Custo estimado |
|---|---:|---:|---:|---:|---:|---:|---:|
| H.14 | 68,68% | 36,85% | 14 | 6 | 68/86 | 18 | US$ 0,3760 |
| H.16 | 66,15% | 38,41% | 11 | 12 | 74/86 | 12 | US$ 0,4627 |
| H.17 | 66,34% | 37,08% | 11 | 8 | 65/86 | 21 | US$ 0,4127 |

A H.17 executou 495 consultas nas respondíveis. Nas irrespondíveis, recusou corretamente 16/20 no MIMIC-IV, 25/33 no eICU e 24/33 no MIMIC-III. Frente à H.14 ganhou uma recusa e perdeu quatro. Frente à H.16 perdeu uma, três e cinco respectivamente, sem ganhos. EX e CM medem concordância de resultados e similaridade de componentes. Nenhuma das métricas comprova equivalência semântica.

## Onde os acertos mudaram

1. **Geração.** O rascunho direto acertou 336/514. Foram 21 ganhos e 31 perdas frente à H.10, que forneceu os 346 acertos iniciais da H.14. Frente aos 333 acertos iniciais da H.16, houve 26 ganhos e 23 perdas. Todas as 600 entradas incluíam vínculos. Em 549 havia repetição observada em pelo menos um lado de alguma relação, que pode ficar fora do SQL gerado.
2. **Revisão.** Das 131 revisões, 122 mantiveram a consulta e nove mudaram um predicado temporal com evidência documentada no SIHRD9. A revisão acrescentou cinco acertos e preservou os demais. Na H.14 e na H.16, cada revisão seletiva acrescentou sete acertos no total.
3. **Regressões.** Das 32 perdas frente à H.14, 28 consultas executaram com resultado divergente, duas falharam e duas foram recusadas. A H.17 recuperou 18 das 36 perdas da H.16 frente à H.14 e reteve 13 dos 23 ganhos. Acertou sete perguntas que ambas erraram, mas perdeu 14 que ambas acertavam.
4. **Junções e agregações.** Em análise exploratória posterior, identificamos as respondíveis cujo SQL da H.14 contém tanto um nó `Join` quanto um `AggFunc` em qualquer nível da árvore do SQLGlot 30.41.0, usando o dialeto do conjunto. Excluímos 14 abstenções e uma falha de análise. Nas 267 consultas com ambos os nós, H.14, H.16 e H.17 acertaram 166, 159 e 162. A H.17 teve 15 ganhos e 19 perdas frente à H.14. O recorte depende da saída do controle e não identifica por si só erros de cardinalidade.

## Custo e decisão

As 600 gerações custaram cerca de US$ 0,3649 e as 131 revisões US$ 0,0478 pelas tarifas históricas e tokens registrados. A H.17 custou 10,8% menos que a H.16 e 9,8% mais que a H.14. A soma das latências da API por pergunta teve mediana de 3,78 s e percentil 95 de 10,03 s. As estimativas excluem preparo do catálogo e processamento local.

Nesta rodada, a H.14 combinou maior EX e menor custo entre as três variantes e a H.16 teve mais recusas corretas. A amostra de desenvolvimento já orientou escolhas de projeto. As gerações são distintas e as perguntas podem compartilhar famílias. Antes de atribuir o efeito à evidência, seria preciso repetir as gerações e testar em perguntas inéditas. Uma hipótese futura é validar a multiplicação de linhas nas chaves e filtros efetivamente usados pela consulta.

## Conferência e reprodução

O verificador `python3 -S -m research.h17_tables` usa somente a biblioteca padrão e os arquivos públicos. Ele recompõe as métricas e os contrastes a partir dos pares e confere os hashes. Não executa SQL. A coluna `draft` indica o rascunho H.2r da rodada de H.3. A coluna `c3r` corresponde à repetição de C.3 no desenvolvimento.

Para repetir com novas chamadas, siga o ambiente de [H.7–H.8](../2026-12-21-h78/README.md). São necessários os bancos autorizados e os manifestos privados de D.1, F.6, H.10, H.14 e H.16. Somente `generate` usa a API paga neste fluxo, com novas gerações e revisões seletivas. São enviados a pergunta, o esquema, o SQL inicial dos casos ativos, o dialeto, os valores candidatos e o relógio quando disponíveis, além das alternativas e entradas recuperadas com seus tipos de evidência e o perfil relacional selecionado. Os filtros não garantem anonimização. Use dados e documentação autorizados. Guarde os catálogos em diretório privado.

```bash
set -e
umask 077
source .venv/bin/activate
out=$(mktemp -d "$PWD/runs/h17-XXXXXXXX")
base="$PWD/runs/sih-luna-Unl7NQXX"
src="$PWD/../../text-to-sql-chatbot"
export PYTHONPATH="$base/deps:$PWD"
args=(--source "$src" --db "$PWD/../../databases/sihrd9.duckdb" --base "$base" --prior "$PWD/runs/f456-luna-fJuFN4fm" --h16 "$PWD/runs/h16-luna-20261221" --out "$out")
python -m research.h17 prepare "${args[@]}"
python -m research.h17 generate "${args[@]}"
python -m research.h17 score "${args[@]}"
python -m research.h17_tables --export "$out"
```

Na coleta, `score --follow` acompanhou a geração em outro processo. Retome com as mesmas opções e o mesmo diretório. A exportação confere os hashes privados e gera os derivados em `$out/results/`. Apenas os derivados sem conteúdo clínico são públicos.
