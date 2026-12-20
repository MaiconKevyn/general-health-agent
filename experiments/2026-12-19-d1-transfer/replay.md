# Diagnóstico de falhas de execução

Após observar divergências de categoria envolvendo falhas de SQL, selecionar todos os itens em que alguma das seis condições difere de outra e uma delas é sql_error. Reexecutar localmente cada SQL efetivamente distinto uma vez, na mesma máquina, com 60 s por consulta, até oito trabalhadores. Enfileirar as consultas por item, sem escolher resultados, com revalidação das referências e dos hashes do gerador. Mostrar concordância no replay e comparar com os status congelados. Não substituir pontuações. Uma recuperação de falha de execução não identifica sozinha efeito semântico da comparação.
Sat Dec 19 23:01:29 UTC 2026
