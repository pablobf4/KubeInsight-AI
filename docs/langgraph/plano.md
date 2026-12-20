# KubeInsight AI · segunda entrega em 21/12/2026

Base preservada em `main`, revisão `bed38b6`. Trabalho em `codex/langgraph-multiagente`.
Prazo informado pelo aluno. A matriz segue a ordem das 29 perguntas do enunciado da segunda disciplina.

## Primeiro marco executável

Em Python 3.12, a partir da raiz, com ambiente virtual ativo no PowerShell, execute

```powershell
python -m pip install -r requirements-langgraph.txt
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -p "test_langgraph*.py" -v
$env:KUBEINSIGHT_AGENT = "langgraph"
$env:LANGSMITH_TRACING = "false"
python -m kubeinsight --modo demo --sem-nli --sessao aula --pergunta "Consulte pods do auth em Homolog"
python -m kubeinsight --modo demo --sem-nli --sessao aula --pergunta "E as métricas dele?"
```

O [teste](../../tests/test_langgraph_react.py) exercita o [grafo](../../src/kubeinsight/grafos/react.py)
com ModeloDemo e a ferramenta protegida de pods. O retorno final é um rascunho interno.
CLI e Streamlit usam o [integrador compartilhado](../../src/kubeinsight/aplicacao/integrador.py).
No Streamlit, abra as opções avançadas e escolha **LangGraph (ReAct)**. O padrão continua sendo
`tools`. As estratégias anteriores usam outro histórico.

O [grafo de sessão](../../src/kubeinsight/grafos/checkpoints.py) usa SqliteSaver em
`data/sessoes/langgraph.db`. A thread deriva de modo, usuário e sessão. Se uma exceção
interromper o nó de investigação, repetir a mesma pergunta e seleção retoma o nó inteiro.
As leituras podem se repetir. O grafo interno de coleta não persiste mensagens das ferramentas.
O histórico ativo inclui até 100 pares de pergunta e resumo, limitados ao menor valor entre
2.500 tokens estimados e um terço do orçamento de entrada. Essa janela não apaga checkpoints antigos.
O banco contém perguntas e escopos locais. Não distribuí-lo com a entrega.
Os [testes de sessão](../../tests/test_langgraph_sessao.py) cobrem retomada, isolamento e janela.

## Decisões e sequência

O integrador atual é um **Router** no nível da aplicação. Separa consultas gerais, esclarecimentos
e investigação específica, restringindo as ferramentas por intenção. O planejamento de uma consulta
específica é uma Chain. O novo ciclo ReAct cobre por enquanto apenas a coleta dessa última rota.

O supervisor separa investigação do cluster e histórico. Os dois especialistas devolvem
referências para a revisão temporal. O auditor final verifica o recorte autorizado e
a presença de todas as fontes. Consulte o [redesenho](padroes.md) e o [roteiro de defesa](defesa.md).

## Conferência de 14/12/2026

Foram 23 critérios testados, três documentados, dois com evidência parcial e um em aberto.
O [ensaio com GPT-4o-mini](../../artifacts/supervisor-openai.json) usou ferramentas DUMMY e
NLI local. A consulta de pods e métricas teve cinco afirmações validadas e 2.010 tokens em três
chamadas. Não houve acesso a cluster real. O número de afirmações não mede precisão diagnóstica
nem estabelece a causa de incidentes.

Para repetir a prova de transição, rode `python scripts/validar_transicao.py` ou acrescente
`--nli` com o modelo MoritzLaurer/mDeBERTa-v3-base-mnli-xnli na revisão registrada em cache.
O comando `python scripts/validar_transicao.py --nli --openai` usa a chave local e consome créditos.
Rode `python scripts/testar.py --langgraph` para atualizar a contagem de regressões. Use a instalação
completa do README. Para gerar o PDF, instale `requirements-relatorio.txt` e rode
`python scripts/relatorio_langgraph.py` com os artefatos da execução disponíveis.

## Matriz de aceitação

**T** indica implementação testada com ferramentas DUMMY. **P** indica evidência parcial.
**A** indica critério em aberto. **Documentado** identifica a análise escrita.
Os módulos são relativos a `src/kubeinsight/`. Scripts, testes e artefatos ficam na raiz do repositório.
O [registro da suíte](../../artifacts/testes-langgraph.json) é independente da primeira entrega.

### 1 · Grafo individual — test_langgraph_react.py

| ID | Estado | Componente | Teste e evidência exigida |
|---|---|---|---|
| 1.1 | T | grafos/react.py, aplicacao/integrador.py | [Transição com NLI local](../../artifacts/transicao-nli.json). As três estratégias preservaram rotas, fontes, estados e contagens de afirmações nos três casos. |
| 1.2 | T | grafos/checkpoints.py | test_langgraph_sessao.py confirma retomada em outro processo, reexecução após falha e isolamento por usuário e sessão. |
| 1.3 | T | grafos/checkpoints.py | test_janela descarta o turno antigo acima do orçamento e mantém pares inteiros. Chamadas e retornos ficam restritos ao turno ativo. |
| 1.4 | T | plano.md, aplicacao/integrador.py | [Roteamento](../../artifacts/transicao-nli.json) operacional, histórico e esclarecimento sem chamada. |
| 1.5 | T | grafos/react.py | [Ciclo e limite](../../artifacts/transicao-nli.json). Duas ferramentas no mesmo passo e teste com modelo repetitivo. |
| 1.6 | T | grafos/plan_execute.py | [Comparação local](comparacao.md) com 48 execuções. Avaliação semântica com modelo real pendente. |

### 2 · Coordenação — test_supervisor.py

| ID | Estado | Componente | Teste e evidência exigida |
|---|---|---|---|
| 2.1 | T | grafos/supervisor.py | [Delegação e composição](../../artifacts/supervisor-dummy.json) com dois especialistas. |
| 2.2 | T | grafos/supervisor.py | [Fluxo hierárquico](orquestradores.md) e retorno ao supervisor. |
| 2.3 | Documentado | [Comparação](orquestradores.md) | LangGraph e CrewAI por persistência, pausas, isolamento e rastreabilidade. |
| 2.4 | T | grafos/supervisor.py | Estado Coordenacao e projeção de sinais sem mensagens de logs no parecer. |
| 2.5 | T | scripts/demonstrar_supervisor.py | Comparação de cobertura após falha simulada e revisão temporal do OOMKilled. |

### 3 · Governança — test_governanca.py

| ID | Estado | Componente | Teste e evidência exigida |
|---|---|---|---|
| 3.1 | T | grafos/a2a.py | Cartões, tarefas assíncronas locais, estados e referências. Transporte interno. |
| 3.2 | Documentado | [Análise de riscos](riscos.md) | Aplicabilidade econômica do ACP. |
| 3.3 | T | ui/cli.py, ui/web.py | Resultado JSON e eventos de progresso durante a execução. |
| 3.4 | T | grafos/checkpoints.py | [Decisão humana com dados fictícios](../../artifacts/checkpoint-humano-dummy.json). Edição e rejeição testadas. |
| 3.5 | T | grafos/governanca.py | Rejeitar sobreposição na mesma thread e permitir outra conversa. |
| 3.6 | T | aplicacao/protecao.py, grafos/governanca.py | [Riscos e controles](riscos.md) de escopo, falsa certeza, intervenção e responsabilização. |

### 4 · Produção — test_avaliacao_multiagente.py

| ID | Estado | Componente | Teste e evidência exigida |
|---|---|---|---|
| 4.1 | T | infraestrutura/api.py | [LangServe local](producao.md) com cinco execuções HTTP e identificadores. |
| 4.2 | T | infraestrutura/api.py | [Cinco traces](../../artifacts/traces-langsmith.json) conferidos pelo ID do LangServe, com 218 execuções no total. |
| 4.3 | T | persistencia/pgvector.py | [PGVector local](../../artifacts/pgvector-local.json) e [imagem do Supabase](../../artifacts/supabase-local.json) testados em Docker. [Supabase hospedado](../../artifacts/supabase-hospedado.json) validado com TLS e dados fictícios. |
| 4.4 | T | [Dataset](../../evaluation/multiagente.json) | Cinco casos com delegação, auditoria e recuperação. [Experimento publicado](../../artifacts/multiagente-langsmith.json) com 15 notas máximas. |
| 4.5 | T | scripts/avaliar_multiagente.py | [Resultados HTTP locais](../../artifacts/multiagente-local.json) por resposta, passo e trajetória. |
| 4.6 | P | academia/demo.py | [Falha temporal identificada no LangSmith e corrigida](producao.md#incidente-de-janela-temporal). API local com dados fictícios. Falta comprovar uso em produção. |

### 5 · Redesenho — test_padroes.py

| ID | Estado | Componente | Teste e evidência exigida |
|---|---|---|---|
| 5.1 | Documentado | [Auditoria arquitetural](padroes.md) | Mapeamento dos mecanismos e suas limitações. |
| 5.2 | T | grafos/supervisor.py | [Comparação das rotas](../../artifacts/padroes-dummy.json) com seleção por habilidades. |
| 5.3 | T | grafos/supervisor.py | Divergência temporal com pesos 2 e 3. Empate exercitado em teste separado. |
| 5.4 | T | grafos/auditor.py | Instruction Fidelity Auditing com bloqueio antes da publicação e sinalização de omissão. |
| 5.5 | T | grafos/agent_tools.py | Supervisor anterior preservado e especialistas encapsulados em ferramentas hierárquicas. |
| 5.6 | T | scripts/comparar_auditores.py na raiz | [LangGraph e CrewAI](../../artifacts/auditores.json) comparados em seis casos determinísticos, sem uso de LLM. |

## Conferência final

- Reproduzir o código DUMMY sem credenciais em ambiente limpo e testar o modo real separadamente.
- Gerar `pablo_caricio_de_barros_ai-agents_langgraph-multiagent.pdf` com decisões por etapa, limites, resultados e referências às evidências.
- Conferir acesso ao dataset, avaliadores, resultados e traces de produção no LangSmith.
- Gravar tela e webcam com delegação, composição e intervenção real. Revisar áudio, ocultar segredos e conferir acesso por link no Drive institucional.
