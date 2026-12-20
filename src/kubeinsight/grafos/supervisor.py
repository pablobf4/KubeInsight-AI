"""Supervisor hierárquico. Cada especialista recebe um recorte e um grafo privado."""
from uuid import uuid4
from typing import TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph import END, START, StateGraph

from .agent_tools import criar_agent_tool, rotear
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
    quadro: dict
    consenso: dict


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
    voto = any(s["motivo"] == "OOMKilled" for s in sinais)
    return {"proposta": proposta, "quadro": {**estado["quadro"], "diagnostico": voto},
            "eventos": [*estado["eventos"], {"agente": "diagnostico"}]}


def consenso_memoria(votos):
    """Decide se vale priorizar a hipótese, nunca confirma causalidade."""
    if len(votos) < 2 or any(peso <= 0 for _, peso in votos.values()):
        raise ValueError("Consenso exige pelo menos dois pareceres com pesos positivos.")
    total = sum(peso for _, peso in votos.values())
    pontos = sum(peso for favoravel, peso in votos.values() if favoravel)
    decisao = "priorizar" if pontos * 10 >= total * 6 else (
        "nao_priorizar" if (total - pontos) * 10 >= total * 6 else "revisao_humana")
    return dict(votos={k: dict(favoravel=v, peso=p) for k, (v, p) in votos.items()},
                apoio=pontos / total, decisao=decisao)


def criar_supervisor(modelo, ferramentas, coletadas, intencoes, limite, solicitadas):
    disponiveis = {f.name: f for f in ferramentas}
    esperadas = [nome for nome, intencao in intencoes.items() if intencao in solicitadas]
    historico = {"buscar_erros_historicos", "consultar_investigacoes"}
    contexto = uuid4().hex
    registro = {}

    def agentes(mensagens):
        if registro:
            return registro
        for papel in ("kubernetes", "historico"):
            privadas = {n: f for n, f in disponiveis.items() if (n in historico) == (papel == "historico")}
            if privadas:
                registro[papel] = criar_agent_tool(papel, modelo, privadas, intencoes, limite,
                                                    coletadas, contexto, mensagens)
        return registro

    def supervisor(estado):
        quadro = estado.get("quadro", {})
        pendentes = estado.get("pendentes", esperadas)
        if quadro.get("auditor", {}).get("acao") == "reconsultar":
            pendentes = [n for n in pendentes if n in quadro["auditor"]["faltantes"]]
        destino = rotear(agentes(estado["messages"]), pendentes)
        evidencias = [e for papel in ("kubernetes", "historico") for e in quadro.get(papel, [])]
        return {"destino": destino, "pendentes": pendentes, "quadro": quadro,
                "evidencias": sorted(evidencias, key=lambda e: e["ref"]), "eventos": estado.get("eventos", [])}

    def especialista(estado: Coordenacao):
        papel = estado["destino"]
        agente = agentes(estado["messages"])[papel]
        nomes = [n for n in estado["pendentes"] if n in agente.habilidades]
        troca = agente.ferramenta.invoke({"leituras": nomes})
        refs = troca["tarefa"]["artifacts"][0]["parts"][0]["data"]["referencias"]
        novas = [e for e in projetar(coletadas) if e["ref"] in refs]
        quadro = estado["quadro"]
        evento = dict(agente=papel, agent_tool=agente.ferramenta.name, ferramentas=nomes,
                      referencias=refs, a2a=troca)
        return {"pendentes": [n for n in estado["pendentes"] if n not in nomes],
                "eventos": [*estado["eventos"], evento],
                "quadro": {**quadro, papel: [*quadro.get(papel, []), *novas]}}

    def auditar(estado: Coordenacao):
        completas = {e["ferramenta"] for e in estado["evidencias"] if e["status"] == "ok"}
        faltam = [n for n in esperadas if n not in completas]
        sinais = [s for e in estado["evidencias"] for s in e["sinais"]]
        atual = {"periodo": "atual", "motivo": "OOMKilled"} in sinais
        consenso = consenso_memoria({"diagnostico": (estado["quadro"]["diagnostico"], 2),
                                     "auditor_temporal": (atual, 3)})
        texto = estado["proposta"]
        if faltam:
            texto = "Coleta incompleta. Sem conclusão sobre a causa."
        elif consenso["decisao"] == "revisao_humana":
            texto = "Evidências divergentes. Solicite revisão humana antes de priorizar uma hipótese."
        elif consenso["decisao"] == "nao_priorizar" and estado["quadro"]["diagnostico"]:
            texto = ("Há registro de OOMKilled em uma execução anterior. "
                     "Esse registro isolado não estabelece a causa do incidente atual.")
        novas = [n for n in faltam if n in disponiveis and not estado.get("repetiu")]
        evento = dict(agente="auditor", faltantes=faltam, acao="reconsultar" if novas else
                      "revisar" if texto != estado["proposta"] else "manter")
        emitir("auditoria", acao=evento["acao"], faltantes=faltam)
        return {"revisao": texto, "pendentes": novas, "consenso": consenso,
                "quadro": {**estado["quadro"], "auditor": evento},
                "repetiu": bool(novas) or estado.get("repetiu", False),
                "eventos": [*estado["eventos"], evento]}

    def compor(estado: Coordenacao):
        emitir("composicao")
        return {"parecer": dict(eventos=estado["eventos"], evidencias=estado["evidencias"],
                                revisado=estado["revisao"] != estado["proposta"],
                                consenso_memoria=estado["consenso"], conclusao=estado["revisao"])}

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
