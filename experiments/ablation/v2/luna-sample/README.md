# Quanto a documentação acrescentou ao agente?

[Protocolo](protocol.md) · [Métricas](metrics.csv) · [Contrastes com D.1, H.10 e H.14](contrasts.csv) · [Contrastes científicos](questions.csv) · [Pares novos](paired.csv) · [Revisões](reviews.csv) · [Consumo](usage.csv) · [Hashes](receipts.json)

**No SIHRD9, H.14 passou de 71 para 54 acertos ao retirar o dicionário externo.** Mantendo o dicionário e retirando as descrições induzidas, acertou 73. A H.14 completa teve o maior total em seis conjuntos, com 353/514. A diferença de dois acertos a favor da versão sem indução no SIHRD9 vem de cinco ganhos e três perdas. Uma geração por pergunta não permite concluir que a indução prejudica o agente.

São as mesmas 600 perguntas de desenvolvimento dos estudos de [H.10](../../../2026-12-21-h10/README.md) e [H.14](../../../2026-12-21-h14/README.md). Os três comparadores mantêm a pontuação histórica. A coleta de 22 de dezembro de 2026 gerou 1.200 previsões, com 600 posições reaproveitadas nas duas condições sem documentação. Os seis conjuntos já orientaram escolhas de arquitetura.

## Execução por conjunto

| Conjunto | Respondíveis | D.1 | H.10 | H.14 | H.10 sem doc. | H.14 sem doc. | H.14 sem indução |
|---|---:|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 100 | 51 | 64 | 71 | 54 | 54 | 73 |
| MIMIC-IV | 80 | 63 | 64 | 64 | 64† | 64† | 59 |
| eICU | 67 | 40 | 42 | 42 | 42† | 42† | 45 |
| MIMIC-III | 67 | 39 | 42 | 42 | 42† | 42† | 40 |
| Spider | 100 | 79 | 80 | 80 | 80 | 80 | 79 |
| BIRD | 100 | 55 | 54 | 54 | 49 | 49 | 49 |
| Total | 514 | 327 | 346 | 353 | 331 | 331 | 345 |

† O conjunto já operava sem documentação. O valor repete o resultado original e participa uma única vez do total de cada condição.

## Ganhos e regressões nas 514 respondíveis

| Condição | EX | CM | Recusas corretas | vs. D.1 | vs. H.10 | vs. H.14 |
|---|---:|---:|---:|---:|---:|---:|
| D.1 | 63,62% | 36,91% | 67/86 | — | — | — |
| H.10 | 67,32% | 36,85% | 68/86 | — | — | — |
| H.14 | 68,68% | 36,85% | 68/86 | — | — | — |
| H.10 sem documentação | 64,40% | 36,94% | 68/86 | +30 / −26 | +9 / −24 | +9 / −31 |
| H.14 sem documentação | 64,40% | 36,94% | 68/86 | +30 / −26 | +9 / −24 | +9 / −31 |
| H.14 sem indução | 67,12% | 37,17% | 68/86 | +40 / −22 | +28 / −29 | +21 / −29 |

Cada comparação mostra acertos recuperados e acertos perdidos pela variante da linha. Os totais medem o desempenho da cadeia em seis conjuntos. Para medir a retirada da documentação, use apenas as 300 perguntas dos conjuntos documentados. As recusas são avaliadas nas 86 irrespondíveis dos três EHR. CM é a média estrutural dos componentes SQL nas respondíveis.

## Origem das descrições nos conjuntos documentados

| Conjunto | H.10 sem doc. vs. H.10 | H.14 sem doc. vs. H.14 | H.14 sem indução vs. H.14 | H.14 sem doc. vs. H.14 sem indução |
|---|---:|---:|---:|---:|
| SIHRD9 | +3 / −13 | +3 / −20 | +5 / −3 | +2 / −21 |
| Spider | +1 / −1 | +1 / −1 | +1 / −2 | +1 / −0 |
| BIRD | +5 / −10 | +5 / −10 | +4 / −9 | +5 / −5 |
| Total | +9 / −24 | +9 / −31 | +10 / −14 | +8 / −26 |
A vantagem de manter somente a documentação em relação a manter somente as descrições induzidas ficou concentrada no SIHRD9. Spider favoreceu a indução por um acerto. No BIRD, os dois braços acertaram 49 perguntas, com cinco ganhos e cinco perdas entre eles. Em BIRD, H.14 sem documentação teve quatro falhas de execução e H.14 sem indução teve três, frente a duas na H.14 histórica. Mantivemos os limites de execução e todas as falhas no denominador.

No SIHRD9, o critério de projeção exata aceitou 53 respostas sem documentação e 71 sem indução. A H.14 completa tinha 70. As tabelas de vocabulário autorizadas permaneceram disponíveis nos três braços. Sem documentação externa, retiramos as definições antes de indexar o catálogo, gerar o rascunho e revisar as alternativas. Sem indução, H.14 partiu de um novo rascunho interno sem descrições geradas. A comparação inclui o efeito dessas diferenças sobre o SQL inicial.

## Revisões e transferência

- **RQ4.** Nos três conjuntos documentados, H.14 sem documentação acionou 95 revisões do mesmo rascunho de H.10 sem documentação e não propôs nenhuma edição. Os dois braços empataram em cada pergunta. A H.14 sem indução acionou 93 revisões, propôs 11 mudanças e aplicou dez, todas com apoio documental no SIHRD9. A política admite apoio da pergunta ou de uma definição autorizada. Uma descrição induzida sozinha não autoriza a edição.
- **RQ5.** Sem documentação, H.14 ganhou 24 acertos e perdeu 15 em relação a D.1 nos quatro conjuntos de saúde, de 193 para 202 acertos em 314 respondíveis. A diferença média com peso igual por conjunto foi +2,93 pontos percentuais, com +3,00 no SIHRD9, +1,25 em MIMIC-IV, +2,99 em eICU e +4,48 em MIMIC-III. Incluindo Spider e BIRD e excluindo SIHRD9, foram 277/414 contra 276/414, com 25 ganhos e 24 perdas. São comparações em esquemas conhecidos.
- **Recusas.** As 86 irrespondíveis pertencem aos EHR, onde não havia documentação. H.14 sem indução ganhou cinco recusas corretas e perdeu cinco frente à completa. Ambas fizeram 18 tentativas. A amostra não estima o efeito de retirar a documentação sobre recusas.

## Custo e limites

As 1.088 chamadas confirmadas incluem 900 rascunhos e 188 revisões, sem novas induções. O modelo retornou 2.279.608 tokens de entrada e 482.034 de saída. Pela [tarifa histórica do avaliador](../../../../healthbench/score.py), o custo incremental estimado foi US$ 0,525073. A geração levou 3min29s com até 24 requisições simultâneas. A pontuação e a conferência local consumiram cerca de 11 minutos. O custo exclui a construção anterior dos catálogos e os comparadores reaproveitados. A coluna de segundos no CSV de consumo soma latências de chamadas que podem ter ocorrido em paralelo.

Uma única fotografia, uma repetição e critérios diferentes de execução limitam a interpretação. Os contrastes são descritivos. A H.14 sem indução não recebeu descrições no EHR e não acionou revisões nesses conjuntos. A retirada de uma fonte afeta recuperação, geração e autorização para revisão. A coleta não testa um hospital inédito nem estabelece equivalência semântica ou validade clínica.

## Como conferir

Os derivados não contêm perguntas, SQL, linhas clínicas ou identificadores originais. `pair` é a posição na amostra histórica de cada conjunto. O [verificador](../../../../research/source_control_tables.py) confere os hashes, reconstitui a ordem publicada e recalcula as tabelas com a biblioteca padrão. A conferência não executa consultas nem chama o provedor.

```bash
python3 -S -m research.source_control_tables
```

Para repetir a coleta a partir dos insumos originais, use o [ambiente e a auditoria da v2](../README.md#execução-e-retomada), os mesmos artefatos privados de [H.10](../../../2026-12-21-h10/README.md), [H.14](../../../2026-12-21-h14/README.md) e [SIHRD9](../../../2026-12-20-sihrd9/README.md). Os caminhos abaixo identificam as pastas desta coleta na máquina de pesquisa. O código verifica os hashes das entradas. Para uma repetição independente, use outro diretório e identifique uma nova repetição em protocolo próprio.

```bash
set -e
umask 077
source .venv/bin/activate
src="$PWD/../../text-to-sql-chatbot"
db="$PWD/../../databases/sihrd9.duckdb"
base="$PWD/runs/sih-luna-Unl7NQXX"
export PYTHONPATH="$base/deps:$PWD"
args=(--source "$src" --db "$db" --inventory "$PWD/runs/ablation-v1/confirmed/inventory.json"
      --base "$base" --h10 "$PWD/runs/h10-luna-20261221" --h14 "$PWD/runs/h14-luna-20261221")
python -m research.source_controls check "${args[@]}"
out=$(mktemp -d "$PWD/runs/controls-simulation-XXXXXXXX")
python -m research.source_controls generate "${args[@]}" --out "$out"
python -m research.source_controls score "${args[@]}" --out "$out"
```

Esses comandos usam simulação local. Somente para geração real com novo orçamento e acesso autorizado, acrescente `--model gpt-6-luna --max-calls 1800` ao comando `generate` e use outra pasta. O provedor recebe pergunta, esquema, relógio quando aplicável, candidatos e evidências permitidas, além do rascunho e alternativas na revisão. O banco, as referências e a avaliação ficam locais. A filtragem não garante anonimização.

A coleta medida fica em `runs/paper2-controls-luna-20261222/`. O diário privado `journal.sqlite` salva cada tentativa e previsão. O arquivo `summary.json` descreve as células novas. As comparações com os controles históricos usam a exportação pareada. Repita o comando de geração com o mesmo destino para retomar. Uma entrega incerta interrompe a execução. Investigue antes de qualquer nova chamada. Para reconstruir os derivados privados de uma coleta real já pontuada, use `python -m research.source_control_tables --export runs/paper2-controls-luna-20261222` e revise `results/` antes de publicar.
