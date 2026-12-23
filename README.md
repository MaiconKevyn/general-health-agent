# General Health Agent

Agente experimental de Text-to-SQL para bancos de saúde. Recebe um banco desconhecido, aprende esquema, valores e relações sem regras escritas para aquele hospital, e responde em SQL ou se abstém. Não foi validado para decisões assistenciais.

**Comece por [docs/projeto.md](docs/projeto.md)**, que traz a pergunta de pesquisa, o estado e a próxima decisão. O [painel](docs/painel-agente.html) separa a amostra da [P9.1 integral](results/p91/README.md). A [comparação integral de selected-v1 com D.1](results/selection/README.md) explica por que D.1 permanece como referência.

## Como o repositório funciona

```text
componente  →  configuração  →  execução  →  resultado  →  decisão e artigo
```

| Passo | Onde |
|---|---|
| O que testamos | [healthbench/components/](healthbench/components/), um arquivo por componente, e a lista em [ablation/components.csv](ablation/components.csv) |
| O que está ligado | [healthbench/config.py](healthbench/config.py) |
| Execução nas mesmas perguntas | [ablation/run.py](ablation/run.py), com orçamento obrigatório e retomada |
| Investigação entre dois SQLs | [Protocolo e reprodução](docs/protocolo.md#investigação-dinâmica-nos-pares-históricos) · [triagem nos pares da H.21](results/investigation/README.md) |
| Terceira consulta | [Reprodução](docs/protocolo.md#terceira-consulta-sobre-a-investigação-v1) · [investigation-v2 e controle](results/reconstruction/README.md) |
| Detecção de erros compartilhados | [Reprodução](docs/protocolo.md#detecção-de-erros-compartilhados-na-fase-a) · [fase A com controle](results/detection/README.md) |
| Correção seletiva | [Reprodução](docs/protocolo.md#correção-seletiva-na-fase-b) · [fase B com controles estrutural e permissivo](results/protection/README.md) |
| Quem dá a nota | [evaluation/](evaluation/), que o agente nunca importa |
| Resultados públicos | [results/](results/), de onde saem tabelas e painel |
| Decisões | [docs/decisoes.md](docs/decisoes.md), pela regra de [docs/protocolo.md](docs/protocolo.md) |
| Artigo | [paper/generalization/main.tex](paper/generalization/main.tex) |

## Preparar

Python 3.12 ou mais novo, em macOS ou Linux.

```bash
python3 -m venv .venv
```

```bash
.venv/bin/python -m pip install -r requirements.txt
```

```bash
.venv/bin/python -m pytest -q -m "not integration"
```

Nenhum teste chama o modelo. Para conferir as tabelas publicadas sem instalar nada, use `python3 -S -m ablation.report`.

## Perguntar a um banco

Chama o provedor e gera custo. Configure `OPENAI_API_KEY` no ambiente ou em `.env`. A pergunta e o esquema saem do computador. O padrão `h10_nodoc` também pode enviar perfis de colunas e valores candidatos. Use só dados autorizados.

```bash
.venv/bin/python -m healthbench caminho/banco.sqlite "Quantas internações em 2020?"
```

Use `--config selected-v1` para ativar a [seleção de componentes](docs/decisoes.md). Ela inclui instruções de saída, validação local da grafia e até uma revisão com o SQL anterior e o sinal de execução, sem enviar linhas do resultado. O pedido inicial dispensa valores candidatos e descrições. A [medição conjunta](results/selection/README.md) mostrou mais recusas corretas e ganho de EX insuficiente para substituir a referência `--config d1`. As configurações com indução guardam as descrições em `runs/catalogs`.

## Medir um componente

Baixe os conjuntos públicos com `python -m evaluation.datasets`. Sem `--model`, a execução é simulada e gratuita.

```bash
.venv/bin/python -m ablation.run plan --configs h10_nodoc repair
```

O roteiro completo está em [docs/protocolo.md](docs/protocolo.md#como-rodar).

## Histórico

Os estudos de dezembro de 2026, com código, protocolos e relatórios, estão na tag [`paper2-pre-reorganizacao`](https://github.com/MaiconKevyn/general-health-agent/tree/paper2-pre-reorganizacao). O [guia anterior com o fechamento da P9.1](https://github.com/MaiconKevyn/general-health-agent/blob/a2df9aac5ed7ea9b7911e19c12899955a020c825/docs/guia-experimentos-cbms.md) documenta o ambiente da execução integral. O primeiro artigo está em `cbms-2027-famous-final`.

## Desenvolvimento e auditoria

A [trilha exploratória](docs/exploracao.md) mantém seleção de esquema e abstenção calibrada separadas do voto. O [protocolo](docs/protocolo.md#populações-e-controles) distingue G.1 de revisão após execução e explica as populações de cada controle. A [matriz](ablation/contrasts.csv) e os desfechos públicos alimentam o [painel interativo](docs/painel-agente.html). Para reconstruí-lo, execute `python3 -S -m ablation.report --write` e confira com `python3 -S -m ablation.report`. O teste `node tests/panel_preview.cjs` usa Playwright com Chromium e aceita `CHROME_CHANNEL=chrome` para o Chrome instalado.

A prévia usa uma pasta própria no Solaris. `python3 -S -m ablation.panel_sync --previews` valida o relatório, confere a navegação e exporta o painel público, o objetivo e as imagens. Confira os documentos com `python3 -S -m ablation.panel_sync --check`. Para publicar a versão da `main` no painel ativo, use `python3 -S -m ablation.panel_sync --active --previews` e confira com `python3 -S -m ablation.panel_sync --active --check`. A sincronização conserva a captura local e as notas ao redor da seção automática do GOAL. A primeira migração de documentos existentes exige conciliar as edições locais.
