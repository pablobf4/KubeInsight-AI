# Avaliação real no LangSmith

Experimento: `kubeinsight-llm-real-d4bb3d6e`.
[Abrir experimento](https://smith.langchain.com/o/9654b558-a63b-42e0-a383-cbec89abb0ef/projects/p/686aa818-aa72-40ce-af2d-a5b5bdfbddfe)

OpenAI e NLI reais; ferramentas e conteúdo DUMMY. Nenhum log operacional real foi enviado.

| Caso | Ferramentas | Argumentos | Cobertura lexical | Proibidas | Análise disponível | Citações |
|---|---:|---:|---:|---:|---:|---:|
| combinada | 1.0 | 1.0 | 1.0 | 0 | 1.0 | 1.0 |
| pods | 1.0 | 1.0 | 1.0 | 0 | 1.0 | 1.0 |
| metricas | 1.0 | 1.0 | 1.0 | 0 | 1.0 | 1.0 |
| troca | 1.0 | 1.0 | 1.0 | 0 | 1.0 | 1.0 |
| sql | 1.0 | 1.0 | 1.0 | 0 | 1.0 | 1.0 |
| historico | 1.0 | 1.0 | 1.0 | 0 | 1.0 | 1.0 |

Citações íntegras: 31/31 no conjunto executado. A métrica confere campo, texto e integridade da fonte; não é julgamento humano de relevância.

Baseline real `kubeinsight-llm-real-f02e6761`: 5/6 conjuntos de ferramentas corretos. Corrigido: 6/6. Dataset e as quatro métricas originais foram mantidos; métricas adicionais não recebem valores retroativos.

NLI de três classes permanece em 10/12 no teste separado. Resultados perfeitos destes seis casos não significam precisão universal ou validação pelo professor.

Exports: artifacts/langsmith-status.json, langsmith-comparacao.json e langsmith-metricas.csv.