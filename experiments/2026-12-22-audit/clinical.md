# CR-2 · revisão clínica dirigida da RQ3

Segunda coorte, sem respostas humanas. Versão de 22/12/2026. Preservar a coorte CR-1 de 66 itens. Reutilizar o instrumento CR-1, seu [manual neutro](../2026-12-20-clinical-review/avaliador.md), treinamento sintético e [regras de independência e adjudicação](../2026-12-20-clinical-review/protocol.md). A identificação CR-1 no formulário informa o instrumento. O arquivo de alocação, a seleção e as análises são exclusivos da CR-2.

## Seleção antes da coleta

Estimar a concordância entre dois leitores sobre a adequação dos SQLs de R1, segundo a intenção da pergunta. Em cada esquema, selecionar 10 divergências estritas entre três acertos e cinco entre falhas posteriores. Para cada estrato selecionar o mesmo número de controles com concordância integral nas oito cópias. Excluir todos os itens CR-1. Ordenar os códigos por SHA-256 de `cr2|código` e tomar os primeiros de cada estrato. Total de 90 itens, 45 controles e 45 divergências. Elegibilidade e seleção dependem apenas do R1 original e da estabilidade de EX. Não selecionar pela persistência nas novas cópias. Sem estimativa populacional, sem substituições e sem ajustar a amostra após as leituras.

## Coleta e análise

1. A coordenação documenta em local restrito a decisão institucional sobre o estudo e a participação de avaliadores, consentimento quando aplicável, permissões de uso, canal autorizado, retenção e conflitos. Até lá manter todos os pacotes locais, sem circulação. Os arquivos não são criptografados. Conferir a ocultação de identificadores antes de distribuir. Se houver exposição indevida, suspender a distribuição e versionar a correção.
2. Dois profissionais independentes com experiência clínica e leitura de SQL, sem acesso aos rótulos, recebem individualmente apenas o ZIP atribuído. Separar a chave dos formulários. Cada leitor interpreta a pergunta antes de ver as duas consultas, depois classifica cada lado. Guardar datas, exposição, desvios e hashes. Não revelar resultados, origem nem composição. A sintaxe pode sugerir a origem.
3. Congelar as duas devoluções completas, alinhar A/B pela chave e calcular concordância bruta e kappa de Cohen nas cinco classes da CR-1 antes de desempatar. Informar por estrato e repetir sem exposições. Representar como zero células ausentes. Kappa indefinido se a concordância esperada for um. Analisar separadamente ambiguidade e adequação de cada lado. Leituras diferentes podem ser defensáveis. Registrar justificativas e indeterminação.
4. Encaminhar desacordo, incerteza, baixa confiança ou exposição a um terceiro leitor independente com nova alocação cega. Usar dois votos concordantes sem exposição, senão manter sem consenso. Preservar relatos incompletos sem imputação. Registrar substituição de leitor antes da análise.
5. Depois de congelar esses votos, a coordenação entrega a cada leitor inicial apenas seu CSV de plausibilidade e o [roteiro](plausibility.md), junto de seu próprio formulário. Cada divergência recebe a primeira intervenção estrita segundo a ordem RSQ-1. Os controles recebem as mesmas intervenções, com a mesma frequência no estrato, sem identificar os pares. Avaliar plausibilidade separadamente, sem revelar saídas. Conservar os dois pareceres, calcular concordância bruta e kappa nas três categorias. Em desacordo pedir uma terceira avaliação cega e usar a maioria ou indicar ausência de consenso. Nenhuma revisão de cenário altera o voto sobre a consulta. A plausibilidade do mecanismo não demonstra a validade de cada linha alterada.
6. Relatar apenas totais revisados, desagregando referência inadequada, candidata inadequada, ambas adequadas, nenhuma adequada ou incerteza, com ambiguidade, exposição, plausibilidade e ausência de consenso separadas. Não recalcular EX nem alegar validação para uso clínico.

## Comandos locais

Gerar em destino inédito. Os comandos após a preparação exigem devoluções reais. Se não houver pendências omitir a opção `--r3`. O fechamento valida os votos de SQL. A conferência dos CSVs de plausibilidade e a eventual terceira leitura de cenário são etapas manuais posteriores.

```bash
umask 077
p=.venv/bin/python
folder=runs/clinical-review-cr2-20261222
"$p" -m research.audit_review prepare --out "$folder"
"$p" -m research.audit_review compare --folder "$folder" \
  --r1 "$folder/returns/R1.json" --r2 "$folder/returns/R2.json" --out "$folder/analysis"
"$p" -m research.audit_review close --analysis "$folder/analysis" \
  --r3 "$folder/returns/R3.json" --out "$folder/closed"
```
