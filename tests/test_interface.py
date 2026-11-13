"""Regressões da reorganização: imports, recursos locais e conversa pelo front."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kubeinsight.infraestrutura.configuracao import Configuracao

class InterfaceTests(unittest.TestCase):
    def test_chat_executa_consulta_geral_e_reexibe_resultado(self):
        from streamlit.testing.v1 import AppTest
        from kubeinsight.aplicacao.fabrica import criar_conversa
        from kubeinsight.ui import web
        with tempfile.TemporaryDirectory() as temporario:
            config=Configuracao(raiz=Path(temporario),modo='demo')
            web.conectar.clear();self.addCleanup(web.conectar.clear)
            with patch.object(web.Configuracao,'do_ambiente',return_value=config),patch.object(
                web,'criar_conversa',side_effect=lambda cfg:criar_conversa(cfg,usar_nli=False)):
                app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),default_timeout=30).run()
                self.assertFalse(any(s.label in ('Serviço','Ambiente dos registros') for s in app.selectbox))
                next(t for t in app.toggle if t.label=='Opções avançadas').set_value(True).run()
                next(s for s in app.selectbox if s.label=='Estratégia de execução').set_value('react').run()
                app.chat_input[0].set_value('Quais pods apresentaram erros hoje').run()
                self.assertFalse(app.exception)
                r=app.session_state['mensagens'][-1]['resultado']
                self.assertEqual(r['tipo_consulta'],'geral')
                self.assertEqual(r['totais']['servicos'],2)
                self.assertEqual(len(app.dataframe),1)
                self.assertTrue(any(s.value=='Verificação geral dos serviços' for s in app.subheader))
                self.assertTrue(any('não comprova ausência de falhas' in s.value for s in app.info))
                app.run()
                self.assertFalse(app.exception)
                self.assertEqual(len(app.session_state['mensagens']),2)
    def test_configuracao_preserva_a_raiz_apos_mover_os_modulos(self):
        from kubeinsight.infraestrutura.caminhos import RAIZ_PROJETO
        raiz = Path(__file__).resolve().parents[1]
        self.assertEqual(Configuracao().raiz, raiz)
        self.assertEqual(RAIZ_PROJETO, raiz)

    def test_chat_web_preserva_contexto_e_reinicia_sessao(self):
        from streamlit.testing.v1 import AppTest
        from kubeinsight.aplicacao.fabrica import criar_conversa
        from kubeinsight.ui import web

        with tempfile.TemporaryDirectory() as temporario:
            config = Configuracao(raiz=Path(temporario), modo='demo')
            # Usa o executor e a memória verdadeiros, com ferramentas DUMMY.
            # Desliga apenas o NLI para manter a verificação offline.
            web.conectar.clear()
            self.addCleanup(web.conectar.clear)
            with patch.object(web.Configuracao, 'do_ambiente', return_value=config), patch.object(
                web, 'criar_conversa', side_effect=lambda cfg: criar_conversa(cfg, usar_nli=False)
            ):
                app = AppTest.from_file(
                    str(Path(__file__).resolve().parents[1] / 'app.py'),
                    default_timeout=30,
                ).run()
                self.assertFalse(app.exception)
                sessao = app.session_state['sessao']
                app.chat_input[0].set_value('Consulte os pods do auth em Homolog').run()
                self.assertFalse(app.exception)
                app.chat_input[0].set_value('e as métricas dele?').run()
                self.assertFalse(app.exception)
                mensagens = app.session_state['mensagens']
                self.assertEqual(len(mensagens), 4)
                resposta = mensagens[-1]['resultado']
                self.assertEqual(resposta['escopo']['servico'], 'auth')
                self.assertEqual(resposta['trajetoria'][0]['ferramenta'], 'consultar_metricas')
                self.assertEqual(len(app.chat_message), 4)

                next(b for b in app.button if b.label == 'Nova conversa').click().run()
                self.assertFalse(app.exception)
                self.assertNotEqual(app.session_state['sessao'], sessao)
                self.assertEqual(app.session_state['mensagens'], [])
                app.chat_input[0].set_value('e as métricas dele?').run()
                self.assertFalse(app.exception)
                self.assertEqual(
                    app.session_state['mensagens'][-1]['resultado']['status'],
                    'esclarecimento',
                )
