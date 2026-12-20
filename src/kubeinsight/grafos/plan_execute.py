"""Planejamento em uma chamada e execução sequencial das leituras independentes."""
from typing import TypedDict

from langchain_core.messages import BaseMessage, SystemMessage
from langgraph.graph import END, START, StateGraph


class EstadoPlano(TypedDict, total=False):
    messages: list[BaseMessage]
    plano: list[dict]
    indice: int


def criar_grafo_plano(modelo, ferramentas_protegidas, limite):
    ferramentas = {f.name: f for f in ferramentas_protegidas}
    # Com uma única leitura obrigatória, restrinja a escolha já no provedor.
    # O grafo ainda valida o plano e os argumentos antes de qualquer leitura.
    opcoes = {"tool_choice": next(iter(ferramentas))} if len(ferramentas) == 1 else {}
    planejador = modelo.bind_tools(ferramentas_protegidas, **opcoes)

    def planejar(estado: EstadoPlano):
        instrucao = SystemMessage(content=(
            "Monte o plano completo antes de executar. Emita em uma única resposta "
            "uma chamada por ferramenta oferecida, na ordem desejada, sem duplicatas. "
            "Use apenas os argumentos do recorte confirmado."
        ))
        resposta = planejador.invoke([instrucao, *estado["messages"]])
        passos = resposta.tool_calls
        nomes = [p["name"] for p in passos]
        if (resposta.invalid_tool_calls or not passos or len(passos) > limite
                or sorted(nomes) != sorted(ferramentas)):
            raise ValueError("Plano incompleto, duplicado, fora do escopo ou acima do limite.")
        for passo in passos:
            ferramentas[passo["name"]].args_schema.model_validate(passo["args"])
        return {"plano": passos, "indice": 0}

    def executar(estado: EstadoPlano):
        i = estado["indice"]
        passo = estado["plano"][i]
        # O coletor protegido preserva as evidências para a validação comum às estratégias.
        ferramentas[passo["name"]].invoke(passo["args"])
        return {"indice": i + 1}

    def proximo(estado: EstadoPlano):
        return END if estado["indice"] == len(estado["plano"]) else "executar"

    grafo = StateGraph(EstadoPlano)
    grafo.add_node("planejar", planejar)
    grafo.add_node("executar", executar)
    grafo.add_edge(START, "planejar")
    grafo.add_edge("planejar", "executar")
    grafo.add_conditional_edges("executar", proximo, ["executar", END])
    return grafo.compile(checkpointer=False)
