"""Regressões do diálogo: estado do worker não é busca de investigações."""
import tempfile
import unittest
from pathlib import Path
from kubeinsight.infraestrutura.configuracao import Configuracao
from kubeinsight.dominio.consultas import Esclarecimento,extrair_consulta
from kubeinsight.aplicacao.integrador import Conversa
from kubeinsight.academia.demo import ModeloDemo,criar_ferramentas_demo
from test_p0 import NLISimulado

class ConsultasNaturaisTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.c=Configuracao(raiz=Path(self.tmp.name),servicos={
            'auth':'LicitaSoft.Auth','pesquisa-preco':'LicitaSoft.PesquisaPreco',
            'worker-pesquisa-preco':'','worker-email':''})
        self.bot=Conversa(self.c,criar_ferramentas_demo(),ModeloDemo(),NLISimulado())
    def test_ativa_direciona_a_pods(self):
        q=extrair_consulta('Worker pesquisa preco está ativa?',self.c)
        self.assertEqual((q.servico,q.intencoes),('worker-pesquisa-preco',['pods']))
    def test_problema_no_servico_de_pagamento_inicia_diagnostico(self):
        self.c.servicos['pagamento']='LicitaSoft.Pagamento'
        for pergunta in ('Existe algum problema no serviço de pagamento',
                         'Existe algum problema no serviço pagamento?',
                         'O serviço de pagamento apresenta falhas?',
                         'Existe algum problema no serviço de pesquisa de preço?'):
            with self.subTest(pergunta=pergunta):
                q=extrair_consulta(pergunta,self.c)
                esperado='pesquisa-preco' if 'pesquisa' in pergunta else 'pagamento'
                self.assertEqual((q.servico,q.intencoes),(esperado,['diagnostico']))
    def test_servico_de_desconhecido_nao_herda_selecao_ou_sessao(self):
        for contexto in ({'escopo_explicito':{'servico':'auth'}},
                         {'anterior':{'servico':'auth'}}):
            with self.subTest(contexto=contexto),self.assertRaisesRegex(Esclarecimento,'Não reconheci esse serviço'):
                extrair_consulta('Existe algum problema no serviço de desconhecido?',self.c,**contexto)
    def test_problemas_com_historico_explicito_mantem_base_historica(self):
        q=extrair_consulta('Histórico de problemas do serviço de auth em Homolog',self.c)
        self.assertEqual((q.servico,q.intencoes),('auth',['historico']))
    def test_pergunta_de_pagamento_chega_a_ferramenta_com_escopo_correto(self):
        self.c.servicos['pagamento']='LicitaSoft.Pagamento'
        r=self.bot.invoke('Existe algum problema no serviço de pagamento',sessao='pagamento')
        self.assertEqual(r['escopo']['servico'],'pagamento')
        self.assertEqual([t['ferramenta'] for t in r['trajetoria']],['investigar_pods'])
        self.assertEqual(r['trajetoria'][0]['argumentos']['servico'],'pagamento')
        self.assertTrue(r['visao']['diagnosticos'])
    def test_frase_informal_do_usuario_busca_logs_de_hoje(self):
        r=self.bot.invoke('tem algum erro hoje work pesquisa de preço',sessao='informal')
        self.assertEqual(r['escopo']['servico'],'worker-pesquisa-preco')
        self.assertEqual([t['ferramenta'] for t in r['trajetoria']],['investigar_pods'])
        self.assertEqual(r['visao']['diagnosticos'][0]['janela_logs']['fuso'],'America/Sao_Paulo')
    def test_work_e_de_preco_preservam_servico_completo(self):
        self.assertEqual(extrair_consulta('Work pesquisa de preço está ativo?',self.c).servico,'worker-pesquisa-preco')
        self.assertEqual(extrair_consulta('Pesquisa de preço está ativo?',self.c).servico,'pesquisa-preco')
    def test_work_email_reconhecido_somente_se_cadastrado(self):
        self.assertEqual(extrair_consulta('Work email está ativo?',self.c).servico,'worker-email')
        with self.assertRaises(Esclarecimento):extrair_consulta('Work desconhecido está ativo?',self.c)
    def test_alias_nao_sobrepoe_selecao_conflitante(self):
        with self.assertRaises(Esclarecimento):
            extrair_consulta('tem erro hoje work pesquisa de preço',self.c,escopo_explicito={'servico':'auth'})
    def test_erros_hoje_do_auth_sao_logs_operacionais(self):
        self.assertEqual(extrair_consulta('Tem erro hoje auth?',self.c).intencoes,['diagnostico'])
    def test_erro_nesse_pod_usa_servico_selecionado_sem_mapa_historico(self):
        r=self.bot.invoke('Existe algum erro nesse pod ?',sessao='pod-selecionado',
                          escopo={'servico':'worker-email','ambiente':'Homolog'})
        self.assertEqual(r['escopo']['servico'],'worker-email')
        self.assertEqual([t['ferramenta'] for t in r['trajetoria']],['investigar_pods'])
        self.assertEqual(r['trajetoria'][0]['argumentos'],{'servico':'worker-email','pod':'','inicio_utc':'','fim_utc':''})
        self.assertTrue(r['visao']['diagnosticos'])
    def test_problemas_no_pod_reconhecem_predicados_e_plural(self):
        for pergunta in ('Esse pod tem erros?', 'O pod está com erro?',
                         'Existe alguma falha nesse pod?', 'Há problemas nesses pods?',
                         'Esse pod apresenta exceção?', 'O pod do worker-email está com erro?'):
            with self.subTest(pergunta=pergunta):
                q=extrair_consulta(pergunta,self.c,escopo_explicito={'servico':'worker-email'})
                self.assertEqual(q.intencoes,['diagnostico'])
                self.assertEqual(q.pod,'')
    def test_erro_nesse_pod_recupera_sessao_sem_herdar_outro_servico(self):
        self.bot.invoke('Worker email está ativo?',sessao='pod-contexto')
        r=self.bot.invoke('Existe algum erro nesse pod?',sessao='pod-contexto')
        self.assertEqual(r['escopo']['servico'],'worker-email')
        self.assertEqual([t['ferramenta'] for t in r['trajetoria']],['investigar_pods'])
        self.assertEqual(self.bot.invoke('Existe algum erro nesse pod?',sessao='sem-contexto')['status'],'esclarecimento')
    def test_historico_explicito_do_pod_nao_e_trocado_por_diagnostico(self):
        q=extrair_consulta('Histórico de erros desse pod',self.c,
                           escopo_explicito={'servico':'auth','ambiente':'Homolog'})
        self.assertEqual(q.intencoes,['pods','historico'])
        with self.assertRaisesRegex(Esclarecimento,'não tem aplicação histórica mapeada'):
            extrair_consulta('Histórico de erros desse pod',self.c,
                             escopo_explicito={'servico':'worker-email','ambiente':'Homolog'})
    def test_historico_explicito_hoje_nao_e_trocado_por_kubernetes(self):
        with self.assertRaisesRegex(Esclarecimento,'Qual período'):
            extrair_consulta('Histórico de erros de auth em Homolog hoje',self.c)
    def test_alias_com_dois_servicos_ainda_e_ambiguo(self):
        with self.assertRaises(Esclarecimento):extrair_consulta('Tem erro hoje work pesquisa de preço e pesquisa de preço?',self.c)
    def test_alias_em_pedido_de_pod_nao_vira_nome_exato_incorreto(self):
        q=extrair_consulta('Investigue o pod work-pesquisa-de-preço',self.c)
        self.assertEqual(q.servico,'worker-pesquisa-preco');self.assertEqual(q.pod,'')
    def test_variantes_de_estado(self):
        for estado in ['ativo','inativa','rodando','funcionando','disponível','no ar','offline','parado']:
            with self.subTest(estado=estado):
                q=extrair_consulta('worker-pesquisa-preco está '+estado+'?',self.c)
                self.assertEqual(q.intencoes,['pods'])
    def test_acentos_espacos_e_selecao_mesmo_servico(self):
        q=extrair_consulta('O serviço worker pesquisa preço está ativo?',self.c,escopo_explicito={'servico':'worker-pesquisa-preco'})
        self.assertEqual(q.servico,'worker-pesquisa-preco')
    def test_servico_sem_worker_nao_e_selecionado_por_substring(self):
        self.assertEqual(extrair_consulta('Pods de worker pesquisa preco',self.c).servico,'worker-pesquisa-preco')
        self.assertEqual(extrair_consulta('Pods de pesquisa preco',self.c).servico,'pesquisa-preco')
    def test_dois_servicos_separados_continuam_ambiguos(self):
        with self.assertRaises(Esclarecimento):extrair_consulta('Pods de worker pesquisa preco e pesquisa preco',self.c)
    def test_nome_desconhecido_nao_vira_prefixo_cadastrado(self):
        for pergunta in ['Pods do auth-desconhecido','Pods de pesquisa-preco-teste','Pods de worker-pesquisa-preco-teste']:
            with self.subTest(pergunta=pergunta),self.assertRaises(Esclarecimento):extrair_consulta(pergunta,self.c)
    def test_nome_de_aplicacao_ainda_e_aceito(self):
        q=extrair_consulta('Pods de LicitaSoft.PesquisaPreco',self.c)
        self.assertEqual(q.servico,'pesquisa-preco')
    def test_sem_mapa_nao_busca_auth_nem_outro_servico(self):
        r=self.bot.invoke('Worker pesquisa preco tem algum erro recente?',sessao='dialogo')
        self.assertEqual(r['status'],'esclarecimento');self.assertNotIn('trajetoria',r)
        self.assertIn('não tem aplicação histórica mapeada',r['resposta'])
        self.assertEqual(r['escopo']['servico'],'worker-pesquisa-preco')
    def test_esclarecimento_preserva_entidade_para_estado_em_seguida(self):
        self.bot.invoke('Worker pesquisa preco tem algum erro recente?',sessao='dialogo')
        r=self.bot.invoke('Está ativa?',sessao='dialogo')
        self.assertEqual(r['escopo']['servico'],'worker-pesquisa-preco')
        self.assertEqual([a['ferramenta'] for a in r['trajetoria']],['consultar_pods'])
        self.assertEqual(r['trajetoria'][0]['argumentos']['servico'],'worker-pesquisa-preco')
    def test_investigacoes_nao_e_resposta_sobre_estado(self):
        self.bot.invoke('Worker pesquisa preco está ativa?',sessao='dialogo')
        r=self.bot.invoke('investigações',sessao='dialogo')
        self.assertEqual([a['ferramenta'] for a in r['trajetoria']],['consultar_investigacoes'])
        self.assertIn('está ativo?',r['resposta']);self.assertNotIn('histórico em Homolog',r['resposta'])
    def test_erros_recentes_nao_buscam_base_sem_periodo(self):
        with self.assertRaisesRegex(Esclarecimento,'Qual período'):
            extrair_consulta('Erros recentes de auth em Homolog',self.c)
    def test_investigacoes_recentes_tambem_exigem_periodo(self):
        with self.assertRaisesRegex(Esclarecimento,'Qual período'):
            extrair_consulta('Investigações recentes de auth',self.c)
    def test_esclarecimento_nao_vaza_entre_sessoes(self):
        self.bot.invoke('Worker pesquisa preco tem erros?',sessao='a')
        self.assertEqual(self.bot.invoke('Está ativa?',sessao='b')['status'],'esclarecimento')
    def test_mudanca_para_worker_limpa_escopo_anterior(self):
        self.bot.invoke('Erros de auth em Homolog entre 2026-01-01 e 2026-01-02',sessao='a')
        self.bot.invoke('Worker pesquisa preco tem erros?',sessao='a')
        r=self.bot.invoke('Está ativa?',sessao='a')
        self.assertEqual(r['escopo']['ambiente'],'');self.assertEqual(r['escopo']['inicio_utc'],'')
