"""Clareza da interface com preservação dos fatos e acesso explícito aos detalhes."""
import copy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from kubeinsight.academia.demo import criar_ferramentas_demo
from kubeinsight.aplicacao.apresentacao import construir_visao
from kubeinsight.aplicacao.resumo_usuario import construir_resumo_usuario, mensagem_amigavel, resumo_para_texto, formatar_processador
from kubeinsight.infraestrutura.configuracao import Configuracao


class LinguagemUsuarioTests(unittest.TestCase):
    def resultado(self):
        obs=criar_ferramentas_demo()[-1].invoke({'servico':'pesquisa-preco'})
        r=dict(run_id='teste-interface',intermediate_steps=[(SimpleNamespace(tool='investigar_pods'),obs)])
        v=construir_visao(r,dict(status='inconclusiva',erro='nli_indisponivel'),modo='demo',
                         escopo=dict(servico='pesquisa-preco',ambiente='Homolog'))
        return dict(visao=v,resposta='relatório original',run_id='teste-interface',modo='demo')

    def test_rabbitmq_e_explicado_sem_alterar_fatos_ou_contar_incidentes(self):
        r=self.resultado()
        pod=r['visao']['diagnosticos'][0]['pods'][0]
        # Esta amostra de RabbitMQ substitui integralmente o log da demonstração.
        pod['logs'][0] = dict(container='app', anterior=False, status='ok')
        pod['logs'][0]['texto']='\n'.join(
            f'2026-10-28T08:13:2{i}Z RabbitMQ.Client.Exceptions.BrokerUnreachableException: endpoint indisponível'
            for i in range(3))
        antes=copy.deepcopy(r)
        s=construir_resumo_usuario(r)
        self.assertEqual(r,antes)
        self.assertEqual(s['achados'][0]['linhas'],3)
        self.assertIn('fila de mensagens (RabbitMQ)',s['achados'][0]['descricao'])
        self.assertIn('28/10/2026 às 05:13',s['achados'][0]['horario'])
        self.assertNotIn('fora do ar',s['achados'][0]['descricao'])
        self.assertNotIn('3 incidentes',resumo_para_texto(s))

    def test_prontidao_desconhecida_nao_vira_confirmacao_de_funcionamento(self):
        r=self.resultado()
        r['visao']['pods'][0].update(fase='Running',pod_ready=None)
        s=construir_resumo_usuario(r)
        self.assertEqual(s['situacao'],'Estado atual consultado')
        self.assertTrue(any('não confirma' in a for a in s['avisos']))

    def test_falha_de_leitura_nao_vira_ausencia_de_erros(self):
        r=self.resultado()
        r['visao']['diagnosticos'][0]['pods'][0]['logs'][0].update(status='indisponivel',texto='')
        r['visao']['erros']=[dict(fonte='logs',mensagem='Acesso negado')]
        s=construir_resumo_usuario(r)
        self.assertTrue(s['incompleto'])
        self.assertTrue(any('não pôde ser consultada' in a for a in s['avisos']))
        self.assertFalse(any('Não encontrei linhas' in a for a in s['observacoes']))

    def test_unidades_amigaveis_nao_inventam_porcentagem_de_capacidade(self):
        r=self.resultado()
        r['visao']['metricas']=[dict(cpu_milicores=250,memoria_mib=64,coletado_em='2026-10-28T08:00:00Z')]
        s=construir_resumo_usuario(r)
        self.assertEqual(s['metricas'][0]['cpu'],'0,25 núcleo')
        self.assertEqual(s['metricas'][0]['memoria'],'67,1 MB')
        self.assertNotIn('%',s['metricas'][0]['cpu'])
        self.assertIn('67,1 MB',resumo_para_texto(s))

    def test_consumo_positivo_pequeno_nao_aparece_como_zero(self):
        for valor in (0.231545, 0.463918, 0.000001, 9.999):
            with self.subTest(valor=valor):
                self.assertEqual(formatar_processador(valor),'< 0,01 núcleo')
        self.assertEqual(formatar_processador(0),'0,00 núcleo')
        self.assertEqual(formatar_processador(10),'0,01 núcleo')
        self.assertEqual(formatar_processador(None),'Não informado')

    def test_falha_historica_tem_destaque_sem_mudar_estado_atual(self):
        r=self.resultado()
        r['visao']['pods'][0].update(fase='Running',pod_ready=True)
        grupo=dict(mensagem='Erro ao criar checkout junto ao serviço de pagamento.', status_http=502,
                   nivel='Error',ocorrencias=[dict(timestamp_utc='2026-10-27T18:42:58Z',detalhes_origem={})])
        r['visao'].update(historico_consultado=True,historico=[grupo])
        antes=copy.deepcopy(r)
        s=construir_resumo_usuario(r)
        self.assertEqual(r,antes)
        self.assertEqual(s['situacao'],'Encontrei falhas em registros anteriores')
        self.assertEqual(s['estado_servico'],'Em execução na consulta')
        self.assertEqual(s['historico_resumido'][0]['descricao'],'Não foi possível iniciar o pagamento.')
        self.assertEqual(s['historico'][0]['mensagem'],grupo['mensagem'])

    def test_recusa_por_regra_nao_e_apresentada_como_falha_do_sistema(self):
        r=self.resultado()
        r['visao']['pods'][0].update(fase='Running',pod_ready=True)
        r['visao'].update(historico_consultado=True,historico=[dict(
            mensagem='Não é permitido cancelar item de pesquisa finalizada ou excluída.',
            status_http=400,nivel='Warning',ocorrencias=[])])
        s=construir_resumo_usuario(r)
        self.assertEqual(s['situacao'],'Em execução na consulta')
        self.assertEqual(s['historico_resumido'][0]['categoria'],'Solicitação recusada pelo serviço')
        self.assertFalse(s['historico_resumido'][0]['falha'])

    def test_mensagem_tecnica_em_ingles_tem_explicacao_e_original_preservado(self):
        r=self.resultado()
        original="Invalid salt: salt cannot be null or empty (Parameter 'salt')"
        r['visao'].update(historico_consultado=True,historico=[dict(
            mensagem=original,status_http=500,nivel='Error',ocorrencias=[])])
        s=construir_resumo_usuario(r)
        self.assertEqual(s['historico_resumido'][0]['descricao'],'Um parâmetro de segurança obrigatório estava vazio ou ausente.')
        self.assertEqual(s['historico_resumido'][0]['mensagem_original'],original)

    def test_motivo_do_provedor_fica_limitado_a_ocorrencia_de_exemplo(self):
        r=self.resultado()
        r['visao'].update(historico_consultado=True,historico=[dict(
            mensagem='Erro ao criar checkout junto ao serviço de pagamento.',status_http=502,nivel='Error',
            ocorrencias=[dict(timestamp_utc='2026-10-27T18:42:58Z',detalhes_origem=dict(
                excecao='The checkout payment method is not available for this account.')),
                         dict(timestamp_utc='2026-10-26T10:00:00Z',detalhes_origem={})])])
        s=construir_resumo_usuario(r)
        self.assertTrue(s['historico_resumido'][0]['detalhe_exemplo'].startswith('Nesse exemplo'))
        self.assertIn('não estava disponível para a conta',s['historico_resumido'][0]['detalhe_exemplo'])

    def test_pendencia_explicita_fonte_sem_inventar_motivo(self):
        r=self.resultado()
        r['visao']['erros']=[dict(fonte='eventos · pod-123',mensagem='Acesso negado (HTTP 403)')]
        s=construir_resumo_usuario(r)
        self.assertEqual(s['pendencias'],['Não houve autorização para consultar os avisos do serviço.'])
        self.assertIn('Este resultado está incompleto.',resumo_para_texto(s))
        r['visao']['erros']=[dict(fonte='eventos',mensagem='Leitura não disponível.')]
        s=construir_resumo_usuario(r)
        self.assertNotIn('autorização',' '.join(s['pendencias']))

    def test_pendencia_de_etapa_faltante_aparece_no_resumo_exportado(self):
        r=self.resultado()
        r['consultas_faltantes']=['investigar_pods']
        s=construir_resumo_usuario(r)
        self.assertTrue(s['incompleto'])
        self.assertIn('a investigação do serviço',s['pendencias'][0])
        self.assertIn(s['pendencias'][0],resumo_para_texto(s))
    def test_diagnostico_indisponivel_nao_vira_investigacao_salva(self):
        r=self.resultado()
        r['visao']['erros']=[dict(fonte='Investigação de pods no Kubernetes',mensagem='Leitura indisponível.')]
        s=construir_resumo_usuario(r)
        self.assertEqual(s['pendencias'],['Não foi possível consultar a investigação do serviço.'])
        r['visao']['erros']=[dict(fonte='Investigações registradas',mensagem='Leitura indisponível.')]
        self.assertEqual(construir_resumo_usuario(r)['pendencias'],['Não foi possível consultar as investigações salvas.'])

    def test_registros_anteriores_permanecem_identificados_como_anteriores(self):
        r=self.resultado()
        r['visao'].update(historico_consultado=True,historico=[dict(mensagem='Senha inválida.',ocorrencias=[])])
        s=construir_resumo_usuario(r)
        self.assertTrue(any('registros anteriores' in a for a in s['avisos']))
        self.assertEqual(s['historico'][0]['mensagem'],'Senha inválida.')

    def test_esclarecimento_do_historico_nao_exige_vocabulário_tecnico(self):
        s=mensagem_amigavel(dict(resposta='O serviço worker-email não tem aplicação histórica mapeada.',
                                escopo=dict(servico='worker-email')))
        self.assertIn('registros antigos',s)
        self.assertNotIn('mapeada',s)

    def test_front_esconde_opcoes_tecnicas_e_preserva_detalhes_sob_demanda(self):
        from streamlit.testing.v1 import AppTest
        from kubeinsight.aplicacao.fabrica import criar_conversa
        from kubeinsight.ui import web
        with tempfile.TemporaryDirectory() as temporario:
            c=Configuracao(raiz=Path(temporario),modo='demo')
            web.conectar.clear()
            self.addCleanup(web.conectar.clear)
            with patch.object(web.Configuracao,'do_ambiente',return_value=c),patch.object(
                web,'criar_conversa',side_effect=lambda cfg:criar_conversa(cfg,usar_nli=False)):
                app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),default_timeout=30).run()
                self.assertFalse(app.exception)
                self.assertFalse(any(s.label=='Estratégia de execução' for s in app.selectbox))
                self.assertFalse(any(s.label=='Ferramenta avançada' for s in app.selectbox))
                self.assertFalse(any(s.label in ('Serviço','Ambiente dos registros') for s in app.selectbox))
                app.chat_input[0].set_value('Investigue auth').run()
                self.assertFalse(app.exception)
                self.assertEqual(len(app.json),0)
                self.assertEqual(len(app.code),0)
                self.assertTrue(any('Autenticação' in s.value for s in app.subheader))
                next(t for t in app.toggle if t.label=='Ver registros completos e detalhes da consulta').set_value(True).run()
                self.assertFalse(app.exception)
                self.assertGreater(len(app.json),0)
                next(t for t in app.toggle if t.label=='Opções avançadas').set_value(True).run()
                self.assertFalse(app.exception)
                self.assertTrue(any(s.label=='Estratégia de execução' for s in app.selectbox))
                self.assertFalse(any(s.label in ('Serviço','Ambiente dos registros') for s in app.selectbox))
                self.assertEqual(len(app.session_state['mensagens']),2)
