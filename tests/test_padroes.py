from importlib.util import find_spec
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch


@unittest.skipUnless(find_spec("langgraph") and find_spec("langgraph.checkpoint.sqlite"),
                     "Instale requirements-langgraph.txt")
class TestPadroes(unittest.TestCase):
    def test_roteia_por_cobertura(self):
        from kubeinsight.grafos.agent_tools import rotear
        agentes = dict(kubernetes=SimpleNamespace(habilidades={"pods"}),
                       historico=SimpleNamespace(habilidades={"sql", "rag"}))
        self.assertEqual(rotear(agentes, ["pods", "sql", "rag"]), "historico")
        self.assertEqual(rotear(agentes, ["pods", "sql"]), "kubernetes")
        self.assertEqual(rotear({}, ["sql"]), "diagnostico")

    def test_consenso(self):
        from kubeinsight.grafos.supervisor import consenso_memoria
        for a, b, decisao in [(2, 3, "nao_priorizar"), (3, 2, "priorizar"), (1, 1, "revisao_humana")]:
            r = consenso_memoria({"diagnostico": (True, a), "auditor": (False, b)})
            self.assertEqual(r["decisao"], decisao)
        with self.assertRaises(ValueError):
            consenso_memoria({"diagnostico": (True, 1)})

    def test_fidelidade(self):
        from kubeinsight.grafos.auditor import criar_auditor
        grafo = criar_auditor()
        dados = Path(__file__).resolve().parents[1] / "evaluation/fidelidade.json"
        for c in json.loads(dados.read_text(encoding="utf8")):
            with self.subTest(caso=c["id"]):
                self.assertEqual(grafo.invoke(c)["decisao"], c["esperado"])

    def test_bloqueio_antes_da_publicacao(self):
        from kubeinsight.aplicacao import integrador
        from kubeinsight.aplicacao.fabrica import criar_conversa
        from kubeinsight.infraestrutura.configuracao import Configuracao
        original = integrador.construir_visao

        def trocar(*args, **kwargs):
            visao = original(*args, **kwargs)
            visao["escopo"]["ambiente"] = "outro"
            return visao

        with TemporaryDirectory() as pasta, patch.object(integrador, "construir_visao", trocar):
            bot = criar_conversa(Configuracao(raiz=Path(pasta), estrategia_agente="supervisor"), usar_nli=False)
            r = bot.invoke("Consulte pods do auth em Homolog")
            self.assertEqual(r["status"], "bloqueada")
            self.assertNotIn("visao", r)
            self.assertNotIn("auth-dummy", str(r))
            self.assertIn("escopo:ambiente", r["fidelidade"]["falhas"])
