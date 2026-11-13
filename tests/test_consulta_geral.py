"""Consulta geral não confunde falta de registros, falha de leitura e erro observado."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch

from langchain_core.tools import tool

from kubeinsight.aplicacao.consulta_geral import executar_consulta_geral
from kubeinsight.aplicacao.integrador import Conversa
from kubeinsight.academia.demo import ModeloDemo
from kubeinsight.dominio.consulta_geral import ConsultaGeral,extrair_consulta_geral
from kubeinsight.dominio.consultas import Esclarecimento
from kubeinsight.infraestrutura.configuracao import Configuracao


class ConsultaGeralTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.config=Configuracao(raiz=Path(self.tmp.name),servicos={
            'api':'LicitaSoft.API','pagamento':'LicitaSoft.Pagamento','worker-email':''})
        self.chamadas=[]
        self.respostas={}
        @tool
        def investigar_pods(servico: str,pod: str='',inicio_utc: str='',fim_utc: str='')->dict:
            """Fonte local de leitura controlada para testes."""
            self.chamadas.append(dict(servico=servico,pod=pod,inicio_utc=inicio_utc,fim_utc=fim_utc))
            resposta=self.respostas.get(servico,{})
            if isinstance(resposta,Exception):raise resposta
            return dict(servico=servico,pods=[],erros=[],parcial=False)|resposta
        self.ferramentas=[investigar_pods]
    def pedido(self,pergunta='Existe algum erro em algum pod hoje?'):
        return extrair_consulta_geral(pergunta,self.config)
    def resultado(self,**kwargs):
        return executar_consulta_geral(self.config,self.ferramentas,self.pedido(),**kwargs)
    def test_frase_do_usuario_e_variantes_sao_gerais(self):
        for pergunta in ('Existe algum erro em algum pod hoje?',
                         'Há problemas em todos os pods hoje?',
                         'Investigue todos os serviços cadastrados hoje',
                         'Algum serviço apresenta falhas hoje?',
                         'Quais pods apresentaram erros hoje',
                         'Quais pods tiveram falhas hoje?',
                         'Quais serviços registraram erros hoje?',
                         'Qual pod apresentou erro hoje?',
                         'Em quais pods ocorreram erros hoje?',
                         'Quais dos pods estão com erros hoje?'):
            with self.subTest(pergunta=pergunta):
                self.assertEqual(self.pedido(pergunta).servicos,list(self.config.servicos))
    def test_nome_especifico_mantem_consulta_individual(self):
        for pergunta in ('Existe erro no pod api hoje?',
                         'Existe algum erro em algum pod da api hoje?',
                         'Quais pods da api apresentaram erros hoje?'):
            self.assertIsNone(self.pedido(pergunta))
    def test_nome_desconhecido_nao_autoriza_consulta_geral(self):
        for pergunta in ('Existe algum erro em algum pod chamado estranho hoje?',
                         'Existe algum erro em algum pod desconhecido hoje?',
                         'Existe algum erro em algum pod do desconhecido hoje?',
                         'Quais pods do desconhecido apresentaram erros hoje?',
                         'Quais pods desconhecidos tiveram erros hoje?'):
            with self.subTest(pergunta=pergunta),self.assertRaises(Esclarecimento):self.pedido(pergunta)
    def test_historico_explicito_nao_vira_logs_do_cluster(self):
        with self.assertRaisesRegex(Esclarecimento,'base histórica'):
            self.pedido('Erros históricos em todos os serviços hoje')
    def test_datas_invalidas_e_relativas_exigem_esclarecimento(self):
        for pergunta in ('Existe algum erro em algum pod ontem?',
                         'Investigue todos os pods entre 31/02/2026 e 30/10/2026'):
            with self.subTest(pergunta=pergunta),self.assertRaises(Esclarecimento):self.pedido(pergunta)
    def test_intervalo_tem_datas_brasileiras_sem_herdar_sessao(self):
        q=self.pedido('Existe algum erro em algum pod entre 28/10/2026 e 30/10/2026?')
        self.assertEqual(q.inicio_utc,'2026-10-28T03:00:00+00:00')
        self.assertEqual(q.fim_utc,'2026-10-31T02:59:59.999999+00:00')
    def test_consulta_todos_com_mesmo_recorte_e_sem_modelo(self):
        modelo=Mock()
        bot=Conversa(self.config,self.ferramentas,modelo)
        r=bot.invoke('Existe algum erro em algum pod hoje?',escopo={'servico':'api'})
        self.assertEqual(r['tipo_consulta'],'geral')
        self.assertEqual(r['totais']['verificados'],3)
        self.assertEqual({c['servico'] for c in self.chamadas},set(self.config.servicos))
        self.assertEqual(len({(c['inicio_utc'],c['fim_utc']) for c in self.chamadas}),1)
        self.assertTrue(all(c['inicio_utc'] and c['fim_utc'] for c in self.chamadas))
        self.assertEqual(modelo.mock_calls,[])
    def test_pergunta_da_imagem_funciona_nas_duas_estrategias_sem_herdar_servico(self):
        for estrategia in ('tools','react'):
            with self.subTest(estrategia=estrategia):
                self.chamadas.clear()
                self.config.estrategia_agente=estrategia
                modelo=Mock()
                bot=Conversa(self.config,self.ferramentas,modelo)
                bot._historia('["local", "'+estrategia+'"]').gravar_escopo({'servico':'api'})
                r=bot.invoke('Quais pods apresentaram erros hoje',sessao=estrategia)
                self.assertEqual(r['tipo_consulta'],'geral')
                self.assertEqual(r['totais']['verificados'],3)
                self.assertEqual({c['servico'] for c in self.chamadas},set(self.config.servicos))
                self.assertEqual(modelo.mock_calls,[])
    def test_erro_em_um_servico_nao_apaga_os_demais(self):
        self.respostas['pagamento']=RuntimeError('Exemplo de indisponibilidade')
        r=self.resultado()
        self.assertEqual(r['status'],'parcial')
        self.assertEqual(r['totais']['verificados'],3)
        self.assertEqual(r['totais']['incompletos'],1)
        self.assertEqual(len(self.chamadas),3)
    def test_erro_nos_logs_e_estado_atual_sao_distinguidos(self):
        self.respostas['api']={'pods':[dict(pod='api-exemplo',fase='Running',pod_ready=True,
            logs=[dict(container='app',anterior=False,status='ok',texto=
                '2026-10-30T17:44:30Z [14:44:30 ERR] HTTP GET /exemplo responded 502')])]}
        r=self.resultado()
        api=next(x for x in r['resultados_gerais'] if x['servico']=='api')
        self.assertEqual(r['totais']['com_sinais_de_erro'],1)
        self.assertEqual(api['situacao'],'Erros nos registros')
        self.assertTrue(api['pods'][0]['pronto'])
        self.assertIn('HTTP 502',r['resposta'])
    def test_leitura_parcial_pode_conter_erros(self):
        self.respostas['api']={'pods':[dict(pod='api-exemplo',logs=[dict(
            container='app',anterior=False,status='ok',texto='ERROR exemplo')])],
            'erros':[{'fonte':'logs','mensagem':'Leitura interrompida'}]}
        r=self.resultado()
        api=next(x for x in r['resultados_gerais'] if x['servico']=='api')
        self.assertEqual(api['situacao'],'Erros nos registros')
        self.assertTrue(api['incompleto'])
        self.assertEqual(r['status'],'parcial')
    def test_limite_de_servicos_lista_os_nao_verificados(self):
        r=self.resultado(max_servicos=1)
        self.assertEqual(r['totais']['servicos'],3)
        self.assertEqual(r['totais']['verificados'],1)
        self.assertEqual(r['totais']['incompletos'],2)
        self.assertEqual(len(self.chamadas),1)
    def test_prazo_global_sinaliza_servicos_que_nao_iniciaram(self):
        with patch('kubeinsight.aplicacao.consulta_geral.time.monotonic',side_effect=[0,91,91,91]):
            r=self.resultado()
        self.assertEqual(r['totais']['verificados'],0)
        self.assertEqual(r['totais']['incompletos'],3)
        self.assertFalse(self.chamadas)
    def test_escopo_geral_nao_escolhe_ultimo_servico_para_pronome(self):
        bot=Conversa(self.config,self.ferramentas,ModeloDemo())
        bot.invoke('Existe algum erro em algum pod hoje?',sessao='a')
        self.assertEqual(bot.invoke('E as métricas dele?',sessao='a')['status'],'esclarecimento')
        self.assertEqual(bot.invoke('E as métricas dele?',sessao='b')['status'],'esclarecimento')
        memoria=bot._historia('["local", "a"]')
        self.assertEqual(memoria.ler_escopo(),{'tipo':'geral'})
        self.assertEqual(len(memoria.messages),2)
    def test_servico_fora_do_cadastro_e_bloqueado_antes_da_leitura(self):
        with self.assertRaises(ValueError):
            executar_consulta_geral(self.config,self.ferramentas,ConsultaGeral(servicos=['api','estranho']))
        self.assertFalse(self.chamadas)
    def test_sem_registros_nao_vira_ausencia_de_erros_ou_estado_pronto(self):
        self.respostas['api']={'pods':[dict(pod='api-exemplo',fase='Running',pod_ready=True,
            logs=[dict(container='app',anterior=False,status='vazio',texto='')])]}
        self.respostas['pagamento']={'pods':[dict(pod='pagamento-exemplo',fase='Pending',pod_ready=False,logs=[])]}
        r=self.resultado()
        por_servico={x['servico']:x for x in r['resultados_gerais']}
        self.assertEqual(por_servico['api']['situacao'],'Sem registros disponíveis')
        self.assertEqual(por_servico['pagamento']['situacao'],'Estado precisa de atenção')
        self.assertEqual(r['totais']['com_sinais_de_erro'],0)
        self.assertIn('não comprovam funcionamento sem falhas',r['resposta'])
    def test_auditoria_preserva_metadados_sem_logs(self):
        self.respostas['api']={'pods':[dict(pod='api-exemplo',logs=[dict(
            container='app',anterior=False,status='ok',texto='ERROR DADO_LIVRE_PRIVADO')])]}
        r=self.resultado()
        self.assertEqual(r['auditoria']['tipo_consulta'],'geral')
        self.assertEqual(len(r['auditoria']['trajetoria']),3)
        self.assertEqual(r['auditoria']['tokens'],[])
        self.assertNotIn('DADO_LIVRE_PRIVADO',(self.config.raiz/'data/auditoria/runs.jsonl').read_text(encoding='utf-8'))
