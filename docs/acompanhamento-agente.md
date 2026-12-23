# Como acompanhar o General Health Agent

**Objetivo** — Criar um agente que responda em bancos de saúde diferentes usando o que consegue descobrir com acesso autorizado, sem programar regras por hospital. A pergunta para cada componente é se ele melhora o SQL em vários bancos, quanto custa e de qual evidência depende.

[Abrir o protótipo HTML](painel-agente.html) · [Matriz de ablação](../experiments/ablation/components/README.md) · [Diário do Paper 2](plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2)

Abra o HTML localmente no navegador. No GitHub, baixe o arquivo primeiro. Funciona sem servidor, SDK, banco ou chave. Os links do projeto usam uma base comum na branch `main` do GitHub. As tabelas da prévia são verificadas contra os derivados públicos da mesma revisão.

## Quando terminamos?

O [painel](painel-agente.html) abre em **Projeto**. A sequência definida fecha o estudo do Paper 2 na amostra ao congelar uma configuração comum, justificar quais mecanismos ficam e registrar as limitações. **Arquitetura** explica o que já existe no código. **Ablação** mostra a evidência para decidir. A pontuação de uma execução anterior não marca uma etapa de pesquisa como concluída.

| Etapa | Estado | Condição de encerramento |
|---|---|---|
| Esquema e protocolo | Concluída | Adaptadores, amostra e separação do gabarito definidos |
| Revisão sem documentação | Comparação concluída | H.14 e H.10 empataram sem ganhos ou perdas nos seis conjuntos. Priorizar a cadeia mais curta nesse cenário |
| Catálogo e origem das evidências | Escolha concluída | [H.10 sem documentação](../experiments/ablation/components/catalog.md) segue como candidata. Atribuição parcial, com CPT.NI e CPT.NONE pendentes |
| Valores e saída | Comparação concluída | [18 pares](../experiments/ablation/components/rq1.md). Manter instruções e grafia na candidata. Candidatos inconclusivos pela queda nas recusas |
| Perfis e relacionamentos | Encerrada com limite | H.4 perde duas recusas corretas em saúde. Suspender F.4 no SQLite e preservar as cinco lacunas sem estimativa |
| Reparo de compilação | Próxima decisão | Julgar os seis pares G.1 contra D.1 com Luna por EX, perdas e recusas |
| Combinação e congelamento | Pendente | Comparar com os controles simples, retirar uma vez cada componente elegível e publicar uma única escolha |

**Regra de parada.** Limitar o ciclo aos 17 contrastes previstos e aos quatro controles CPT definidos. Congelar a lista da finalista antes da avaliação conjunta. Uma rodada de remoção por componente elegível, sem busca recursiva de combinações. Para cada decisão, registrar manter, retirar ou inconclusivo, com evidência, consequência e justificativa. Células ausentes seguem marcadas na matriz. Fechar uma questão como inconclusiva exige registrar o impedimento e retirar a alegação correspondente. Só reabrir por falha de avaliação, vazamento ou quebra de comparabilidade. A [exploração do agente](../healthbench_lab/README.md) segue em paralelo, sem alterar os contrastes.

**Critério de escolha.** Priorizar ganho médio de EX nos quatro conjuntos de saúde e conferir o ganho nos três EHR sem SIHRD9. Investigar quedas nas recusas corretas. Diante de benefício incerto, preferir a opção mais simples. Se a configuração mais complexa perder, o estudo também termina. Um esquema e famílias inéditos são necessários para confirmar transferência.

As formas de combinar técnicas são abertas. A informação disponível em cada condição é delimitada. Por exemplo, observar que a admissão precede a alta não revela qual das duas datas rege o relatório mensal. Registrar essa ambiguidade evita transformar uma convenção ausente em mais uma rodada de engenharia.

## Técnicas e acompanhamento

A aba Técnicas liga cada etapa por identificador estável a uma fonte original, à adaptação local e à seção relacionada dos manuscritos do Solaris. Os trabalhos externos são precedentes. A [revisão dirigida](revisao-literatura-paper-2.md#componentes-que-podemos-isolar) explica as diferenças de desenho.

Em **Placar**, confira EX e recusas corretas de D.1, H.8 e H.10 sem documentação. A última coluna mostra referências com partições e métricas próprias. **Exploração** apresenta os três protótipos e os pares históricos de F.5, F.6 e H.15–H.21.

Em Projeto, abra **Valores e saída** ou **Decisão do catálogo** para ver as justificativas. O link **Atualizar projeto a cada 60 s** no rodapé recarrega o HTML visível nessa aba enquanto não houver diálogo ou texto selecionado. Volta à próxima decisão a cada recarga. A opção de pausa mantém a tela para leitura. Os estados mudam quando uma atualização é publicada conforme o [procedimento](../AGENTS.md#painel-do-projeto-durante-o-desenvolvimento). Nenhuma inferência é iniciada.

## O agente atual

A [H.10 sem documentação](../healthbench/h10.py) é a candidata. O seletor permite examinar a [H.14](../healthbench/h14.py) com documentação nos conjuntos que a oferecem. A [D.1](../healthbench/d1.py) conserva a geração de C.3 e valida a grafia dos literais. H.14 parte de um rascunho diferente, o de H.10. Os outros experimentos são alternativas e controles. Somá-los como etapas descreveria um agente que não foi testado.

```mermaid
flowchart TB
  subgraph B["Ao conectar uma fotografia autorizada"]
    db["Adaptador em leitura"] --> s["Esquema e perfis"]
    s -. "controle" .-> o["Relações observadas"]
    s --> i["Descrições induzidas"]
    s --> c["Catálogo com proveniência"]
    i --> c
    d["Dicionário"] -. "só no controle documentado" .-> c
  end
  subgraph Q["A cada pergunta"]
    q["Pergunta e relógio opcional"] --> l["Recuperar campos e valores"]
    c --> l
    l --> g["H.10 · rascunho"]
    g -->|"Candidata sem documentação"| a["Validar literais"]
    g -. "Controle documentado, com catálogo próprio" .-> t{"Conflito elegível?"}
    o --> t
    t -- "sim" --> r["H.14 · manter ou propor troca"]
    r --> v["Validar citação e escopo da troca"]
    t -- "não" --> a
    v -- "original ou alteração aceita" --> a
    a --> x["Executar em leitura ou abster-se"]
  end
  x --> e["Avaliação isolada"]
  gold["SQL de referência e avaliador"] --> e
```

O diagrama mostra o caminho lógico. Um rascunho que se abstém não dispara execução SQL. A cadeia recebe as fontes permitidas pela [condição](../research/paper2.py) desde a criação do catálogo. Um padrão observado pode sugerir um campo de data. Escolher qual evento define o mês de uma internação pode exigir evidência adicional. Na ausência de suporte suficiente, a abstenção continua disponível.

## O que cada sinal significa

- **Implementado** indica que o caminho existe no código. **Medido** exige desfechos pareados válidos. Em ambos os casos o check é verde. A contribuição pode ser negativa.
- **Pendente** indica implementação, verificação de compatibilidade ou coleta em falta. Uma célula fora do escopo fica com traço. Zero é um efeito medido.
- **Execução** usa uma captura datada separada do estudo de desenvolvimento. O protótipo não mantém processos em segundo plano. A barra mostra previsões pontuadas sobre as previstas, nunca percentual de acertos.
- **Decisão científica** permanece no diário. A promoção depende de comparadores simples, consistência entre bancos de saúde, recusas, custo e esforço humano. O painel não promove uma variante automaticamente.

## O que já funciona

A [matriz pública](../experiments/ablation/components/matrix.csv) fornece 78 células aplicáveis de 17 contrastes e seis conjuntos. A amostra fixa contém 100 perguntas por conjunto, uma passagem por condição aplicável, com 514 respondíveis e 86 irrespondíveis. O texto de Projeto fica em `stages`. A sincronização atualiza os números das tabelas com os CSV de componentes, catálogo e RQ1. A captura de execução fica nas abas técnicas.

No botão **Ver execução**, o HTML aceita manualmente o JSON de contadores da P9.1. Na máquina que contém o diário, uma captura pode ser obtida na raiz com o comando abaixo. O [leitor](../research/priority9_status.py) abre o diário em leitura. Não inicia coleta, nova avaliação ou chamadas ao modelo.

```bash
python3 -S -m research.priority9_status runs/luna-priority9-20261222/real > runs/p9-status.json
```

O navegador exibe a data de modificação do arquivo importado. Não confundir essa data com o último evento. A versão pública começa desconectada. O protótipo só mantém os contadores carregados enquanto a página está aberta.

## Como manter o foco

Com Node, Playwright e Chromium disponíveis, `python3 -S -m research.panel_sync --previews` verifica a navegação em cinco larguras e atualiza os PNGs públicos no Solaris. Para usar o Chrome instalado, defina `CHROME_CHANNEL=chrome`. As capturas usam a versão pública sem contadores privados.

Ao encerrar cada etapa, atualizar o [diário](plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2) e o estado versionado no painel na mesma alteração. A lista de decisões é a referência. A atualização automática de contadores fica fora do escopo atual. O painel não inicia coletas nem envia dados.
