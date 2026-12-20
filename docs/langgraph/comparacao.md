# ReAct e Plan-and-Execute na investigação Kubernetes

## Decisão

Para consultas de escopo fechado com leituras independentes, recomendo Plan-and-Execute.
No conjunto local, manteve a cobertura com 57,3% menos tokens estimados de entrada e
latência mediana 16,7% menor. Para investigações em que uma observação define o próximo passo,
manteria ReAct. Os casos atuais não medem essa vantagem potencial.

O [ReAct](../../src/kubeinsight/grafos/react.py) alterna modelo e ToolNode até o modelo encerrar.
O [planejador](../../src/kubeinsight/grafos/plan_execute.py) pede ao modelo todas as ações de uma vez.
O grafo valida nomes, duplicidade, schemas e limite antes da primeira leitura. Executa um passo por
nó, na ordem proposta. A proteção existente confere o recorte de cada ação antes de consultar a fonte.
Se a fonte falhar, as outras leituras independentes continuam. Não há replanejamento automático.
Um pedido com mais ferramentas que o limite de passos é recusado integralmente.

## Experimento de 14/12/2026

Na raiz, com o ambiente da [segunda entrega](plano.md) ativo, execute
`python scripts/comparar_grafos.py`. O script regrava o [registro por execução](../../artifacts/langgraph/1.6/comparacao.json).
Para uso interativo, escolha **LangGraph (Plan-and-Execute)** no Streamlit ou defina
`$env:KUBEINSIGHT_AGENT = "plan_execute"` no PowerShell. O plano aparece nos dados técnicos.

Foram quatro rodadas dos [seis casos DUMMY](../../evaluation/trajetorias_v1.json) por estratégia,
com bancos separados, sessões novas e ordem alternada. Uma consulta de aquecimento por estratégia
ficou fora dos cálculos. O cronômetro cobre a chamada completa da conversa, incluindo SQLite.

| Medida | ReAct | Plan-and-Execute |
|---|---:|---:|
| Trajetórias com ferramentas e argumentos esperados, sem falhas | 24/24 | 24/24 |
| Fatos esperados presentes na visão estruturada | 36/36 | 36/36 |
| Leituras registradas na trajetória | 36 | 36 |
| Tokens de entrada estimados no conjunto | 30.596 | 13.072 |
| Latência mediana local | 46,14 ms | 38,44 ms |
| Sínteses inconclusivas | 24/24 | 24/24 |

O modelo DUMMY emite todas as chamadas no primeiro turno. ReAct ainda envia os retornos ao
modelo para encerrar, enquanto o plano termina ao esgotar a lista. A auditoria usa cl100k_base
local com margem estimada. O modelo simulado não reproduz o custo dos schemas de um provedor.
Não há medição de faturamento ou de tokens de saída. Os tempos variaram entre rodadas.

O avaliador busca os fatos por correspondência textual na visão estruturada. O NLI estava
desativado e nenhuma afirmação foi validada. Por isso, o contador zerado de conclusões proibidas
não permite inferir qualidade diagnóstica. Antes de mudar o padrão, repetir com modelo e
verificador reais, testar dependência entre ações e medir falhas de planejamento e latência de rede.
