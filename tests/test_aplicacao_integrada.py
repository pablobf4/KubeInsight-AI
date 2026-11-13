"""Funcionalidades incorporadas ao app: ReAct, LCEL, lotes, memória e avaliação."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from langchain_core.exceptions import OutputParserException
from langchain_core.output_parsers import JsonOutputParser

from kubeinsight.aplicacao.fabrica import criar_conversa
from kubeinsight.aplicacao.planejamento import criar_pipeline, preparar_requisicao
from kubeinsight.aplicacao import conhecimento, lotes
from kubeinsight.academia.execucao import executar_avaliacao
from kubeinsight.infraestrutura.configuracao import Configuracao


class AplicacaoIntegradaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name)
        self.config = Configuracao(raiz=self.raiz, modo='demo')
        (self.raiz / 'evaluation').mkdir()
        shutil.copyfile(Path(__file__).resolve().parents[1] / 'evaluation/trajetorias_v1.json',
                        self.raiz / 'evaluation/trajetorias_v1.json')

    def test_plano_lcel_equivale_ao_imperativo_e_escapa_json(self):
        pergunta = 'Consulte pods do auth em Homolog'
        planos = lotes.comparar_planos(self.config, pergunta)
        self.assertTrue(planos['equivalentes'])
        consulta = criar_pipeline(self.config).invoke(pergunta)
        requisicao = json.loads(preparar_requisicao('Texto "com aspas"\nsegunda linha', consulta))
        self.assertEqual(requisicao['consulta'], planos['lcel'])
        self.assertIn('"com aspas"', requisicao['pergunta'])
        with self.assertRaises(OutputParserException):
            JsonOutputParser().invoke('formato inválido')

    def test_react_consulta_quatro_fontes_e_preserva_contexto(self):
        self.config.estrategia_agente = 'react'
        bot = criar_conversa(self.config, usar_nli=False)
        r = bot.invoke('Consulte pods, métricas, erros e investigações do auth em Homolog', sessao='react')
        self.assertEqual({t['ferramenta'] for t in r['trajetoria']}, {
            'consultar_pods', 'consultar_metricas', 'buscar_erros_historicos', 'consultar_investigacoes',
        })
        self.assertFalse(r['consultas_faltantes'])
        self.assertEqual(r['estrategia_agente'], 'react')
        self.assertEqual(r['roteamento'], 'combinada')
        segundo = bot.invoke('e as métricas dele?', sessao='react')
        self.assertEqual(segundo['escopo']['servico'], 'auth')
        self.assertEqual(segundo['trajetoria'][0]['ferramenta'], 'consultar_metricas')

    def test_batch_e_stream_consultam_com_isolamento(self):
        perguntas = ['Consulte pods do auth em Homolog', 'Consulte métricas do worker-email em Homolog']
        batch = lotes.executar_lote(self.config, perguntas, 'lote', usar_nli=False)
        stream = list(lotes.acompanhar_lote(self.config, perguntas, 'lote', usar_nli=False))
        for rs in (batch, stream):
            self.assertEqual([r['escopo']['servico'] for r in rs], ['auth', 'worker-email'])
            self.assertTrue(all(r['trajetoria'] for r in rs))
            self.assertTrue(all('history_output' not in r for r in rs))
        self.assertEqual(lotes.resumir_lote(batch)['totais']['consultas'], 2)
        isolada = lotes.executar_lote(self.config, ['e as métricas dele?'], 'lote', usar_nli=False)
        self.assertEqual(isolada[0]['status'], 'esclarecimento')

    def test_conhecimento_reutiliza_vetores_e_restaura_geracao(self):
        a = conhecimento.salvar_anotacoes(self.config, 'caderno', 'CPU medida em milicores.')
        b = conhecimento.salvar_anotacoes(self.config, 'caderno', 'CPU medida em milicores.')
        self.assertEqual(a['versao'], b['versao'])
        self.assertEqual(b['novos_vetores'], 0)
        c = conhecimento.salvar_anotacoes(self.config, 'caderno', 'CPU medida em milicores.\n\nSenha inválida é histórica.')
        self.assertNotEqual(c['versao'], a['versao'])
        self.assertEqual(c['reutilizados'], 1)
        conhecimento.restaurar_conhecimento(self.config, 'caderno', a['versao'])
        self.assertEqual(conhecimento.inspecionar_conhecimento(self.config, 'caderno')['anotacoes'], ['CPU medida em milicores.'])
        self.assertFalse(conhecimento.inspecionar_conhecimento(self.config, 'outra')['disponivel'])

    def test_conversation_chain_persiste_turnos_e_referencias(self):
        conhecimento.salvar_anotacoes(self.config, 'memoria', 'CPU é medida em milicores.\n\nA memória é medida em bytes.')
        a = conhecimento.conversar_sobre_anotacoes(self.config, 'memoria', 'CPU milicores', memoria='buffer')
        b = conhecimento.conversar_sobre_anotacoes(self.config, 'memoria', 'e a CPU?', memoria='vetorial')
        self.assertEqual(a['mensagens_no_contexto'], 2)
        self.assertEqual(b['mensagens_no_contexto'], 4)
        self.assertTrue(b['referencias']['resultados'])
        self.assertEqual(b['modo'], 'demo')
        c = conhecimento.conversar_sobre_anotacoes(self.config, 'memoria', 'E memória?', memoria='janela')
        self.assertEqual(c['memoria'], 'janela')

    def test_avaliacao_executa_todo_dataset_no_nucleo(self):
        r = executar_avaliacao(self.raiz)
        self.assertEqual(r['n'], 6)
        self.assertEqual(r['ferramentas_corretas'], 6)
        self.assertEqual(r['argumentos_corretos'], 6)
        self.assertEqual(r['conclusoes_proibidas'], 0)
        self.assertTrue(all(c['trajetoria'] for c in r['casos']))

    def test_registro_persiste_e_consulta_natural_filtra_o_servico(self):
        from kubeinsight.aplicacao.registros import registrar_investigacao, consultar_registros
        registrar_investigacao(self.config, 'auth', 'DUMMY: lentidão', 'Métrica observada, sem causa confirmada.')
        registrar_investigacao(self.config, 'worker-email', 'DUMMY: atraso', 'Outra investigação.')
        r = consultar_registros(self.config, 'Investigações do auth em Homolog')
        self.assertEqual(r['resultado']['quantidade_retornada'], 1)
        self.assertEqual(r['resultado']['investigacoes'][0]['servico'], 'auth')

    def test_front_navega_e_executa_novas_funcionalidades(self):
        from streamlit.testing.v1 import AppTest
        from kubeinsight.ui import web
        web.conectar.clear()
        self.addCleanup(web.conectar.clear)
        with patch.object(web.Configuracao, 'do_ambiente', return_value=self.config), patch.object(
            lotes, 'criar_conversa', side_effect=lambda cfg, **kw: criar_conversa(cfg, usar_nli=False)
        ), patch.object(web, 'criar_conversa', side_effect=lambda cfg: criar_conversa(cfg, usar_nli=False)):
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py'), default_timeout=30).run()
            next(r for r in app.radio if r.label == 'O que você quer fazer?').set_value('Várias consultas').run()
            next(b for b in app.button if b.label == 'Executar consultas').click().run()
            self.assertFalse(app.exception)
            self.assertEqual(len(app.session_state['resultado_lote']), 2)
            next(r for r in app.radio if r.label == 'O que você quer fazer?').set_value('Minhas anotações').run()
            next(b for b in app.button if b.label == 'Salvar anotações').click().run()
            self.assertFalse(app.exception)
            next(b for b in app.button if b.label == 'Conversar sobre as anotações').click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state['resposta_caderno']['mensagens_no_contexto'], 2)
            next(t for t in app.toggle if t.label == 'Opções avançadas').set_value(True).run()
            next(s for s in app.selectbox if s.label == 'Ferramenta avançada').set_value('Avaliações e rubricas').run()
            next(b for b in app.button if b.label == 'Executar avaliação offline').click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state['avaliacao_atual']['n'], 6)
            next(s for s in app.selectbox if s.label == 'Ferramenta avançada').set_value('Busca e índice').run()
            self.assertFalse(app.exception)
