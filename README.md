# KubeInsight AI

## Segunda entrega | LangGraph e sistemas multiagente

Consulte o [relatório técnico](relatorio-video/pdf/pablo_caricio_de_barros_ai-agents_langgraph-multiagent.pdf),
a [matriz dos 29 critérios](docs/langgraph/plano.md), o [roteiro da defesa](docs/langgraph/defesa.md)
e as [instruções de avaliação](docs/langgraph/producao.md).

Com Python 3.12 em um ambiente virtual, execute `python -m pip install -r requirements-producao.txt -r requirements-ui.txt`
e depois `python scripts/defesa_langgraph.py` para abrir a demonstração DUMMY.

### Arquivos da segunda entrega no GitHub

- [Vídeo da demonstração em ZIP](relatorio-video/video/Etapa2/26-11-10-18-36-54.zip) — baixe e extraia o MP4.
- [Pacote de código, relatório e evidências](output/kubeinsight-langgraph-multiagent.zip)
- [Execução monitorada com Kubernetes de homologação](artifacts/operacao-homolog.json)

## Primeira entrega | Agente LangChain

Assistente local para consultar Kubernetes, logs históricos e investigações
registradas, com funcionalidades e avaliações da disciplina integradas ao aplicativo.
Autor: Pablo Caricio de Barros.

### Entrega para avaliação

Comece pelo [guia de correção](docs/guia-correcao.md), pelo
[relatório técnico](docs/relatorio-tecnico.md) ou pelo
[relatório em PDF](relatorio-video/pdf/pablo_caricio_de_barros_ai-agents_langchain-agents.pdf).
O [vídeo do trabalho (ZIP)](relatorio-video/video/Etapa1/2026-11-10%2016-59-59.zip)
está incluído via Git LFS: abra o arquivo e clique em **Download** para baixar
e extrair o MP4. Para cloná-lo junto com o projeto, instale Git LFS e execute
`git lfs pull` após o clone.
Após instalar as dependências abaixo, execute
`.\scripts\iniciar.ps1 -Modo demo -Web` para analisar a aplicação com dados
fictícios, sem credenciais de OpenAI ou acesso a Kubernetes.

Para executar os testes offline:

```powershell
.\.venv\Scripts\python.exe scripts\testar.py
```

O repositório inclui código, testes, datasets de avaliação, documentação,
figuras do relatório e evidências acadêmicas históricas. Credenciais, bancos,
conversas, logs operacionais, índices locais e caches ficam
fora da entrega. As evidências históricas não representam uma nova execução;
os resultados atuais dos testes ficam em `artifacts/testes-offline.json`.
Detalhes da revisão: [limpeza da entrega](docs/entrega-repositorio.md).

O Streamlit reúne o assistente, consultas em lote, memória e conhecimento,
recuperação e avaliações. Os experimentos antes feitos nos notebooks foram
incorporados em grande parte a funcionalidades executáveis, com conceito, código
e resultado acessíveis pela aplicação. A auditoria com o enunciado identificou
23 critérios com evidência e 6 parciais; veja [as lacunas](docs/auditoria-rubricas.md).
A CLI compartilha o núcleo do assistente.

Para conhecer o código, comece pela [arquitetura e trilha de estudo](docs/arquitetura.md).
Para avaliar a entrega, siga o [guia de correção](docs/guia-correcao.md) e a
[matriz das 29 rubricas](docs/rubricas.md). O [guia acadêmico](docs/academico.md)
documenta a migração dos experimentos e os limites da entrega.

## Iniciar

Na raiz do projeto, com PowerShell e Python 3.12:

```powershell
# Ambiente existente: abrir o aplicativo com as configurações do .env.
.\scripts\iniciar.ps1 -Modo real -Web

# Demonstração com dados fictícios.
.\scripts\iniciar.ps1 -Modo demo -Web

# CLI de demonstração, sem NLI.
.\scripts\iniciar.ps1 -Modo demo -SemNLI
```

Em uma instalação nova:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-ui.txt
Copy-Item -LiteralPath .env.example -Destination .env
.\.venv\Scripts\python.exe scripts\preparar_tokenizador.py
```

Preencha `.env` localmente com `OPENAI_API_KEY`, contexto Kubernetes, namespace,
serviços e ambientes. Não substitua um `.env` já configurado. NLI requer o modelo
local em cache; consulte o [guia operacional](docs/operacao.md).
`requirements-ambiente.lock` registra as dependências operacionais instaladas,
incluindo transitivas e a interface.

## Depurar no VS Code

Abra a pasta do projeto no VS Code e instale as extensões recomendadas **Python**
e **Python Debugger**, da Microsoft. As configurações em `.vscode/launch.json`
usam o Python 3.12 de `.venv/Scripts/python.exe` no Windows.

1. Abra um arquivo Python e marque um breakpoint clicando à esquerda do número da linha.
2. Em **Executar e Depurar** (`Ctrl+Shift+D`), selecione um dos perfis:
   - **KubeInsight: Web (Streamlit)**: abre a interface usando as configurações do `.env`.
   - **KubeInsight: CLI (demo, sem NLI)**: permite consultar dados fictícios pelo terminal.
   - **KubeInsight: Testes offline**: executa `scripts/testar.py` com breakpoints.
3. Pressione `F5`. Na interface web, faça a ação que executa a linha marcada;
   na CLI, digite uma pergunta no terminal integrado.

Use `F10` para avançar uma linha, `F11` para entrar em uma função e `F5` para
continuar. Variáveis e pilha de chamadas ficam no painel de depuração.
Para depurar bibliotecas externas, altere `justMyCode` para `false` no perfil.

## Exemplos

- `Tem algum erro hoje work pesquisa de preço?`
- `Investigue o pod do auth.`
- `Consulte os pods e as métricas do worker-email.`
- `Consulte os erros históricos do auth em Homolog.`
- `E as métricas dele?`

Pedidos de investigação leem estados, eventos e amostras de logs desde 00h de
hoje em Brasília. Erros históricos usam a aplicação e o ambiente cadastrados.
“Investigações” consulta registros já salvos no banco. A ausência de registros,
logs ou marcadores de erro não comprova ausência de falhas.

## Organização operacional

| Caminho | Finalidade |
|---|---|
| `app.py` | Entrada do Streamlit |
| `src/kubeinsight/ui/` | Interface web, CLI, sessão visual e renderização |
| `src/kubeinsight/aplicacao/` | Conversa, composição das dependências, proteção das ferramentas e apresentação |
| `src/kubeinsight/dominio/` | Contratos, interpretação de consultas, relevância e sinais dos logs |
| `src/kubeinsight/ferramentas/` | Leituras de Kubernetes, diagnóstico, investigações e RAG |
| `src/kubeinsight/persistencia/` | Memória SQLite e migrações |
| `src/kubeinsight/recuperacao/` | Índices FAISS, evidências e proveniência |
| `src/kubeinsight/validacao/` | Verificação factual, coerência e NLI |
| `src/kubeinsight/infraestrutura/` | Configuração, caminhos, budgets e auditoria |
| `src/kubeinsight/academia/` | Construtos didáticos, modo DUMMY e métricas de avaliação |
| `evaluation/` | Datasets e protocolos de avaliação |
| `tests/` | Regressões estruturais do projeto |
| `scripts/iniciar.ps1` | Inicialização da interface ou CLI |
| `scripts/preparar_tokenizador.py` | Preparo explícito do vocabulário local |
| `scripts/atualizar_indice.py` | Atualização, migração e rollback do índice |
| `data/` | Bancos, sessões, origem dos logs, índices, cache e auditoria |
| `.env` / `.env.example` | Configuração local e modelo sem credenciais |
| `docs/operacao.md` | Uso diário e manutenção |
| `docs/arquitetura.md` | Responsabilidade dos módulos, fluxo e trilha de estudo |
| `docs/guia-correcao.md` | Roteiro de verificação e limites da integração acadêmica |
| `docs/academico.md` | Migração dos experimentos e execução acadêmica pela aplicação |
| `docs/mapa-aplicacao.json` | Liga as 29 rubricas a funções, áreas e instruções de teste |
| `docs/enunciado.txt` | Fonte integral usada para conferir a entrega |
| `docs/fluxo-aplicacao.md` | Caminho da pergunta, responsabilidades e limites |
| `artifacts/` | Evidências e resultados da execução acadêmica |

`academia/demo.py` também fornece contratos usados pela fábrica em modo real;
isso não substitui consultas reais por dados DUMMY. `academia/conceitos.py`,
`academia/avaliacao.py` e `persistencia/migracoes.py` dão apoio aos experimentos.
Os aliases antigos foram removidos. Imports e novos desenvolvimentos usam
diretamente os módulos das subpastas, sem uma segunda árvore de nomes.

Notebooks, scripts Jupyter, backups duplicados e temporários não fazem parte
da árvore ativa. Os datasets, testes, documentos, ferramentas de avaliação e
evidências datadas foram preservados porque o enunciado exige reproduzir os
resultados. As remoções constam em `artifacts/limpeza-aplicacao.json`.

No front, use **Conversar**, **Várias consultas** e **Minhas anotações** para o
uso diário. As respostas começam por um resumo legível; registros completos e
auditoria abrem ao ativar os detalhes da consulta. Horários são apresentados em Brasília.

Ative **Opções avançadas** para escolher Function calling/ReAct, inspecionar
busca e índice, comparar planos e acessar **Avaliações e rubricas**. Essas
funções acadêmicas continuam executáveis e utilizam os mesmos módulos.

As ferramentas fazem leituras GET/SELECT. OpenAI e embeddings podem consumir a
conta configurada. O rastreamento do chat no LangSmith é opcional: configure
`LANGSMITH_TRACING=true`, `LANGSMITH_PROJECT=kubeinsight-app` e uma
`LANGSMITH_API_KEY` válida no `.env`, depois reinicie a aplicação. As consultas,
respostas e chamadas de ferramentas passam a ser enviadas ao projeto indicado;
as conversas ficam agrupadas por sessão. Isso funciona durante o uso normal,
sem executar `scripts/avaliar_langsmith.py`. Use `LANGSMITH_TRACING=false` e
reinicie para desativar.

Para avaliar automaticamente durante o uso, habilite `LANGSMITH_EVALUATION=true`
e configure `LANGSMITH_DATASET=kubeinsight-app-uso`. Cada conversa recebe feedbacks
de fluxo, ferramentas, citações e NLI disponível. As perguntas entram em datasets
separados por modo (`-real`/`-demo`), sem gabaritos automáticos. A publicação roda
em segundo plano e pode ser acompanhada em **Avaliações e rubricas**. Essas
métricas não certificam a correção semântica da resposta. Veja os denominadores,
limites e estados de envio no [guia de operação](docs/operacao.md).
