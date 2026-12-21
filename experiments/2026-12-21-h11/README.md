# H.11 | Revisão de consistência semântica sobre H.10

[Protocolo anterior à coleta](protocol.md) · [Métricas](metrics.csv) · [Contrastes](contrasts.csv) · [Pares](paired.csv) · [Decisões](decisions.csv) · [Conflitos apontados](issues.csv) · [Consumo](usage.csv) · [Recibos](receipts.json)

**H.11 recuperou dez acertos e perdeu 19 em relação a H.10.** A acurácia de execução (EX) caiu de 67,32% para 65,56% nas 514 perguntas respondíveis. Entre as 86 irrespondíveis, as recusas corretas subiram de 68 para 74. Mantemos H.10 como candidata de maior EX agregado nesta amostra e D.1 como referência congelada.

## O que foi testado

A [implementação](../../healthbench/h11.py) gera uma resposta inicial com H.10 e a submete a uma revisão pelo Luna antes da validação local de grafia. Para medir o efeito dessa etapa, reutilizamos exatamente os 518 SQLs e as 82 abstenções da [H.10](../2026-12-21-h10/README.md). As **600 revisões são novas**. O agente não recebeu resultados de execução, gabaritos ou retornos da avaliação.

O revisor vê o mesmo esquema, pergunta, candidatos, relógio e entradas do catálogo, com o dialeto e a resposta proposta. Pode manter a resposta, devolver um SQL corrigido ou abster-se. Uma alteração exige uma categoria de conflito e uma citação literal da pergunta ou de uma definição documentada ou confirmada. Não havia confirmações nesta rodada. Atribuições de fonte vêm do modelo e podem estar erradas. Quando a fonte é o catálogo, verificamos também o vínculo do campo com o SQL via SQLGlot. O agente preserva o rascunho se a proposta não passa nas verificações. O executor mantém as proteções de leitura e limites anteriores.

## Seis amostras pareadas com GPT-6 Luna

Ganhos e perdas são mudanças de acerto de execução de H.10 para H.11. As recusas indevidas e falhas permanecem no denominador de EX. O SIHRD9 usa o avaliador local DuckDB e as séries da rodada anterior. As outras cinco amostras usam os respectivos avaliadores SQLite.

| Conjunto | H.10 | H.11 | Ganhos / perdas | EX H.11 | Recusas corretas H.10 → H.11 | p Holm |
|---|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 64/100 | 69/100 | 7 / 2 | 69,00% | — | 0,719 |
| Spider | 80/100 | 79/100 | 0 / 1 | 79,00% | — | 1 |
| BIRD Mini-Dev | 54/100 | 53/100 | 2 / 3 | 53,00% | — | 1 |
| EHRSQL 2024 · MIMIC-IV | 64/80 | 62/80 | 1 / 3 | 77,50% | 16 → 18 de 20 | 1 |
| EHRSQL · eICU | 42/67 | 37/67 | 0 / 5 | 55,22% | 26 → 28 de 33 | 0,375 |
| EHRSQL · MIMIC-III | 42/67 | 37/67 | 0 / 5 | 55,22% | 26 → 28 de 33 | 0,375 |

Nenhum dos seis testes primários de McNemar exato bilateral atingiu 5% após Holm. As amostras são de desenvolvimento, com perguntas de famílias relacionadas. Uma rodada de revisão não mede a variabilidade de novas gerações. A comparação avalia a revisão completa, incluindo o custo da segunda chamada. EX indica concordância com o avaliador e não comprova equivalência semântica.

- **SIHRD9.** A correspondência exata subiu de 63 para 69. Nos seis casos de data de competência estudados após H.7, H.11 passou de um para quatro acertos. Corrigiu os três casos em que a definição estava disponível e havia sido ignorada. Os dois casos sem definição recuperada permaneceram errados. No recorte das 11 falhas iniciais da série F, H.11 acertou três, frente a uma da H.10.
- **EHRSQL.** Nos três esquemas sem documentação externa, a revisão reduziu os acertos de 148 para 136 em 214 respondíveis. Houve um ganho e 13 perdas. Entre as 86 irrespondíveis, as tentativas caíram de 18 para 12.
- **Outros indicadores.** Nas 514 respondíveis, o CM-DAVINT médio caiu de 36,85% para 36,45%. As falhas caíram de seis para quatro. As recusas indevidas subiram de 14 para 20.

## Como a revisão afetou cada resposta

Dos 600 casos, 447 tiveram decisão explícita de manter, 62 repetiram o mesmo resultado nulo e cinco propostas foram bloqueadas (quatro por falta de citação verificável e uma por vínculo de campo). Nesses 514 casos sem alteração, o estado do avaliador e o CM permaneceram iguais. Esse grupo contém 436 respondíveis e 78 irrespondíveis.

| Decisão que mudou a saída | Perguntas | Ganhos / perdas nas respondíveis | Ganhos / perdas de recusa correta |
|---|---:|---:|---:|
| Substituição do SQL | 74 | 10 / 14 | 0 / 0 |
| Nova abstenção | 12 | 0 / 5 | 6 / 0 |
| Reversão de abstenção | 0 | 0 / 0 | 0 / 0 |

**Análise exploratória posterior.** As 36 alterações classificadas pelo revisor como temporais produziram cinco ganhos e uma perda. As 28 alterações classificadas como saída produziram um ganho e 11 perdas. Em dez dessas perdas, o SQL revisado aumentou o número de expressões no SELECT externo. Uma justificativa textual verificável pode acompanhar uma alteração que muda indevidamente o formato da resposta.

O [diagnóstico de projeção](../../research/h11_projection.py) examina as 74 substituições por outro SQL, independentemente do rótulo do modelo. Em 11 delas aumentou o número de expressões externas, com dez perdas e nenhum ganho. Em 62 o número foi mantido. Um rascunho tinha erro de sintaxe e não pôde ser analisado. Contamos expressões sem expandir asteriscos. Para o próximo teste sugerimos preservar a projeção por padrão e separar a revisão temporal da decisão de recusar. O diagnóstico foi escolhido após observar os resultados e requer nova avaliação.

## Outros controles

A tabela reúne os controles medidos nos seis conjuntos. Ganhos e perdas são da H.11 frente à linha indicada. Há [127 contrastes por conjunto](contrasts.csv) incluindo os controles com cobertura parcial. As comparações com outros controles históricos também refletem variação entre gerações.

| Controle | Acertos / 514 | Ganhos / perdas da H.11 | Recusas corretas / 86 |
|---|---:|---:|---:|
| C.3 | 313 | 53 / 29 | 68 |
| D.1 | 327 | 44 / 34 | 67 |
| F.3 | 276 | 87 / 26 | 71 |
| H.1 | 290 | 79 / 32 | 71 |
| H.2 | 297 | 76 / 36 | 73 |
| H.2r | 293 | 75 / 31 | 71 |
| H.3 | 294 | 75 / 32 | 71 |
| H.4 | 332 | 43 / 38 | 65 |
| H.5 | 325 | 45 / 33 | 69 |
| H.6 | 325 | 42 / 30 | 71 |
| H.7 | 343 | 27 / 33 | 69 |
| H.8 | 327 | 43 / 33 | 64 |
| H.9 | 331 | 40 / 34 | 65 |
| H.10 | 346 | 10 / 19 | 68 |

## Custo e latência

As revisões custaram aproximadamente US$ 0,2807 pelas tarifas históricas do projeto. Somadas às gerações de H.10 já feitas, as duas etapas representam US$ 0,6076, excluindo a indução anterior do catálogo, a documentação e o processamento local. A revisão teve mediana de 2,91 s e percentil 95 de 8,68 s. A soma retrospectiva das duas latências por par teve mediana de 7,13 s e percentil 95 de 18,83 s. Essas somas não medem a duração de uma execução integral nova.

## Conferência e reprodução

O verificador `python3 -S -m research.h11_tables` usa somente a biblioteca padrão e os arquivos públicos. Ele recompõe as métricas e os contrastes a partir dos pares e confere os hashes. Não executa SQL. A coluna `draft` indica o rascunho H.2r da rodada de H.3. A coluna `c3r` corresponde à repetição de C.3 no desenvolvimento.

Para repetir com novas chamadas, siga o ambiente de [H.7–H.8](../2026-12-21-h78/README.md). São necessários os bancos autorizados e os manifestos privados de D.1, F.6 e H.10. Somente `generate` usa a API paga neste fluxo com os rascunhos congelados. São enviados a pergunta, o esquema, o SQL inicial ou nulo, o dialeto, o relógio e os candidatos quando disponíveis, além das entradas recuperadas com seus tipos de evidência. Os filtros não garantem anonimização. Use dados e documentação autorizados. Guarde os catálogos em diretório privado.

```bash
set -e
umask 077
source .venv/bin/activate
out=$(mktemp -d "$PWD/runs/h11-XXXXXXXX")
base="$PWD/runs/sih-luna-Unl7NQXX"
src="$PWD/../../text-to-sql-chatbot"
export PYTHONPATH="$base/deps:$PWD"
args=(--source "$src" --db "$PWD/../../databases/sihrd9.duckdb" --base "$base" --prior "$PWD/runs/f456-luna-fJuFN4fm" --h10 "$PWD/runs/h10-luna-20261221" --out "$out")
python -m research.h11 prepare "${args[@]}"
python -m research.h11 generate "${args[@]}"
python -m research.h11 score "${args[@]}"
python -m research.h11_tables --export "$out"
```

Na coleta, `score --follow` acompanhou a geração em outro processo. Retome com as mesmas opções e o mesmo diretório. A exportação confere os hashes privados e gera os derivados em `$out/results/`. Apenas os derivados sem conteúdo clínico são públicos.

Para conferir o diagnóstico posterior com os artefatos privados, execute `python -m research.h11_projection --out "$out"` na coleta original.
