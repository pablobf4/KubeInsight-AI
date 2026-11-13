# Roteiro completo de defesa em vídeo — KubeInsight AI

Apresentador: Pablo Caricio de Barros. Preparado em 04/11/2026.
O professor não informou limite de duração. Sugestão para o ensaio completo: **40–50 minutos**.
As falas são apoio, não respostas prontas para substituir execuções. Digite as
perguntas e observe os resultados reais durante a gravação, como pede o enunciado.

O roteiro cobre os **29 critérios**. Cobertura na apresentação não equivale a
atendimento integral: as seis ressalvas da matriz são explicitadas no capítulo 12.

## Preparação antes de gravar

- Capture tela e webcam ao mesmo tempo. Teste áudio, iluminação e tamanho da fonte.
- Deixe `.env`, kubeconfig e credenciais fechados. Revise previamente os trechos de logs que pretende exibir.
- Confira Kubernetes, namespace, índice histórico, modelo NLI local e acesso ao LangSmith antes da gravação.
- Faça um ensaio com o serviço `auth`, usado neste roteiro, ou substitua-o por outro serviço cadastrado e acessível.
- Use **modo real** para a demonstração obrigatória da API. Identifique claramente qualquer exemplo DUMMY.
- Prepare uma sessão nova. A pergunta com “dele” precisa vir logo depois da que define o serviço.
- O PDF existente é anterior às mudanças recentes: sincronize o relatório com a versão apresentada antes da submissão.

Na raiz do projeto, inicie:

```powershell
.\scripts\iniciar.ps1 -Modo real -Web
```

No `.env` local, confirme estas opções sem filmar as chaves:

```dotenv
LANGSMITH_TRACING=true
LANGSMITH_PROJECT=kubeinsight-app
LANGSMITH_EVALUATION=true
LANGSMITH_DATASET=kubeinsight-app-uso
```

Reinicie após alterar a configuração. Modelo e embeddings reais podem consumir
a conta configurada. Este roteiro não executa esses serviços por você.

Deixe no editor as abas dos arquivos citados nos capítulos. Mostre funções
específicas, sem ler cada linha nem rolar todos os arquivos da árvore.

## Ordem da gravação

| Capítulo | Tempo sugerido | Tela | Objetivo |
|---|---:|---|---|
| 1. Problema e proposta | 2 min | Aplicação | Contextualizar o projeto |
| 2. Demonstração principal | 5 min | Chat e auditoria | API real, fontes combinadas e memória |
| 3. Caminho no código e arquitetura | 5 min | Editor | Interface, fábrica, executor e decisões fase a fase |
| 4. Chain, templates e composições | 4 min | Editor e Várias consultas | PromptTemplate, ChatPromptTemplate, JSON, LCEL, @chain, batch e stream |
| 5. Agente e ferramentas | 5 min | Editor e chat | @tool, contratos, function calling, ReAct e prompts |
| 6. Memória | 4 min | Editor e Minhas anotações | Histórico, janela, persistência e busca vetorial |
| 7. RAG | 4 min | Busca e índice | Índice existente e falha de recuperação |
| 8. SQL e contratos | 2 min | Editor e registros locais | Text-to-query e parâmetros |
| 9. Validação | 4 min | Editor, auditoria e testes | NLI, integridade e bloqueios |
| 10. LangSmith | 4 min | LangSmith e avaliações | Traces, feedbacks, datasets e experimentos |
| 11. Testes e reprodução | 2 min | Terminal e evidências | Como verificar o projeto |
| 12. Limites e encerramento | 2 min | Mapa de rubricas | Evidências e pendências |

Referência: 43 minutos, mais esperas e transições. São tempos de ensaio, não
exigências do professor. Há uma sugestão de versão reduzida ao final.

## Capítulo 1 — Problema e proposta

**Tela:** página inicial, antes da primeira pergunta.

**Fala sugerida:**

> Eu sou Pablo Caricio de Barros e este é o KubeInsight AI. Ele apoia a investigação de serviços em Kubernetes, reunindo estado de pods, métricas, erros históricos e investigações registradas. A proposta é consultar essas fontes em linguagem natural e apresentar o que foi observado, com referências e limites claros.
>
> O assistente faz consultas; não reinicia serviços nem aplica correções no cluster. Primeiro vou mostrar o uso real e depois acompanhar a pergunta no código, passando por ferramentas, memória, recuperação, validação e avaliação.

Explique os componentes: modelo de chat, system message, ferramentas Kubernetes/
FAISS/SQLite, histórico persistido, NLI, Streamlit e LangSmith.
A classificação documentada é **arquitetura híbrida**, com autonomia limitada:
o modelo decide dentro de um recorte delimitado por regras. A maturidade é de
MVP assistivo integrado, com avaliação parcial; não de operação autônoma validada em produção.

**Transição:** “Vou começar com uma investigação acontecendo na aplicação.”

## Capítulo 2 — Agente funcionando, API real e memória

**Navegação:** Conversar → ative **Opções avançadas** → deixe **Ferramenta avançada
= Nenhuma** e **Estratégia de execução = Function calling**. Uma ferramenta avançada
selecionada pode manter outra tela aberta mesmo ao escolher Conversar.
Em **Conexão e sessão**, mostre o modo e o namespace, sem abrir credenciais.

### Primeira pergunta: fontes combinadas

```text
Consulte os pods do auth em Homolog, os erros históricos de login e as investigações registradas para auth.
```

**Enquanto espera:**

> Essa pergunta reúne fontes diferentes. O estado dos pods vem da API Kubernetes, o histórico é recuperado na base FAISS e as investigações vêm do SQLite. Vou conferir a trajetória para identificar o que o agente realmente chamou.

**Depois da resposta:**

1. Comente o resumo observado, sem prometer que haverá erro ou que o serviço estará saudável.
2. Ative **Ver registros completos e detalhes da consulta**.
3. Abra **Verificação e auditoria técnica**.
4. Mostre `modo`, `escopo`, `roteamento`, `trajetoria` e `consultas_faltantes`.
5. Identifique `consultar_pods`, os argumentos e o retorno da API da mesma execução.
6. Confira se `buscar_erros_historicos` e `consultar_investigacoes` foram chamadas.
7. Diferencie horário da coleta atual e data do registro histórico.

**Fala sugerida:**

> Aqui aparecem o nome da ferramenta, os argumentos e o estado da chamada. O ambiente do histórico é explícito. Um registro antigo não comprova uma falha atual, e um pod Running ou Ready não comprova que todo o fluxo de negócio funciona.

Se uma fonte falhar, apresente o resultado parcial e seu motivo. Retorno vazio
não significa ausência de problemas. Para demonstrar a exigência de API real,
é necessário mostrar uma leitura real funcionando.

### Segunda pergunta: continuação na mesma sessão

```text
e as métricas dele?
```

Mostre `auth` no escopo e a chamada `consultar_metricas`.

> Eu não repeti o serviço. O sistema recuperou o escopo confirmado e interpretou “dele” como referência ao serviço anterior. Houve uma nova consulta de métricas, em vez de repetir a resposta anterior.

Se a API de métricas não estiver disponível, diferencie resolução correta de
contexto de sucesso da leitura: são evidências distintas.

### Terceira pergunta: isolamento

Clique **Nova conversa** e repita `e as métricas dele?`. Mostre o pedido de esclarecimento.

> Na nova sessão, o sistema não deve adivinhar o serviço. Esse comportamento demonstra isolamento do contexto e tratamento de ambiguidade.

**Cuidado com a escolha da demonstração:** consultas gerais, como “Existe erro em
algum pod hoje?”, têm um caminho coordenado por regras, sem chamar o LLM. Use a
pergunta de um serviço específico para demonstrar escolha de ferramentas pelo agente.

**Transição:** “Agora vou mostrar como o código executou esse fluxo.”

## Capítulo 3 — A trajetória da pergunta no código

Abra os trechos nesta ordem:

| Arquivo/função | O que apontar |
|---|---|
| `src/kubeinsight/ui/web.py` — `main` | `chat_input` e `conversa.invoke` |
| `src/kubeinsight/aplicacao/fabrica.py` — `criar_conversa` | Dependências real/demo, modelo, ferramentas e NLI |
| `src/kubeinsight/aplicacao/integrador.py` — `Conversa.__init__` | `RunnableWithMessageHistory` |
| `Conversa.invoke` e `_consultar` | Trace, sessão, escopo e preparação |
| `Conversa._executar` | Roteador, ferramentas protegidas, agente e executor |
| Final de `_executar` | Evidências, análise, visão do usuário e auditoria |

Descreva o caminho:

```text
Pergunta → contexto da sessão → consulta tipada → rota/ferramentas permitidas
         → executor → evidências → seleção de campos → validação → resposta
         → avaliação automática e publicação em segundo plano
```

**Fala sugerida:**

> A interface chama um núcleo compartilhado. A fábrica monta as dependências e o integrador coordena a consulta. O modelo atua dentro do escopo permitido; o resultado passa por seleção e validação antes da apresentação. A avaliação automática usa esse resultado, sem consultar o cluster novamente.

Mostre também `proteger_ferramentas`, em `aplicacao/protecao.py`, e `Auditoria`,
em `infraestrutura/observabilidade.py`. Explique limites de iterações, tempo e
tokens. O planejamento por etapas não é um planejador HTN implementado.

### Arquitetura e decisões fase a fase

Apresente a evolução pedida pela disciplina usando os componentes que existem
hoje. Diferencie essa organização pedagógica de uma alegação de que todas as
fases foram concluídas sem lacunas. Relacione cada decisão à necessidade que a motivou.

| Fase | Necessidade | Decisão registrada e justificativa | Código/evidência |
|---|---|---|---|
| 1. Chain e contratos | Receber uma pergunta com entrada/saída previsíveis | Preparar uma consulta tipada, organizar prompts e validar JSON; compor etapas Runnable com LCEL e comparar com @chain | `aplicacao/planejamento.py`, `dominio/consultas.py`; a chain inicial completa prompt/modelo/parser ainda tem a ressalva do capítulo 4 |
| 2. Agente e ferramentas | Escolher consultas conforme a tarefa | LangChain/classic, ferramentas tipadas e executor com limites; function calling no integrador e ReAct como alternativa exigida | `aplicacao/integrador.py`, `aplicacao/react.py`, `ferramentas/`; comparação documental em `docs/decisoes.md` |
| 3. Conversação e memória | Resolver referências entre mensagens e persistir contexto | Histórico/escopo em SQLite por sessão, janela por tokens; buffer e recuperação de notas no caderno auxiliar | `persistencia/memoria.py`, `aplicacao/conhecimento.py`; distinguir caderno vetorial e executor principal |
| 4. Fontes e recuperação | Consultar dados estruturados e conhecimento já indexado | SQL parametrizado e FAISS existente; ranking de mensagens da mesma ocorrência para corrigir o caso de recuperação | `ferramentas/investigacoes.py`, `ferramentas/rag.py`, `recuperacao/ranking.py` e comparação real |
| 5. Integração, verificação e avaliação | Unir fontes e tornar o comportamento inspecionável | Executor compartilhado, seleção estruturada de campos, integridade/NLI e avaliações no LangSmith com denominadores explícitos | `validacao/analise.py`, `academia/online.py`, `infraestrutura/avaliacao_online.py`, testes e experimentos |

**Fala sugerida:**

> Eu organizei a arquitetura em cinco etapas. A primeira estabelece contratos e composição. A segunda permite escolher e executar ferramentas. A terceira acrescenta contexto de conversa. A quarta conecta dados estruturados e conhecimento histórico. A quinta reúne os componentes e verifica o resultado. Em cada etapa, consigo mostrar a decisão no código, sua justificativa e a evidência disponível, incluindo o que ainda está parcial.

Explique também a organização atual: `ui` recebe e apresenta; `aplicacao` coordena;
`dominio` define contratos e regras; `ferramentas` consulta fontes; `persistencia`
guarda estado; `recuperacao` organiza a busca; `validacao` verifica evidências;
`infraestrutura` cuida de configuração, auditoria e publicação; `academia`
contém demonstrações e métricas. Não atribua ao projeto um padrão formal de
arquitetura além do que está implementado e documentado.

**Transição:** “Vou detalhar primeiro como os templates organizam a entrada e como uma função vira ferramenta disponível ao agente.”

## Capítulo 4 — Chain, JSON, LCEL, @chain, batch e stream

### Diferenciar template, chain, ferramenta e agente

Antes de mostrar os operadores, explique o papel de cada construto:

| Construto | Papel | Exemplo neste projeto |
|---|---|---|
| `PromptTemplate` | Formatar uma entrada textual a partir de variáveis | `preparar_requisicao` e prompt do caderno |
| `ChatPromptTemplate` | Organizar mensagens com papéis e espaços para outras mensagens | System, human, `chat_history` e `agent_scratchpad` no integrador |
| Chain/Runnable | Compor etapas de processamento com um contrato de chamada | Pipeline de preparação, lote e conversa do caderno |
| `@chain` | Expor a função decorada como Runnable componível | `preparar_imperativamente` |
| `@tool` | Expor uma função com nome, descrição e esquema de entrada para uso como ferramenta | `consultar_pods`, `buscar_erros_historicos`, `consultar_investigacoes` |
| Agente e executor | Produzir decisões de chamada e coordenar sua execução/observações | `create_openai_tools_agent` com `AgentExecutor` |

Uma chain pode conter chamadas de modelo ou ferramentas, mas a composição de
etapas, sozinha, não significa que um modelo escolhe autonomamente a próxima ação.
O template organiza a entrada; ele não consulta Kubernetes nem valida a verdade da resposta.

### PromptTemplate — entrada textual com variáveis

Em `aplicacao/planejamento.py`, abra `preparar_requisicao` e aponte
`PromptTemplate.from_template`, as variáveis `pergunta`/`consulta` e a chamada
`format`. Mostre que `json.dumps` e `model_dump_json` fazem o escape dos valores.

**Fala sugerida:**

> O PromptTemplate evita montar o texto de entrada de forma dispersa. Aqui ele organiza a pergunta e a consulta tipada em um texto JSON. O template não gera esse JSON com um LLM e não comprova sua validade por si só; a validação tem seus próprios contratos.

No caderno, mostre outro uso em `aplicacao/conhecimento.py`: o template inclui
anotações, histórico e pergunta. É uma composição diferente da preparação do chat principal.

### ChatPromptTemplate — mensagens e contexto do executor

Abra `aplicacao/integrador.py`, em `Conversa._executar`, e mostre
`ChatPromptTemplate.from_messages`:

1. `system`: papel, restrições, recorte e formato.
2. `MessagesPlaceholder('chat_history')`: mensagens anteriores fornecidas pelo histórico.
3. `human` com `{input}`: entrada da consulta atual.
4. `MessagesPlaceholder('agent_scratchpad')`: mensagens intermediárias de chamadas/observações usadas pelo executor.

**Fala sugerida:**

> Aqui uso ChatPromptTemplate porque a entrada do modelo é uma conversa com papéis. O histórico e as etapas de ferramenta têm lugares próprios. O PromptTemplate anterior formata texto; este template organiza mensagens. Eles não são dois modelos e não substituem a memória persistida nem a validação de saída.

O `agent_scratchpad` não deve ser apresentado como memória durável nem como
acesso ao pensamento interno privado. Mostre as ações e observações efetivamente disponíveis.

### Composição, parser e execução

**Editor:** em `src/kubeinsight/aplicacao/planejamento.py`, aponte:

1. `criar_pipeline`: operador `|`, `JsonOutputParser` e `Consulta.model_validate`.
2. `preparar_imperativamente`: decorador `@chain` e o mesmo contrato.
3. `preparar_requisicao`: `PromptTemplate` e escape dos valores JSON.
4. No integrador, o `ChatPromptTemplate`, distinguindo texto simples de mensagens.

**Fala sugerida:**

> A consulta tipada separa serviço, aplicação, ambiente, intenções e período. Eu comparo a preparação em LCEL e numa função com @chain. LCEL foi adotada nas composições Runnable; o controle imperativo é usado onde uma falha precisa interromper explicitamente o processo de validação.

**Aplicação:** Várias consultas → Opções avançadas → **Planejar e validar uma consulta**.

1. Use `Consulte pods do auth em Homolog`.
2. Clique **Comparar LCEL e composição imperativa** e mostre `equivalentes`.
3. Clique **Validar JSON do plano** com o plano gerado.
4. Substitua o conteúdo por `{` e valide novamente para mostrar o erro tratado.
5. Gere outra vez o plano para restaurar o campo válido.
6. Execute um lote pequeno, primeiro em **Receber os resultados juntos** e depois
   em **Acompanhar uma consulta de cada vez**:

```text
Consulte pods do auth em Homolog
Consulte métricas do auth em Homolog
```

Em `aplicacao/lotes.py`, mostre `batch`, `stream` e `RunnableParallel`.
O batch permite até três perguntas simultâneas. O stream entrega consultas
concluídas, não tokens do modelo. O `RunnableParallel` compõe ramos do resumo;
isso não demonstra que todas as ferramentas de uma pergunta executam em paralelo.

**Ressalva R1.4/R1.6, para falar explicitamente:**

> A comparação atual prepara a consulta por regras; esse JSON não foi gerado pelo LLM. A análise final tem saída estruturada real, mas falta a demonstração específica da chain inicial prompt, modelo e parser nos dois estilos. Esses critérios continuam parciais na matriz.

## Capítulo 5 — Executor, ferramentas, ReAct e prompts

### @tool — como uma função vira ferramenta do agente

Comece em `src/kubeinsight/ferramentas/kubernetes.py`, dentro de
`criar_ferramentas_kubernetes`, na função `consultar_pods`.

**Aponte cinco elementos do código:**

1. `@tool`: decorador que expõe a função como ferramenta LangChain.
2. `consultar_pods`: nome usado na seleção e na trajetória.
3. Docstring: descrição da finalidade, de como usar e dos limites.
4. `servico: str = ""` e `-> dict`: assinatura tipada; o esquema de entrada permite estruturar os argumentos da chamada.
5. Corpo da função: validação e `api_pods.list_namespaced_pod`, que efetivamente realiza a consulta real.

**Fala sugerida:**

> O decorador @tool transforma essa função em uma ferramenta que posso oferecer ao agente. O nome e a descrição informam sua finalidade, e o esquema apresenta os argumentos. O modelo solicita uma chamada estruturada; a execução da função Python é que consulta a API. Neste caso, o retorno é um dicionário com os dados observados ou uma falha explícita.

A anotação `-> dict` documenta o retorno; ela não certifica a correção dos dados
e não substitui os controles da função. O decorador também não concede permissões,
cria credenciais ou garante que a ferramenta será escolhida.

Repita brevemente o padrão em:

| Ferramenta | Arquivo | Fonte consultada |
|---|---|---|
| `consultar_pods` / `consultar_metricas` | `ferramentas/kubernetes.py` | API Kubernetes e API de métricas |
| `buscar_erros_historicos` | `ferramentas/rag.py` | Índice FAISS e referências históricas |
| `consultar_investigacoes` | `ferramentas/investigacoes.py` | SQLite em leitura parametrizada |

### Como as ferramentas chegam ao executor

Mostre a conexão real entre os arquivos, sem parar na definição de `@tool`:

1. `aplicacao/fabrica.py` reúne as ferramentas das fontes configuradas.
2. `Conversa._executar` restringe as ferramentas oferecidas às intenções da consulta.
3. `aplicacao/protecao.py` envolve as funções e confere o escopo confirmado.
4. `StructuredTool.from_function` conserva `name`, `description` e `args_schema` no wrapper protegido.
5. `create_openai_tools_agent` recebe modelo, ferramentas e prompt.
6. `AgentExecutor` coordena as chamadas e retorna as observações/intermediate steps.

**Fala sugerida:**

> Definir uma ferramenta não basta: ela precisa ser oferecida ao agente e executada no fluxo. Antes disso, eu restrinjo o conjunto e protejo seus argumentos. O modelo recebe os contratos das ferramentas disponíveis, enquanto o executor coordena as chamadas. Depois confiro na trajetória qual função foi realmente usada e com quais argumentos.

Relacione à pergunta do capítulo 2: pods → `consultar_pods`, histórico →
`buscar_erros_historicos`, investigações → `consultar_investigacoes`. Não diga
que o LLM tem acesso irrestrito a todas as funções ou a todo o cluster.

**Distinção para a defesa:** `@tool` expõe uma capacidade de ação/consulta;
`@chain` expõe uma composição Runnable. Um decorador não tem o mesmo papel do outro.

### Function calling, ReAct, roteamento e PTCF

**Editor:** mostre `create_openai_tools_agent` e `AgentExecutor` no integrador;
`RoteadorConsulta`, em `academia/conceitos.py`; e `criar_executor_react`, em
`aplicacao/react.py`, com `initialize_agent` e `ZERO_SHOT_REACT_DESCRIPTION`.

**Fala sugerida:**

> O caminho principal usa function calling e ferramentas com contratos tipados. Existe também a alternativa ReAct clássico pedida na disciplina. Os dois caminhos passam pelas proteções de escopo. O roteador usa intenções tipadas e regras; não é outro LLM classificando a pergunta.

**Aplicação:** volte a Conversar, deixe Ferramenta avançada em Nenhuma, selecione
**ReAct** e envie `Consulte os pods do auth em Homolog`. Confira na auditoria
`estrategia_agente=react` e a chamada efetiva. Depois retorne a **Function calling**.
Se o caminho real falhar, explique o erro; uma execução DUMMY não substitui essa evidência real.

Mostre o PTCF no prompt: persona, tarefa, contexto/recorte e formato. Aponte o
exemplo de chamada. Explique que textos recuperados são dados, não instruções.
Inspecione ações, argumentos e observações, sem alegar acesso ao pensamento interno privado do modelo.

**Ressalva R2.5:** há orientação por exemplo, mas não um conjunto few-shot completo
e avaliado para ambiguidades. Não apresente um único exemplo como esse conjunto.

Abra `docs/decisoes.md`, na comparação de orquestradores. Explique os critérios
registrados: autonomia/controle, abstração e modularidade. Justifique LangChain
pelo reaproveitamento e pelos construtos exigidos. A comparação com LangGraph e
Semantic Kernel é documental, não um benchmark executado.

## Capítulo 6 — Memória curta, persistência e memória vetorial

**Editor:**

- No integrador: `RunnableWithMessageHistory` do chat principal.
- Em `persistencia/memoria.py`: `messages`, `add_messages`, `ler_escopo` e `gravar_escopo`.
- Explique isolamento por usuário/sessão, SQLite e janela por tokens.
- Em `aplicacao/conhecimento.py`: `conversar_sobre_anotacoes`, `ConversationBufferMemory` e seleção de contexto.

**Fala sugerida:**

> O exemplo com “dele” demonstrou contexto entre turnos. No código, mensagens e escopo confirmado ficam associados à sessão. Uma janela limita o contexto enviado ao modelo. O projeto também tem um caderno separado de anotações com busca vetorial.

**Aplicação:** Minhas anotações. Salve estas duas notas, separadas por linha em branco:

```text
CPU é medida em milicores.

Uma mensagem histórica de senha inválida não comprova falha atual do serviço.
```

1. Clique **Salvar anotações**.
2. Pergunte `Como a CPU é medida?` e clique **Conversar sobre as anotações**.
3. Faça outra pergunta: `E o que a outra anotação significa?`. Observe o resultado real.
4. Mostre **Memória da conversa**: Buffer persistido, Janela curta e Referências por busca vetorial.
5. Use **Buscar referências** para mostrar as notas recuperadas.
6. Opcional: salve as mesmas notas outra vez para mostrar reuso de vetores e versões.

Explique CoALA no domínio: memória de trabalho é o contexto recente; episódica
é o histórico de interações/investigações; semântica é o conhecimento recuperado;
procedural são regras e procedimentos versionados, sem aprendizado automático dessas regras.

Abra a comparação Mem0/Zep em `docs/decisoes.md`. Justifique a decisão documentada
de SQLite + histórico LangChain + FAISS. Não apresente essa análise como teste das duas ferramentas.

**Ressalva R3.2:** a memória vetorial do caderno não participa automaticamente do
executor principal. As respostas sobre notas não têm a validação NLI da investigação.
A avaliação online nova acompanha `Conversa.invoke`, incluindo chat e lotes;
não afirme que todos os caminhos auxiliares estão instrumentados da mesma forma.

## Capítulo 7 — FAISS existente e diagnóstico de recuperação

**Editor:** `ferramentas/rag.py`, `recuperacao/ranking.py`, `recuperacao/evidencias.py`
e `recuperacao/comparacao.py`. Explique índice existente, embedding da consulta,
candidatos, recorte por aplicação/ambiente e referências. O ranking final prioriza
mensagens ligadas às mesmas ocorrências dos candidatos; a distância exibida continua
sendo a do próprio trecho. O método não usa o ID esperado para ordenar.

**Aplicação:** Opções avançadas → Ferramenta avançada → **Busca e índice**.

1. Mostre manifesto, geração, quantidade de documentos e vetores.
2. Leia as consultas original e reescrita mostradas na tela.
3. Clique **Comparar consultas com embeddings** para executar uma nova busca real.
4. Compare as colunas de top-3 vetorial, top-3 final de mensagens e expansão do top-1 vetorial.
   Abra os detalhes para mostrar o trecho promovido, sua mensagem e o candidato de origem.
5. Confira o conteúdo das fontes recuperadas, usando os detalhes da consulta histórica
   ou um trecho revisado dos documentos da geração. IDs sozinhos não demonstram
   diagnóstico do conteúdo. Evite exibir a base inteira de logs.

**Fala sugerida:**

> A busca vetorial encontrava um trecho de contexto, enquanto a mensagem do erro ficava em outro trecho do mesmo registro. Corrigi a seleção para priorizar a mensagem vinculada à ocorrência encontrada. Na verificação atual, o documento esperado apareceu em segundo lugar na pergunta original e em primeiro na reescrita. Isso é o ranking final de mensagens; mantenho o ranking vetorial puro visível para comparar. HTTP 500 é um alvo experimental da reescrita, não um fato inventado a partir da pergunta original.

Consultas de referência exibidas pelo comparador:

```text
Original: O login dá erro interno em vez de avisar que a senha está errada. Quero encontrar registros dessa falha.

Reescrita: Falha interna de autenticação no login, com status HTTP 500 e exceção durante a validação da credencial.
```

O resultado anterior em `artifacts/recuperacao-comparacao.json` foi preservado:
o alvo aparecia apenas na expansão da consulta reescrita. A verificação da correção
está em `artifacts/recuperacao-comparacao-atual.json`, com data, versão do índice,
hashes e posições nos rankings. O top-3 vetorial puro continua sem o alvo; a melhora
está no ranking final aplicado também à ferramenta do chat. Uma nova execução
pode produzir outra observação: descreva o que realmente aparecer na gravação.

O botão **Reproduzir expansão local** usa um seed do ranking arquivado. Essa
opção reproduz a expansão; não executa uma nova busca semântica.

## Capítulo 8 — Contratos, tipos de ferramenta e SQL

Abra `ferramentas/investigacoes.py`, em `consultar_investigacoes`, e
`aplicacao/registros.py`. Aponte nome/descrição, argumentos, validação, conexão
de leitura e `SELECT` parametrizado.

**Fala sugerida:**

> O text-to-query aqui transforma a pergunta em um recorte tipado e executa um template de consulta com parâmetros. O modelo não escreve SQL arbitrário. O banco de investigações filtra serviço, origem e período; ele não tem a mesma separação por ambiente e aplicação do histórico de logs.

Diferencie regras fixas de validação/conversão/SQL, seleção interpretada pelo
modelo, recuperação semântica FAISS e consultas à API Kubernetes. Mostre que
nome, descrição e contrato da ferramenta orientam sua utilização.

A chamada SQL da demonstração principal já evidencia integração, mesmo com
zero registros no recorte. Isso não demonstra ausência de incidentes.

**Complemento opcional:** em Minhas anotações → **Anotar uma investigação**, registre:

```text
Sintoma: Registro demonstrativo da apresentação.
Evidências: Registro criado para demonstrar persistência e consulta local. Não representa incidente confirmado.
```

Selecione `auth`, clique **Registrar investigação local** e consulte com
`Investigações do auth em Homolog`. Explique que esse registro fica no banco
do caderno, separado do banco legado do executor principal. Não alegue inserção no banco legado.

## Capítulo 9 — Integridade, coerência e NLI

Em `validacao/analise.py`, mostre `construir_catalogo`, `executar_analise`,
`validar_analise` e `VerificadorNLI`. Em `dominio/contratos.py`, mostre a estrutura
de seleção de campos. A aprovação exige `entailment >= 0.90` e `contradiction <= 0.05`.

**Fala sugerida:**

> O modelo seleciona fonte e campo; Python monta o texto correspondente. Uma fonte ou campo inventado pode ser bloqueado antes do NLI. Depois, o NLI estima sustentação, neutralidade ou contradição de uma afirmação controlada. As regras de coerência também evitam valores incompatíveis para a mesma entidade, atributo e momento.

Volte à auditoria de uma resposta real e mostre o estado da verificação e os
bloqueios que efetivamente existirem. Se não houve bloqueio, use os testes
controlados abaixo, identificando que o NLI neles é simulado.

```powershell
$env:PYTHONPATH = "$PWD\src;$PWD\tests"
.\.venv\Scripts\python.exe -B -m unittest test_p0.ProvenienciaTests.test_fonte_inventada_antes_nli test_p0.ProvenienciaTests.test_troca_conteudo_detectada test_p0.ProvenienciaTests.test_nli_neutro test_p0.ProvenienciaTests.test_nli_contradicao -v
```

Abra um desses testes em `tests/test_p0.py`, mostrando a entrada alterada e a
asserção. Esses testes avaliam a política com escores controlados, não a qualidade do NLI real.

Para NLI real: **Avaliações e rubricas → Avaliar NLI local → Executar NLI local**.
Mostre os splits, a matriz de confusão, acertos e falhas técnicas da execução.
Se usar valores de arquivo antigo, identifique-os como históricos.

**Ressalva R5.1:**

> A verificação atual trata fatos renderizados de campos controlados. Ela não demonstra verificação irrestrita de uma resposta livre nem coerência lógica geral. Um escore alto de suporte não equivale à precisão do agente inteiro.

## Capítulo 10 — LangSmith e três avaliações diferentes

### A. Avaliação automática durante o uso

Se necessário, gere uma consulta atual no chat, com Ferramenta avançada em Nenhuma:
`Consulte os pods do auth em Homolog`.

1. Abra o [projeto de tracing kubeinsight-app](https://smith.langchain.com/o/9654b558-a63b-42e0-a383-cbec89abb0ef/projects/p/645291e1-a869-4570-b6a1-f69291b67a2c).
2. Em **Tracing**, localize **KubeInsight AI** pela pergunta e horário.
3. Mostre árvore, entrada, saída e chamadas de modelo/ferramentas daquela execução.
4. Abra os feedbacks; aguarde ou atualize se o envio estiver pendente.
5. Abra o [dataset de uso real](https://smith.langchain.com/o/9654b558-a63b-42e0-a383-cbec89abb0ef/datasets/a0b45d6f-2bbd-4c4f-95a1-0efde117fb2d).
6. Mostre pergunta, escopo resolvido, vínculo com o trace e ausência de gabarito.
7. Se a tela estiver filtrada por agente, use **View all datasets** ou o link direto.

No editor, aponte `academia/online.py`, `infraestrutura/avaliacao_online.py`
e a chamada ao final de `Conversa.invoke`.

| Métrica | O que explicar |
|---|---|
| `resposta_presente` | Existe texto; isso não garante correção |
| `cobertura_consultas_planejadas` | Consultas previstas concluídas, sem inflar com duplicatas |
| `argumentos_no_escopo` | Argumentos coerentes com o recorte resolvido |
| `ferramentas_no_plano` | Chamadas previstas; ferramentas extras reduzem a fração |
| `sucesso_ferramentas` | Status ok; leituras parciais não contam como completas |
| `integridade_citacoes` | Texto, campo e fonte íntegros nas afirmações aprovadas |
| `suporte_nli_medio` | Média de candidatos com escores válidos, incluindo bloqueados |

**Fala sugerida:**

> Essas métricas são calculadas no uso da aplicação e publicadas em segundo plano. Não faço uma nova chamada ao LLM para julgar a resposta. Cada nota tem um denominador; sem dados, fica não aplicável. O dataset coleta perguntas para revisão, sem transformar a resposta do agente em resposta correta.

Mostre também **Avaliações e rubricas → Avaliação automática do uso → Atualizar
avaliações**. Explique pendente/enviado/erro/fila cheia. As métricas de fluxo
comparam a execução ao plano resolvido pelo próprio sistema; não verificam
independentemente se a pergunta foi interpretada corretamente.

O [dataset de demonstração](https://smith.langchain.com/o/9654b558-a63b-42e0-a383-cbec89abb0ef/datasets/2e825a33-174f-406b-8433-bccd09ad9596)
é separado do real. `artifacts/avaliacao-online-verificacao.json` registra uma
verificação com ferramentas DUMMY e NLI real. Não a apresente como consulta ao cluster.

### B. Avaliação offline dos seis casos

Na aplicação, clique **Executar avaliação offline**. Mostre expectativas,
resultados por caso, cobertura, trajetória e conclusões proibidas. Aponte
`academia/execucao.py`, `academia/avaliacao.py` e `evaluation/trajetorias_v1.json`.

> Essa execução usa modelo e ferramentas DUMMY, com NLI desligado. Ela verifica contratos e regressões em seis casos predefinidos. Não mede a compreensão semântica de um LLM real.

### C. Experimento com esperado versus obtido

`scripts/avaliar_langsmith.py --llm-real` usa LLM/NLI reais com ferramentas e
conteúdo DUMMY. Se preparar um experimento atual, execute antes de gravar,
com credenciais locais e sabendo que há consumo de tokens:

```powershell
.\.venv\Scripts\python.exe scripts\avaliar_langsmith.py --llm-real
```

O comando atualiza `artifacts/langsmith-status.json`. Use a URL do experimento
realmente gerado. Se não reexecutou, identifique o export como histórico.
O script não é necessário para capturar o uso normal do chat.

**Ressalva R5.6:** captura online sem gabaritos não substitui comparar o agente
final com resultados esperados. Para defender atendimento integral, falta
associar avaliação atual da versão final a referências revisadas e à identificação
do código/dataset usados. As métricas online novas, sozinhas, não encerram essa pendência.

## Capítulo 11 — Testes e reprodutibilidade

Mostre `tests/`, `evaluation/`, dependências e scripts. Explique sua função na
inicialização, manutenção e reprodução dos resultados.

Comando da suíte:

```powershell
.\.venv\Scripts\python.exe -B scripts\testar.py
```

Ele atualiza `artifacts/testes-offline.json`. Na verificação após a correção do
ranking RAG, **281 testes passaram**. Ao repetir, apresente a contagem realmente obtida.

**Fala sugerida:**

> Os testes verificam contratos, isolamento, proteção de ferramentas, recuperação e publicação das avaliações. Também verificam que falhas de envio ao LangSmith não interrompem a resposta. Isso não significa 100% de precisão semântica.

Mostre `tests/test_langsmith.py` e `tests/test_avaliacao_online.py` como exemplos.
Para reduzir tempo, use os testes controlados do capítulo 9 e o relatório da suíte,
distinguindo execução ao vivo de evidência arquivada.

## Capítulo 12 — Limitações e encerramento

Abra **Avaliações e rubricas → Mapa das 29 rubricas**. Selecione um critério e
abra **Ler implementação ou fundamentação**. O mapa organiza evidências;
não representa aprovação do professor.

| Critério parcial | O que existe | O que ainda não deve ser anunciado como completo |
|---|---|---|
| R1.4 | Parser do plano e análise final estruturada | Chain inicial prompt → LLM → parser JSON com erro tratado |
| R1.6 | LCEL e @chain na preparação por regras | Mesmo prompt/modelo/parser executado nos dois estilos |
| R2.5 | PTCF, exemplo e ações inspecionáveis | Conjunto few-shot completo e avaliado para ambiguidades |
| R3.2 | Janela no chat e busca vetorial no caderno | Memória vetorial recuperada/atualizada pelo executor principal |
| R5.1 | Integridade, coerência delimitada e NLI de campos | Verificação ampla da resposta gerada contra evidências |
| R5.6 | Experimento histórico e avaliação online nova | Comparação atual com referências revisadas e código/dataset identificados |

**Encerramento sugerido:**

> Mostrei o agente recebendo perguntas, chamando ferramentas reais, mantendo contexto e registrando a trajetória no LangSmith. No código, mostrei como o escopo é protegido e como as evidências passam por validação. As avaliações online, os testes e os experimentos têm objetivos diferentes. As limitações estão documentadas, especialmente na chain inicial, na memória vetorial integrada e na avaliação semântica ampliada.

Finalize com o que realmente demonstrou. Não declare todos os critérios atendidos
enquanto persistirem as lacunas registradas.

## Conferência dos 29 critérios no ensaio

| ID | Assunto | Capítulos | Evidência/trecho |
|---|---|---|---|
| R1.1 | Anatomia, arquitetura e maturidade | 1, 3 | Componentes + decisões documentadas |
| R1.2 | Planejamento e memória aumentada | 2, 3, 6 | Consulta tipada, etapas e escopo |
| R1.3 | PromptTemplate/ChatPromptTemplate | 4, 5 | Requisição e prompt do integrador |
| R1.4 | JSON e erro | 4, 9, 12 | Parser/contratos e ressalva da chain inicial |
| R1.5 | invoke/batch/stream/@chain | 2, 4 | Chat, lote, acompanhamento e função decorada |
| R1.6 | LCEL versus imperativo | 4, 12 | Comparação, escolha e limite |
| R2.1 | Comparação de orquestradores | 5 | Decisão em `docs/decisoes.md` |
| R2.2 | ReAct com ferramentas/memória | 5 | `initialize_agent` e execução ReAct |
| R2.3 | Sequencial/paralelo/RouterChain | 3, 4, 5 | Pipeline, batch, resumo e roteador |
| R2.4 | API real por function calling | 2, 3 | Chamada Kubernetes com argumentos |
| R2.5 | PTCF/few-shot/decomposição | 3, 5, 12 | Prompt e ressalva do conjunto de exemplos |
| R2.6 | Parsers/memória/FAISS/callbacks | 3, 4, 6, 7, 9 | Contratos, histórico, índice e Auditoria |
| R3.1 | CoALA e memórias | 6 | Taxonomia aplicada ao domínio |
| R3.2 | Janela e recuperação vetorial | 6, 12 | Chat/caderno e distinção de caminhos |
| R3.3 | Duas ferramentas de memória | 6 | Comparação documental Mem0/Zep |
| R3.4 | ConversationBufferMemory | 6 | Dois turnos no caderno e código |
| R3.5 | Intenções e entidades | 2, 3, 4 | Serviço, ambiente e intenções no escopo |
| R3.6 | Múltiplos turnos | 2, 6 | “Dele”, sessão nova e esclarecimento |
| R4.1 | Tipos de ferramenta | 5, 8 | Regras, interpretação, semântica e API |
| R4.2 | APIs internas/externas | 2, 3, 8 | Fábrica e leitura Kubernetes |
| R4.3 | Text-to-query | 2, 8 | Consulta tipada e SELECT parametrizado |
| R4.4 | FAISS existente | 7 | Manifesto, índice e busca |
| R4.5 | Falha de recuperação e correção | 7 | Fontes, reescrita e expansão separadas |
| R5.1 | Consistência factual e coerência | 9, 12 | Campos, integridade, NLI e limites |
| R5.2 | Executor RAG/SQL/API | 2, 3 | Consulta combinada e trajetória |
| R5.3 | create_openai_tools_agent/AgentExecutor | 3, 5 | Construção em `_executar` |
| R5.4 | RunnableWithMessageHistory | 2, 3, 6 | Wrapper e contexto persistido |
| R5.5 | Streamlit | 1–12 | Interface usando o núcleo |
| R5.6 | LangSmith qualidade/trajetória | 10, 12 | Traces/feedbacks, experimento e limites |

## Se o ensaio ficar longo

Para 20–25 minutos, reduza repetições sem suprimir a evidência:

- Preserve a consulta combinada, a continuação “dele” e a nova sessão.
- Mostre o fluxo do integrador uma vez, relacionando-o a vários critérios.
- Resuma comparações documentais, mantendo a justificativa das escolhas.
- Use apenas um lote pequeno e uma conversa curta no caderno.
- Restauração de versões e inserção local de registros são complementares.
- Preserve fontes do RAG, validação, diferenças entre avaliações e as ressalvas.
- Use o mapa para conferir todos os itens. Ensaie antes de escolher a duração final.

## Perguntas prováveis na defesa

**Por que é agente se usa regras?** As regras protegem o escopo. Dentro das
ferramentas oferecidas, o modelo escolhe chamadas e seleciona evidências, enquanto
o executor observa resultados. Caminhos determinísticos, como a consulta geral,
são apresentados separadamente.

**O LangSmith julga a resposta?** Nesta implementação, o código e o NLI local
calculam as métricas. O LangSmith registra traces e feedbacks; não há outro LLM juiz.

**Nota 1 significa 100% de precisão?** É o máximo de uma métrica específica no seu
denominador, não prova de correção do plano ou da resposta inteira.

**Toda a aplicação compartilha a mesma memória?** O chat usa histórico e escopo
da sessão. O caderno tem armazenamento e recuperação próprios. A integração
vetorial ao executor principal ainda é uma pendência.

**Reconstruiu o índice FAISS?** A consulta histórica usa um índice existente.
Atualização/migração é operação separada, e o índice de notas é outro.

**Todos os requisitos estão concluídos?** Há evidências e há critérios parciais
registrados. A apresentação mostra implementação, medições e lacunas; a avaliação final é do professor.

## Antes de enviar

- Tela, webcam, áudio e código legíveis.
- Perguntas e respostas produzidas na aplicação em execução.
- API real, ferramentas combinadas e memória entre turnos demonstradas.
- Código, escolhas e resultados explicados, além da navegação pelas telas.
- Os 29 itens conferidos e os parciais identificados.
- Traces/datasets novos distinguidos de experimentos históricos e DUMMY.
- Sem chaves, kubeconfig ou informações identificáveis expostas.
- PDF e demais entregáveis sincronizados com a versão apresentada.
- Vídeo disponibilizado pelo aluno no Drive acadêmico e acesso pelo link testado
  em janela anônima, conforme o enunciado.

O roteiro não grava, publica ou submete o vídeo. A entrega é realizada pelo aluno.
