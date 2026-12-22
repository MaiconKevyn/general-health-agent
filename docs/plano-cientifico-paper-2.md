# Segundo artigo · Quanto um agente de Text-to-SQL aprende ao conectar um banco de saúde?

[Protocolo executável](../experiments/ablation/v2/README.md) · [Contrastes por pergunta de pesquisa](../experiments/ablation/v2/contrasts.csv) · [Matriz de variantes](../experiments/ablation/v2/matrix.csv) · [Primeiro artigo](../paper/README.md)

**Título de trabalho** *Towards Self-Adapting Text-to-SQL Agents for Healthcare — Autonomous Schema Discovery, Semantic Grounding and Cross-Database Generalization*

**Pergunta central** — Ao receber uma pergunta e acesso de leitura a um banco desconhecido, quanto o agente consegue descobrir sobre a estrutura, o significado dos campos e as convenções locais para responder ou se abster corretamente, sem escrever regras para cada instituição?

O primeiro artigo investiga o que a acurácia por execução pode esconder. O segundo estuda a origem do conhecimento usado para gerar e revisar o SQL. A unidade experimental é a mesma pergunta, na mesma fotografia do banco, com o mesmo modelo e repetição. Alteramos as evidências ou o procedimento de revisão. Mantemos código, instruções da variante e critérios de decisão comuns entre bancos. Adaptadores cuidam de permissões, relógio, dialeto e avaliação.

## O que motivou a hipótese

Nas [600 perguntas de desenvolvimento com Luna](../experiments/2026-12-21-h14/metrics.csv), 514 eram respondíveis e 86 irrespondíveis. Os [pares observados](../experiments/2026-12-21-h14/contrasts.csv) mostram onde o ganho se concentrou.

| Variante histórica | EX | Recusas corretas | SIHRD9 | Três EHR | Spider e BIRD |
|---|---:|---:|---:|---:|---:|
| D.1 | 327/514 | 67/86 | 51/100 | 142/214 | 134/200 |
| H.10 | 346/514 | 68/86 | 64/100 | 148/214 | 134/200 |
| H.14 | 353/514 | 68/86 | 71/100 | 148/214 | 134/200 |

H.14 ganhou 49 acertos e perdeu 23 frente a D.1. Dos 26 acertos líquidos, 20 vieram do SIHRD9. Spider ganhou um e BIRD perdeu um. Os sete acertos líquidos de H.14 sobre H.10 vieram do SIHRD9, onde H.7, com dicionário, já acertava 72/100. Isso motiva testar se a documentação explica parte do ganho. A amostra orientou escolhas de arquitetura e não serve para confirmar a hipótese.

## Perguntas e decisões científicas

| Pergunta | Comparação principal | O que faria mudar a conclusão |
|---|---|---|
| **RQ1** Quanto acrescentam valores, instruções e validação local ao esquema? | B contra A, C.3 contra B, D.1 contra o mesmo C.3 bruto | Se só C.3 melhorar, atribuir a diferença ao pacote de instruções. Comparar com o avaliador sensível à caixa para interpretar D.1. |
| **RQ2** Perfis e relações observáveis ajudam a escolher medidas e junções? | H.4 contra D.1 com os mesmos candidatos, F.4 contra F.3 com o mesmo planejamento | Examinar as questões com junções e perdas de linhas. Um perfil pode sugerir cardinalidade sem estabelecer a unidade de análise. |
| **RQ3** Em que medida descrições induzidas podem substituir documentação externa? | H.14 sem documentação contra H.14 sem indução. Medir também cada remoção contra H.14 completa, H.10 com e sem documentação e H.8 contra H.7 | Separar o efeito de retirar uma fonte do efeito de trocar de fonte. Se o ganho ficar restrito ao dicionário local, reportar dependência documental. |
| **RQ4** Quando a revisão corrige mais respostas do que estraga? | G.1 contra D.1, H.14 contra H.10 e H.13, e H.14 contra H.10 sem documentação | Contar mudanças, ganhos, perdas e custo tanto no total quanto nos acionamentos. O ganho contra H.13 inclui mudanças nas alternativas de revisão. |
| **RQ5** O efeito persiste ao mudar esquema, domínio ou modelo? | H.14 sem documentação contra D.1 nos seis conjuntos. Onde a documentação existe, mostrar também H.14 completa contra D.1 | Mostrar resultados por banco e sem SIHRD9. Um ganho concentrado em um banco sustenta uma conclusão local. Replicar em novos esquemas e outro modelo antes de ampliar a alegação. |

**Prioridade para o artigo** — RQ3 e RQ5 sustentam a contribuição sobre autonomia e transferência. RQ1, RQ2 e RQ4 explicam o mecanismo e os limites. Os [16 braços principais](../experiments/ablation/v2/README.md) incluem comparadores e rascunhos compartilhados. As outras 26 variações permanecem reproduzíveis para diagnóstico e suplemento. O número de variantes não constitui evidência independente.

## Que conhecimento o agente recebe?

Os níveis descrevem recursos disponíveis. Algumas variantes seguem caminhos paralelos. L3 e L4 permitem comparar duas fontes alternativas.

| Nível | Evidência ou intervenção | Exemplos |
|---|---|---|
| L0 | Pergunta, esquema, dialeto e relógio aplicável | A |
| L1 | Valores candidatos, especificação de saída e validação de literais | B, C.3, D.1 |
| L2 | Perfil, cardinalidade, ordem temporal e cobertura observada | E, F.4, H.4 |
| L3 | Descrições induzidas pelo modelo com esquema e perfil | H.8, H.10 sem documentação |
| L4 | Documentação externa autorizada | H.7, F.6 no SIHRD9 |
| L5 | Catálogo com tipos, observações, descrições e proveniência | H.10 completa quando há documentação |
| L6 | Revisão seletiva com as fontes permitidas no respectivo braço | H.14 e seus controles |

Exemplo sintético. Duas datas ordenadas sugerem início e término. A ordem sozinha não determina qual data rege um indicador mensal. Classificar a evidência como declarada, observada, induzida ou documentada. Para afirmar que uma regra de negócio foi recuperada, exigir definição independente e casos em que as interpretações levam a respostas diferentes. Uma coincidência de execução é insuficiente. Quando faltarem evidências para resolver a ambiguidade, auditar também a decisão de se abster.

## Protocolo de análise proposto

1. **Separar populações.** São 35 bancos, 6.675 perguntas, 5.267 respondíveis e 1.408 irrespondíveis. Reportar separadamente as 600 perguntas de desenvolvimento e o complemento de 6.075, que também pode ter sido visto. Mostrar MIMIC-IV, eICU, MIMIC-III e SIHRD9 individualmente. Spider e BIRD são referências de domínio geral. O SIHRD9 também difere em idioma, motor e avaliador. Evitar atribuir a uma dessas dimensões um efeito observado em um único conjunto.
2. **Fixar o desfecho.** EX inclui todas as respondíveis, inclusive falhas e abstenções indevidas. Reportar recusas corretas e tentativas nas irrespondíveis, cobertura, falhas e CM estrutural separadamente. Todos os itens irrespondíveis pertencem aos três EHR sem documentação. O efeito de retirar documentação sobre recusas é inestimável nesta população. Não preencher denominadores vazios com zero.
3. **Priorizar efeitos pareados.** Em RQ5, estimar a diferença de EX sem documentação contra D.1 por conjunto e a média com peso igual entre os quatro conjuntos de saúde. Exibir a sensibilidade sem SIHRD9. Em RQ3, estimar a diferença entre as duas fontes separadamente em cada conjunto documentado. Mostrar numeradores, denominadores, ganhos, perdas e diferenças em pontos percentuais. Distinguir reuso de uma previsão de uma geração independente.
4. **Quantificar incerteza antes de concluir.** Para o artigo, planejar intervalos de 95% com reamostragem pareada por família onde identificável e por banco nos conjuntos com vários bancos. Preservar famílias compartilhadas entre esquemas. Quando só houver um banco e faltarem grupos identificáveis, limitar a inferência ao conjunto observado. Se houver testes de superioridade, fixar previamente a família de contrastes e corrigir por Holm. Para alegar substituição, definir e justificar uma margem de não inferioridade antes de uma coleta independente. Ausência de significância não demonstra equivalência.
5. **Investigar erros e custo.** Auditar ganhos, regressões e uma amostra de acertos estáveis com critérios independentes, incluindo duplicação, granularidade, entidade, datas e literais. Separar custo de preparação por banco, custo marginal por pergunta, latência, revisões e custo com rascunhos. Identificar correções guiadas pelo gabarito apenas como diagnósticos. Registrar estabilidade por repetição e modelo.
6. **Testar transferência prospectiva.** Congelar o código, os contrastes, as fontes autorizadas e o orçamento antes de selecionar um esquema de saúde ainda não usado no desenvolvimento. Validar referências separadamente. Registrar a intervenção humana necessária para conectar o banco. Qualquer regra ou ajuste específico retira a condição do teste de autonomia. Replicar os contrastes centrais em modelo aberto com protocolo e custo próprios.

## Próximas decisões

A matriz e os controles estão implementados. A simulação local testa integração. O [piloto Luna de R1](../experiments/ablation/luna-pilot-r1/README.md) cobre apenas a versão anterior. A coleta real v2, a estimação de incerteza, a revisão independente e a transferência prospectiva continuam pendentes. Começar pelos contrastes de RQ3 e RQ5 após aprovação de escopo e custo. Preservar a rodada das 42 condições para a ablação completa. Publicar apenas derivados autorizados. O agente permanece experimental, sem validação assistencial.
