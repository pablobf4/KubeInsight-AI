# Decisões técnicas e evolução cognitiva

## Anatomia, planejamento e maturidade [R1.1, R1.2]

No domínio deste projeto, a arquitetura é **híbrida**: o agente reage a pedidos
e observações das ferramentas, enquanto etapas deliberativas explícitas validam
escopo, decompõem intenções e selecionam evidências antes de apresentar a resposta.
O LLM padrão é configurado como `gpt-4o-mini`; a system message restringe a atuação
a consultas e evidências. Kubernetes, SQL e FAISS são ferramentas; SQLite guarda
episódios e entidades; o índice histórico é conhecimento externo. O modo DUMMY
substitui modelo e fontes para reproduzir contratos sem acesso externo.

A maturidade atual é um MVP assistivo integrado e avaliado parcialmente. O alvo
acadêmico é um agente avaliável de ponta a ponta, com demonstrações reproduzíveis
e limites justificados; isso não equivale a um operador autônomo de produção.
As lacunas da versão atual constam em `docs/auditoria-rubricas.md`.

O desenho pedagógico da chain inicial é prompt → modelo → parser, sem escolha
autônoma de ferramentas nem memória entre chamadas. Na versão atual, a preparação
da consulta é determinística; a demonstração completa dessa chain nos dois estilos
continua parcial, como detalhado ao final deste documento. O agente final recebe
uma consulta tipada, decompõe intenções (pods, métricas, histórico, investigações),
seleciona ferramentas sob AgentExecutor e observa os retornos. A síntese escolhe
campos de evidência e a validação decide o que pode entrar na resposta. A memória
carrega contexto de sessão; códigos/limites restringem a autonomia.

É um agente assistivo de consulta com autonomia limitada e supervisão humana,
não um operador autônomo de remediação. A maturidade demonstrada localmente é
de protótipo integrado com controles e medições; faltam validação ampliada de
domínio e avaliação do professor. Há evidências reais anteriores em `artifacts/`,
mas elas não são novas execuções da versão auditada. Não se apresenta
como pronto para produção nem se atribui percentual universal de precisão.

Planejamento hierárquico implementado: validar escopo → reconhecer intenções →
consultas independentes → catálogo → seleção → verificação → apresentação.
As primeiras etapas são regras tipadas; seleção de ferramentas no modo real é
do modelo. Não há planejador HTN nem busca de planos. Ordem de consultas só deve
ser avaliada quando uma consome o resultado de outra. Não há essa dependência
entre pods, métricas, FAISS e SQLite neste integrador.

Para a exigência pedagógica de chain-of-thought, a instrumentação registra ações,
observações, dependências e justificativas resumidas. Não solicita, exibe nem
alega acesso ao pensamento interno privado do modelo. PTCF e few-shot estão na
evolução dos templates; exemplos são instruções de formato, não evidências.

## Orquestradores e compatibilidade [R2.1]

| Alternativa | Autonomia/controle | Abstração/modularidade | Decisão aplicada |
|---|---|---|---|
| LangChain/classic | Loop de ferramentas com budgets; composição LCEL | Modelos, ferramentas, parsers e callbacks intercambiáveis | Adotado: reaproveita projeto e construtos exigidos |
| LangGraph | Transições e persistência explícitas por grafo | Checkpointers e stores para estados e dados duráveis | Adequado a evolução; migração agora não cobre APIs explícitas da rubrica |
| Semantic Kernel | Function calling sobre funções/plugins e filtros | Integração em ecossistemas C#, Python e Java | Alternativa modular; troca de framework não resolve proveniência |

Essa comparação é análise de arquitetura, não benchmark executado. Fontes:
[LangChain OSS](https://www.langchain.com/oss-overview),
[persistência LangGraph](https://github.com/langchain-ai/docs/blob/main/src/oss/langgraph/persistence.mdx),
[Semantic Kernel](https://learn.microsoft.com/en-us/semantic-kernel/overview).

As APIs pedidas (`initialize_agent`, `RouterChain`, `ConversationBufferMemory`,
`create_openai_tools_agent`, `AgentExecutor`) estão em langchain-classic 1.0.8.
`RunnableWithMessageHistory` está em langchain-core 1.7.0, também com aviso de
depreciação neste ambiente. Foram mantidas e executadas, sem suprimir avisos nem
trocar nomes silenciosamente. Não foi necessário ambiente legado separado.
[Executor](https://reference.langchain.com/python/langchain-classic/agents/openai_tools/base/create_openai_tools_agent),
[ReAct](https://reference.langchain.com/python/langchain-classic/agents/initialize/initialize_agent),
[RouterChain](https://reference.langchain.com/python/langchain-classic/chains/router/base/RouterChain).

## CoALA e ferramentas de memória [R3.1, R3.3]

| Tipo no domínio | Implementação | Limite |
|---|---|---|
| Curta / contexto de trabalho | ConversationBufferMemory na evolução; RunnableWithMessageHistory no final | Janela limitada e respostas resumidas |
| Episódica | Interações e escopo em SQLite próprio; investigações separadas | Histórico não vira causalidade confirmada |
| Semântica | Busca FAISS histórica e exemplo vetorial de definições | Log histórico não substitui conversa |
| Procedural | Regras de validação, contratos e guia operacional versionados | Não é memória procedural aprendida automaticamente |

| Ferramenta especializada | Arquitetura/uso documentado | Adoção |
|---|---|---|
| Mem0 | Extrai memórias de mensagens, add/search e escopo de usuário/agente | Não adotada: extração automática precisa distinguir hipótese de fato e acrescenta infraestrutura |
| Zep | Grafo temporal de entidades/relações e recuperação contextual | Não adotada: temporalidade é útil, mas domínio pequeno e controle por ocorrência exigem validação própria |

Análise documental, sem teste dessas duas ferramentas. A implementação adotada
é SQLite + histórico LangChain + FAISS, por inspeção simples, persistência local
e preservação dos construtos acadêmicos. Fontes:
[Mem0](https://github.com/mem0ai/mem0/blob/main/docs/core-concepts/how-it-works.mdx),
[Zep v2, conceitos](https://help.getzep.com/v2/concepts). A versão da documentação
é identificada para não apresentar APIs v2 como a versão atual universal.

## Ferramentas hardcoded e semânticas [R4.1, R4.2, R4.3]

| Nome | Contrato e lógica | Papel do modelo |
|---|---|---|
| consultar_pods | serviço validado → label selector → GET | Escolher necessidade; não inventar estado |
| consultar_metricas | GET metrics.k8s.io → conversão tipada | Escolher consulta, não converter unidades livremente |
| consultar_investigacoes | filtro tipado → SQL template parametrizado, origem/período | Seleção de ferramenta; sem SQL livre |
| buscar_erros_historicos | embedding de consulta → FAISS L2 → filtro e expansão por chave | Formular pergunta relevante; distância não prova suporte |
| seleção da análise | JSON Schema estrito de fonte/campo | Selecionar evidências, sem escrever IDs ou citações |

Text-to-query implementado é tradução por intenção/vocabulário configurado a
Consulta tipada e SQL por template. Não é geração arbitrária de consultas nem
acesso universal a qualquer tabela. A aplicação/ambiente do SQLite legado não
podem ser inferidos. Expressões fora da gramática pedem esclarecimento.

## Evidência, NLI e utilidade

Registro, conteúdo, chunk, fonte da execução, timestamp de ocorrência e instante
de consulta têm papéis distintos. A chave histórica usa origem/aplicação/ambiente/
ID/timestamp. O catálogo de origem liga 1.618 referências a 393 registros completos.
Fragmentos v1 são rotulados; não há recuperação por adivinhação de texto ausente.

O modelo seleciona campos; Python renderiza texto e referência. Esse desenho
elimina a classe de erro “123570 é a mensagem de outro registro” na saída livre,
porque texto livre/identificadores não entram no contrato factual. O NLI verifica
uma formulação controlada do campo, frequentemente idêntica à premissa. Isso
não demonstra generalização a análises livres e não garante relevância à pergunta.
Busca sem cutoff calibrado pode recuperar vizinhos irrelevantes; um filtro lexical
conservador impede candidatos sem âncoras temáticas ou com HTTP diferente do pedido
de integrar a síntese. Candidatos continuam visíveis como recuperação não confirmada.
Esse filtro pode bloquear paráfrases e não comprova relevância semântica. A seleção semântica e
recall no domínio ainda precisam de avaliação ampliada. A comparação de recuperação
está disponível na área Recuperação e índice da aplicação.

Coerência implementada: bloquear valores diferentes para o mesmo atributo,
entidade, escopo e momento; deduplicar a seleção. Não compara registros/pods/
instantes diferentes como contradições. Não demonstra coerência lógica geral.

NLI usa commit e rótulos da configuração, CPU, sem truncar. O par completo,
incluindo especiais, é medido antes de inferir. Testes reais em 511/512/513 tokens
confirmaram inferência abaixo/no limite e recusa acima. As entradas artificiais
de limite não são exemplos semânticos de qualidade. O
[modelo multilingual](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-mnli-xnli)
não foi treinado especificamente em logs deste domínio. Os limiares .90/.05 foram
mantidos congelados; a amostra de calibração é pequena e não os certifica.

## LangSmith, privacidade e entrega

O script usa Client.create_dataset/create_examples/evaluate e exporta métricas.
Somente fixtures dummy entram no upload. Existem experimentos históricos exportados
em `artifacts/langsmith-status.json`; não houve nova publicação nesta auditoria.
A medição local não
recebe o nome de relatório LangSmith. Fontes:
[create_examples](https://reference.langchain.com/python/langsmith/client/Client/create_examples),
[evaluate](https://reference.langchain.com/python/langsmith/client/Client/evaluate).

Streamlit foi implementado porque R5.5 tem item próprio apesar de a narrativa
chamá-lo opcional. A matriz foi conferida com o enunciado agora preservado em
`docs/enunciado.txt`. Cumprimento técnico local não garante nota nem validação do professor.

## Ranking de mensagens por ocorrência [R4.5]

Atualização de recuperação em 04/11/2026 [R4.5]: o ranking final passou a
priorizar mensagens vinculadas às ocorrências dos candidatos vetoriais. Isso
resolve a separação entre contexto HTTP e mensagem no caso de autenticação
sem fixar IDs na lógica de produção. A implementação fica em
`src/kubeinsight/recuperacao/ranking.py` e é compartilhada pela ferramenta do
chat e pelo comparador. Top-3 vetorial, ranking final e expansão permanecem
medições distintas; distâncias não são copiadas do contexto para a mensagem.
A evidência nova fica em `artifacts/recuperacao-comparacao-atual.json`; o
experimento anterior foi preservado. O ganho observado em dois exemplos não
certifica precisão/recall no domínio completo.

## Composição adotada e limite da chain inicial [R1.4, R1.5, R1.6]

LCEL é o padrão para etapas independentes com contrato Runnable, como preparação
de consulta e lotes. Facilita `invoke`, `batch`, `stream` e propagação de callbacks.
O controle imperativo é usado onde uma falha deve interromper explicitamente a
sequência de validação e publicação. A função `@chain` fornece a comparação da
preparação tipada nos dois estilos.

Na versão atual, essa comparação serializa uma consulta extraída por regras.
Não executa o mesmo pipeline prompt → LLM → JsonOutputParser nos dois estilos.
Embora exista saída estruturada real na análise final, a demonstração mínima
da fase 1 ainda precisa ser completada. Isso está marcado como parcial na matriz.
