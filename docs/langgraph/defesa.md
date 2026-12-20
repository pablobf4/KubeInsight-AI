# Defesa em vídeo | KubeInsight AI

Reserve cerca de oito minutos para a demonstração. Grave tela e webcam. Deixe a janela da
aplicação visível, esconda notificações, feche o .env e não compartilhe a tela de credenciais.
O roteiro orienta a apresentação. As consultas e a decisão devem ocorrer durante a gravação.

## Preparação

Em um terminal PowerShell na raiz, com Python 3.12 e o ambiente virtual ativo, instale
`python -m pip install -r requirements-producao.txt -r requirements-ui.txt`.
Execute `python scripts/defesa_langgraph.py` para abrir o Streamlit local em modo DUMMY.
O iniciador usa o mapa de serviços fictício da avaliação e desliga a telemetria externa.
Se o modelo NLI não estiver disponível, a coleta continua e a síntese fica inconclusiva.

## Sequência sugerida

| Tempo | Ação na tela | O que explicar |
|---|---|---|
| 0:00 a 0:40 | Apresente o aviso de dados fictícios e a estratégia Supervisor nas opções avançadas. | O assistente investiga serviços Kubernetes com acesso de leitura. O agente anterior concentrava coleta e coordenação. |
| 0:40 a 2:00 | Pergunte “Consulte pods, erros e investigações do auth em Homolog”. Abra as delegações e a revisão. | Confirme que o histórico assume duas leituras e o Kubernetes uma. Mostre as referências que voltam ao supervisor. |
| 2:00 a 2:40 | Digite “E as métricas dele?” na mesma conversa. | A thread recupera o serviço. A janela contém pares de perguntas e resumos. O histórico de ferramentas fica restrito ao turno. |
| 2:40 a 4:10 | Em nova conversa, peça “Investigue o pod do auth em Homolog”. Pare na tela de autorização e aprove ao vivo. | Mostre o serviço e as ações permitidas. A leitura detalhada de logs aguarda uma pessoa. A retomada usa o checkpoint da mesma sessão. |
| 4:10 a 5:10 | Abra a explicação dos votos de memória. | O OOMKilled ocorreu antes. O estado atual é CrashLoopBackOff. O apoio de 40% fica abaixo do limiar de 60%. Não declare causa confirmada. |
| 5:10 a 6:00 | Repita o pedido de investigação e escolha consultar somente os pods. | Mostre que a trajetória contém consultar_pods e não inclui investigar_pods. A edição restringiu a leitura. |
| 6:00 a 7:10 | Abra Opções avançadas, Ferramenta avançada e Avaliações e rubricas. Expanda LangGraph e CrewAI. | Explique as diferenças entre fato na resposta, atribuição de ferramenta e sequência de agentes. Mostre a mesma política nos dois frameworks. |
| 7:10 a 8:00 | Exiba o relatório e a matriz de critérios. | Identifique as integrações realmente verificadas, as pendências de produção e o que falta medir com dados representativos. |

## Mostrar a correção no vídeo

No trecho final, abra a página 7 do relatório ou os dois traces em abas separadas.
[Antes](https://smith.langchain.com/o/9654b558-a63b-42e0-a383-cbec89abb0ef/projects/p/2da9616d-98e5-47f2-adab-5f9e82f67a5c/r/18ea6cac-27df-46da-8e27-82beb0131caf?trace_id=18ea6cac-27df-46da-8e27-82beb0131caf&start_time=2026-12-15T08:47:49.828038) e [depois](https://smith.langchain.com/o/9654b558-a63b-42e0-a383-cbec89abb0ef/projects/p/2da9616d-98e5-47f2-adab-5f9e82f67a5c/r/21cf1a0e-cc52-4fe1-a82f-266c29c59d3a?trace_id=21cf1a0e-cc52-4fe1-a82f-266c29c59d3a&start_time=2026-12-18T00:08:54.830732). Em cada trace, abra a saída de /supervisor no caso revisao.
Mostre a divergência entre o início em 15/12/2026 e a linha de 31/12/2025.
Na nova execução, destaque que a mensagem informa falta de linhas no intervalo.
O estado anterior OOMKilled continua visível porque vem do estado do contêiner.
Explique que o erro de filtragem ocorreu na API local com dados DUMMY.
O experimento tinha recebido nota máxima porque o avaliador só procurava fatos e ressalvas.

## Conferência antes do envio

- Reproduza o vídeo e confira áudio, webcam, legibilidade das consultas e ausência de segredos.
- Confira se uma delegação, seu retorno e uma intervenção humana ficaram visíveis.
- Se o LangSmith estiver acessível, mostre o trace do experimento atual, distinguindo o ensaio fictício do incidente real.
- Envie a gravação ao Google Drive institucional do aluno Infnet e habilite a visualização para qualquer pessoa com o link. Teste o link em janela privada.
- Anexe o código, o PDF e o registro de avaliação. Não apresente os testes locais como prova de execução em produção.
