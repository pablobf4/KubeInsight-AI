# Matriz auditada contra o enunciado original

Fonte: [enunciado integral](enunciado.txt). Fonte conferida em 30/10/2026.

**Conclusão: 23 critérios com implementação ou evidência, 6 parciais. Não é possível confirmar atendimento integral.**

Atendido identifica implementação/fundamentação acompanhada das evidências disponíveis; não significa revalidação externa atual nem aprovação do professor. Parcial identifica uma lacuna concreta em relação à redação do enunciado.

Veja [auditoria-rubricas.md](auditoria-rubricas.md) para lacunas e entregáveis, e [fluxo-aplicacao.md](fluxo-aplicacao.md) para o caminho de execução.

| ID | Critério | Estado | Implementação | Limite / constatação |
|---|---|---|---|---|
| R1.1 | Anatomia, arquitetura cognitiva, tipo e maturidade | atendido | `docs/decisoes.md` — Anatomia, planejamento e maturidade | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R1.2 | Planejamento e memória aumentada | atendido | `src/kubeinsight/aplicacao/planejamento.py` — criar_pipeline | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R1.3 | PromptTemplate e ChatPromptTemplate | atendido | `src/kubeinsight/aplicacao/planejamento.py` — preparar_requisicao; aplicacao/integrador.py | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R1.4 | Parser estruturado JSON e erro | parcial | `src/kubeinsight/ui/funcionalidades.py` — renderizar_lotes: validar JSON do plano | JsonOutputParser processa o JSON produzido por regras. A análise final usa saída estruturada do LLM, mas falta demonstrar a chain inicial prompt → modelo → parser JSON. |
| R1.5 | invoke, batch, stream e @chain | atendido | `src/kubeinsight/aplicacao/lotes.py` — executar_lote, acompanhar_lote; planejamento.preparar_imperativamente | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R1.6 | LCEL e composição imperativa | parcial | `src/kubeinsight/aplicacao/planejamento.py` — criar_pipeline e preparar_imperativamente | LCEL e @chain comparam uma preparação determinística, sem executar os mesmos componentes prompt, modelo e parser nos dois estilos. |
| R2.1 | Comparação de orquestradores | atendido | `docs/decisoes.md` — Orquestradores e compatibilidade | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R2.2 | Ferramentas/memória e ReAct initialize_agent | atendido | `src/kubeinsight/aplicacao/react.py` — criar_executor_react | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R2.3 | Sequencial, paralelo e RouterChain | atendido | `src/kubeinsight/aplicacao/lotes.py` — resumir_lote; academia/conceitos.RoteadorConsulta | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R2.4 | API externa real por function calling | atendido | `src/kubeinsight/aplicacao/fabrica.py` — criar_conversa | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R2.5 | PTCF, few-shot e decomposição observável | parcial | `src/kubeinsight/aplicacao/integrador.py` — Conversa._executar: ChatPromptTemplate, PTCF e exemplo | PTCF e orientação por exemplo estão presentes, mas não há conjunto few-shot completo e avaliado para ambiguidades. Ações e parâmetros não substituem toda a evidência pedida. |
| R2.6 | Parsers, memória, FAISS e callbacks | atendido | `src/kubeinsight/infraestrutura/observabilidade.py` — Auditoria; aplicacao/conhecimento.py e planejamento.py | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R3.1 | CoALA, memória curta/longa | atendido | `docs/decisoes.md` — CoALA e ferramentas de memória | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R3.2 | Janela e busca vetorial | parcial | `src/kubeinsight/aplicacao/conhecimento.py` — conversar_sobre_anotacoes e buscar_anotacoes | O caderno combina janela e FAISS, mas a memória vetorial de anotações não participa da recuperação/atualização de contexto do executor principal. |
| R3.3 | Duas ferramentas especializadas de memória | atendido | `docs/decisoes.md` — Mem0 versus Zep | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R3.4 | Chatbot com ConversationBufferMemory | atendido | `src/kubeinsight/aplicacao/conhecimento.py` — conversar_sobre_anotacoes | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R3.5 | Intenção e extração de entidades | atendido | `src/kubeinsight/dominio/consultas.py` — extrair_consulta | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R3.6 | Conversa real multi-turno e decomposição | atendido | `src/kubeinsight/aplicacao/integrador.py` — Conversa.invoke | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R4.1 | Ferramentas hardcoded versus semânticas | atendido | `docs/decisoes.md` — Ferramentas hardcoded e semânticas | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R4.2 | APIs internas/externas no domínio | atendido | `src/kubeinsight/ferramentas/kubernetes.py` — criar_ferramentas_kubernetes | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R4.3 | Text-to-query controlado | atendido | `src/kubeinsight/aplicacao/registros.py` — registrar_investigacao e consultar_registros | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R4.4 | Agente recuperador FAISS existente | atendido | `src/kubeinsight/ferramentas/rag.py` — criar_ferramenta_rag; recuperacao/indice.py | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R4.5 | Falha real de recuperação e correção | atendido | `src/kubeinsight/recuperacao/comparacao.py` — reproduzir_expansao e comparar_recuperacao | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R5.1 | Consistência factual e coerência | parcial | `src/kubeinsight/validacao/analise.py` — validar_analise e VerificadorNLI | A verificação existe e bloqueia campos inconsistentes; o NLI compara fatos renderizados de campos controlados, e a coerência é restrita a entidade/atributo/momento. Não há demonstração ampla entre resposta gerada e evidência. |
| R5.2 | Agente único RAG/SQL/API sob executor | atendido | `src/kubeinsight/aplicacao/integrador.py` — Conversa._executar | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R5.3 | create_openai_tools_agent e AgentExecutor | atendido | `src/kubeinsight/aplicacao/integrador.py` — create_openai_tools_agent e AgentExecutor | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R5.4 | RunnableWithMessageHistory | atendido | `src/kubeinsight/aplicacao/integrador.py` — Conversa.__init__: RunnableWithMessageHistory | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R5.5 | Streamlit com agente completo | atendido | `src/kubeinsight/ui/web.py` — main e conectar | Implementação ou fundamentação presente; os limites e a origem das evidências são mantidos. |
| R5.6 | LangSmith qualidade e trajetória | parcial | `src/kubeinsight/academia/execucao.py` — executar_avaliacao; scripts/avaliar_langsmith.py | Há script e experimento real anterior com seis casos. O registro LangSmith é anterior à aplicação integrada atual e não identifica a revisão final auditada. |

Os comentários [R…] no código indicam associação a um critério; não certificam seu atendimento isoladamente.
