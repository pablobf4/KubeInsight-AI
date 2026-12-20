import unittest
from unittest.mock import Mock
from types import SimpleNamespace
from fastapi.testclient import TestClient
from scripts.operacao_homolog import criar_api, restringir


class OperacaoHomologTests(unittest.TestCase):
    def setUp(self):
        self.executor = Mock(return_value={"status": "validada"})
        self.parar = Mock()
        self.http = TestClient(criar_api(self.executor, "teste", self.parar))
        self.addCleanup(self.http.close)
        self.headers = {"Authorization": "Bearer teste"}

    def test_sem_token(self):
        for rota in ("/consultar", "/encerrar"):
            self.assertEqual(self.http.post(rota, json={"servico": "servico-a"}).status_code, 401)
        self.executor.assert_not_called()
        self.parar.assert_not_called()

    def test_rejeita_mudanca_de_escopo(self):
        for extra in ({"contexto": "prod"}, {"logs": True}, {"servico": "outro"}, {"pergunta": "texto"}):
            r = self.http.post("/consultar", headers=self.headers, json={"servico":"servico-a", **extra})
            self.assertEqual(r.status_code, 422)
        self.executor.assert_not_called()

    def test_consulta_autorizada(self):
        self.assertEqual(self.http.post("/consultar", headers=self.headers, json={"servico":"servico-a"}).status_code, 200)
        self.executor.assert_called_once_with("servico-a")

    def test_filtra_identificadores_e_bloqueia_servico_vazio(self):
        original = Mock(return_value={"consultado_em_utc":"2026-01-01T00:00:00Z",
            "pods":[{"pod":"nome-interno","fase":"Running","logs":"privado"}]})
        tool = restringir(SimpleNamespace(func=original, name="consultar_pods"), "servico-a", "sal")
        self.assertIn("erro", tool.func())
        self.assertIn("erro", tool.func("servico-b"))
        original.assert_not_called()
        saida = tool.func("servico-a")
        self.assertNotIn("nome-interno", str(saida))
        self.assertNotIn("privado", str(saida))
        self.assertEqual(saida["pods"][0]["fase"], "Running")
