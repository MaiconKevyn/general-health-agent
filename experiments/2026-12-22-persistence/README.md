# Por que 93 perguntas divergem nas três gerações?

[93 fichas em CSV](cases.csv) · [118 comparações](probes.csv) · [Mecanismos](summary.csv) · [Sensibilidade](sensitivity.csv) · [Intervalos](intervals.csv) · [Protocolo](protocol.md) · [Estudo de origem](../2026-12-22-audit/README.md)

Nas 1.899 perguntas em que Luna D.1 reproduziu integralmente o resultado do gabarito nas três gerações, **93 (4,90%)** divergiram dele nas três sob pelo menos uma mesma intervenção. A comparação usa a consulta de referência como controle. Também ela pode falhar. O resultado mede a fragilidade da concordância em perguntas previamente selecionadas pelo acerto.

Uma explicação recorrente é que a base original satisfazia uma condição que a pergunta deixou implícita. Por exemplo, com uma medição por horário, contar registros ou horários distintos produz a mesma ordem. Se houver duas linhas às 10h e uma às 9h, a penúltima linha pode ser das 10h e o penúltimo horário será 9h. Repetir a geração sobre os mesmos dados dificilmente revelaria essa diferença.

## Hipóteses de responsabilidade

Um assistente de IA inspecionou a pergunta, o SQL efetivo do gabarito e os três SQLs efetivos de cada caso. Cada pergunta recebeu uma hipótese principal no [registro de leitura](review.csv). Os testes locais verificam mecanismos, sem avaliação humana independente ou decisão sobre validade clínica. Os grupos são exclusivos para facilitar a contagem. Uma pergunta pode envolver mais de um problema.

| Hipótese principal | MIMIC-IV | eICU | MIMIC-III | Total | Persistem sem ausências e empates |
|---|---:|---:|---:|---:|---:|
| Duas ou mais interpretações defensáveis | 22 | 12 | 18 | **52** | 14 |
| Possível erro ou pressuposto frágil do gabarito | 5 | 1 | 6 | **12** | 1 |
| Possível erro do agente | 0 | 3 | 3 | **6** | 6 |
| Ausência convertida em zero pelo agente | 7 | 1 | 3 | **11** | 11 |
| Mesmo valor com multiplicidade diferente | 2 | 8 | 1 | **11** | 6 |
| Questão mista | 0 | 1 | 0 | **1** | 1 |
| **Total** | **36** | **26** | **31** | **93** | **39** |

Uma hipótese de erro exige que o enunciado ou a operação solicitada favoreça uma leitura e que a execução sustente o mecanismo. Onde faltam regras sobre ausência, cardinalidade ou significado temporal, registramos a decisão pendente. Não cabe comparar a qualidade do agente e do gabarito pelo placar 6 a 12. Onze dos doze indícios do lado do gabarito dependem de uma intervenção artificial que introduz nulos. Nenhuma consulta de diagnóstico entra em EX, em D.1 ou na geração.

### Gabarito · uma inversão e onze mínimos

- **eICU 903.** Pela ordem verbal dos eventos, o gabarito parece testar a sequência inversa. Trocar apenas o sentido do comparador temporal preservou o resultado original e reproduziu as três previsões ao recuar as datas em 30 dias. É o primeiro caso a conferir com um segundo leitor. Os números identificam posições na partição de avaliação.
- **11 perguntas de mínimo.** A referência seleciona a data da primeira linha após ordenar a medida em ordem crescente. Na cópia com ausências, a medida dessa linha era nula nos 11 casos. Filtrar nulos reproduziu exatamente as três previsões em oito. Nos outros três não restou medida numérica e as previsões retornaram nulo ou nenhuma linha. É preciso definir se a presença de medidas nulas é admissível e qual deve ser a representação da ausência. A referência original pode ter sido escrita sob uma hipótese de completude.

### Agente · seis casos para investigar primeiro

| Posição | Evidência e limite |
|---|---|
| eICU 100 | Nas cinco intervenções comuns faltava ao menos um operando da comparação. A referência devolveu nulo. As três consultas com teste de existência devolveram falso. Falta distinguir ausência de evidência de uma comparação negativa. |
| eICU 890 e 893 | A redação se refere à pessoa. Adicionar ao gabarito a condição de mesma estadia reproduziu as três saídas em cada caso. A restrição extra pode descartar sequências válidas. Também há que conferir se as fontes dos eventos são intercambiáveis. |
| MIMIC-III 1104 | Exigir a mesma internação ao vincular eventos reproduziu o ranking do agente. A referência também conta combinações de eventos, enquanto uma consulta pode testar apenas existência. O efeito da internação neste cenário não decide a unidade de contagem. |
| MIMIC-III 557 | A pergunta parece descrever a origem da entrada. Trocar nas previsões o tipo administrativo pela origem, com o termo correspondente, reproduziu a referência nas três gerações. A leitura depende do dicionário do esquema. |
| MIMIC-III 343 | A busca por trecho do nome ampliou a seleção. Restringir ao rótulo exato reproduziu a referência nas três gerações. É preciso verificar se os termos adicionais representam o mesmo conceito. |

### Decisões que o enunciado deixa abertas

- **30 perguntas de posição.** A referência seleciona horários distintos para comparar medições. As 36 combinações de pergunta e cenário permitem separar ordenação, desempate e presença de valor. A análise detalhada está abaixo.
- **13 com valores distintos no mesmo horário.** Cada geração escolheu um valor que constava entre os devolvidos pela referência. Uma resposta escalar perde os demais. Em duas dessas perguntas, duplicar linhas também criou uma diferença de multiplicidade.
- **2 com nomes concorrentes.** Em MIMIC-IV 245, cada geração devolveu parte dos nomes. Em MIMIC-III 283, duas incluíram o nome do gabarito e outro, enquanto a terceira escolheu apenas a alternativa. Uma causa única para as três consultas seria enganosa.
- **7 com coluna ou tempo ambíguo.** Uma envolve tipo de amostra ou nome do exame, três envolvem ano civil ou corte móvel, uma depende da âncora do prazo, uma da data de admissão ou de diagnóstico e uma de sobreposição ou início no mês. Nesta última, igualar as datas de início não bastou. Exigir início dentro do mês retirou a data das saídas, ainda com diferença de representação entre nulo e nenhuma linha.

### Casos mantidos em separado

**11 saldos ou totais.** Em 18 combinações de pergunta e cenário, a referência propagou nulo e as três gerações aplicaram zero a parcelas ausentes. Retirar esse valor padrão reproduziu a referência em todas. A soma de um conjunto comprovadamente vazio pode ter zero como identidade. Já um saldo com uma parcela desconhecida pode virar um número enganoso. O requisito para decidir é a política de completude do dado.

**11 diferenças de multiplicidade.** As linhas da referência repetiam o mesmo resultado e as previsões entregavam uma cópia. A eliminação de duplicatas reconciliou os resultados. A comparação preserva repetições. Descartá-las em qualquer consulta também apagaria ocorrências legítimas. Houve 17 comparações desse tipo no conjunto, incluindo as duas perguntas cuja hipótese principal envolve valores diferentes em outro cenário.

**eICU 857, misto.** A referência conta estadias para uma pergunta sobre pessoas e o agente usa um termo mais amplo. Trocar só a unidade de contagem preservou o resultado do gabarito nos dois cenários comuns. Restringir o termo do agente reconciliou as três respostas em ambos. Aqui é possível separar uma fragilidade potencial do gabarito do mecanismo que afetou a saída observada.

## Como isolar a regra de posição

Em [positions.csv](positions.csv) cada célula de teste conta quantas das três previsões foram reproduzidas por uma mudança na referência. Primeiro preservamos os horários distintos, escolhendo no empate o identificador extremo na direção da ordenação. Depois contamos registros ordenados por horário e identificador. Nos esquemas MIMIC repetimos com exclusão de nulos. O eICU já excluía nulos nessas perguntas. O identificador é uma convenção de diagnóstico sem prioridade clínica presumida.

| Cenário | Comparações | Resultado |
|---|---:|---|
| Original | 30 | Todas as alternativas aplicáveis preservaram os três acertos. |
| Empates de horário | 16 | Só desempatar bastou em 7. Em outras 9 foi preciso contar registros entre as alternativas testadas. |
| Medidas ausentes | 17 | Excluir nulos bastou em 15. Em uma, só o desempate bastou. Outra exigiu excluir nulos e contar registros. |
| Duplicação | 3 | Nos três, só desempatar falhou e contar registros reproduziu as previsões. |

A intervenção de empate desloca horários para o primeiro do grupo no dia. Pode modificar a inclusão em uma janela temporal além de criar empates. A de ausência substitui sistematicamente medidas selecionadas por nulo. Nenhuma delas simula a frequência natural desses problemas.

## Persistência, sensibilidade e incerteza

A [RQ3 original](../2026-12-20-rq3/README.md) encontrou 126 divergências estritas em 2.147 pares iniciais. Uma triagem limitada a falhas posteriores perderia 102/126 (80,95%). Os 1.899 acertos repetidos já eram 88,45% dos elegíveis. Restringindo a 135 famílias locais com os dois grupos e ponderando pela composição das falhas posteriores, a diferença entre taxas cai de 4,31 para 0,68 ponto percentual (intervalo de −2,21 a +3,87). Ver [composição](../2026-12-22-audit/composition.csv). A base maior explica parte substancial da contagem. A seleção é retrospectiva.

Entre os 1.899 acertos repetidos, houve 112 perguntas com divergência em alguma rodada. Em 93 pelo menos uma intervenção foi comum às três. A exigência de um mesmo cenário exclui a possibilidade de contar três motivos inteiramente separados como uma repetição. Ainda assim, uma mesma intervenção pode separar os SQLs por razões distintas.

| Intervenções incluídas após o filtro estrito | R1 | Alguma de três | Mesma nas três / 1.899 | Mesma nas quatro / 1.429 |
|---|---:|---:|---:|---:|
| Todas as elegíveis | 102 | 112 | 93 | 67 |
| Sem introduzir ausências | 76 | 84 | 69 | 50 |
| Sem criar empates | 76 | 89 | 65 | 44 |
| Sem ambas | 46 | 54 | 39 | 26 |
| Só deslocamentos de datas | 34 | 42 | 28 | 17 |

O recorte sem ambas remove 54 perguntas da contagem de divergências, mantendo o denominador. Restam 13/638 no MIMIC-IV, 12/614 no eICU e 14/647 no MIMIC-III. Dessas 39, 28 divergem ao recuar as datas em 1, 30 ou 365 dias, e as outras 11 na duplicação de registros. O teste com Mini usa uma geração existente. Das 93, 73 também eram elegíveis com Mini. Delas, 67 compartilhavam uma intervenção nas quatro gerações, seis não, e 20 das 93 ficaram fora do recorte. As referências e o provedor são comuns.

**Famílias.** A correspondência [entre esquemas](families.csv) reúne moldes idênticos após normalização NFKC, caixa e espaços. As 466 famílias locais de perguntas respondíveis formam 190 moldes globais, 181 deles presentes nos 1.899 controles repetidos. Os 93 casos abrangem 41 famílias locais e 29 moldes globais. Os cinco mais frequentes respondem por 46 casos. Os 11 mínimos estão concentrados em dois moldes. Não são 93 replicações independentes.

**Intervalos descritivos de 95%.** Reamostramos os moldes globais com reposição, levando juntos todos os esquemas de cada molde e restaurando os pesos originais dos esquemas em cada denominador. Usamos 10.000 réplicas, semente 20261222 por estimativa e quantis inclusivos. A persistência foi de 4,90% (2,66 a 7,59%), de 2,05% (1,09 a 3,40%) sem ausências e empates e de 4,69% (2,36 a 7,55%) nas quatro gerações elegíveis. Para a fração omitida, reamostramos os 184 moldes de todos os 2.147 controles iniciais antes de formar a razão. O intervalo passou de 73,20–88,04% por família local para 73,37–87,96% por molde global. Essa análise não cobre a escolha das intervenções, novas gerações, classificações alternativas ou moldes diferentes com intenção semelhante.

## Como conferir cada caso

A seleção usa o [filtro estrito](../2026-12-22-audit/README.md) e preserva os avaliadores. O controle exige concordância no avaliador e no multiconjunto integral, sem ordem e com repetições. Na cópia, a discordância deve ocorrer nas duas comparações e ter sido reproduzida. Excluem-se a conversão para maiúsculas, a diferença entre nulo e nenhuma linha e diferenças escalares até 0,000001. Na reexecução local, conferimos 93 controles e 118 pares pergunta–cenário com quatro SQLs por par, totalizando 844 execuções por passagem antes dos diagnósticos. Duas passagens devolveram arquivos privados idênticos. Não houve nova geração nem custo de API.

- Em 73 perguntas havia um cenário comum, em 17 havia dois, em duas havia três e em uma havia cinco. As 118 comparações se dividem em 39 empates, 29 ausências, 11 duplicações e 39 deslocamentos de datas. Em 70 mudaram ambos os lados, em 34 só a referência e em 14 só as previsões. Mudar de resposta quando o dado muda pode ser correto.
- Em 84 das 93 perguntas os três textos SQL eram distintos. Em 85 as três saídas eram iguais entre si em todos os cenários comuns, incluindo 78 das 84 com textos distintos. Em oito houve ao menos uma discordância entre as próprias previsões.
- Em [cases.csv](cases.csv), `dataset` e `ordinal` formam a chave. `scenarios` e `probes` estão na mesma ordem. `retained` indica persistência sem as intervenções de ausência e empate. `mini_common` em branco indica inelegibilidade. O [explorador](../../research/persistence_report.py) explica em português cada código e a decisão que falta.
- Em [probes.csv](probes.csv), `checks_met` conta verificações específicas do teste. Inclui pertinência a um conjunto, ausência de informação e comparações exatas, conforme a [implementação](../../research/persistence_probes.py). O campo fica vazio para a relação assimétrica entre conjuntos. Não é uma métrica de acerto. Os testes foram escolhidos após a leitura e algumas mudanças combinam operações. Reproduzir uma saída nesta instância não estabelece equivalência.

### Reprodução pública

Na raiz, sem chave, pacotes externos ou bancos, confira os hashes e tabelas e gere as fichas em um destino inédito.

```bash
shasum -a 256 -c experiments/2026-12-22-persistence/inputs.sha256
python3 -S -m research.persistence_tables
python3 -S -m research.persistence_report --out runs/persistencia/fichas.html
```

### Reprodução local com dados autorizados

Requer o ambiente D.1, bancos, previsões privadas congeladas e cópias verificadas da [auditoria anterior](../2026-12-22-audit/README.md). Os comandos só executam SQL localmente. O segundo usa as hipóteses registradas na revisão. Nenhum comando reconstitui o julgamento semântico de forma independente.

```bash
umask 077
base=$(mktemp -d runs/revisao93.XXXXXXXX)
out="$base/replay"
.venv/bin/python -m research.persistence_replay --out "$out" &&
.venv/bin/python -m research.persistence_evidence --out "$out" &&
for file in families.csv probes.csv positions.csv; do
  cmp "$out/$file" "experiments/2026-12-22-persistence/$file" || exit 1
done
```

O arquivo local `PRIVATE.json` contém perguntas, SQLs e resultados. Não publicar. Manter as fichas e os rótulos fora da [avaliação cega](../2026-12-22-audit/clinical.md). Nenhum instrumento de revisão humana foi preenchido. Como próximos passos, conferir a inversão, os seis indícios do agente e o caso misto com leitores independentes, explicitar contratos para ausência e multiplicidade e testar qualquer mudança futura em moldes reservados, incluindo controles concordantes e perdas.
