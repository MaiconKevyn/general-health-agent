# H.3 · Validação dinâmica da cobertura dos relacionamentos

[Protocolo anterior à coleta](protocol.md) · [Métricas](metrics.csv) · [Contrastes](contrasts.csv) · [Sondagens](coverage.csv) · [Pares sem texto](paired.csv) · [Consumo](usage.csv) · [Recibos](receipts.json)

**As 158 revisões recuperaram duas respostas e perderam uma.** Os dois ganhos preservaram as junções. No SIHRD9, nenhuma revisão mudou o acerto por execução. A evidência desta rodada favorece manter H.3 como ablação de desenvolvimento.

## Comparação pareada

GPT-6 Luna respondeu novamente às [mesmas 100 perguntas de cada conjunto](../2026-12-21-samples/README.md). H.2r é a primeira geração desta rodada, com as mesmas 251 ativações temporais da [H.2 histórica](../2026-12-21-h2/README.md). H.3 preserva o rascunho sem alerta e permite uma revisão com alerta. A decisão independe da referência e do avaliador. Quando o SQL é idêntico, o avaliador reutiliza o resultado da primeira etapa.

EX inclui as abstenções indevidas e falhas no denominador de respondíveis (N). As três últimas colunas mostram ganhos / perdas de H.3, em perguntas. O controle com documentação equivalente é F.6 no SIHRD9 e F.3 nos demais conjuntos. Apenas SIHRD9 dispõe de dicionário autorizado para F.6.

| Conjunto | N | F.3 | F.6 | H.2 | H.2r | H.3 | vs. H.2r | vs. H.2 | vs. controle |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 100 | 60% | 80% | 87% | 86% | 86% | 0 / 0 | 3 / 4 | 8 / 2 |
| Spider | 100 | 76% | — | 72% | 73% | 73% | 1 / 1 | 4 / 3 | 2 / 5 |
| BIRD Mini-Dev | 100 | 48% | — | 50% | 43% | 44% | 1 / 0 | 7 / 13 | 7 / 11 |
| MIMIC-IV | 80 | 51,25% | — | 43,75% | 47,50% | 47,50% | 0 / 0 | 3 / 0 | 2 / 5 |
| eICU | 67 | 40,30% | — | 40,30% | 40,30% | 40,30% | 0 / 0 | 4 / 4 | 4 / 4 |
| MIMIC-III | 67 | 35,82% | — | 38,81% | 38,81% | 38,81% | 0 / 0 | 3 / 3 | 5 / 3 |

Somando para conferência, H.3 acertou 294 de 514 respondíveis. H.2r acertou 293, H.2 histórica 297 (24 ganhos e 27 perdas de H.3) e os controles 296 (28 ganhos e 30 perdas). No SIHRD9, H.3 ganhou 28 e perdeu duas frente a F.3, comparação que também muda a documentação. A execução exata nesse banco passou de 76 na H.2 histórica a 78 em H.2r e H.3. Outras oito respostas H.3 foram aceitas como superconjunto. CM-DAVINT foi 45,34%, 46,20% e 46,85%, respectivamente. As [métricas](metrics.csv) incluem CM para todos os braços. EX e CM não demonstram equivalência semântica.

H.3 teve 478 execuções, 25 abstenções indevidas e 11 falhas. Nas 86 irrespondíveis, H.2r e H.3 recusaram as mesmas 71 e tentaram 15. Foram 16 de 20 recusas corretas em MIMIC-IV, 28 de 33 em eICU e 27 de 33 em MIMIC-III. Frente à H.2 histórica, houve uma recusa correta recuperada e três perdidas.

O contraste principal compara H.3 com H.2r. Os seis testes bilaterais exatos de McNemar tiveram p ajustado por Holm de 1,00. Há poucos pares discordantes para estimar o efeito. Comparações históricas incluem variação entre gerações e tempos de execução. Os avaliadores diferem entre conjuntos e estas amostras já orientaram o desenvolvimento.

## O que a validação detectou

A [validação local](../../healthbench/linking/coverage.py) agrupa cada lado pelas chaves da junção após aplicar filtros locais suportados. Verifica junções internas ou à esquerda entre tabelas físicas, até quatro por consulta. A busca por um catálogo complementar exige tabelas públicas autorizadas com os mesmos nomes de campos. Nenhuma substituição é automática. A revisão recebe os riscos qualitativos e o SQL inicial. Uma chave ausente pode refletir uma exclusão intencional e uma relação de um para muitos pode ser legítima.

| Conjunto | Perguntas com JOIN | Com sonda concluída | Junções sondadas / encontradas | Falhas de sonda | Revisões | SQL alterado |
|---|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 49 | 23 | 27 / 72 | 8 | 19 | 9 |
| Spider | 44 | 40 | 47 / 53 | 0 | 28 | 6 |
| BIRD Mini-Dev | 72 | 52 | 83 / 145 | 3 | 42 | 16 |
| MIMIC-IV | 49 | 47 | 57 / 74 | 0 | 19 | 12 |
| eICU | 47 | 46 | 48 / 58 | 0 | 29 | 12 |
| MIMIC-III | 53 | 53 | 66 / 82 | 0 | 21 | 8 |

Das 484 junções encontradas, 328 foram sondadas. Destas, 236 foram marcadas como parciais por omitirem filtros ou outras relações. Uma sonda que falha não comprova cobertura. Das 158 revisões, 63 mudaram o SQL ou a decisão de responder. A revisão acontece uma única vez, sem nova validação de cobertura da resposta final.

**Inspeção posterior dos três pares que mudaram de acerto.** As posições seguem a ordem de cada amostra em `paired.csv`. Nenhuma alteração manual entrou no placar.

- Spider, par 80. A revisão removeu uma contagem extra da projeção e manteve a ordenação pela mesma contagem. A junção permaneceu igual.
- BIRD, par 65. A revisão exigiu um separador antes de converter uma duração. A junção permaneceu igual. Uma sonda diagnóstica sem os filtros encontrou cobertura completa. Os filtros da consulta explicam o alerta.
- Spider, par 76. A revisão trocou SQL correto por abstenção. A verificação parcial incluiu um filtro deliberado de exclusão. Remover os filtros reduziu de quatro para uma as linhas sem correspondência em uma das junções.

No SIHRD9, duas perguntas de agregação geográfica continuam incorretas. As sondas detectaram chaves sem correspondência. Em uma delas, manter registros sem rótulo preservou a população mas não recuperou o agrupamento esperado. Na outra, o modelo manteve a exclusão. Em outro caso, o rascunho já combinava catálogos e acertou antes da revisão. A presença de um alerta não estabelece a causa de um erro.

Uma próxima experiência pode comparar cobertura com e sem filtros do destino antes de acionar a revisão. Para isolar o efeito do alerta, seria necessário incluir uma segunda geração sem alertas nas mesmas perguntas.

## Reprodução e custo

Na raiz, `python3 -m research.h3_tables` confere os hashes e reconstrói as tabelas a partir dos pares publicados e dos estudos anteriores, sem API, SDK ou bancos. Os campos `draft` correspondem a H.2r. Os arquivos públicos omitem perguntas, SQL e contagens clínicas. A execução das consultas requer os bancos e artefatos privados descritos em [H.2](../2026-12-21-h2/README.md). Para reabrir a coleta histórica de H.2, use o commit `2fe5cb7`, que preserva os hashes daquele agente.

A nova coleta usa a API paga da OpenAI em `generate` e `review`. Use apenas entradas autorizadas. O provedor recebe pergunta, esquema, perfil, relógio opcional, candidatos e documentação quando aplicáveis. A revisão também envia o SQL produzido e os alertas qualitativos. Linhas e totais das sondagens ficam locais. O avaliador usa referências apenas localmente.

```bash
set -e
umask 077
source .venv/bin/activate
out=$(mktemp -d "$PWD/runs/h3-XXXXXXXX")
base="$PWD/runs/sih-luna-Unl7NQXX"
export PYTHONPATH="$base/deps:$PWD"
args=(--source "$PWD/../../text-to-sql-chatbot" --db "$PWD/../../databases/sihrd9.duckdb" --base "$base" --prior "$PWD/runs/f456-luna-fJuFN4fm" --h1 "$PWD/runs/h1-luna-20261221" --out "$out")
python -m research.h3 prepare "${args[@]}"
python -m research.h2 generate "${args[@]}" --workers 24
python -m research.h3 review "${args[@]}"
python -m research.h2 score "${args[@]}"
python -m research.h3 score "${args[@]}"
python -m research.h3_tables --export "$out"
```

Retome com a mesma pasta. Nesta rodada, `review --follow` e a pontuação dos rascunhos com `score --follow` de H.2 acompanharam a geração em processos separados. O paralelismo pode afetar os limites de tempo. A revisão usou até 16 chamadas simultâneas. O resultado final está em `$out/results/`.

Pelas tarifas históricas, as 600 primeiras respostas custaram US$ 0,2395 e as 158 revisões US$ 0,1199, total estimado de US$ 0,3594. As medianas foram 4,73 s e 4,99 s por chamada, respectivamente. A estimativa depende do cache e não inclui processamento local. As durações por etapa e conjunto estão em [consumo](usage.csv) e [sondagens](coverage.csv).
