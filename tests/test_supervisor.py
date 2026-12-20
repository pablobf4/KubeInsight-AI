from importlib.util import find_spec
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from kubeinsight.aplicacao.fabrica import criar_conversa
from kubeinsight.infraestrutura.configuracao import Configuracao


@unittest.skipUnless(find_spec("langgraph") and find_spec("langgraph.checkpoint.sqlite"),
                     "Instale requirements-langgraph.txt")
class TestSupervisor(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        cfg = Configuracao(raiz=Path(pasta.name), modo="demo", estrategia_agente="supervisor")
        self.bot = criar_conversa(cfg, usar_nli=False)

    def consultar(self, pergunta):
        r = self.bot.invoke(pergunta)
        self.assertIsNone(r["auditoria"]["tipo_erro_executor"])
        return r

    def test_duas_delegacoes(self):
        r = self.consultar("Consulte pods, métricas, erros e investigações do auth em Homolog")
        c = r["coordenacao"]
        self.assertEqual([e["agente"] for e in c["eventos"]],
                         ["kubernetes", "historico", "diagnostico", "auditor"])
        self.assertEqual(r["consultas_faltantes"], [])
        self.assertEqual(len(c["evidencias"]), 4)
        self.assertNotIn("Senha inválida", json.dumps(c, ensure_ascii=False))
        self.assertIn(c["conclusao"], r["resposta"])

    def test_revisao_temporal(self):
        pausa = self.bot.invoke("Investigue o pod do auth em Homolog")
        r = self.bot.invoke("", decisao={"id": pausa["id"], "acao": "aprovar"})
        c = r["coordenacao"]
        self.assertTrue(c["revisado"])
        self.assertIn("execução anterior", c["conclusao"])
        self.assertNotIn("pressão de memória como hipótese", r["resposta"])
        self.assertNotIn("iniciando worker", json.dumps(c))

    def test_falha_transitoria(self):
        pods = next(f for f in self.bot.ferramentas if f.name == "consultar_pods")
        original = pods.func
        tentativas = []

        def instavel(**args):
            tentativas.append(1)
            return original(**args) if len(tentativas) > 1 else {"erro": "indisponível"}

        with patch.object(pods, "func", instavel):
            r = self.consultar("Consulte pods e métricas do auth em Homolog")
        self.assertEqual(len(tentativas), 2)
        self.assertEqual(r["consultas_faltantes"], [])
        self.assertEqual(sum(t["ferramenta"] == "consultar_metricas" for t in r["trajetoria"]), 1)
        self.assertIn("reconsultar", [e.get("acao") for e in r["coordenacao"]["eventos"]])

    def test_falha_persistente(self):
        pods = next(f for f in self.bot.ferramentas if f.name == "consultar_pods")
        with patch.object(pods, "func", return_value={"erro": "indisponível"}):
            r = self.consultar("Consulte pods do auth em Homolog")
        self.assertEqual(len(r["trajetoria"]), 2)
        self.assertEqual(r["status"], "parcial")
        self.assertIn("incompleta", r["coordenacao"]["conclusao"])

    def test_ferramenta_ausente(self):
        self.bot.ferramentas = []
        r = self.consultar("Consulte pods do auth em Homolog")
        self.assertEqual(r["trajetoria"], [])
        self.assertIn("incompleta", r["coordenacao"]["conclusao"])
