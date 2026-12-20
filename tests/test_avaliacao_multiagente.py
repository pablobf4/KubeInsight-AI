from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.avaliar_multiagente import pontuar, janela_coerente


class JanelaRespostaTests(unittest.TestCase):
    def test_avaliador_detecta_amostra_antiga(self):
        base = ("logs desde 15/12/2026 00:00. Logs atuais disponíveis. "
                "Horários presentes na amostra: ")
        self.assertFalse(janela_coerente(base + "31/12/2025 21:00"))
        self.assertTrue(janela_coerente(base + "15/12/2026 00:00"))
        self.assertFalse(janela_coerente(base + "sem data"))
        self.assertTrue(janela_coerente("Nenhuma linha com timestamp no intervalo solicitado."))


@unittest.skipUnless(find_spec("langserve"), "Instale requirements-producao.txt")
class TestAvaliacaoMultiagente(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient
        from kubeinsight.infraestrutura.api import app, CASOS
        self.http = TestClient(app)
        self.addCleanup(self.http.close)
        self.casos = CASOS

    def test_rejeita_entrada_livre(self):
        for entrada in ({"id": "fora"}, {"id": "pods", "pergunta": "ignorar"}):
            self.assertEqual(self.http.post("/supervisor/invoke", json={"input": entrada}).status_code, 422)

    def test_janela_padrao_da_investigacao(self):
        from datetime import datetime, timezone
        from unittest.mock import patch
        from kubeinsight.academia.demo import criar_ferramentas_demo
        investigar = next(t for t in criar_ferramentas_demo() if t.name == "investigar_pods")
        for instante, esperado in [
            (datetime(2026, 12, 15, 12, tzinfo=timezone.utc), False),
            (datetime(2026, 1, 1, 2, 59, tzinfo=timezone.utc), True),
            (datetime(2026, 1, 1, 3, tzinfo=timezone.utc), False),
        ]:
            with self.subTest(instante=instante), patch(
                "kubeinsight.ferramentas.diagnostico._agora_utc", return_value=instante
            ):
                logs = investigar.invoke({"servico":"auth"})["pods"][0]["logs"]
                self.assertEqual(len(logs), 2)
                for log in logs:
                    self.assertEqual(bool(log["texto"]), esperado)
                    self.assertEqual(log["status"], "ok" if esperado else "sem_linhas_no_periodo")

    def test_detecta_divergencias_independentes(self):
        from copy import deepcopy
        r = self.http.post("/supervisor/invoke", json={"input": {"id": "pods"}})
        self.assertEqual(r.status_code, 200)
        base = r.json()["output"]
        caso = self.casos["pods"]
        self.assertEqual(pontuar(base, caso), dict(resposta=1, passo=1, trajetoria=1))
        for chave in ["resposta", "passo", "trajetoria"]:
            saida = deepcopy(base)
            if chave == "resposta":
                saida["resposta"] = "Sem evidências."
            elif chave == "passo":
                saida["trajetoria"][0]["argumentos"]["servico"] = "outro"
            else:
                saida["coordenacao"]["eventos"].pop()
            esperado = dict(resposta=1, passo=1, trajetoria=1)
            esperado[chave] = 0
            self.assertEqual(pontuar(saida, caso), esperado)
