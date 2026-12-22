# Auditoria dos 161 erros da H.14 e prioridades para a H.19

[Inventário por par](inventory.csv) · [Conjuntos](datasets.csv) · [Grupos](groups.csv) · [Causas](causes.csv) · [Controles](controls.csv) · [Teste de sensibilidade](blank_summary.csv) · [Resultados do teste](blank_trials.csv)

A [H.14](../2026-12-21-h14/README.md) acertou 353 de 514 perguntas respondíveis. Dos 161 erros, 141 consultas executaram com resultado divergente, 14 foram recusas indevidas e seis falharam na execução. As 86 irrespondíveis constituem outra avaliação, com 68 recusas corretas e 18 tentativas. Nenhuma chamada de modelo foi feita nesta auditoria. A H.19 continua em planejamento.

## Evidência de recuperação

| Conjunto | Erros | Acerto histórico | Só em diagnóstico | Sem recuperação observada |
|---|---:|---:|---:|---:|
| SIHRD9 | 29 | 21 | 3 | 5 |
| Spider | 20 | 2 | 6 | 12 |
| BIRD Mini-Dev | 46 | 20 | 14 | 12 |
| MIMIC-IV | 16 | 9 | 2 | 5 |
| eICU | 25 | 5 | 7 | 13 |
| MIMIC-III | 25 | 9 | 6 | 10 |
| **Total** | **161** | **66** | **38** | **57** |

As três classes são mutuamente exclusivas. `history` indica que pelo menos um dos 18 controles acertou a mesma pergunta. Se nenhum acertou, `probe_only` identifica uma edição ou transformação diagnóstica que coincidiu com a referência. Os demais são `unresolved`. O último grupo inclui casos sem uma intervenção testável nesta auditoria. A classificação indica a evidência disponível, sem estimar a probabilidade de sucesso de um novo agente.

A comparação considera C.3, D.1, F.3, H.1 a H.13, H.16 e H.17 nos seis conjuntos. Excluímos o rascunho H.2r, séries parciais e as extensões H.15 e H.18 da própria H.14. Estas duas extensões não corrigiram erros da H.14. Várias séries compartilham gerações, portanto a quantidade de acertos históricos por pergunta não equivale ao número de repetições independentes. A H.2, por exemplo, recupera 34 erros, mas perde 90 acertos da H.14. Escolher sempre a variante vencedora por pergunta exigiria conhecer o resultado.

## Classificação

Cada par recebe uma causa primária para evitar contagem dupla. Na revisão, comparamos a pergunta, o SQL final da H.14, a referência, o estado da execução e a forma dos resultados. Nas falhas de execução e abstenções registramos o comportamento observado. Nos demais, priorizamos a diferença que reproduziu o resultado, quando isolada, ou a principal divergência aparente. SQLs que diferem em vários pontos podem admitir outras classificações. Quatro casos ficaram como revisão de referência ou atribuição incerta. Não houve arbitragem independente.

| Grupo | Erros | Conjuntos | Histórico | Só diagnóstico | Sem recuperação |
|---|---:|---:|---:|---:|---:|
| Valores e ausência | 30 | 4 | 9 | 18 | 3 |
| Colunas e rótulos da resposta | 27 | 5 | 16 | 7 | 4 |
| Junções e unidade de contagem | 27 | 6 | 7 | 4 | 16 |
| População e tempo | 22 | 5 | 13 | 1 | 8 |
| Tipo, escala e precisão | 14 | 6 | 4 | 8 | 2 |
| Recusas indevidas | 14 | 3 | 5 | 0 | 9 |
| Fonte ou medida escolhida | 10 | 2 | 5 | 0 | 5 |
| Ranking e empates | 7 | 3 | 3 | 0 | 4 |
| Falhas de execução | 6 | 4 | 4 | 0 | 2 |
| Revisão ou causa incerta | 4 | 3 | 0 | 0 | 4 |

- `missing` cobre marcadores de ausência e domínio inválido. `value` inclui correspondência de códigos, abreviações e listas. O BIRD concentra 22 dos 30 erros do grupo e todos os 14 de ausência.
- `shape` cobre 16 divergências de colunas ou formato. `label` cobre 11 divergências na representação, por exemplo identificador, nome curto ou descrição longa. Das 27 ocorrências, 13 estão no SIHRD9, cinco no MIMIC-III, quatro no MIMIC-IV, três no Spider e duas no BIRD.
- `join` cobre vínculo, direção e inclusão de entidades sem correspondência. `grain` cobre população contada, multiplicidade e nível de agregação. A [H.18](../2026-12-21-h18/README.md) testou apenas uma parte desse problema. Não houve acerto em suas nove opções disponíveis para oito erros.
- `filter` cobre população, `date` o evento ou intervalo, `numeric` a representação numérica, `abstain` a recusa, `source` a fonte ou medida e `rank` a seleção de posições e empates. Em `binding` há três erros de resolução e um de sintaxe. As duas interrupções por limite ficam em `timeout`. `review` indica atribuição incerta ou possível convenção da referência.

## Como interpretar as sondagens

Reexecutamos localmente os 147 SQLs disponíveis nos 161 erros. A auditoria manteve os avaliadores históricos, a referência congelada do SIHRD9 e os relógios de cada adaptador. Os conjuntos de desenvolvimento já influenciaram a escolha de edições. Os testes dirigidos foram feitos apenas nos erros e podem usar a referência. Eles não medem regressões nos acertos originais. As anotações conservam uma intervenção positiva por caso, sem pretensão de exaurir as alternativas.

- Em 65 casos uma edição de SQL coincidiu com o resultado esperado. Entre elas, devolver a medida do ranking resolveu oito casos do SIHRD9, trocar a coluna de título resolveu quatro do MIMIC-III e mudar a representação do dia juliano resolveu cinco no eICU e MIMIC-III.
- Em oito outros casos bastou transformar o resultado executado. No MIMIC-IV, quatro passaram ao selecionar uma coluna (`columns`) e dois ao dividir o percentual por 100 (`scale`). Em dois casos de empate, a primeira linha coincidiu (`first`). A ordem pode ser instável.
- Das 73 coincidências, 35 já tinham acerto histórico. Restam 36 SQLs editados e duas transformações sem acerto anterior. A união de 104 casos é descritiva. Comparar resultados em uma única instância não prova equivalência semântica nem ganho do agente.

Em `sql_probe`, os códigos descrevem edições de projeção (`metric`, `title`, `label`, `split`, `case`), numéricas (`numeric`, `precision`, `decimal`, `scale`), temporais (`time`, `direction`), de elegibilidade (`age`, `extra`, `path`), de valor e validade (`blank`, `positive`, `sentinel`, `null`, `domain`, `code`, `literal`, `membership`, `tokens`) e de multiplicidade ou relacionamento (`inner`, `all`, `events`, `scope`, `name`, `code_distinct`). Um campo vazio não distingue ausência de teste de um teste sem êxito. O relatório privado mantém perguntas, consultas e observações por caso.

### Teste exploratório de texto em branco

Examinamos todos os 600 SQLs ou abstenções da H.14. Em 114 SQLs, incluindo uma tentativa em irrespondível, o analisador identificou testes diretos de nulidade sobre colunas. Comparamos dois modos de tratar texto vazio ou composto por espaços como ausente, sem mudar a geração. As duas versões foram reaplicadas nos seis conjuntos. Os 486 casos sem o padrão permanecem com o resultado original.

- `literal` aplica `NULLIF(TRIM(CAST(c AS TEXT)), '')`. Recuperou seis acertos do BIRD e perdeu oito, quatro em cada conjunto de transferência. O pós-processamento desses dois adaptadores substitui duas aspas simples consecutivas por uma, invalidando a expressão. A falha pertence à integração com o avaliador.
- `length` aplica `CASE WHEN LENGTH(TRIM(CAST(c AS TEXT))) > 0 THEN c END`. Recuperou os mesmos seis acertos do BIRD sem perdas observadas. O total no replay seria 359/514 (69,84%). A segunda expressão foi avaliada após detectar o problema da primeira. O ganho se concentrou em uma única base. Texto vazio pode ser uma categoria válida e a conversão é inadequada para alguns tipos. Não habilitamos a transformação no agente.

## Proposta para a H.19

Priorizar uma única intervenção sobre a H.14, com geração inicial fixa. Verificar se as **expressões finais correspondem às informações pedidas**, levando em conta papéis e evidência do catálogo. A H.6 verificava o número de colunas. A H.14 revisa predicados. A proposta acompanha a origem das colunas da saída por aliases e CTEs, incluindo a medida que determina o ranking.

1. Derivar os papéis solicitados, como identificador, rótulo, medida e unidade, da pergunta e de documentação autorizada. Distinguir campo solicitado, chave interna e critério de ordenação. Registrar ambiguidades.
2. Sinalizar o conflito entre papel e expressão final. Gerar uma edição limitada que recupera uma medida já calculada, retira um campo excedente ou troca uma representação pela alternativa no mesmo escopo. Bloquear mudanças de coorte, agrupamento, cardinalidade ou ordenação. Conferir efeitos de DISTINCT, nomes e posições usadas em ORDER BY.
3. Pedir ao Luna uma escolha apenas quando houver alternativa e justificativa verificável. Preservar o original diante de convenção implícita, empate ou evidência insuficiente. Nunca passar os rótulos desta auditoria, gabaritos ou nomes de conjuntos ao agente.
4. Testar isoladamente a revisão de valores em outra ablação. Usar evidência de campos consultados, separadores e marcadores de ausência, com validação local e sem inferir que zero é sempre ausência. Uma terceira ablação pode comparar fontes concorrentes de eventos a partir de documentação e valores compatíveis, mantendo aberta a opção de abstenção.

A [pesquisa do BIRD](https://arxiv.org/abs/2305.03111) documenta dificuldades com valores e qualidade de dados. [CHESS](https://arxiv.org/abs/2405.16755) investiga recuperação de evidências e testes de intenção em linguagem natural. [CHASE-SQL](https://arxiv.org/abs/2410.01943) explora geração e seleção de candidatos. A combinação e as restrições propostas acima são hipóteses próprias para avaliação.

Congelar a próxima ablação antes da coleta. Medir acertos ganhos e perdidos por conjunto, impacto nas irrespondíveis, custo, latência e EX por pergunta. Usar McNemar exato com Holm nos seis contrastes contra H.14 e análise de sensibilidade por família. Reservar perguntas ou famílias inéditas para a confirmação. Uma melhoria restrita a um único banco não demonstra transferência.

## Reprodução

`python3 -S -m research.h14_errors` confere os hashes, cruza as [anotações](annotations.csv) com os pares públicos congelados até H.18 e recompõe as tabelas. O verificador usa somente a biblioteca padrão. Ele não reproduz a revisão qualitativa ou as edições manuais, que dependem de dados privados.

Para repetir o teste de campos em branco, use os bancos e arquivos privados autorizados no [ambiente da H.18](../2026-12-21-h18/README.md). O comando não chama o modelo. Compare o arquivo gerado com `blank_trials.csv`. Interrupções por limite podem depender da carga local.

```bash
set -e
umask 077
source .venv/bin/activate
out=$(mktemp -d "$PWD/runs/h14-blanks-XXXXXXXX")
base="$PWD/runs/sih-luna-Unl7NQXX"
export PYTHONPATH="$base/deps:$PWD"
python -m research.h14_blank_probe --base "$base" --prior "$PWD/runs/f456-luna-fJuFN4fm" \
  --source "$PWD/../../text-to-sql-chatbot" --db "$PWD/../../databases/sihrd9.duckdb" \
  --h14 "$PWD/runs/h14-luna-20261221" --out "$out"
```
