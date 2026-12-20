# Auditoria arquitetural do KubeInsight AI

## Limites da versão anterior

O [supervisor anterior](../../src/kubeinsight/grafos/supervisor_v1.py) já invocava subgrafos.
Visto como uma unidade, porém, seu nó especialista escolhia a arquitetura, preparava a mensagem,
selecionava as ferramentas e interpretava as observações. Incluir outro papel obrigava a editar
esse mesmo nó. A primeira ferramenta da lista determinava a ordem e a revisão temporal substituía
a proposta sem registrar o peso de cada parecer. Uma exceção de modelo podia interromper a coleta.

## Mecanismos e padrões

| Mecanismo | Padrão | Decisão implementada |
|---|---|---|
| Seleção do especialista | Agent Router por capacidades | Cruzar pedidos pendentes com as habilidades dos cartões. Escolher a maior cobertura. Em empate, respeitar a ordem de registro. |
| Delegação e composição | Supervisor hierárquico | Cada AgentTool encapsula um especialista e expõe uma StructuredTool. O supervisor passa somente a lista autorizada e recebe referências da tarefa A2A. |
| Cooperação no turno | Blackboard de escopo local | Os especialistas publicam observações por papel. O diagnóstico lê os sinais e publica um voto. O auditor consulta ambos e publica pendências. O supervisor volta a distribuir somente leituras pendentes. |
| Divergência sobre memória | Consenso ponderado | Votar sobre priorizar a investigação da memória. O resultado permanece uma hipótese. |
| Publicação | Instruction Fidelity Auditing | Conferir o pedido autorizado contra escopo, passos e fontes da visão estruturada. Bloquear desvios e sinalizar omissões. |

O [AgentTool](../../src/kubeinsight/grafos/agent_tools.py) é um adaptador do projeto sobre LangChain.
As ferramentas de Kubernetes usam ReAct e o especialista histórico usa Plan-and-Execute.
O [grafo](../../src/kubeinsight/grafos/supervisor.py) controla o quadro em memória. A persistência
da conversa é separada. Os agentes não gravam logs no quadro. Não há negociação de ofertas
Contract-Net nem transferência de controle entre pares como em Swarm.

## O que mudou na execução

Na [demonstração](../../artifacts/padroes-dummy.json), o pedido de pods, erros e investigações
acionou primeiro Kubernetes na versão anterior. Na nova versão, histórico cobria duas leituras
e Kubernetes cobria uma. Histórico foi chamado primeiro. As três leituras foram preservadas.
Esse resultado comprova mudança de rota. A quantidade de chamadas permaneceu igual.

O diagnóstico considera qualquer OOMKilled ao sugerir investigação de memória e tem peso 2.
O auditor temporal exige ocorrência atual e tem peso 3, pois o alvo é o incidente atual.
Com 60% de apoio a um lado, sua decisão prevalece. Abaixo desse limiar para ambos, a regra
solicita revisão humana. Com os pesos fixos 2 e 3 não há empate. O teste 1 e 1 exercita essa
alternativa. Os pesos são uma escolha de projeto sem calibração estatística.

Na execução DUMMY, CrashLoopBackOff era atual e OOMKilled pertencia à execução anterior.
O voto favorável obteve 2 de 5 pontos. O supervisor não priorizou a hipótese. Se faltarem
leituras, a coleta incompleta prevalece sobre os votos. A demonstração usa autorização simulada.

## Fidelidade das instruções

O [auditor](../../src/kubeinsight/grafos/auditor.py) recebe o recorte autorizado, inclusive
eventuais edições humanas. Verifica serviço, ambiente, aplicação, pod e período. Compara
as fontes solicitadas, executadas e exibidas. Uma leitura omitida resulta em resposta parcial.
Uma fonte extra ou argumento divergente impede a publicação da visão e do texto técnico.
O [teste de integração](../../tests/test_padroes.py) troca o ambiente antes da publicação e
confirma o bloqueio. A regra não detecta erros de interpretação que já estejam no recorte
inicial nem substitui a verificação semântica das afirmações.

## Reprodução

Parta do [ambiente principal](plano.md) com Python 3.12. A comparação usa um segundo ambiente
para não alterar as dependências da aplicação.

```powershell
python scripts/demonstrar_padroes.py
python -m venv data/crew
data/crew/Scripts/python.exe -m pip install -r requirements-crew.txt
python scripts/comparar_auditores.py
```

O [script](../../scripts/comparar_auditores.py) também aceita `--crew-python CAMINHO`.
Os dois processos usam diretórios temporários, sem carregar o .env do projeto. A mesma
[política](../../src/kubeinsight/grafos/fidelidade.py) evita confundir diferenças de regra
com diferenças entre frameworks. A amostra cobre acerto, ambiente divergente, omissão,
fonte extra, serviço incorreto e perda do período.

## Resultado da comparação em 14/12/2026

O [registro por caso](../../artifacts/auditores.json) contém as decisões e os motivos.
Cada framework teve uma rodada de aquecimento e três rodadas medidas. Cada medição começa
com uma nova instância do fluxo e termina com a decisão. Exclui a inicialização do processo
e as importações. O LangGraph compila um StateGraph com três nós. O CrewAI conecta três
métodos de Flow através de start e listen.

| Implementação | Decisões esperadas | Execuções medidas | Mediana | Chamadas a LLM |
|---|---:|---:|---:|---:|
| LangGraph 1.2.18 | 6/6 | 18 | 4,468 ms | 0 |
| CrewAI 1.15.52 | 6/6 | 18 | 64,211 ms | 0 |

Os dois auditores liberaram a resposta correta, marcaram a omissão como parcial e bloquearam
os quatro desvios restantes. A política é determinística. Não houve custo de tokens. O tempo
mede a orquestração local desse componente e varia conforme a carga da máquina. Não permite
prever a latência de agentes com chamadas remotas. Mantemos o LangGraph pela integração com
os checkpoints de sessão e os subgrafos já testados, pela paridade de decisões e pelo menor
tempo observado neste ensaio.
