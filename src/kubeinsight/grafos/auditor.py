"""Instruction Fidelity Auditing do resultado estruturado antes da publicação."""
from typing import TypedDict
from langgraph.graph import START, END, StateGraph
from .fidelidade import conferir_cobertura, conferir_escopo, decidir


class Revisao(TypedDict, total=False):
    pedido: dict
    saida: dict
    falhas: list[str]
    decisao: str


def criar_auditor():
    grafo = StateGraph(Revisao)
    grafo.add_node("escopo", lambda e: {"falhas": conferir_escopo(e["pedido"], e["saida"])})
    grafo.add_node("cobertura", lambda e: {"falhas": e["falhas"] + conferir_cobertura(e["pedido"], e["saida"])})
    grafo.add_node("decidir", lambda e: {"decisao": decidir(e["falhas"])})
    grafo.add_edge(START, "escopo")
    grafo.add_edge("escopo", "cobertura")
    grafo.add_edge("cobertura", "decidir")
    grafo.add_edge("decidir", END)
    return grafo.compile(checkpointer=False)


def revisar(pedido, visao, trajetoria):
    campos = {"consultar_pods": "pods_consultados", "consultar_metricas": "metricas_consultadas",
              "buscar_erros_historicos": "historico_consultado", "consultar_investigacoes": "investigacoes_consultadas",
              "investigar_pods": "diagnosticos"}
    fontes = [nome for nome, campo in campos.items() if visao.get(campo)]
    # A apresentação também ativa pods_consultados quando há apenas um diagnóstico.
    if visao.get("diagnosticos") and "consultar_pods" in fontes and not any(
            t["ferramenta"] == "consultar_pods" for t in trajetoria):
        fontes.remove("consultar_pods")
    saida = dict(escopo=visao["escopo"], trajetoria=trajetoria, fontes=fontes)
    resultado = criar_auditor().invoke(dict(pedido=pedido, saida=saida), durability="async")
    return {k: resultado[k] for k in ("falhas", "decisao")}
