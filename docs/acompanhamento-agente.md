# Como acompanhar o General Health Agent

**Objetivo** — Criar um agente que responda em bancos de saúde diferentes usando o que consegue descobrir com acesso autorizado, sem programar regras por hospital. A pergunta para cada componente é se ele melhora o SQL em vários bancos, quanto custa e de qual evidência depende.

[Abrir o protótipo HTML](painel-agente.html) · [Matriz de ablação](../experiments/ablation/components/README.md) · [Diário do Paper 2](plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2)

Abra o HTML localmente no navegador. No GitHub, baixe o arquivo primeiro. Funciona sem servidor, SDK, banco ou chave. Os links para o código abrem o GitHub. Os dados científicos da prévia estão fixados na revisão `64bca5f`.

## Três formas de acompanhar

| Visualização | Quando usar | O que experimentar |
|---|---|---|
| A · Arquitetura | Reunião de projeto ou início de uma sessão | Clique em **Revisar conflitos** e alterne o acesso à documentação. Abra a pergunta de pesquisa associada. |
| B · Rastreamento | Investigar uma mudança ou falha | Compare os casos 17 e 14 do SIHRD9. Ambos tiveram uma alteração aceita. Só o primeiro recuperou o acerto. Veja também a abstenção no MIMIC-IV. |
| C · Ablação | Escolher a próxima medição | Abra as 14 pendências, selecione uma célula e confira as dependências. Em **Próximos controles**, consulte os quatro controles propostos e os critérios para a finalista. |

Recomendo abrir em **Arquitetura**, manter o resumo da rodada visível e entrar nas outras visões pelo componente. O mapa explica o método. O histórico de uma execução ajuda a explicar o comportamento observado. A matriz indica se ele se repete entre conjuntos.

## O agente atual

A [H.14](../healthbench/h14.py) é a referência de desenvolvimento. A [D.1](../healthbench/d1.py) conserva a geração de C.3 e valida a grafia dos literais. H.14 parte de um rascunho diferente, o de H.10. Os outros experimentos são alternativas e controles. Somá-los como etapas descreveria um agente que não foi testado.

```mermaid
flowchart TB
  subgraph B["Ao conectar uma fotografia autorizada"]
    db["Adaptador em leitura"] --> s["Esquema e perfis"]
    s --> o["Relações observadas"]
    s --> i["Descrições induzidas"]
    s --> c["Catálogo com proveniência"]
    i --> c
    d["Dicionário opcional"] -. "se permitido" .-> c
  end
  subgraph Q["A cada pergunta"]
    q["Pergunta e relógio opcional"] --> l["Recuperar campos e valores"]
    c --> l
    l --> g["H.10 · rascunho"]
    g --> t{"Conflito elegível?"}
    o --> t
    t -- "sim" --> r["H.14 · manter ou propor troca"]
    r --> v["Validar citação e escopo da troca"]
    t -- "não" --> a["Validar literais"]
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

A [matriz pública](../experiments/ablation/components/matrix.csv) fornece 78 células aplicáveis de 17 contrastes e seis conjuntos. A amostra fixa contém 100 perguntas por conjunto, uma passagem por condição aplicável, com 514 respondíveis e 86 irrespondíveis. O tempo do rastreamento soma as chamadas de rascunho e revisão registradas para o exemplo. Não se conhecem todos os horários de início e fim. Os oito exemplos foram escolhidos para ilustrar comportamentos diferentes.

No botão **Ver execução**, o HTML aceita manualmente o JSON de contadores da P9.1. Na máquina que contém o diário, uma captura pode ser obtida na raiz com o comando abaixo. O [leitor](../research/priority9_status.py) abre o diário em leitura. Não inicia coleta, nova avaliação ou chamadas ao modelo.

```bash
python3 -S -m research.priority9_status runs/luna-priority9-20261222/real > runs/p9-status.json
```

O navegador exibe a data de modificação do arquivo importado. Não confundir essa data com o último evento. A versão pública começa desconectada. O protótipo só mantém os contadores carregados enquanto a página está aberta.

## Proposta para a versão ao vivo

1. **Ler o que já existe.** Implementar um leitor local separado do executor, limitado a pastas de rodadas registradas. Ler os contadores em modo somente leitura e publicar um resumo atômico com horário, fase, cobertura, último progresso e condição. Usar um leitor por protocolo. A P9.1 e a amostra de 600 têm denominadores diferentes.
2. **Atualizar o painel.** Servir HTML e resumo na mesma origem local, restrita a `127.0.0.1`. Consultar o resumo a cada 15 segundos com a página aberta. Evitar varrer o diário inteiro nesse intervalo. Atualizar incrementalmente contadores leves e obter agregações caras sob demanda. Não habilitar inicialização, reinício ou cancelamento de coletas.
3. **Distinguir fase de atividade.** Exibir “em execução” só com avanço recente ou sinal explícito do processo. Como ponto inicial, após 90 segundos sem sinal indicar “atividade não confirmada” e mostrar a última mudança. O fim da geração difere do fim da pontuação. Exigir marca de conclusão e recibos válidos para considerar o relatório concluído. Falha de leitura não zera o progresso.
4. **Ligar componente, execução e evidência.** Relacionar versão, conjunto, condição, etapa, origem, reuso e resultado verificado. Manter o controle de acesso antes da indexação. Registrar a intervenção humana e distinguir evidência disponível, recuperada e citada. Quando faltarem tempos de etapas, mostrar “indisponível”. Se for necessário instrumentar o executor, versionar a mudança separadamente.
5. **Validar a interface.** Testar retomada, contador sem avanço, arquivo ausente, duplicação de resultados, conclusão sem relatório e falha de validação. Conferir que o caso de um EHR sem dicionário aparece apenas uma vez. Comparar os totais do painel com os verificadores de origem.

**Limite de privacidade.** Trabalhar com uma lista explícita de campos agregados e metadados permitidos. Não servir o diretório do repositório, o SQLite, perguntas, SQL, linhas clínicas, prompts, gabaritos ou chaves. Não enviar rastros a um serviço externo. Manter resultados parciais separados das conclusões. O uso da interface não adiciona chamadas de inferência.

**Decisão pendente.** Escolher a tela inicial e o nível de detalhe desejado para o acompanhamento. Esta proposta não instala servidor nem modifica o agente ou o executor.
