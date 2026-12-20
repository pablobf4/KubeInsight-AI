import unittest
from unittest.mock import Mock, patch

from kubeinsight.persistencia.pgvector import criar_ferramenta_pgvector


class RecortePGVector(unittest.TestCase):
    def setUp(self):
        self.modelo = Mock()
        self.ferramenta = criar_ferramenta_pgvector("teste", "dummy", self.modelo)

    def rejeita(self, **campos):
        pedido = {"pergunta": "erro", "aplicacao": "auth", "ambiente": "Homolog"}
        with patch("kubeinsight.persistencia.pgvector.buscar") as busca:
            resultado = self.ferramenta.invoke({**pedido, **campos})
            self.assertEqual(resultado["codigo"], "recorte_invalido")
            self.modelo.embed_query.assert_not_called()
            busca.assert_not_called()

    def test_dia_inexistente(self):
        self.rejeita(inicio_utc="2026-02-30T00:00:00Z")

    def test_fim_malformado(self):
        self.rejeita(fim_utc="ontem")

    def test_aplicacao_em_branco(self):
        self.rejeita(aplicacao="  ")

    def test_sem_fuso(self):
        self.rejeita(inicio_utc="2026-01-03T00:00:00")

    def test_intervalo_invertido_com_fusos(self):
        self.rejeita(inicio_utc="2026-01-03T01:00:00-03:00", fim_utc="2026-01-03T03:00:00Z")

    def test_pergunta_em_branco(self):
        self.rejeita(pergunta="  ")
