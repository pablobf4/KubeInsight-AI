"""Supervisor hierárquico. Cada especialista recebe um recorte e um grafo privado."""
import json
from uuid import uuid4
from typing import TypedDict

from langchain_core.messages import BaseMessage, HumanMessage
from langgraph.graph import END, START, StateGraph

from .plan_execute import criar_grafo_plano
from .react import criar_grafo_react
from .a2a import cartao, delegar
from .governanca import emitir


class Coordenacao(TypedDict, total=False):
    messages: list[BaseMessage]
    pendentes: list[str]
    destino: str
    eventos: list[dict]
    evidencias: list[dict]
    proposta: str
    revisao: str
    repetiu: bool
    parecer: dict


def projetar(coletadas):
    """O auditor vê sinais tipados e referências locais, sem logs ou texto recuperado."""
    evidencias = []
    for i, (acao, dados) in enumerate(coletadas):
        status = "erro" if "erro" in dados else "parcial" if dados.get("parcial") else "ok"
        sinais = []
        if acao.tool == "investigar_pods" and status == "ok":
            for pod in dados.get("pods", []):
                for container in pod.get("containers", []):
                    for periodo in ("atual", "anterior"):
                        motivo = (container.get(periodo) or {}).get("motivo")
                        if motivo in ("OOMKilled", "CrashLoopBackOff"):
                            sinais.append(dict(periodo=periodo, motivo=motivo))
        evidencias.append(dict(ref=i + 1, ferramenta=acao.tool, status=status, sinais=sinais))
    return evidencias


def diagnosticar(estado: Coordenacao):
    emitir("diagnostico")
    sinais = [s for e in estado["evidencias"] for s in e["sinais"]]
    if any(s["motivo"] == "OOMKilled" for s in sinais):
        proposta = "Investigar pressão de memória como hipótese para o incidente atual."
    else:
        proposta = "A coleta descreve o recorte solicitado. A causa permanece em aberto."
    return {"proposta": proposta, "eventos": [*estado["eventos"], {"agente": "diagnostico"}]}


def criar_supervisor(modelo, ferramentas, coletadas, intencoes, limite, solicitadas):
    disponiveis = {f.name: f for f in ferramentas}
    esperadas = [nome for nome, intencao in intencoes.items() if intencao in solicitadas]
    historico = {"buscar_erros_historicos", "consultar_investigacoes"}
    contexto = uuid4().hex
    cartoes = {papel: cartao(papel, [n for n in disponiveis if (n in historico) == (papel == "historico")])
               for papel in ("historico", "kubernetes")}

    def supervisor(estado):
        pendentes = estado.get("pendentes", list(disponiveis))
        destino = ("diagnostico" if not pendentes else
                   "historico" if pendentes[0] in historico else "kubernetes")
        return {"destino": destino, "pendentes": pendentes, "evidencias": projetar(coletadas),
                "eventos": estado.get("eventos", [])}

    def especialista(estado: Coordenacao):
        papel = estado["destino"]
        nomes = [n for n in estado["pendentes"] if (n in historico) == (papel == "historico")]
        pedido = json.loads(estado["messages"][-1].content)
        pedido["consulta"]["intencoes"] = [intencoes[n] for n in nomes]
        inicio = len(coletadas)

        def executar(mensagem):
            dados = mensagem["parts"][0]["data"]
            privadas = [disponiveis[n] for n in dados["ferramentas"]]
            mensagens = [*estado["messages"][:-1], HumanMessage(content=json.dumps(dados["pedido"], ensure_ascii=False))]
            agente = (criar_grafo_plano(modelo, privadas, limite) if papel == "historico"
                      else criar_grafo_react(modelo, privadas, checkpointer=False))
            agente.invoke({"messages": mensagens}, config={"recursion_limit": 2 * limite + 1,
                                                           "run_name": papel})
            return list(range(inicio + 1, len(coletadas) + 1))

        troca = delegar(cartoes[papel], contexto, nomes, pedido, executar)
        evidencias = projetar(coletadas)
        evento = dict(agente=papel, ferramentas=nomes, referencias=[e["ref"] for e in evidencias[inicio:]], a2a=troca)
        return {"pendentes": [n for n in estado["pendentes"] if n not in nomes],
                "eventos": [*estado.get("eventos", []), evento], "evidencias": evidencias}

    def auditar(estado: Coordenacao):
        completas = {e["ferramenta"] for e in estado["evidencias"] if e["status"] == "ok"}
        faltam = [n for n in esperadas if n not in completas]
        sinais = [s for e in estado["evidencias"] for s in e["sinais"]]
        texto = estado["proposta"]
        if faltam:
            texto = "Coleta incompleta. Sem conclusão sobre a causa."
        elif {"periodo": "anterior", "motivo": "OOMKilled"} in sinais:
            texto = ("Há registro de OOMKilled em uma execução anterior. "
                     "Esse registro isolado não estabelece a causa do incidente atual.")
        novas = [n for n in faltam if n in disponiveis and not estado.get("repetiu")]
        evento = dict(agente="auditor", faltantes=faltam, acao="reconsultar" if novas else
                      "revisar" if texto != estado["proposta"] else "manter")
        emitir("auditoria", acao=evento["acao"], faltantes=faltam)
        return {"revisao": texto, "pendentes": novas,
                "repetiu": bool(novas) or estado.get("repetiu", False),
                "eventos": [*estado["eventos"], evento]}

    def compor(estado: Coordenacao):
        emitir("composicao")
        return {"parecer": dict(eventos=estado["eventos"], evidencias=estado["evidencias"],
                                revisado=estado["revisao"] != estado["proposta"],
                                conclusao=estado["revisao"])}

    grafo = StateGraph(Coordenacao)
    grafo.add_node("supervisor", supervisor)
    grafo.add_edge(START, "supervisor")
    destinos = ["kubernetes", "historico", "diagnostico"]
    grafo.add_conditional_edges("supervisor", lambda e: e["destino"], destinos)
    for papel in ("kubernetes", "historico"):
        grafo.add_node(papel, especialista)
        grafo.add_edge(papel, "supervisor")
    grafo.add_node("diagnostico", diagnosticar)
    grafo.add_node("auditor", auditar)
    grafo.add_node("compor", compor)
    grafo.add_edge("diagnostico", "auditor")
    grafo.add_conditional_edges("auditor", lambda e: "supervisor" if e["pendentes"] else "compor",
                                ["supervisor", "compor"])
    grafo.add_edge("compor", END)
    return grafo.compile(checkpointer=False)
