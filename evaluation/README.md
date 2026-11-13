# Protocolo de avaliação

`casos_regressao_v1.json` cobre os 19 cenários mínimos e aponta para regressões
executáveis. As fixtures são construídas no teste ou em `kubeinsight.demo`, sempre
DUMMY. O arquivo `artifacts/testes-offline.json` registra cada teste executado.

`trajetorias_v1.json` contém entradas, ferramentas, entidades/argumentos, fatos
e conclusões proibidas para o mesmo núcleo conversacional. As consultas são
independentes: compara-se multiconjunto de nomes e argumentos, sem exigir ordem.
Cobertura lexical do relatório é métrica auxiliar, não precisão semântica.

`nli_v1.json` tem 6 pares de calibração e 12 de teste, disjuntos por texto exato.
Rótulos são manuais de desenvolvimento, sem revisão independente; pares são
curtos, em português e sintéticos. A amostra não representa distribuição de
produção. Limiar .90 e contradição máxima .05 foram congelados antes da execução
do teste; os escores da calibração são inspeção inicial, não ajuste validado.
Calibração ampliada com rótulos revisados permanece pendente. Nenhum limiar foi
reduzido para aprovar um exemplo.

Matriz de confusão: linhas=ground truth manual, colunas=argmax do NLI.
Falso suporte: aprovado pelos limiares e rótulo negativo / total de negativos.
Falso bloqueio: não aprovado e rótulo positivo / total de positivos. Falha técnica
é registrada separadamente, sem virar classe neutra nem acerto de bloqueio.
As métricas foram medidas diretamente, não por avaliador LLM.

`scripts/comparar_baseline.py` reaplica cinco casos adversariais à implementação
original preservada e à corrigida com NLI simulado favorável. Mede contrato e
guarda determinística. Não compara LLMs e não é resultado de LangSmith.

`scripts/validar_integracoes.py` testa NLI real CPU, limites, índice existente,
migração sem embeddings e SQLite. Kubernetes real é GET com contexto explícito.
`scripts/comparar_recuperacao.py` prepara a comparação original top-3 sem expansão
com o conteúdo-alvo original. Sem a chave, recall/relevância real ficam pendentes.
O score é distância L2, não probabilidade. A saída histórica de 04b está no baseline
com identificação clara de que não foi reexecutada nesta etapa.

`scripts/avaliar_langsmith.py --llm-real` envia somente o dataset dummy, executa
o experimento com OpenAI/ferramentas dummy e NLI local e exporta as métricas.
Falta de chave registra status bloqueado. Um experimento sem `--llm-real` precisa
ser rotulado como orquestração determinística dummy; não comprova seleção por LLM.
Traces reais do integrador não são enviados automaticamente ao serviço externo.

Pendências de medição: recall/relevância com ground truth ampliado; cobertura
semântica independente; acerto de seleção por LLM real; precisão de citações em
amostra real revisada; latência/tokens/custo de geração real; comparação LangSmith
baseline/corrigido. O baseline original não tem memória equivalente: não inventar
uma comparação de multi-turno que ele não executou.
