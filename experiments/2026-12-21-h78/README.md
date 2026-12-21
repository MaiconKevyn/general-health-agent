# H.7 e H.8 · Quanto o dicionário acrescenta à D.1?

[Protocolo](protocol.md) · [Métricas](metrics.csv) · [Comparações pareadas](contrasts.csv) · [Cobertura](coverage.csv) · [Uso por conjunto](usage.csv)

**O ganho da documentação externa se concentrou no SIHRD9.** H.7 acertou 72 perguntas frente a 51 de D.1. H.8, com descrições geradas pelo próprio Luna, acertou 54. Fora do SIHRD9, D.1 acertou 276 de 414 respondíveis, H.7 acertou 271 e H.8 acertou 273. Estes resultados de desenvolvimento ainda favorecem manter D.1 como referência geral.

Usamos GPT-6 Luna nas [mesmas 100 perguntas de cada conjunto](../2026-12-21-samples/README.md). As 1.200 respostas são novas. As duas variantes conservam o prompt de C.3, os valores candidatos e a validação local de D.1. Ambas recuperam até 12 definições segundo o seletor de F.6. Na ausência de definições, o modelo recebe a solicitação de D.1 novamente. O controle histórico ficou congelado.

- **H.7** recuperou definições de F.6 em 99 perguntas do SIHRD9, nomes normalizados de campos em 98 do Spider e descrições ou nomes de colunas nas 100 do BIRD. Só usamos metadados de esquema dos arquivos originais. As pistas por pergunta do BIRD ficaram desligadas. Nos três conjuntos EHRSQL não havia dicionário aprovado. As 300 respostas de H.7 nesses conjuntos são repetições de D.1 e ajudam a observar variação entre coletas.
- **H.8** preparou 34 dicionários antes de receber as perguntas. O Luna teve acesso ao DDL e ao perfil agregado de E.1. A lista de campos veio do catálogo, inclusive para datas sem estatísticas. O filtro reteve 1.559 descrições de 1.641 campos. Houve recuperação em 582 das 600 perguntas. Essa cobertura mede a presença de definições, sem validar sua interpretação.

## Resultados pareados

Cada célula de H.7 e H.8 mostra acertos e, entre parênteses, ganhos e perdas em relação à D.1 histórica. EX divide acertos pelas respondíveis, incluindo abstenções indevidas e falhas no denominador. O total é descritivo e reúne avaliadores diferentes.

| Conjunto | Respondíveis | D.1 | H.7 | H.8 |
|---|---:|---:|---:|---:|
| SIHRD9 | 100 | 51 | 72 (+22/−1) | 54 (+6/−3) |
| Spider | 100 | 79 | 79 (+1/−1) | 79 (+1/−1) |
| BIRD Mini-Dev | 100 | 55 | 51 (+5/−9) | 50 (+3/−8) |
| MIMIC-IV | 80 | 63 | 61 (+3/−5) | 63 (+4/−4) |
| eICU | 67 | 40 | 40 (+5/−5) | 43 (+5/−2) |
| MIMIC-III | 67 | 39 | 40 (+5/−4) | 38 (+4/−5) |
| **Total** | **514** | **327** | **343 (+41/−25)** | **327 (+23/−23)** |

Apenas H.7 contra D.1 no SIHRD9 ultrapassou o critério de significância dos 12 contrastes primários (McNemar exato bilateral com Holm, p ajustado de 0,000069). Os demais tiveram p ajustado de 1. Uma rodada por condição e a dependência entre perguntas de uma mesma família limitam a inferência. EX não comprova equivalência semântica.

Nas 86 irrespondíveis, D.1 recusou corretamente 67 e tentou 19. H.7 recusou 69 e tentou 17, com quatro ganhos e duas perdas de recusa. H.8 recusou 64 e tentou 22, com um ganho e quatro perdas. Nas respondíveis, D.1 teve dez abstenções indevidas e oito falhas, H.7 teve seis e sete, H.8 teve onze e seis. O CM-DAVINT médio sobre as 514 respondíveis foi 36,91% em D.1, 37,74% em H.7 e 37,00% em H.8.

## Comparações exploratórias

No SIHRD9, H.7 obteve 71 acertos exatos e um resultado aceito com colunas extras. D.1 e H.8 tiveram 51 e 54 exatos. F.6 teve 80 aceitos e 72 exatos, H.2 teve 87 e 76, H.3 teve 86 e 78. H.7 ganhou quatro e perdeu 12 frente a F.6, ganhou um e perdeu 16 frente a H.2. As variantes anteriores também mudam a geração e o contexto. Não se pode atribuir toda a diferença ao planejamento.

Em uma inspeção posterior dos 22 ganhos de H.7 no SIHRD9, seis mostraram a mesma diferença. Entre as colunas de entrada e saída, o SQL de D.1 e H.8 usava somente a de entrada. H.7 e a referência usavam somente a de saída. Nas seis perguntas, a definição externa identificava a saída como data de competência. A definição inferida omitia essa convenção. Contamos referências a colunas na árvore SQL com SQLGlot, sem editar consultas nem reavaliar com base no gabarito. Essa associação sugere uma limitação da inferência de regras a partir do esquema. Outros detalhes das consultas também podem ter contribuído.

Nas 514 respondíveis, H.4 acertou 332, H.5 e H.6 acertaram 325 cada. Frente a H.4, H.7 ganhou 42 e perdeu 31, H.8 ganhou 22 e perdeu 27. Frente a H.7, H.8 ganhou 24 e perdeu 40. A [matriz completa](contrasts.csv) contém 212 comparações por conjunto, incluindo controles anteriores quando disponíveis. As amostras foram reutilizadas durante o desenvolvimento e não integram os resultados congelados do artigo.

## Consumo

A estimativa usa os tokens registrados e as tarifas históricas do projeto. H.7 custou US$ 0,2648, com mediana de 3,23 s por pergunta e percentil 95 de 9,25 s. H.8 custou US$ 0,3039 nas perguntas, com mediana de 3,38 s e percentil 95 de 10,26 s. As 59 chamadas de preparação de H.8 acrescentaram US$ 0,0372 uma vez para estes bancos. O total estimado foi US$ 0,6059, sem incluir trabalho humano na documentação externa, processamento local ou coletas anteriores.

## Conferência e reprodução

Na raiz, execute `python3 -S -m research.h78_tables` para conferir os hashes e reconstruir as tabelas a partir dos [pares](paired.csv), da [preparação](preparation.csv) e dos [controles históricos](../2026-12-21-h456/README.md). O comando dispensa bancos e API. Os [recibos](receipts.json) identificam o protocolo, o ambiente de coleta por hashes dos módulos, as entradas e as respostas privadas. `draft` identifica a repetição de H.2 usada na primeira etapa de H.3. CM vazio indica ausência de medida.

Para repetir com novas chamadas, use os bancos autorizados, os ZIPs originais de Spider e BIRD, as dependências e os manifestos privados de H.4–H.6. Para reabrir a coleta de H.4–H.6 em seu ambiente original, use o commit `e862123`. As verificações de coleta incluem todos os módulos do agente.

`induce` e `generate` usam a API paga. A primeira etapa envia DDL e perfil agregado. A segunda envia pergunta, esquema, relógio se aplicável, candidatos categóricos de D.1 e definições quando disponíveis. No SIHRD9 o vocabulário vem dos catálogos autorizados. Os filtros não garantem anonimização. Guarde as saídas em diretório privado. Retome cada etapa na mesma pasta com os mesmos parâmetros. As previsões e os resultados individuais têm checkpoints independentes.

```bash
set -e
umask 077
source .venv/bin/activate
out=$(mktemp -d "$PWD/runs/h78-XXXXXXXX")
base="$PWD/runs/sih-luna-Unl7NQXX"
src="$PWD/../../text-to-sql-chatbot"
export PYTHONPATH="$base/deps:$PWD"
args=(--source "$src" --db "$PWD/../../databases/sihrd9.duckdb" --base "$base" --prior "$PWD/runs/f456-luna-fJuFN4fm" --h456 "$PWD/runs/h456-luna-20261221" --out "$out")
python -m research.h78 prepare "${args[@]}"
python -m research.h78 induce "${args[@]}" --workers 24
python -m research.h78 generate "${args[@]}" --workers 24
python -m research.h78 score "${args[@]}"
python -m research.h78_tables --export "$out"
```

Nesta coleta `score --follow` acompanhou a geração em outro processo. O avaliador usa os mesmos limites de execução, com as duas variantes de cada pergunta em série. Os arquivos derivados ficam em `$out/results/`. Perguntas, dicionários, SQL e registros privados ficam fora do Git.
