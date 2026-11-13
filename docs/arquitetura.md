# Arquitetura e trilha de estudo

O projeto tem um núcleo compartilhado por Streamlit e CLI. A
organização por responsabilidade permite acompanhar uma consulta completa e
localizar a implementação de cada conceito. O modo `demo` utiliza ferramentas
e modelo DUMMY; o modo `real` conecta as dependências configuradas.

## Estrutura do código

```text
app.py                         # Entrada do Streamlit
src/kubeinsight/
  __main__.py                  # Entrada: python -m kubeinsight
  ui/
    web.py                     # Composição da tela e envio de perguntas
    cli.py                     # Interação pelo terminal
    sessao.py                  # Identificador e mensagens da interface
    respostas.py               # Renderização de resultados no Streamlit
    funcionalidades.py         # Lotes, caderno e recuperação
    avaliacoes.py               # Avaliação executável e mapa das rubricas
  aplicacao/
    fabrica.py                 # Monta a conversa e suas dependências por modo
    integrador.py              # Coordena consulta, agente, memória e validação
    protecao.py                # Valida escopo e reaproveita leituras no turno
    apresentacao.py            # Constrói a visão e o resumo para web/terminal
    resumo_usuario.py          # Leitura acessível, horários locais e unidades para o front
    planejamento.py            # Pipeline LCEL, @chain e PromptTemplate
    react.py                   # Executor ReAct alternativo
    lotes.py                   # batch, stream e painel RunnableParallel
    conhecimento.py            # ConversationChain, notas e memória vetorial
    registros.py               # Registros locais e consulta natural SQL
  dominio/
    consultas.py               # Intenções, entidades, datas e esclarecimentos
    contratos.py               # Schemas Pydantic de fontes e afirmações
    relevancia.py              # Relevância dos campos para a pergunta
    sinais_logs.py             # Marcadores explícitos em amostras de logs
  ferramentas/
    kubernetes.py              # Pods e métricas via API
    diagnostico.py             # Estados, eventos e amostras de logs
    investigacoes.py           # SELECT parametrizado por serviço/período
    rag.py                     # Ferramenta de busca no índice histórico
  persistencia/
    memoria.py                 # Histórico, janela e escopo por usuário/sessão
    migracoes.py               # Classificação reversível da origem dos registros
  recuperacao/
    indice.py                  # Gerações, atualização e rollback do FAISS
    evidencias.py              # Recuperação e expansão por ocorrência
    ranking.py                 # Mensagens vinculadas às ocorrências dos candidatos vetoriais
    proveniencia.py            # Catálogo de origem e máscara de credenciais
    comparacao.py              # Consulta original/reescrita e expansão
  validacao/
    analise.py                 # Seleção estruturada, integridade, coerência e NLI
  infraestrutura/
    configuracao.py            # .env, modos, serviços e limites
    caminhos.py                # Localização central dos recursos do projeto
    budgets.py                 # Contagem local de tokens
    observabilidade.py         # Callbacks, duração, consumo e auditoria
  academia/
    conceitos.py               # RouterChain e embeddings lexicais DUMMY
    demo.py                    # Modelo e ferramentas do modo de demonstração
    avaliacao.py               # Métricas NLI e de trajetória
    execucao.py                 # Execução dos datasets pelo aplicativo
```

Os experimentos anteriores estão incorporados às áreas do aplicativo. `evaluation/`
contém datasets; `tests/`, regressões; `scripts/`, comandos de preparação,
manutenção e avaliação. `docs/` explica decisões, operação e rubricas.
`data/` guarda o estado local; `artifacts/`, evidências de execuções;
`output/`, entregáveis gerados. Backups duplicados e temporários foram removidos.

## Caminho de uma pergunta

```mermaid
flowchart TD
    UI[Streamlit ou CLI] --> F[Fábrica da conversa]
    F --> C[Conversa.invoke]
    C --> Q[Consulta: intenção, entidades e escopo]
    Q --> M[Memória de usuário e sessão]
    M --> A[AgentExecutor]
    A --> P[Proteção de intenção e argumentos]
    P --> K[Kubernetes e diagnóstico]
    P --> R[RAG e FAISS]
    P --> S[Investigações SQLite]
    K --> V[Catálogo, seleção estruturada e validação]
    R --> V
    S --> V
    V --> O[Visão dos dados e resposta]
    O --> UI
```

O front não implementa consultas nem decide o suporte factual das afirmações.
A fábrica seleciona dependências; a conversa coordena; cada ferramenta lê uma
fonte. A apresentação organiza dados e limites já determinados pelo núcleo.
Histórico conversacional e registros de investigações têm responsabilidades e
armazenamentos distintos. Callbacks registram metadados durante a execução.

## Ordem sugerida para estudar

1. Execute uma pergunta pelo chat em modo `demo` e abra a auditoria da resposta.
2. Leia `ui/web.py` para ver a pergunta sair da tela e chegar à conversa.
3. Leia `dominio/consultas.py` para entender intenção, entidades e ambiguidades.
4. Leia `aplicacao/fabrica.py`, `integrador.py` e `protecao.py` para acompanhar
   a criação do agente, o histórico e os contratos das ferramentas.
5. Escolha uma fonte em `ferramentas/` e siga suas dependências de persistência
   ou recuperação. Depois examine `validacao/analise.py` e os contratos.
6. Leia `aplicacao/apresentacao.py` e `ui/respostas.py` para acompanhar como os
   dados se tornam uma resposta legível e como os detalhes permanecem acessíveis.
7. Consulte os testes da funcionalidade, os datasets e o mapa das rubricas
   no aplicativo para comparar o uso diário com as demonstrações e seus limites.

Para entender as escolhas e alternativas, consulte [decisoes.md](decisoes.md).
Para localizar critérios e evidências, use [rubricas.md](rubricas.md).

## Como evoluir o projeto

Novos códigos devem importar os módulos organizados:

```python
from kubeinsight.aplicacao.fabrica import criar_conversa
from kubeinsight.infraestrutura.configuracao import Configuracao

config = Configuracao(modo='demo')
conversa = criar_conversa(config, usar_nli=False)
resultado = conversa.invoke('Consulte os pods do auth', sessao='estudo')
```

Adicione regras de consulta em `dominio/`, integrações em `ferramentas/`,
persistência em `persistencia/`, coordenação em `aplicacao/` e controles visuais
em `ui/`. Reutilize a implementação pela web e pela CLI. Experimentos devem
chamar esses mesmos módulos quando demonstram uma funcionalidade existente.

Os arquivos antigos de compatibilidade foram removidos. Imports de testes e
comandos usam as localizações canônicas das subpastas. Todos os 220 métodos,
funções e classes têm comentários de responsabilidade e associação às rubricas;
a associação não equivale a atendimento integral do critério.

O [fluxo detalhado](fluxo-aplicacao.md) explica as etapas do agente e dos fluxos
auxiliares. A [auditoria](auditoria-rubricas.md) registra as seis lacunas atuais.

O comando de regressão continua sendo:

```powershell
.\.venv\Scripts\python.exe scripts\testar.py
```

A reorganização foi validada offline. Ela preserva o fluxo atual; não representa
uma nova medição da qualidade do LLM ou nova execução das integrações externas.
