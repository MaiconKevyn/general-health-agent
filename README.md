# General Health Agent

**Quanto um agente de Text-to-SQL consegue descobrir ao se conectar a um banco de saúde desconhecido?** O objetivo é responder em diferentes instituições sem escrever regras específicas para cada hospital. O agente recebe uma pergunta e acesso autorizado de leitura. Inspeciona o esquema, recupera evidências, gera e valida SQL e devolve a consulta e as linhas ou se abstém. O uso é experimental, sem validação assistencial.

[Início rápido](#início-rápido) · [Manuscrito principal em inglês](paper/generalization/main.tex) · [Plano experimental CBMS 2027](docs/plano-cientifico-paper-2.md) · [Guia de pesquisa](docs/guia-experimentos-cbms.md) · [Instruções do projeto](AGENTS.md)

## Autonomia e transferência entre bancos

Em um exemplo sintético, o banco mostra que a data de entrada precede a de alta. Essa ordem ajuda a interpretar os campos. Para contar internações de um mês, ainda precisamos saber qual evento a instituição usa no indicador. O agente deve distinguir o que observou, o que inferiu e o que uma fonte autorizada definiu. Se a pergunta e as evidências não resolvem a escolha, avaliaremos se ele se abstém.

O [artigo principal](paper/generalization/README.md) investiga duas decisões. Que evidência ajuda a escolher o campo no rascunho? Quando há respaldo para substituí-lo? A [revisão da literatura](docs/revisao-literatura-paper-2.md) situa essas perguntas frente a trabalhos que já exploram esquemas clínicos e verificam correções de SQL. A [ablação v2](experiments/ablation/v2/README.md) mantém as cinco perguntas de pesquisa. **RQ3 e RQ5 orientam a avaliação de autonomia e transferência.**

| Pergunta | Comparação e interpretação |
|---|---|
| RQ1 · Quanto ajudam valores, instruções e validação de literais? | De A a B e C.3. D.1 valida a grafia na mesma geração de C.3. |
| RQ2 · Perfis e relações ajudam a escolher campos e junções? | H.4 contra D.1 e F.4 contra F.3. Medir também perdas por duplicação e granularidade. |
| **RQ3 · O que a indução consegue recuperar sem documentação externa?** | Comparar H.14 sem documentação com H.14 sem indução onde as duas fontes existem. Medir cada remoção contra a versão completa. |
| RQ4 · Quando a revisão seletiva compensa? | Contrastar G.1 com D.1, H.14 com H.10 e H.13. Separar correções, regressões e custo. |
| **RQ5 · O ganho sem documentação se mantém entre esquemas?** | Comparar com D.1 por conjunto. Nos três EHR, H.14 já opera sem dicionário externo. Reservar um novo esquema para confirmação. |

### O que sabemos e o que falta medir

Na [amostra de desenvolvimento com Luna](experiments/2026-12-21-h14/contrasts.csv), H.14 ganhou 49 acertos e perdeu 23 frente a D.1. Dos 26 acertos líquidos, 20 vieram do SIHRD9. Nos três EHR, H.10 e H.14 acertaram 148 das 214 respondíveis, frente a 142 de D.1. A concentração do ganho motivou os controles de fonte. As 600 perguntas influenciaram a arquitetura.

A [rodada dos três controles com Luna](experiments/ablation/v2/luna-sample/README.md) mostra que **a documentação externa explica parte importante do desempenho observado no SIHRD9**. Das 100 perguntas, H.14 acertou 71 com ambas as fontes, 54 sem documentação e 73 sem indução. Dez dos 17 acertos líquidos de diferença já apareciam entre os rascunhos (64 e 54). A revisão somou sete com o dicionário e zero sem ele. H.7, que adiciona o dicionário a D.1, acertou 72. A P9.1 mantém a mesma regra de autorização das trocas em todas as condições de H.14.

| Condição | Acertos nas 514 respondíveis | EX | Recusas corretas em 86 | Ganhos / perdas frente a D.1 |
|---|---:|---:|---:|---:|
| D.1 | 327 | 63,62% | 67 | — |
| H.10 | 346 | 67,32% | 68 | 42 / 23 |
| H.14 | 353 | 68,68% | 68 | 49 / 23 |
| H.10 sem documentação | 331 | 64,40% | 68 | 30 / 26 |
| H.14 sem documentação | 331 | 64,40% | 68 | 30 / 26 |
| H.14 sem indução | 345 | 67,12% | 68 | 40 / 22 |

Sem documentação, H.14 superou D.1 em média por **2,93 pontos percentuais** nos quatro conjuntos de saúde, com peso igual por conjunto. Os três EHR já não tinham definições externas. Para esses bancos, H.10 e H.14 sem documentação reutilizam as respostas históricas. A amostra permite comparar fontes em bancos conhecidos. Testar transferência prospectiva requer um banco inédito.

A [H.20](experiments/ablation/h20/README.md) testou filtros concorrentes com 196 consultas locais sem documentação. As 40 revisões extras com Luna mantiveram as 600 saídas da H.14 sem documentação. Em saúde foram **202/314 acertos**, contra 219/314 da H.14 completa. Só 13 dos 112 erros em saúde chegaram à revisão. A variante fica fora da v2 congelada. O [diário de decisões do Paper 2](docs/plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2) registra a evidência e o próximo diagnóstico.

A [auditoria das 250 trocas](experiments/ablation/h20-audit/README.md) encontrou alternativas que acertariam apenas nove dos 183 erros, todas no SIHRD9. As saídas anteriores de D.1 ou H.8 cobriam 31 erros, incluindo 15 nos três EHR. Em 43 acertos, pelo menos uma dessas duas saídas errava.

A [H.21](experiments/ablation/h21/README.md) comparou os SQLs completos da H.14 sem documentação e de D.1. Nas 600 perguntas, Luna revisou 89 divergências e escolheu D.1 em 24. Frente à base sem documentação, a seleção passou de 331 para 335 acertos em 514 respondíveis. Em saúde passou de 202 para 203 em 314, com cinco ganhos, quatro perdas e as mesmas 68 recusas corretas em 86. O ganho líquido em BIRD foi de quatro e a perda em MIMIC-III foi de dois. A [decisão de pesquisa](docs/plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2) mantém essa extensão fora da matriz congelada.

A população da coleta prioritária tem **35 bancos e 6.675 perguntas** em SQLite e DuckDB. MIMIC-IV, eICU, MIMIC-III e SIHRD9 compõem o recorte de saúde. Spider e BIRD são controles de domínio geral. Os seis conjuntos já foram usados durante o desenvolvimento. O complemento de 6.075 perguntas não constitui teste cego.

A [matriz v2](experiments/ablation/v2/matrix.csv) preserva 39 definições e acrescenta três controles. São 16 condições nos [contrastes centrais](experiments/ablation/v2/contrasts.csv) e 26 exploratórias. A [coleta integral das nove condições prioritárias](experiments/ablation/v2/luna-full/README.md) começou em 22 de dezembro com catálogos e gerações novos. Após duas interrupções da API, a coleta foi retomada no mesmo diário com [limites de reenvio e custo](experiments/ablation/v2/luna-full/README.md#segunda-retomada). Os resultados integrais ainda estão pendentes, assim como a revisão independente e a transferência para um esquema inédito.

### Consultar o plano sem executar experimentos

Com o [ambiente do executor](experiments/ablation/runner-r1.md#preparação-e-simulação), os comandos abaixo leem a matriz e as dependências sem API, bancos ou geração. A primeira seleção combina as nove condições de RQ3 e RQ5 e prevê 50.593 saídas por modelo e repetição. O número de chamadas depende de rascunhos compartilhados e revisões.

```bash
python -m research.paper2 plan --variants c3 d1 h7 h8 h10 h10_nodoc h14 h14_nodoc h14_noind
python -m research.paper2 plan --group core
python -m research.paper2 plan
```

Antes de qualquer coleta, conferir o [escopo e os critérios de decisão](docs/plano-cientifico-paper-2.md#plano-de-experimentos-para-o-cbms-2027). O piloto financeiro de R1 cobre a matriz anterior. A autorização desta rodada cobre uma repetição das nove condições com Luna até US$ 21.

## Resultados e histórico

- [Controles de fonte com Luna](experiments/ablation/v2/luna-sample/README.md) · [Métricas](experiments/ablation/v2/luna-sample/metrics.csv) · [Ganhos e regressões](experiments/ablation/v2/luna-sample/contrasts.csv)
- [Protocolo v2 e executor](experiments/ablation/v2/README.md) · [Matriz completa](experiments/ablation/v2/matrix.csv) · [População auditada](experiments/ablation/v1/population.json)
- [Guia de reprodução das versões anteriores](docs/reproducao-historica.md) · [Índice de estudos históricos](experiments/README.md) · [Primeiro artigo sobre auditoria de EX](paper/README.md)

## Início rápido

### Conferir os resultados sem API ou bancos

Com Python 3.12 ou superior, na raiz do projeto, reconstrua os resultados dos controles de fonte e verifique os pares históricos. Os comandos usam os derivados públicos. A [reprodução histórica](docs/reproducao-historica.md#conferir-os-resultados-sem-api-ou-bancos) contém os verificadores anteriores.

```bash
python3 -S -m research.source_control_tables
python3 -S -m research.h14_tables
```

### Testar o agente sem consumir créditos

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-d1.txt
python -m pytest -q -m "not integration"
```

Para ver como D.1 valida uma resposta com SQLite sintético e um cliente simulado, execute `python -m pytest -q tests/test_d1.py::test_same_call_with_local_value_validation`. Para os testes de integração, prepare os bancos com `python -m healthbench.prepare` e rode `python -m pytest -q -rs`. A [transferência externa](experiments/2026-12-19-transfer/README.md) usa bancos adicionais.

### Fazer uma pergunta com o modelo

Depois de preparar os bancos, configure `OPENAI_API_KEY` no ambiente ou em um arquivo local `.env` conforme [.env.example](.env.example). Este comando é pago e envia ao provedor a pergunta, o esquema e possíveis valores candidatos. Use somente material autorizado.

```bash
python -m healthbench.d1 ask \
  data/raw/spider_data/database/concert_singer/concert_singer.sqlite \
  "Quantos cantores são da França?" --model gpt-6-luna
```

Examine o SQL gerado (`raw_sql`), as verificações locais (`grounding`), a consulta final (`sql`), o estado (`status`) e as linhas (`rows`). Para usar outro banco, troque o caminho e a pergunta. Para avaliar em lote, veja o [exemplo com nove perguntas](AGENTS.md#testar-o-fluxo-c3-e-d1-em-nove-perguntas) e o [protocolo completo](experiments/2026-12-19-d1/README.md).

### Fazer uma pergunta localmente com o Ollama

O [cliente local](healthbench/ollama.py) usa o Ollama em `127.0.0.1:11434`. Dispensa chave e mantém os geradores do agente. Com o Ollama iniciado e o ambiente de D.1 ativo, baixe o modelo uma vez. O exemplo usa um SQLite preparado pelo projeto.

```bash
ollama pull qwen2.5-coder:14b-instruct-q4_K_M
python -m healthbench.ollama data/raw/spider_data/database/concert_singer/concert_singer.sqlite \
  "Quantos cantores são da França?" --variant d1
```

A variante padrão é D.1. Para comparar, use `--variant a` ou `--variant c3`. O modelo padrão é Qwen2.5-Coder 14B Instruct. A opção `--model` aceita outro modelo local com saída estruturada. O [piloto SIHRD9 com Ollama](experiments/2026-12-20-qwen14/README.md) tem um adaptador separado para DuckDB. Para conferir os totais sem banco ou modelo, execute `python3 -m research.qwen_tables`.

### Contribuir

Siga o [AGENTS.md](AGENTS.md). A cada mudança, execute os testes pertinentes, revise a documentação e mantenha o [artigo no Solaris e no repositório](paper/generalization/README.md) sincronizado. Faça commit e push para `main` por padrão e confira o SHA remoto. O repositório público contém código, protocolos e resultados derivados. Bancos, credenciais, previsões, planos de consulta e relatórios detalhados ficam exclusivamente no ambiente local.

<a id="protocolo"></a>
<a id="correspondência-de-componentes-sql-cm"></a>
<a id="reproduzir-o-baseline-a"></a>
<a id="reproduzir-o-baseline-b"></a>
<a id="reproduzir-o-baseline-b1"></a>
<a id="reproduzir-o-baseline-b2"></a>
<a id="reproduzir-o-baseline-c1"></a>
<a id="reproduzir-o-baseline-c2"></a>
<a id="reproduzir-o-baseline-c3"></a>
<a id="reproduzir-o-baseline-d1"></a>
<a id="estudo-para-o-cbms"></a>
<a id="variantes"></a>
<a id="sihrd9-em-português"></a>

### Reprodução de estudos anteriores

Os comandos de [A a D.1](docs/reproducao-historica.md#reproduzir-o-baseline-a), as [variantes por componente](docs/reproducao-historica.md#variantes), o [avaliador CM](docs/reproducao-historica.md#correspondência-de-componentes-sql-cm) e o [protocolo original](docs/reproducao-historica.md#protocolo) permanecem disponíveis no guia histórico.
