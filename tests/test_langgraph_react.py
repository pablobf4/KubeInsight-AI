import json
from importlib.util import find_spec
from types import SimpleNamespace
import unittest

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from kubeinsight.academia.demo import ModeloDemo, criar_ferramentas_demo
from kubeinsight.aplicacao.protecao import proteger_ferramentas


@unittest.skipUnless(find_spec("langgraph"), "Instale requirements-langgraph.txt para a segunda entrega")
class TestGrafoReAct(unittest.TestCase):
    def test_coleta_pods_e_retorna_ao_modelo(self):
        from kubeinsight.grafos.react import criar_grafo_react

        consulta = SimpleNamespace(servico="pagamento", intencoes=["pods"])
        observacoes = []
        pods = [f for f in criar_ferramentas_demo() if f.name == "consultar_pods"]
        protegidas = proteger_ferramentas(pods, consulta, observacoes)
        grafo = criar_grafo_react(ModeloDemo(), protegidas)
        pedido = json.dumps(dict(pergunta="Quais pods?", consulta=vars(consulta)))
        estado = grafo.invoke({"messages": [HumanMessage(content=pedido)]})
        _, chamada, retorno, fim = estado["messages"]
        self.assertEqual(chamada.tool_calls[0]["name"], "consultar_pods")
        self.assertIsInstance(retorno, ToolMessage)
        self.assertEqual(retorno.tool_call_id, chamada.tool_calls[0]["id"])
        self.assertEqual(len(observacoes), 1)
        self.assertEqual(observacoes[0][1]["origem"], "DUMMY")
        self.assertEqual(observacoes[0][1]["filtro_servico"], "pagamento")
        self.assertIsInstance(fim, AIMessage)
        self.assertFalse(fim.tool_calls)
