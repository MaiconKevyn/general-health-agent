# Trilha exploratória do agente

O [Paper 2](../experiments/ablation/components/README.md) tem um protocolo fechado. Aqui investigamos três hipóteses fora da matriz. A base é o [rascunho H.10 sem documentação](../healthbench/h10.py) com validação de literais, em uma fotografia SQLite integralmente autorizada. Os executores congelados verificam inclusive a lista de módulos de `healthbench/`. Mantemos o pacote experimental separado.

## Como verificar sem API

Com o ambiente do [projeto](../AGENTS.md#ambiente-e-testes), execute na raiz.

~~~sh
python -m pytest -q tests/test_agent_lab.py tests/test_priority9_review.py
~~~

Os testes usam clientes simulados e executam SQL de verdade em SQLite sintético. Eles verificam contratos e limites. Nenhum dos três mecanismos tem desempenho medido em bases reais. Nenhum está ativado por padrão.

## Contratos e comparadores

- **focus-v1 · seleção de esquema.** [CHESS](https://arxiv.org/abs/2405.16755) separa recuperação, seleção, geração e testes. A [seleção local](focus.py) usa termos da pergunta, campos recuperados e valores candidatos. Preserva chaves compostas e tabelas intermediárias por caminhos mínimos de chaves estrangeiras declaradas. Sem sinal, com tabelas desconexas, views ou sem redução de bytes, usa o esquema original. A representação compacta também muda o formato do contexto. Comparar com H.10 e com o esquema completo no mesmo formato para separar os efeitos. Uma coluna relevante ainda pode ser omitida. Um caminho curto pode representar outra relação. Testes em linguagem natural de CHESS ficam fora da implementação.
- **repair-v1 · revisão após execução.** [ReFoRCE](https://arxiv.org/abs/2502.00675) explora colunas e refina consultas iterativamente. Aqui apenas erro SQL, conjunto vazio ou todas as células nulas admitem uma segunda chamada. O pedido acrescenta o SQL anterior e uma categoria, sem mensagens brutas do motor, linhas ou gabarito. O modelo pode manter, corrigir ou recusar. Zero é uma resposta válida. Preservar abstenções iniciais e bloqueios de acesso ou recursos. Comparar com o próprio rascunho e com G.1, que só verifica compilação. Examinar falsos alarmes, trocas de filtro e perda de respostas vazias corretas.
- **confidence-v1 · risco de responder.** [SQLConsensus](https://arxiv.org/abs/2612.05176) combina execução e estrutura. Nosso [sinal conservador](confidence.py) conta, entre duas novas gerações, quantas reproduzem as linhas ordenadas da primeira e quantas dessas também reproduzem seu SQL normalizado. Não escolhe outra consulta. A ordem pode reduzir a concordância. Respostas idênticas podem estar erradas. [PLUQ](https://aclanthology.org/2024.clinicalnlp-1.61/) serve de referência para confiabilidade e recusa. Não treinamos com pseudorrótulos.

## Uso autorizado

A interface Python abaixo ilustra o contrato. Um cliente real pode cobrar e receber pergunta, esquema, perfis, descrições, relógio, valores candidatos e, para revisão, SQL e sinal. Antes de uma coleta, obter autorização de dados, modelo, orçamento e escopo, congelar o código e registrar a intervenção humana. Não apontar para dados identificáveis ou para um arquivo com tabelas fora do escopo. O adaptador é SQLite. A adaptação DuckDB continua fora destes protótipos.

~~~python
from healthbench_lab import prepare

ask = prepare(client, model, sqlite_snapshot, private_cache, variant="focus-v1")
result = ask(question, reference_time=clock)
~~~

O resultado distingue execução, falha e abstenção, mostra as fontes recuperadas, o tamanho do esquema, os sinais locais e o consumo das chamadas por pergunta. O catálogo é privado e isolado por condição e fotografia. A indução inicial custa uma chamada por bloco de até 40 campos em cache frio. Registrar o uso de preparação pelo cliente. Por pergunta, prever uma geração para seleção, uma ou duas para revisão e até três para confiança. As gerações para estimar concordância pertencem a uma intervenção própria, fora da passagem única do artigo.

Para calibrar, separar famílias de calibração e avaliação antes de gerar. Registrar os rascunhos na camada privada do avaliador com `ask(question, audit=True)`. O avaliador fornece a `research.lab_reliability.fit` registros de família, sinal inicial, par de contagens de concordância e acerto do primeiro SQL. O ajuste rejeita famílias reservadas. Congelar a tabela e o limiar antes de testar e passar somente o objeto `calibration` a `prepare`. Para cada grupo, usar a proporção observada de acertos e exigir que o limite inferior de Wilson a 95% alcance o limiar escolhido. É uma heurística sensível à dependência entre itens. Sem tabela, sem suporte, com vazio ou só NULL, a política se abstém. A regra ainda não foi calibrada em dados reais.

Para comparar, manter primeiro SQL, modelo, custos e avaliador rastreáveis. Reportar EX, recusas, tentativas indevidas, falhas, cobertura, custo, latência e RS(10) nos EHR. Comparar a regra com responder ao rascunho, abster-se sempre e usar só concordância de execução sob o mesmo orçamento. O [avaliador](../research/lab_reliability.py) distingue acerto SQL, recusa correta, resposta errada, tentativa em irrespondível e recusa indevida. A utilidade atribui +1, +1, −10, −10 e 0, respectivamente. Concordância com a referência não estabelece validade clínica.
