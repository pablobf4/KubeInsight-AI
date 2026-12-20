from concurrent.futures import ThreadPoolExecutor
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

from kubeinsight.aplicacao.fabrica import criar_conversa
from kubeinsight.infraestrutura.configuracao import Configuracao


@unittest.skipUnless(find_spec("langgraph") and find_spec("langgraph.checkpoint.sqlite"),
                     "Instale requirements-langgraph.txt")
class TestGovernanca(unittest.TestCase):
    pergunta = "Investigue o pod do auth em Homolog"

    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.cfg = Configuracao(raiz=Path(pasta.name), estrategia_agente="supervisor")
        self.bot = criar_conversa(self.cfg, usar_nli=False)

    def test_rejeitar_e_bloquear_replay(self):
        with patch.object(self.bot, "_executar", side_effect=AssertionError("leitura indevida")):
            pausa = self.bot.invoke(self.pergunta)
            self.assertEqual(pausa["status"], "aguardando_aprovacao")
            self.assertEqual(self.bot.invoke("Consulte pods do auth em Homolog")["id"], pausa["id"])
            d = dict(id=pausa["id"], acao="rejeitar")
            self.assertEqual(self.bot.invoke("", sessao="outra", decisao=d)["status"], "decisao_invalida")
            self.assertEqual(self.bot.invoke("", decisao=dict(d, acao="outra"))["status"], "decisao_invalida")
            self.assertEqual(self.bot.invoke("", decisao=d)["status"], "rejeitada")
            self.assertEqual(self.bot.invoke("", decisao=d)["status"], "decisao_invalida")

    def test_edicao_apos_reabertura(self):
        pausa = self.bot.invoke(self.pergunta)
        novo = criar_conversa(self.cfg, usar_nli=False)
        r = novo.invoke("", decisao=dict(id=pausa["id"], acao="somente_pods"))
        self.assertEqual([t["ferramenta"] for t in r["trajetoria"]], ["consultar_pods"])
        self.assertEqual(r["decisao_humana"]["acao"], "somente_pods")

    def test_varredura_geral_exige_autorizacao(self):
        with patch("kubeinsight.aplicacao.integrador.executar_consulta_geral") as executar:
            pausa = self.bot.invoke("Existe algum erro em algum pod hoje?")
            self.assertEqual(pausa["autorizacao"]["servicos"], list(self.cfg.servicos))
            r = self.bot.invoke("", decisao=dict(id=pausa["id"], acao="rejeitar"))
            self.assertEqual(r["status"], "rejeitada")
            executar.assert_not_called()

    def test_mudanca_namespace_bloqueia(self):
        pausa = self.bot.invoke(self.pergunta)
        self.cfg.namespace = "outro"
        r = self.bot.invoke("", decisao=dict(id=pausa["id"], acao="aprovar"))
        self.assertEqual(r["status"], "rejeitada")

    def test_mensagens_sobrepostas(self):
        entrou, soltar = Event(), Event()
        original = self.bot._resolver
        def esperar(*args):
            entrou.set()
            soltar.wait(20)
            return original(*args)
        outro = criar_conversa(self.cfg, usar_nli=False)
        with patch.object(self.bot, "_resolver", esperar), ThreadPoolExecutor(1) as fila:
            tarefa = fila.submit(self.bot.invoke, self.pergunta)
            try:
                self.assertTrue(entrou.wait(10))
                self.assertEqual(outro.invoke(self.pergunta)["status"], "ocupada")
                self.assertEqual(outro.invoke(self.pergunta, sessao="livre")["status"], "aguardando_aprovacao")
            finally:
                soltar.set()
            self.assertEqual(tarefa.result()["status"], "aguardando_aprovacao")

    def test_eventos_e_tarefas(self):
        eventos = []
        r = self.bot.invoke("Consulte pods e erros históricos do auth em Homolog", ao_evento=eventos.append)
        trocas = [e["a2a"] for e in r["coordenacao"]["eventos"] if "a2a" in e]
        self.assertEqual(len(trocas), 2)
        self.assertEqual(len({t["tarefa"]["contextId"] for t in trocas}), 1)
        self.assertEqual(len({t["tarefa"]["id"] for t in trocas}), 2)
        for t in trocas:
            self.assertEqual(t["estados"], ["submitted", "working", "completed"])
        self.assertEqual(eventos[-1]["etapa"], "composicao")
        self.assertNotIn("Senha inválida", str(eventos))

    def test_interface_aprovacao(self):
        from streamlit.testing.v1 import AppTest
        from kubeinsight.ui import web
        with patch.object(web.Configuracao, "do_ambiente", return_value=self.cfg), patch.object(
                web, "conectar", return_value=self.bot):
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
            app.chat_input[0].set_value(self.pergunta).run()
            next(b for b in app.button if b.label == "Aprovar investigação").click().run()
            self.assertFalse(app.exception)
            r = app.session_state["mensagens"][-1]["resultado"]
            self.assertEqual(r["decisao_humana"]["acao"], "aprovar")
            self.assertTrue(r["coordenacao"]["revisado"])

    def test_painel_da_segunda_disciplina(self):
        from streamlit.testing.v1 import AppTest
        from kubeinsight.ui import web
        with patch.object(web.Configuracao, "do_ambiente", return_value=self.cfg), patch.object(
                web, "conectar", return_value=self.bot):
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
            next(t for t in app.toggle if t.label == "Opções avançadas").set_value(True).run()
            next(s for s in app.selectbox if s.label == "Ferramenta avançada").set_value("Avaliações e rubricas").run()
            self.assertFalse(app.exception)
            self.assertEqual(len(app.dataframe[-1].value), 29)
