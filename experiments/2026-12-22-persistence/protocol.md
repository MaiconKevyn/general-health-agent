# Persistência nas três gerações · análise técnica pós-hoc

22/12/2026 UTC. Base local 6c07f83 mais a extensão de auditoria em elaboração. A análise parte dos resultados conhecidos de RQ3, inclusive a seleção de 93 perguntas, os cruzamentos, a sensibilidade a intervenções e a sobreposição de moldes. Não há pré-registro externo ou nova variante. Python 3.14.6, SQLite 3.50.4, ambiente de D.1. Fixar entradas por hash antes da revisão. Usar somente arquivos locais, sem inferência no provedor. Preservar as previsões, avaliações, partições e protocolos originais.

## Seleção e desfechos

Usar o filtro estrito da auditoria sobre as três gerações Luna pareadas. Partir dos 2.147 pares elegíveis da RQ3, dos quais 1.899 acertaram nas três rodadas. Exigir três controles com igualdade integral e ao menos uma intervenção estrita em comum. Conservar todas as testemunhas comuns, inclusive quando uma pergunta tem mais de uma. Contar perguntas, não testemunhas, nos totais principais. Comparar com Mini somente quando elegível. Recalcular o recorte sem remoção de medidas e sem empates e a concentração por moldes normalizados entre esquemas. Reamostrar conjuntamente os moldes por 10.000 réplicas, semente 20261222, restaurando o peso de cada esquema e usando quantis inclusivos de 2,5% e 97,5%. Análises descritivas condicionais.

## Investigação das divergências

Verificar localmente pergunta, referência efetiva, três consultas efetivas, resultados no controle e em cada intervenção comum. Conferir os desfechos derivados e registrar quais lados mudam. Distinguir texto diferente de comportamento diferente. Examinar seleção de linhas, ausências, ordem e empates, multiplicidade, âncora e limites temporais, identidade de evento e comparações. Quando possível, fazer testes locais discriminantes em leitura para verificar a hipótese. Não usar SQL modificado para atualizar a pontuação. Registrar sondagens escolhidas após a inspeção como retrospectivas.

Separar mecanismo observado e atribuição possível. Suspeitar de um lado apenas quando a redação ou um contrato explícito favorecer uma interpretação sobre a outra, com traço de execução compatível. Registrar duas interpretações defensáveis, pressupostos violados pela intervenção e evidência insuficiente separadamente. Permitir falhas dos dois lados. Não forçar a mesma causa nas três gerações ou em todos os cenários. Registrar limitações, alternativas e que evidência faltaria para decidir. Nenhum julgamento humano ou clínico será presumido. Não divulgar SQLs, perguntas, valores, identificadores clínicos ou material que revele a seleção cega aos leitores. Manter a revisão individual em runs/. Publicar apenas derivados autorizados e instruções de reprodução.

### Aprofundamento após a primeira leitura

A primeira sondagem de posição substituiu conjuntamente horário distinto e desempate. Para distinguir esses efeitos, repetir em todas as perguntas de posição, inclusive no controle, mantendo o horário e variando o desempate, depois ordenando os registros. Cruzar com a exclusão de nulos quando houver campo numérico no MIMIC. Verificar também no controle a inversão de sequência apontada na inspeção. São análises adicionais escolhidas depois de ver os resultados.

Como análise adicional de sensibilidade, restringir o painel aos três deslocamentos de datas para distinguir o efeito de duplicar linhas no recorte de 39 perguntas.
