"""Avaliação online com dados controlados e publicação simulada; sem rede."""
import json
import tempfile
import threading
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from langsmith import Client
from langsmith.utils import LangSmithConflictError, LangSmithNotFoundError

from kubeinsight.academia.demo import ModeloDemo, criar_ferramentas_demo
from kubeinsight.academia.online import avaliar_consulta
from kubeinsight.aplicacao.integrador import Conversa
from kubeinsight.infraestrutura.avaliacao_online import PublicadorAvaliacoes, ler_avaliacao
from kubeinsight.infraestrutura.configuracao import Configuracao
from kubeinsight.validacao.analise import _selo


def consulta():
    return dict(status='validada', resposta='Um pod em execução.',
        escopo=dict(servico='auth', aplicacao='Dummy.Auth', ambiente='Homolog', intencoes=['pods']),
        trajetoria=[dict(ferramenta='consultar_pods', argumentos=dict(servico='auth'), status='ok')])


class MetricasOnlineTests(unittest.TestCase):
    def test_consulta_completa_e_dados_ausentes(self):
        metricas = avaliar_consulta(consulta())
        for chave in ('resposta_presente', 'cobertura_consultas_planejadas', 'argumentos_no_escopo', 'sucesso_ferramentas'):
            self.assertEqual(metricas[chave]['score'], 1)
        for chave in ('integridade_citacoes', 'suporte_nli_medio'):
            self.assertIsNone(metricas[chave]['score'])
            self.assertEqual(metricas[chave]['denominador'], 0)

    def test_chamadas_duplicadas_nao_cobrem_ferramenta_faltante(self):
        resultado = consulta()
        resultado['escopo']['intencoes'].append('metricas')
        resultado['trajetoria'] *= 2
        self.assertEqual(avaliar_consulta(resultado)['cobertura_consultas_planejadas']['score'], .5)

    def test_ferramenta_extra_e_detectada_mesmo_com_plano_completo(self):
        resultado = consulta()
        resultado['trajetoria'].append(dict(ferramenta='consultar_metricas', argumentos=dict(servico='auth'), status='ok'))
        metricas = avaliar_consulta(resultado)
        self.assertEqual(metricas['cobertura_consultas_planejadas']['score'], 1)
        self.assertEqual(metricas['ferramentas_no_plano']['score'], .5)

    def test_argumento_errado_e_leitura_parcial(self):
        resultado = consulta()
        resultado['trajetoria'][0]['argumentos']['servico'] = 'outro'
        metricas = avaliar_consulta(resultado)
        self.assertEqual(metricas['argumentos_no_escopo']['score'], 0)
        self.assertEqual(metricas['cobertura_consultas_planejadas']['score'], 0)
        resultado['trajetoria'][0]['argumentos']['servico'] = 'auth'
        resultado['trajetoria'][0]['status'] = 'parcial'
        metricas = avaliar_consulta(resultado)
        self.assertEqual(metricas['sucesso_ferramentas']['score'], 0)
        self.assertEqual(metricas['cobertura_consultas_planejadas']['score'], 0)

    def test_historico_confere_aplicacao_e_ambiente(self):
        resultado = consulta()
        resultado['escopo']['intencoes'] = ['historico']
        resultado['trajetoria'] = [dict(ferramenta='buscar_erros_historicos', status='ok',
            argumentos=dict(aplicacao='Dummy.Auth', ambiente='Producao'))]
        self.assertEqual(avaliar_consulta(resultado)['argumentos_no_escopo']['score'], 0)
        resultado['trajetoria'][0]['argumentos']['ambiente'] = 'Homolog'
        self.assertEqual(avaliar_consulta(resultado)['cobertura_consultas_planejadas']['score'], 1)

    def test_diagnostico_confere_periodo_e_pod(self):
        resultado = consulta()
        resultado['escopo'].update(intencoes=['diagnostico'], pod='auth-1', inicio_utc='2026-11-04T03:00:00+00:00')
        resultado['trajetoria'] = [dict(ferramenta='investigar_pods', status='ok',
            argumentos=dict(servico='auth', pod='outro', inicio_utc=resultado['escopo']['inicio_utc']))]
        self.assertEqual(avaliar_consulta(resultado)['argumentos_no_escopo']['score'], 0)
        resultado['trajetoria'][0]['argumentos']['pod'] = 'auth-1'
        self.assertEqual(avaliar_consulta(resultado)['argumentos_no_escopo']['score'], 1)
        resultado['trajetoria'][0]['argumentos']['inicio_utc'] = 'outro-periodo'
        self.assertEqual(avaliar_consulta(resultado)['argumentos_no_escopo']['score'], 0)

    def test_geral_conta_servicos_nao_consultados(self):
        resultado = dict(tipo_consulta='geral', status='parcial', resposta='Só um serviço foi consultado.',
            escopo=dict(servicos=['auth', 'api']), trajetoria=[dict(ferramenta='investigar_pods',
            argumentos=dict(servico='auth', pod=''), status='ok')])
        self.assertEqual(avaliar_consulta(resultado)['cobertura_consultas_planejadas']['score'], .5)

    def test_esclarecimento_nao_e_falha_de_ferramentas(self):
        metricas = avaliar_consulta(dict(status='esclarecimento', resposta='Qual serviço?', escopo=consulta()['escopo']))
        self.assertEqual(metricas['resposta_presente']['score'], 1)
        self.assertIsNone(metricas['cobertura_consultas_planejadas']['score'])
        self.assertIsNone(metricas['argumentos_no_escopo']['score'])
        self.assertEqual(avaliar_consulta(dict(status='erro'))['resposta_presente']['score'], 0)

    def test_citacoes_detectam_fonte_alterada_e_nli_inclui_bloqueados(self):
        fonte = dict(fonte_id='f1', campos=dict(estado=dict(texto='Running')))
        fonte['integridade'] = _selo(fonte)
        afirmacao = dict(fonte_id='f1', campo_id='estado', texto='Running', fonte=fonte,
            escores=dict(entailment=.99, neutral=.009, contradiction=.001))
        resultado = consulta()
        resultado['validacao'] = dict(afirmacoes_com_suporte_estimado=[afirmacao],
            afirmacoes_bloqueadas=[dict(escores=dict(entailment=.01, neutral=.09, contradiction=.9)),
                                  dict(escores=dict(entailment=float('nan'), neutral=0, contradiction=0))])
        metricas = avaliar_consulta(resultado)
        self.assertEqual(metricas['integridade_citacoes']['score'], 1)
        self.assertEqual(metricas['suporte_nli_medio']['denominador'], 2)
        self.assertEqual(metricas['suporte_nli_medio']['score'], .5)
        fonte['campos']['estado']['texto'] = 'Failed'
        self.assertEqual(avaliar_consulta(resultado)['integridade_citacoes']['score'], 0)


class PublicacaoOnlineTests(unittest.TestCase):
    def setUp(self):
        temporario = tempfile.TemporaryDirectory()
        self.addCleanup(temporario.cleanup)
        self.raiz = Path(temporario.name)
        self.config = Configuracao(raiz=self.raiz, langsmith_tracing=True, langsmith_avaliacao=True)
        self.cliente = Mock(spec=Client)
        self.cliente.read_project.return_value = SimpleNamespace(id=uuid.uuid4(), url='https://smith.langchain.com/projeto-teste')
        self.cliente.read_dataset.return_value = SimpleNamespace(id=uuid.uuid4(), url='https://smith.langchain.com/dataset-teste')
        self.publicador = PublicadorAvaliacoes(self.cliente, limite=1)
        for destino, valor in (
            ('kubeinsight.infraestrutura.avaliacao_online.obter_publicador', self.publicador),
            ('kubeinsight.infraestrutura.avaliacao_online.cliente_traces', self.cliente),
            ('langchain_core.tracers.langchain.get_client', self.cliente),
        ):
            remendo = patch(destino, return_value=valor)
            remendo.start()
            self.addCleanup(remendo.stop)
        self.bot = Conversa(self.config, criar_ferramentas_demo(), ModeloDemo())
        self.addCleanup(self.publicador.fechar)

    def obter(self, resultado):
        self.assertTrue(self.publicador.aguardar(timeout=5))
        return ler_avaliacao(self.raiz, resultado['avaliacao_online']['trace_id'])

    def test_publica_feedback_no_trace_correto_e_exemplo_sem_gabarito(self):
        resultado = self.bot.invoke('Consulte pods do auth em Homolog')
        relatorio = self.obter(resultado)
        self.assertEqual(relatorio['status_envio'], 'enviado')
        raiz = next(c.kwargs for c in self.cliente.create_run.call_args_list if c.kwargs['name'] == 'KubeInsight AI')
        self.assertEqual(relatorio['trace_id'], str(raiz['id']))
        exemplo = self.cliente.create_example.call_args.kwargs
        self.assertIsNone(exemplo['reference_outputs'])
        self.assertFalse(exemplo['use_source_run_io'])
        self.assertFalse(exemplo['metadata']['referencia_revisada'])
        self.assertEqual(exemplo['source_run_id'], raiz['id'])
        self.assertEqual(exemplo['inputs']['escopo_resolvido']['servico'], 'auth')
        self.assertEqual(relatorio['dataset'], 'kubeinsight-app-uso-demo')
        chaves = {c.kwargs['key'] for c in self.cliente.create_feedback.call_args_list}
        self.assertEqual(chaves, {'resposta_presente', 'cobertura_consultas_planejadas', 'argumentos_no_escopo',
                                'ferramentas_no_plano', 'sucesso_ferramentas'})
        for chamada in self.cliente.create_feedback.call_args_list:
            self.assertEqual(chamada.kwargs['run_id'], raiz['id'])
            self.assertEqual(chamada.kwargs['session_id'], self.cliente.read_project.return_value.id)

    def test_cria_dataset_ausente_e_trata_criacao_concorrente(self):
        dataset = self.cliente.read_dataset.return_value
        self.cliente.read_dataset.side_effect = [LangSmithNotFoundError('ausente'), dataset]
        self.cliente.create_dataset.side_effect = LangSmithConflictError('criado por outro processo')
        resultado = self.bot.invoke('Consulte pods do auth em Homolog')
        self.assertEqual(self.obter(resultado)['status_envio'], 'enviado')
        self.cliente.create_dataset.assert_called_once()

    def test_fila_nao_bloqueia_chat_e_excesso_fica_registrado(self):
        iniciou = threading.Event()
        liberar = threading.Event()
        def aguardar_envio(**kwargs):
            iniciou.set()
            liberar.wait(timeout=5)
        self.cliente.create_example.side_effect = aguardar_envio
        try:
            primeiro = self.bot.invoke('Consulte pods do auth em Homolog')
            self.assertTrue(iniciou.wait(timeout=2))
            self.assertEqual(primeiro['avaliacao_online']['status_envio'], 'pendente')
            segundo = self.bot.invoke('Consulte pods do auth em Homolog')
            self.assertEqual(segundo['avaliacao_online']['status_envio'], 'fila_cheia')
            self.assertEqual(ler_avaliacao(self.raiz, segundo['avaliacao_online']['trace_id'])['status_envio'], 'fila_cheia')
        finally:
            liberar.set()
        self.assertEqual(self.obter(primeiro)['status_envio'], 'enviado')

    def test_falha_remota_preserva_resposta_e_metricas_locais(self):
        self.cliente.create_example.side_effect = RuntimeError('mensagem sensível que não deve ser registrada')
        with self.assertLogs('kubeinsight.infraestrutura.avaliacao_online', level='WARNING') as logs:
            resultado = self.bot.invoke('Consulte pods do auth em Homolog')
            relatorio = self.obter(resultado)
        self.assertTrue(resultado['resposta'])
        self.assertEqual(relatorio['status_envio'], 'erro')
        self.assertEqual(relatorio['tipo_erro'], 'RuntimeError')
        self.assertEqual(relatorio['metricas']['argumentos_no_escopo']['score'], 1)
        self.assertNotIn('mensagem sensível', ' '.join(logs.output))

    def test_sem_tracing_nao_coleta_e_avaliacao_desativada_nao_publica(self):
        for tracing, avaliacao in ((False, True), (True, False)):
            self.config.langsmith_tracing = tracing
            self.config.langsmith_avaliacao = avaliacao
            resultado = self.bot.invoke('Consulte pods do auth em Homolog')
            self.assertNotIn('avaliacao_online', resultado)
        self.cliente.create_example.assert_not_called()
        self.cliente.create_feedback.assert_not_called()

    def test_modos_usam_datasets_diferentes(self):
        for modo in ('demo', 'real'):
            self.config.modo = modo
            resultado = self.bot.invoke('Consulte pods do auth em Homolog')
            relatorio = self.obter(resultado)
            self.assertEqual(relatorio['dataset'], f'kubeinsight-app-uso-{modo}')
        self.assertEqual({c.kwargs['dataset_name'] for c in self.cliente.read_dataset.call_args_list},
                         {'kubeinsight-app-uso-demo', 'kubeinsight-app-uso-real'})

    def test_erro_de_execucao_tambem_e_avaliado_sem_esconder_excecao(self):
        self.bot.fluxo = Mock()
        self.bot.fluxo.invoke.side_effect = ValueError('falha controlada')
        with self.assertRaisesRegex(ValueError, 'falha controlada'):
            self.bot.invoke('Consulte pods do auth em Homolog')
        self.assertTrue(self.publicador.aguardar(timeout=5))
        relatorio = json.loads(next((self.raiz / 'data/avaliacoes').glob('*.json')).read_text(encoding='utf-8'))
        self.assertEqual(relatorio['status_consulta'], 'erro')
        self.assertEqual(relatorio['metricas']['resposta_presente']['score'], 0)

    def test_leitura_rejeita_caminho_em_lugar_de_uuid(self):
        with self.assertRaises(ValueError):
            ler_avaliacao(self.raiz, '../../.env')

    def test_interface_mostra_metricas_e_links_do_envio_confirmado(self):
        from streamlit.testing.v1 import AppTest
        from kubeinsight.ui import web
        resultado = self.bot.invoke('Consulte pods do auth em Homolog')
        self.obter(resultado)
        web.conectar.clear()
        self.addCleanup(web.conectar.clear)
        with patch.object(web.Configuracao, 'do_ambiente', return_value=self.config), \
             patch.object(web, 'criar_conversa', return_value=self.bot):
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py'), default_timeout=30).run()
            next(t for t in app.toggle if t.label == 'Opções avançadas').set_value(True).run()
            next(s for s in app.selectbox if s.label == 'Ferramenta avançada').set_value('Avaliações e rubricas').run()
            self.assertFalse(app.exception)
            self.assertEqual(app.dataframe[0].value.iloc[0]['Envio'], 'enviado')
            self.assertEqual(app.dataframe[0].value.iloc[0]['cobertura_consultas_planejadas'], 1)
            self.assertTrue(any(b.label == 'Abrir dataset de uso' for b in app.get('link_button')))


if __name__ == '__main__':
    unittest.main()
