"""Especialistas invocáveis como ferramentas com capacidades limitadas por turno."""
from dataclasses import dataclass
import json

from langchain_core.messages import HumanMessage
from langchain_core.tools import StructuredTool

from .a2a import cartao, delegar
from .plan_execute import criar_grafo_plano
from .react import criar_grafo_react


@dataclass(frozen=True)
class AgentTool:
    cartao: dict
    ferramenta: StructuredTool

    @property
    def habilidades(self):
        return {s["id"] for s in self.cartao["skills"]}


def criar_agent_tool(papel, modelo, autorizadas, intencoes, limite, coletadas, contexto, mensagens):
    card = cartao(papel, autorizadas)

    def investigar(leituras: list[str]) -> dict:
        """Delega uma lista de leituras já autorizadas ao especialista."""
        if len(set(leituras)) != len(leituras) or not set(leituras) <= autorizadas.keys():
            raise ValueError("Delegação fora do contrato.")
        pedido = json.loads(mensagens[-1].content)
        pedido["consulta"]["intencoes"] = [intencoes[n] for n in leituras]
        inicio = len(coletadas)

        def executar(mensagem):
            dados = mensagem["parts"][0]["data"]
            privadas = [autorizadas[n] for n in dados["ferramentas"]]
            pedido_privado = HumanMessage(content=json.dumps(dados["pedido"], ensure_ascii=False))
            grafo = (criar_grafo_plano(modelo, privadas, limite) if papel == "historico"
                     else criar_grafo_react(modelo, privadas, checkpointer=False))
            grafo.invoke({"messages": [*mensagens[:-1], pedido_privado]},
                         config={"recursion_limit": 2 * limite + 1, "run_name": papel})
            return list(range(inicio + 1, len(coletadas) + 1))

        return delegar(card, contexto, leituras, pedido, executar)

    return AgentTool(card, StructuredTool.from_function(investigar, name=f"agente_{papel}"))


def rotear(agentes, pendentes):
    """Maximiza leituras cobertas em uma delegação. Desempate pela ordem do registro."""
    cobertura = {nome: [n for n in pendentes if n in agente.habilidades]
                 for nome, agente in agentes.items()}
    elegiveis = {nome: nomes for nome, nomes in cobertura.items() if nomes}
    return max(elegiveis, key=lambda n: len(elegiveis[n]), default="diagnostico")
