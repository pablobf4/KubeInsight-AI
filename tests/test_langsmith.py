"""Rastreamento do uso normal com cliente LangSmith simulado, sem rede nem LLM remoto."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from langsmith import Client

from kubeinsight.academia.demo import ModeloDemo, criar_ferramentas_demo
from kubeinsight.aplicacao.integrador import Conversa
from kubeinsight.infraestrutura.configuracao import Configuracao


class LangSmithTests(unittest.TestCase):
    def setUp(self):
        temporario = tempfile.TemporaryDirectory()
        self.addCleanup(temporario.cleanup)
        self.raiz = Path(temporario.name)
        self.config = Configuracao(raiz=self.raiz, langsmith_tracing=True,
                                   langsmith_project='teste-chat')
        self.bot = Conversa(self.config, criar_ferramentas_demo(), ModeloDemo())
        self.client = Mock(spec=Client)
        cliente = patch('langchain_core.tracers.langchain.get_client', return_value=self.client)
        cliente.start()
        self.addCleanup(cliente.stop)

    def criados(self):
        return [chamada.kwargs for chamada in self.client.create_run.call_args_list]

    def raizes(self):
        return [r for r in self.criados() if r['name'] == 'KubeInsight AI']

    def test_chat_envia_raiz_modelo_ferramenta_e_resposta(self):
        resultado = self.bot.invoke('Consulte os pods do auth em Homolog', sessao='chat')
        raiz, = self.raizes()
        self.assertEqual(raiz['session_name'], 'teste-chat')
        self.assertEqual(raiz['inputs']['pergunta'], 'Consulte os pods do auth em Homolog')
        tipos = {r['run_type'] for r in self.criados()}
        self.assertTrue({'chain', 'llm', 'tool'} <= tipos)
        self.assertTrue(all(r['trace_id'] == raiz['id'] for r in self.criados()))
        conclusao = next(c.kwargs for c in self.client.update_run.call_args_list
                         if c.kwargs['run_id'] == raiz['id'])
        self.assertEqual(conclusao['outputs']['resposta'], resultado['resposta'])
        self.assertIsNotNone(conclusao['end_time'])

    def test_agrupa_turnos_e_separa_usuarios_sessoes_e_modos(self):
        for usuario, sessao, modo in (
            ('a', 'primeira', 'demo'), ('a', 'primeira', 'demo'),
            ('a', 'segunda', 'demo'), ('b', 'primeira', 'demo'), ('a', 'primeira', 'real'),
        ):
            self.config.modo = modo
            self.bot.invoke('Consulte pods do auth em Homolog', usuario=usuario, sessao=sessao)
        ids = [r['extra']['metadata']['session_id'] for r in self.raizes()]
        self.assertEqual(ids[0], ids[1])
        self.assertEqual(len(set(ids)), 4)

    def test_consulta_geral_registra_ferramentas_sem_chamar_modelo(self):
        resultado = self.bot.invoke('Existe algum erro em algum pod hoje?')
        self.assertEqual(resultado['tipo_consulta'], 'geral')
        self.assertEqual(len(self.raizes()), 1)
        ferramentas = [r for r in self.criados() if r['run_type'] == 'tool']
        self.assertGreaterEqual(len(ferramentas), len(self.config.servicos))
        self.assertEqual({r['name'] for r in ferramentas}, {'investigar_pods'})
        self.assertFalse(any(r['run_type'] == 'llm' for r in self.criados()))
        self.assertTrue(all(r['trace_id'] == self.raizes()[0]['id'] for r in ferramentas))

    def test_esclarecimento_tambem_registra_resposta(self):
        resultado = self.bot.invoke('e ele?')
        self.assertEqual(resultado['status'], 'esclarecimento')
        self.assertEqual(len(self.raizes()), 1)
        self.assertTrue(any((c.kwargs.get('outputs') or {}).get('status') == 'esclarecimento'
                            for c in self.client.update_run.call_args_list))

    def test_falha_no_envio_do_trace_nao_interrompe_consulta(self):
        self.client.create_run.side_effect = RuntimeError('LangSmith indisponível no teste')
        with patch('langchain_core.tracers.langchain.log_error_once'):
            resultado = self.bot.invoke('Consulte os pods do auth em Homolog')
        self.assertTrue(self.client.create_run.called)
        self.assertEqual(resultado['trajetoria'][0]['ferramenta'], 'consultar_pods')
        self.assertTrue(resultado['resposta'])

    def test_desativado_nao_envia_nem_com_variavel_global_ativa(self):
        self.config.langsmith_tracing = False
        with patch.dict(os.environ, {'LANGSMITH_TRACING': 'true'}):
            self.bot.invoke('Consulte os pods do auth em Homolog')
            self.bot.invoke('Existe algum erro em algum pod hoje?')
        self.client.create_run.assert_not_called()
        self.client.update_run.assert_not_called()

    def test_configuracao_le_env_e_preserva_variaveis_do_processo(self):
        (self.raiz / '.env').write_text(
            'LANGSMITH_TRACING=true\nLANGSMITH_PROJECT=meu-chat\nLANGSMITH_EVALUATION=true\nLANGSMITH_DATASET=perguntas\n', encoding='utf-8')
        with patch.dict(os.environ, {'KUBEINSIGHT_MODE': 'demo'}, clear=True):
            config = Configuracao.do_ambiente(self.raiz)
            self.assertTrue(config.langsmith_tracing)
            self.assertEqual(config.langsmith_project, 'meu-chat')
            self.assertTrue(config.langsmith_avaliacao)
            self.assertEqual(config.langsmith_dataset, 'perguntas')
        with patch.dict(os.environ, {'KUBEINSIGHT_MODE': 'demo', 'LANGSMITH_TRACING': 'false',
                                    'LANGSMITH_PROJECT': 'outro-chat'}, clear=True):
            config = Configuracao.do_ambiente(self.raiz)
            self.assertFalse(config.langsmith_tracing)
            self.assertEqual(config.langsmith_project, 'outro-chat')


if __name__ == '__main__':
    unittest.main()
