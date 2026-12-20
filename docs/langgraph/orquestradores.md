# Supervisão de consultas de Kubernetes

## Reprodução

Com o [ambiente da segunda entrega](plano.md) ativo, rode na raiz do projeto

```powershell
python scripts/demonstrar_supervisor.py
$env:PYTHONPATH = "src"
$env:LANGSMITH_TRACING = "false"
$env:KUBEINSIGHT_AGENT = "supervisor"
python -m kubeinsight --modo demo --sem-nli --sessao defesa --pergunta "Consulte pods, métricas, erros e investigações do auth em Homolog"
```

No Streamlit, escolha **Opções avançadas → Estratégia de execução → LangGraph (Supervisor)**.
O painel de delegações mostra a execução após o término. Consultas gerais e pedidos de
esclarecimento seguem as rotas originais. O supervisor atende investigações individuais.

## Fluxo hierárquico e contrato

```mermaid
flowchart TD
  S[Supervisor] -->|Pods, diagnóstico e métricas| K[Kubernetes · ReAct]
  S -->|Erros e investigações| H[Histórico · Plan-and-Execute]
  K --> S
  H --> S
  S -->|Fim da coleta| D[Diagnóstico]
  D --> A[Auditor]
  A -->|Uma nova tentativa das leituras pendentes| S
  A -->|Revisão final| C[Composição pelo supervisor]
```

O [supervisor](../../src/kubeinsight/grafos/supervisor.py) escolhe os especialistas por regras
de intenção. Os dois especialistas usam o mesmo modelo com ferramentas distintas e subgrafos
privados. A execução sequencial facilita rastrear a origem de cada observação no coletor local.
O diagnóstico e a auditoria são nós determinísticos. O auditor verifica cobertura e distingue
um término anterior por OOMKilled de evidência sobre a causa atual. Essa verificação não substitui o NLI.

| Informação | Quem recebe | Duração |
|---|---|---|
| Pergunta sanitizada, seleção, escopo e resumos | Sessão e integrador | Checkpoint SQLite |
| Pergunta original sanitizada, resumos e intenções restritas | Especialista convocado | Uma delegação |
| Mensagens de ferramenta e rascunhos | Subgrafo que os produziu | Uma delegação |
| Referência numérica da tentativa, ferramenta, estado e sinais temporais | Supervisor, diagnóstico e auditor | Turno e relatório de coordenação |
| Evidências detalhadas | Coletor local, validação e apresentação | Fluxo da consulta |

As referências começam em 1 e apontam para a trajetória completa. Na recuperação, a falha
continua na trajetória e a leitura bem-sucedida segue para a síntese. Uma segunda falha
encerra o fluxo como parcial. A repetição cobre retornos com erro, resultados parciais
e omissões. Uma exceção não tratada do modelo ainda encerra o executor.

## O que mudou na execução

O [registro de quatro casos DUMMY](../../artifacts/supervisor-dummy.json) inclui uma consulta
com os dois especialistas, a revisão de um OOMKilled anterior e duas execuções com a primeira
leitura de pods deliberadamente indisponível. O ReAct isolado terminou com pods pendentes.
O supervisor repetiu somente pods, recuperou a leitura e manteve uma única consulta de métricas.
O NLI estava desativado. A recuperação demonstra cobertura da coleta e a síntese continua inconclusiva.
Os [testes](../../tests/test_supervisor.py) também exercitam falha persistente e ferramenta ausente.

## Escolha do orquestrador

| Critério | LangGraph | CrewAI |
|---|---|---|
| Delegação e isolamento | [Subgrafos com transformação de estado](https://docs.langchain.com/oss/python/langgraph/use-subgraphs) permitem reutilizar os dois grafos testados | [Flows](https://docs.crewai.com/en/concepts/flows) permitem coordenar métodos e equipes. A adaptação exige definir as entradas de cada etapa |
| Persistência | O projeto já testa SqliteSaver com thread por modo, usuário e sessão | [Persistência de Flows](https://docs.crewai.com/en/concepts/flows) permite aplicar @persist por classe ou método com SQLite |
| Revisão humana planejada | [Interrupt e retomada](https://docs.langchain.com/oss/python/langgraph/interrupts) podem usar a thread da sessão | [Human Feedback](https://docs.crewai.com/en/learn/human-feedback-in-flows) permite coleta e roteamento do parecer humano |
| Rastreabilidade no projeto | Eventos locais vinculam delegações e tentativas. Falta verificar os traces multiagente no LangSmith | A mesma correlação ainda precisa ser implementada e testada no segundo framework |

Manter LangGraph permite reutilizar os dois subgrafos e os testes de retomada entre processos.
A comparação acima é documental. A [etapa 5.6](padroes.md) complementa a análise com
uma execução do mesmo auditor nos dois frameworks e descreve o redesenho do supervisor.
