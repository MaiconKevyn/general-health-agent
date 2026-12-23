# Uma terceira consulta recuperou um erro e perdeu dois acertos em saúde

**Triagem encerrada em 23 de dezembro de 2026.** A investigation-v2 acertou 203 das 314 perguntas respondíveis de saúde. A v1 e o controle acertaram 204 cada. A diferença média da v2 para a v1 foi de **−0,31 ponto percentual** de acurácia de execução (EX), com intervalo de 95% de −1,35 a +0,50. O saldo ficou abaixo do mínimo para continuar a triagem. A incerteza ainda comporta ganho ou perda. D.1 continua como referência.

[Protocolo anterior à coleta](https://github.com/MaiconKevyn/general-health-agent/blob/9e0842e5daba8e253dfc51b92b7debb09ff01897/docs/investigation-v2.md) · [Desfechos pareados](../outcomes/reconstruction.csv) · [Cobertura e falhas](coverage.csv) · [Uso de Luna](usage.csv) · [Efeitos](../effects.csv) · [Reprodução](../../docs/protocolo.md#terceira-consulta-sobre-a-investigação-v1)

## O que mudou

Reutilizamos as duas consultas da H.21, a ordem sorteada, os sinais, os planos, as observações agregadas e as decisões da [v1](../investigation/README.md). As 511 perguntas sem revisão preservaram a saída da v1. Em cada uma das 89 divergências, dois pedidos independentes deram a Luna a opção de propor uma terceira consulta. Ambos receberam o mesmo plano e os mesmos nomes de esquema. Só a v2 viu o resultado do teste ou sua indisponibilidade. A ordem de envio dos braços foi alternada.

O modelo desconhecia a decisão anterior e as notas. Manter a resposta, falhar na validação ou falhar ao executar preservava a escolha da v1 em ambos os braços. Assim, o controle mede o efeito de mostrar a observação **na etapa de reconstrução**. A própria v1 já usou a observação para escolher entre as candidatas. O controle não isola a retirada da investigação de todo o processo.

## Resultados nas mesmas perguntas

As colunas dos métodos contam acertos entre respondíveis. G e P comparam a v2 com a v1. A coluna C conta propostas aplicadas pela v2. MIMIC-IV identifica EHRSQL 2024.

| Conjunto | Respondíveis | D.1 | v1 | Controle v2 | v2 | G | P | C |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 100 | 51 | 55 | 55 | 55 | 1 | 1 | 3 |
| MIMIC-IV | 80 | 63 | 64 | 64 | 63 | 0 | 1 | 1 |
| eICU | 67 | 40 | 44 | 44 | 44 | 0 | 0 | 0 |
| MIMIC-III | 67 | 39 | 41 | 41 | 41 | 0 | 0 | 0 |
| **Saúde** | **314** | **193** | **204** | **204** | **203** | **1** | **2** | **4** |
| Spider | 100 | 79 | 79 | 79 | 79 | 0 | 0 | 0 |
| BIRD | 100 | 55 | 54 | 55 | 54 | 0 | 0 | 2 |
| **Seis conjuntos** | **514** | **327** | **337** | **338** | **336** | **1** | **2** | **6** |

A média dá o mesmo peso a cada conjunto de saúde. Os intervalos usam 10.000 reamostragens pareadas de famílias nos três EHR e de perguntas no SIHRD9. As contagens de ganhos e perdas usam as perguntas individuais. A [tabela de contrastes](../contrasts.csv) inclui a comparação histórica da v1 com D.1 nas mesmas posições.

| Comparação em saúde | Ganhos | Perdas | Média em pontos percentuais | IC de 95% |
|---|---:|---:|---:|---:|
| v2 frente à v1 | 1 | 2 | −0,31 | −1,35 a +0,50 |
| v2 frente ao controle v2 | 1 | 2 | −0,31 | −1,35 a +0,50 |
| Controle v2 frente à v1 | 1 | 1 | 0,00 | −0,75 a +0,75 |
| v2 frente a D.1 | 21 | 11 | +3,24 | −0,40 a +6,92 |

Nos seis conjuntos, a v2 ganhou uma e perdeu três frente ao controle. Frente a D.1, ganhou 25 e perdeu 16. A vantagem numérica sobre D.1 já estava presente na v1. As três políticas de investigação recusaram corretamente 68 das 86 irrespondíveis e tentaram responder às demais 18. D.1 recusou corretamente 67. Só pares executáveis eram elegíveis. As recusas permaneceram fixas por construção. A v2 preservou 13 recusas indevidas e seis erros SQL da v1, dos quais sete recusas e dois erros em saúde.

## Por que o saldo ficou negativo

- **Alcance.** Ao comparar as candidatas com as referências após a coleta, encontramos 97 perguntas respondíveis de saúde sem acerto de nenhuma candidata. A revisão alcançou 27 delas. A v2 aplicou uma terceira consulta em duas dessas 27 e recuperou uma. As 70 fora da revisão nunca tiveram essa oportunidade. Nos seis conjuntos foram 157 erros compartilhados, 31 elegíveis e uma recuperação na v2.
- **Mesmo acerto recuperado.** As duas políticas corrigiram a mesma pergunta de SIHRD9. Em outra pergunta, a v2 perdeu um acerto ao alterar a saída. O controle perdeu um acerto diferente, aceito pelo avaliador de SIHRD9 com colunas extras. Por isso, o ganho da v2 frente ao controle em saúde é um acerto preservado.
- **Correção desnecessária.** Em MIMIC-IV, as duas candidatas tinham resultados aceitos pelo avaliador. A v2 alterou um filtro e passou a errar. A divergência entre resultados não garante que alguma consulta precise de correção.
- **Fora da saúde.** O controle recuperou um erro adicional em BIRD. Na mesma pergunta a proposta da v2 falhou na execução e a decisão anterior foi preservada. Uma única passagem por braço impede atribuir cada diferença ao acesso à observação.

As categorias de alteração são as indicadas por Luna. A verificação de citação confirma a presença do texto. A aceitação pelo avaliador mede concordância com a referência na fotografia disponível. Não demonstra equivalência semântica nem validade clínica. Todos os conjuntos participaram do desenvolvimento.

## Reuso, falhas e custo

| Braço | Chamadas | Manter | Resposta incompleta | Falha de execução | C aplicada | Custo adicional estimado |
|---|---:|---:|---:|---:|---:|---:|
| Controle v2 | 89 | 83 | 1 | 0 | 5 | US$ 0,038843575 |
| v2 | 89 | 82 | 0 | 1 | 6 | US$ 0,042749775 |

A resposta incompleta do controle atingiu o limite de saída em BIRD. As 12 propostas completas eram distintas dentro da respectiva pergunta. Foram executadas uma vez cada. Das 1.200 decisões dos dois braços, 1.189 reutilizaram a nota da v1. As outras 1.200 linhas publicadas reproduzem as comparações com a v1 e D.1. Nenhuma geração anterior foi cobrada novamente.

O total incremental para 178 chamadas de gpt-6-luna foi de **US$ 0,08159335** pelo uso registrado, dentro do teto de US$ 0,25. Não houve entregas sem confirmação nem novas tentativas. O valor exclui o custo anterior da H.21 e da v1, o processamento local e eventuais diferenças na fatura. O diário privado preserva pedidos, tempos, respostas e decisões.

| Registro | SHA-256 |
|---|---|
| Auditoria de entradas | `86da37223a7864d8692ded5d3a0c25fac0abb23891bc25de623936339d8ae79c` |
| Geração selada | `beac9c50c5b219274be8fbf79b7e7301149f317104a0fc7913bf4cde8dd3093f` |
| Decisões e pontuação | `2bbdbc696d9ae3a8ce89c15cd5ddabeac108675e5e4b8f0c16d85ee19e4a11e9` |
