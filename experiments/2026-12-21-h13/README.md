# H.13 | Revisão orientada por conflitos entre campos

[Protocolo anterior à coleta](protocol.md) · [Métricas](metrics.csv) · [Contrastes](contrasts.csv) · [Pares](paired.csv) · [Ativação](routes.csv) · [Decisões](decisions.csv) · [Conflitos](issues.csv) · [Consumo](usage.csv) · [Recibos](receipts.json)

**H.13 e H.12 acertaram 351 das 514 perguntas respondíveis (68,29%).** A H.13 recuperou dois acertos e perdeu dois frente à H.12. A revisão exigiu 109 chamadas do Luna, frente a 420 da H.12. O custo estimado da revisão caiu 78,9%. A igualdade no total não estabelece equivalência estatística.

## O que mudou

A [H.13](../../healthbench/h13.py) parte da etapa de revisão da [H.12](../2026-12-21-h12/README.md). Ambas receberam os mesmos 518 SQLs e 82 abstenções originais da [H.10](../2026-12-21-h10/README.md). Na H.13 a seleção, a recuperação de evidências e o formato da correção mudaram juntos. Cada pergunta pode receber no máximo uma revisão nova. O modelo não recebe decisões de outras variantes, identificadores de perguntas, resultados do avaliador ou exemplos de referência.

1. O [detector](../../healthbench/linking/conflicts.py) localiza referências físicas nos predicados do SQL e resolve aliases por escopo. Considera campos concorrentes da mesma tabela e família de tipo. Dispensa revisões em abstenções, consultas não analisáveis e casos sem alternativa identificada.
2. Um sinal temporal requer uma pergunta temporal e outro campo temporal documentado ou confirmado. Um sinal lexical requer que outro campo tenha mais termos em comum com a pergunta. A seleção consulta o catálogo completo autorizado, inclusive definições fora da busca original. O modelo vê até quatro alternativas com as posições correspondentes. A existência de uma alternativa é um indício de ambiguidade.
3. O Luna pode manter o rascunho ou escolher uma única troca e citar a definição de destino ou um trecho distintivo da pergunta. Uma descrição inferida isolada não autoriza alteração. O agente substitui o identificador somente nas ocorrências verificadas no escopo escolhido. Reaplica as verificações de citação, vínculo e estrutura da H.12. A projeção, as junções, os agrupamentos, a ordenação, os limites, os operadores e os valores dos filtros ficam preservados nessa etapa. A validação de grafia da D.1 continua em seguida.

Essa intervenção não corrige limites temporais, filtros ausentes ou erros de junção que exigem mais que uma troca de campo. As definições precisam estar presentes no catálogo. O vocabulário comum pode ativar revisões irrelevantes e a ausência de um candidato não demonstra que o SQL está correto.

## Resultados pareados

Cada conjunto inclui 100 perguntas. EX inclui falhas e recusas indevidas no denominador das respondíveis. Ganhos e perdas usam a H.12 como controle primário. O SIHRD9 usa o adaptador DuckDB e as mesmas séries anteriores. Os demais conjuntos usam os avaliadores SQLite.

| Conjunto | H.10 | H.12 | H.13 | Ganhos / perdas | Revisões H.12 → H.13 | EX H.13 |
|---|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 64 | 70 | 69/100 | 1 / 2 | 76 → 41 | 69,00% |
| Spider | 80 | 80 | 80/100 | 0 / 0 | 44 → 7 | 80,00% |
| BIRD Mini-Dev | 54 | 53 | 54/100 | 1 / 0 | 89 → 49 | 54,00% |
| EHRSQL 2024 · MIMIC-IV | 64 | 64 | 64/80 | 0 / 0 | 76 → 4 | 80,00% |
| EHRSQL · eICU | 42 | 42 | 42/67 | 0 / 0 | 63 → 0 | 62,69% |
| EHRSQL · MIMIC-III | 42 | 42 | 42/67 | 0 / 0 | 72 → 8 | 62,69% |
| Total | 346 | 351 | 351/514 | 2 / 2 | 420 → 109 | 68,29% |

Os seis contrastes primários de McNemar exato bilateral tiveram p ajustado de 1 após Holm. Os poucos pares discordantes limitam a inferência. As amostras são de desenvolvimento, com famílias relacionadas e uma rodada de revisão por caso ativo. EX avalia concordância no banco disponível e não comprova equivalência semântica.

- **SIHRD9.** A H.13 obteve 68 resultados exatos e um aceito com colunas extras. A H.12 obteve 69 exatos e um com colunas extras. Nas 11 falhas iniciais da série F, a H.13 acertou duas e a H.12 quatro. No recorte distinto dos seis casos de data de competência acompanhados desde H.7, a H.13 acertou cinco e a H.12 quatro.
- **EHRSQL.** Em três esquemas, 12 revisões e nenhuma intervenção. Permaneceram os mesmos 148 acertos em 214 respondíveis, com 68 recusas corretas e 18 tentativas nas 86 irrespondíveis. No eICU, nenhum caso passou pelo seletor. Esses resultados não demonstram melhora de transferência.
- **Demais indicadores.** Ambas as variantes tiveram 14 recusas indevidas, seis falhas e 36,85% de CM-DAVINT médio nas 514 respondíveis.

## As quatro mudanças frente à H.12

Na inspeção posterior, a H.13 recuperou no SIHRD9 um caso em que a definição da data de competência estava fora da recuperação inicial. Nos dois casos perdidos, o campo correto já aparecia entre as opções e o Luna manteve a interpretação original. No BIRD, a H.13 preservou o rascunho correto que a H.12 havia alterado ao interpretar uma referência à escala de medição como limite temporal.

## Cobertura e decisões

Das 491 perguntas sem revisão, 82 eram abstenções, uma tinha SQL não analisável e 408 ficaram sem candidato. Das 109 novas revisões, o Luna manteve 100 rascunhos e sugeriu nove substituições. O agente aplicou oito e bloqueou uma porque a verificação conservadora herdada da H.12 não confirmou o vínculo do campo. O detector inicial havia identificado o par por escopo. Mantivemos o bloqueio e a saída original conforme o protocolo.

| Sinal da primeira alternativa | Revisões | Trocas aplicadas | Ganhos / perdas vs. rascunho H.10 |
|---|---:|---:|---:|
| Datas concorrentes | 37 | 8 | 5 / 0 |
| Maior correspondência lexical | 72 | 0 | 0 / 0 |

Em 41 das 109 revisões, ao menos uma alternativa estava fora das entradas inicialmente recuperadas. Uma dessas alternativas foi aplicada e gerou um acerto adicional. Todas as oito trocas ocorreram no SIHRD9 com documentação externa. Cinco recuperaram acertos, uma preservou um acerto e duas continuaram erradas. Nos outros 592 casos sem troca, a reexecução manteve a classificação e o CM da H.10. Nos arquivos por decisão e sinal, as colunas de ganhos e perdas distinguem os controles H.10 e H.12. A coluna de mudança de estado compara com H.10.

## Demais variantes

Os [139 contrastes por conjunto](contrasts.csv) incluem os controles de cobertura parcial. A tabela reúne apenas os controles medidos nas seis amostras. Ganhos e perdas são da H.13 frente ao controle indicado. Nas comparações com gerações iniciais diferentes, parte da variação pode vir do próprio Luna.

| Controle | Acertos / 514 | Ganhos / perdas da H.13 | Recusas corretas / 86 |
|---|---:|---:|---:|
| C.3 | 313 | 57 / 19 | 68 |
| D.1 | 327 | 47 / 23 | 67 |
| F.3 | 276 | 99 / 24 | 71 |
| H.1 | 290 | 92 / 31 | 71 |
| H.2 | 297 | 90 / 36 | 73 |
| H.2r | 293 | 89 / 31 | 71 |
| H.3 | 294 | 89 / 32 | 71 |
| H.4 | 332 | 46 / 27 | 65 |
| H.5 | 325 | 44 / 18 | 69 |
| H.6 | 325 | 45 / 19 | 71 |
| H.7 | 343 | 29 / 21 | 69 |
| H.8 | 327 | 43 / 19 | 64 |
| H.9 | 331 | 41 / 21 | 65 |
| H.10 | 346 | 5 / 0 | 68 |
| H.11 | 337 | 20 / 6 | 74 |
| H.12 | 351 | 2 / 2 | 68 |

## Custo estimado e latência

As 109 chamadas custaram US$ 0,0357 pelas tarifas históricas do projeto e pelos tokens registrados. A H.12 gastou US$ 0,1687 em 420 revisões. A redução foi de 74,0% em chamadas e 78,9% em custo de revisão. Incluindo os US$ 0,3269 históricos da geração H.10 em cada estratégia, os totais estimados passam de US$ 0,4956 para US$ 0,3625, redução de 26,8%. A preparação do catálogo e o trabalho local não entram nessa conta.

A revisão ativa teve mediana de 1,50 s e percentil 95 de 3,33 s. A soma retrospectiva das latências de geração e revisão por pergunta teve mediana de 4,34 s e percentil 95 de 12,67 s. Os tempos de revisão dispensada são zero. A soma não mede uma execução integral nova.

Antes de promover a variante, recomendamos replicar com novas perguntas e esquemas com documentação independente. A H.13 é a candidata de menor custo entre as duas variantes empatadas nesta amostra. A H.12 preserva vantagem em acertos exatos no SIHRD9.

## Conferência e reprodução

O verificador `python3 -S -m research.h13_tables` usa somente a biblioteca padrão e os arquivos públicos. Ele recompõe as métricas e os contrastes a partir dos pares e confere os hashes. Não executa SQL. A coluna `draft` indica o rascunho H.2r da rodada de H.3. A coluna `c3r` corresponde à repetição de C.3 no desenvolvimento.

Para repetir com novas chamadas, siga o ambiente de [H.7–H.8](../2026-12-21-h78/README.md). São necessários os bancos autorizados e os manifestos privados de D.1, F.6, H.10 e H.12. Somente `generate` usa a API paga neste fluxo com os rascunhos congelados. São enviados a pergunta, o esquema, o SQL inicial dos casos ativos, o dialeto, o relógio e os candidatos quando disponíveis, além das alternativas e entradas recuperadas com seus tipos de evidência. Os filtros não garantem anonimização. Use dados e documentação autorizados. Guarde os catálogos em diretório privado.

```bash
set -e
umask 077
source .venv/bin/activate
out=$(mktemp -d "$PWD/runs/h13-XXXXXXXX")
base="$PWD/runs/sih-luna-Unl7NQXX"
src="$PWD/../../text-to-sql-chatbot"
export PYTHONPATH="$base/deps:$PWD"
args=(--source "$src" --db "$PWD/../../databases/sihrd9.duckdb" --base "$base" --prior "$PWD/runs/f456-luna-fJuFN4fm" --h10 "$PWD/runs/h10-luna-20261221" --h12 "$PWD/runs/h12-luna-20261221" --out "$out")
python -m research.h13 prepare "${args[@]}"
python -m research.h13 generate "${args[@]}"
python -m research.h13 score "${args[@]}"
python -m research.h13_tables --export "$out"
```

Na coleta, `score --follow` acompanhou a geração em outro processo. Retome com as mesmas opções e o mesmo diretório. A exportação confere os hashes privados e gera os derivados em `$out/results/`. Apenas os derivados sem conteúdo clínico são públicos.
