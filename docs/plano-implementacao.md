# Plano de implementação · organizar o projeto em torno da pesquisa

**Atualização de 23 de dezembro de 2026.** A reorganização segue na branch separada. A fase 1 e a consolidação integral da fase 3 aguardam a P9.1. A triagem de revisão e retirada de valores recebeu autorização específica. A fase 6 permanece em aberto. O texto abaixo registra o plano inicial. O estado corrente está em [projeto.md](projeto.md) e as mudanças em relação ao plano em [decisoes.md](decisoes.md).

**Prazo que limita tudo:** submissão ao CBMS em 20 de janeiro de 2027, artigo de seis páginas ([cronograma](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/docs/plano-cientifico-paper-2.md#5-preparar-resultados-e-decidir-o-formato)).

## 1. A linha do projeto

> **Objetivo.** Um agente que recebe um banco de saúde desconhecido, entende esquema, valores e relações sem regras escritas para aquele hospital, e responde perguntas em SQL ou se abstém.
>
> **Pergunta do Paper 2.** O que o agente consegue aprender do próprio banco, o que só a documentação resolve, e quais componentes ainda ajudam quando medidos em escala?

Todo arquivo da `main` precisa servir a um destes cinco passos. O que não servir vai para o histórico.

```text
componente  →  configuração  →  execução  →  resultado  →  decisão e artigo
(o que testo)  (liga/desliga)   (mesmas      (uma tabela   (fica, sai ou
                                 perguntas)   só)           inconclusivo)
```

## 2. Onde estamos

| Medida | Hoje | Problema |
|---|---:|---|
| Código do agente (`healthbench/`) | 62 arquivos, 8.965 linhas | A candidata H.10 usa só 20 deles, com 1.496 linhas |
| Código de pesquisa (`research/`) | cerca de 190 arquivos, 35 mil linhas | A P9.1 importa 159 módulos porque cada estudo depende do anterior |
| Estudos registrados | 46 | O resultado de um componente fica espalhado por várias pastas com data |
| Manuais e regras | `README`, `AGENTS`, painel, acompanhamento, guia, plano, GOAL | O mesmo estado é escrito à mão em sete lugares, além do artigo |
| Testes offline | 642 passam | Só com pacotes guardados em `runs/`. `pyyaml` e `duckdb` faltam nos requisitos, então um clone limpo falha |

A causa é uma só: **cada ideia virou um arquivo novo que importa o anterior** (`h10` → `h11` → … → `h19`). Um componente deveria ser uma opção que se liga e desliga.

## 3. Os componentes

Esta tabela passa a ser a referência. Ela será gerada de `ablation/components.csv`, não escrita à mão.

| Componente | Pergunta | Contraste atual | Situação | Proposta |
|---|---|---|---|---|
| Valores candidatos | RQ1 | B − A | +9 acertos e −11 recusas corretas em saúde | Decidir na remoção final (CPT.NOVAL) |
| Instruções de saída | RQ1 | C.3 − B | Maior ganho nos EHR. Perde no SIHRD9 e no BIRD | Manter. Testar se `DENSE_RANK` reflete convenção do EHRSQL |
| Grafia de literais | RQ1 | D.1 − C.3 | Ganho sem chamada extra | Manter (CPT.NOGROUND) |
| Perfil das colunas | RQ2 | H.4 − D.1 | +1,5 ponto em saúde, com duas recusas corretas perdidas | Fora da candidata. Decisão já no [diário](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/docs/plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2) |
| Cobertura de junções | RQ2 | F.4 − F.3 | Só SIHRD9, −1 ponto | Suspensa no diário, o que evita 500 gerações. F.3 acerta 276/514 contra 327 de D.1, embora vença no SIHRD9 (60 a 51) |
| Descrições induzidas | RQ3 | H.8, H.10, CPT.NI | Aguarda P9.1 | Decidir com a população integral |
| Catálogo com proveniência | RQ3 | H.10 − H.8 | Aguarda P9.1 | Decidir com a população integral |
| Revisão com citação | RQ4 | H.14 − H.10 | Zero mudanças sem dicionário | Fora da candidata. O resultado negativo fica no artigo |
| Correção após execução | RQ4 | G.1 − D.1 e `repair-v1` | G.1 é a próxima decisão do diário. `repair-v1` tem código e testes sintéticos | Fechar G.1 com o que já existe e medir `repair-v1`, que também aciona em resultado vazio ou nulo |
| Voto entre gerações | RQ4 | novo | Sem protocolo | Congelar a regra e confirmar (fase 1) |
| Seleção de esquema | — | `focus-v1` | Os EHR têm de 10 a 17 tabelas | Adiar até haver um banco largo |

**A documentação externa não é um componente.** É uma condição de acesso: com ou sem dicionário. O agente autônomo é sempre avaliado sem.

## 4. Como o repositório deve ficar

```text
healthbench/                O AGENTE
  agent.py                  uma função: prepare(banco, config) → ask(pergunta)
  config.py                 quais componentes estão ligados; nomes A, B, C.3, D.1, H.8, H.10
  components/               um arquivo por componente da tabela acima
  adapters/                 sqlite.py, duckdb.py: acesso, dialeto, relógio, permissões
evaluation/                 O AVALIADOR, que o agente nunca importa
  datasets.py, scorers.py, sihrd9.py, cm.py
ablation/                   A ABLAÇÃO
  components.csv            componente, pergunta, ligado, desligado, decisão
  run.py                    executa configuração × conjunto, com diário e orçamento
  report.py                 gera tabelas, painel e tabelas do artigo
results/                    OS RESULTADOS PÚBLICOS
  runs.csv                  uma linha por coleta: protocolo, modelo, data, custo, hashes
  outcomes/<coleta>.csv     uma linha por pergunta e configuração
  contrasts.csv             gerado: ganhos, perdas, intervalo, recusas
docs/
  projeto.md                objetivo, estado e próxima decisão, em uma página
  protocolo.md              dados, métricas, regra de decisão
  decisoes.md               o diário
  literatura.md             técnica publicada → componente → o que mudamos
  painel-agente.html        gerado
paper/generalization/       o manuscrito
tests/                      espelham as pastas acima
```

A configuração deixa de ser um arquivo e vira um dado:

```python
Config(
    values=True,
    output_rules=True,
    spelling=True,
    descriptions="induced",  # none | induced | external | both
    retrieval="catalog",  # simple | catalog
    repair=False,
    votes=1,
)  # isto é a H.10 sem documentação
```

Assim, "retirar um componente" significa mudar um campo.

**Uma tabela de resultados.** Colunas de `outcomes`: `run, dataset, position, config, answerable, status, correct, refused, calls, usd, seconds`. Sem perguntas, SQL ou valores, que continuam privados em `runs/`.

## 5. Fases

### Fase 0 · Proteger antes de mexer

A P9.1 ainda está pontuando e carrega arquivos desta pasta. Mover código agora pode invalidar o relatório final dela. Em 22 de dezembro, às 23h15, havia 20.762 de 50.593 pontuações, em um trecho lento do eICU. Não há previsão confiável de término.

**Se ela demorar:** preparar a fase 2 em outra pasta de trabalho do Git (`git worktree`), a partir da tag, sem tocar nesta. O merge espera a P9.1.

1. Esperar a P9.1 gravar `summary.json`. Não editar os arquivos que ela confere.
2. Concluir e publicar o trabalho aberto da outra sessão: painel, `healthbench_lab/` e `priority9_review.py`. A partir daí, uma sessão por vez altera a `main`.
3. Copiar os diários insubstituíveis de `runs/` para um local privado. Eles estão fora do Git e são a única cópia das gerações pagas.
4. Acrescentar `pyyaml` e `duckdb` aos requisitos e rodar a suíte em um ambiente novo.
5. Criar a tag `paper2-pre-reorganizacao` e enviá-la ao GitHub.

**Pronto quando:** a suíte passa em um clone limpo da tag e a cópia dos diários abre com os mesmos totais.

### Fase 1 · Fechar a evidência que já foi paga

1. **Congelar a regra de voto antes de abrir os resultados.** Registrar:
   - gerações usadas, na ordem de prioridade: H.10, D.1, H.8, H.7 e H.14 sem indução nos três EHR; H.10 sem documentação, D.1 e H.8 nos demais;
   - igualdade de resultados própria do agente, sem usar o avaliador;
   - erros não votam, recusa vale um voto, empate segue a prioridade;
   - confirmação em MIMIC-III, SIHRD9 e Spider.

   **Ressalva a declarar no artigo:** acertos parciais de BIRD, MIMIC-IV e eICU foram consultados em 22 de dezembro, antes desta regra. Esses três são exploratórios. A consulta usou a normalização dos avaliadores, que a regra final não pode usar.
2. Validar a P9.1 e publicar os contrastes de RQ3 e RQ5 na população integral.
3. Decidir cada componente pela regra da seção 6. A escolha de H.10 volta a ficar em aberto até aqui.

**Pronto quando:** cada linha da seção 3 tem decisão ou uma única medição pendente. **Custo de API:** zero.

### Fase 2 · Reorganizar o agente sem mudar o comportamento

Ordem dos commits, cada um com a suíte verde:

1. `evaluation/` e `adapters/`, separando o que o agente pode importar.
2. `config.py` e `components/`, com os nomes antigos como configurações prontas.
3. `agent.py`, substituindo os vários `ask`.
4. `ablation/run.py`, a partir do executor e do diário da P9.1.

| De | Para |
|---|---|
| `linking/linker.py`, `profiler.py`, `context.py` | `components/values.py` |
| `output.py`, `projection.py`, `ranking.py`, `combined.py` | `components/output_rules.py` |
| `grounding.py` | `components/spelling.py` |
| `linking/induction.py`, `documentation.py`, `dictionaries.py` | `components/descriptions.py` |
| `linking/semantic_catalog.py`, `discovery.py`, `h10.py` | `components/catalog.py` |
| `healthbench_lab/` (`repair`, `confidence`) | `components/repair.py`, `components/vote.py` |
| `research/sihrd9*.py`, `transfer.py`, `sample_sets.py` | `evaluation/` e `adapters/duckdb.py` |
| `research/ablation_runner/`, `parallel_r1.py`, `priority9.py`, `paper2.py` | `ablation/run.py` |

**O teste que garante a troca.** O diário da P9.1 guarda o resumo criptográfico de cada pedido enviado. O código novo precisa montar pedidos idênticos. Já verifiquei que isso funciona: 1.163 de 1.163 pedidos da C.3 no MIMIC-IV foram recalculados sem divergência e sem chamar o modelo.

**Pronto quando:** todos os pedidos de geração das configurações mantidas batem com o diário, a validação de grafia reproduz os SQLs finais, e um teste impede o agente de importar `evaluation/`.

### Fase 3 · Juntar os resultados

1. Converter para `results/` a amostra de 600, a P9.1 e os controles A e B do SIHRD9.
2. Gerar `contrasts.csv`, o painel e as tabelas do artigo a partir dali.
3. Conferir que os números gerados são iguais aos publicados hoje em `matrix.csv`, `catalog.csv` e `rq1.csv`.

**Pronto quando:** apagar e regerar painel e tabelas não produz diferença.

### Fase 4 · Limpar

Nada se perde: tudo continua na tag, com link permanente. Para reproduzir um estudo antigo, abre-se a tag em outra pasta.

| Conteúdo | Destino |
|---|---|
| `h9`, `h11` a `h19`, E, F e módulos que só eles usam | Sai da `main` |
| `research/h*.py`, Qwen, Hugging Face, pilotos e auditorias encerradas | Sai da `main` |
| Estudos de 19 e 20 de dezembro, `docs/resultado-*`, `docs/diagnostico-*`, `paper/history/`, `paper/main.tex` | Sai da `main`. O Paper 1 já tem a tag `cbms-2027-famous-final` |
| Estudos H.1 a H.21 | Os desfechos entram em `results/`. Os relatórios ficam na tag |
| `acompanhamento-agente.md`, `guia-experimentos-cbms.md`, `plano-cientifico-paper-2.md` | Viram `projeto.md`, `protocolo.md` e `decisoes.md` |
| `AGENTS.md` | Reduzir a uma página de regras, sem estado nem resultados |
| Solaris: guias do Paper 1 e `Acervo/` | Mover para uma pasta `Arquivo - Paper 1/` |
| `runs/` (5,9 GB) | Apenas inventariar. Apagar só com sua aprovação, item por item |

**Pronto quando:** não há link quebrado, os verificadores antigos passam na tag, e alguém novo entende o projeto lendo `README.md` e `projeto.md`.

### Fase 5 · Completar a ablação

Primeiro na amostra de 600, como triagem. O que passar vai à população integral.

| Medição | Responde | Chamadas | Custo estimado |
|---|---|---:|---:|
| Correção após execução | O sinal de erro ou vazio ajuda? | até 600 | até US$ 0,30 |
| Sem valores (CPT.NOVAL) | Os candidatos compensam as recusas perdidas? | 600 | US$ 0,30 |
| Sem nenhuma descrição (CPT.NONE) | Documentação e indução se somam? | 300 | US$ 0,15 |
| Sem indução (CPT.NI) | Quanto vem da indução? | 0, se os rascunhos salvos forem recuperáveis | — |
| Sem grafia (CPT.NOGROUND) | Quanto vem do ajuste local? | 0 | — |

Custos calculados pelo gasto médio por chamada da P9.1, que somou US$ 15,04. Cada coleta ainda precisa da sua autorização.

Depois: montar a configuração final, retirar um componente por vez, comparar com D.1 e **congelar**.

### Fase 6 · Testar o objetivo de verdade

Os seis conjuntos já orientaram o desenvolvimento. Nenhum deles prova generalização.

1. Escolher um banco de saúde que o projeto nunca usou.
2. Outra pessoa escreve perguntas e respostas de referência, incluindo perguntas sem resposta.
3. Rodar uma vez a configuração congelada e D.1. Medir acertos, recusas, tempo até a primeira resposta e intervenção humana.

**Se não couber no prazo:** o artigo declara a transferência como questão aberta e retira qualquer alegação de generalização confirmada.

### Fase 7 · Atualizar o artigo

O texto não muda agora, porque nenhum resultado novo foi publicado. Depois da fase 1:

| Parte | Mudança |
|---|---|
| Resumo e introdução | Responder à pergunta da seção 1 |
| Tabelas principais | Trocar a amostra de 600 pela população integral. A amostra vira triagem |
| Escolha da candidata | Reescrever. Hoje afirma ganho da H.10 e perda de seis acertos no BIRD com base em 100 perguntas |
| H.20 e H.21 | Reduzir a um parágrafo de resultados negativos |
| Ablação | Uma tabela: componente, efeito em saúde, intervalo, recusas, custo, decisão |
| Voto | Separar conjuntos exploratórios e de confirmação |
| Protocolo futuro | Remover o que já foi executado |
| Limitações | Ruído entre gerações, reuso dos conjuntos, instruções ajustadas ao EHRSQL |

O título também precisa de decisão: `AGENTS.md` e a pasta do Solaris usam *Towards Self-Adapting…*, e o manuscrito usa *How Much Can Text-to-SQL Agents Infer…*. Recomendo o segundo, que descreve o que medimos.

## 6. Regra de decisão

A amostra de 100 por conjunto não separa efeitos pequenos: duas gerações da C.3 no BIRD deram 45 e 53 acertos ([RQ1](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/ablation/components/rq1.md)). Por isso:

1. **Triagem** nas 600 perguntas serve para descartar o que claramente piora.
2. **Decisão** usa a população integral, com intervalo de 95% agrupado por família de perguntas.
3. **Fica** se o intervalo do ganho médio em saúde ficar acima de zero e as recusas corretas não caírem mais de 1 ponto.
4. **Sai** se o intervalo incluir zero. Em dúvida, vence a versão mais simples.
5. Toda decisão registra ganhos, perdas, recusas, custo e limite em uma entrada curta de `decisoes.md`.

O limite de 1 ponto é uma proposta e deve ser confirmado antes de abrir a P9.1.

## 7. Rotina daqui em diante

| Quando | O que atualizar |
|---|---|
| Mudou código | Testes |
| Terminou uma medição | `results/`, e o painel é regerado |
| Tomou uma decisão | `decisoes.md` e a linha em `components.csv` |
| Mudou uma conclusão | O artigo |

Isso substitui a exigência atual de revisar painel, guia, plano, README e manuscrito em toda mudança.

## 8. Calendário

| Janela | Fases | Entrega |
|---|---|---|
| 23 a 28 de dezembro | 0 a 2 | P9.1 fechada, regra de voto congelada, agente reorganizado |
| 29 de dezembro a 4 de janeiro | 3 a 5 | Resultados unificados, limpeza, ablação completa, configuração congelada |
| 5 a 11 de janeiro | 6 | Teste no banco inédito, se disponível |
| 12 a 20 de janeiro | 7 | Artigo revisado e submetido |

**Corte de segurança:** se o teste de pedidos idênticos não passar até 28 de dezembro, a reorganização do código fica para depois de 20 de janeiro. A limpeza dos documentos e o artigo seguem.

## 9. Decisões do autor

1. **Histórico só na tag?** Recomendo que sim. A alternativa é uma pasta `archive/`, que mantém a confusão na busca.
2. **Aprovar a rotina da seção 7**, que muda o `AGENTS.md`.
3. **Incluir `repair-v1` e o voto no Paper 2?** Hoje o escopo fechado os deixa na trilha exploratória. Recomendo incluir só o que passar pela regra da seção 6.
4. **Título do artigo.**
5. **Banco inédito e quem escreve as referências.** É o item com maior prazo externo.
