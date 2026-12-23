# Projeto

**Objetivo.** Um agente que recebe um banco de saúde desconhecido, entende esquema, valores e relações sem regras escritas para aquele hospital, e responde perguntas em SQL ou se abstém.

**Pergunta do Paper 2.** O que o agente consegue aprender do próprio banco, o que só a documentação resolve, e quais componentes ainda ajudam quando medidos em escala?

**Prazo.** CBMS 2027, submissão em 20 de janeiro de 2027, seis páginas.

## O agente hoje

**D.1 continua como referência científica.** Usa candidatos de valores, instruções de saída e grafia local. A [comparação integral](../results/selection/README.md) mostrou que `selected-v1` recusou corretamente mais perguntas, mas não demonstrou ganho médio de EX em saúde. A revisão recuperou parte dos acertos perdidos ao retirar os candidatos.

As [configurações](../healthbench/config.py) ficam disponíveis para reprodução. O comando continua usando `h10_nodoc` por padrão. Para usar a referência, escolha `--config d1`.

A documentação externa não é um componente. É uma condição de acesso, e o agente autônomo é sempre avaliado sem ela.

## Perguntas de pesquisa

| | Pergunta | Componentes |
|---|---|---|
| RQ1 | Valores do banco e instruções de saída melhoram o SQL? | Valores, instruções, grafia |
| RQ2 | Perfis e relações ajudam a escolher campos e junções? | Perfil, cobertura de junções |
| RQ3 | O que o agente infere sem definições externas? | Descrições induzidas, catálogo |
| RQ4 | Revisar ou votar compensa? | G.1, revisão, correção após execução, voto |
| RQ5 | O desempenho se mantém entre esquemas? | Candidata contra D.1 |

As decisões de cada componente estão no [painel](painel-agente.html), gerado de [components.csv](../ablation/components.csv).

## Estado em 23 de dezembro de 2026

| Etapa | Estado |
|---|---|
| Código reorganizado, com pedidos idênticos aos já medidos | Feito |
| Resultados da amostra de 600 em uma só tabela | Feito |
| Coleta integral P9.1, 50.593 respostas | [Relatório conferido](../results/p91/README.md), incluindo os dois recortes e as 48 células |
| Regra de voto | Não confirmada. [O voto sai](decisoes.md) |
| G.1 | Implementado nos dois adaptadores. Aguardando os seis pares com Luna |
| [Seleção de esquema e confiança](exploracao.md) | Verificadas em SQLite sintético. Sem medida de ganho real |
| Correção após execução e retirada dos valores | [Pontuação integral conferida](decisoes.md). Contrastes individuais sobre H.10 usados para montar a seleção |
| Combinação selecionada | [Pontuação integral conferida](../results/selection/README.md). `selected-v1` não substitui D.1 |
| Investigação dinâmica | [Triagem encerrada](../results/investigation/README.md). Ganho incerto sobre o mesmo plano sem observação. Fora da referência |
| Terceira consulta | [Triagem da v2 encerrada](../results/reconstruction/README.md). As perdas superaram as recuperações em saúde. Fora da referência |
| Diagnóstico de erros compartilhados | [Fase A encerrada](../results/detection/README.md). Passou na triagem em saúde. Sem mudança de resposta |
| Correção seletiva | [Fase B encerrada](../results/protection/README.md). A proteção vetou todas as propostas. O permissivo perdeu acertos. Ambos ficam fora da referência |
| Banco de saúde inédito | Falta escolher o banco e quem escreve as referências |
| Artigo | [Manuscrito](../paper/generalization/main.tex) com a P9.1, a comparação conjunta e as triagens de investigação até a fase B. Falta revisão dos autores |

## Próxima decisão

**Escolher um banco de saúde inédito e quem preparará as referências independentes.** Fixar o método antes de conhecer os resultados e registrar cada intervenção na conexão. [Proposta em planejamento](decisoes.md), sem nova coleta autorizada.

## O que não podemos afirmar

- **Generalização confirmada.** Os seis conjuntos já orientaram o desenvolvimento.
- **Superioridade sobre outros sistemas.** Ver a [comparação publicada](literatura.md).
- **Validade clínica.** Medimos concordância com a referência de cada conjunto.
