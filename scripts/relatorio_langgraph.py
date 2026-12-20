"""Gera o relatório da segunda disciplina com as evidências registradas no repositório."""
from collections import Counter
import json
from pathlib import Path
import re

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "relatorio-video/pdf/pablo_caricio_de_barros_ai-agents_langgraph-multiagent.pdf"
PDF.parent.mkdir(parents=True, exist_ok=True)
W, H = A4
X, L = 46, W - 92
NAVY, TEAL, SLATE, PALE, WHITE = "#102C40", "#006E68", "#415969", "#EAF4F3", "#FFFFFF"
S, B = "Helvetica", "Helvetica-Bold"


def ler(nome):
    return json.loads((ROOT / "artifacts" / (nome+".json")).read_text(encoding="utf8"))


matriz = (ROOT/"docs/langgraph/plano.md").read_text(encoding="utf8")
itens = re.findall(r"^\| (\d\.\d) \| (\w+) \|", matriz, re.M)
ids = [f"{i}.{j+1}" for i, n in enumerate([6,5,6,6,6],1) for j in range(n)]
if [k for k, v in itens] != ids:
    raise ValueError("A matriz deve cobrir os 29 critérios em ordem.")
estados = Counter(v for k, v in itens)
suite = ler("testes-langgraph")
transicao = ler("transicao-nli")
llm = ler("supervisor-openai")["casos"][0]
avaliacao = ler("multiagente-langsmith")
experimento = avaliacao["resultados"]
traces = ler("traces-langsmith")
if {t["trace_id"] for t in traces} != {r["langserve_id"] for r in experimento}:
    raise ValueError("Os traces não correspondem ao experimento LangSmith.")
comparacao = ler("langgraph/1.6/comparacao")["resumo"]
humano = ler("checkpoint-humano-dummy")
padroes = ler("padroes-dummy")
auditores = ler("auditores")
pg = ler("supabase-hospedado")
pdf = Canvas(str(PDF), pagesize=A4, invariant=True)
pdf.setAuthor("Pablo Caricio de Barros")
pdf.setTitle("KubeInsight AI | LangGraph e sistemas multiagente")


def bloco(x, topo, largura, altura, cor):
    pdf.setFillColor(HexColor(cor))
    pdf.rect(x, H-topo-altura, largura, altura, stroke=0, fill=1)


def txt(x, topo, texto, tam=11, fonte=S, cor=NAVY):
    texto = str(texto)
    if x + pdf.stringWidth(texto, fonte, tam) > W-27:
        raise ValueError(texto)
    pdf.setFillColor(HexColor(cor))
    pdf.setFont(fonte, tam)
    pdf.drawString(x, H-topo, texto)


def pagina(secao, titulo, fonte):
    global y
    n = pdf.getPageNumber()
    pdf.bookmarkPage(str(n))
    pdf.addOutlineEntry(titulo, str(n))
    bloco(0, 0, W, 7, TEAL)
    txt(X, 43, "KUBEINSIGHT AI    /    "+secao.upper(), 9, B, TEAL)
    txt(W-128, 43, "INFNET    /    2026", 9, B, SLATE)
    txt(X, 91, titulo, 25, B)
    bloco(X, 768, L, 1, "#C4D5D8")
    txt(X, 787, fonte, 8.6, S, SLATE)
    txt(X, 809, "Pablo Caricio de Barros   /   LangGraph e sistemas multiagente", 8.8, B, TEAL)
    txt(W-83, 809, f"{n:02d} / 12", 9, B)
    y = 125


def fim():
    if y > 769:
        raise ValueError((pdf.getPageNumber(), y))
    pdf.showPage()


def p(texto, destaque=False):
    global y
    tam, passo = (13, 18) if destaque else (11.3, 15.7)
    for linha in simpleSplit(texto, S, tam, L):
        txt(X, y, linha, tam, S, NAVY if destaque else SLATE)
        y += passo
    y += 11


def h(texto):
    global y
    y += 6
    txt(X, y, texto, 14, B, TEAL)
    y += 23


def tabela(larguras, linhas, altura=27):
    global y
    for j, linha in enumerate(linhas):
        bloco(X, y-14, L, altura, NAVY if not j else PALE if j % 2 else "#F5F8FA")
        x = X
        for i, (s, largura) in enumerate(zip(linha, larguras, strict=True)):
            fonte = B if not j or not i else S
            tam = 10
            while pdf.stringWidth(str(s), fonte, tam) > largura-16:
                tam -= .2
            if tam < 8:
                raise ValueError(s)
            txt(x+8, y-4+altura*.32, s, tam, fonte, WHITE if not j else NAVY)
            x += largura
        y += altura
    y += 14


def fluxo(passos):
    global y
    largura = L / len(passos)
    for i, (titulo, subtitulo) in enumerate(passos):
        x = X + i*largura
        bloco(x, y-10, largura-3, 56, TEAL if i == 0 else NAVY)
        txt(x+9, y+10, titulo, 10.5, B, WHITE)
        txt(x+9, y+29, subtitulo, 9, S, "#B8E6DF")
    y += 73


def numero(n):
    return f"{n:,}".replace(",", ".")


pagina("Relatório técnico", "Investigação de incidentes Kubernetes", "Base do projeto: bed38b6   /   Evidências de 14 a 17 de dezembro de 2026")
p("Como investigar uma falha sem transformar uma ocorrência anterior em uma explicação indevida para o estado atual?", True)
fluxo([("01   Escopo", "Serviço e período"), ("02   Coleta", "Agentes de leitura"),
       ("03   Revisão", "Sinais e instruções"), ("04   Resposta", "Fatos e limites")])
h("O problema observado")
p("Na demonstração, o container estava em CrashLoopBackOff e a execução anterior terminara com OOMKilled. O diagnóstico sugeriu investigar memória. A revisão temporal impediu que esse evento anterior fosse usado como explicação suficiente da falha atual.")
h("O que foi verificado")
tabela([167,336], [("Evidência", "Resultado"),
    ("Regressão local", f"{suite['testes']} testes, {suite['falhas']} falhas, {suite['erros']} erros e {suite['ignorados']} ignorados"),
    ("Avaliação HTTP", "5 cenários do supervisor em API LangServe local"),
    ("Intervenção humana", "Aprovação de leitura fictícia e retomada em outro processo"),
    ("Modelo externo", "GPT-4o-mini com ferramentas DUMMY e NLI local")])
h("Alcance da entrega")
p("O sistema combina leitura de pods e métricas, informações históricas e investigações registradas. O uso de ferramentas fictícias permite repetir a defesa sem credenciais. As consultas reais ao cluster ficam fora desta avaliação.")
p("O LangSmith registrou cinco traces da API com dados fictícios. A inspeção revelou uma falha temporal corrigida na API local. Falta evidência de uso em produção.")
fim()

pagina("01   Agente individual", "Do executor ao grafo de estado", "Evidências: artifacts/transicao-nli.json   /   tests/test_langgraph_sessao.py")
p("A aplicação é um Router. O pedido determina se o sistema esclarece uma ambiguidade, consulta vários serviços ou investiga um serviço específico.", True)
h("Decisão de arquitetura")
p("Uma Chain extrai e valida o recorte. Na rota individual, o StateGraph alterna o modelo e o ToolNode. A função tools_condition encerra o ciclo quando não há outra chamada. A resposta publicada passa por seleção de fontes e verificação posterior.")
fluxo([("Modelo", "Solicita leituras"), ("ToolNode", "Pods e métricas"), ("Modelo", "Recebe resultados"), ("Saída", "Verificação de fatos")])
h("Paridade com a primeira entrega")
p("O mesmo conjunto de três perguntas passou pelo AgentExecutor, pelo ReAct em grafo e pelo supervisor. Nas três versões, os estados, as fontes e as contagens abaixo coincidiram. O modelo de orquestração era DUMMY e o verificador mDeBERTa rodou localmente.")
tabela([211,142,150], [("Pedido", "Rota", "Resultado por versão"),
    ("Pods e métricas do auth", "Operacional", "6 afirmações validadas"),
    ("Erros históricos do auth", "Histórico", "8 afirmações validadas"),
    ("E as métricas dele?", "Sem antecedente", "Pede esclarecimento")])
h("Retomada e limites")
p("O SqliteSaver usa uma thread por modo, usuário e sessão. O contexto ativo recebe até 100 pares completos, com teto de 2.500 tokens estimados ou um terço do orçamento, o que for menor. Os logs das ferramentas ficam fora do histórico da conversa.")
p("No teste de repetição, o grafo atingiu cinco passos e interrompeu o ciclo. Uma investigação interrompida pode repetir leituras do nó ao retomar. O escopo de acesso permanece restrito à leitura.")
fim()

pagina("01   Experimento", "ReAct e Plan-and-Execute", "Evidências: artifacts/langgraph/1.6/comparacao.json   /   artifacts/supervisor-openai.json")
p("Para consultas independentes com escopo conhecido, o planejamento explícito reduziu o trabalho de orquestração no ensaio local.", True)
h("Desenho do ensaio")
p("Seis casos, quatro rodadas e uma consulta de aquecimento excluída por estratégia. As execuções alternaram a ordem dos grafos, em sessões isoladas. O cronômetro inclui a persistência local. O modelo simulado forneceu todas as chamadas no primeiro turno.")
a,b = comparacao["langgraph"],comparacao["plan_execute"]
tabela([237,119,147], [("Medida", "ReAct", "Plan-and-Execute"),
    ("Trajetórias corretas", "24 de 24", "24 de 24"), ("Fatos na visão estruturada", "36 de 36", "36 de 36"),
    ("Leituras registradas", a["chamadas"], b["chamadas"]),
    ("Tokens estimados de entrada", numero(a["entrada_estimada"]), numero(b["entrada_estimada"])),
    ("Mediana local", str(a["mediana_ms"]).replace(".",",")+" ms", str(b["mediana_ms"]).replace(".",",")+" ms")])
h("Onde usar cada grafo")
p("O plano evitou reenviar os resultados ao modelo para decidir pelo encerramento. A estimativa de entrada caiu 57,3% e a mediana de tempo caiu 16,7%. Os dois grafos ficaram sem síntese conclusiva porque o NLI estava desligado nesse ensaio.")
p("O histórico usa o plano para consultas independentes. O investigador Kubernetes usa ReAct para admitir decisões após observar o retorno. A vantagem em tarefas dependentes ainda precisa de uma avaliação específica.")
h("Verificação separada com GPT-4o-mini")
tokens = sum(t["total_tokens"] for t in llm["tokens"])
p(f"O supervisor consultou pods e métricas fictícias. O provedor registrou {numero(tokens)} tokens em {len(llm['tokens'])} chamadas. O NLI local validou {llm['afirmacoes']} afirmações. Uma consulta não permite extrapolar o custo médio nem a precisão em incidentes reais.")
fim()

pagina("02   Coordenação", "O supervisor distribui a coleta", "Evidências: artifacts/supervisor-dummy.json   /   artifacts/padroes-dummy.json")
p("O pedido de pods, erros e investigações de um serviço requer duas famílias de fontes. O supervisor encaminha cada leitura ao especialista que pode executá-la.", True)
h("Divisão de responsabilidade")
tabela([130,185,188], [("Papel", "Responsabilidade", "Retorno"),
    ("Supervisor", "Selecionar e compor", "Resposta com pendências"),
    ("Kubernetes", "Pods, métricas e diagnóstico", "Sinais operacionais"),
    ("Histórico", "Erros anteriores e investigações", "Referências recuperadas"),
    ("Diagnóstico", "Propor uma linha de análise", "Hipótese e voto"),
    ("Auditor temporal", "Comparar presente e passado", "Revisão ou nova leitura")])
h("Memória e cooperação")
p("Os especialistas recebem a pergunta sanitizada e um subconjunto de intenções. Seus subgrafos privados conservam as mensagens das ferramentas durante a delegação. O quadro compartilhado registra referências, estados e sinais temporais. A síntese usa as evidências preservadas no coletor local.")
p("A ordem é sequencial. O supervisor espera uma tarefa antes de encaminhar a próxima. O ganho verificado foi a recuperação seletiva de uma leitura. Não se mediu redução de latência por paralelismo.")
h("Verificação cruzada")
p("Uma falha transitória simulada interrompeu a primeira consulta de pods. O ReAct isolado terminou com uma pendência. O supervisor recebeu o parecer do auditor, repetiu apenas a leitura de pods e preservou as métricas. Se a segunda tentativa também falha, a resposta permanece parcial.")
fluxo([("1   Pods", "Falha simulada"), ("2   Métricas", "Leitura preservada"),
       ("3   Auditor", "Solicita só pods"), ("4   Retorno", "Coleta completa")])
fim()

pagina("03   Governança", "A decisão humana antecede os logs", "Evidências: artifacts/checkpoint-humano-dummy.json   /   tests/test_governanca.py")
p("Na sessão de demonstração, o supervisor interrompeu a investigação do serviço auth em Homolog antes de consultar os logs fictícios.", True)
h("Registro da decisão")
d = humano["decisao_humana"]
tabela([130,373], [("Campo", "Valor registrado"), ("Checkpoint", d["id"]), ("Ação do operador", d["acao"]),
    ("Horário UTC", d["data"]), ("Execução retomada", d["run_id"]), ("Síntese sem NLI", d["status"])])
p("A decisão foi tomada pelo operador na conversa com o assistente. Outro processo aplicou Command(resume) ao checkpoint. O teste da interface também exercitou a aprovação. O identificador usado não autentica a identidade de uma pessoa em um servidor compartilhado.")
h("Controles e responsabilidade")
p("Quem opera confere o serviço, o ambiente e o período. Pode rejeitar ou restringir a leitura ao estado dos pods quando o pedido é por serviço. Uma autorização expirada ou com namespace alterado não libera a consulta. Uma transação SQLite impede duas execuções locais sobre a mesma thread.")
p("A equipe de operação avalia fontes ausentes e conclusões divergentes. O mantenedor responde pela revisão das regras e dos acessos. Antes da exposição remota, é necessário autenticar usuários, limitar a retenção dos bancos e conferir se os traces contêm dados sensíveis.")
h("Interoperabilidade e transações")
p("O transporte local segue convenções A2A 0.3. O cartão expõe habilidades, a tarefa recebe um identificador e o progresso chega à interface. Não há servidor A2A externo. O ACP econômico não se aplica porque os agentes não negociam compras nem pagamentos.")
fim()

pagina("04   Infraestrutura", "O que a avaliação HTTP demonstra", "Evidências: artifacts/multiagente-langsmith.json   /   artifacts/supabase-hospedado.json")
p("O LangServe expôs uma fatia do supervisor em loopback. A API aceita identificadores de cinco cenários fixos e cria uma sessão descartável a cada chamada.", True)
h("Métricas por cenário")
rotulos = {"pods":"Pods", "historico":"Histórico", "mista":"Consulta mista", "revisao":"Revisão temporal",
           "recuperacao":"Recuperação"}
tabela([147,85,78,87,106], [("Caso", "Resposta", "Passo", "Trajetória", "Tempo local")] + [
    (rotulos[r["caso"]], *[f"{r['notas'][k]:.0%}" for k in ("resposta","passo","trajetoria")],
     f"{r['ms']:.0f} ms") for r in experimento])
p("A resposta é verificada pela presença de um fato e pela ausência de pendências. O passo compara especialista, ferramenta e escopo. A trajetória avalia a ordem dos agentes, retornos e falhas esperadas. Os testes negativos alteraram um elemento de cada vez para detectar desvios.")
p("O primeiro caso inclui a partida a frio. Os tempos são observações individuais. As cinco sínteses ficaram inconclusivas sem NLI, apesar da presença dos fatos. O conjunto não estima a taxa de acerto em produção.")
h("Recuperação vetorial")
p(f"O ensaio no Supabase com PostgreSQL 17.12, pgvector 0.8.2, TLS e vetores fictícios repetiu a importação {pg['importacoes']} vezes e reabriu a conexão. A filtragem descartou um trecho mais próximo de outra aplicação. Após aplicar ambiente e data, restou a referência 2-Homolog. A base local FAISS continua disponível.")
h("Validação no LangSmith")
notas = [v for r in experimento for v in r["notas"].values()]
p(f"O experimento {avaliacao['experimento']} obteve {notas.count(1)} notas máximas em {len(notas)} avaliações. Os {len(traces)} traces somaram {sum(t['execucoes'] for t in traces)} execuções com {sum(t['erros'] for t in traces)} erros registrados. O cenário de pods simula uma falha e não comprova um incidente real.")
h("Regressão local na busca histórica")
p("Dos seis novos testes, três revelaram problemas com datas inválidas e aplicação em branco. Após a correção, os seis confirmaram a rejeição antes de gerar vetores ou consultar o banco.")
fim()

incidente = ler("incidente-janela")
pagina("04   Monitoramento", "Uma amostra fora da janela", "Evidências: artifacts/incidente-janela.json   /   tests/test_avaliacao_multiagente.py")
p("Ao revisar no LangSmith a resposta do supervisor, encontrei uma linha de 2025 apresentada como parte dos logs do dia em dezembro de 2026. A requisição HTTP havia terminado com sucesso.", True)
h("O que o avaliador deixou passar")
p("O caso revisao recebeu nota máxima por mencionar a execução anterior, preservar a ressalva sobre a causa e seguir a delegação esperada. O avaliador não comparava o horário da linha com o início da coleta. A inconsistência poderia levar o operador a investigar um sinal antigo como se fosse atual.")
h("Diagnóstico e correção")
p("A ferramenta investigar_pods do modo DUMMY filtrava a amostra fixa apenas quando a pergunta especificava um intervalo. Na consulta diária, o título usava a data da coleta e a amostra permanecia sem filtro. A correção aplica os limites da meia-noite de Brasília até a coleta aos logs atuais e anteriores.")
tabela([85,148,270], [("Execução","Início em Brasília","Resultado da consulta"),
    ("Antes","15/12/2026 00:00","Incluiu uma linha de 31/12/2025 às 21:00."),
    ("Depois","17/12/2026 00:00","Informou que a amostra não tinha linhas no período.")])
h("Verificação no LangSmith")
for chave in ("antes", "depois"):
    registro = incidente[chave]
    txt(X, y, chave.capitalize()+"   /   "+registro["trace"], 10, B, TEAL)
    pdf.linkURL(registro["url"], (X,H-y-3,X+L,H-y+11),relative=0)
    y += 21
p("Os IDs acima abrem os traces para usuários do workspace. O teste de regressão falhou em dois horários antes da correção. Depois, confirmou o descarte da amostra antiga e sua inclusão quando ainda pertencia ao dia local. O avaliador agora verifica também o horário da primeira linha ou a indicação de amostra vazia.")
h("Limite da evidência")
p("O defeito surgiu na API LangServe local com dados fictícios. O monitoramento remoto registrou a falha lógica e sua correção. Ainda não há comprovação de um incidente em produção.")
fim()

ampliada = ler("homologacao-ampliada")["casos"]
pagina("04   Homologação", "Diagnóstico com leituras reais", "Evidências: artifacts/homologacao-ampliada.json   /   tests/test_langgraph_sessao.py")
p("O supervisor local usou GPT-4o-mini e mDeBERTa com três serviços de homologação. Dos quatro cenários, um passou de primeira e três precisaram de nova execução.", True)
h("Resultados por consulta")
tabela([146,112,95,150], [("Consulta", "Primeira rodada", "Resultado", "Apoiadas / bloqueadas")] + [
    (titulo, ampliada[i]["status"], ampliada[j]["status"],
     f"{ampliada[j]['apoiadas']} / {ampliada[j]['bloqueadas']}")
    for titulo,i,j in [("C · consulta mista",0,0),("D · histórico por data",1,4),
                       ("E · consulta mista",2,5),("E · investigação",3,6)]])
h("Do trace à correção")
p("No serviço E, o nó planejar rejeitou o plano do agente histórico após a coleta de pods e métricas. O trace registra a rejeição, mas os argumentos foram ocultados. Com uma única leitura autorizada, o planejador agora exige essa ferramenta do provedor. A validação do plano permanece ativa. Na repetição, os dois especialistas concluíram as leituras.")
p("No serviço D, o adaptador de teste comparou datas com e sem fuso. Ele passou a interpretar o campo TimestampUtc sem deslocamento como UTC. O filtro de 27 a 28 de outubro recuperou três registros de erro.")
h("Investigação autorizada")
p("A primeira projeção marcava como parcial toda coleta com texto omitido. Isso provocou novas tentativas bloqueadas. O adaptador passou a preservar o estado da leitura. Na segunda rodada o processamento local analisou 176.419 linhas e identificou oito com marcadores de erro. As duas amostras se sobrepõem. A contagem não determina a causa ou o número de incidentes.")
h("Limites do ensaio")
p("O histórico veio de uma exportação local de setembro e outubro, com até três exemplos sanitizados por consulta. Não houve busca vetorial nesta rodada. Os identificadores foram substituídos. Entradas e saídas ficaram ocultas no LangSmith. O ensaio demonstra correção em homologação e não comprova um incidente em produção.")
fim()

op = ler("operacao-homolog")
pagina("04   Operação", "KubeInsight como serviço local", "Evidências: artifacts/operacao-homolog.json   /   scripts/operacao_homolog.py")
p("O KubeInsight foi iniciado como processo independente no computador do operador. A API recebe consultas autenticadas em 127.0.0.1 e lê os pods e as métricas do Kubernetes de homologação.", True)
h("O que está implantado")
p("O cliente envia um identificador de serviço permitido. O supervisor delega a coleta ao agente Kubernetes, encaminha as evidências ao diagnóstico e recebe o parecer do auditor. O verificador mDeBERTa roda localmente. O GPT-4o-mini recebe observações com identificadores substituídos.")
tabela([210,293], [("Verificação HTTP", "Resultado observado"),
    ("GET /saude", "Processo disponível em " + op["saude"]["ambiente"]),
    ("Consulta sem token", f'HTTP {op["sem_token"]}'),
    ("Tentativa de trocar o contexto", f'HTTP {op["escopo_invalido"]}'),
    ("Consulta autenticada", "Resposta " + op["status"]),
    ("Etapas", " > ".join(op["rota"]))])
h("Correlação com o LangSmith")
p(f'O identificador devolvido pela API localizou {op["execucoes"]} execuções no trace, com {op["erros"]} erros e {op["tokens"]} tokens registrados. A conferência de entradas e saídas confirmou que o conteúdo ficou oculto. O link exige acesso ao workspace.')
txt(X,y,op["trace_id"],10,B,TEAL)
pdf.linkURL(op["url"],(X,H-y-3,X+L,H-y+11),relative=0)
y += 28
h("Limites operacionais")
p("O processo atende uma consulta por vez, aceita três serviços e não oferece leitura de logs. O operador pode consultar a saúde ou encerrar o processo pelo cliente local. A configuração não inclui inicialização automática nem exposição pública.")
p("As falhas das páginas 7 e 8 ocorreram antes desta implantação. Esta execução comprova o funcionamento monitorado do serviço. A comprovação de um incidente em produção permanece pendente.")
fim()

pagina("05   Padrões", "Como a coordenação foi redesenhada", "Evidências: artifacts/padroes-dummy.json   /   evaluation/fidelidade.json   /   tests/test_padroes.py")
p("Na versão anterior, um único nó escolhia a arquitetura, montava o pedido e invocava o especialista. A ordem da lista determinava quem trabalhava primeiro.", True)
h("Reconstrução por mecanismo")
tabela([140,363], [("Padrão", "Aplicação na versão revisada"),
    ("Agent Router", "Seleciona o cartão que cobre mais ferramentas pendentes."),
    ("Supervisor", "Delega a AgentTools com capacidades restritas ao turno."),
    ("Blackboard", "Publica sinais, pareceres e pedidos de nova leitura."),
    ("Consenso", "Combina votos sobre a prioridade da hipótese de memória."),
    ("Instruction Fidelity", "Compara o pedido autorizado com fontes, escopo e trajetória.")])
p("Para o mesmo pedido com três leituras, o histórico passou a ser acionado antes do Kubernetes. Seu cartão cobria duas leituras, e o outro cobria uma. A mudança de rota preservou a cobertura. A equipe mantém uma cópia do supervisor anterior para reproduzir a comparação.")
h("Divergência sobre memória")
v = padroes["revisao"]["consenso"]
tabela([159,83,261], [("Parecer", "Peso", "Critério"),
    ("Diagnóstico", "2", "Considera OOMKilled em qualquer período."),
    ("Auditor temporal", "3", "Exige OOMKilled no estado atual.")])
p(f"O apoio foi de {v['apoio']:.0%}. O sinal era anterior. A regra atribui mais peso à informação atual e exige 60% para priorizar uma hipótese. Não é uma probabilidade calibrada. Pesos iguais foram testados separadamente e acionam a orientação de revisão humana.")
h("Auditoria antes da publicação")
p("A falta de uma fonte produz um resultado parcial. Uma mudança indevida de ambiente bloqueia a saída. A auditoria verifica o recorte estruturado e pode deixar passar um erro anterior de interpretação da pergunta.")
fim()

pagina("05   Comparação", "O mesmo auditor em dois frameworks", "Evidências: artifacts/auditores.json   /   scripts/comparar_auditores.py   /   docs/langgraph/orquestradores.md")
p("LangGraph e CrewAI produziram as mesmas decisões e os mesmos motivos nos seis casos de fidelidade das instruções.", True)
h("Controle do experimento")
p("A política em Python foi mantida constante. O LangGraph executou um StateGraph com três nós. O CrewAI executou três métodos de Flow encadeados por eventos. Cada caso criou uma instância nova. Houve uma rodada de aquecimento e três rodadas medidas por framework.")
tabela([145,100,123,135], [("Implementação", "Decisões", "Medições", "Mediana local")] + [
    (nome+" "+auditores[k]["versao"], "6 de 6", auditores[k]["execucoes"],
     str(auditores[k]["mediana_ms"]).replace(".",",")+" ms") for nome,k in [("LangGraph","langgraph"),("CrewAI","crewai")]])
h("Resultado por tipo de pedido")
tabela([285,109,109], [("Caso", "LangGraph", "CrewAI"),
    ("Pedido atendido", "Liberar", "Liberar"), ("Métricas omitidas", "Parcial", "Parcial"),
    ("Ambiente divergente ou serviço incorreto", "Bloquear", "Bloquear"),
    ("Fonte extra ou perda do período", "Bloquear", "Bloquear")])
h("Escolha do orquestrador")
p("O LangGraph permite reutilizar as threads SQLite, as interrupções humanas e os dois subgrafos privados já exercitados na aplicação. O CrewAI oferece persistência em Flows e revisão humana, mas sua adoção exigiria adaptar os contratos entre etapas.")
p("Mantive LangGraph pela integração existente, pela equivalência de decisões e pelo menor tempo observado para este auditor. Não houve chamada a LLM. As medições locais não preveem a latência de outros componentes ou de uma implantação remota.")
fim()

pagina("Apêndice", "Conferência dos 29 critérios", "Índice completo: docs/langgraph/plano.md   /   Reprodução: docs/langgraph/producao.md e docs/langgraph/defesa.md")
p(f"A matriz registra {estados['T']} critérios testados, {estados['Documentado']} documentados, {estados['P']} com evidência parcial e {estados['A']} em aberto. Esta é uma autoavaliação da versão de 17/12/2026.", True)
h("Mapa de evidências")
tabela([99,173,231], [("Critérios","Tema","Arquivo de referência"),
    ("1.1 a 1.5","Grafo e sessão","transicao-nli.json e test_langgraph_sessao.py"),
    ("1.6","Comparação de estratégias","langgraph/1.6/comparacao.json"),
    ("2.1 a 2.5","Coordenação","supervisor-dummy.json e orquestradores.md"),
    ("3.1 a 3.6","Governança e intervenção","checkpoint-humano-dummy.json e riscos.md"),
    ("4.1, 4.4 e 4.5","API e avaliação no LangSmith","multiagente-langsmith.json"),
    ("4.2 e 4.3","LangSmith e Supabase","supabase-hospedado.json"),
    ("4.6","Falha na API local","incidente-janela.json"),
    ("5.1 a 5.5","Padrões e auditoria","padroes.md e padroes-dummy.json"),
    ("5.6","Dois frameworks","auditores.json")], 25)
h("Para concluir a avaliação externa")
p("Consultar traces-langsmith.json e multiagente-langsmith.json para conferir os IDs e as notas. A página 7 documenta a correção no ambiente local. O requisito de monitoramento em produção permanece parcial.")
h("Referências técnicas")
for rotulo,url in [
    ("LangGraph | Subgraphs", "https://docs.langchain.com/oss/python/langgraph/use-subgraphs"),
    ("LangGraph | Interrupts", "https://docs.langchain.com/oss/python/langgraph/interrupts"),
    ("A2A | Especificação 0.3", "https://a2a-protocol.org/v0.3.0/specification/"),
    ("CrewAI | Flows e persistência", "https://docs.crewai.com/en/concepts/flows")]:
    txt(X,y,rotulo,9.5,B,TEAL)
    txt(X+161,y,url,9,S,SLATE)
    pdf.linkURL(url,(X,H-y-3,X+L,H-y+10),relative=0)
    y+=19
fim()
pdf.save()
leitor = PdfReader(PDF)
if len(leitor.pages) != 12 or any(len(pg.extract_text()) < 800 for pg in leitor.pages):
    raise RuntimeError("Revise a paginação e a extração do PDF.")
print(PDF)
