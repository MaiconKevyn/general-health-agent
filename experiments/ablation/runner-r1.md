# Executor de ablação R1

[Catálogo](README.md) · [Protocolo v1](v1/protocol.md) · [Código](../../research/ablation_runner/) · [Testes](../../tests/test_ablation_runner.py)

R1 aplica as 39 definições a seis partições. Usa os geradores existentes e mantém os scripts históricos congelados. O padrão é **simulação local** com respostas sintéticas. Os prompts e as consultas percorrem os adaptadores reais. Os escores de uma simulação servem apenas para verificar a infraestrutura.

## Cobertura e comparabilidade

A população completa tem 6.675 perguntas. Das 234 combinações, 229 têm rota de geração com os recursos autorizados. As cinco combinações de F.6 em SQLite aparecem como indisponíveis no relatório. Sem um dicionário equivalente ao do SIHRD9, preencher essas linhas com F.3 ou com descrições induzidas mudaria a intervenção. Restam 254.050 previsões aplicáveis entre as 260.325 posições. A quantidade de chamadas depende das revisões e dos catálogos.

- Cada pergunta recebe uma ordem de braços aleatória com precedência das dependências. A semente é 20261221 mais a repetição. Em uma mesma repetição, D.1 e G.1 usam o C.3 bruto. H.3 lê o H.2 bruto. H.11–H.14 partem do H.10 bruto em paralelo. H.15, H.18 e H.19 recebem a saída final validada de H.14. H.16 e H.17 geram rascunhos próprios e compartilham o perfil de cardinalidade e o mecanismo de revisão. H.15 histórico recebeu o SQL anterior à validação local. R1 segue a definição v1.
- Os controles científicos estão na [matriz](v1/matrix.csv). Pedir uma variante inclui suas dependências de geração. Para obter uma comparação pareada, selecione também o controle se ele não for uma dependência. O relatório identifica as quatro repetições de controle previstas no catálogo. Elas têm gerações independentes.
- A–C.3 preservam o SQL bruto. O adaptador DuckDB troca o dialeto na mensagem de sistema. G.1 limita a revisão a um erro elegível de compilação. A validação de grafia ocorre localmente. Os metadados do BIRD excluem dicas por pergunta. O espelho SQLite do SIHRD9 contém apenas tabelas de vocabulário autorizadas.
- E.1–E.5 preservam os candidatos de D.1. Em SQLite, E.3 e E.5 buscam aproximações nos domínios categóricos limitados pelo mesmo perfil de D.1. F.1 e F.2 partem de E.1. F.3–F.5 e H.1–H.3 mantêm o perfil histórico sem candidatos textuais em SQLite. O contraste de F.3 com E.1 nesse motor também altera os candidatos. No SIHRD9, H.1–H.3 recebem a documentação de F.6. H.7 usa as fontes externas do protocolo, H.8 e o catálogo de H.10 compartilham a indução por banco.
- Mantenha os resultados de R1 separados dos pilotos originais e registre o commit de coleta. Uma nova repetição requer outro diretório e outro `--rep`. Os estratos de desenvolvimento e complemento da rodada integral são descritivos. Os conjuntos já foram usados durante o desenvolvimento.

## Preparação e simulação

Na raiz, use o ambiente de [instalação do projeto](../../AGENTS.md) com `requirements-d1.txt`. Para SIHRD9 instale também DuckDB 1.5.5 e PyYAML 6.0.3. Prepare os dados autorizados, o [CM-DAVINT](../../healthbench/cm.py) e a [auditoria das seis partições](README.md#verificação). O exemplo continua no mesmo shell da auditoria, com `folder`, `db` e `src` definidos. A auditoria deve ser repetida quando houver alteração nas fontes.

```bash
umask 077
source .venv/bin/activate
python -m research.ablation_runner plan
inventory="$folder/population/inventory.json"
inputs=(--inventory "$inventory" --source "$src" --db "$db")
python -m research.ablation_runner check "${inputs[@]}" --scope full
out=$(mktemp -d "$PWD/runs/r1-simulation.XXXXXXXX")
python -m research.ablation_runner generate "${inputs[@]}" --scope per-db --out "$out"
python -m research.ablation_runner status --out "$out"
python -m research.ablation_runner score "${inputs[@]}" --out "$out"
python -m research.ablation_runner report --out "$out"
```

`plan` calcula a cobertura integral sem os bancos. `check` valida os arquivos, o código, os bancos, o alinhamento e o ambiente. `generate` repete a verificação antes de abrir o cliente. `score` exige a geração completa e reconstrói a seleção gravada. `status` pode acompanhar um escritor ativo. `report` reconstrói o resumo da pontuação concluída sem consultar o provedor.

| Opção | Seleção |
|---|---|
| `--scope smoke` | Primeira pergunta por conjunto, padrão |
| `--scope per-db` | Primeira pergunta de cada banco |
| `--scope development` | 100 posições históricas de cada conjunto, na ordem da população antes do embaralhamento |
| `--scope other` | Complemento das amostras |
| `--scope full` | Partições completas |
| `--datasets spider bird ehrsql eicu mimic_iii sihrd9` | Todos por padrão, admite subconjuntos |
| `--variants d1 h10 h13 h14 h19` | Exemplo de subconjunto, inclui C.3 por dependência |
| `--rep 1` | Primeira repetição |

## Retomada e ampliação

Retome com o mesmo comando, a mesma pasta e a mesma seleção. Um único processo escreve por lote. O diário SQLite usa WAL, confirmação por evento e hashes de integridade. Guarda a intenção antes do envio e a resposta antes de decodificar o próximo estágio. A perda da conexão após o envio pode deixar uma tentativa sem confirmação. Confira `uncertain` e o histórico do provedor. Só use `--retry-uncertain` se aceitar uma possível cobrança repetida. O SDK está configurado sem retentativas automáticas.

Para ampliar um piloto R1 concluído, use outra pasta e indique a origem. O exemplo continua em simulação. Repetir o comando de ampliação exige manter a origem disponível.

```bash
expanded=$(mktemp -d "$PWD/runs/r1-expanded.XXXXXXXX")
python -m research.ablation_runner generate "${inputs[@]}" --scope development \
  --variants d1 h10 h13 h14 h19 --reuse-from "$out" --out "$expanded"
python -m research.ablation_runner score "${inputs[@]}" --out "$expanded"
```

O executor abre a origem em leitura, confere seu selo e exige o mesmo modelo, repetição, ambiente, versão, auditoria e alinhamento nos conjuntos comuns. Cada resposta importada exige a mesma pergunta, braço, estágio e hash do pedido serializado, incluindo esquema, evidências e rascunho enviados. Se um pedido existente divergir, a execução para. As etapas locais são reconstruídas. Os escores são calculados no destino. O mecanismo não importa as antigas pastas de pilotos, que seguem outros protocolos.

## Arquivos e custos

- `journal.sqlite` registra a configuração, solicitações por hash, respostas, sondagens, previsões brutas e finais, origem e escores por pergunta. As chaves individuais têm conjunto, posição original iniciada em zero e variante. O índice da chamada identifica o estágio. O contexto de cada previsão inclui a versão, o banco, a pergunta, o relógio e o resultado de origem quando aplicável.
- `catalogs/`, `graphs/` e `vocabulary.sqlite` são artefatos privados. Mantenha toda a pasta em `runs/`. Preserve o diário completo e os arquivos auxiliares do SQLite durante a coleta. Para copiar, espere o encerramento do escritor.
- `summary.json` registra EX, CM, recusas corretas, tentativas, estados, ganhos e perdas pareados e, no lote integral, os dois estratos. No SIHRD9, EX inclui os modos aceitos com séries. A contagem estrita está em `statuses.exato`. Custos incrementais e acumulados com os pais são separados. Conte a preparação por banco uma única vez. Não some custos acumulados entre braços. `unpriced` identifica respostas sem estimativa. Respostas importadas aparecem em `reused` e não geram custo novo.
- A coleta real exige `generate` com `--model gpt-6-luna`, chave local, autorização de dados e orçamento e um `--max-calls` positivo. Esse teto conta tentativas acumuladas, inclusive indução e envios incertos. Não limita dólares. Ao atingir o teto o lote fica incompleto. Um novo teto explícito pode retomar o mesmo lote e é registrado no diário. Uma geração real pode enviar perguntas, esquema, relógio, candidatos, evidências e SQL ao provedor. Filtragem não garante anonimização. Os resultados clínicos permanecem locais.

O executor é sequencial na geração. O teste offline não mede qualidade, latência de rede, custo real nem disponibilidade do modelo remoto.

## Verificação de R1 antes do Luna

Testes locais com o inventário v1, bancos autorizados e cliente simulado. Cada linha tem um `summary.json` e um `journal.sqlite` no diretório indicado sob `runs/ablation-v1/`. Os arquivos permanecem na máquina de teste.

| Escopo | Previsões pontuadas | Novas chamadas simuladas | Diretório |
|---|---:|---:|---|
| Todas as variantes aplicáveis, um caso por banco | 1.331 | 1.112 | `verified-r1/` |
| Repetição do comando anterior na mesma pasta | 1.331 | 0 | `verified-r1/` |
| Um caso por conjunto com `--reuse-from` da primeira linha | 229 | 0 | `verified-r1-replay/` |
| C.3 e D.1 nas partições integrais com `--variants d1 --scope full` | 13.350 | 6.675 | `all-questions/` |

A retomada manteve o hash do resumo. O lote com reaproveitamento importou 198 respostas, incluindo a preparação necessária. O relatório integral separou 600 itens de desenvolvimento e 6.075 do complemento por variante, com 5.267 respondíveis no total de cada uma. A integridade dos três diários e os selos de geração e pontuação foram conferidos. Os testes automatizados também exercitam queda entre etapas, resposta incerta, correção de SQL inválido, alteração de contexto, limite cumulativo e corrupção. Nenhum desses números estima desempenho do Luna.

## Coleta paralela P1

O [módulo paralelo](../../research/parallel_r1.py) usa o mesmo diário e os mesmos geradores de R1. Cada trabalhador segue a ordem de dependências de uma pergunta. Durante a chamada HTTP, outros trabalhadores podem preparar um pedido ou receber uma resposta. O acesso aos bancos e ao diário permanece serializado. Perguntas sobre o mesmo esquema compartilham a preparação de descrições. O módulo aceita de 1 a 32 trabalhadores e usa 8 por padrão. O [piloto com Luna](../history/luna-pilot-r1/README.md) usou 16. A quantidade configurada limita requisições simultâneas. A vazão também depende da duração de cada consulta e dos limites da conta.

Para testar o agendamento com respostas simuladas, continue no ambiente da seção de preparação.

```bash
out=$(mktemp -d "$PWD/runs/r1-parallel.XXXXXXXX")
python -m research.parallel_r1 "${inputs[@]}" --scope per-db --workers 16 --out "$out"
python -m research.ablation_runner score "${inputs[@]}" --out "$out"
```

O diário guarda o número de trabalhadores e o hash do agendador por início de processo. É possível retomar com menos trabalhadores. Em erro de transporte, o executor interrompe novos envios e aguarda as respostas em trânsito. A mesma regra de entrega incerta de R1 vale aqui. Confirme o custo antes de reenviar. Um lote P1 completo também pode servir como origem de `--reuse-from` se a revisão do executor, o modelo, a repetição, os ambientes, os pedidos e as fontes coincidirem.
