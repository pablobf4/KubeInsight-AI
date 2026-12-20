from importlib.util import find_spec
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from kubeinsight.aplicacao.fabrica import criar_conversa
from kubeinsight.infraestrutura.configuracao import Configuracao


@unittest.skipUnless(find_spec("langgraph") and find_spec("langgraph.checkpoint.sqlite"),
                     "Instale requirements-langgraph.txt")
class TestSessao(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.config = Configuracao(raiz=Path(pasta.name), modo="demo", estrategia_agente="langgraph")

    def abrir(self):
        return criar_conversa(self.config, usar_nli=False)

    def test_plano_combinado_e_continuacao(self):
        self.config.estrategia_agente = "plan_execute"
        r = self.abrir().invoke("Consulte pods, métricas, erros e investigações do auth em Homolog")
        self.assertEqual(r["plano"], ["consultar_pods", "consultar_metricas",
                                      "buscar_erros_historicos", "consultar_investigacoes"])
        self.assertEqual(r["plano"], [t["ferramenta"] for t in r["trajetoria"]])
        self.assertEqual(r["consultas_faltantes"], [])
        self.assertEqual(self.abrir().invoke("e as métricas dele?")["plano"], ["consultar_metricas"])

    def test_plano_acima_do_limite_nao_inicia_leituras(self):
        self.config.estrategia_agente = "plan_execute"
        self.config.max_iteracoes = 1
        r = self.abrir().invoke("Consulte pods e métricas do auth em Homolog")
        self.assertEqual(r["trajetoria"], [])
        self.assertEqual(r["auditoria"]["tipo_erro_executor"], "ValueError")
        self.assertCountEqual(r["consultas_faltantes"], ["consultar_pods", "consultar_metricas"])

    def test_plano_restringe_escolha_apenas_com_uma_ferramenta(self):
        from unittest.mock import Mock
        from kubeinsight.grafos.plan_execute import criar_grafo_plano
        from kubeinsight.academia.demo import criar_ferramentas_demo
        modelo = Mock()
        ferramentas = criar_ferramentas_demo()[:2]
        criar_grafo_plano(modelo, ferramentas[:1], 5)
        modelo.bind_tools.assert_called_with(ferramentas[:1], tool_choice=ferramentas[0].name)
        criar_grafo_plano(modelo, ferramentas, 5)
        modelo.bind_tools.assert_called_with(ferramentas)

    def test_plano_invalido_nao_inicia_leituras(self):
        from langchain_core.messages import AIMessage
        from kubeinsight.academia.demo import ModeloDemo
        self.config.estrategia_agente = "plan_execute"
        for nomes in ([], ["consultar_pods"] * 2, ["consultar_metricas"]):
            chamadas = [dict(name=n, args={"servico": "auth"}, id=str(i)) for i, n in enumerate(nomes)]
            with self.subTest(nomes=nomes), patch.object(ModeloDemo, "invoke", return_value=AIMessage(
                    content="", tool_calls=chamadas)):
                r = self.abrir().invoke("Consulte pods do auth em Homolog")
                self.assertEqual(r["trajetoria"], [])
                self.assertEqual(r["auditoria"]["tipo_erro_executor"], "ValueError")

    def test_retoma_e_isola(self):
        primeiro = self.abrir().invoke("Consulte pods do auth em Homolog")
        self.assertEqual(primeiro["consultas_faltantes"], [])
        self.assertEqual(primeiro["trajetoria"][0]["ferramenta"], "consultar_pods")
        pergunta = "e as métricas dele?"
        segundo = self.abrir().invoke(pergunta)
        self.assertEqual(segundo["escopo"]["servico"], "auth")
        self.assertEqual(segundo["trajetoria"][0]["ferramenta"], "consultar_metricas")
        for opcoes in ({"usuario": "outro"}, {"sessao": "outra"}):
            self.assertEqual(self.abrir().invoke(pergunta, **opcoes)["status"], "esclarecimento")

    def test_interrupcao(self):
        bot = self.abrir()
        pergunta = "Consulte pods do auth em Homolog"
        with patch.object(bot, "_resolver", side_effect=RuntimeError("interrompido")):
            with self.assertRaisesRegex(RuntimeError, "interrompido"):
                bot.invoke(pergunta)
        with self.assertRaisesRegex(ValueError, "interrompida"):
            self.abrir().invoke("outra pergunta")
        self.assertEqual(self.abrir().invoke(pergunta)["consultas_faltantes"], [])

    def test_outro_processo(self):
        self.abrir().invoke("Consulte pods do auth em Homolog")
        codigo = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from kubeinsight.infraestrutura.configuracao import Configuracao
from kubeinsight.aplicacao.fabrica import criar_conversa
cfg = Configuracao(raiz=Path(sys.argv[2]), modo='demo', estrategia_agente='langgraph')
r = criar_conversa(cfg, usar_nli=False).invoke('e as métricas dele?')
print(r['escopo']['servico'], r['trajetoria'][0]['ferramenta'])
"""
        processo = subprocess.run(
            [sys.executable, "-c", codigo, str(Path(__file__).resolve().parents[1] / "src"),
             str(self.config.raiz)], capture_output=True, timeout=90)
        self.assertEqual(processo.returncode, 0, processo.stderr)
        self.assertIn(b"auth consultar_metricas", processo.stdout)

    def test_janela(self):
        from kubeinsight.grafos.checkpoints import janela
        recente = ["pods", "ok"]
        self.assertEqual(janela([["dados " * 300, "ok"], recente], 50), [recente])
        self.assertEqual(janela([recente], 1), [])
