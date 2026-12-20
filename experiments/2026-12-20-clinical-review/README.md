# Revisão clínica independente · CR-1

**Trabalho futuro, sem pareceres humanos.** A coleta foi adiada. Os cadernos e a amostra original ficam preservados. A [avaliação computacional de robustez](../2026-12-20-robustness/README.md) não altera este protocolo nem substitui a avaliação clínica.

[Protocolo da coordenação](protocol.md) · [Instruções para o avaliador](avaliador.md) · [Auditoria técnica de origem](../../docs/revisao-semantica.md)

## Distribuição restrita

A coordenação deve guardar o material em `runs/clinical-review-2026-12-20/`. Os dois leitores julgam os mesmos 66 pares em ordens diferentes. Antes de enviar, confirmar autorização institucional, termos de acesso e independência. Os ZIPs são arquivos comuns, sem senha. Usar canal privado autorizado. Não compartilhar o diretório inteiro, a chave, o artigo ou o protocolo de coordenação com os avaliadores durante a coleta.

| Destino | Arquivo | Conteúdo |
|---|---|---|
| Primeiro leitor | `R1.zip` | `instrucoes.txt`, `treino.html` fictício e `avaliacao.html` individual |
| Segundo leitor | `R2.zip` | Mesmos componentes, outro caderno |
| Coordenação | `PRIVATE-key.json` e originais HTML | Correspondência de IDs e posições, estratos e hashes |
| Terceiro leitor, se necessário | `third/R3.zip` gerado após a leitura independente | Apenas os casos encaminhados e o treino |

Cada leitor extrai o ZIP em uma pasta privada, abre os HTMLs localmente em navegador atualizado com JavaScript e devolve somente o JSON final da avaliação. Não há conta, rede, telemetria ou salvamento automático. Salvar progresso gera JSON local. Para retomar, abrir o mesmo caderno e carregar esse arquivo. Os textos livres podem conter conteúdo sensível. Não usar o Git para coletar respostas.

## Gerar os cadernos

Na raiz, o treino usa somente a biblioteca padrão do Python. Para inspecionar um exemplo fictício sem acesso aos dados, abra `runs/treino-cr1/treino.html` após executar o primeiro comando. Os testes de desenvolvimento usam o ambiente de D.1.

```bash
python3 -m research.clinical_review demo --out runs/treino-cr1
.venv/bin/python -m pytest -q tests/test_clinical_review.py
```

Para uma nova distribuição, restaure as entradas privadas da [auditoria semântica](../2026-12-19-semantic/README.md), os bancos, as previsões de D.1 e os avaliadores de origem. O [gerador](../../research/clinical_review.py) valida as fontes e extrai o esquema em leitura. Não precisa de chave do modelo. O diretório deve ser inédito. Não substitua os pacotes já distribuídos.

```bash
umask 077
py=.venv/bin/python
folder=runs/clinical-review-2026-12-20
"$py" -m research.clinical_review prepare --out "$folder"
```

A seleção é reproduzível pelo manifesto de origem. Cada emissão cria nova alocação aleatória. Arquivar a chave e os originais exatos, verificar as somas e manter cópia de segurança restrita. Os arquivos HTML e ZIP não são publicados. As substituições por P1 e a formatação são apenas para leitura. Os SQLs não devem ser executados a partir dos formulários.

## Depois da coleta

**Não executar como evidência antes de receber os dois pareceres completos.** Arquivar os JSON originais, conferir o código do caderno e registrar a data e a identidade do remetente separadamente. Nos exemplos, os nomes `R1.json` e `R2.json` indicam cópias restritas das devoluções finais. O código identifica o pacote internamente. Não aceita outro caderno pelo simples fato de o arquivo ter sido renomeado.

```bash
py=.venv/bin/python
folder=runs/clinical-review-2026-12-20
analysis=runs/clinical-agreement-cr1
"$py" -m research.clinical_agreement compare --folder "$folder" \
  --r1 "$folder/returns/R1.json" --r2 "$folder/returns/R2.json" --out "$analysis"
```

O [comparador](../../research/clinical_agreement.py) rejeita chaves repetidas, rascunhos e formulários incompletos. Após alinhar os lados pela chave, gera `PRIVATE-reviews.json` e `PRIVATE-agreement.json`. Conferir e preservar as respostas e a concordância inicial antes de acessar a adjudicação. Os campos `primary`, `without_exposure` e `by_group` trazem a matriz de contagens, o número de pares, a fração de concordância e o kappa nominal. `pending` registra os motivos dos encaminhamentos.

Quando houver encaminhamentos, entregar somente `third/R3.zip` ao terceiro leitor. Arquivar a devolução e então executar o comando abaixo. Remover a opção `--r3` e seu argumento se `pending` estiver vazio.

```bash
"$py" -m research.clinical_agreement close --analysis "$analysis" \
  --r3 "$folder/returns/R3.json" --out runs/clinical-close-cr1
```

O arquivo restrito `PRIVATE-final.json` registra a classificação final por voto e os casos sem consenso. O sistema não confirma identidade, autenticidade ou independência de quem preencheu. Essas verificações cabem à coordenação. Não transformar os resultados em correções de EX. Acompanhamento, desvios e divulgação seguem o [protocolo](protocol.md).
