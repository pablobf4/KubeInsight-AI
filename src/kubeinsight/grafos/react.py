"""Ciclo de coleta. A resposta do modelo ainda requer validação antes da publicação."""
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition


def criar_grafo_react(modelo, ferramentas_protegidas, *, checkpointer=None):
    """Constrói o grafo para um escopo já validado pelo chamador."""
    agente = modelo.bind_tools(ferramentas_protegidas)

    def raciocinar(estado: MessagesState):
        return {"messages": [agente.invoke(estado["messages"])]}

    grafo = StateGraph(MessagesState)
    grafo.add_node("modelo", raciocinar)
    grafo.add_node("tools", ToolNode(ferramentas_protegidas))
    grafo.add_edge(START, "modelo")
    grafo.add_conditional_edges("modelo", tools_condition)
    grafo.add_edge("tools", "modelo")
    return grafo.compile(checkpointer=checkpointer)
