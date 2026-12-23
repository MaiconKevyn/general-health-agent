# General Health Agent

Agente experimental de Text-to-SQL para bancos de saúde. Dada uma pergunta e uma fonte autorizada, o agente descobre o esquema, recupera evidências, gera SQL e devolve linhas ou se abstém. O objetivo é funcionar em bancos diferentes com pouca configuração humana e sem regras por hospital ou benchmark. O sistema não tem validação assistencial.

**[Painel do agente e do Paper 2](docs/painel-agente.html)** · [Como acompanhar o agente](docs/acompanhamento-agente.md)

**Paper 2** mantém 17 contrastes e quatro controles. [H.10 sem documentação](experiments/ablation/components/catalog.md) é a candidata de desenvolvimento. A [análise de valores e saída](experiments/ablation/components/rq1.md) cobre os 18 pares da RQ1. O [painel](docs/painel-agente.html) mostra a próxima decisão, a arquitetura e o placar de EX e recusas por conjunto.

**[Rodada integral P9.1](experiments/ablation/v2/luna-full/README.md)** · As nove condições de Luna cobriram 6.675 perguntas em 35 bancos. Sem documentação externa, a H.14 ganhou 0,55 ponto percentual de EX sobre a D.1 na média dos quatro conjuntos de saúde. No SIHRD9, teve 256 acertos sem o dicionário e 311 com ele em 400 perguntas. Esta rodada usa os mesmos conjuntos já explorados e permanece separada da seleção da candidata.

**[Trilha exploratória](healthbench_lab/README.md)** desenvolve seleção de esquema, revisão guiada pela execução e abstenção por confiança. Os protótipos foram testados com SQLite sintético. A avaliação real e a calibração continuam em aberto. O código e os caches ficam separados dos braços congelados.

**[Matriz de ablação por componente](experiments/ablation/components/README.md)** · [Efeitos por conjunto](experiments/ablation/components/effects.md) · [Interações](experiments/ablation/components/interactions.csv) · [Início rápido](#início-rápido)

## Autonomia e transferência entre bancos

Qual evidência melhora o rascunho? Quando revisar o SQL compensa? Quanto do ganho permanece sem um dicionário local? Para responder, usamos **100 perguntas por conjunto e uma passagem por variante aplicável com Luna**. A [amostra fixa](experiments/2026-12-21-samples/README.md) inclui MIMIC-IV, eICU, MIMIC-III e SIHRD9, além de Spider e BIRD como controles.

| Decisão | Evidência de desenvolvimento | O que falta |
|---|---|---|
| Recuperar valores, perfis e relações | 25 de 30 comparações de RQ1 e RQ2 | F.4 inconclusiva nos cinco conjuntos SQLite, coleta suspensa |
| Escolher a fonte de conhecimento | 18 de 18 em RQ3 | Completar o cruzamento entre indução e documentação, incluindo a ausência de ambas |
| Revisar uma consulta | 15 de 21 em RQ4 | G.1 com Luna nos seis conjuntos |
| Escolher a cadeia completa | 9 de 9 em RQ5 | Confrontar uma combinação comum com alternativas simples e retirar um componente por vez |

Na amostra de saúde sem documentação, H.10 e H.14 obtiveram 202 acertos em 314 perguntas respondíveis, frente a 198 de H.8 e 193 de D.1. Contra D.1, a candidata teve 24 ganhos e 15 perdas em saúde. No BIRD, ficou seis acertos abaixo de D.1 (49 contra 55). No SIHRD9 com dicionário, H.7 obteve 72/100 e H.14, 71/100. Ainda não há uma combinação vencedora confirmada. EX mede concordância com o avaliador de cada conjunto.

[Manuscrito principal](paper/generalization/main.tex) · [Plano e decisões](docs/plano-cientifico-paper-2.md) · [Técnicas da literatura](docs/revisao-literatura-paper-2.md#componentes-que-podemos-isolar) · [Guia de pesquisa](docs/guia-experimentos-cbms.md)

## Início rápido

Para conferir as 67 comparações disponíveis entre as 78 aplicáveis, os pares exploratórios e os dois desenhos fatoriais, use Python 3.12 ou superior na raiz. O verificador lê somente artefatos públicos.

```bash
python3 -S -m research.component_ablation
python3 -S -m research.rq1_tables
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

Os comandos de [A a D.1](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/reproducao-historica.md#reproduzir-o-baseline-a), as [variantes por componente](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/reproducao-historica.md#variantes), o [avaliador CM](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/reproducao-historica.md#correspondência-de-componentes-sql-cm) e o [protocolo original](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/reproducao-historica.md#protocolo) permanecem disponíveis no guia histórico.

[Índice histórico](experiments/README.md) · [Protocolos congelados](experiments/ablation/README.md) · [Agente local com Ollama](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/README.md#fazer-uma-pergunta-localmente-com-o-ollama) · [Primeiro artigo](paper/README.md)
