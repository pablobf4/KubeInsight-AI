"""Regressões de datas brasileiras, transporte do recorte e logs retidos por intervalo."""
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from kubeinsight.aplicacao.fabrica import criar_conversa
from kubeinsight.aplicacao.protecao import proteger_ferramentas
from kubeinsight.academia.demo import criar_ferramentas_demo
from kubeinsight.dominio.consultas import extrair_consulta, Esclarecimento
from kubeinsight.ferramentas.diagnostico import periodo_logs, filtrar_logs_periodo
from kubeinsight.ferramentas.leitura_logs import BYTES_VARREDURA_LOG
from kubeinsight.infraestrutura.configuracao import Configuracao
from kubeinsight.aplicacao.apresentacao import rotulo_janela_logs
import test_diagnostico as fixtures


class PeriodosConsultaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = Configuracao(raiz=Path(self.tmp.name), servicos={'pesquisa-preco': '', 'auth': 'LicitaSoft.Auth'})

    def test_frase_do_usuario_preserva_dias_completos_em_brasilia(self):
        q = extrair_consulta('investigue o pod pesquisa de preco do dia 28-10-2026 até 30-10-2026', self.config)
        self.assertEqual(q.servico, 'pesquisa-preco')
        self.assertEqual(q.intencoes, ['diagnostico'])
        self.assertEqual(q.inicio_utc, '2026-10-28T03:00:00+00:00')
        self.assertEqual(q.fim_utc, '2026-10-31T02:59:59.999999+00:00')

    def test_formatos_brasileiros_e_iso_funcionam_no_diagnostico(self):
        for periodo in ('28/10/2026 até 30/10/2026', '2026-10-28 a 2026-10-30'):
            with self.subTest(periodo=periodo):
                q = extrair_consulta('Investigue pesquisa-preco entre ' + periodo, self.config)
                self.assertEqual(q.inicio_utc, '2026-10-28T03:00:00+00:00')
                self.assertEqual(q.fim_utc, '2026-10-31T02:59:59.999999+00:00')

    def test_datas_invalidas_ou_invertidas_nao_viram_consulta_de_hoje(self):
        for periodo in ('31-02-2026', '30-10-2026 até 28-10-2026', '01-01-2026 02-01-2026 03-01-2026'):
            with self.subTest(periodo=periodo), self.assertRaises(Esclarecimento):
                extrair_consulta('Investigue pesquisa-preco em ' + periodo, self.config)

    def test_metricas_nao_sao_apresentadas_como_historicas(self):
        with self.assertRaisesRegex(Esclarecimento, 'estado/amostra recentes'):
            extrair_consulta('Métricas de pesquisa-preco entre 28-10-2026 e 30-10-2026', self.config)

    def test_continuacao_preserva_periodo_so_do_diagnostico(self):
        q = extrair_consulta('Investigue pesquisa-preco entre 28-10-2026 e 30-10-2026', self.config)
        continuacao = extrair_consulta('e os logs dele?', self.config, q.model_dump())
        self.assertEqual(continuacao.inicio_utc, q.inicio_utc)
        hoje = extrair_consulta('e os logs de hoje?', self.config, q.model_dump())
        self.assertEqual((hoje.inicio_utc, hoje.fim_utc), ('', ''))
        antigo = dict(servico='pesquisa-preco', intencoes=['investigacoes'], inicio_utc=q.inicio_utc, fim_utc=q.fim_utc)
        atual = extrair_consulta('Investigue pesquisa-preco', self.config, antigo)
        self.assertEqual((atual.inicio_utc, atual.fim_utc), ('', ''))

    def test_periodo_confirmado_chega_a_ferramenta_e_nao_pode_ser_trocado(self):
        q = extrair_consulta('Investigue pesquisa-preco entre 28-10-2026 e 30-10-2026', self.config)
        f = proteger_ferramentas([criar_ferramentas_demo()[-1]], q)[0]
        with patch('kubeinsight.ferramentas.diagnostico._agora_utc', return_value=datetime(2026, 10, 30, 14, tzinfo=timezone.utc)):
            r = f.invoke(dict(servico=q.servico, pod=''))
        self.assertEqual(r['janela_logs']['inicio_utc'], q.inicio_utc)
        divergente = f.invoke(dict(servico=q.servico, pod='', inicio_utc='2026-01-01T00:00:00+00:00', fim_utc=q.fim_utc))
        self.assertEqual(divergente['codigo'], 'recorte_invalido')

    def test_function_calling_e_react_transportam_as_datas(self):
        for estrategia in ('tools', 'react'):
            with self.subTest(estrategia=estrategia):
                self.config.estrategia_agente = estrategia
                bot = criar_conversa(self.config, usar_nli=False)
                with patch('kubeinsight.ferramentas.diagnostico._agora_utc', return_value=datetime(2026, 10, 30, 14, tzinfo=timezone.utc)):
                    r = bot.invoke('Investigue pesquisa-preco de 28-10-2026 até 30-10-2026', sessao=estrategia)
                self.assertFalse(r['consultas_faltantes'])
                self.assertEqual(r['trajetoria'][0]['argumentos']['inicio_utc'], '2026-10-28T03:00:00+00:00')
                janela = r['visao']['diagnosticos'][0]['janela_logs']
                self.assertEqual(janela['fim_utc'], '2026-10-30T14:00:00+00:00')


class FiltroPeriodoTests(unittest.TestCase):
    def test_fim_futuro_e_limitado_a_coleta_e_fuso_e_exibido(self):
        p = periodo_logs('2026-10-28T03:00:00Z', '2026-10-31T02:59:59.999999Z', datetime(2026, 10, 30, 14, tzinfo=timezone.utc))
        self.assertTrue(p['fim_limitado_a_coleta'])
        self.assertEqual(p['fim_utc'], '2026-10-30T14:00:00+00:00')
        rotulo = rotulo_janela_logs({'janela_logs': p})
        self.assertIn('28/10/2026 00:00:00', rotulo)
        self.assertIn('30/10/2026 11:00:00', rotulo)

    def test_filtro_nao_atribui_linhas_sem_timestamp_ao_periodo(self):
        p = periodo_logs('2026-10-28T03:00:00Z', '2026-10-30T02:59:59.999999Z', datetime(2026, 10, 30, 14, tzinfo=timezone.utc))
        texto = '\n'.join(['2026-10-28T02:59:59Z antes', '2026-10-28T03:00:00Z início',
                           '2026-10-29T23:59:59.999999999-03:00 fim', '2026-10-30T03:00:00Z depois', 'sem horário'])
        r = filtrar_logs_periodo(texto, p)
        self.assertEqual(r['linhas_amostra'], 2)
        self.assertEqual(r['linhas_fora_periodo'], 2)
        self.assertEqual(r['linhas_sem_timestamp'], 1)
        self.assertNotIn('depois', r['texto'])


class PeriodoAPITests(unittest.TestCase):
    # Reutiliza somente a fixture, sem executar novamente os testes existentes.
    setUp = fixtures.DiagnosticoAPITests.setUp
    consultar = fixtures.DiagnosticoAPITests.consultar
    def test_api_recebe_inicio_pedido_sem_tail_e_filtra_fim(self):
        self.api.read_namespaced_pod_log.side_effect = lambda **kw: '\n'.join([
            '2026-10-26T23:59:59Z fora', '2026-10-28T03:00:00Z ERROR dentro',
            '2026-10-28T22:40:00Z depois', 'sem timestamp'])
        r = self.consultar(inicio_utc='2026-10-27T03:00:00Z', fim_utc='2026-10-28T12:00:00Z')
        for chamada in self.api.read_namespaced_pod_log.call_args_list:
            self.assertEqual(chamada.kwargs['since_seconds'], 157200)
            self.assertNotIn('tail_lines', chamada.kwargs)
            self.assertEqual(chamada.kwargs['limit_bytes'], BYTES_VARREDURA_LOG+1)
        log = r['pods'][0]['logs'][0]
        self.assertIn('ERROR dentro', log['texto'])
        self.assertNotIn('depois', log['texto'])
        self.assertEqual(log['linhas_sem_timestamp'], 1)

    def test_intervalo_invalido_nao_chama_api(self):
        r = self.consultar(inicio_utc='2026-10-31T00:00:00Z', fim_utc='2026-11-01T00:00:00Z')
        self.assertEqual(r['codigo'], 'recorte_invalido')
        self.api.list_namespaced_pod.assert_not_called()
