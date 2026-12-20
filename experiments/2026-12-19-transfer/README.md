# Transferência para eICU e MIMIC-III

O teste externo usa os dois arquivos `test.json` da versão 1.5.0 do [EHRSQL original](https://github.com/glee4810/EHRSQL/tree/01241a3c55bda895561c76923251ea2421d2e892), de Lee e colaboradores (NeurIPS 2022, [artigo](https://arxiv.org/abs/2301.07695)). São as bases SQLite com valores embaralhados que os autores distribuem para avaliar SQL. O eICU Demo e os bancos originais do PhysioNet não são intercambiáveis com essas bases. O repositório EHRSQL indica CC BY 4.0. Consulte as condições aplicáveis antes de redistribuir arquivos ou enviar dados a um serviço externo. As perguntas, resultados de consultas, planos, IDs de resposta e previsões ficam fora do Git.

O [protocolo](protocol.md) e as [impressões digitais](preflight.sha256) precedem a geração. As perguntas e os rótulos foram inspecionados programaticamente para conferir quantidades, sobreposição de famílias e execução das referências. A comparação mede transferência para dois esquemas SQLite com o mesmo gerador. Os dados não permitem avaliar desfechos clínicos nem generalização entre hospitais reais.

## Auditoria

| Base | Total | SQL | Sem SQL | Famílias coincidentes | Demais famílias | Acima de 100 linhas | Apenas NULL |
|---|---:|---:|---:|---:|---:|---:|---:|
| eICU | 1.792 | 1.204 | 588 | 112 (819 casos) | 53 (385 casos) | 9 | 1 |
| MIMIC-III | 1.786 | 1.198 | 588 | 118 (848 casos) | 49 (350 casos) | 9 | 0 |

A primeira verificação compara SHA-256 dos bancos, partições, funções do avaliador, módulos do agente e referência do MIMIC-IV. Depois, confere integridade SQLite, IDs únicos por base, partição, banco, texto da pergunta e concordância entre `is_impossible` e o marcador `null`. As 2.402 referências foram executadas duas vezes em conexões de leitura distintas, com comparação das primeiras 100 linhas após normalização. Nenhum erro, divergência ou resultado sem linhas. O teste publicado fornece SQL e não uma segunda resposta clínica certificada. A auditoria verifica execução e estabilidade, não garante que cada SQL traduza a intenção.

Um SQL do eICU retornou dois nomes de medicamentos nulos. A resposta é uma coleção com dois valores ausentes. O classificador de abstenção só aceita a recusa explícita. A referência oficial permanece inalterada e a análise registra os resultados sem esse item. O marcador de abstenção também não se confunde com uma falha de execução. Todas as referências e todos os SQLs previstos passam pelo mesmo [pós-processamento original](https://github.com/glee4810/EHRSQL/blob/01241a3c55bda895561c76923251ea2421d2e892/evaluate.py), que fixa o relógio em 31/12/2105 às 23h59, normaliza a caixa do SQL e substitui marcadores próprios do benchmark.

## Como conferir

Na raiz, com Python 3.12 ou superior, o primeiro comando valida o estudo anterior. O segundo recalcula as tabelas do teste externo a partir dos desfechos sem texto. Ambos dispensam o SDK, os bancos e chamadas ao modelo.

```bash
python3 -m research.tables --study experiments/2026-12-19-c3
python3 -m research.transfer_tables
```

Os desfechos são ordenados por variante, banco e posição no arquivo de origem. A coluna family identifica uma família por um inteiro, com 0 reservado às perguntas sem SQL. O campo shared indica igualdade de q_tag com um template respondível do MIMIC-IV valid após NFKC, casefold e normalização de espaços. Uma diferença textual pode ser uma paráfrase. Esses metadados não são entradas da geração. Cada intervalo usa 10.000 reamostragens pareadas de famílias inteiras, com reposição e ponderação por número de perguntas no conjunto reamostrado. Os limites são os percentis 2,5 e 97,5 com interpolação linear. A incerteza não cobre variação entre execuções do modelo.

EX usa todas as perguntas com SQL, incluindo recusas no denominador. O avaliador compara as primeiras 100 linhas ordenadas como representações textuais de tuplas, preservando multiplicidade. O campo full_hits repete a comparação com todas as linhas. Para F1 de respondibilidade o numerador é duas vezes o número de tentativas em itens respondíveis. Para F1 de execução conta duas vezes os acertos de execução. Ambos dividem pela soma de tentativas e perguntas respondíveis. RS(0) e RS(10) seguem o estudo de desenvolvimento e são métricas suplementares. Custos estimados aplicam a tabela histórica de healthbench.score aos tokens registrados. Tempos medem a chamada, com concorrência, sem preparação ou execução local.

## Reprodução com dados locais

Use a versão arquivada do código com os hashes de agent.sha256. Instale requirements-lock.txt conforme o README. O adaptador requer o arquivo público annotated.json de [EHRSQL 2024](https://github.com/glee4810/ehrsql-2024/blob/f9e1aa02160d39e3f8df52bf5c69c5cf2e472499/data/mimic_iv/valid/annotated.json), já preparado no projeto. Uma instalação isolada pode obtê-lo diretamente. Os comandos de preparação e auditoria não usam o modelo.

```bash
source .venv/bin/activate
ref=data/raw/ehrsql/data/mimic_iv/valid/annotated.json
mkdir -p "$(dirname "$ref")"
test -f "$ref" || curl -fsSL https://raw.githubusercontent.com/glee4810/ehrsql-2024/f9e1aa02160d39e3f8df52bf5c69c5cf2e472499/data/mimic_iv/valid/annotated.json -o "$ref"
python -m research.transfer prepare
python -m research.transfer audit
shasum -a 256 runs/transfer-2026-12-19/audit.json
cat experiments/2026-12-19-transfer/audit.sha256
```

Na instalação com as previsões privadas completas, o comando a seguir reavalia localmente os SQLs salvos e compara arquivos, sem acionar o provedor.

```bash
python -m research.transfer_score --replay
diff -qr runs/transfer-2026-12-19/scored runs/transfer-2026-12-19/rescored
```

## Nova geração ou retomada

As sete invocações de run fazem chamadas pagas para os casos pendentes. Use apenas as perguntas públicas e o vocabulário autorizado. O agente envia ao provedor a pergunta, o esquema e o relógio e, nas variantes B a C.3, os candidatos lexicais se presentes. As consultas de referência e os resultados ficam locais. Para repetir com novas gerações, use uma cópia isolada com pasta de execução vazia. Preserve os arquivos originais. Mova os CSVs e o manifesto históricos apenas na cópia isolada antes de congelar outras previsões. Guarde essa repetição separadamente com um novo identificador e protocolo. O arquivo generation.json reúne as configurações de geração dos sete lotes de desenvolvimento, sem depender das pastas privadas.

```bash
for v in a b b1 b2 c1 c2 c3; do
  python -u -m research.transfer run --variant "$v" --workers 16 &
done
wait
python -m research.transfer_score
python -m research.transfer_freeze
python -m research.transfer_tables
```

A opção `--follow` de transfer_score permite acompanhar a escrita atômica das previsões. Uma resposta já armazenada não é gerada de novo ao retomar. O congelamento rejeita lotes incompletos, alterações de configuração ou de previsão e IDs de resposta duplicados. A comparação com os lotes de desenvolvimento desconsidera apenas as impressões digitais das entradas, da auditoria e das versões anteriores do executor. O executor atual é verificado contra o arquivo congelado.


## Registro da avaliação local

A geração usou até 16 trabalhadores por variante. A pontuação local começou com 4, passou para 8 e terminou com 12 trabalhadores. Cada retomada preservou os resultados existentes e conferiu o hash da previsão antes de pular o item. A carga da máquina pode afetar o limite de 60 segundos. As falhas de execução continuam no denominador. O comando de reprodução das tabelas usa os desfechos congelados, sem reexecutar consultas.
